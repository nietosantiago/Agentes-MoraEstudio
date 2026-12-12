"""Proveedor Gemini: structured output + validación Pydantic + un retry de validación."""
from __future__ import annotations

import os
import threading
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from ..tracing import report_espera_cuota, report_usage
from .base import LLMError

T = TypeVar("T", bound=BaseModel)


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, temperature: float = 0.2, max_retries: int = 1):
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_retries = max_retries

    TRANSITORIOS = {429, 500, 503}

    _lock = threading.Lock()
    _ultima = 0.0

    def _esperar_turno(self) -> None:
        """Limita las llamadas por minuto (MORA_GEMINI_RPM) para no agotar la cuota; compartido entre hilos."""
        rpm = float(os.getenv("MORA_GEMINI_RPM", "0") or 0)
        if rpm <= 0:
            return
        with GeminiProvider._lock:
            espera = GeminiProvider._ultima + 60.0 / rpm - time.monotonic()
            if espera > 0:
                time.sleep(espera)
                report_espera_cuota(espera)
            GeminiProvider._ultima = time.monotonic()

    def _llamar(self, types, system: str, prompt: str, schema):
        """Reintento acotado (3, con espera 2/4/8 s) solo para errores transitorios (429/500/503).
        Una llamada al LLM no tiene efectos, así que reintentarla es seguro."""
        espera = 2.0
        for intento in range(4):
            self._esperar_turno()
            try:
                return self._client.models.generate_content(
                    model=self.model, contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system, temperature=self.temperature,
                        response_mime_type="application/json", response_schema=schema),
                )
            except Exception as exc:
                code = getattr(exc, "code", None)
                if code in self.TRANSITORIOS and intento < 3:
                    time.sleep(espera)
                    espera *= 2
                    continue
                raise LLMError(f"Gemini falló: {type(exc).__name__} {code or ''}".strip()) from exc

    def generate_structured(self, *, system: str, prompt: str, schema: type[T]) -> T:
        from google.genai import types

        last: Exception | None = None
        for _ in range(self.max_retries + 1):
            resp = self._llamar(types, system, prompt, schema)
            u = getattr(resp, "usage_metadata", None)
            report_usage(self.model, getattr(u, "prompt_token_count", 0) or 0,
                         getattr(u, "candidates_token_count", 0) or 0)
            try:
                return schema.model_validate_json(resp.text or "")
            except ValidationError as exc:
                last = exc
        raise LLMError(f"Salida inválida de Gemini tras reintento: {last}")
