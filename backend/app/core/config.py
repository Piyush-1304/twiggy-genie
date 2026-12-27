from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Twiggy Genie API"
    environment: str = "development"
    debug: bool = False

    # Database
    database_url: str = "sqlite:///./twiggy_genie.db"

    # Security / JWT
    jwt_secret_key: str = "twiggy-genie-dev-secret-change-in-production-9f8e7d6c5b4a"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Dataset
    dataset_dir: str = ""

    # ETA calculation
    travel_speed_kmh: float = 22.0
    prep_buffer_minutes: int = 2
    traffic_multiplier: float = 1.2

    # Restaurant hours
    enforce_open_hours: bool = False
    business_timezone: str = "Asia/Kolkata"

    # Confirmation & safety thresholds
    confirmation_ttl_minutes: int = 10
    high_value_order_threshold: float = 2000.0
    max_item_quantity: int = 50
    max_cart_items: int = 30

    # Order simulator (0 = strictly manual deterministic advancement)
    order_auto_advance_seconds: int = 0

    # AI Agent / LLM provider
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Public metadata
    public_base_url: str = "http://localhost:8000"

    @property
    def normalized_database_url(self) -> str:
        url = (self.database_url or "").strip()
        # Normalize Render/Heroku postgres:// and plain postgresql:// to SQLAlchemy + psycopg2 dialect
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    def resolve_dataset_dir(self) -> Path:
        candidates: list[Path] = []
        if self.dataset_dir:
            candidates.append(Path(self.dataset_dir))
        backend_root = Path(__file__).resolve().parents[2]
        repo_root = backend_root.parent
        candidates.extend(
            [
                repo_root / "data" / "twiggy_genie_v1",
                backend_root / "data" / "twiggy_genie_v1",
                Path("/app/data/twiggy_genie_v1"),
                Path("data/twiggy_genie_v1"),
            ]
        )
        for path in candidates:
            if (path / "restaurants.json").is_file() and (path / "dishes.json").is_file():
                return path.resolve()
        raise FileNotFoundError(
            "Dataset directory containing restaurants.json and dishes.json not found. "
            f"Checked: {[str(p) for p in candidates]}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
