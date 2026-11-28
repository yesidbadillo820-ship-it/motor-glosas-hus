"""Volver a subir la recepción no pisa una glosa ya contestada (sexta revisión
en contra, 20-10-2026).

LO QUE PASABA. Si el archivo de recepción se volvía a subir con una celda
corregida (VALOR GLOSA o FECHA RECEPCION), la fila ya no era un duplicado
exacto y la importación le copiaba encima todos sus campos: lo aceptado en $0,
el estado y el `workflow_state` en RADICADA, el letrero «pendiente de
análisis» en el papel y `modelo_ia`. Además la mandaba a la IA de la
importación, que siempre defiende: una glosa ACEPTADA al 100 % (con o sin nota
crédito) terminaba RESPONDIDA, con $0 aceptados, el código RE9702 o RE9801 que
nadie borraba y un papel «NO ACEPTA… SE SOLICITA EL LEVANTAMIENTO TOTAL», y
así salía en el Excel del DGH. El propio motor le dice al auditor que vuelva a
subir el archivo porque «no duplica nada ni pisa lo ya contestado»
(`ia_auditora_proactiva._QUE_HACER`).

LO QUE QUEDA. Si la glosa ya está trabajada (`glosa_ya_trabajada`), la
importación solo actualiza los datos de la recepción (fechas, gestor,
radicado, días) y no la manda a la IA. Si la entidad cambió el valor de una
glosa ya contestada, se conserva el guardado y el resumen lo avisa. Una fila
sin trabajar se sigue actualizando como antes, y el duplicado exacto sigue
igual. Lo propuso Claude; la parte de la plata va como pregunta para Yesid.

Corre el motor de verdad (importación, re-analizar, nota crédito y el
auto-respondedor), con la IA reemplazada por un texto fijo.
"""

from __future__ import annotations

import asyncio
import io
import re
from datetime import datetime

import pytest
from openpyxl import Workbook

from app.models.db import GlosaRecord
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_services.test_reimportar_repara_el_texto_de_la_glosa import (
    COLS_CONCEPTOS,
    COLS_RECEPCION,
)

FACTURA = "HUS0000549078"
CONSECUTIVO = "191682"
OBS = "AU0601 SERVICIO OBJETADO POR LA ENTIDAD (890341H-CONSULTA DE CONTROL) $35.136"


