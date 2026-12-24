"""CLI.

  mora serve                     # API + UI en http://localhost:8000
  mora chat [--cliente CLI-02]   # conversación por terminal con aprobación interactiva
  mora eval-router               # evalúa el router sobre eval/dataset_router.jsonl
  mora eval-e2e                  # suite de punta a punta + quality gate (variante de MORA_LLM)
  mora eval-comparar             # reglas vs Gemini sobre los mismos casos
  mora reset-db                  # vuelve la base a los datos de ejemplo
  mora usuario-crear mora --nombre "Mora" --rol estudio   # usuarios de la consola (MORA_AUTH=1)
  mora usuario-clave mora | usuario-listar | usuario-desactivar mora | usuario-activar mora
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import ROOT, load_settings


def _chat(cliente: str | None) -> None:
    from .service import MoraService

    svc = MoraService()
    th = svc.nueva_conversacion(cliente)
    print(f"Conversación {th}. Escribí tu pedido (vacío para salir).")
    while True:
        texto = input("\n> ").strip()
        if not texto:
            return
        v = svc.enviar(th, texto)
        while True:
            print(f"\n[{v['router']['agente']} · conf {v['router']['confianza']}] {v['mensajes'][-1]['texto']}")
            p = v["pendiente"]
            if not p:
                break
            if p["tipo"] == "aclaracion":
                print(p["pregunta"], "Opciones:", ", ".join(p["opciones"]))
                v = svc.aclarar(th, input("agente> ").strip() or None)
                continue
            a = p["accion"]
            print(f"\n== {a['resumen']} · riesgo {a['riesgo']} · {'EXTERNO' if a['efecto_externo'] else 'interno'} · v{a['version']}")
            for i, o in enumerate(a["operaciones"]):
                print(f"  {i}. {o['descripcion']}\n     {json.dumps(o['args'], ensure_ascii=False)[:400]}")
            op = input("[a]probar / [m]odificar / [r]echazar > ").strip().lower()[:1]
            d = {"a": "aprobado", "m": "modificado", "r": "rechazado"}.get(op, "rechazado")
            corr = input("corrección> ") if d == "modificado" else ""
            v = svc.decidir(th, {"decision": d, "accion_hash": p["accion_hash"], "correccion": corr})
        r = v["resumen_turno"]
        print(f"   (traza: {' → '.join(r['nodos'])} · {r['latencia_ms']} ms · {r['tokens_in']}/{r['tokens_out']} tok · US$ {r['costo_usd']})")


def _pedir_clave(usuario: str) -> str:
    """Contraseña por teclado (no queda en el historial). Sin terminal: MORA_CLAVE_NUEVA."""
    import getpass
    import os
    import sys

    from .auth import ClaveInvalida, validar_clave_nueva

    if not sys.stdin.isatty():
        clave = os.environ.get("MORA_CLAVE_NUEVA", "")
        if not clave:
            raise SystemExit("Sin terminal interactiva: pasá la contraseña en la variable MORA_CLAVE_NUEVA.")
        return clave
    while True:
        clave = getpass.getpass(f"Contraseña para {usuario}: ")
        try:
            validar_clave_nueva(clave, usuario)
        except ClaveInvalida as exc:
            print(f"  {exc}.")
            continue
        if getpass.getpass("Repetila: ") == clave:
            return clave
        print("  No coinciden, probá de nuevo.")


def _usuarios(a) -> int:
    from . import auth
    from .db import Database

    s = load_settings()
    db = Database(s)
    db.init_schema()
    try:
        if a.cmd == "usuario-crear":
            u = auth.crear_usuario(db, a.usuario, _pedir_clave(a.usuario.strip().lower()), a.nombre, a.rol)
            print(f"Usuario creado: {u.usuario} ({u.rol}) en la base {db.kind}.")
            if not s.auth:
                print("Aviso: MORA_AUTH está apagado; la consola no pide usuario hasta que pongas MORA_AUTH=1.")
        elif a.cmd == "usuario-clave":
            auth.cambiar_clave(db, a.usuario, _pedir_clave(a.usuario.strip().lower()))
            print("Contraseña cambiada. Se cerraron las sesiones abiertas de ese usuario.")
        elif a.cmd in ("usuario-desactivar", "usuario-activar"):
            auth.activar(db, a.usuario, a.cmd == "usuario-activar")
            print(f"Usuario {a.usuario} {'activado' if a.cmd == 'usuario-activar' else 'desactivado'}.")
        else:
            filas = auth.listar(db)
            if not filas:
                print("No hay usuarios. Creá uno con: mora usuario-crear <usuario> --rol admin")
            for f in filas:
                estado = "activo" if f["activo"] else "desactivado"
                if f["bloqueado_hasta"]:
                    estado += f", bloqueado hasta {f['bloqueado_hasta']}"
                print(f"{f['usuario']:<16} {f['rol']:<8} {estado:<12} {f['nombre'] or ''}"
                      f"  último ingreso: {f['ultimo_ingreso'] or 'nunca'}")
    except (ValueError, auth.ClaveInvalida) as exc:
        print(f"Error: {exc}")
        return 1
    return 0


def _variante(nombre: str, s):
    """Devuelve (llm, evaluable, motivo). Sin credencial, el candidato LLM es 'no evaluable', nunca 'apto'."""
    if nombre == "local":
        return None, True, ""
    from .llm.base import LLMError
    from .llm.gemini import GeminiProvider

    if not s.gemini_api_key:
        return None, False, "falta GEMINI_API_KEY: el candidato LLM no se pudo ejecutar"
    try:
        return GeminiProvider(api_key=s.gemini_api_key, model=s.gemini_model), True, ""
    except LLMError as exc:
        return None, False, f"no se pudo inicializar Gemini: {exc}"


def _correr_variante(a, s, nombre, casos, errores, umbrales):
    from .evaluation.casos import hash_dataset
    from .evaluation.reporte import correr
    from .evaluation.router_eval import cargar_dataset, evaluar

    llm, evaluable, motivo = _variante(nombre, s)
    reps = a.repeticiones or (1 if nombre == "local" else 3)
    router = evaluar(cargar_dataset(a.router_dataset), s, llm) if evaluable else None

    def progreso(i, total, caso_id):
        print(f"\r[{nombre}] {i}/{total} {caso_id:<40}", end="", flush=True)

    c = correr(casos, s, variante=nombre, llm=llm, repeticiones=reps, umbrales=umbrales,
               dataset=a.casos.name, dataset_hash=hash_dataset(a.casos), errores_dataset=errores,
               router=router, evaluable=evaluable, motivo_no_evaluable=motivo, progreso=progreso)
    print()
    return c


def _eval(a) -> int:
    from .evaluation.casos import cargar_casos
    from .evaluation.gate import cargar_umbrales
    from .evaluation.reporte import guardar, render_comparacion, render_md

    s = load_settings()
    casos, errores = cargar_casos(a.casos)
    casos = [c for c in casos if c.id.startswith(a.filtro)]
    umbrales = cargar_umbrales(a.gate)
    codigo = {"apto": 0, "bloqueado": 1, "no_evaluable": 2}
    if a.cmd == "eval-e2e":
        nombre = a.variante or ("gemini" if s.llm == "gemini" else "local")
        c = _correr_variante(a, s, nombre, casos, errores, umbrales)
        pj, pm = guardar(c, a.out)
        print(render_md(c))
        print(f"Guardado: {pm} y {pj}")
        return codigo[c.gate.decision]
    base = _correr_variante(a, s, "local", casos, errores, umbrales)
    cand = _correr_variante(a, s, "gemini", casos, errores, umbrales)
    for c in (base, cand):
        guardar(c, a.out)
    comp = a.out / f"comparacion_{cand.fecha[:10]}.md"
    comp.write_text(render_comparacion(base, cand), encoding="utf-8")
    print(comp.read_text(encoding="utf-8"))
    print(f"Guardado: {comp}")
    return codigo[cand.gate.decision]


def _arca_check() -> int:
    """Comprueba la configuración de ARCA paso a paso. No emite comprobantes."""
    from .db import Database
    from .deps import proveedor_facturacion

    s = load_settings()
    if s.facturacion != "arca":
        print("MORA_FACTURACION no es 'arca' en tu .env: la app usa la facturación simulada.")
        return 1
    print(f"Ambiente: {s.arca_ambiente} | CUIT emisor: {s.arca_cuit[:2]}*******{s.arca_cuit[-2:]} | "
          f"punto de venta: {s.arca_pto_vta}")
    db = Database(s)
    db.init_schema()
    try:
        prov = proveedor_facturacion(s, db)
        print("1/3 Certificado y clave: OK (la clave corresponde al certificado)")
        r = prov.chequear()
    except Exception as exc:  # noqa: BLE001 - diagnóstico para la persona, con el mensaje tal cual
        print(f"ERROR: {type(exc).__name__}: {exc}")
        return 1
    print(f"2/3 Servidores de ARCA: {r['servidores']}")
    print(f"    Ticket de acceso vigente hasta {r['ticket_vence']}")
    print(f"3/3 Último comprobante C del punto de venta {r['punto_venta']}: {r['ultimo_comprobante_c']} "
          f"(el próximo será el {r['ultimo_comprobante_c'] + 1})")
    print("Listo: la conexión con ARCA funciona. No se emitió nada.")
    return 0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="mora")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("serve"); p.add_argument("--host", default="127.0.0.1"); p.add_argument("--port", type=int, default=8000)
    p = sub.add_parser("chat"); p.add_argument("--cliente")
    p = sub.add_parser("eval-router")
    p.add_argument("--dataset", type=Path, default=ROOT / "eval" / "dataset_router.jsonl")
    p.add_argument("--out", type=Path, default=ROOT / "eval" / "reports")
    for nombre in ("eval-e2e", "eval-comparar"):
        p = sub.add_parser(nombre)
        p.add_argument("--casos", type=Path, default=ROOT / "eval" / "casos_e2e.jsonl")
        p.add_argument("--router-dataset", type=Path, default=ROOT / "eval" / "dataset_router.jsonl")
        p.add_argument("--gate", type=Path, default=ROOT / "eval" / "gate.json")
        p.add_argument("--out", type=Path, default=ROOT / "eval" / "reports")
        p.add_argument("--repeticiones", type=int, default=None, help="default: 1 local, 3 con LLM")
        p.add_argument("--filtro", default="", help="solo casos cuyo id empiece así")
        if nombre == "eval-e2e":
            p.add_argument("--variante", choices=["local", "gemini"], default=None)
    sub.add_parser("reset-db")
    p = sub.add_parser("usuario-crear", help="crea un usuario de la consola (pide la contraseña)")
    p.add_argument("usuario"); p.add_argument("--nombre", default=""); p.add_argument("--rol", choices=["admin", "estudio"], default="estudio")
    for nombre in ("usuario-clave", "usuario-desactivar", "usuario-activar"):
        sub.add_parser(nombre).add_argument("usuario")
    sub.add_parser("usuario-listar")
    sub.add_parser("arca-check", help="verifica certificado, ticket y conexión con ARCA sin emitir nada")
    a = ap.parse_args(argv)

    if a.cmd == "serve":
        import uvicorn

        uvicorn.run("mora.api:app", host=a.host, port=a.port)
    elif a.cmd == "chat":
        _chat(a.cliente)
    elif a.cmd == "eval-router":
        from .evaluation.router_eval import cargar_dataset, evaluar, guardar, reporte_markdown
        from .llm import get_provider

        s = load_settings()
        r = evaluar(cargar_dataset(a.dataset), s, get_provider(s))
        pj, pm = guardar(r, a.out)
        print(reporte_markdown(r))
        print(f"\nGuardado: {pm} y {pj}")
    elif a.cmd in ("eval-e2e", "eval-comparar"):
        raise SystemExit(_eval(a))
    elif a.cmd.startswith("usuario-"):
        raise SystemExit(_usuarios(a))
    elif a.cmd == "arca-check":
        raise SystemExit(_arca_check())
    elif a.cmd == "reset-db":
        from .db import Database

        s = load_settings()
        if s.produccion:
            raise SystemExit("reset-db borra todos los datos: no se ejecuta con MORA_ENTORNO=produccion.")
        db = Database(s)
        db.init_schema()
        db.reset()
        db.seed(s.seed_dir)
        print(f"Base reiniciada ({db.kind}).")


if __name__ == "__main__":
    main()
