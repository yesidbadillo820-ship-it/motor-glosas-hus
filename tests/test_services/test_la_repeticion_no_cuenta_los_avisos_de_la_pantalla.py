"""La repetición no cuenta como cambio los avisos que pone la pantalla de «Analizar» (02-12-2026).

LO QUE PASÓ. Yesid corrió en el PC la repetición de las 10 últimas glosas grabadas (el
antes y el después de F2): «Iguales: 3 · Cambiaron: 7 · Peores: 0». Las 7 tenían el
mismo escrito; solo les «faltaba» el aviso «Glosa de tarifas o de cobertura: no se
leyeron los folios de los soportes…».

LA CAUSA. Ese aviso, y los demás de los soportes, no los pone el análisis: los pone la
pantalla de «Analizar glosa» (`app/api/routers/analizar.py`), antes y después de llamar
al análisis, sobre el mismo resultado. La grabadora escribe en un hilo aparte y a veces
alcanzaba a guardarlos; la repetición corre solo el análisis, así que nunca salen.

AHORA.
  - la grabadora guarda una copia del resultado tomada al terminar el análisis
    (`grabadora_glosas.foto_del_resultado`);
  - la repetición no compara esos avisos en las grabaciones viejas
    (`repeticion_glosas.AVISOS_DE_LA_PANTALLA`), y cada uno se comprueba contra el texto
    que de verdad escribe la pantalla.
"""

from __future__ import annotations

from app.api.routers import analizar
from app.models.schemas import GlosaResult
from app.services import grabadora_glosas as grab
from app.services import repeticion_glosas as rep

ESCRITO = "<p>ESE HUS NO ACEPTA LA GLOSA CO0701. RESOLUCIÓN 2765 DE 2025, ART. 33.</p>"
DEL_ANALISIS = (
    "El escrito de cobertura lo armó el motor, sin la IA (G-60): cada medicamento con su "
    "fila del Anexo 1 de la Resolución 2765 de 2025 (sin medicamentos) y cada insumo con "
    "el artículo 53. Las filas se pueden comprobar en la página del PDF."
)
SIN_FOLIOS = (
    "Glosa de tarifas o de cobertura: no se leyeron los folios de los soportes, "
    "porque se defiende con el contrato, la tarifa y el plan."
)


def _resultado(*correcciones: str) -> dict:
    return {
        "dictamen": ESCRITO,
        "bloqueado_para_radicar": False,
        "correcciones": list(correcciones),
    }


def _repeticion() -> rep.Repeticion:
    return rep.Repeticion(
        glosa_id=3905,
        factura="HUS0000990354",
        codigo="CO0601",
        eps="EPS DE PRUEBA",
        grabada_el="2026-12-02T13:30:00",
        version_grabada="49b149a10",
        estado=rep.NO_SE_PUDO,
    )


# ── La repetición ────────────────────────────────────────────────────────


def test_el_aviso_de_los_folios_ya_no_cuenta_como_cambio():
    """Las 7 del 02-12: grabado con el aviso de la pantalla, repetido sin él."""
    r = rep.comparar(_resultado(SIN_FOLIOS, DEL_ANALISIS), _resultado(DEL_ANALISIS), _repeticion())
    assert r.correcciones_que_ya_no == []
    assert r.estado == rep.IGUAL


def test_un_aviso_del_analisis_que_se_va_si_cuenta():
    r = rep.comparar(_resultado(SIN_FOLIOS, DEL_ANALISIS), _resultado(), _repeticion())
    assert r.correcciones_que_ya_no == [DEL_ANALISIS]
    assert r.estado == rep.CAMBIO


def test_un_aviso_del_analisis_nuevo_sigue_saliendo_peor():
    r = rep.comparar(_resultado(), _resultado(DEL_ANALISIS), _repeticion())
    assert r.correcciones_nuevas == [DEL_ANALISIS]