def _plano(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().upper()


def _excel(
    valor=35136,
    fecha_rec="08/09/2026",
    hoja="INICIAL",
    fecha_dgh="08/09/2026",
    fecha_rad="28/08/2026",
):
    wb = Workbook()
    h1 = wb.active
    h1.title = hoja
    h1.append(COLS_RECEPCION)
    h1.append(
        [
            "YESID PEREZ",
            "16/09/2026",
            fecha_rad,
            fecha_dgh,
            fecha_rec,
            "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD",
            FACTURA,
            CONSECUTIVO,
            valor,
            "06/10/2026",
            "Administrativo",
        ]
    )
    h2 = wb.create_sheet("i")
    h2.append(COLS_CONCEPTOS)
    h2.append(
        [
            FACTURA,
            CONSECUTIVO,
            "AU0601",
            "1478201",
            "En la factura se adicionan cobros de recargos no pactados",
            "890341H",
            "CONSULTA DE CONTROL O DE SEGUIMIENTO",
            valor,
            "731101 - CONSULTA EXTERNA ESPECIALIZADA",
            OBS,
        ]
    )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _importar(db_session, **kw):  # noqa: F811
    from app.services.recepcion_service import RecepcionService

    return RecepcionService(db_session).procesar_excel(_excel(**kw))


def _la_glosa(db_session):  # noqa: F811
    db_session.expire_all()
    return db_session.query(GlosaRecord).filter(GlosaRecord.factura == FACTURA).one()


def _reanalizar(client, g, **campos):  # noqa: F811
    cuerpo = {"tono": "conciliador"}
    cuerpo.update(campos)
    r = client.post(f"/glosas/{g.id}/reanalizar", json=cuerpo)
    assert r.status_code == 200, r.text


@pytest.fixture
def auto_respondedor(db_session, monkeypatch):  # noqa: F811
    """El auto-respondedor de la importación, con la base de la prueba y sin
    índice de soportes del servidor."""
    from sqlalchemy.orm import sessionmaker

    import app.database as _database
    from app.services import auto_responder_service as ar
    from app.services import soportes_autodiscovery_service as sas

    class _SinIndice:
        def lookup(self, *_a, **_k):
            return []

    async def _caliente(*_a, **_k):
        return None

    monkeypatch.setattr(sas, "get_indexer", lambda: _SinIndice())
    monkeypatch.setattr(sas, "indice_caliente_sin_congelar", _caliente)
    monkeypatch.setattr(_database, "SessionLocal", sessionmaker(bind=db_session.get_bind()))

    def _correr(ids):
        return [asyncio.run(ar.procesar_glosa_id(gid)) for gid in ids]

    return _correr


def _foto(g):
    return {
        "estado": g.estado,
        "workflow_state": g.workflow_state,
        "valor_objetado": g.valor_objetado,
        "valor_aceptado": g.valor_aceptado,
        "codigo_respuesta": g.codigo_respuesta,
        "numero_nota_credito": g.numero_nota_credito,
        "valor_nota_credito": g.valor_nota_credito,
        "decision_eps": g.decision_eps,
        "dictamen": g.dictamen,
        "modelo_ia": g.modelo_ia,
    }


# Las tres formas de dejar una glosa con plata decidida.
TRABAJOS = {
    "aceptada_100_con_nota": dict(modo="aceptar_total", nota=True),
    "aceptada_100_sin_nota": dict(modo="aceptar_total", nota=False),
    "parcial_con_nota": dict(modo="aceptar_parcial", nota=True, parcial=20_000),
}
# Las dos celdas que, corregidas, hacían que la fila dejara de ser duplicado.
CORRECCIONES = {
    "otro_valor": dict(valor=35137),
    "otra_fecha_recepcion": dict(fecha_rec="09/09/2026"),
}


def _trabajar(client, db_session, modo, nota, parcial=None):  # noqa: F811
    _importar(db_session)
    g = _la_glosa(db_session)
    campos = {"modo_respuesta": modo}
    if parcial:
        campos["valor_aceptado_parcial"] = parcial
    _reanalizar(client, g, **campos)
    if nota:
        r = client.patch(f"/glosas/{g.id}/nota-credito", json={"numero_nota": "NC-77"})
        assert r.status_code == 200, r.text
    return _la_glosa(db_session)


@pytest.mark.parametrize("correccion", sorted(CORRECCIONES))
@pytest.mark.parametrize("trabajo", sorted(TRABAJOS))
def test_reimportar_no_pisa_la_glosa_contestada(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    auto_respondedor,
    trabajo,
    correccion,
):
    g = _trabajar(client, db_session, **TRABAJOS[trabajo])
    antes = _foto(g)
    assert antes["valor_aceptado"] > 0 and antes["codigo_respuesta"] in ("RE9702", "RE9801")
    ia_antes = len(llamadas_ia)

    res = _importar(db_session, **CORRECCIONES[correccion])

    # No es un duplicado exacto: la fila sí se actualiza…
    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 1, 0)
    # …pero no entra a la IA de la importación.
    assert g.id not in res.glosas_ids_para_auto_responder
    assert g.id in res.glosas_ids_todas
    # Aunque el lote de la importación corriera sobre ella, no la toca.
    auto_respondedor(res.glosas_ids_para_auto_responder + [g.id])
    assert len(llamadas_ia) == ia_antes, "la importación mandó a la IA una glosa ya contestada"

    despues = _la_glosa(db_session)
    assert _foto(despues) == antes
    if TRABAJOS[trabajo]["modo"] == "aceptar_total":
        # El papel sigue aceptando: no lo cambió una defensa de la IA.
        assert "NO ACEPTA" not in _plano(despues.dictamen)
    if correccion == "otra_fecha_recepcion":
        # Lo de la recepción sí se corrige.
        assert despues.fecha_recepcion.date() == datetime(2026, 9, 9).date()
        assert res.to_dict()["contestadas_para_revisar"] == []
    else:
        # El valor nuevo no se guarda: manda lo guardado, y el resumen avisa.
        aviso = res.to_dict()["contestadas_para_revisar"]
        assert len(aviso) == 1, aviso
        assert aviso[0]["glosa_id"] == g.id
        assert aviso[0]["factura"] == FACTURA
        assert aviso[0]["valor_guardado"] == 35136
        assert aviso[0]["valor_del_archivo"] == 35137
        assert any(
            "la entidad cambió el valor de una glosa ya contestada" in a.lower()
            for a in res.advertencias
        ), res.advertencias
    assert res.to_dict()["contestadas_respetadas"] == 1


def test_la_fila_sin_trabajar_se_actualiza_como_antes(db_session, auto_respondedor):  # noqa: F811
    _importar(db_session)
    g = _la_glosa(db_session)
    assert g.estado == "RADICADA" and g.modelo_ia == "importacion_recepcion"

    res = _importar(db_session, valor=35137, fecha_rec="09/09/2026")

    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 1, 0)
    assert g.id in res.glosas_ids_para_auto_responder
    d = _la_glosa(db_session)
    assert d.valor_objetado == 35137
    assert d.fecha_recepcion.date() == datetime(2026, 9, 9).date()
    assert d.estado == "RADICADA" and d.workflow_state == "RADICADA"
    assert "PENDIENTE DE ANÁLISIS" in _plano(d.dictamen)
    assert res.to_dict()["contestadas_para_revisar"] == []
    assert res.to_dict()["contestadas_respetadas"] == 0


