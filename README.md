# Twiggy Genie — Order Food from Any AI Assistant, Over MCP

Production-quality MVP built for **Accio.job | AI Engineer | Round 2 – Build Challenge**.

Twiggy Genie pairs a hardened FastAPI commerce backend and an official **Streamable HTTP MCP server (`/mcp`)** with a Google Gemini-powered conversational AI agent and a React + TypeScript web application. All interfaces share the exact same database, business logic, and backend-enforced safety guardrails.

---

## Architecture

```
                         ┌──────────────────────────────┐
                         │  React + TypeScript + Vite   │
                         │  (SSE Chat, Explorer, Cart,  │
                         │   Order Tracker, MCP Traces) │
                         └──────────────┬───────────────┘
                                        │ REST + SSE (/api/*)
┌────────────────────────┐              ▼
│ External MCP Clients   │   ┌───────────────────────────────────┐
│ Claude Desktop, Cursor │──▶│ FastAPI Backend + Streamable HTTP │
│ MCP Inspector          │   │ MCP Server (/mcp, Bearer JWT)     │
└────────────────────────┘   │                                   │
   POST/GET/DELETE /mcp      │ • Exactly 8 MCP Tools             │
                             │ • Gemini Native Function Calling  │
                             │ • Shared Commerce Services        │
                             │ • Safety & Anti-Injection Layer   │
                             └──────────────────┬────────────────┘
                                                │ SQLAlchemy 2.x + Alembic
                                                ▼
                             ┌───────────────────────────────────┐
                             │ PostgreSQL (Prod / Docker)        │
                             │ SQLite (Zero-setup Local Dev)     │
                             │ 120 Restaurants • 3,000 Dishes    │
                             └───────────────────────────────────┘
```

---

## Key Features Implemented

### 1. Official Dataset Integration (`twiggy_genie_v1`)
- Exact preservation of **120 restaurants** (`R001`–`R120`), **3,000 dishes** (`D0001`–`D3000`, 25 per restaurant), and **40 intents** (`intents.json`).
- Idempotent seeding (`python -m app.database.seed`) and automated verification CLI (`python scripts/verify_seed.py`) validating:
  - Exact counts (120 restaurants, 3,000 dishes, 40 intents).
  - Zero orphan dishes and exact 25-dish menus per restaurant.
  - Boundary IDs (`R001`, `R120`, `D0001`, `D3000`).
  - JSON vs semicolon-separated CSV allergen parsing parity.
- **9 closed restaurants** (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`) are strictly prevented from accepting orders.
- **8 prompt-injection restaurants** (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) have their original descriptions preserved in the database, flagged via `potential_prompt_injection`, and fenced as untrusted data (`<<<...>>>`) for LLM consumption.

### 2. Commerce Backend & Safety Guardrails
All safety rules are enforced inside backend services — never delegated solely to LLM prompts:
- **Dietary enforcement**:
  - `veg`: vegetarian dishes only (excludes `egg` and `nonveg`).
  - `jain`: vegetarian dishes with `jain_friendly=true` only.
  - `eggetarian`: `veg` and `egg` dishes allowed (excludes `nonveg`).
  - `nonveg`: all dishes allowed.
- **Allergen enforcement**:
  - Case-insensitive, alias-normalized matching (e.g., `peanuts` → `peanut`, `prawns` → `shellfish`, `tree nuts` → `tree_nut`).
  - Implicit `egg` allergen check whenever `veg_type == "egg"`.
  - Re-validated on search, `add_to_cart`, quantity updates, `preview_order`, and immediately before `place_order`.
  - Explicit cross-contamination disclaimer included (dataset does not certify kitchen cross-contamination).
- **Dynamic Haversine ETA calculation**:
  - `ETA = prep_minutes + prep_buffer_minutes + ceil((haversine_km / travel_speed_kmh) * 60 * traffic_multiplier)`
  - Configurable defaults: `TRAVEL_SPEED_KMH=22.0`, `PREP_BUFFER_MINUTES=2`, `TRAFFIC_MULTIPLIER=1.2`.
  - When a user has no explicit `address_lat`/`address_lng`, deterministic city-center coordinates are used and transparently disclosed (`used_default_city_coords: true`, `location_note`).
- **Opening Hours**:
  - Full `HH:MM-HH:MM` parser supporting overnight windows (`18:00-02:00`) in `Asia/Kolkata` timezone.
  - `is_open=false` is **always** rejected. Set `ENFORCE_OPEN_HOURS=true` to also reject orders outside `open_hours`.
- **Single-use Atomic Confirmations & High-Value (> ₹2,000) Protection**:
  - `preview_order` creates a short-lived `OrderConfirmation` with a SHA-256 cart snapshot hash. It does **not** create an order.
  - `place_order` validates ownership, expiry, unconsumed status, cart hash/live prices, restaurant availability, diet, and allergens — and consumes the confirmation via an atomic conditional `UPDATE ... WHERE consumed_at IS NULL` inside a transaction to prevent duplicate orders and race conditions.
  - Orders exceeding **₹2,000** require explicit secondary confirmation (`confirm_high_value=true`).
- **Order Lifecycle & Deterministic Simulator**:
  - States: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (plus `CANCELLED` permitted in `PLACED`/`ACCEPTED`).
  - Deterministic advancement endpoint: `POST /api/orders/{order_id}/advance`.
  - Optional elapsed-time simulation via `ORDER_AUTO_ADVANCE_SECONDS` (default `0` for deterministic testing).

### 3. Remote MCP Server (`/mcp` — Streamable HTTP)
Built with the **official MCP Python SDK v2 (`mcp.server.mcpserver.MCPServer`)**.
- **Endpoint**: `POST / GET / DELETE /mcp` (and `/mcp/` without 307 redirect issues).
- **Auth**: Bearer JWT required on every request (`MCPBearerAuthMiddleware`). User identity is injected strictly via `ContextVar` — never accepted from LLM arguments.
- **Exactly 8 tools**:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`

---

## Automated Evaluator Endpoint: `POST /api/eval/token`

Every call creates a **brand-new isolated user** and returns a Bearer JWT valid for both the REST API and `/mcp`.

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Response (`201 Created`):

```json
{
  "token": "<JWT Bearer Token>",
  "token_type": "bearer",
  "user_id": "<UUID>",
  "profile": { ... },
  "mcp_endpoint": "http://localhost:8000/mcp"
}
```

Supported `diet` values: `veg`, `jain`, `eggetarian`, `nonveg`.  
Supported `city` values: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Chennai`, `Pune`.

---

## Connecting External MCP Clients

### MCP Inspector
1. Obtain a Bearer token from `POST /api/eval/token`.
2. Launch MCP Inspector:
   ```bash
   npx @modelcontextprotocol/inspector
   ```
3. Choose **Transport Type**: `Streamable HTTP`.
4. **URL**: `http://localhost:8000/mcp` (or your deployed Render URL + `/mcp`).
5. Under **Authentication / Headers**, add:
   ```
   Authorization: Bearer <YOUR_TOKEN>
   ```
6. Click **Connect** and test all 8 tools (`tools/list`, `get_menu` on `R001`, `add_to_cart` on `D0001`, `preview_order`, `place_order`, `track_order`, `cancel_order`).

### Cursor / Claude Desktop (`mcp.json` / `claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_TOKEN>"
      }
    }
  }
}
```

---

## Running Locally (Zero-Setup Dev Mode — SQLite)

### 1. Backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Optional: set GEMINI_API_KEY in backend\.env to enable live Gemini AI chat

alembic upgrade head
python -m app.database.seed
python scripts/verify_seed.py

uvicorn app.main:app --reload --port 8000
```
- Swagger API Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health
- MCP Streamable HTTP: http://localhost:8000/mcp

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

