"""Smoke de la consola (feature 002, T018): un ciclo completo en un navegador real.

Se saltea si no está Playwright para Python (`pip install playwright`) o no hay un Chromium.
Para usar un Chromium ya instalado: MORA_CHROMIUM=/ruta/al/chromium.
"""
import os
import threading
import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
uvicorn = pytest.importorskip("uvicorn")

from mora.api import create_app  # noqa: E402


@pytest.fixture
def url(svc):
    server = uvicorn.Server(uvicorn.Config(create_app(svc), host="127.0.0.1", port=8799, log_level="warning"))
    hilo = threading.Thread(target=server.run, daemon=True)
    hilo.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield "http://127.0.0.1:8799"
    server.should_exit = True
    hilo.join(timeout=5)


@pytest.fixture
def page():
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(executable_path=os.environ.get("MORA_CHROMIUM") or None)
        except Exception as exc:  # sin navegador instalado
            pytest.skip(f"no hay Chromium para Playwright: {exc}")
        pg = browser.new_page(viewport={"width": 1280, "height": 900})
        errores: list[str] = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        yield pg
        browser.close()
        assert not errores, errores


def test_ciclo_demo_aprobar(url, page):
    page.goto(url)
    page.wait_for_function("document.querySelectorAll('#demo option').length > 1")
    page.select_option("#demo", "0")  # Facturar y avisar atraso: paralelo + aprobación
    page.wait_for_selector("#ap")
    assert "esperando" in page.inner_text("#pend-chip")
    assert "Revisión humana" in page.inner_text("#tab-flujo") and "esperando" in page.inner_text("#tab-flujo")
    page.click("#ap")
    page.wait_for_function("document.querySelector('#salidas').innerText.includes('Factura')")
    assert "v1 aprobada" in page.inner_text("#hitl")
    assert "turno terminado" in page.inner_text("#tab-flujo")
    page.click("[data-tab=traza]")
    page.wait_for_selector("#tab-traza table")
    assert "Modo local" in page.inner_text("#tab-traza")


def test_movil_sin_scroll_horizontal(url, page):
    page.set_viewport_size({"width": 360, "height": 780})
    page.goto(url)
    page.wait_for_selector("#tab-flujo svg")
    assert page.evaluate("document.documentElement.scrollWidth") <= 360