def test_el_duplicado_exacto_sigue_igual(client, db_session, llamadas_ia):  # noqa: F811
    g = _trabajar(client, db_session, **TRABAJOS["aceptada_100_con_nota"])
    antes = _foto(g)

    res = _importar(db_session)

    assert (res.creadas, res.actualizadas, res.duplicadas) == (0, 0, 1)
    assert res.glosas_ids_para_auto_responder == []
    assert res.glosas_ids_todas == [g.id]
    assert _foto(_la_glosa(db_session)) == antes
    assert res.to_dict()["contestadas_respetadas"] == 0


def test_la_extemporanea_que_puso_la_importacion_se_rehace(db_session):  # noqa: F811
    """El texto fijo de la extemporánea lo escribe la propia importación: no es
    trabajo de nadie. Si la fecha corregida dice que ya no es extemporánea, la
    glosa vuelve a quedar pendiente y va a la IA, como antes."""
    _importar(db_session, fecha_dgh="30/09/2026", fecha_rec="30/09/2026")
    g = _la_glosa(db_session)
    assert g.estado == "EXTEMPORANEA"

    res = _importar(db_session, fecha_dgh="08/09/2026", fecha_rec="08/09/2026")

    d = _la_glosa(db_session)
    assert d.estado == "RADICADA"
    assert g.id in res.glosas_ids_para_auto_responder
    assert res.to_dict()["contestadas_respetadas"] == 0


