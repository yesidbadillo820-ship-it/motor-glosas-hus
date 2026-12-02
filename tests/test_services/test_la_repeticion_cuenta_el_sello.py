"""La repetición de las glosas grabadas cuenta el sello (F2 del plan único, PU-32).

El antes y el después del plan («antes y después con las 10 glosas grabadas»): la
repetición le pone a cada glosa el sello del escrito grabado y el del escrito de
hoy, con la misma regla con que lo guarda el motor, y el resumen los cuenta. No
cambia el IGUAL, el CAMBIÓ ni el PEOR, y no llama a la IA.

Los escritos son de juguete.
"""

from __future__ import annotations

from app.services import repeticion_glosas as rep

ESCRITO = "<p>Según la epicrisis, folio 3. Resolución 2284 de 2023.</p>"


def _resultado(*, refutado=False, hallado=True) -> dict:
    hallazgos = (
        [{"tipo": "FOLIO_INVENTADO", "severidad": "ALTA", "cita": "FOLIO 99"}] if refutado else []
    )
    return {
        "dictamen": ESCRITO,
        "bloqueado_para_radicar": False,
        "verificacion_citas": {"total_citas": 2, "issues": hallazgos, "verificado": True},
        "soportes_citados": {
            "citas": [
                {
                    "documento": "LA EPICRISIS",
                    "hallado": hallado,
                    "archivo": "FACTURA_PRUEBA_EPI.pdf" if hallado else None,
                    "pagina": 3 if hallado else None,
                    "oracion": "Según la epicrisis, folio 3…",
                }
            ]
        },
    }


def _repeticion(glosa_id: int = 1) -> rep.Repeticion:
    return rep.Repeticion(
        glosa_id=glosa_id,
        factura="HUS0000990701",
        codigo="SO0101",
        eps="EPS DE PRUEBA",
        grabada_el="2026-11-20T10:00:00",
        version_grabada="abc1234",
        estado=rep.IGUAL,
    )


def test_cada_glosa_lleva_el_sello_grabado_y_el_de_hoy():
    r = rep.comparar(_resultado(hallado=False), _resultado(), _repeticion())
    assert (r.sello_antes, r.sello_ahora) == ("NO_VERIFICADO", "VERIFICADO")
    assert r.estado == rep.IGUAL  # el sello no cambia el IGUAL, el CAMBIÓ ni el PEOR


def test_el_resumen_cuenta_el_antes_y_el_despues():
    repeticiones = [
        rep.comparar(_resultado(hallado=False), _resultado(), _repeticion(1)),
        rep.comparar(_resultado(), _resultado(), _repeticion(2)),
        rep.comparar(_resultado(), _resultado(refutado=True), _repeticion(3)),
    ]
    texto = rep.resumen(repeticiones, "def5678")
    assert "Sello de la evidencia (F2)" in texto
    assert "verificado con soporte: grabado 2 → hoy 2" in texto
    assert "no verificado: grabado 1 → hoy 0" in texto
    assert "refutado: grabado 0 → hoy 1" in texto
    assert "#1 · SO0101: no verificado → verificado con soporte" in texto
    assert "#3 · SO0101: verificado con soporte → refutado" in texto
    assert "#2 ·" not in texto.split("Sello de la evidencia (F2)")[1].split("Se quitó")[0]


def test_sin_resultado_que_sellar_no_se_inventa(monkeypatch):
    def revienta(*_a, **_k):
        raise RuntimeError("regla de prueba rota")

    monkeypatch.setattr(rep, "sello_del_resultado", revienta)
    r = rep.comparar(_resultado(), _resultado(), _repeticion())
    assert (r.sello_antes, r.sello_ahora) == ("", "")
    assert "Sello de la evidencia" not in rep.resumen([r], "def5678")
