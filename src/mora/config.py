"""Configuración centralizada: secretos y parámetros fuera del código."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    llm: str = "local"                       # "local" (reglas, sin API key) | "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    # Precios por 1M tokens para estimar costo (configurables: verificar la lista vigente de Google)
    precio_input_1m_usd: float = 0.30
    precio_output_1m_usd: float = 2.50
    umbral_router: float = 0.60              # debajo de esto el router pregunta en vez de adivinar
    database_url: str = ""                   # vacío = SQLite local; postgresql://... = Postgres/Supabase
    hoy: date = field(default_factory=date.today)
    runtime_dir: Path = ROOT / "data" / "runtime"
    seed_dir: Path = ROOT / "data" / "seed"
    skills_dir: Path = ROOT / "skills"
    # Facturación: "mock" (simulada) | "arca" (homologación real; rutas a archivos locales, nunca contenidos)
    facturacion: str = "mock"
    arca_ambiente: str = "homologacion"
    arca_cuit: str = ""
    arca_cert: str = ""
    arca_key: str = ""
    arca_pto_vta: int = 1
    # Acceso: con auth=True la consola y la API piden usuario y contraseña (usuarios por `mora usuario-crear`)
    auth: bool = False
    cookie_secure: bool = False              # True detrás de HTTPS (siempre en producción)
    sesion_horas: float = 12
    # "produccion" apaga lo de demo y evaluación, no carga datos de ejemplo y exige MORA_AUTH=1
    entorno: str = "desarrollo"

    @property
    def produccion(self) -> bool:
        return self.entorno == "produccion"

    @property
    def es_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://"))

    @property
    def sqlite_path(self) -> Path:
        return self.runtime_dir / "estudio.sqlite"


def _si(v: str) -> bool:
    return v.strip().lower() in ("1", "true", "si", "sí", "yes", "on")


def load_settings(**overrides) -> Settings:
    load_dotenv(ROOT / ".env")
    entorno = (os.getenv("MORA_ENTORNO") or "desarrollo").strip().lower()
    entorno = "produccion" if entorno in ("produccion", "producción", "production", "prod") else "desarrollo"
    hoy = "" if entorno == "produccion" else (os.getenv("MORA_HOY") or "")  # en producción la fecha es siempre la real
    secure = os.getenv("MORA_COOKIE_SECURE")
    runtime = os.getenv("MORA_RUNTIME_DIR") or "data/runtime"
    values = dict(
        llm=os.getenv("MORA_LLM", "local"),
        gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
        gemini_model=os.getenv("MORA_GEMINI_MODEL", "gemini-3.5-flash-lite"),
        precio_input_1m_usd=float(os.getenv("MORA_PRECIO_INPUT_1M_USD", "0.30")),
        precio_output_1m_usd=float(os.getenv("MORA_PRECIO_OUTPUT_1M_USD", "2.50")),
        umbral_router=float(os.getenv("MORA_UMBRAL_ROUTER", "0.60")),
        database_url=os.getenv("MORA_DATABASE_URL", ""),
        hoy=date.fromisoformat(hoy) if hoy else date.today(),
        runtime_dir=Path(runtime) if Path(runtime).is_absolute() else ROOT / runtime,
        facturacion=os.getenv("MORA_FACTURACION", "mock").strip().lower() or "mock",
        arca_ambiente=os.getenv("MORA_ARCA_AMBIENTE", "homologacion").strip().lower(),
        arca_cuit="".join(c for c in os.getenv("MORA_ARCA_CUIT", "") if c.isdigit()),
        arca_cert=os.getenv("MORA_ARCA_CERT", "").strip().strip('"'),
        arca_key=os.getenv("MORA_ARCA_KEY", "").strip().strip('"'),
        arca_pto_vta=int(os.getenv("MORA_ARCA_PTO_VTA", "1") or 1),
        auth=_si(os.getenv("MORA_AUTH", "")),
        cookie_secure=_si(secure) if secure not in (None, "") else entorno == "produccion",
        entorno=entorno,
        sesion_horas=float(os.getenv("MORA_SESION_HORAS", "12") or 12),
    )
    values.update(overrides)
    return Settings(**values)
