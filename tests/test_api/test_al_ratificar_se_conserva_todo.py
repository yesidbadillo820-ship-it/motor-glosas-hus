"""Al llegar la ratificación se conserva todo lo de la primera etapa (MC-24, 18-11-2026).

Yesid, al preguntarle qué se conserva de la primera respuesta cuando la glosa
llega ratificada (P-93): «todo porque es lo que se va a llevar a conciliar».

LO QUE PASABA. La fila de la hoja de ratificadas escribía encima todos los datos
de la glosa, también los vacíos. Esa hoja no trae la fecha en que se radicó la
factura, ni el radicado, ni la referencia, ni el tipo de glosa, ni el médico
(comprobado con el libro de Cartera del 17-11-2026: 11 columnas). Todo eso se
borraba de la glosa.

LO QUE QUEDA.
- Lo que la hoja de ratificadas no trae, no se borra.
- Lo que sí cambia (la recepción, el valor, lo aceptado) queda dicho en la nota
  del historial, que es la que la mesa de conciliación muestra.
- La fecha de radicación conservada NO entra a la cuenta del plazo: la
  recepción guardada ya es la de la ratificación, y entre las dos hay 36 días
  hábiles en una glosa que llegó a los 7. El 17-11 esa cuenta escribía RE9502
  («aceptación tácita») de más. La regla está en
  `glosa_ratificada.radicacion_para_el_plazo`.

El libro es inventado, con los encabezados del real. No hay datos de pacientes
ni de personal. Corre el motor de verdad, con la IA reemplazada por un texto.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from types import SimpleNamespace

from openpyxl import Workbook

from app.models.db import DictamenVersionRecord, GlosaRecord
from app.services import recepcion_service as rs
from app.services.glosa_ratificada import (
    la_recepcion_es_de_la_ratificacion,
    radicacion_para_el_plazo,
)
from app.services.glosa_service import GlosaService
from app.services.recepcion_service import RecepcionService
from tests.test_api.test_revision_b_plata import (  # noqa: F401 — fixtures
    client,
    db_session,
    llamadas_ia,
)
from tests.test_services.test_las_devoluciones_no_son_glosas import CONCEPTOS, INICIAL

# Los encabezados de la hoja RATIFICADA, tal como vienen en el libro del 17-11-2026.
RATIFICADA = [
    "RESPONSABLE",
    "FECHA ENTREGA",
    "FECHA DE DOCUMENTO (DGH)",
    "FECHA NOTIFICACION OBJECIÓN",
    "EMPRESA",
    "NUMERO DE FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "FECHA VENCIMIENTO",
    "OBSERVACION RECEPCION",
    "TECNICO QUE RECEPCIONO",
]
FACTURA = "HUS0000580001"
CONSECUTIVO = "300001"
COOSALUD = "C240031 - COOSALUD ENTIDAD PROMOTORA DE SALUD"
MUNDIAL = "A990001 - SEGUROS MUNDIAL SOAT"
DEFENSA = "SE SOLICITA EL LEVANTAMIENTO TOTAL"


def _concepto(estado: str) -> list:
    return [
        estado,
        "Administrativo",
        FACTURA,
        CONSECUTIVO,
        4500000,
        "900226715",
        "AU0601",
        "1478201",
        "En la factura se adicionan cobros de recargos no pactados",
        "890341H",
        "CONSULTA DE CONTROL O DE SEGUIMIENTO",
        35136,
        "AU0601 SERVICIO OBJETADO POR LA ENTIDAD (890341H-CONSULTA DE CONTROL) $35.136",
    ]


def _libro_inicial(radicacion="28/08/2026", recibida="08/09/2026", entidad=COOSALUD) -> bytes:
    """La glosa llega a los 7 días hábiles de radicada la factura."""
    wb = Workbook()
    h = wb.active
    h.title = "INICIAL"
    h.append(["ENTREGA GLOSA INICIAL"])  # el título que trae el libro real
    h.append(INICIAL)
    h.append(
        [
            "GESTOR UNO",
            "10/09/2026",
            radicacion,
            recibida,
            recibida,
            entidad,
            FACTURA,
            CONSECUTIVO,
            35136,
            "29/09/2026",
            "N",
            7,
            "GI-33-0001-2026",
            "REF-77",
            "LLEGO POR CORREO",
            "TECNICO UNO",
            "Administrativo",
            "MEDICO UNO",
        ]
    )
    h = wb.create_sheet("I")
    h.append(CONCEPTOS)
    h.append(_concepto("Glosa_Inicial"))
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _libro_ratificada(observacion="", entidad=COOSALUD) -> bytes:
    """La ratificación llega el 20-10: a 36 días hábiles de la radicación."""
    wb = Workbook()
    h = wb.active
    h.title = "RATIFICADA"
    h.append(["ENTREGA GLOSA RATIFICADA"])
    h.append(RATIFICADA)
    h.append(
        [
            "GESTOR DOS",
            "21/10/2026",
            "20/10/2026",
            "20/10/2026",
            entidad,
            FACTURA,
            CONSECUTIVO,
            35136,
            "10/11/2026",
            observacion,
            "TECNICO DOS",
        ]
    )
    h = wb.create_sheet("R")
    h.append(CONCEPTOS)
    h.append(_concepto("Glosa_Ratificada"))
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _la_glosa(db_session) -> GlosaRecord:  # noqa: F811
    db_session.expire_all()
    return db_session.query(GlosaRecord).filter(GlosaRecord.factura == FACTURA).one()


def _reanalizar(client, g, **campos):  # noqa: F811
    r = client.post(f"/glosas/{g.id}/reanalizar", json={"tono": "conciliador"} | campos)
    assert r.status_code == 200, r.text


def _plano(html) -> str:
    import re

    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip().upper()


def _contestada_y_ratificada(client, db_session, observacion="", entidad=COOSALUD, **modo):  # noqa: F811
    resumen = RecepcionService(db_session).procesar_excel(_libro_inicial(entidad=entidad))
    assert resumen.creadas == 1, resumen.to_dict()
    _reanalizar(client, _la_glosa(db_session), **modo)
    antes = _la_glosa(db_session)
    assert antes.etapa_recepcion == "INICIAL" and "EXTEMPOR" not in _plano(antes.dictamen)
    resumen = RecepcionService(db_session).procesar_excel(
        _libro_ratificada(observacion, entidad=entidad)
    )
    assert resumen.ratificadas == 1, resumen.to_dict()
    return _la_glosa(db_session)


def _nota(db_session, glosa_id) -> str:  # noqa: F811
    version = (
        db_session.query(DictamenVersionRecord)
        .filter(DictamenVersionRecord.glosa_id == glosa_id)
        .filter(DictamenVersionRecord.accion == rs.ACCION_ANTES_DE_RATIFICAR)
        .one()
    )
    return version.mensaje_refinar


# ── 1. Lo que la hoja de ratificadas no trae, no se borra ────────────────────


def test_lo_que_la_hoja_de_ratificadas_no_trae_no_se_borra(client, db_session, llamadas_ia):  # noqa: F811
    g = _contestada_y_ratificada(client, db_session)

    assert (g.estado, g.etapa_recepcion) == ("RATIFICADA", "RATIFICADA")
    # De la primera etapa: la hoja RATIFICADA no tiene estas columnas.
    assert f"{g.fecha_radicacion_factura:%d/%m/%Y}" == "28/08/2026"
    assert g.numero_radicado == "GI-33-0001-2026"
    assert g.radicado_info == "GI-33-0001-2026"
    assert g.referencia == "REF-77"
    assert g.tipo_glosa_excel == "Administrativo"
    assert g.profesional_medico == "MEDICO UNO"
    assert g.es_devolucion == "N"
    # Lo que tardó la entidad en glosar: 7 días hábiles, no 0.
    assert g.dias_radicacion_dgh == 7
    # La fila no trajo observación: la de la primera etapa sigue.
    assert g.observacion_tecnico == "LLEGO POR CORREO"


def test_lo_que_la_fila_si_trae_se_actualiza(client, db_session, llamadas_ia):  # noqa: F811
    """La ratificación sigue mandando en lo suyo: quién la tiene, cuándo llegó
    y cuándo vence."""
    g = _contestada_y_ratificada(client, db_session, observacion="RATIFICAN POR TARIFA")

    assert g.observacion_tecnico == "RATIFICAN POR TARIFA"
    assert (g.gestor_nombre, g.tecnico_recepcion) == ("GESTOR DOS", "TECNICO DOS")
    assert f"{g.fecha_recepcion:%d/%m/%Y}" == "20/10/2026"
    assert f"{g.fecha_documento_dgh:%d/%m/%Y}" == "20/10/2026"
    assert f"{g.fecha_vencimiento:%d/%m/%Y}" == "10/11/2026"


def test_la_glosa_que_nadie_habia_contestado_tambien_conserva_lo_suyo(db_session):  # noqa: F811
    """No hay respuesta que guardar, pero los datos de la primera etapa siguen."""
    RecepcionService(db_session).procesar_excel(_libro_inicial())
    RecepcionService(db_session).procesar_excel(_libro_ratificada())

    g = _la_glosa(db_session)
    assert g.estado == "RATIFICADA"
    assert f"{g.fecha_radicacion_factura:%d/%m/%Y}" == "28/08/2026"
    assert (g.numero_radicado, g.dias_radicacion_dgh) == ("GI-33-0001-2026", 7)


def test_la_que_entra_por_primera_vez_por_esa_hoja_queda_como_antes(db_session):  # noqa: F811
    """No había nada que conservar: no se inventa ningún dato."""
    RecepcionService(db_session).procesar_excel(_libro_ratificada())

    g = _la_glosa(db_session)
    assert (g.estado, g.etapa_recepcion) == ("RATIFICADA", "RATIFICADA")
    assert g.fecha_radicacion_factura is None and not g.numero_radicado
    assert not g.dias_radicacion_dgh and not g.tipo_glosa_excel


def test_volver_a_subir_la_hoja_de_ratificadas_tampoco_borra(client, db_session, llamadas_ia):  # noqa: F811
    _contestada_y_ratificada(client, db_session)

    RecepcionService(db_session).procesar_excel(_libro_ratificada("CELDA CORREGIDA"))

    g = _la_glosa(db_session)
    assert f"{g.fecha_radicacion_factura:%d/%m/%Y}" == "28/08/2026"
    assert (g.numero_radicado, g.referencia) == ("GI-33-0001-2026", "REF-77")


def test_solo_cambia_la_fila_de_una_ratificada(db_session):  # noqa: F811
    """Una hoja INICIAL corregida sigue actualizando como siempre: si trae la
    celda vacía, se guarda vacía."""
    RecepcionService(db_session).procesar_excel(_libro_inicial())
    assert not rs._se_conserva_al_ratificar(_la_glosa(db_session), "valor_objetado", None)
    assert not rs._se_conserva_al_ratificar(_la_glosa(db_session), "gestor_nombre", "")


# ── 2. Lo que cambia queda dicho en el historial (lo ve la mesa) ─────────────


def test_la_nota_dice_lo_que_tenia_la_glosa_inicial(client, db_session, llamadas_ia):  # noqa: F811
    g = _contestada_y_ratificada(client, db_session)

    nota = _nota(db_session, g.id)

    assert nota.startswith("Respuesta a la glosa inicial, guardada al llegar la ratificación.")
    # La recepción y el documento del DGH pasan a ser los de la ratificación.
    assert "La glosa inicial se recibió el 08/09/2026 (documento del DGH del 08/09/2026)." in nota
    assert "Valor objetado: $35.136; aceptado en esa respuesta: $0." in nota
    assert "Número de radicado que tenía: GI-33-0001-2026." in nota
    assert "La factura se radicó el 28/08/2026." in nota


def test_lo_aceptado_en_la_primera_respuesta_queda_anotado(client, db_session, llamadas_ia):  # noqa: F811
    """La fila de la ratificación deja lo aceptado en $0 (P-93, sin decidir:
    es plata). Lo que se había aceptado no se pierde: queda en la nota."""
    g = _contestada_y_ratificada(client, db_session, modo_respuesta="aceptar_total")

    assert float(g.valor_aceptado or 0) == 0.0  # como antes; lo decide Yesid
    nota = _nota(db_session, g.id)
    assert "Valor objetado: $35.136; aceptado en esa respuesta: $35.136." in nota


def test_la_nota_no_inventa_fechas_ni_valores():
    """Sin dato en la glosa, la nota no dice nada de ese dato."""
    solo_fecha = SimpleNamespace(fecha_recepcion=datetime(2026, 9, 8))
    assert rs._nota_de_la_respuesta_inicial(solo_fecha) == (
        "Respuesta a la glosa inicial, guardada al llegar la ratificación. "
        "La glosa inicial se recibió el 08/09/2026."
    )
    sin_valor = SimpleNamespace(valor_objetado=0, valor_aceptado=0)
    assert rs._nota_de_la_respuesta_inicial(sin_valor) == (
        "Respuesta a la glosa inicial, guardada al llegar la ratificación."
    )


# ── 3. La fecha conservada no cuenta el plazo ────────────────────────────────


def test_la_regla_solo_aplica_a_la_que_paso_por_la_hoja_de_ratificadas():
    fecha = datetime(2026, 8, 28)
    por_la_hoja = SimpleNamespace(etapa_recepcion=" ratificada ", fecha_radicacion_factura=fecha)
    assert la_recepcion_es_de_la_ratificacion(por_la_hoja)
    assert radicacion_para_el_plazo(por_la_hoja) is None
    # La que alguien marcó ratificada a mano conserva su recepción inicial:
    # sus dos fechas sí miden el plazo, como siempre.
    a_mano = SimpleNamespace(
        etapa_recepcion="INICIAL",
        estado="RATIFICADA",
        decision_eps="RATIFICADA",
        fecha_radicacion_factura=fecha,
    )
    assert not la_recepcion_es_de_la_ratificacion(a_mano)
    assert radicacion_para_el_plazo(a_mano) == fecha
    # Una glosa corriente, y una sin esos datos.
    assert radicacion_para_el_plazo(SimpleNamespace(fecha_radicacion_factura=fecha)) == fecha
    assert radicacion_para_el_plazo(SimpleNamespace()) is None


def test_la_pantalla_recibe_la_fecha_y_aparte_la_que_cuenta_el_plazo(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
):
    RecepcionService(db_session).procesar_excel(_libro_inicial())
    inicial = client.get(f"/glosas/{_la_glosa(db_session).id}").json()
    assert inicial["fecha_radicacion_factura"].startswith("2026-08-28")
    assert inicial["radicacion_para_el_plazo"] == "2026-08-28"

    _reanalizar(client, _la_glosa(db_session))
    RecepcionService(db_session).procesar_excel(_libro_ratificada())
    ratificada = client.get(f"/glosas/{_la_glosa(db_session).id}").json()

    # La ficha la sigue mostrando; el campo que cuenta el plazo va vacío.
    assert ratificada["fecha_radicacion_factura"].startswith("2026-08-28")
    assert ratificada["radicacion_para_el_plazo"] is None
    assert ratificada["etapa_al_reanalizar"] == "RATIFICACION"
    # Y la ficha de la bandeja, que es donde el gestor la ve.
    caso = client.get(f"/bandeja-glosas/{_la_glosa(db_session).id}").json()["caso"]
    assert caso["fecha_radicacion_factura"].startswith("2026-08-28")
    assert caso["radicado"] == "GI-33-0001-2026"


def test_re_analizar_no_escribe_extemporaneidad(client, db_session, llamadas_ia):  # noqa: F811
    g = _contestada_y_ratificada(client, db_session)

    _reanalizar(client, g)

    despues = _la_glosa(db_session)
    papel = _plano(despues.dictamen)
    assert despues.codigo_respuesta == "RE9901", despues.codigo_respuesta
    assert "EXTEMPOR" not in papel and "ACEPTACIÓN TÁCITA" not in papel
    assert "SE MANTIENE LA RESPUESTA DADA" in papel
    # Y la fecha sigue ahí después de rehacer el escrito.
    assert f"{despues.fecha_radicacion_factura:%d/%m/%Y}" == "28/08/2026"


def _con_la_ia_a_la_vista(monkeypatch) -> list[str]:
    """Lo que el motor le manda a la IA (el pedido del usuario), para leerlo."""
    pedidos: list[str] = []

    async def _ia(self, system, user, eps="", codigo="", **kw):
        pedidos.append(user)
        return (
            "<argumento>LA ESE HUS NO ACEPTA LA GLOSA AU0601 PORQUE EL SERVICIO SE PRESTÓ "
            "CON LA AUTORIZACIÓN NÚMERO 123 VIGENTE. SE SOLICITA EL LEVANTAMIENTO TOTAL."
            "</argumento>",
            "prueba/fija",
        )

    monkeypatch.setattr(GlosaService, "_llamar_ia", _ia)
    return pedidos


def test_la_auditoria_previa_no_le_dice_a_la_ia_que_es_extemporanea(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    monkeypatch,
):
    """«Auditoría previa» va con la etapa guardada («RESPUESTA A GLOSA»): era
    el camino por donde la fecha conservada daba 36 días y el texto de
    extemporánea, sin llamar a la IA."""
    g = _contestada_y_ratificada(client, db_session)
    pedidos = _con_la_ia_a_la_vista(monkeypatch)

    _reanalizar(client, g, modo_respuesta="auditoria_previa")

    despues = _la_glosa(db_session)
    papel = _plano(despues.dictamen)
    assert pedidos, "la auditoría previa la escribe la IA"
    assert all("(EXTEMPORÁNEA)" not in p for p in pedidos)
    assert "AUDITORÍA PREVIA" in papel and "ACEPTACIÓN TÁCITA" not in papel
    assert (despues.estado, despues.codigo_respuesta) != ("RATIFICADA", "RE9502")


def test_a_una_aseguradora_tampoco_se_le_cuentan_esos_dias(
    client,  # noqa: F811
    db_session,  # noqa: F811
    llamadas_ia,  # noqa: F811
    monkeypatch,
):
    """La ratificada de una aseguradora no va por texto fijo: la IA analiza el
    motivo (decisión del área, 25-08-2026). Con la fecha conservada le llegaba
    «36 días hábiles (EXTEMPORÁNEA)»."""
    g = _contestada_y_ratificada(client, db_session, entidad=MUNDIAL)
    pedidos = _con_la_ia_a_la_vista(monkeypatch)

    _reanalizar(client, g)

    assert all("(EXTEMPORÁNEA)" not in p for p in pedidos), pedidos[:1]
    papel = _plano(_la_glosa(db_session).dictamen)
    assert "ACEPTACIÓN TÁCITA" not in papel and "GLOSA EXTEMPORÁNEA" not in papel


def test_el_texto_fijo_en_lote_la_trata_como_ratificada(client, db_session, llamadas_ia):  # noqa: F811
    """También cuando el gestor ya la marcó respondida: el estado deja de decir
    RATIFICADA, y la glosa sigue siendo una ratificación (PN-41)."""
    from app.services.texto_fijo_detector import clasificar_texto_fijo

    g = _contestada_y_ratificada(client, db_session)
    assert clasificar_texto_fijo(g)["tipo"] == "RATIFICADA"

    g.estado = g.workflow_state = "RESPONDIDA"
    assert clasificar_texto_fijo(g)["tipo"] == "RATIFICADA"
    # Aunque no tuviera los días guardados y hubiera que contarlos por fechas.
    g.dias_radicacion_dgh = 0
    assert clasificar_texto_fijo(g)["tipo"] == "RATIFICADA"
    db_session.rollback()


def test_el_lote_la_rehace_como_ratificada(client, db_session, llamadas_ia):  # noqa: F811
    g = _contestada_y_ratificada(client, db_session)
    ia_antes = len(llamadas_ia)

    r = client.post("/glosas/generar-lote", json={"glosa_ids": [g.id], "sobrescribir": True})

    assert r.status_code == 200, r.text
    papel = _plano(_la_glosa(db_session).dictamen)
    assert "SE MANTIENE LA RESPUESTA DADA" in papel and "EXTEMPOR" not in papel
    assert len(llamadas_ia) == ia_antes


# ── 4. Los avisos de «extemporánea sin su texto» no salen en una ratificada ──

TEXTO_DE_RATIFICADA = "ESE HUS NO ACEPTA GLOSA RATIFICADA. SE MANTIENE LA RESPUESTA DADA."
TEXTO_DE_DEFENSA = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO TOTAL."


class _SinTarifas:
    """Una base que no tiene tarifas ni contratos: solo se prueba el texto."""

    def query(self, *_a, **_k):
        return self

    def filter(self, *_a, **_k):
        return self

    def limit(self, _n):
        return self

    def all(self):
        return []

    def first(self):
        return None


def _fue_extemporanea(texto: str, **campos) -> SimpleNamespace:
    """La entidad tardó 25 días hábiles en glosar: ese dato ahora se conserva."""
    base = dict(
        id=1,
        eps="COOSALUD",
        dictamen=texto,
        dictamen_generado_en=None,
        codigo_respuesta="RE9901",
        codigo_glosa="AU0601",
        etapa="RESPUESTA A GLOSA",
        estado="RATIFICADA",
        dias_radicacion_dgh=25,
        etapa_recepcion="RATIFICADA",
    )
    return SimpleNamespace(**(base | campos))


def test_el_aviso_de_escrito_viejo_no_pide_el_texto_de_extemporanea():
    from app.services.dictamen_stale import motivo_stale

    aviso = motivo_stale(_fue_extemporanea(TEXTO_DE_RATIFICADA), _SinTarifas())

    assert not aviso or "extempor" not in aviso.lower(), aviso


def test_ese_aviso_sigue_saliendo_en_la_que_no_esta_ratificada():
    from app.services.dictamen_stale import motivo_stale

    glosa = _fue_extemporanea(TEXTO_DE_DEFENSA, estado="RESPONDIDA", etapa_recepcion="INICIAL")

    assert "extemporánea (25 días)" in motivo_stale(glosa, _SinTarifas())


def test_el_revisor_del_escrito_tampoco_lo_pide():
    from app.services.auditor_dictamen import auditar_dictamen

    def _titulos(glosa) -> list[str]:
        return [h["titulo"] for h in auditar_dictamen(glosa, _SinTarifas())["hallazgos"]]

    assert "Extemporánea sin texto canónico" not in _titulos(_fue_extemporanea(TEXTO_DE_RATIFICADA))
    sin_ratificar = _fue_extemporanea(
        TEXTO_DE_DEFENSA, estado="RESPONDIDA", etapa_recepcion="INICIAL"
    )
    assert "Extemporánea sin texto canónico" in _titulos(sin_ratificar)
