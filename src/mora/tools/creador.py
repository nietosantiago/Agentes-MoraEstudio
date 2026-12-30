"""Tools del agente creador de contenido: escribe la pieza completa y la guarda en la biblioteca.

Frontera con contenidos: el creador ESCRIBE (cómo se dice: texto, guion, variantes, brief visual);
contenidos PLANIFICA (qué y cuándo se publica: calendario y programación). Guardar una pieza no publica
nada: queda en la biblioteca como borrador aprobado, y contenidos la puede programar después.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class SinArgs(BaseModel):
    pass


def estilo_visual(ctx, a) -> dict:
    """Paleta, materiales y fotografía de la marca: base del brief para la diseñadora gráfica."""
    return {"estilo": ctx.marca.reference("estilo_visual.md")}


class PiezasArgs(BaseModel):
    estado: Literal["aprobada", "programada", "todas"] = "todas"
    limite: int = Field(default=10, ge=1, le=50)


def piezas_guardadas(ctx, a: PiezasArgs) -> dict:
    sql, params = "SELECT id, creada, red, formato, pilar, tema, obra_id, titulo, estado FROM piezas", []
    if a.estado != "todas":
        sql += " WHERE estado=?"
        params.append(a.estado)
    return {"piezas": ctx.db.query(sql + " ORDER BY creada DESC LIMIT ?", (*params, a.limite))}


class Bloque(BaseModel):
    """Una slide de carrusel, una escena de reel o un cuadro de historia."""
    orden: int = Field(ge=1, le=12)
    texto_en_pantalla: str = Field(min_length=2, max_length=200)
    indicacion: str = Field(default="", max_length=300, description="qué se ve o se graba en ese bloque")


class GuardarPiezaArgs(BaseModel):
    red: Literal["instagram", "facebook", "tiktok"] = "instagram"
    formato: Literal["carrusel", "reel", "foto", "historia"]
    pilar: str = Field(min_length=3, max_length=40)
    tema: str = Field(min_length=3, max_length=160)
    titulo: str = Field(min_length=3, max_length=120, description="nombre corto de la pieza para la biblioteca")
    texto: str = Field(min_length=40, max_length=2200, description="caption completo, con el tono de la marca")
    variante: str = Field(default="", max_length=1000, description="versión alternativa más corta del caption")
    hashtags: str = Field(default="", max_length=300)
    guion: list[Bloque] = Field(default_factory=list, max_length=12,
                                description="slides (carrusel), escenas (reel) o cuadros (historia); vacío para foto")
    brief_visual: str = Field(min_length=20, max_length=1500,
                              description="brief en TEXTO para la diseñadora gráfica (no se generan imágenes)")
    obra_id: str | None = None


def pre_guardar_pieza(ctx, a: GuardarPiezaArgs) -> None:
    if a.obra_id:
        o = ctx.db.one("SELECT publicable FROM obras WHERE id=?", (a.obra_id,))
        if not o:
            raise ValueError(f"obra inexistente: {a.obra_id}")
        if not o["publicable"]:
            raise ValueError(f"la obra {a.obra_id} no tiene permiso del cliente para mostrarse en redes")
    minimo = {"carrusel": 5, "reel": 4, "historia": 3}.get(a.formato, 0)
    if len(a.guion) < minimo:
        raise ValueError(f"un {a.formato} necesita al menos {minimo} bloques en el guion (tiene {len(a.guion)})")


def guardar_pieza(ctx, a: GuardarPiezaArgs) -> dict:
    n = (ctx.db.one("SELECT COUNT(*) AS n FROM piezas") or {"n": 0})["n"] + 1
    pid = f"PZA-{ctx.hoy.strftime('%Y%m%d')}-{n:03d}"
    fila = a.model_dump(mode="json")
    fila["guion"] = json.dumps(fila["guion"], ensure_ascii=False)
    ctx.db.insert("piezas", {**fila, "id": pid, "estado": "aprobada",
                             "creada": datetime.now().isoformat(timespec="seconds")})
    return {"pieza_id": pid, "nota": "guardada en la biblioteca: no se publicó nada"}
