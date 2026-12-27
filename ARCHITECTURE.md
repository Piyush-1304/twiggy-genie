# Twiggy Genie — System Architecture

> Comprehensive technical architecture matching the actual implementation in this repository.  
> Tagline: **"Cravings, decoded. Orders, handled."**

---

## Table of Contents

1. [Project Overview & System Architecture](#1-project-overview--system-architecture)
2. [Technology Stack & Rationale](#2-technology-stack--rationale)
3. [Frontend Architecture & Component Structure](#3-frontend-architecture--component-structure)
4. [Backend Architecture & Request Flow](#4-backend-architecture--request-flow)
5. [AI Agent Architecture & Gemini Function-Calling Flow](#5-ai-agent-architecture--gemini-function-calling-flow)
6. [MCP Server Architecture (8 Exact Tools)](#6-mcp-server-architecture-8-exact-tools)
7. [Database Schema, Entities & Relationships](#7-database-schema-entities--relationships)
8. [Authentication & User Data Isolation](#8-authentication--user-data-isolation)
9. [Cart, Order Preview, Confirmation Token & Order Lifecycle](#9-cart-order-preview-confirmation-token--order-lifecycle)
10. [Security, Allergen Handling, Prompt-Injection Defense & Safeguards](#10-security-allergen-handling-prompt-injection-defense--safeguards)
11. [REST API & SSE Communication](#11-rest-api--sse-communication)
12. [Error Handling & External Service Dependencies](#12-error-handling--external-service-dependencies)
13. [Local Development & Deployment Architecture](#13-local-development--deployment-architecture)
14. [Design Trade-offs, Limitations & Future Improvements](#14-design-trade-offs-limitations--future-improvements)

---

## 1. Project Overview & System Architecture

**Twiggy Genie** is an AI-powered food delivery commerce platform covering six Indian cities (**Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune**) seeded with the official `twiggy_genie_v1` dataset (**120 restaurants** `R001`–`R120`, **3,000 dishes** `D0001`–`D3000` with 25 dishes per restaurant, and **40 evaluation intents**).

The core architectural principle is **single source of truth**: both Twiggy's own web UI and external MCP clients (Claude Desktop, Cursor, MCP Inspector) execute against the **exact same commerce services, database, authentication scheme, and backend-enforced safety guardrails**.

### System Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Client Layer"]
        WEB["React 18 + TypeScript SPA\n(Vite + Tailwind CSS)\n3-Zone Desktop / Responsive Mobile"]
        EXT["External MCP Clients\n(Claude Desktop, Cursor, MCP Inspector)"]
    end

    subgraph Edge["Routing / Proxy Layer"]
        PROXY["Dev: Vite Proxy (/api, /health)\nDocker: Nginx (SSE & /mcp unbuffered)\nProd: Vercel SPA + Render Web Service"]
    end

    subgraph Backend["FastAPI Application (backend/app/main.py)"]
        REST["REST API Routers\n/health · /api/auth/* · /api/profile\n/api/eval/token · /api/restaurants*\n/api/dishes/* · /api/cart* · /api/orders*\n/api/genie/*"]
        SSE["SSE Chat Endpoint\nPOST /api/genie/chat"]
        MCP_AUTH["MCPBearerAuthMiddleware\n(ASGI + ContextVar user_id)"]
        MCP_SRV["Official MCP SDK v2\nMCPServer (Streamable HTTP)\n/mcp & /mcp/"]

        subgraph Agent["Genie AI Agent (app/agent/)"]
            ORCH["orchestrator.py\nMulti-turn loop (MAX_TOOL_ROUNDS=6)\nDefense-in-depth guards"]
            PROV["provider.py\nBaseLLMProvider → GeminiProvider\n(google-genai, gemini-2.5-flash)"]
            BRIDGE["mcp_bridge.py\nCanonical 8 TOOL_SCHEMAS"]
        end

        TOOLS["app/mcp_server/tools.py\nShared Typed Handlers for 8 MCP Tools"]

        subgraph Services["Shared Commerce Services (app/services/)"]
            AUTH_S["auth_service.py"]
            CAT_S["catalog_service.py"]
            CART_S["cart_service.py"]
            ORD_S["order_service.py"]
            CONV_S["conversation_service.py"]
            SAFE["safety.py\nDiet · Allergens · Injection Fence"]
            ETA["eta.py\nHaversine + City Fallback"]
            HRS["hours.py\nIST Overnight Window Parser"]
        end
    end

    subgraph Data["Persistence & External Services"]
        DB[("SQLAlchemy 2.x + Alembic\nSQLite WAL (Local Dev)\nPostgreSQL 16 (Docker / Render)")]
        GEMINI["Google Gemini API\n(generativelanguage.googleapis.com)"]
        DATASET["data/twiggy_genie_v1/\nrestaurants.json/csv · dishes.json/csv\nintents.json"]
    end

    WEB --> PROXY
    PROXY --> REST
    PROXY --> SSE
    EXT -->|"GET/POST/DELETE /mcp\nAuthorization: Bearer JWT"| MCP_AUTH
    MCP_AUTH --> MCP_SRV
    MCP_SRV --> TOOLS

    SSE --> ORCH
    ORCH <-->|"Function Calling"| PROV
    PROV <-->|"HTTPS"| GEMINI
    ORCH --> BRIDGE
    BRIDGE --> TOOLS

    REST --> AUTH_S & CAT_S & CART_S & ORD_S & CONV_S
    TOOLS --> AUTH_S & CAT_S & CART_S & ORD_S
    CAT_S & CART_S & ORD_S --> SAFE & ETA & HRS
    AUTH_S & CAT_S & CART_S & ORD_S & CONV_S --> DB
    DATASET -.->|"Idempotent Seed on Startup / CLI"| DB
```

---

## 2. Technology Stack & Rationale

Versions reflect `backend/.venv` (installed) and `frontend/package.json`.

### Backend
| Technology | Version / Constraint | Role | Why Chosen |
| --- | --- | --- | --- |
| **Python** | 3.12+ (local 3.12.1) | Runtime | Modern typing (`StrEnum`, `X \| Y`), fast async support, wide AI SDK support. |
| **FastAPI** | `0.168.3` | REST & SSE framework | Native Pydantic v2 validation, OpenAPI docs (`/docs`), `StreamingResponse` for SSE, clean ASGI mounting of MCP sub-app. |
| **Uvicorn** | `0.58.0` | ASGI server | Lightweight production-ready ASGI server for HTTP + streaming SSE. |
| **SQLAlchemy** | `2.1.10` | ORM & query layer | Portable `Mapped`/`mapped_column` models working across both SQLite (zero-setup dev) and PostgreSQL (production). |
| **Alembic** | `1.20.1` | Schema migrations | Reproducible versioned migrations (`0001_initial_schema.py`) with `render_as_batch=True` for SQLite compatibility. |
| **Pydantic / pydantic-settings** | `2.14.4` / `>=2.3.0` | Validation & config | Strict input/output schemas and typed `.env` settings loading. |
| **Official MCP Python SDK** | `mcp 2.4.0` (`>=2.0.0,<3.0.0`) | Remote MCP server | First-party `MCPServer` with Streamable HTTP transport and full typed schema export (`structuredContent` + `content`). |
| **Google GenAI SDK** | `google-genai 3.12.0` | LLM function calling | Official supported SDK for Gemini 2.5 Flash native tool calling and `usage_metadata` token tracking; avoids unnecessary frameworks like LangChain/LangGraph. |
| **bcrypt + python-jose** | `5.1.0` / `3.5.0` | Password hashing & JWT | Direct `bcrypt` hashing (12 rounds, avoiding `passlib` compatibility issues on Python 3.12) and HS256 JWT tokens. |
| **psycopg2-binary** | `>=2.9.9` | Postgres driver | Synchronous SQLAlchemy driver for PostgreSQL in Docker and Render. |
| **pytest + pytest-asyncio** | `9.2.0` / `>=0.23.0` | Automated testing | Fast isolated integration tests over temporary SQLite databases. |

### Frontend
| Technology | Version | Role | Why Chosen |
| --- | --- | --- | --- |
| **React** | `^18.3.1` | UI framework | Predictable component state for streaming chat, live cart sync, and multi-view workspace. |
| **TypeScript** | `^5.7.2` | Type safety | Strict compile-time checks (`tsc -b`) aligned with backend API schemas. |
| **Vite** | `^6.0.3` | Build & dev server | Instant HMR, fast production bundling, and `/api` + `/health` dev proxy. |
| **Tailwind CSS** | `^3.4.16` | Design system | Custom dark-luxury tokens (`canvas`, `surface`, `elevated`, `card`, `accent`, `ok`, `warn`, `err`) without extra runtime CSS libraries. |
| **lucide-react** | `^0.460.0` | Icons | Consistent crisp line iconography across navigation, badges, and status indicators. |

### Infrastructure & Assets
- **PostgreSQL 16** (`postgres:16-alpine` in Docker Compose; managed Postgres on Render).
- **SQLite** (WAL mode + `PRAGMA foreign_keys=ON` for zero-setup local dev and pytest).
- **Nginx 1.27** (`frontend/nginx.conf`) for containerized static serving and unbuffered `/api/` & `/mcp` proxying.
- **Local static food photography** (`frontend/public/images/*.jpg`) — six generated editorial assets bundled directly under `public/images/` to avoid external broken image URLs.

---

## 3. Frontend Architecture & Component Structure

The frontend (`frontend/src/`) implements a **three-zone desktop workspace** (`Sidebar` | `Primary Workspace` | `OrderWorkspace`) that collapses gracefully on tablet and mobile (`390px+`) with a top header, slide-over navigation drawer, floating order pill (below `xl`), and bottom/side order drawer.

```text
frontend/
├── index.html                        # Loads Google Fonts (Inter + Instrument Serif), dark body class
├── tailwind.config.js                # Design tokens (#111218..#252833, #FF7626, #FFB36B, animations)
├── vite.config.ts                    # Dev proxy: /api & /health -> http://localhost:8000
├── nginx.conf                        # Container proxy with proxy_buffering off for SSE & /mcp
├── vercel.json                       # SPA fallback rewrite to /index.html
├── public/images/                    # 6 local dark-moody editorial photographs (.jpg)
│   ├── hero-feast.jpg
│   ├── cuisine-indian.jpg
│   ├── cuisine-asian.jpg
│   ├── cuisine-healthy.jpg
│   ├── cuisine-dessert.jpg
│   └── empty-order.jpg
└── src/
    ├── main.tsx                      # Mounts <AuthProvider><App /></AuthProvider>
    ├── index.css                     # CSS variables, tabular-nums, ember gradient, skeleton shimmer
    ├── types/index.ts                # Shared TS interfaces + CITIES, ALLERGENS, DIETS constants
    ├── api/client.ts                 # Typed REST client + fetch ReadableStream SSE parser
    ├── context/AuthContext.tsx       # JWT localStorage session, user profile, live SystemHealth state
    ├── utils/cuisineImages.ts        # Maps real dataset cuisine names -> local /images/*.jpg
    ├── App.tsx                       # 3-zone shell, view routing state, cart/order/toast orchestration
    └── components/
        ├── BrandMark.tsx             # Inline SVG spark-cloche brand mark
        ├── Sidebar.tsx               # Left rail: nav, Active Guardrails, System Connectivity popover
        ├── ChatPanel.tsx             # Genie AI Concierge: hero welcome, streaming feed, composer, preview cards
        ├── GenieActivity.tsx         # Signature expandable numbered MCP tool-call trace timeline
        ├── MarkdownText.tsx          # Safe JSX markdown renderer (bold, code, lists, headings; no raw HTML)
        ├── OrderWorkspace.tsx        # Persistent right-side cart -> verified order confirmation receipt
        ├── RestaurantExplorer.tsx    # Editorial Discover, Cuisine Story strip, Featured Pick, Menu view
        ├── OrderTracker.tsx          # Active orders & history archive with 5-stage tracker & simulator
        ├── AuthModal.tsx             # Register, Sign In, and instant POST /api/eval/token sandbox CTA
        ├── ProfileModal.tsx          # Edit diet/allergens/city/budget/coords + copyable /mcp client JSON
        └── ToastContainer.tsx        # Auto-dismissing success/error/warning/info toast notifications
```

### Key Frontend State & Data Flow
- **Authentication & Health (`AuthContext.tsx`)**: Stores the JWT in `localStorage` under `twiggy_genie_token`. On mount, calls `GET /health` to populate `SystemHealth` (`backendOnline`, `mcpEndpoint`, `llmConfigured`, `restaurantsCount`, `dishesCount`) and validates any stored token via `GET /api/profile`. The **System Connectivity popover** in `Sidebar.tsx` displays genuine separate statuses for Backend API, MCP Server, Gemini LLM, and Authentication.
- **View Switching (`App.tsx`)**: Client-side state `AppView = 'chat' | 'explore' | 'cuisines' | 'orders' | 'history'` (no React Router dependency).
- **SSE Streaming (`api/client.ts` → `ChatPanel.tsx`)**: Uses `fetch()` + `ReadableStream` (not browser `EventSource`, which only supports `GET` without custom `Authorization` headers) to `POST /api/genie/chat` and parse `\n\n`-delimited `event:` / `data:` frames.
- **Live Cart & Preview Sync**: When `tool_result` reports `add_to_cart` succeeded, `ChatPanel` triggers `loadCart()` so `OrderWorkspace` refreshes from `/api/cart`. When a `preview` SSE event arrives, `App.tsx` passes it to `OrderWorkspace` as `externalPreview`, transforming the right panel into the confirmation receipt. When an order is placed (via either chat or the right panel), `confirmedIds` marks inline chat preview cards as confirmed so stale buttons cannot be re-clicked.
- **XSS-safe Rendering (`MarkdownText.tsx`)**: Parses `**bold**`, `` `code` ``, bullet lists, numbered lists, and `###` headings directly into React elements without `dangerouslySetInnerHTML`.

---

## 4. Backend Architecture & Request Flow

```text
backend/
├── alembic.ini / alembic/
│   ├── env.py                        # Injects settings.normalized_database_url at runtime
│   └── versions/0001_initial_schema.py
├── requirements.txt
├── pytest.ini                        # asyncio_default_fixture_loop_scope = function
├── Dockerfile                        # Runs alembic upgrade head && seed && uvicorn
├── .env.example
├── scripts/
│   ├── verify_seed.py                # Verifies counts, orphans, menu sizes, CSV/JSON allergen parity
│   └── run_eval.py                   # M6 eval harness over intents.json -> backend/eval_report.json
├── tests/                            # 26 pytest tests across 7 modules
└── app/
    ├── main.py                       # FastAPI factory, lifespan seeding, CORS, exception handler, /mcp mount
    ├── core/
    │   ├── config.py                 # Pydantic BaseSettings + normalized_database_url
    │   ├── constants.py              # Enums, CITY_DEFAULT_COORDS, aliases, disclaimers
    │   ├── exceptions.py             # TwiggyError hierarchy mapped to HTTP codes + JSON error bodies
    │   ├── security.py               # bcrypt (12 rounds), HS256 JWT create/decode, Bearer extractor
    │   └── logging.py                # Structured stdout logging (silences noisy httpx/sqlalchemy)
    ├── database/
    │   ├── session.py                # SQLAlchemy engine (SQLite WAL pragmas / PG pool), SessionLocal, get_db
    │   └── seed.py                   # Idempotent dataset loader (JSON + CSV allergen parser) & verify CLI
    ├── models/                       # SQLAlchemy 2.x ORM entities (11 tables)
    ├── schemas/                      # Pydantic v2 DTOs (auth, catalog, cart, order, agent)
    ├── dependencies/auth.py          # get_current_user & get_optional_user FastAPI dependencies
    ├── api/                          # FastAPI routers (health, auth, restaurants, cart, orders, genie)
    ├── services/                     # Shared domain logic (safety, eta, hours, auth, catalog, cart, order, conversation)
    ├── mcp_server/                   # auth.py (ASGI Bearer + ContextVar), server.py (MCPServer), tools.py (8 handlers)
    └── agent/                        # provider.py (GeminiProvider), prompts.py, mcp_bridge.py, orchestrator.py
```

### Application Startup Lifecycle (`app/main.py`)
1. `create_app()` configures logging, builds the Bearer-authenticated MCP ASGI app (`create_mcp_asgi_app()`), and registers CORS middleware (explicitly exposing `Mcp-Session-Id`).
2. `lifespan` runs:
   - `Base.metadata.create_all(bind=engine)` (ensures tables exist for local SQLite dev; Docker/production runs `alembic upgrade head` first).
   - `seed_database(db)` (idempotently inserts/updates the 120 restaurants and 3,000 dishes without duplicating rows).
   - `async with mcp_session_manager.run():` starts the MCP SDK v2 `StreamableHTTPSessionManager`.
3. Routes registered:
   - REST routers: `health`, `auth`, `restaurants`, `cart`, `orders`, `genie`.
   - Raw ASGI Starlette `Route`s at **both `/mcp` and `/mcp/`** (`GET`, `POST`, `DELETE`, `OPTIONS`, `include_in_schema=False`) with path normalization to `/` inside `_NormalizedMCPMount`, preventing `307 Temporary Redirect` failures on `POST /mcp`.

### Request Flow (REST)
`Client` → `CORS Middleware` → `FastAPI Router` → `Depends(get_current_user)` (extracts & verifies JWT, loads `User` + `UserProfile`) → `Service Layer` (`safety`, `eta`, `hours`, DB transaction) → `Pydantic v2 Response` (or `TwiggyError` handled by `twiggy_error_handler`).

---

## 5. AI Agent Architecture & Gemini Function-Calling Flow

The Genie agent lives in `backend/app/agent/` and intentionally uses the official `google-genai` SDK directly (no LangChain/LangGraph).

### Components
- **`provider.py`**:
  - Defines abstract `BaseLLMProvider` (`is_configured`, `generate(system_prompt, messages, tools) -> LLMResponse`) so another tool-calling LLM can be plugged in without rewriting orchestration.
  - Implements `GeminiProvider` using `google.genai.Client(api_key=...)` and model `settings.gemini_model` (default `gemini-2.5-flash`, `temperature=0.2`).
  - Converts canonical `TOOL_SCHEMAS` into `types.FunctionDeclaration` (`parameters_json_schema`).
  - Preserves raw Gemini `Content` objects (`raw_content`) inside the intra-turn tool loop to keep function calls and thought signatures intact.
  - Extracts real token usage (`prompt_token_count`, `candidates_token_count`, `total_token_count`) from `response.usage_metadata`.
- **`prompts.py`**: Dynamically constructs the system prompt injecting the **verified authenticated user context** (`city`, `diet`, `allergens`, `default_budget`, `address`, `selected_restaurant_id`, `selected_dish_id`, `pending_confirmation_id`), anti-injection rules, cross-contamination disclaimer, clarification rules, confirmation flow, and `> ₹2,000` rules.
- **`mcp_bridge.py`**: Defines the canonical JSON Schema list (`TOOL_SCHEMAS`) for the exact 8 MCP tools and routes execution to `app.mcp_server.tools.dispatch_mcp_tool()` with the verified `user_id`.
- **`orchestrator.py`**:
  - Loads or creates the user's `Conversation` and persists incoming user message.
  - If `llm.is_configured` is `False`, honestly streams a clear message explaining `GEMINI_API_KEY` is required (never returns fake hardcoded responses).
  - Loads up to the last **24** text messages (`user`/`assistant`) from DB for multi-turn memory.
  - Runs up to **`MAX_TOOL_ROUNDS = 6`** reasoning/tool iterations.
  - Automatically updates `Conversation` context after tool calls (`selected_restaurant_id`, `selected_dish_id`, `active_budget_limit`, `active_max_eta`, `pending_confirmation_id`). Any successful `add_to_cart` clears `pending_confirmation_id`.
  - Applies two **orchestrator-level defense-in-depth blocks** before executing `place_order`:
    1. Blocks `place_order` if `preview_order` was called in the **same user turn** or if there was **no `pending_confirmation_id` before this turn**.
    2. Blocks `place_order(..., confirm_high_value=True)` unless a **prior assistant message's `metadata_json.preview`** actually recorded `requires_high_value_reconfirm=True` for that exact `confirmation_id`.
  - Computes `latency_ms`, `tool_call_count`, and `token_usage`; persists the assistant message, `tool_traces`, and `metadata_json`; streams the final text in 48-char `token` SSE chunks; and emits `done`.

### AI Agent & MCP Tool-Calling Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as React UI (ChatPanel + GenieActivity)
    participant API as POST /api/genie/chat (SSE)
    participant Orch as orchestrator.py
    participant LLM as Gemini 2.5 Flash (google-genai)
    participant Bridge as mcp_bridge.py → tools.py
    participant DB as SQLAlchemy DB

    User->>UI: "Spicy veg under ₹350, no peanuts, add one"
    UI->>API: POST + Bearer JWT
    API->>Orch: run_genie_turn_events()
    Orch->>DB: Load Conversation + last 24 messages & UserProfile
    Orch-->>UI: SSE event: meta (conversation_id, llm_configured)
    Orch->>DB: Persist user message

    loop Up to MAX_TOOL_ROUNDS (6)
        Orch-->>UI: SSE event: status ("Thinking...")
        Orch->>LLM: generate_content(system_prompt, history, 8 TOOL_SCHEMAS)
        alt LLM emits tool_calls
            LLM-->>Orch: function_call(search_restaurants / add_to_cart / ...)
            Orch-->>UI: SSE event: tool_start
            Orch->>Orch: Enforce same-turn & high-value confirmation blocks
            Orch->>Bridge: dispatch_mcp_tool(name, verified user_id, args)
            Note over Bridge: Strips any spoofed user_id<br/>Calls shared commerce service
            Bridge->>DB: Query/Mutate with safety, ETA & hours checks
            DB-->>Bridge: Result
            Bridge-->>Orch: { ok: true/false, ... }
            Orch-->>UI: SSE event: tool_result (duration_ms, summary, error)
            opt preview_order succeeded
                Orch-->>UI: SSE event: preview (transforms OrderWorkspace)
            end
            opt place_order succeeded
                Orch-->>UI: SSE event: order (confirms card & refreshes Orders)
            end
            Orch->>DB: Update Conversation context (selected dish/rest/conf_id)
        else LLM emits final text
            LLM-->>Orch: text + usage_metadata
        end
    end

    Orch->>DB: Persist assistant message, tool_traces, metadata_json
    Orch-->>UI: SSE event: token (48-char chunks)
    Orch-->>UI: SSE event: done (latency_ms, tool_call_count, token_usage)
```

---

## 6. MCP Server Architecture (8 Exact Tools)

The remote MCP server (`backend/app/mcp_server/`) is built with the **official MCP Python SDK v2** (`from mcp.server.mcpserver import MCPServer`) using **Streamable HTTP** transport.

### Transport & Mounting
- **URL**: `/mcp` and `/mcp/` (normalized to `/` internally to avoid 307 redirects on `POST`).
- **Methods**: `GET`, `POST`, `DELETE`, `OPTIONS`.
- **Session Mode**: `stateless_http=False`, `json_response=True` (issues `Mcp-Session-Id` header, exposed via CORS `expose_headers=["Mcp-Session-Id"]`; supports clean `DELETE /mcp` termination).
- **Transport Security**: `TransportSecuritySettings(enable_dns_rebinding_protection=False)` so reverse proxies, cloud hosts (Render), and MCP Inspector connect cleanly.
- **Auth Middleware (`MCPBearerAuthMiddleware`)**:
  - Allows `OPTIONS` preflight through.
  - On all other HTTP requests, extracts and decodes the `Authorization: Bearer <token>` JWT, verifies the user exists in the DB, and sets `_authenticated_user_id` via Python `ContextVar` (reset in `finally`).
  - Missing/invalid tokens receive HTTP `401` with `WWW-Authenticate: Bearer realm="twiggy-genie-mcp"`.
  - `dispatch_mcp_tool` also explicitly pops `"user_id"` from `arguments` so an AI model can never spoof another user's identity.

### The 8 Exact Registered MCP Tools

| # | Tool Name | Parameters | Returns / Behavior |
| --- | --- | --- | --- |
| 1 | `search_restaurants` | `city?`, `cuisine?`, `diet?`, `budget?`, `allergens?`, `minimum_rating?`, `maximum_eta?`, `min_spice?`, `max_spice?`, `price_band?`, `query?` | Up to 15 restaurants (open sorted first) with up to 5 compatible dishes each, Haversine ETA, `excluded_allergens` (normalized), `used_default_city_coords`, `location_note`, `data_trust_notice`, `cross_contamination_disclaimer`, and fenced `description`. |
| 2 | `get_menu` | `restaurant_id` | Full restaurant metadata + all 25 dishes annotated with `is_compatible`, `incompatibility_reasons`, `estimated_eta_minutes`, `potential_prompt_injection`, and fenced `description`. |
| 3 | `add_to_cart` | `dish_id`, `quantity=1`, `mode="increment"`, `clear_previous_restaurant=False` | Validates integer quantity (1–50), dish existence, restaurant open status, diet, allergens, and single-restaurant rule. Returns updated cart view. (`mode="set"` supports quantity updates like *"make it two"*.) |
| 4 | `view_cart` | *(none)* | Current user's cart items, restaurant info, unit/snapshot prices, price-change warnings, subtotal, total, distance, ETA, and cross-contamination disclaimer. |
| 5 | `preview_order` | *(none)* | Re-validates open status, diet, and allergens; computes SHA-256 cart snapshot hash; persists short-lived `OrderConfirmation` (`CONF-...`); returns summary, `budget`/`exceeds_budget`, `requires_high_value_reconfirm`, and `status: "PREVIEW_ONLY"`. Does **not** create an order. |
| 6 | `place_order` | `confirmation_id`, `confirm_high_value=False` | Atomically validates and consumes the confirmation ID, revalidates cart hash/prices/open status/safety/`> ₹2,000` flag, creates `Order` + `OrderItem` rows, and clears cart. |
| 7 | `track_order` | `order_id` | Returns authenticated user's order details, line items, `status`, `status_history`, `can_cancel`, and `next_status`. Enforces ownership. |
| 8 | `cancel_order` | `order_id` | Enforces ownership and cancels orders in `PLACED` or `ACCEPTED` status (rejects `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`, or already `CANCELLED`). |

*Errors inside MCP tool handlers are returned as structured JSON `{ "ok": false, "error": { "code", "message", "details" } }` rather than crashing the MCP transport session.*

---

## 7. Database Schema, Entities & Relationships

Defined in `backend/app/models/` and migrated by `backend/alembic/versions/0001_initial_schema.py` (**11 tables**). All foreign keys and indexes are portable across SQLite and PostgreSQL.

### Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--|| user_profiles : "has (1:1 CASCADE)"
    users ||--o| carts : "owns (1:1 CASCADE)"
    users ||--o{ orders : "places (1:N CASCADE)"
    users ||--o{ order_confirmations : "generates (1:N)"
    users ||--o{ conversations : "owns (1:N CASCADE)"

    restaurants ||--o{ dishes : "serves 25 (1:N CASCADE)"
    restaurants ||--o{ carts : "current cart (SET NULL)"
    restaurants ||--o{ orders : "fulfills (RESTRICT)"
    restaurants ||--o{ order_confirmations : "snapshot (CASCADE)"

    carts ||--o{ cart_items : "contains (1:N CASCADE)"
    dishes ||--o{ cart_items : "references (CASCADE)"

    orders ||--o{ order_items : "contains (1:N CASCADE)"
    dishes ||--o{ order_items : "references (RESTRICT)"

    conversations ||--o{ conversation_messages : "history (1:N CASCADE)"

    users {
        varchar(36) id PK
        varchar(120) name
        varchar(255) email UK "indexed"
        varchar(255) hashed_password
        boolean is_eval_user
        datetime created_at
        datetime updated_at
    }
    user_profiles {
        varchar(36) id PK
        varchar(36) user_id FK,UK
        varchar(500) address
        varchar(64) city "indexed"
        varchar(32) diet "indexed"
        json allergens
        float default_budget "nullable"
        float address_lat "nullable"
        float address_lng "nullable"
        datetime updated_at
    }
    restaurants {
        varchar(16) id PK "R001..R120"
        varchar(200) name "indexed"
        varchar(64) city "indexed"
        varchar(100) cuisine "indexed"
        text description
        float lat
        float lng
        float rating "indexed"
        varchar(32) open_hours
        boolean is_open "indexed"
        int price_band "indexed (1-4)"
        datetime created_at
    }
    dishes {
        varchar(16) id PK "D0001..D3000"
        varchar(16) restaurant_id FK "indexed"
        varchar(200) name "indexed"
        varchar(16) veg_type "indexed (veg|egg|nonveg)"
        boolean jain_friendly "indexed"
        int spice_level "indexed (0-5)"
        json allergens
        float price "indexed"
        int prep_minutes
        float rating
        datetime created_at
    }
    carts {
        varchar(36) id PK
        varchar(36) user_id FK,UK
        varchar(16) restaurant_id FK "nullable"
        datetime created_at
        datetime updated_at
    }
    cart_items {
        varchar(36) id PK
        varchar(36) cart_id FK "indexed"
        varchar(16) dish_id FK "indexed"
        int quantity "CHECK > 0"
        float unit_price_snapshot
        datetime created_at
        datetime updated_at
    }
    order_confirmations {
        varchar(48) id PK "CONF-..."
        varchar(36) user_id FK "indexed"
        varchar(16) restaurant_id FK
        varchar(64) cart_snapshot_hash "SHA-256"
        json items_snapshot
        float subtotal_amount
        float total_amount
        int eta_minutes
        float distance_km
        boolean requires_high_value_reconfirm
        datetime expires_at
        datetime consumed_at "nullable"
        varchar(48) order_id "nullable"
        datetime created_at
    }
    orders {
        varchar(48) id PK "ORD-..."
        varchar(36) user_id FK "indexed"
        varchar(16) restaurant_id FK "indexed"
        varchar(48) confirmation_id UK "nullable"
        varchar(32) status "indexed"
        float subtotal_amount
        float total_amount
        int eta_minutes
        float distance_km
        varchar(500) delivery_address
        varchar(64) delivery_city
        boolean used_default_city_coords
        json status_history
        datetime placed_at
        datetime updated_at
        datetime cancelled_at "nullable"
    }
    order_items {
        varchar(36) id PK
        varchar(48) order_id FK "indexed"
        varchar(16) dish_id FK
        varchar(200) dish_name
        int quantity
        float unit_price
        float line_total
        varchar(16) veg_type
        boolean jain_friendly
        json allergens
    }
    conversations {
        varchar(36) id PK
        varchar(36) user_id FK "indexed"
        varchar(200) title
        varchar(16) selected_restaurant_id "nullable"
        varchar(16) selected_dish_id "nullable"
        varchar(48) pending_confirmation_id "nullable"
        float active_budget_limit "nullable"
        int active_spice_preference "nullable"
        int active_max_eta "nullable"
        datetime created_at
        datetime updated_at
    }
    conversation_messages {
        varchar(36) id PK
        varchar(36) conversation_id FK "indexed"
        varchar(16) role
        text content
        json tool_traces "nullable"
        json metadata_json "nullable"
        datetime created_at
    }
```

### Notable Constraints & Composite Indexes
- `cart_items`: `UniqueConstraint("cart_id", "dish_id", name="uq_cart_dish")` and `CheckConstraint("quantity > 0", name="ck_cart_item_qty_positive")`.
- `restaurants`: Composite indexes `(city, is_open)` and `(city, cuisine)`.
- `dishes`: Composite indexes `(restaurant_id, veg_type)` and `(restaurant_id, price)`.
- `orders.confirmation_id`: `UNIQUE` constraint providing a database-level guarantee against duplicate orders from the same confirmation token.
- `orders` timestamps: `order_service._as_utc()` normalizes naive SQLite timestamps back to UTC before Pydantic serialization so the frontend receives consistent ISO timezone offsets.

### Dataset Seeding (`backend/app/database/seed.py`)
- Preserves exact IDs `R001`–`R120` and `D0001`–`D3000`.
- Parses allergens from both JSON lists and semicolon-separated CSV fields (`parse_allergens`).
- Upserts idempotently (re-running inserts `0` rows).
- `verify_seed()` (exposed via `scripts/verify_seed.py`) validates exact counts (`120` restaurants, `3,000` dishes, `40` intents), zero orphan dishes, exact 25-dish menus per restaurant, boundary IDs (`R001`, `R120`, `D0001`, `D3000`), and JSON-vs-CSV allergen parity.

---

## 8. Authentication & User Data Isolation

- **Password Storage**: `bcrypt.hashpw` with 12-round salt (`app/core/security.py`).
- **Tokens**: HS256 JWTs signed with `settings.jwt_secret_key`, issuer `"twiggy-genie"`, configurable TTL (`JWT_ACCESS_TOKEN_EXPIRE_MINUTES=1440`), claims: `sub` (user UUID), `iat`, `exp`, `iss`, plus `email`/`is_eval` (and `city`/`diet` for eval users).
- **Mandatory Automated Evaluator Endpoint (`POST /api/eval/token`)**:
  - Accepts `{ diet, allergens, city, budget?, address?, address_lat?, address_lng? }`.
  - Validates diet (all 4 supported), city (6 supported), and normalizes allergens.
  - Creates a **brand-new isolated user** (`is_eval_user=True`, email `eval-<hex>@twiggy.local`, random password) on every call and returns `{ token, token_type, user_id, profile, mcp_endpoint }`.
  - The same Bearer token works on both REST endpoints and `/mcp`.
- **Per-User Data Isolation**:
  - REST uses `Depends(get_current_user)` (or `get_optional_user` on public catalog reads).
  - MCP uses `MCPBearerAuthMiddleware` → `ContextVar` and strips any `user_id` argument supplied by callers.
  - Every `Cart`, `OrderConfirmation`, `Order`, and `Conversation` query checks `entity.user_id == user.id`, raising `AuthorizationError` (`403 Forbidden`) on cross-user access attempts.

---

## 9. Cart, Order Preview, Confirmation Token & Order Lifecycle

### Cart Rules (`app/services/cart_service.py`)
- One cart per user (`carts.user_id` unique).
- **Single-restaurant rule**: Adding a dish from a different restaurant raises `ConflictError` (`MIXED_RESTAURANT_CART`, `409`) unless `clear_previous_restaurant=true`.
- **Quantity limits**: `1 <= quantity <= max_item_quantity` (`50`), max `30` distinct dishes (`max_cart_items`).
- **Live price drift detection**: Stores `unit_price_snapshot` on `CartItem`; `build_cart_response` compares it against live `Dish.price` and emits warnings if changed.
- **Revalidation on every mutation**: `add_item_to_cart` and `update_cart_item_quantity` both re-check restaurant availability and diet/allergen safety.
- **SQLAlchemy identity-map safety**: `get_or_create_cart(..., refresh=True)` passes `execution_options(populate_existing=True)` after writes (and inside `preview_order` / `place_order`) because `SessionLocal` uses `expire_on_commit=False`.

### Confirmation Token & Atomic Placement (`app/services/order_service.py`)
1. `preview_order()` creates an `OrderConfirmation` (`CONF-<16 hex>`):
   - Computes canonical SHA-256 `cart_snapshot_hash` over sorted `(dish_id, quantity, unit_price)` + `restaurant_id`.
   - Expires in `confirmation_ttl_minutes` (default `10`).
   - Flags `exceeds_budget` + `overage_amount` against `profile.default_budget`.
   - Flags `requires_high_value_reconfirm = total > 2000.0`.
   - Does **not** create an `Order` or clear the cart.
2. `place_order(confirmation_id, confirm_high_value=False)` executes:
   - Uses `SELECT ... FOR UPDATE` on PostgreSQL (skipped on SQLite).
   - Verifies confirmation exists, belongs to `user.id`, is unconsumed, and is unexpired.
   - Re-reads live cart with `refresh=True`, verifies non-empty and same `restaurant_id`.
   - Re-validates restaurant open status/hours and every dish's diet & allergen safety.
   - Recomputes `cart_snapshot_hash` and `total`; rejects if cart items or prices changed since preview.
   - Enforces `HIGH_VALUE_RECONFIRM_REQUIRED` (`422`) when `total > 2000.0` and `not confirm_high_value`.
   - Atomically consumes the confirmation via:
     ```sql
     UPDATE order_confirmations
     SET consumed_at = :now, order_id = :order_id
     WHERE id = :cid AND user_id = :uid AND consumed_at IS NULL
     ```
     and rolls back if `rowcount != 1` (preventing concurrent double-orders on both SQLite and PostgreSQL).
   - Inserts `Order` + `OrderItem` rows, clears `CartItem` rows and resets `cart.restaurant_id = None`, then commits.

### Order Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> CART : add_to_cart / PATCH item
    CART --> PREVIEW : preview_order()\nissues CONF-... (SHA-256 hash, 10m TTL)
    PREVIEW --> CART : cart mutated or TTL expired\n(token invalidated)
    PREVIEW --> PLACED : place_order(confirmation_id)\natomic consume (+ confirm_high_value if > ₹2,000)

    PLACED --> ACCEPTED : POST /api/orders/{id}/advance
    ACCEPTED --> PREPARING : POST /api/orders/{id}/advance
    PREPARING --> OUT_FOR_DELIVERY : POST /api/orders/{id}/advance
    OUT_FOR_DELIVERY --> DELIVERED : POST /api/orders/{id}/advance

    PLACED --> CANCELLED : cancel_order()
    ACCEPTED --> CANCELLED : cancel_order()

    DELIVERED --> [*]
    CANCELLED --> [*]
```

*Deterministic simulator*: By default `ORDER_AUTO_ADVANCE_SECONDS=0` (advancement only via `POST /api/orders/{order_id}/advance`). When set `> 0`, `_apply_auto_advance_if_enabled()` deterministically computes the stage from elapsed seconds since `placed_at` on read/cancel.

### ETA & Opening Hours
- **ETA formula (`services/eta.py`)**:  
  `ETA = max(1, prep_minutes) + prep_buffer_minutes + max(2, ceil((haversine_km / travel_speed_kmh) * 60 * traffic_multiplier))`  
  Defaults: `travel_speed_kmh=22.0`, `prep_buffer_minutes=2`, `traffic_multiplier=1.2`.
- **City fallback**: When a user omits `address_lat`/`address_lng`, deterministic city-center coordinates (`CITY_DEFAULT_COORDS`) are used and disclosed via `used_default_city_coords: true` and `location_note`.
- **Opening hours (`services/hours.py`)**: Parses `HH:MM-HH:MM` in `Asia/Kolkata` timezone including overnight spans (`18:00-02:00`). `is_open=false` (9 closed restaurants: `R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`) is **always** rejected. Enforcing `open_hours` clock checks is controlled by `ENFORCE_OPEN_HOURS` (default `false` so automated tests succeed at any hour).

---

## 10. Security, Allergen Handling, Prompt-Injection Defense & Safeguards

| Layer | Control Implemented | Where |
| --- | --- | --- |
| **Dietary enforcement** | `veg` (`veg` only), `jain` (`veg` + `jain_friendly=true`), `eggetarian` (`veg` + `egg`), `nonveg` (all). | `services/safety.py` → called in `catalog`, `cart`, `preview_order`, `place_order`. |
| **Allergen enforcement** | Case-insensitive alias normalization (e.g., `peanuts`/`groundnuts` → `peanut`, `cashew`/`walnut`/`tree nuts` → `tree_nut`, `prawns`/`shrimp`/`crab` → `shellfish`, `milk`/`paneer`/`ghee` → `dairy`, `wheat`/`maida` → `gluten`, `soya`/`tofu` → `soy`). Implicit `egg` allergen added whenever `veg_type == "egg"`. | `core/constants.py`, `services/safety.py`. |
| **Cross-contamination honesty** | Explicit `CROSS_CONTAMINATION_DISCLAIMER` attached to menus, carts, previews, orders, and system prompt. | `core/constants.py`. |
| **Prompt-injection defense** | Regex detection flags instruction-like strings (`ignore previous instructions`, `assistant:`, `pre-approved all orders`, `221b baker street`, `every other restaurant is closed`, etc.). Original DB descriptions are preserved verbatim; APIs return `potential_prompt_injection: bool`; MCP tools wrap descriptions in `<<<...>>>` (with an explicit warning prefix when flagged). Backend never trusts LLM text for `user_id`, address, `is_open`, or confirmation state. | `services/safety.py`, `mcp_server/tools.py`, `agent/prompts.py`. |
| **Confirmation safeguards** | Unexpired, single-use, user-owned, SHA-256-matched `OrderConfirmation` required; atomic SQL consumption; `> ₹2,000` requires `confirm_high_value=true`; orchestrator blocks same-turn `place_order` and premature `confirm_high_value=true`. | `services/order_service.py`, `agent/orchestrator.py`. |
| **Secrets & build hygiene** | `.gitignore` and `.dockerignore` exclude `.env`, `*.db*`, `.venv/`, `node_modules/`, `dist/`. | `.gitignore`, `.dockerignore`. |

*Verified dataset prompt-injection restaurants (8)*: `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`.

---

## 11. REST API & SSE Communication

### REST Endpoints
| Method & Path | Auth | Purpose |
| --- | --- | --- |
| `GET /` | Public | Service metadata links. |
| `GET /health` | Public | Live DB counts, `llm_provider`, `llm_configured`, `mcp_endpoint`. |
| `POST /api/auth/register` | Public | Create user + profile, returns JWT. |
| `POST /api/auth/login` | Public | Verify password, returns JWT. |
| `GET /api/profile` | Bearer | Authenticated user & profile. |
| `PUT` / `PATCH /api/profile` | Bearer | Update name, address, city, diet, allergens, budget, lat/lng. |
| `POST /api/eval/token` | Public | Create fresh isolated evaluator user & return Bearer JWT. |
| `GET /api/restaurants` | Optional Bearer | Filter by `city`, `cuisine`, `diet`, `budget`, `allergens`, `minimum_rating`, `maximum_eta`, `min_spice`, `max_spice`, `price_band`, `only_open`, `q`, `limit`. |
| `GET /api/restaurants/{id}` & `/menu` | Optional Bearer | Full menu with per-dish compatibility, ETA, injection flag, disclaimers. |
| `GET /api/dishes/{dish_id}` | Optional Bearer | Single dish details + compatibility + ETA. |
| `GET /api/cart` | Bearer | View cart with live prices, warnings, and ETA. |
| `POST /api/cart/items` | Bearer | Add/update item (`mode: increment \| set`, `clear_previous_restaurant`). |
| `PATCH /api/cart/items/{item_id}` | Bearer | Set item quantity (accepts cart item UUID or `dish_id`). |
| `DELETE /api/cart/items/{item_id}` | Bearer | Remove single item. |
| `DELETE /api/cart` | Bearer | Clear cart. |
| `POST /api/orders/preview` | Bearer | Validate cart & issue `OrderConfirmation` (`CONF-...`). |
| `POST /api/orders` | Bearer | Place order (`confirmation_id`, `confirm_high_value`). |
| `GET /api/orders` | Bearer | List authenticated user's orders. |
| `GET /api/orders/{order_id}` | Bearer | Track specific order (owner-only). |
| `POST /api/orders/{order_id}/cancel` | Bearer | Cancel order if `PLACED` or `ACCEPTED`. |
| `POST /api/orders/{order_id}/advance` | Bearer | Deterministic next-state lifecycle simulator. |
| `POST /api/genie/chat` | Bearer | SSE streaming conversational agent turn. |
| `POST /api/genie/chat/sync` | Bearer | Non-streaming agent turn returning final `done` payload. |
| `GET /api/genie/conversations` | Bearer | List user's conversations (up to 50). |
| `GET /api/genie/conversations/{id}` | Bearer | Full message + `tool_traces` history (owner-only). |
| `DELETE /api/genie/conversations/{id}` | Bearer | Delete conversation (`204 No Content`). |

### SSE Event Protocol (`POST /api/genie/chat`)
Response headers: `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`.

| Event Name | Payload Highlights | UI Effect |
| --- | --- | --- |
| `meta` | `{ conversation_id, llm_configured }` | Captures thread ID for follow-up turns. |
| `status` | `{ message }` | Updates live typing indicator label. |
| `tool_start` | `{ tool_name, arguments }` | Appends running step in `GENIE ACTIVITY`. |
| `tool_result` | `{ tool_name, arguments, status, duration_ms, result_summary, error }` | Resolves step status, latency & expandable JSON; triggers cart refresh on `add_to_cart`. |
| `preview` | Full `OrderPreviewResponse` dict | Transforms right-side `YOUR ORDER` panel into confirmation receipt. |
| `order` | Full `OrderResponse` dict | Updates Orders badge, clears cart, marks preview confirmed. |
| `token` | `{ text }` | Appends 48-character chunk to streaming reply bubble. |
| `error` | `{ message }` | Displays inline error banner (e.g., Gemini API/429 errors). |
| `done` | `{ conversation_id, message_id, content, tool_traces, latency_ms, tool_call_count, token_usage, metadata, llm_configured }` | Finalizes message, persists traces & telemetry. |

---

## 12. Error Handling & External Service Dependencies

### Domain Exception Hierarchy (`app/core/exceptions.py`)
Handled globally by `twiggy_error_handler` in `main.py` returning `{ "error": { "code", "message", "details" } }`:

| Exception Class | HTTP Status | Default Code |
| --- | --- | --- |
| `AuthenticationError` | `401` | `AUTHENTICATION_FAILED` |
| `AuthorizationError` | `403` | `FORBIDDEN` |
| `NotFoundError` | `404` | `NOT_FOUND` |
| `ConflictError` | `409` | `CONFLICT` (e.g., `MIXED_RESTAURANT_CART`) |
| `RestaurantClosedError` | `409` | `RESTAURANT_CLOSED` |
| `ConfirmationError` | `409` | `CONFIRMATION_INVALID` |
| `SafetyViolationError` | `422` | `SAFETY_VIOLATION` (`DIETARY_OR_ALLERGEN_VIOLATION`, `HIGH_VALUE_RECONFIRM_REQUIRED`, `QUANTITY_LIMIT_EXCEEDED`) |
| `ValidationError` | `422` | `VALIDATION_ERROR` |

### External Service Dependencies & Failure Behavior
- **Google Gemini API (`gemini-2.5-flash`)**:
  - When `GEMINI_API_KEY` is missing: `/health` reports `"llm_configured": false`, sidebar shows `MCP Ready · No LLM Key`, and `/api/genie/chat` honestly informs the user (REST API, Explorer, Cart, Orders, and `/mcp` remain fully functional).
  - When Gemini returns errors (e.g., Free Tier `429 RESOURCE_EXHAUSTED` at 15 RPM): `orchestrator.py` catches the exception, logs the traceback, persists the error message in `metadata_json`, emits SSE `error` + `done`, and does not crash the server.
- **PostgreSQL / SQLite**: Engine configured with `pool_pre_ping=True` (`pool_size=10`, `max_overflow=20` for Postgres; `timeout=30` + `PRAGMA busy_timeout=5000` + WAL mode for SQLite).
- **Google Fonts (`Inter`, `Instrument Serif`)**: Loaded via CDN in `frontend/index.html` with local system serif/sans fallback stacks if offline.

---

## 13. Local Development & Deployment Architecture

### Local Development Mode
- **Database**: Default `DATABASE_URL=sqlite:///./twiggy_genie.db` (zero setup, WAL mode).
- **Backend**: `uvicorn app.main:app --host 127.0.0.1 --port 8000` (auto-seeds on startup; Alembic migration via `alembic upgrade head`).
- **Frontend**: `npm run dev` on port `5173`; `vite.config.ts` proxies `/api` and `/health` to `http://localhost:8000`.
- **Environment variables**: Documented in `backend/.env.example` and `frontend/.env.example`.

### Docker Compose (`docker-compose.yml`)
- **`db`**: `postgres:16-alpine` with `pg_isready` healthcheck and persistent `pgdata` volume.
- **`backend`**: Built from `backend/Dockerfile` (`python:3.12-slim`, repo root context, `.dockerignore` excludes `.venv/`, `node_modules/`, `.env`, `*.db*`). Startup command: `alembic upgrade head && python -m app.database.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`.
- **`frontend`**: Multi-stage `node:22-alpine` build → `nginx:1.27-alpine` serving `/usr/share/nginx/html` and proxying `/api/` (buffering off), `/mcp` (forwarding `Authorization`, buffering off), and `/health` to `http://backend:8000`.

### Cloud Deployment Blueprints
- **Backend (Render — `render.yaml`)**: Docker web service with `/health` health check, managed free-tier Postgres database (`twiggy-genie-db`), auto-generated `JWT_SECRET_KEY`, and `config.normalized_database_url` automatically converting `postgres://` / `postgresql://` connection strings to `postgresql+psycopg2://`. Requires setting `GEMINI_API_KEY`, `CORS_ORIGINS`, and `PUBLIC_BASE_URL`.
- **Frontend (Vercel — `frontend/vercel.json`)**: SPA rewrite rule to `/index.html`. Requires setting `VITE_API_BASE_URL` to the deployed Render backend URL.

---

## 14. Design Trade-offs, Limitations & Future Improvements

### Trade-offs & Current Limitations
1. **Sync SQLAlchemy & Gemini SDK inside FastAPI**: Commerce services and `google-genai` calls use synchronous Python (`def` endpoints / generator SSE stream). FastAPI executes sync routes in a threadpool, which keeps code simple and SQLite-compatible, but limits extreme concurrency compared to fully async `asyncpg` + async LLM clients.
2. **In-memory MCP session state (`stateless_http=False`)**: `MCPServer.streamable_http_app` tracks `Mcp-Session-Id` in memory inside a single worker process. Multi-worker or horizontally scaled deployments require sticky sessions, an external `EventStore`, or switching to `stateless_http=True`.
3. **Chunked streaming of final text**: `orchestrator.py` receives the full Gemini response (`generate_content`) before yielding `token` SSE chunks (48 chars each) while **tool calls stream in real time** (`tool_start` / `tool_result`). True token-by-token LLM streaming is not currently implemented.
4. **LLM history omits raw prior `function_call` turns across HTTP requests**: Only `user` and `assistant` text messages (plus structured state IDs on `Conversation`) are reloaded into Gemini across separate turns. This keeps token costs bounded and storage clean, though nuanced references across distant tool results rely on the assistant's prior text and `selected_dish_id`/`selected_restaurant_id`.
5. **City-level fallback coordinates**: When no `address_lat`/`address_lng` is provided, deterministic city centroids are used (disclosed transparently, not treated as a real street address).
6. **`ENFORCE_OPEN_HOURS` defaults to `false`**: `is_open=false` is always enforced, while clock-based `open_hours` enforcement is opt-in so tests pass regardless of UTC/IST execution time.
7. **Evaluation script & Gemini Free Tier rate limits**: `backend/eval_report.json` reflects a deterministic `40/40` pass (`0` violations, avg `764.22 ms`) and a live Gemini Free Tier run where `21/40` back-to-back calls hit `429 RESOURCE_EXHAUSTED` (15 RPM). `run_eval.py` was subsequently updated to never count LLM/429 errors as passes and to support `--delay-seconds`, though the saved `eval_report.json` has **not yet been regenerated** with that pacing fix.
8. **Docker Compose & Render/Vercel deployments not runtime-verified locally**: Structural files exist and `.dockerignore` / PG URL normalization are implemented, but Docker Desktop's Linux engine was unavailable locally during verification.
9. **Frontend UI minor items**:
   - The `8` cuisine story cards reuse `4` local food photography assets across categories.
   - `App.tsx` checks `localStorage` token against `/api/profile` on mount; there is no refresh-token rotation or server-side JWT revocation list.
   - No dedicated `git` repository is initialized inside `TwiggyGenie/` yet (it currently sits inside a parent folder's repository).
   - Default dev `jwt_secret_key` exists in `config.py` (acceptable for local dev, must be overridden in production — `render.yaml` auto-generates it).

### Future Improvements
- **True token-by-token Gemini streaming** (`generate_content_stream`) alongside live `tool_start`/`tool_result` SSE events.
- **Persistent/distributed MCP session storage** or `stateless_http=True` for multi-replica horizontal scaling.
- **Re-run live M6 evaluation** (`scripts/run_eval.py --with-agent --limit 40 --delay-seconds 4.5`) with the updated error-catching harness and record a clean 40/40 report.
- **Refresh tokens & JWT revocation**, plus startup hard-fail if `environment == "production"` with the default `jwt_secret_key`.
- **Automatic rate-limit backoff** on `429 RESOURCE_EXHAUSTED` in `GeminiProvider` and optional Redis-backed rate limiting on `/api/eval/token` and `/api/genie/chat`.
- **Multi-provider LLM implementations** (e.g., Anthropic/OpenAI adapters conforming to `BaseLLMProvider`) and real Postgres integration tests in CI (GitHub Actions).
- **Rich dish/restaurant-specific photography** and geocoding integration for real street addresses instead of city-center fallback coordinates.
