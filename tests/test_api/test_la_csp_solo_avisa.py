"""La CSP en modo «solo avisar» y su buzón (Fase 3.2 de la auditoría, 07-12-2026).

Yesid auditó el motor el 07-12-2026 (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, hallazgo
4.2): la página no tiene CSP, la defensa del navegador contra un script ajeno que se
lleve la sesión. Plan, punto 3.2: «CSP por nonce o hash, primero en modo “solo avisar”».

- Apagada por defecto: la página de siempre trae casi mil manejadores en el HTML y,
  encendida, mandaría cientos de avisos en cada uso. Se enciende con `CSP_SOLO_AVISAR=1`.
- Encendida, va solo en las páginas, sin `unsafe-inline`, y avisa a `/csp-reporte`.
- El buzón cuenta los avisos sin guardar direcciones completas ni datos, con tope, y solo
  mientras la CSP está encendida: apagada, la puerta sin sesión no anota nada.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.cabeceras_seguridad import CSP_SOLO_AVISAR
from app.services import csp_reportes

RAIZ = Path(__file__).resolve().parents[2]
CABECERA = "Content-Security-Policy-Report-Only"


@pytest.fixture(autouse=True)
def _limpio():
    csp_reportes.olvidar()
    yield
    csp_reportes.olvidar()


@pytest.fixture
def client():
    from app.main import app

    return TestClient(app)


def _aviso_viejo(**campos):
    base = {
        "document-uri": "https://motor.hus/clasica?factura=HUS0000577048#x",
        "violated-directive": "script-src-attr",
        "effective-directive": "script-src-attr",
        "blocked-uri": "inline",
    }
    base.update(campos)
    return json.dumps({"csp-report": base})


class TestLaCabecera:
    def test_apagada_por_defecto(self, client, monkeypatch):
        monkeypatch.delenv("CSP_SOLO_AVISAR", raising=False)
        assert CABECERA not in client.get("/").headers

    def test_encendida_va_en_las_paginas(self, client, monkeypatch):
        monkeypatch.setenv("CSP_SOLO_AVISAR", "1")
        r = client.get("/")
        assert "text/html" in r.headers.get("content-type", "")
        assert r.headers.get(CABECERA) == CSP_SOLO_AVISAR

    def test_no_va_en_las_respuestas_de_datos(self, client, monkeypatch):
        monkeypatch.setenv("CSP_SOLO_AVISAR", "1")
        r = client.get("/sistema/healthcheck-profundo")
        assert CABECERA not in r.headers

    def test_la_regla_no_trae_unsafe_inline_y_avisa_al_buzon(self):
        """Con `unsafe-inline` no protegería nada (la auditoría, sección 6)."""
        assert "unsafe-inline" not in CSP_SOLO_AVISAR
        assert "unsafe-eval" not in CSP_SOLO_AVISAR
        assert "report-uri /csp-reporte" in CSP_SOLO_AVISAR
        assert "object-src 'none'" in CSP_SOLO_AVISAR


class TestElBuzon:
    @pytest.fixture(autouse=True)
    def _encendida(self, monkeypatch):
        monkeypatch.setenv("CSP_SOLO_AVISAR", "1")

    def test_apagada_no_anota_nada(self, client, monkeypatch):
        """08-12-2026: el buzón no pide sesión (así funciona la CSP). Con la CSP apagada,
        que es lo normal, ningún navegador tiene por qué avisar: contesta y no anota."""
        monkeypatch.delenv("CSP_SOLO_AVISAR", raising=False)
        r = client.post("/csp-reporte", content=_aviso_viejo())
        assert r.status_code == 204
        assert csp_reportes.resumen()["total"] == 0

    def test_cuenta_el_aviso_sin_la_direccion_completa(self, client):
        r = client.post(
            "/csp-reporte",
            content=_aviso_viejo(blocked_uri="x"),
            headers={"content-type": "application/csp-report"},
        )
        assert r.status_code == 204
        client.post(
            "/csp-reporte",
            content=_aviso_viejo(**{"blocked-uri": "https://ajeno.com/robar.js?t=1"}),
            headers={"content-type": "application/csp-report"},
        )
        avisos = csp_reportes.resumen()["avisos"]
        bloqueados = {a["bloqueado"] for a in avisos}
        assert "https://ajeno.com" in bloqueados, "el origen, sin el camino ni la consulta"
        assert all("robar" not in b and "t=1" not in b for b in bloqueados)
        assert {a["pagina"] for a in avisos} == {"/clasica"}, "sin la factura de la dirección"

    def test_el_formato_nuevo_del_navegador(self, client):
        cuerpo = json.dumps(
            [
                {
                    "type": "csp-violation",
                    "body": {
                        "documentURL": "https://motor.hus/",
                        "effectiveDirective": "style-src-attr",
                        "blockedURL": "inline",
                    },
                }
            ]
        )
        assert client.post("/csp-reporte", content=cuerpo).status_code == 204
        assert csp_reportes.resumen()["avisos"][0]["regla"] == "style-src-attr"

    def test_lo_que_no_es_un_aviso_no_se_cuenta(self, client):
        assert client.post("/csp-reporte", content=b"no es json").status_code == 204
        assert csp_reportes.resumen()["total"] == 0

    def test_un_aviso_demasiado_grande_no_se_lee(self, client):
        grande = b"x" * (csp_reportes.TAMANO_MAXIMO + 1)
        assert client.post("/csp-reporte", content=grande).status_code == 413

    def test_tiene_tope(self, monkeypatch):
        monkeypatch.setattr(csp_reportes, "TOPE_DE_AVISOS", 3)
        for i in range(5):
            csp_reportes.anotar(
                _aviso_viejo(**{"blocked-uri": f"https://sitio{i}.com/a.js"}).encode()
            )
        resumen = csp_reportes.resumen()
        assert resumen["total"] == 5
        assert resumen["distintos"] == 4  # tres sitios y «otros»
        assert any(a["regla"] == "(otros)" for a in resumen["avisos"])

    def test_solo_administracion_ve_lo_contado(self, client):
        assert client.get("/sistema/csp-reportes").status_code in (401, 403)

    def test_el_buzon_tiene_tope_por_minuto(self):
        """Es público (el navegador no manda la sesión): sin tope, cualquiera lo llena."""
        fuente = (RAIZ / "app" / "api" / "routers" / "csp_reportes.py").read_text(encoding="utf-8")
        assert (
            '@router.post("/csp-reporte", status_code=204)\n@limiter.limit("60/minute")' in fuente
        )
