FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml README.md ./
COPY src ./src
COPY skills ./skills
COPY data/seed ./data/seed
COPY eval ./eval
# Instalación editable: el paquete queda en /app/src y encuentra skills/, data/seed y eval/ al lado.
RUN pip install --no-cache-dir -e .
EXPOSE 8000
# Render (y otros hostings) indican el puerto en $PORT. --proxy-headers: la IP real del visitante
# llega detrás del proxy HTTPS del hosting (la usa el límite de intentos de ingreso).
CMD ["sh", "-c", "exec uvicorn mora.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