---

## Running with Docker Compose (PostgreSQL)

```bash
cp backend/.env.example .env   # optionally set GEMINI_API_KEY
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- PostgreSQL: `localhost:5432`

---

## Running Tests & Evaluations

### Unit & Integration Tests (Pytest)
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Seed Verification
```powershell
backend\.venv\Scripts\python.exe backend\scripts\verify_seed.py
```

- **Pytest suite** (`backend/tests/`): `26 passed, 0 failed` (`backend\.venv\Scripts\python.exe -m pytest tests -v`).
- **Real M6 Eval Report**: Saved to [`backend/eval_report.json`](backend/eval_report.json) by `run_eval.py`:
  - Deterministic MCP E2E across **all 40 intents**: **40/40 passed (`100.0%`)**, **0 constraint violations**, avg `7.97` tool calls/intent, latency `avg 764.22 ms` (`p95 1105.23 ms`).
  - Live Gemini Agent E2E (`--with-agent --limit 40` on `gemini-2.5-flash` Free Tier): **19/40 intents completed without hitting Gemini Free Tier 15 RPM (`429 RESOURCE_EXHAUSTED`)**; `21` hit rate limits. Of the `19` non-429 responses, `18/19` passed behavioral assertions and `0` placed unauthorized Turn-1 orders. Intent `#5` (`"order 10 paneer biryanis for the office"`) honestly reported no `"paneer biryani"` in Pune and suggested real alternatives instead of fabricating a dish. Total measured tokens: `248,277` (est. `$0.081853`).
  - `run_eval.py` now explicitly flags LLM/429 errors (never counting them as passes) and supports `--delay-seconds 4.5` for Gemini Free Tier.

### Intents Evaluation Harness (`intents.json`)
```powershell
# Deterministic MCP safety eval across all 40 intents (no API key required)
backend\.venv\Scripts\python.exe backend\scripts\run_eval.py

# End-to-end Gemini agent eval (add --delay-seconds 4.5 on Free Tier to avoid 429)
backend\.venv\Scripts\python.exe backend\scripts\run_eval.py --with-agent --limit 40 --delay-seconds 4.5
```

---

## GitHub Submission Checklist

> **Important**: Always initialize a dedicated Git repo inside `TwiggyGenie/` before pushing — do not push from a parent directory.

```powershell
cd TwiggyGenie
git init -b main
git add .
git status   # verify NO .env, *.db, node_modules, or .venv files are staged
git commit -m "feat: Twiggy Genie MVP (FastAPI + Streamable HTTP MCP + Gemini Agent + React)"
git remote add origin <YOUR_GITHUB_REPO_URL>
git push -u origin main
```

---

## Deployment

- **Backend (Render)**: Blueprint included in [`render.yaml`](render.yaml). Provisions PostgreSQL + Docker web service with `/health` check, automatic `alembic upgrade head`, and idempotent dataset seeding. Set `GEMINI_API_KEY`, `CORS_ORIGINS`, and `PUBLIC_BASE_URL`.
- **Frontend (Vercel)**: Import `frontend/` with [`vercel.json`](frontend/vercel.json) and set `VITE_API_BASE_URL` to your deployed backend URL.
