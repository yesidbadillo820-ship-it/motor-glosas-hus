"""Los programadores del motor dicen su estado de verdad (07-12-2026, P-311 punto 2).

La auditoría de Yesid (07-12-2026) encontró que `/sistema/healthcheck-profundo` nunca
miraba el programador del pre-análisis: lo pedía como `_task` y el módulo lo llama
`_SCHEDULER_TASK`; la pregunta fallaba en silencio y decía «ok». El mismo nombre estaba
mal en otros cinco lugares de `app/api/routers/sistema.py`.

*Lo propuso Claude, mientras Yesid decide (P-311, punto 2):* tres estados. Corriendo;
apagado a propósito (`DISABLE_SCHEDULERS`), que no es una falla; y detenido, que sí.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services import estado_programadores as ep

RAIZ = Path(__file__).resolve().parents[2]


class _Tarea:
    def __init__(self, terminada: bool):
        self._terminada = terminada

    def done(self) -> bool:
        return self._terminada


class TestElEstado:
    def test_corriendo(self, monkeypatch):
        monkeypatch.delenv("DISABLE_SCHEDULERS", raising=False)
        assert ep.estado(_Tarea(terminada=False)) == ep.CORRIENDO

    @pytest.mark.parametrize("valor", ["1", "true", "YES"])
    def test_apagado_a_proposito(self, monkeypatch, valor):
        monkeypatch.setenv("DISABLE_SCHEDULERS", valor)
        assert ep.estado(None) == ep.APAGADO_A_PROPOSITO
        assert ep.estado(_Tarea(terminada=True)) == ep.APAGADO_A_PROPOSITO

    def test_detenido_es_el_que_debia_correr(self, monkeypatch):
        monkeypatch.delenv("DISABLE_SCHEDULERS", raising=False)
        assert ep.estado(None) == ep.DETENIDO
        assert ep.estado(_Tarea(terminada=True)) == ep.DETENIDO


class TestElNombreDeVerdad:
    def test_el_modulo_lo_llama_asi(self):
        """Si alguien le cambia el nombre, esta prueba avisa antes de que el chequeo
        vuelva a decir «ok» sin mirar."""
        from app.services import ia_auditora_proactiva

        assert hasattr(ia_auditora_proactiva, "_SCHEDULER_TASK")

    def test_se_lee_la_tarea_de_verdad(self, monkeypatch):
        from app.services import ia_auditora_proactiva

        tarea = _Tarea(terminada=False)
        monkeypatch.setattr(ia_auditora_proactiva, "_SCHEDULER_TASK", tarea)
        assert ep.tarea_del_preanalisis() is tarea

    def test_sistema_ya_no_pide_el_nombre_equivocado(self):
        fuente = (RAIZ / "app" / "api" / "routers" / "sistema.py").read_text(encoding="utf-8")
        assert "ia_auditora_proactiva import _task" not in fuente


class TestElChequeoProfundo:
    """Sin el arranque del motor (`TestClient` sin `with`): así no se encienden los
    programadores de verdad al quitar DISABLE_SCHEDULERS."""

    def _chequeo(self):
        from app.main import app

        return TestClient(app).get("/sistema/healthcheck-profundo")

    def test_apagados_a_proposito_no_es_una_falla(self, monkeypatch):
        monkeypatch.setenv("DISABLE_SCHEDULERS", "1")
        r = self._chequeo()
        d = r.json()
        assert r.status_code == 200, d
        assert d["estado"] == "ok"
        assert d["componentes"]["scheduler_pre_analisis"]["estado"] == ep.APAGADO_A_PROPOSITO
        assert d["componentes"]["scheduler_mantenimiento"]["estado"] == ep.APAGADO_A_PROPOSITO

    def test_el_preanalisis_detenido_si_se_ve(self, monkeypatch):
        """Antes este caso decía «ok»: la pregunta por `_task` fallaba en silencio."""
        from app.services import ia_auditora_proactiva, mantenimiento_scheduler

        monkeypatch.delenv("DISABLE_SCHEDULERS", raising=False)
        monkeypatch.setattr(ia_auditora_proactiva, "_SCHEDULER_TASK", None)
        monkeypatch.setattr(mantenimiento_scheduler, "_task", _Tarea(terminada=False))
        r = self._chequeo()
        d = r.json()
        assert r.status_code == 503, d
        assert d["componentes"]["scheduler_pre_analisis"] == {
            "ok": False,
            "estado": ep.DETENIDO,
        }
        assert d["componentes"]["scheduler_mantenimiento"]["estado"] == ep.CORRIENDO

    def test_los_dos_corriendo(self, monkeypatch):
        from app.services import ia_auditora_proactiva, mantenimiento_scheduler

        monkeypatch.delenv("DISABLE_SCHEDULERS", raising=False)
        monkeypatch.setattr(ia_auditora_proactiva, "_SCHEDULER_TASK", _Tarea(terminada=False))
        monkeypatch.setattr(mantenimiento_scheduler, "_task", _Tarea(terminada=False))
        r = self._chequeo()
        assert r.status_code == 200, r.json()
        assert r.json()["estado"] == "ok"
