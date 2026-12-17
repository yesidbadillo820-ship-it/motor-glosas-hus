"""El escrito que cambió sin el análisis pasa por los frenos (P-256, 26-11-2026).

El 26-11, en el TA0201 de la HUS0000577566 (FAMISANAR), el escrito tenía un solo dato
malo. Hubo que corregirlo con «Refinar» y salió mal dos veces: la segunda, la IA
reescribió el escrito entero, quitó el contrato y la vigencia y agregó que lo
reconocido «no cuenta con fundamento». El escrito siguió LISTO. Yesid, ese mismo día:
«ya vimos que el boton refinar empeora el escrito en vez de mejorarlo», y sobre las
dos propuestas de P-256: «haga las dos».

1. **«Corregir a mano»**: el gestor cambia el escrito él mismo, sin IA. El texto se
   guarda tal cual lo escribió.
2. **«Refinar» con frenos**: lo que devuelve la IA no queda LISTO sin pasar por los
   frenos.

Las dos usan esta revisión. No llama a la IA ni reescribe el texto: frena, no corrige
(MP-13, Yesid, 28-10). Mira lo que se puede mirar con lo que la glosa tiene guardado
(su texto, su código, lo aceptado, los soportes que se leyeron al analizar):

- la revisión de citas contra el corpus de normas (`verificar_citas`);
- el escrito que acepta sin «Valor aceptado» (MG-25);
- el cobro doble y la diferencia de cantidades: el escrito que los niega sin el
  registro, el que no trae la oración del hospital y el que ofrece reconocer el valor
  (MG-01, P-186, P-251). Solo si el análisis puso el aviso del caso;
- el código que el escrito le atribuye a la entidad, el documento que la glosa no pide
  y el código que no sale de ninguna parte (MG-29);
- la frase que la glosa le manda escribir a quien responde (P-202);
- sin la fecha del servicio, el escrito que afirma el contrato o su tarifa (H07), y la
  respuesta de tarifa sin una sola cifra. Estos dos los encontró la prueba en el
  navegador del 26-11: el gestor quitaba la frase y el recuadro seguía ahí.

Los recuadros de esos frenos son del escrito de antes: se quitan y se ponen los que
salgan del escrito nuevo. Los demás avisos del dictamen se quedan como estaban. Si
alguno es de un defecto del escrito que esta revisión no puede volver a mirar (porque
necesita lo que el motor leyó al analizar), queda en `sin_revisar`: la pantalla lo
dice, y si el gestor ya lo arregló, vuelve a analizar el concepto.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

#: `veredicto_origen` de la glosa cuando el veredicto salió de esta revisión.
ORIGEN_REFINAR = "REFINAR"
ORIGEN_A_MANO = "A_MANO"

# Las marcas de los avisos del caso que pone el análisis (los recuadros ámbar). Sin
# ellos no se mira el cobro doble ni la diferencia: el caso no aplicaba (otra
# causal, un texto fijo, una aceptación del auditor).
_AVISO_COBRO_DOBLE = "COBRO DOBLE SEÑALADO"
_AVISO_CANTIDADES = "DIFERENCIA DE CANTIDADES SEÑALADA"

# La fila del plan de MG-29 (P-253) no se vuelve a mirar: necesita lo que el motor le
# dio a la IA al analizar. Su recuadro se queda.

# 17-12-2026 (HUS0000582761, Dispensario, glosa #10113). «Analizar todos» mandó el CL0101,
# el primer concepto, sin la entidad: el desplegable todavía no tenía la lista (se arregló
# en la página el 16-12). El análisis dejó al final del dictamen, como párrafo suelto y por
# fuera del escrito, «⚠ REVISAR ANTES DE RADICAR: NO SE IDENTIFICÓ LA ENTIDAD PAGADORA».
# Después se le pegó el escrito de la médica y siguió NO LISTO («No se sabe a qué entidad
# se le responde»): ningún cambio del escrito quitaba el aviso, y había que volver a
# analizar con la IA. Ahora el aviso se vuelve a mirar cuando el escrito es de una persona
# y la entidad se sabe: la de la glosa o, si quedó «OTRA / SIN DEFINIR», la de su factura.
# Con un escrito de la IA se queda: ese texto sí se escribió sin saber a quién.
MARCA_ENTIDAD_SIN_IDENTIFICAR = "NO SE IDENTIFICÓ LA ENTIDAD PAGADORA"


@dataclass
class Revision:
    """Lo que salió de revisar el escrito cambiado."""

    dictamen: str
    motivos: list[str] = field(default_factory=list)  # defectos: NO LISTO
    faltan: list[str] = field(default_factory=list)  # datos que faltan
    sin_revisar: list[str] = field(default_factory=list)  # avisos del escrito de antes
    # La revisión de citas del escrito nuevo. La pantalla la usa para el sello: con la
    # del escrito de antes diría «validado» de citas que nadie revisó.
    verificacion_citas: Optional[dict] = None
    # Lo que la revisión quitó del dictamen y por qué (el aviso de la entidad).
    notas: list[str] = field(default_factory=list)

    @property
    def bloqueado(self) -> bool:
        return bool(self.motivos)


def entidad_de_la_glosa(glosa) -> str:
    """A quién se le responde: la entidad de la glosa o, si quedó «OTRA / SIN DEFINIR»,
    la de su factura (la glosa del libro, que trae la entidad del archivo que mandó la
    entidad). Vacío si ninguna de las dos la sabe."""
    from app.services.catalogo_eps import es_una_entidad

    propia = str(getattr(glosa, "eps", "") or "").strip()
    if es_una_entidad(propia):
        return propia
    concepto_id = getattr(glosa, "responde_concepto_id", None)
    if not concepto_id:
        return ""
    from sqlalchemy.orm import object_session
    from sqlalchemy.orm.exc import UnmappedInstanceError

    try:
        db = object_session(glosa)
    except UnmappedInstanceError:
        return ""  # adorno: no es un renglón de la base (una vista armada para el papel)
    if db is None:
        return ""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    concepto = db.get(ConceptoGlosaRecord, concepto_id)
    libro = db.get(GlosaRecord, concepto.glosa_id) if concepto is not None else None
    de_la_factura = str(getattr(libro, "eps", "") or "").strip()
    return de_la_factura if es_una_entidad(de_la_factura) else ""


def sin_el_aviso_de_la_entidad(dictamen: str) -> str:
    """El dictamen sin el aviso «NO SE IDENTIFICÓ LA ENTIDAD PAGADORA», esté en un
    recuadro o en el párrafo suelto que deja el análisis (texto sin etiquetas que empieza
    con «⚠»). Lo demás queda igual, renglón por renglón."""
    from app.utils.html_a_texto import quitar_recuadros_con_marcas

    html = quitar_recuadros_con_marcas(dictamen or "", [MARCA_ENTIDAD_SIN_IDENTIFICAR])
    if MARCA_ENTIDAD_SIN_IDENTIFICAR not in html.upper():
        return html
    parrafos: list[str] = []
    for parrafo in html.split("\n\n"):
        texto, etiqueta, resto = parrafo.partition("<")
        if texto.lstrip().startswith("⚠") and MARCA_ENTIDAD_SIN_IDENTIFICAR in texto.upper():
            parrafo = etiqueta + resto
            if not parrafo.strip():
                continue
        parrafos.append(parrafo)
    return "\n\n".join(parrafos)


def _marcas_que_se_vuelven_a_mirar() -> tuple[str, ...]:
    from app.services import frenos_del_escrito as F
    from app.services import glosa_service as gs
    from app.services.glosa_service import (
        TITULO_CONTRATO_SIN_FECHA,
        TITULO_ESCRITO_QUE_ACEPTA,
        TITULO_TARIFA_SIN_UNA_CIFRA,
    )

    from app.services.glosa_service import TITULO_DOCUMENTO_NO_APORTADO

    return (
        TITULO_ESCRITO_QUE_ACEPTA,
        TITULO_CONTRATO_SIN_FECHA,
        TITULO_TARIFA_SIN_UNA_CIFRA,
        # 30-11-2026 (HUS0000570465): el documento que no se aportó.
        TITULO_DOCUMENTO_NO_APORTADO,
        "NIEGA UN COBRO DOBLE SIN PRUEBA",
        "NIEGA UNA DIFERENCIA DE CANTIDADES SIN PRUEBA",
        "EL ESCRITO NO DICE QUE EL HOSPITAL VERIFICARÁ EL REGISTRO",
        "EL ESCRITO NO DICE QUÉ HARÁ EL HOSPITAL SI SE CONFIRMA",
        "EL ESCRITO COPIA UNA FRASE QUE LA GLOSA MANDA ESCRIBIR",
        F.MARCA_CODIGO_DE_LA_ENTIDAD,
        F.MARCA_DOCUMENTO_QUE_NADIE_PIDIO,
        F.MARCA_DESCUENTO_DE_FOMAG,
        # 09-12-2026 (P-43): reconoce el excedente y pide todo.
        F.MARCA_EXCEDENTE_Y_PIDE_TODO,
        F.MARCA_CODIGO_SIN_FUENTE,
        # 01-12-2026 (HUS0000577048): el escrito que no contesta lo que objeta la entidad.
        gs.MARCA_NO_CONTESTA,
    )


def _leyo_soportes(glosa) -> bool:
    """¿El análisis leyó algún soporte? Lo guarda el veredicto (`SoportesCitados`).
    Sin el dato, se toma que no: frenar de más es mejor que dejar pasar."""
    try:
        datos = json.loads(getattr(glosa, "veredicto_soportes", None) or "null")
    except (TypeError, ValueError):
        return False
    return bool(isinstance(datos, dict) and int(datos.get("pdf_leidos") or 0) > 0)


def _acepto_el_auditor(glosa) -> bool:
    """Lo aceptado lo escribió el auditor (o la médica, en una CL): MG-25 no frena."""
    try:
        if float(getattr(glosa, "valor_aceptado", 0) or 0) > 0:
            return True
    except (TypeError, ValueError):
        pass  # adorno: un valor aceptado que no es número no cuenta: se mira el estado
    return str(getattr(glosa, "estado", "") or "").upper() in (
        "ACEPTADA",
        "PARCIALMENTE_ACEPTADA",
    )


def revisar(
    glosa,
    dictamen: str,
    *,
    dictamen_anterior: Optional[str] = None,
    de_una_persona: Optional[bool] = None,
) -> Revision:
    """El dictamen con los frenos del escrito nuevo, y el veredicto que resulta.

    `dictamen` ya trae el escrito nuevo (`cambiar_el_escrito`). `dictamen_anterior` es
    el de antes del cambio: lo que el motor ya había escrito cuenta como fuente de los
    códigos (MG-29), salvo que ese mismo escrito ya tuviera un código sin fuente.

    `de_una_persona`: el escrito lo escribió una persona («Corregir a mano», la médica del
    trámite de DGH, la herramienta de pegar los escritos). Sin decirlo, se toma lo que dice
    la glosa (`veredicto_origen` A_MANO). Solo entonces se vuelve a mirar el aviso de la
    entidad sin identificar (`MARCA_ENTIDAD_SIN_IDENTIFICAR`).
    """
    from app.services import glosa_service as gs
    from app.services.citation_verifier import verificar_citas
    from app.services.dictamen_secciones import argumentacion_html
    from app.services.frase_ordenada import frase_ordenada_que_copia
    from app.services.marcas_de_bloqueo import MOTIVOS_QUE_SON_DATOS, separar_datos_y_defectos
    from app.utils.html_a_texto import quitar_recuadros_con_marcas

    texto_glosa = str(getattr(glosa, "texto_glosa_original", "") or "")
    codigo = str(getattr(glosa, "codigo_glosa", "") or "")
    anterior = dictamen_anterior if dictamen_anterior is not None else ""
    up_anterior = anterior.upper()

    from app.services import frenos_del_escrito as F

    # El código sin fuente del escrito de antes se queda: sin el prompt y los soportes
    # que leyó el análisis, no se puede saber si el escrito nuevo lo arregló.
    sin_fuente_de_antes = F.MARCA_CODIGO_SIN_FUENTE in up_anterior
    # 01-12-2026: lo que objeta la entidad, para volver a mirar si el escrito nuevo lo
    # contesta. Sin el texto de la glosa no se sabe: el recuadro de antes se queda.
    no_contestaba = gs.MARCA_NO_CONTESTA.upper() in up_anterior
    reclamo: dict = {}
    if no_contestaba:
        from app.services.lo_que_pide_la_entidad import lo_que_echa_de_menos

        reclamo = lo_que_echa_de_menos(texto_glosa)
    marcas = [
        m
        for m in _marcas_que_se_vuelven_a_mirar()
        if not (m == F.MARCA_CODIGO_SIN_FUENTE and sin_fuente_de_antes)
        and not (m == gs.MARCA_NO_CONTESTA and not reclamo)
    ]
    dictamen = quitar_recuadros_con_marcas(dictamen or "", marcas).rstrip()

    # 17-12-2026 (HUS0000582761): la entidad. Los frenos usan la que se sabe, y el aviso de
    # la entidad sin identificar sale si el escrito es de una persona y ya se sabe a quién
    # se le responde (`MARCA_ENTIDAD_SIN_IDENTIFICAR`).
    entidad = entidad_de_la_glosa(glosa)
    eps = entidad or str(getattr(glosa, "eps", "") or "")
    if de_una_persona is None:
        de_una_persona = str(getattr(glosa, "veredicto_origen", "") or "") == ORIGEN_A_MANO
    notas: list[str] = []
    if entidad and de_una_persona and MARCA_ENTIDAD_SIN_IDENTIFICAR in dictamen.upper():
        dictamen = sin_el_aviso_de_la_entidad(dictamen).rstrip()
        notas.append(
            f"La entidad es {entidad}: se quitó el aviso «no se identificó la entidad "
            "pagadora» que dejó el análisis"
        )

    argumento = argumentacion_html(dictamen) or gs._sin_la_voz_del_motor(dictamen or "")
    recuadros: list[str] = []

    # 30-11-2026 (HUS0000566818, SALUD TOTAL): el aviso de una ubicación que el motor
    # no halló en Y: señala frases del escrito de antes. Se vuelven a buscar en el
    # escrito nuevo: si el gestor las quitó, el aviso sale y deja de frenar; si siguen,
    # vuelve con esas. Antes se quedaba pegado y el escrito corregido seguía NO LISTO.
    from app.services import ubicacion_soportes as _ubic

    dictamen, frases_de_antes, sin_buscar = _ubic.quitar_el_aviso_de_ubicaciones(dictamen)
    aviso_de_ubicaciones = ""
    siguen_las_frases = _ubic.frases_que_siguen(frases_de_antes, argumento)
    if siguen_las_frases:
        aviso_de_ubicaciones = gs._resaltar_avisos(
            _ubic.aviso_de_ubicaciones(
                [{"frase": f} for f in siguen_las_frases], sin_buscar=sin_buscar
            )
        )
        recuadros.append(aviso_de_ubicaciones)

    up = dictamen.upper()
    leyo_soportes = _leyo_soportes(glosa)

    # MG-25: el escrito que acepta sin que el auditor haya aceptado nada.
    if not _acepto_el_auditor(glosa):
        acepta = gs.escrito_que_acepta(argumento)
        if acepta:
            recuadros.append(gs.recuadro_escrito_que_acepta(acepta))

    # MG-01, P-186 y P-251: solo donde el análisis puso el aviso del caso.
    if _AVISO_COBRO_DOBLE in up and not leyo_soportes:
        if gs._niega_la_duplicidad(dictamen):
            recuadros.append(gs.recuadro_niega_el_cobro_doble(texto_glosa))
        elif gs._sin_la_formula_del_auditor(dictamen):
            recuadros.append(
                gs._aviso_sin_la_formula(
                    "un cobro doble", gs.oracion_de_la_formula(texto_glosa, codigo)
                )
            )
    if _AVISO_CANTIDADES in up and not leyo_soportes:
        niega = gs.causales_que_niegan_la_diferencia(
            dictamen,
            texto_glosa=texto_glosa,
            codigos=[codigo],
            codigo_principal=codigo,
            texto_del_principal=texto_glosa,
        )
        if niega:
            recuadros.append(gs.recuadro_niega_la_diferencia())
        elif gs._sin_la_formula_del_auditor(dictamen):
            recuadros.append(
                gs._aviso_sin_la_formula(
                    "una diferencia de cantidades", gs.oracion_de_la_formula(texto_glosa, codigo)
                )
            )

    # P-202: la frase que la glosa le manda escribir.
    frase = frase_ordenada_que_copia(argumento, texto_glosa)
    if frase:
        recuadros.append(gs.recuadro_frase_ordenada(frase))

    # H07 (14-10-2026): sin la fecha del servicio, el escrito no afirma el contrato ni
    # su tarifa. Que faltaba la fecha lo dice el dictamen de antes: su recuadro, o el
    # panel «NO DETERMINADO (FALTA LA FECHA DEL SERVICIO)». Lo encontró la prueba en el
    # navegador (26-11): el gestor quitaba la frase y el recuadro seguía, con la frase
    # del escrito de antes.
    from app.services.contrato_sin_fecha import afirmaciones_del_contrato
    from app.services.glosa_ia_prompts import CONTRATO_SIN_FECHA

    if gs.TITULO_CONTRATO_SIN_FECHA in up_anterior or CONTRATO_SIN_FECHA in up_anterior:
        frases = afirmaciones_del_contrato(gs._todo_el_escrito(dictamen), eps=eps)
        if frases:
            recuadros.append(gs.recuadro_contrato_sin_fecha(frases))

    # 15-09-2026 (tanda 2): la respuesta de tarifa que no trae una sola cifra. Solo si
    # el escrito de antes ya tenía ese recuadro, o si traía una cuenta y el nuevo la
    # perdió: el texto fijo del «match perfecto» tiene una sola cifra y el freno lo
    # leería «sin cuenta» (el análisis lo exceptúa con el tipo de glosa, que aquí no
    # se tiene).
    texto_de_antes = gs._solo_texto_argumento(anterior) or ""
    if gs.TITULO_TARIFA_SIN_UNA_CIFRA in up_anterior or (
        codigo.upper().startswith("TA") and gs._trae_una_cuenta(texto_de_antes)
    ):
        if gs._glosa_de_tarifa_sin_una_cifra(gs._solo_texto_argumento(dictamen) or "", codigo):
            recuadros.append(gs.recuadro_tarifa_sin_una_cifra())

    # 30-11-2026 (HUS0000570465, SANITAS): el documento cuyo contenido el escrito de
    # antes afirmaba sin que llegara. Se vuelve a mirar con el escrito nuevo: si ya no
    # lo afirma, el recuadro sale y deja de frenar; si lo sigue afirmando, vuelve. Sin
    # el texto de los soportes, que aquí no se tiene, solo cuentan los documentos que
    # ese recuadro ya decía que no llegaron. Antes el recuadro se quedaba pegado y el
    # escrito corregido seguía NO LISTO.
    no_aportados = gs.documentos_no_aportados_del_recuadro(anterior)
    if no_aportados:
        siguen = [
            f
            for f in gs._familias_afirmadas_sin_respaldo(argumento, "", texto_glosa)
            if f.upper() in no_aportados
        ]
        if siguen:
            recuadros.append(gs.recuadro_documento_no_aportado(siguen))

    # 01-12-2026 (HUS0000577048, PPL): «EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ».
    # La IA contestó otra cosa y el análisis puso el recuadro; después se puso la
    # respuesta de la médica con «📋 Respuesta de DGH», que sí lo contesta, y el escrito
    # seguía NO LISTO con el recuadro de antes. Se vuelve a mirar con el escrito nuevo,
    # con la misma regla del análisis (`lo_que_pide_la_entidad`), solo si el escrito de
    # antes ya lo tenía: el análisis lo pone solo en una defensa que escribió la IA.
    if no_contestaba and reclamo:
        from app.services.lo_que_pide_la_entidad import el_escrito_contesta, por_que_no_contesta

        escrito_nuevo = gs._solo_texto_argumento(dictamen) or ""
        if not el_escrito_contesta(escrito_nuevo, reclamo):
            recuadros.append(gs.recuadro_no_contesta(por_que_no_contesta(escrito_nuevo, reclamo)))

    if recuadros:
        dictamen = dictamen + "".join(recuadros)

    # MG-29: los códigos y el documento. Las fuentes: la glosa, lo que la glosa tiene
    # guardado del servicio y el dictamen de antes, que trae lo que el motor ya había
    # escrito con lo que leyó al analizar. Así solo se frena el código que el cambio
    # trajo de ninguna parte. El código sin fuente de antes ya quedó con su recuadro.
    fuentes = "\n".join(
        str(x or "")
        for x in (
            texto_glosa,
            getattr(glosa, "cups_servicio", ""),
            getattr(glosa, "servicio_descripcion", ""),
            getattr(glosa, "concepto_glosa", ""),
            anterior,
        )
    )
    dictamen = gs._con_los_frenos_del_escrito(
        dictamen,
        texto_glosa=texto_glosa,
        fuentes=fuentes,
        codigo=codigo,
        filas_del_plan=[],
        correcciones=[],
        eps=eps,
    )

    # 10-12-2026: el freno del quality gate también se vuelve a mirar con el escrito
    # nuevo, como al final del análisis (`quality_gate_adapter.frenos_sobre_el_texto_final`):
    # si el cambio quitó las citas que el gate objetó, el freno sale; lo demás que el gate
    # encontró se queda, y sigue saliendo en «sin revisar». Con «Corregir a mano» el
    # recuadro ya salió en `escrito_a_mano` (el texto es de una persona; HUS0000580254, el
    # mismo día): aquí queda lo de «Refinar», la nota de una sección de varios códigos y la
    # recalificación de lo LISTO viejo (`frenos_de_hoy`).
    try:
        from app.services.quality_gate_adapter import frenos_sobre_el_texto_final

        dictamen, levantados = frenos_sobre_el_texto_final(
            dictamen,
            eps=eps or None,
            texto_del_escrito=gs._sin_la_voz_del_motor,
            texto_glosa=texto_glosa,
        )
        if levantados:
            logger.info(f"[ESCRITO-CAMBIADO] freno del gate con el escrito nuevo: {levantados}")
    except Exception as e:  # noqa: BLE001 — el freno se queda como estaba
        logger.warning(f"[ESCRITO-CAMBIADO] no se pudo volver a mirar el freno del gate: {e}")

    # El veredicto, como lo saca el análisis: las marcas del dictamen y la revisión de
    # citas contra el corpus de normas. El revisor lee el escrito del hospital, no los
    # avisos del motor (`_sin_la_voz_del_motor`, como el análisis): un recuadro que cita
    # entre comillas una frase del escrito salía como «cita literal falsa», un hallazgo
    # GRAVE que nadie podía quitar (prueba en el navegador, 26-11).
    try:
        revision_citas = verificar_citas(
            gs._sin_la_voz_del_motor(dictamen),
            eps=eps or None,
            # P-66 (09-12-2026): lo que copia de la glosa no es cita falsa.
            texto_glosa=texto_glosa,
        )
    except Exception as e:  # noqa: BLE001 — sin la revisión de citas, solo las marcas
        logger.warning(f"[ESCRITO-CAMBIADO] revisión de citas no corrió: {e}")
        revision_citas = None
    motivos, faltan = separar_datos_y_defectos(gs._bloqueos_para_radicar(dictamen, revision_citas))
    # 04-12-2026 (P-307): los conceptos que no le cupieron al texto de la glosa siguen sin
    # leerse aunque el escrito cambie; el aviso no se pierde al corregirlo.
    from app.services.recepcion_service import avisos_del_texto_de_la_glosa

    faltan = [*faltan, *avisos_del_texto_de_la_glosa(texto_glosa)]

    # Lo que queda del escrito de antes y esta revisión no puede volver a mirar. El aviso
    # de las ubicaciones ya se volvió a mirar: no cuenta como «sin revisar».
    up = (dictamen.replace(aviso_de_ubicaciones, "") if aviso_de_ubicaciones else dictamen).upper()
    propias = {m.upper() for m in marcas}
    if no_contestaba and reclamo and "PIDIÓ: LA ENTIDAD OBJETA ADEMÁS" not in up:
        propias.add("EL ESCRITO NO HABLA DE LO QUE LA ENTIDAD PIDIÓ")
    sin_revisar: list[str] = []
    for marca, motivo in gs._MARCAS_DE_BLOQUEO:
        if (
            marca in up
            and marca.upper() not in propias
            and motivo not in MOTIVOS_QUE_SON_DATOS
            and motivo not in sin_revisar
        ):
            sin_revisar.append(motivo)
    return Revision(
        dictamen=dictamen,
        motivos=motivos,
        faltan=faltan,
        sin_revisar=sin_revisar,
        verificacion_citas=revision_citas if isinstance(revision_citas, dict) else None,
        notas=notas,
    )


def guardar_el_veredicto(glosa, revision: Revision, origen: str) -> None:
    """Pone en la glosa el veredicto de la revisión, con la huella del escrito nuevo.

    Así la Bandeja y la ficha dicen LISTO o NO LISTO del escrito que hay, y no «el
    escrito cambió después de calificarlo». `veredicto_soportes` se queda: los
    soportes que se leyeron son los mismos del análisis."""
    from app.core.tz import ahora_utc
    from app.services import veredicto_guardado as vg

    glosa.veredicto_radicar = vg.NO_LISTO if revision.motivos else vg.LISTO
    glosa.veredicto_motivos = json.dumps(list(revision.motivos)[:30], ensure_ascii=False)
    glosa.veredicto_faltan = json.dumps(list(revision.faltan)[:30], ensure_ascii=False)
    glosa.veredicto_en = ahora_utc()
    glosa.veredicto_huella = vg.huella(revision.dictamen)
    glosa.veredicto_origen = origen


def lo_que_dice(revision: Revision) -> dict:
    """Lo que la pantalla necesita para mostrar el veredicto nuevo."""
    return {
        "bloqueado_para_radicar": revision.bloqueado,
        "motivos_bloqueo": list(revision.motivos),
        "faltan_datos": list(revision.faltan),
        "sin_revisar": list(revision.sin_revisar),
        # Sin revisión de citas (no corrió), el sello no puede decir «validado».
        "verificacion_citas": revision.verificacion_citas
        or {"verificado": False, "issues": [], "total_citas": 0, "ok": 0},
    }
