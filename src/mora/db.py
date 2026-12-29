"""Acceso a datos con un único esquema para SQLite (desarrollo/tests) y PostgreSQL (Supabase).

Las consultas se escriben con placeholders `?`; el adaptador los traduce a `%s` para psycopg.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from .config import Settings

SCHEMA = Path(__file__).with_name("schema.sql")
TABLAS_SEED = ["clientes", "leads", "servicios", "presupuestos", "facturas", "cobros", "obras", "hitos",
               "eventos", "posts"]


class Database:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.RLock()
        if settings.es_postgres:
            self.kind = "postgres"
            self._conn = self._conectar_pg()
        else:
            self.kind = "sqlite"
            settings.runtime_dir.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(settings.sqlite_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row

    def _conectar_pg(self):
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(self.settings.database_url, autocommit=True, row_factory=dict_row, connect_timeout=15)

    def _run(self, sql: str, params: tuple):
        """Ejecuta; si Postgres cortó la conexión (Neon apaga la base cuando nadie la usa), reconecta y reintenta
        una vez. Es seguro: con la conexión ya muerta la sentencia no llegó a ejecutarse."""
        try:
            return self._conn.execute(self._sql(sql), params)
        except Exception as exc:
            if self.kind != "postgres" or not (self._conn.closed or self._conn.broken):
                raise
            import logging

            logging.getLogger("mora.db").warning("conexión a Postgres perdida (%s): reconectando", type(exc).__name__)
            self._conn = self._conectar_pg()
            return self._conn.execute(self._sql(sql), params)

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.kind == "postgres" else sql

    def query(self, sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
        with self._lock:
            cur = self._run(sql, tuple(params))
            return [dict(r) for r in cur.fetchall()]

    def one(self, sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: tuple | list = ()) -> int:
        with self._lock:
            cur = self._run(sql, tuple(params))
            if self.kind == "sqlite":
                self._conn.commit()
            return cur.rowcount

    def insert(self, tabla: str, fila: dict[str, Any], on_conflict_nothing: bool = False) -> int:
        cols = list(fila)
        vals = [json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for v in fila.values()]
        sql = f"INSERT INTO {tabla} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
        if on_conflict_nothing:
            sql += " ON CONFLICT DO NOTHING"
        return self.execute(sql, vals)

    def init_schema(self) -> None:
        for stmt in SCHEMA.read_text(encoding="utf-8").split(";"):
            stmt = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
            if stmt:
                self.execute(stmt)
        self._migrar()

    # Columnas agregadas después de la primera versión: CREATE TABLE IF NOT EXISTS no las suma a una base
    # existente (por ejemplo la de producción en Neon), así que se agregan acá si faltan.
    COLUMNAS_NUEVAS = [("posts", "pieza_id", "TEXT")]

    def _columnas(self, tabla: str) -> set[str]:
        if self.kind == "sqlite":
            return {r["name"] for r in self.query(f"PRAGMA table_info({tabla})")}
        return {r["column_name"] for r in self.query(
            "SELECT column_name FROM information_schema.columns WHERE table_name=? AND table_schema=current_schema()", (tabla,))}

    def _migrar(self) -> None:
        for tabla, col, tipo in self.COLUMNAS_NUEVAS:
            if col not in self._columnas(tabla):
                self.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {tipo}")

    def seed(self, seed_dir: Path) -> None:
        """Carga datos de ejemplo solo si las tablas están vacías (idempotente)."""
        for tabla in TABLAS_SEED:
            path = seed_dir / f"{tabla}.json"
            if not path.exists() or self.one(f"SELECT COUNT(*) AS n FROM {tabla}")["n"]:
                continue
            for fila in json.loads(path.read_text(encoding="utf-8")):
                self.insert(tabla, fila, on_conflict_nothing=True)

    def reset(self) -> None:
        for tabla in TABLAS_SEED + ["mensajes_salientes", "efectos", "conversaciones", "auditoria",
                                    "comprobantes_fiscales", "mock_proveedor_emitidos", "piezas"]:
            self.execute(f"DELETE FROM {tabla}")