def test_la_ratificada_contestada_se_respeta_al_resubir_la_hoja_r(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """La hoja R vuelta a subir con la fecha corregida es la misma glosa en la
    misma etapa: la respuesta del gestor no se cambia por el texto fijo."""
    _importar(db_session, hoja="R")
    g = _la_glosa(db_session)
    assert g.estado == "RATIFICADA"
    _reanalizar(client, g, modo_respuesta="defender")
    g = _la_glosa(db_session)
    assert g.estado == "RATIFICADA" and g.modelo_ia != "importacion_recepcion"
    antes = _foto(g)

    res = _importar(db_session, hoja="R", fecha_rec="09/09/2026")

    assert _foto(_la_glosa(db_session)) == antes
    assert res.to_dict()["contestadas_respetadas"] == 1


def test_la_inicial_contestada_que_llega_ratificada_se_avisa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Una glosa INICIAL ya contestada que llega en la hoja R con la misma
    factura y el mismo consecutivo. Qué hacer con ella lo decide Yesid (es
    plata): mientras tanto se deja como estaba antes de este arreglo —pasa a
    RATIFICADA con el texto fijo— y el resumen lo avisa para que no pase
    callado."""
    g = _trabajar(client, db_session, **TRABAJOS["aceptada_100_sin_nota"])

    res = _importar(db_session, hoja="R", fecha_rec="09/09/2026")

    assert _la_glosa(db_session).estado == "RATIFICADA"
    aviso = res.to_dict()["contestadas_para_revisar"]
    assert [a["glosa_id"] for a in aviso] == [g.id]
    assert aviso[0]["motivo"] == "ratificada"
    assert any("ratificada" in a.lower() and FACTURA in a for a in res.advertencias)


def test_el_auto_respondedor_no_defiende_una_glosa_con_plata_decidida(
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    auto_respondedor,
):
    """El auto-respondedor solo sabe defender («defender», RESPONDIDA): nunca
    trabaja una glosa con lo aceptado mayor que $0, ni aunque el papel todavía
    tenga el letrero. Antes la mandaba a la IA con lo aceptado sin centavos
    (`str(int(...))`) y la dejaba RESPONDIDA."""
    from app.services.recepcion_service import dictamen_pendiente

    g = GlosaRecord(
        eps="COOSALUD",
        factura=FACTURA,
        codigo_glosa="TA0201",
        valor_objetado=40_659.5,
        valor_aceptado=40_659.5,
        estado="RADICADA",
        workflow_state="RADICADA",
        dictamen=dictamen_pendiente(),
        texto_glosa_original=(
            "TA0201 LA TARIFA COBRADA NO CORRESPONDE CON LA PACTADA EN EL CONTRATO "
            "VIGENTE PARA LA CONSULTA 890341H. VALOR OBJETADO $40.659,50"
        ),
    )
    db_session.add(g)
    db_session.commit()

    salida = auto_respondedor([g.id])

    assert salida[0]["estado"] == "YA_PROCESADA", salida
    assert llamadas_ia == []
    d = _la_glosa(db_session)
    assert (d.estado, d.valor_aceptado) == ("RADICADA", 40_659.5)


# ── La pantalla «Importar recepción» lo dice ────────────────────────────────


def _pintar_aviso(resumen: dict) -> str:
    """Corre con Node la función de verdad de static/importar-recepcion.html."""
    import json
    import shutil
    import subprocess
    from pathlib import Path

    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    pagina = Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html"
    t = pagina.read_text(encoding="utf-8")
    i = t.index("function esc(v){")
    j = t.index("function htmlContestadasParaRevisar(d){")
    fin = t.index("\n}\n", j) + 3
    guion = (
        t[i:fin]
        + "\nglobal.window={SDS_FMT:{cop:function(v){return '$'+Number(v||0);}}};"
        + f"\nconsole.log(htmlContestadasParaRevisar({json.dumps(resumen, ensure_ascii=False)}));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_la_pantalla_avisa_el_valor_cambiado(client, db_session, llamadas_ia):  # noqa: F811
    """Con el resumen de verdad de una reimportación con otro valor."""
    _trabajar(client, db_session, **TRABAJOS["aceptada_100_con_nota"])
    resumen = _importar(db_session, valor=35137).to_dict()

    html = _pintar_aviso(resumen)

    assert "La entidad cambió el valor de una glosa ya contestada: revísela." in html
    assert FACTURA in html and f"consecutivo {CONSECUTIVO}" in html
    # Las cifras salen del texto que arma el servidor (con centavos si los hay).
    assert "guardado $35.136" in html and "el archivo trae $35.137" in html
    assert "1 glosa ya estaba contestada." in html
    assert "la respuesta, lo aceptado y el estado quedaron como estaban" in html


def test_la_pantalla_avisa_la_ratificada_y_no_inventa(client, db_session, llamadas_ia):  # noqa: F811
    _trabajar(client, db_session, **TRABAJOS["aceptada_100_sin_nota"])
    resumen = _importar(db_session, hoja="R", fecha_rec="09/09/2026").to_dict()

    html = _pintar_aviso(resumen)

    assert "Llegó como ratificada una glosa que ya estaba contestada: revísela." in html
    assert "estaba ACEPTADA con $35.136 aceptados (RE9702)" in html
    assert "cambió el valor" not in html


def test_la_pantalla_no_dice_nada_si_no_hay_contestadas():
    assert (
        _pintar_aviso({"contestadas_para_revisar": [], "contestadas_respetadas": 0}).strip() == ""
    )
    assert _pintar_aviso({}).strip() == ""


def test_la_pantalla_escapa_lo_que_trae_el_archivo():
    html = _pintar_aviso(
        {
            "contestadas_respetadas": 1,
            "contestadas_para_revisar": [
                {
                    "motivo": "valor",
                    "factura": "<b>HUS1</b>",
                    "consecutivo_dgh": "",
                    "valor_guardado": 1,
                    "valor_del_archivo": 2,
                    "valor_guardado_texto": "<i>$1</i>",
                }
            ],
        }
    )
    assert "<b>HUS1</b>" not in html and "&lt;b&gt;HUS1&lt;/b&gt;" in html
    assert "<i>$1</i>" not in html and "&lt;i&gt;$1&lt;/i&gt;" in html


def test_la_pantalla_llama_al_aviso():
    from pathlib import Path

    t = (Path(__file__).resolve().parents[2] / "static" / "importar-recepcion.html").read_text(
        encoding="utf-8"
    )
    i = t.index("function mostrarResultado(d){")
    j = t.index("\n}\n", i)
    assert "htmlContestadasParaRevisar(d)" in t[i:j]


# ── Séptima revisión en contra (20-10-2026): «la misma etapa» no se decide con
# el estado de ahora ─────────────────────────────────────────────────────────
#
# El arreglo de arriba tomaba por «la misma etapa» una glosa que llegaba en la
# hoja R solo si su `estado` de ese momento decía RATIFICADA. Pero el estado
# cambia: el gestor marca la ratificada «respondida», la EPS la levanta, o el
# gestor registra que la EPS ratificó una inicial. Con eso, volver a subir la
# MISMA hoja R pisaba el papel del gestor, y una inicial que la EPS ratificó se
# quedaba sin el texto fijo y sin aviso. Ahora la importación anota por cuál
# hoja entró la glosa (`etapa_recepcion`) y se compara eso.


def _transicionar(client, g, hacia):  # noqa: F811
    r = client.post(f"/workflow/{g.id}/transicionar", json={"hacia": hacia})
    assert r.status_code == 200, r.text


def _decision_eps(client, g, decision, recuperado=0):  # noqa: F811
    r = client.patch(
        f"/glosas/{g.id}/decision-eps",
        json={"decision_eps": decision, "valor_recuperado": recuperado},
    )
    assert r.status_code == 200, r.text


def test_la_ratificada_contestada_y_marcada_respondida_se_respeta(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Entró por la hoja R, el gestor la contestó y la marcó «respondida».
    Volver a subir la MISMA hoja R con la fecha corregida es la misma etapa:
    no se cambia su papel por el texto fijo ni vuelve a RATIFICADA."""
    _importar(db_session, hoja="R")
    g = _la_glosa(db_session)
    _reanalizar(client, g, modo_respuesta="defender")
    _transicionar(client, g, "RESPONDIDA")
    g = _la_glosa(db_session)
    assert (g.estado, g.workflow_state) == ("RESPONDIDA", "RESPONDIDA")
    antes = _foto(g)

    res = _importar(db_session, hoja="R", fecha_rec="09/09/2026")

    d = _la_glosa(db_session)
    assert _foto(d) == antes, "se perdió el papel del gestor"
    assert d.fecha_recepcion.date() == datetime(2026, 9, 9).date()
    assert res.to_dict()["contestadas_respetadas"] == 1
    assert res.to_dict()["contestadas_para_revisar"] == []
    assert not any("llegó como ratificada" in a.lower() for a in res.advertencias)


def test_la_ratificada_que_la_eps_levanto_se_respeta(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Entró por la hoja R y el gestor registró que la EPS la levantó. Volver a
    subir la misma hoja R no la regresa a RATIFICADA (quedaría RATIFICADA con
    la decisión LEVANTADA: una glosa que se contradice)."""
    _importar(db_session, hoja="R")
    g = _la_glosa(db_session)
    _decision_eps(client, g, "LEVANTADA", 35136)
    g = _la_glosa(db_session)
    assert (g.estado, g.decision_eps) == ("LEVANTADA", "LEVANTADA")
    antes = _foto(g)

    res = _importar(db_session, hoja="R", fecha_rec="09/09/2026")

    d = _la_glosa(db_session)
    assert _foto(d) == antes
    assert d.fecha_recepcion.date() == datetime(2026, 9, 9).date()
    assert res.to_dict()["contestadas_respetadas"] == 1
    assert res.to_dict()["contestadas_para_revisar"] == []


def test_la_inicial_que_la_eps_ratifico_y_llega_en_la_hoja_r_va_como_antes(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Entró por la hoja INICIAL, se contestó y el gestor registró que la EPS la
    ratificó (estado RATIFICADA). Cuando llega la hoja R con la misma factura y
    el mismo consecutivo, se hace como antes del arreglo —el texto fijo de la
    ratificación, directiva de Yesid del 19-05— y se avisa: si es otra etapa o
    la misma glosa lo decide Yesid. Que el estado ya diga RATIFICADA no la
    vuelve «la misma etapa»."""
    _importar(db_session)
    g = _la_glosa(db_session)
    _reanalizar(client, g, modo_respuesta="defender")
    _decision_eps(client, g, "RATIFICADA")
    g = _la_glosa(db_session)
    assert g.estado == "RATIFICADA"

    res = _importar(db_session, hoja="R", fecha_rec="20/09/2026")

    d = _la_glosa(db_session)
    assert "RESPUESTA A GLOSA RATIFICADA" in (d.dictamen or ""), (
        "no se puso el texto fijo de la ratificación"
    )
    assert (d.estado, d.workflow_state) == ("RATIFICADA", "RATIFICADA")
    assert d.modelo_ia == "importacion_recepcion"
    aviso = res.to_dict()["contestadas_para_revisar"]
    assert [(a["glosa_id"], a["motivo"]) for a in aviso] == [(g.id, "ratificada")]
    assert res.to_dict()["contestadas_respetadas"] == 0


def test_la_inicial_que_paso_a_la_hoja_r_queda_en_esa_etapa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Después de pasar de la hoja INICIAL a la R, la glosa ya es de la etapa
    de la ratificación: si el gestor contesta la ratificada y la hoja R se
    vuelve a subir corregida, su respuesta se respeta."""
    g = _trabajar(client, db_session, **TRABAJOS["aceptada_100_sin_nota"])
    _importar(db_session, hoja="R", fecha_rec="09/09/2026")
    g = _la_glosa(db_session)
    assert g.estado == "RATIFICADA"
    _reanalizar(client, g, modo_respuesta="defender")
    _transicionar(client, _la_glosa(db_session), "RESPONDIDA")
    antes = _foto(_la_glosa(db_session))

    res = _importar(db_session, hoja="R", fecha_rec="10/09/2026")

    assert _foto(_la_glosa(db_session)) == antes
    assert res.to_dict()["contestadas_respetadas"] == 1
    assert res.to_dict()["contestadas_para_revisar"] == []


def test_la_glosa_sin_hoja_anotada_que_llega_en_la_hoja_r_se_deja_y_se_avisa(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Una glosa cargada antes de que la importación anotara por cuál hoja
    entró (o hecha a mano en /analizar) no dice de qué etapa es su respuesta.
    Si llega en la hoja R ya contestada, no se sabe si es la misma ratificación
    vuelta a subir o una nueva: lado seguro, se deja como estaba (solo los
    datos de la recepción) y el resumen lo avisa para que el gestor la mire."""
    g = _trabajar(client, db_session, **TRABAJOS["aceptada_100_con_nota"])
    g.etapa_recepcion = None  # como las glosas que ya están en la base
    db_session.commit()
    antes = _foto(_la_glosa(db_session))

    res = _importar(db_session, hoja="R", fecha_rec="09/09/2026", valor=35137)

    d = _la_glosa(db_session)
    assert _foto(d) == antes
    assert d.fecha_recepcion.date() == datetime(2026, 9, 9).date()
    aviso = res.to_dict()["contestadas_para_revisar"]
    assert [(a["glosa_id"], a["motivo"]) for a in aviso] == [(g.id, "ratificada_sin_etapa")]
    assert aviso[0]["valor_del_archivo"] == 35137 and aviso[0]["valor_guardado"] == 35136
    assert res.to_dict()["contestadas_respetadas"] == 1
    assert any("no se sabe si es la misma" in a.lower() and FACTURA in a for a in res.advertencias)


def test_la_tabla_tiene_donde_anotar_la_hoja():
    """La base del hospital ya tiene glosas: la columna hay que agregarla en
    caliente, no solo declararla en el modelo."""
    from tests.codigo_del_arranque import codigo_del_arranque

    assert hasattr(GlosaRecord, "etapa_recepcion")
    assert GlosaRecord.__table__.c.etapa_recepcion.default is None
    assert '("etapa_recepcion", "VARCHAR(20)")' in codigo_del_arranque()


# ── La pantalla escribe los centavos ───────────────────────────────────────


def _pintar_con_el_formato_real(resumen: dict) -> str:
    """Como `_pintar_aviso`, pero con el `window.SDS_FMT` de verdad de
    static/sinac-ux.js (redondea a pesos)."""
    import json
    import shutil
    import subprocess
    from pathlib import Path

    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    static = Path(__file__).resolve().parents[2] / "static"
    t = (static / "importar-recepcion.html").read_text(encoding="utf-8")
    ux = (static / "sinac-ux.js").read_text(encoding="utf-8")
    i = t.index("function esc(v){")
    j = t.index("function htmlContestadasParaRevisar(d){")
    fin = t.index("\n}\n", j) + 3
    guion = (
        "global.window={};global.document={readyState:'loading',addEventListener:function(){}};\n"
        + ux
        + "\n"
        + t[i:fin]
        + f"\nconsole.log(htmlContestadasParaRevisar({json.dumps(resumen, ensure_ascii=False)}));"
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=60, encoding="utf-8"
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_la_pantalla_escribe_los_centavos(client, db_session, llamadas_ia):  # noqa: F811
    """Guardado $40.659,50 y el archivo trae $40.660: el aviso pide revisar
    plata, así que las dos cifras no pueden salir escritas iguales."""
    _importar(db_session, valor=40_659.5)
    g = _la_glosa(db_session)
    _reanalizar(client, g, modo_respuesta="aceptar_total")
    g = _la_glosa(db_session)
    assert (g.valor_objetado, g.valor_aceptado) == (40_659.5, 40_659.5)

    resumen = _importar(db_session, valor=40_660).to_dict()

    aviso = resumen["contestadas_para_revisar"]
    assert [a["motivo"] for a in aviso] == ["valor"]
    html = _pintar_con_el_formato_real(resumen)
    m = re.search(r"guardado (.+?) · el archivo trae (.+?)</li>", html)
    assert m, html
    assert m.group(1) != m.group(2), html
    assert m.group(1) == "$40.659,50" and m.group(2) == "$40.660", html
    # El texto lo arma el servidor, igual al de las advertencias del resumen.
    assert aviso[0]["valor_guardado_texto"] == "$40.659,50"
    assert aviso[0]["valor_del_archivo_texto"] == "$40.660"


def test_la_pantalla_escribe_los_centavos_de_lo_aceptado():
    html = _pintar_con_el_formato_real(
        {
            "contestadas_respetadas": 0,
            "contestadas_para_revisar": [
                {
                    "motivo": "ratificada",
                    "factura": "HUS1",
                    "estado": "ACEPTADA",
                    "codigo_respuesta": "RE9702",
                    "valor_aceptado": 40_659.5,
                    "valor_aceptado_texto": "$40.659,50",
                }
            ],
        }
    )
    assert "estaba ACEPTADA con $40.659,50 aceptados (RE9702)" in html, html


def test_la_pantalla_avisa_la_glosa_sin_hoja_anotada(client, db_session, llamadas_ia):  # noqa: F811
    """Con el resumen de verdad: dice que se dejó como estaba, con las dos
    cifras si el valor cambió, y no dice que se pasó a RATIFICADA."""
    g = _trabajar(client, db_session, **TRABAJOS["aceptada_100_sin_nota"])
    g.etapa_recepcion = None
    db_session.commit()
    resumen = _importar(db_session, hoja="R", fecha_rec="09/09/2026", valor=35137).to_dict()

    html = _pintar_con_el_formato_real(resumen)

    assert (
        "Llegó en la hoja de ratificadas una glosa ya contestada que no tiene anotado "
        "por cuál hoja entró: revísela." in html
    ), html
    assert "se dejaron como estaban" in html
    assert "está ACEPTADA con $35.136 aceptados (RE9702)" in html, html
    assert "guardado $35.136 · el archivo trae $35.137" in html, html
    assert "Se pasaron a RATIFICADA" not in html
    assert "1 glosa ya estaba contestada." in html


# ── 17-11-2026: una glosa ratificada no sale extemporánea al re-analizarla ───
#
# Recorrido paso a paso, paso 8. Se pasó una factura de prueba por toda la
# cadena: radicada, glosada a tiempo, contestada y luego ratificada. La hoja de
# ratificadas del libro de Cartera no trae la fecha en que se radicó la factura.
#
# El 17-11 esa fecha se borraba de la glosa al pasar a RATIFICADA. Se probó
# conservarla y se quitó: la fecha de recepción pasa a ser la de la
# ratificación, y «Re-analizar» contaba los días hábiles entre las dos. Con la
# de radicación guardada escribía RE9502 («glosa no procede, aceptación
# tácita») en una glosa que había llegado a tiempo.
#
# 18-11-2026 (MC-24). Yesid decidió qué se conserva de la primera respuesta:
# «todo porque es lo que se va a llevar a conciliar». La fecha ya no se borra,
# y lo que se cuida es otra cosa: que nadie la use para contar el plazo
# (`glosa_ratificada.radicacion_para_el_plazo`). Estas pruebas cuidan que nadie
# le quite esa regla a un camino sin mirar la extemporaneidad.


def _contestada_y_luego_ratificada(client, db_session):  # noqa: F811
    """La glosa llega a los 7 días hábiles de radicada la factura (28-08 →
    08-09), se defiende, y la ratificación llega el 20-10: a más de 20 días
    hábiles de la radicación. La fila de la ratificación no trae esa fecha."""
    _importar(db_session)
    _reanalizar(client, _la_glosa(db_session))
    antes = _la_glosa(db_session)
    assert antes.fecha_radicacion_factura is not None
    assert "EXTEMPOR" not in _plano(antes.dictamen)
    _importar(db_session, hoja="R", fecha_rec="20/10/2026", fecha_dgh="20/10/2026", fecha_rad=None)
    return _la_glosa(db_session)


def test_la_ratificada_conserva_la_radicacion_y_no_la_cuenta_en_el_plazo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    from app.services.glosa_ratificada import radicacion_para_el_plazo
    from app.services.glosa_service import DIAS_HABILES_LIMITE_EXTEMPORANEA
    from app.services.recepcion_service import _dias_habiles

    g = _contestada_y_luego_ratificada(client, db_session)
    assert g.estado == "RATIFICADA"  # P-93: se hace como antes
    # MC-24: la fecha de la primera etapa sigue en la glosa…
    assert f"{g.fecha_radicacion_factura:%d/%m/%Y}" == "28/08/2026"
    # …y con la recepción guardada, que ya es la de la ratificación, daría una
    # extemporaneidad que no es: la glosa inicial llegó a los 7 días hábiles.
    assert f"{g.fecha_recepcion:%d/%m/%Y}" == "20/10/2026"
    dias = _dias_habiles(g.fecha_radicacion_factura, g.fecha_recepcion)
    assert dias > DIAS_HABILES_LIMITE_EXTEMPORANEA, dias
    # Por eso no entra a la cuenta del plazo.
    assert radicacion_para_el_plazo(g) is None


def test_re_analizar_la_ratificada_no_escribe_extemporaneidad(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _contestada_y_luego_ratificada(client, db_session)

    _reanalizar(client, g)

    despues = _la_glosa(db_session)
    assert despues.codigo_respuesta != "RE9502", despues.codigo_respuesta
    papel = _plano(despues.dictamen)
    assert "EXTEMPOR" not in papel and "ACEPTACIÓN TÁCITA" not in papel


# ── 17-11-2026 (P-221): «Re-analizar» una ratificada la rehace como ratificada ──
#
# Yesid, 17-11-2026: «dale, arregle lo de P-221». La glosa que llega ratificada
# queda con su texto fijo, pero la flecha de «Analizar» la rehacía con la etapa
# guardada, «RESPUESTA A GLOSA»: el texto de ratificada se cambiaba por una
# defensa de respuesta inicial. La regla está en `services/glosa_ratificada.py`.

RATIFICADA_DEL_AREA = "SE MANTIENE LA RESPUESTA DADA"


def _es_la_respuesta_de_ratificada(glosa) -> bool:
    papel = _plano(glosa.dictamen)
    return "GLOSA RATIFICADA" in papel and RATIFICADA_DEL_AREA in papel


def test_re_analizar_la_ratificada_escribe_la_respuesta_de_ratificada(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    g = _contestada_y_luego_ratificada(client, db_session)
    ia_antes = len(llamadas_ia)

    _reanalizar(client, g)

    despues = _la_glosa(db_session)
    assert _es_la_respuesta_de_ratificada(despues), _plano(despues.dictamen)[:300]
    # No es la defensa de respuesta inicial que escribía la IA de la prueba.
    assert "SE SOLICITA EL LEVANTAMIENTO TOTAL" not in _plano(despues.dictamen)
    assert (despues.estado, despues.codigo_respuesta) == ("RATIFICADA", "RE9901")
    # La ratificada de una EPS va con el texto fijo del área: no gasta IA.
    assert len(llamadas_ia) == ia_antes


def test_la_ratificada_marcada_respondida_se_sigue_rehaciendo_como_ratificada(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Al marcarla respondida el estado deja de decir RATIFICADA. El motor
    conserva por cuál hoja entró, y con eso la sigue tratando como ratificación."""
    g = _contestada_y_luego_ratificada(client, db_session)
    r = client.post(f"/workflow/{g.id}/transicionar", json={"hacia": "RESPONDIDA", "nota": "ok"})
    assert r.status_code == 200, r.text
    marcada = _la_glosa(db_session)
    assert (marcada.estado, marcada.etapa_recepcion) == ("RESPONDIDA", "RATIFICADA")
    ia_antes = len(llamadas_ia)

    _reanalizar(client, marcada)

    despues = _la_glosa(db_session)
    assert _es_la_respuesta_de_ratificada(despues), _plano(despues.dictamen)[:300]
    assert despues.estado == "RESPONDIDA" and len(llamadas_ia) == ia_antes


def test_la_glosa_dice_con_que_etapa_se_va_a_rehacer(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Lo que la pantalla muestra en la pastilla «Etapa» antes de la flecha."""
    _importar(db_session)
    g = _la_glosa(db_session)
    antes = client.get(f"/glosas/{g.id}").json()
    assert (antes["etapa"], antes["etapa_al_reanalizar"]) == (
        "RESPUESTA A GLOSA",
        "RESPUESTA A GLOSA",
    )

    _reanalizar(client, g)
    _importar(db_session, hoja="R", fecha_rec="20/10/2026", fecha_dgh="20/10/2026", fecha_rad=None)

    despues = client.get(f"/glosas/{g.id}").json()
    # Lo guardado no se toca: solo cambia con qué etapa se pide el escrito.
    assert (despues["etapa"], despues["etapa_al_reanalizar"]) == (
        "RESPUESTA A GLOSA",
        "RATIFICACION",
    )


def test_una_glosa_sin_ratificar_se_rehace_como_antes(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    _importar(db_session)
    g = _la_glosa(db_session)
    ia_antes = len(llamadas_ia)

    _reanalizar(client, g)

    despues = _la_glosa(db_session)
    assert len(llamadas_ia) > ia_antes
    assert not _es_la_respuesta_de_ratificada(despues)
    assert "SE SOLICITA EL LEVANTAMIENTO TOTAL" in _plano(despues.dictamen)


def test_la_ratificada_de_una_aseguradora_se_analiza_como_ratificacion(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """Con una aseguradora la ratificación no va con el texto fijo: el motor
    analiza el motivo (decisión del área, 25-08-2026). También ahí la flecha
    la rehace como ratificación, y esa sí llama a la IA."""
    g = _contestada_y_luego_ratificada(client, db_session)
    g.eps = "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT"
    db_session.commit()
    ia_antes = len(llamadas_ia)

    _reanalizar(client, g)

    despues = _la_glosa(db_session)
    papel = _plano(despues.dictamen)
    assert len(llamadas_ia) > ia_antes
    assert "GLOSA RATIFICADA - SE MANTIENE RESPUESTA INICIAL" in papel, papel[:300]
    assert (despues.estado, despues.codigo_respuesta) == ("RATIFICADA", "RE9901")


def test_la_auditoria_previa_de_una_ratificada_sigue_siendo_un_diagnostico(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """«Auditoría previa» (panel «Reanalizar») es un análisis interno, no una
    respuesta: va con la etapa guardada, como antes de P-221. Con la de
    ratificación salía el texto fijo de ratificada bajo el título «Diagnóstico
    neutral», y el gestor se quedaba sin diagnóstico."""
    g = _contestada_y_luego_ratificada(client, db_session)
    ia_antes = len(llamadas_ia)

    _reanalizar(client, g, modo_respuesta="auditoria_previa")

    despues = _la_glosa(db_session)
    papel = _plano(despues.dictamen)
    assert "AUDITORÍA PREVIA" in papel, papel[:300]
    # Lo escribe la IA, como antes; no es el texto fijo de ratificada.
    assert len(llamadas_ia) > ia_antes
    assert despues.modelo_ia != "texto_fijo" and RATIFICADA_DEL_AREA not in papel, papel[:400]
    # No es una respuesta: ni el estado ni el código cambian.
    assert (despues.estado, despues.codigo_respuesta) == ("RATIFICADA", "RE9901")


def test_el_lote_tambien_rehace_la_ratificada_como_ratificada(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    """«Regenerar» en lote pasaba por el mismo hueco."""
    g = _contestada_y_luego_ratificada(client, db_session)
    ia_antes = len(llamadas_ia)

    r = client.post("/glosas/generar-lote", json={"glosa_ids": [g.id], "sobrescribir": True})

    assert r.status_code == 200, r.text
    despues = _la_glosa(db_session)
    assert _es_la_respuesta_de_ratificada(despues), (r.json(), _plano(despues.dictamen)[:300])
    assert len(llamadas_ia) == ia_antes
