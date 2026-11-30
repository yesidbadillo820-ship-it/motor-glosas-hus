"""El arranque del motor dice qué no cargó, y un middleware que falla no se calla.

POR QUÉ EXISTE (A4 del plan del fin de semana, 27-11-2026). Al arrancar, el motor
siembra el banco HUS de plantillas ([SEED-HUS]) y las cláusulas literales de los
contratos ([SEED-CLAUSULAS]). Si el archivo faltaba, avisaba con su etiqueta; pero
si estaba dañado, el aviso decía «Seed banco HUS falló (no crítico)», sin la
etiqueta que se busca en la consola, y nada al final del arranque decía que el motor
había quedado sin esas plantillas o sin esas cláusulas.

Los tres middlewares (la actividad, que usa el autodespliegue para no reiniciar con
alguien trabajando; la entidad de la petición; el cronómetro) callaban cualquier
error. Ahora avisan, una sola vez cada uno, para no llenar la consola.
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

_SEMILLAS = ("plantillas_hus_base.json", "clausulas_contrato_base.json")


def _archivos_danados(monkeypatch):
    real = json.load

    def danado(fh, *a, **k):
        if str(getattr(fh, "name", "")).endswith(_SEMILLAS):
            raise ValueError("el archivo está dañado")
        return real(fh, *a, **k)

    monkeypatch.setattr(json, "load", danado)


def test_las_semillas_que_no_cargan_avisan_al_arrancar(monkeypatch, caplog):
    from app.main import app

    _archivos_danados(monkeypatch)
    caplog.set_level("WARNING")
    with TestClient(app):
        pass
    texto = caplog.text
    assert "[SEED-HUS] no se pudo cargar" in texto and "el archivo está dañado" in texto
    assert "[SEED-CLAUSULAS] no se pudieron cargar" in texto
    resumen = [r.getMessage() for r in caplog.records if "[ARRANQUE]" in r.getMessage()]
    assert resumen, "el arranque no dijo qué semillas no cargaron"
    assert "[SEED-HUS]" in resumen[0] and "[SEED-CLAUSULAS]" in resumen[0]


def test_con_las_semillas_bien_no_hay_resumen_de_lo_que_falto(caplog):
    from app.main import app

    caplog.set_level("WARNING")
    with TestClient(app):
        pass
    assert "[ARRANQUE]" not in caplog.text


def test_un_middleware_que_falla_avisa_una_sola_vez(monkeypatch, caplog):
    import app.arranque.capas as capas
    import app.services.actividad as actividad
    from app.main import app

    def se_cae(*a, **k):
        raise RuntimeError("no se pudo anotar la actividad")

    monkeypatch.setattr(actividad, "marcar_actividad", se_cae)
    monkeypatch.setattr(capas, "_AVISADOS", set())
    with TestClient(app) as cliente:
        caplog.set_level("WARNING")
        for _ in range(3):
            cliente.get("/health")
    avisos = [r for r in caplog.records if "no se pudo anotar la actividad" in r.getMessage()]
    assert len(avisos) == 1, [r.getMessage() for r in avisos]