def test_cada_aviso_de_la_pantalla_se_reconoce_con_su_texto_de_verdad():
    """Si la pantalla cambia un texto, esta prueba lo dice: la lista se pone al día."""
    de_la_pantalla = [
        SIN_FOLIOS,
        "El mapa de folios lo armó Groq con el texto de los PDF, porque no respondieron "
        "los que leen el PDF (sin conexión).",
        "El auditor forense no pudo leer los folios de los soportes (sin saldo). Este "
        "escrito salió sin el mapa de folios.",
        analizar._aviso_de_lo_que_no_se_leyo("HEV_1.pdf", "no respondió"),
        analizar._aviso_de_lo_que_no_se_leyo("HEV_1.pdf", "no respondió", con_el_forense=True),
        analizar._aviso_de_lo_que_no_se_alcanzo(["EPI_1.pdf"], "Acceso denegado."),
        analizar._aviso_de_lo_que_no_se_alcanzo(["EPI_1.pdf", "HEV_1.pdf"], "Sin red."),
        analizar.aviso_de_lo_subido_que_no_se_leyo("soporte.pdf", "no es un PDF"),
    ]
    for aviso in de_la_pantalla:
        assert rep.es_de_la_pantalla(aviso), aviso
    fuente = (analizar.__file__ and open(analizar.__file__, encoding="utf-8").read()) or ""
    for fijo in (
        "Glosa de tarifas o de cobertura: no se leyeron los folios de los soportes",
        "El mapa de folios lo armó Groq con el texto de los PDF",
        "El auditor forense no pudo leer los folios de los soportes",
    ):
        assert fijo in fuente, fijo


def test_los_avisos_del_analisis_no_se_confunden_con_los_de_la_pantalla():
    for aviso in (
        DEL_ANALISIS,
        "La fecha del servicio la tomé del RIPS del expediente.",
        "El motor no pudo abrir una carpeta o un archivo del servidor del hospital.",
        "",
        None,
    ):
        assert not rep.es_de_la_pantalla(aviso), aviso


# ── La grabadora ─────────────────────────────────────────────────────────


def test_la_foto_no_cambia_si_despues_le_ponen_avisos_al_resultado():
    resultado = GlosaResult(
        tipo="CO",
        resumen="Cobertura",
        dictamen=ESCRITO,
        codigo_glosa="CO0701",
        valor_objetado="$ 10.500",
        paciente="no identificado",
        mensaje_tiempo="Dentro de términos",
        color_tiempo="verde",
        correcciones=[DEL_ANALISIS],
    )
    foto = grab.foto_del_resultado(resultado)
    # Lo que hace la pantalla después del análisis (analizar.py).
    resultado.correcciones = [SIN_FOLIOS] + list(resultado.correcciones or [])
    assert foto.correcciones == [DEL_ANALISIS]
    assert resultado.correcciones == [SIN_FOLIOS, DEL_ANALISIS]


def test_la_foto_de_un_diccionario_tambien_es_aparte():
    resultado = {"correcciones": [DEL_ANALISIS]}
    foto = grab.foto_del_resultado(resultado)
    resultado["correcciones"].insert(0, SIN_FOLIOS)
    assert foto == {"correcciones": [DEL_ANALISIS]}


def test_si_no_se_puede_copiar_se_graba_el_mismo():
    class _SinCopia:
        def __deepcopy__(self, memo):
            raise TypeError("no se deja copiar")

    obj = _SinCopia()
    assert grab.foto_del_resultado(obj) is obj


async def test_la_grabadora_guarda_lo_que_devolvio_el_analisis(monkeypatch):
    """El decorador encola la foto, no el resultado que la pantalla sigue tocando."""
    monkeypatch.setenv("GLOSA_GRABAR_GLOSAS", "1")
    monkeypatch.setattr(grab, "grabacion_activa", lambda: True)
    encolados = []
    monkeypatch.setattr(grab, "_encolar", lambda e, ll, resultado, s: encolados.append(resultado))
    monkeypatch.setattr(grab, "_entradas_de", lambda *a, **k: {})

    class _Servicio:
        @grab.grabar_analisis
        async def analizar(self, data):
            return {"correcciones": [DEL_ANALISIS]}

    resultado = await _Servicio().analizar({"texto": "x"})
    resultado["correcciones"].insert(0, SIN_FOLIOS)
    assert encolados == [{"correcciones": [DEL_ANALISIS]}]
