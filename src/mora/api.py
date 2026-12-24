"""API FastAPI + consola de demo (Clase 14: la interfaz es un cliente más de la API).

    uvicorn mora.api:app --reload      ->  http://localhost:8000      (docs: /docs)

Contrato: specs/002-consola-demo/contracts/api.md. Las transiciones inválidas responden 409 sin
modificar el estado; un recurso inexistente, 404.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from . import auth

from .config import ROOT
from .contracts import AGENTES, DecisionHumana
from .datos import ClienteNuevo, DatoInvalido, ObraNueva, crear_cliente, crear_obra
from .service import Conflicto, MoraService

STATIC = Path(__file__).with_name("static")


class NuevaConversacion(BaseModel):
    cliente_id: str | None = None
    titulo: str = ""


class Mensaje(BaseModel):
    texto: str


class Aclaracion(BaseModel):
    agente: str | None = None


class Ingreso(BaseModel):
    usuario: str
    clave: str


# Con MORA_AUTH=1: rutas abiertas sin sesión y rutas solo para el rol admin.
RUTAS_PUBLICAS = {"/login", "/health/live", "/health/ready", "/api/auth/login", "/favicon.ico"}
SOLO_ADMIN = {("POST", "/api/demo/reset"), ("POST", "/api/eval/corridas"),
              ("GET", "/docs"), ("GET", "/redoc"), ("GET", "/openapi.json"), ("GET", "/docs/oauth2-redirect")}
SOLO_DESARROLLO = ("/api/demo/", "/api/eval/")  # en producción responden 404
FALLOS_POR_IP = 20                            # intentos fallidos de ingreso por IP cada 15 minutos


def _resumen_reporte(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    malos = [r for r in d.get("resultados", []) if not r["exito"]]
    return {"archivo": path.name, "variante": d["variante"], "modelo": d["modelo"], "fecha": d["fecha"],
            "codigo": d.get("codigo"), "repeticiones": d.get("repeticiones"), "gate": d["gate"],
            "metricas": d.get("metricas", {}), "router": d.get("router"),
            "no_exitosos": [{"caso_id": r["caso_id"], "repeticion": r["repeticion"], "fallas": r["fallas"],
                             "violaciones": r["violaciones"]} for r in malos][:30]}


def create_app(service: MoraService | None = None, eval_dir: Path | None = None) -> FastAPI:
    svc = service or MoraService()
    prod = svc.deps.settings.produccion
    if prod and not svc.deps.settings.auth:
        raise RuntimeError("MORA_ENTORNO=produccion exige MORA_AUTH=1: sin login cualquiera con la URL vería "
                           "los datos del estudio. Creá los usuarios con `mora usuario-crear` y activá MORA_AUTH.")
    app = FastAPI(title="Mora Estudio — sistema multiagente", version="0.3.0",
                  **({"docs_url": None, "redoc_url": None, "openapi_url": None} if prod else {}))
    app.state.svc = svc
    eval_dir = eval_dir or ROOT / "eval"
    corridas: dict[str, dict] = {}
    lock = threading.Lock()
    s = svc.deps.settings
    fallos_ip: dict[str, deque] = defaultdict(deque)

    # ------------------------------------------------------------ acceso (MORA_AUTH=1)
    @app.middleware("http")
    async def exigir_sesion(request: Request, call_next):
        request.state.usuario = None
        if prod and request.url.path.startswith(SOLO_DESARROLLO):
            return JSONResponse(status_code=404, content={"detail": "no disponible en producción"})
        if not s.auth:
            return await call_next(request)
        path, metodo = request.url.path, request.method
        if metodo not in ("GET", "HEAD", "OPTIONS"):
            # Un POST que viene de otra página no pasa, aunque el navegador mande la cookie.
            origen = request.headers.get("origin")
            if origen and urlsplit(origen).netloc != request.headers.get("host", ""):
                return JSONResponse(status_code=403, content={"detail": "origen no permitido"})
        if path in RUTAS_PUBLICAS:
            return await call_next(request)
        usuario = auth.usuario_de_sesion(svc.deps.db, request.cookies.get(auth.COOKIE))
        if usuario is None:
            if path.startswith("/api/"):
                return JSONResponse(status_code=401, content={"detail": "iniciá sesión para continuar"})
            return RedirectResponse(f"/login?next={quote(path)}", status_code=303)
        if (metodo, path) in SOLO_ADMIN and not usuario.es_admin:
            return JSONResponse(status_code=403, content={"detail": "solo un administrador puede hacer esto"})
        request.state.usuario = usuario
        return await call_next(request)

    @app.get("/login", include_in_schema=False)
    def login_ui():
        return FileResponse(STATIC / "login.html")

    @app.post("/api/auth/login", tags=["acceso"])
    def login(body: Ingreso, request: Request, response: Response):
        if not s.auth:
            raise HTTPException(status_code=404, detail="el acceso con usuario está desactivado (MORA_AUTH)")
        ip = request.client.host if request.client else ""
        cola, ahora = fallos_ip[ip], time.monotonic()
        while cola and ahora - cola[0] > 900:
            cola.popleft()
        if len(cola) >= FALLOS_POR_IP:
            raise HTTPException(status_code=429, detail="demasiados intentos: probá de nuevo en unos minutos")
        try:
            usuario, token = auth.ingresar(svc.deps.db, body.usuario, body.clave, s.sesion_horas, ip)
        except auth.IngresoRechazado as exc:
            cola.append(ahora)
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        response.set_cookie(auth.COOKIE, token, max_age=int(s.sesion_horas * 3600), httponly=True,
                            secure=s.cookie_secure, samesite="lax", path="/")
        return {"usuario": usuario.publico()}

    @app.post("/api/auth/logout", tags=["acceso"])
    def logout(request: Request, response: Response):
        auth.salir(svc.deps.db, request.cookies.get(auth.COOKIE))
        response.delete_cookie(auth.COOKIE, path="/")
        return {"ok": True}

    @app.get("/api/auth/yo", tags=["acceso"])
    def yo(request: Request):
        u = request.state.usuario
        return {"auth": s.auth, "usuario": u.publico() if u else None}

    def _http(fn, *a):
        try:
            return fn(*a)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
        except Conflicto as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    # ------------------------------------------------------------ interfaz y salud
    @app.get("/", include_in_schema=False)
    def ui():
        return FileResponse(STATIC / "index.html")

    @app.get("/health/live", tags=["salud"])
    def health_live():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["salud"])
    def health_ready():
        try:
            return svc.listo()
        except Exception as exc:  # la base no responde o falta el esquema
            return JSONResponse(status_code=503, content={"status": "not_ready", "detalle": type(exc).__name__})

    @app.get("/api/salud", tags=["salud"])
    def salud():
        s = svc.deps.settings
        return {"ok": True, "llm": s.llm, "modelo": s.gemini_model if s.llm == "gemini" else "reglas",
                "db": svc.deps.db.kind, "umbral_router": s.umbral_router,
                "marca": f"{svc.deps.marca.name}@{svc.deps.marca.version}", "agentes": list(AGENTES),
                "facturacion": svc.deps.facturacion.name, "hoy": s.hoy.isoformat(), "entorno": s.entorno}

    # ------------------------------------------------------------ conversaciones
    @app.get("/api/clientes", tags=["datos del estudio"])
    def clientes():
        return svc.deps.db.query("SELECT id, nombre, ciudad, email, telefono, canal_preferido, cuit, condicion_iva "
                                 "FROM clientes ORDER BY nombre")

    @app.post("/api/clientes", tags=["datos del estudio"], status_code=201)
    def alta_cliente(body: ClienteNuevo):
        try:
            return crear_cliente(svc.deps.db, body)
        except DatoInvalido as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/obras", tags=["datos del estudio"])
    def obras():
        return svc.deps.db.query("SELECT o.*, c.nombre AS cliente FROM obras o LEFT JOIN clientes c "
                                 "ON c.id = o.cliente_id ORDER BY o.id")

    @app.post("/api/obras", tags=["datos del estudio"], status_code=201)
    def alta_obra(body: ObraNueva):
        try:
            return crear_obra(svc.deps.db, body)
        except DatoInvalido as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/api/conversaciones", tags=["conversaciones"])
    def conversaciones():
        return svc.listar_conversaciones()

    @app.post("/api/conversaciones", tags=["conversaciones"], status_code=201)
    def crear(body: NuevaConversacion):
        return {"thread_id": svc.nueva_conversacion(body.cliente_id, body.titulo)}

    @app.get("/api/conversaciones/{thread_id}", tags=["conversaciones"])
    def ver(thread_id: str):
        _http(svc.existe, thread_id)
        return svc.vista(thread_id)

    @app.post("/api/conversaciones/{thread_id}/mensajes", tags=["conversaciones"])
    def mensaje(thread_id: str, body: Mensaje):
        return _http(svc.enviar, thread_id, body.texto)

    @app.post("/api/conversaciones/{thread_id}/decision", tags=["humano en el ciclo"])
    def decision(thread_id: str, body: DecisionHumana, request: Request):
        _http(svc.existe, thread_id)
        if request.state.usuario:  # con login, en la auditoría queda quién decidió de verdad
            body = body.model_copy(update={"actor": request.state.usuario.usuario})
        return _http(svc.decidir, thread_id, body)

    @app.post("/api/conversaciones/{thread_id}/aclaracion", tags=["humano en el ciclo"])
    def aclaracion(thread_id: str, body: Aclaracion):
        _http(svc.existe, thread_id)
        return _http(svc.aclarar, thread_id, body.agente)

    # ------------------------------------------------------------ seguimiento (consola)
    @app.get("/api/grafo", tags=["seguimiento"])
    def grafo():
        return svc.grafo()

    @app.get("/api/conversaciones/{thread_id}/flujo", tags=["seguimiento"])
    def flujo(thread_id: str):
        return _http(svc.flujo, thread_id)

    @app.get("/api/conversaciones/{thread_id}/eventos", tags=["seguimiento"])
    def eventos(thread_id: str):
        return _http(svc.eventos, thread_id)

    @app.get("/api/conversaciones/{thread_id}/checkpoints", tags=["seguimiento"])
    def checkpoints(thread_id: str):
        return _http(svc.checkpoints, thread_id)

    @app.get("/api/conversaciones/{thread_id}/export", tags=["seguimiento"])
    def export(thread_id: str):
        data = _http(svc.export, thread_id)
        return JSONResponse(content=json.loads(json.dumps(data, default=str)), headers={
            "Content-Disposition": f'attachment; filename="conversacion_{thread_id}.json"'})

    @app.get("/api/salientes", tags=["seguimiento"])
    def salientes():
        """Lo que efectivamente salió del estudio (envíos simulados)."""
        return svc.deps.db.query("SELECT * FROM mensajes_salientes ORDER BY enviado_en DESC")

    # ------------------------------------------------------------ demo
    @app.post("/api/demo/reset", tags=["demo"])
    def demo_reset():
        svc.reiniciar_demo()
        return {"ok": True}

    @app.get("/api/demo/pedidos", tags=["demo"])
    def demo_pedidos():
        return json.loads((ROOT / "data" / "demo" / "pedidos.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------ evaluación (feature 001)
    @app.get("/api/eval/ultimo", tags=["evaluación"])
    def eval_ultimo():
        reportes = sorted((eval_dir / "reports").glob("e2e_*.json"), key=lambda p: p.stat().st_mtime)
        por_variante: dict[str, dict] = {}
        for p in reportes:
            r = _resumen_reporte(p)
            por_variante[r["variante"]] = r
        if not por_variante:
            raise HTTPException(status_code=404, detail="todavía no hay reportes de evaluación")
        return por_variante

    def _correr(cid: str) -> None:
        from .evaluation.casos import cargar_casos, hash_dataset
        from .evaluation.gate import cargar_umbrales
        from .evaluation.reporte import correr, guardar
        from .evaluation.router_eval import cargar_dataset, evaluar

        try:
            casos_path = eval_dir / "casos_e2e.jsonl"
            casos, errores = cargar_casos(casos_path)
            s = svc.deps.settings
            router = evaluar(cargar_dataset(eval_dir / "dataset_router.jsonl"), s, None)

            def progreso(i, total, caso_id):
                corridas[cid].update(progreso=i, total=total, caso=caso_id)

            c = correr(casos, s, variante="local", llm=None, repeticiones=1,
                       umbrales=cargar_umbrales(eval_dir / "gate.json"), dataset=casos_path.name,
                       dataset_hash=hash_dataset(casos_path), errores_dataset=errores, router=router,
                       progreso=progreso)
            pj, _ = guardar(c, eval_dir / "reports")
            corridas[cid].update(estado="terminada", reporte=_resumen_reporte(pj))
        except Exception as exc:
            corridas[cid].update(estado="fallida", error=f"{type(exc).__name__}: {exc}")

    @app.post("/api/eval/corridas", tags=["evaluación"], status_code=202)
    def eval_lanzar():
        """Corre la suite e2e en modo local (sin costo). La variante con LLM se corre por CLI."""
        with lock:
            if any(c["estado"] == "en_curso" for c in corridas.values()):
                raise HTTPException(status_code=409, detail="ya hay una evaluación en curso")
            cid = uuid.uuid4().hex[:8]
            corridas[cid] = {"id": cid, "estado": "en_curso", "progreso": 0, "total": None, "variante": "local"}
        threading.Thread(target=_correr, args=(cid,), daemon=True).start()
        return corridas[cid]

    @app.get("/api/eval/corridas/{cid}", tags=["evaluación"])
    def eval_estado(cid: str):
        if cid not in corridas:
            raise HTTPException(status_code=404, detail="corrida inexistente")
        return corridas[cid]

    return app


def __getattr__(name: str):  # `uvicorn mora.api:app` crea la app recién al importarla
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
