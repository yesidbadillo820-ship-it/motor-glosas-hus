"""La mesa de pruebas: escoger glosas, marcar el veredicto y ver qué tarifas faltan.

14-09-2026. El auditor va a leer dictámenes reales poniéndose en los zapatos de
la EPS y a marcar si el escrito convence. De eso vive el aprendizaje del motor:
el precedente interno y el banco de argumentos ganadores solo miran glosas con
veredicto, y al 09-09 había 0 de 397.

Las trampas que estas pruebas cuidan son de las silenciosas —las que no dan
error, solo guardan mal:

  · marcar el veredicto en un solo campo (media plataforma lee el otro),
  · suponer cuánta plata entró porque la EPS levantó la glosa,
  · sacar un archivo de tarifas con dos entidades mezcladas, que el cargue
    guardaría todo bajo una sola,
  · meter en ese archivo el valor GLOSADO, que el cargue tomaría por el
    valor PACTADO — exactamente al revés.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.tz import ahora_utc
from app.database import Base
from app.models.db import AuditLogRecord, GlosaRecord, TarifaContratadaRecord

_TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.fixture(scope="module")
def mesa():
    sys.path.insert(0, str(_TOOLS))
    try:
        yield importlib.import_module("mesa_de_pruebas")
    finally:
        sys.path.remove(str(_TOOLS))


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _glosa(db, **extra):
    campos = {
        "eps": "COOSALUD",
        "paciente": "P",
        "factura": "HUS545379",
        "codigo_glosa": "TA0201",
        "valor_objetado": 100_000.0,
        "etapa": "INICIAL",
        "estado": "RESPONDIDA",
        "dictamen": "E.S.E. HUS NO ACEPTA LA GLOSA...",
        "creado_en": ahora_utc(),
    }
    campos.update(extra)
    g = GlosaRecord(**campos)
    db.add(g)
    db.commit()
    db.refresh(g)
    return g


def _filtros(**kw):
    base = {
        "causal": None,
        "eps": None,
        "desde_valor": None,
        "incluir_texto_fijo": False,
        "incluir_sin_analizar": False,
    }
    base.update(kw)
    return argparse.Namespace(**base)


# ─── A quién se le pide el turno ─────────────────────────────────────────────


def test_solo_entran_glosas_que_tienen_dictamen(mesa, db):
    # Sin dictamen no hay nada que juzgar: la glosa no se ha contestado.
    con = _glosa(db)
    _glosa(db, dictamen=None)
    _glosa(db, dictamen="")

    ids = [g.id for g in mesa._candidatas(db, _filtros()).all()]

    assert ids == [con.id]


@pytest.mark.parametrize("estado", ["LEVANTADA", "RATIFICADA", "ACEPTADA", "CONCILIADA"])
def test_no_se_vuelve_a_preguntar_lo_que_la_eps_ya_decidio(mesa, db, estado):
    _glosa(db, estado=estado)

    assert mesa._candidatas(db, _filtros()).count() == 0


def test_una_glosa_sin_estado_si_entra(mesa, db):
    # Las viejas pueden tener el estado en blanco; no por eso están decididas.
    g = _glosa(db, estado=None)

    assert [x.id for x in mesa._candidatas(db, _filtros()).all()] == [g.id]


def test_primero_las_que_mas_plata_valen(mesa, db):
    # Si el motor se equivoca, que se vea donde duele.
    chica = _glosa(db, valor_objetado=10_000)
    grande = _glosa(db, valor_objetado=47_882_455)
    media = _glosa(db, valor_objetado=2_350_000)

    ids = [g.id for g in mesa._candidatas(db, _filtros()).all()]

    assert ids == [grande.id, media.id, chica.id]


def test_se_puede_pedir_una_sola_familia_de_causal(mesa, db):
    tarifas = _glosa(db, codigo_glosa="TA0801")
    _glosa(db, codigo_glosa="SO0101")

    ids = [g.id for g in mesa._candidatas(db, _filtros(causal="ta")).all()]

    assert ids == [tarifas.id]


def test_se_puede_pedir_una_sola_entidad_y_basta_un_pedazo_del_nombre(mesa, db):
    mutual = _glosa(db, eps="MUTUAL SER EPS SAS")
    _glosa(db, eps="COOSALUD")

    ids = [g.id for g in mesa._candidatas(db, _filtros(eps="mutual")).all()]

    assert ids == [mutual.id]


def test_se_puede_pedir_de_cierto_valor_para_arriba(mesa, db):
    grande = _glosa(db, valor_objetado=5_000_000)
    _glosa(db, valor_objetado=900_000)

    ids = [g.id for g in mesa._candidatas(db, _filtros(desde_valor=1_000_000)).all()]

    assert ids == [grande.id]


# ─── ¿Tiene tarifa pactada cargada? ──────────────────────────────────────────


def _tarifa(db, eps="COOSALUD EPS", cups="890201", activa=1):
    db.add(TarifaContratadaRecord(eps=eps, codigo_cups=cups, valor_pactado=45000.0, activa=activa))
    db.commit()


def test_la_tarifa_cargada_con_el_nombre_corto_la_alcanza_el_nombre_largo(mesa, db):
    # EL ERROR DEL 14-09, y por qué esta prueba existe. Esta función
    # reimplementaba solo la MITAD de la búsqueda del motor —el `ILIKE
    # '%eps%'`— y con eso decía «NO hay tarifa» para las 311 glosas de
    # «FAMISANAR EPS», cuyas tarifas están cargadas como «FAMISANAR». El
    # buscador de verdad tiene una segunda pasada por palabras significativas
    # y sí las encuentra. Se le reportó al auditor una columna que mentía.
    _tarifa(db, eps="FAMISANAR", cups="890201")

    assert mesa._tiene_tarifa(db, "FAMISANAR EPS", "890201") is True


def test_la_tarifa_se_encuentra_aunque_el_nombre_de_la_eps_no_sea_igualito(mesa, db):
    # En las glosas la entidad llega como "COOSALUD" y en el catálogo como
    # "COOSALUD EPS SAS". Es el mismo criterio que usa el motor al analizar.
    _tarifa(db, eps="COOSALUD EPS SAS")

    assert mesa._tiene_tarifa(db, "COOSALUD", "890201") is True


def test_el_codigo_del_servicio_si_tiene_que_ser_exacto(mesa, db):
    # Medio código no es el código: 890201 y 8902010 son servicios distintos.
    _tarifa(db, cups="890201")

    assert mesa._tiene_tarifa(db, "COOSALUD", "8902010") is False


def test_una_tarifa_archivada_no_cuenta(mesa, db):
    _tarifa(db, activa=0)

    assert mesa._tiene_tarifa(db, "COOSALUD", "890201") is False


def test_sin_codigo_de_servicio_no_hay_nada_que_buscar(mesa, db):
    _tarifa(db)

    assert mesa._tiene_tarifa(db, "COOSALUD", "") is False
    assert mesa._tiene_tarifa(db, "", "890201") is False


# ─── Marcar el veredicto ─────────────────────────────────────────────────────


def test_levantar_deja_el_veredicto_en_los_dos_campos(mesa, db):
    g = _glosa(db)

    mesa.marcar(db, [g.id], "LEVANTADA", "nos convenció", None)

    db.refresh(g)
    assert g.estado == "LEVANTADA"
    assert g.decision_eps == "LEVANTADA", "la plata recuperada y el tablero leen este campo"
    assert g.fecha_decision_eps is not None
    assert g.observacion_eps == "nos convenció"


def test_levantar_sin_decir_la_plata_no_se_la_inventa(mesa, db):
    # Que la EPS levante no dice cuánto entró. `plata_recuperada` avisa que
    # falta el dato; darlo por el objetado sería inventarse plata.
    g = _glosa(db, valor_objetado=146_400)

    mesa.marcar(db, [g.id], "LEVANTADA", "", None)

    db.refresh(g)
    assert (g.valor_recuperado or 0) == 0


def test_levantar_diciendo_la_plata_si_la_anota(mesa, db):
    g = _glosa(db, valor_objetado=146_400)

    mesa.marcar(db, [g.id], "LEVANTADA", "", 146_400.0)

    db.refresh(g)
    assert g.valor_recuperado == 146_400.0


def test_ratificar_tambien_queda_en_los_dos_campos(mesa, db):
    g = _glosa(db)

    mesa.marcar(db, [g.id], "RATIFICADA", "no cita el contrato", None)

    db.refresh(g)
    assert g.estado == "RATIFICADA"
    assert g.decision_eps == "RATIFICADA"


def test_queda_constancia_de_quien_y_por_que(mesa, db):
    g = _glosa(db)

    mesa.marcar(db, [g.id], "LEVANTADA", "cita el contrato 68001S00060339-24", None)

    filas = db.query(AuditLogRecord).all()
    assert len(filas) == 1
    assert filas[0].accion == "MESA_DE_PRUEBAS"
    assert filas[0].valor_anterior == "RESPONDIDA"
    assert filas[0].valor_nuevo == "LEVANTADA"
    assert "68001S00060339-24" in (filas[0].detalle or "")


def test_un_numero_de_glosa_que_no_existe_no_tumba_el_resto(mesa, db):
    g = _glosa(db)

    mesa.marcar(db, [g.id, 99999], "LEVANTADA", "", None)

    db.refresh(g)
    assert g.estado == "LEVANTADA"


def test_los_numeros_se_pueden_escribir_como_a_uno_le_salga(mesa):
    # Se copian de la pantalla anterior; no vale que se caiga por un espacio.
    assert mesa._ids("12,15, 18") == [12, 15, 18]
    assert mesa._ids("12;15") == [12, 15]
    assert mesa._ids("12 15  18") == [12, 15, 18]
    assert mesa._ids("  12  ") == [12]
    assert mesa._ids("") == []


# ─── El archivo de tarifas por cargar ────────────────────────────────────────


def _filas_tarifa():
    return [
        {
            "eps": "COOSALUD",
            "cups": "19624G",
            "descripcion": "LACTATO",
            "glosas": 2,
            "valor": 2_350_000.0,
        },
        {
            "eps": "COOSALUD",
            "cups": "890201",
            "descripcion": "CONSULTA",
            "glosas": 1,
            "valor": 146_400.0,
        },
        {
            "eps": "MUTUAL SER",
            "cups": "120B01",
            "descripcion": "SALA ESPECIAL",
            "glosas": 1,
            "valor": 1_500_000.0,
        },
    ]


def test_va_un_archivo_por_entidad(mesa, tmp_path, monkeypatch):
    # El cargue de tarifas le pone LA MISMA EPS a todo el archivo. Mezclarlas
    # guardaría la tarifa de MUTUAL bajo COOSALUD, y el motor defendería
    # facturas con una tarifa ajena sin que nada avise.
    monkeypatch.chdir(tmp_path)

    salidas = mesa._escribir_plantillas(_filas_tarifa())

    assert [eps for eps, _ in salidas] == ["COOSALUD", "MUTUAL SER"]  # la que más pesa primero
    for eps, ruta in salidas:
        assert ruta.exists()
        assert eps.split()[0] in ruta.name


def test_el_archivo_no_lleva_el_valor_glosado_por_ningun_lado(mesa, tmp_path, monkeypatch):
    # Es la trampa peor: el cargue lee cualquier hoja con CUPS + un valor. Si
    # el valor objetado viajara dentro, quedaría guardado como valor PACTADO,
    # que es justo lo contrario de lo que se quiere.
    monkeypatch.chdir(tmp_path)
    from openpyxl import load_workbook

    for _, ruta in mesa._escribir_plantillas(_filas_tarifa()):
        wb = load_workbook(ruta)
        assert wb.sheetnames == ["TARIFA PACTADA"], "una sola hoja, la que se sube"
        for hoja in wb.worksheets:
            for fila in hoja.iter_rows(values_only=True):
                for celda in fila:
                    assert celda not in (2_350_000.0, 146_400.0, 1_500_000.0)


def test_el_motor_sabe_leer_el_archivo_que_produce(mesa, tmp_path, monkeypatch):
    # No sirve de nada un archivo bonito que el cargue no entienda. Se lee con
    # el lector de verdad del motor, no con uno de mentiras.
    monkeypatch.chdir(tmp_path)
    from openpyxl import load_workbook

    from app.services.tarifas_excel_parser import parsear_excel_tarifas

    eps, ruta = mesa._escribir_plantillas(_filas_tarifa())[0]
    wb = load_workbook(ruta)
    hoja = wb["TARIFA PACTADA"]
    for i in range(2, hoja.max_row + 1):  # el auditor llena la columna VALOR
        hoja.cell(row=i, column=5, value=41_000)
    wb.save(ruta)

    res = parsear_excel_tarifas(ruta.read_bytes(), ruta.name)

    assert res["errores"] == []
    assert len(res["filas"]) == 2
    assert {f["codigo_cups"] for f in res["filas"]} == {"19624G", "890201"}
    assert all(f["valor_pactado"] == 41_000 for f in res["filas"])
    # El nombre de la hoja es lo que el motor usa como modalidad cuando la
    # fila no la trae: tiene que decir algo con sentido.
    assert all(f["modalidad"] == "TARIFA PACTADA" for f in res["filas"])


def test_una_entidad_con_nombre_raro_no_rompe_el_nombre_del_archivo(mesa, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    salidas = mesa._escribir_plantillas(
        [
            {
                "eps": "E.P.S. SANITAS S.A.S / NUEVA",
                "cups": "1",
                "descripcion": "",
                "glosas": 1,
                "valor": 1.0,
            }
        ]
    )

    _, ruta = salidas[0]
    assert ruta.exists()
    assert "/" not in ruta.name and "\\" not in ruta.name


# ─── Lo que NO sirve para probar el motor ────────────────────────────────────
#
# Medido el 14-09-2026 contra la base real: de 3.028 glosas, las CINCO que más
# plata valían eran todas inservibles como prueba —tres sin analizar y dos con
# plantilla—. Se le pidió al auditor juzgar respuestas que nadie había escrito.


def test_una_glosa_que_nadie_ha_analizado_no_entra(mesa, db):
    # Su "dictamen" dice «Glosa importada desde recepción · Pendiente de
    # análisis». Es un aviso de que falta trabajarla, no una respuesta:
    # mandarla a juzgar es pedirle al auditor que evalúe una hoja en blanco.
    _glosa(
        db,
        dictamen="<div><b>Glosa importada desde recepción.</b><br>Pendiente de análisis</div>",
        modelo_ia="importacion_recepcion",
    )

    assert mesa._candidatas(db, _filtros()).count() == 0


def test_el_aviso_de_sin_analizar_se_caza_aunque_el_modelo_venga_vacio(mesa, db):
    # Las importaciones viejas pueden no traer el modelo anotado; el texto del
    # aviso sí está siempre.
    _glosa(db, dictamen="<div>Glosa importada desde recepción. Pendiente</div>", modelo_ia=None)

    assert mesa._candidatas(db, _filtros()).count() == 0


def test_la_glosa_que_el_detector_aparto_por_alta_cuantia_tampoco(mesa, db):
    # Segunda familia sin analizar, encontrada en la corrida del 14-09: la regla
    # del coordinador aparta las de más de $2M para que el gestor las verifique
    # a mano ANTES de analizar con IA. Su texto lo dice: "pendiente de análisis
    # con IA". Tres de las cinco primeras eran de estas.
    _glosa(
        db,
        dictamen="📄 GLOSA REQUIERE SOPORTES — pendiente de análisis con IA",
        modelo_ia="detector_pre_ia",
    )

    assert mesa._candidatas(db, _filtros()).count() == 0


def test_el_texto_pendiente_de_analisis_basta_para_dejarla_fuera(mesa, db):
    # Se filtra por el modelo Y por el texto: si mañana aparece un tercer
    # marcador con otro nombre de modelo, el texto lo sigue delatando.
    _glosa(db, dictamen="Esta glosa está pendiente de análisis con IA", modelo_ia="modelo_nuevo")

    assert mesa._candidatas(db, _filtros()).count() == 0


def test_la_plantilla_de_extemporaneidad_tampoco(mesa, db):
    # Es válida y hay 1.486, pero no la escribió ninguna IA: revisarla mide si
    # un formato quedó completo, no si el motor argumenta bien.
    _glosa(db, dictamen="ESE HUS NO ACEPTA GLOSA EXTEMPORÁNEA...", modelo_ia="texto_fijo")

    assert mesa._candidatas(db, _filtros()).count() == 0


def test_la_que_si_redacto_la_ia_entra(mesa, db):
    g = _glosa(db, modelo_ia="groq/openai/gpt-oss-120b")

    assert [x.id for x in mesa._candidatas(db, _filtros()).all()] == [g.id]


def test_una_glosa_vieja_sin_modelo_anotado_entra(mesa, db):
    # Tiene dictamen de verdad y no es el aviso: sirve para revisar.
    g = _glosa(db, dictamen="E.S.E. HUS NO ACEPTA LA GLOSA POR TARIFAS...", modelo_ia=None)

    assert [x.id for x in mesa._candidatas(db, _filtros()).all()] == [g.id]


def test_se_pueden_pedir_las_de_plantilla_a_proposito(mesa, db):
    g = _glosa(db, modelo_ia="texto_fijo")

    ids = [x.id for x in mesa._candidatas(db, _filtros(incluir_texto_fijo=True)).all()]

    assert ids == [g.id]


def test_se_pueden_pedir_las_sin_analizar_a_proposito(mesa, db):
    g = _glosa(db, dictamen="Glosa importada desde recepción", modelo_ia="importacion_recepcion")

    ids = [x.id for x in mesa._candidatas(db, _filtros(incluir_sin_analizar=True)).all()]

    assert ids == [g.id]


# ─── Que el texto se pueda leer en el chat ───────────────────────────────────


def test_el_dictamen_sale_sin_etiquetas_de_pantalla(mesa):
    # El dictamen se guarda con el HTML con que se pinta. En el chat eso es
    # ruido que tapa el argumento, que es lo que hay que juzgar.
    crudo = (
        '<div style="background:#fee2e2;padding:20px;">'
        "<h4>GLOSA EXTEMPORÁNEA</h4>"
        "<p>ESE HUS NO ACEPTA.<br>Art. 57 Ley 1438.</p></div>"
    )

    limpio = mesa.sin_html(crudo)

    assert "<" not in limpio and "style" not in limpio
    assert "GLOSA EXTEMPORÁNEA" in limpio
    assert "ESE HUS NO ACEPTA." in limpio
    assert "Art. 57 Ley 1438." in limpio


def test_los_simbolos_escapados_vuelven_a_ser_simbolos(mesa):
    assert mesa.sin_html("Art. 57 &amp; 58 &mdash; m&aacute;s del 50&nbsp;%").startswith(
        "Art. 57 & 58 — más del 50"
    )


def test_el_renglon_repetido_veinte_veces_se_muestra_una(mesa):
    # El portal repite el renglón una vez por cada unidad del servicio. Leer
    # cinco copias no agrega nada y tapa lo que sí hay que mirar.
    uno = "TA2901 MAYOR VALOR COBRADO EN SERVICIO (890426-ANESTESIOLOGIA)$94695 "

    salida = mesa.sin_repeticiones(uno * 5)

    assert salida.count("890426") == 1
    assert "[se repite 5 veces]" in salida


def test_un_texto_que_no_se_repite_se_deja_igual(mesa):
    # Lo de verdad no se toca: esto es presentación, no limpieza del dato.
    texto = "CONCEPTO 1: TA2901 servicio 890402\nCONCEPTO 2: TA2901 servicio 890468"

    assert mesa.sin_repeticiones(texto) == texto


def test_dos_frases_cortas_parecidas_no_cuentan_como_repeticion(mesa):
    # El umbral de 20 caracteres evita que «si si» o «no no» se lean como un
    # renglón repetido.
    assert mesa.sin_repeticiones("ab ab") == "ab ab"


def test_el_recorte_avisa_cuanto_falta(mesa):
    salida = mesa.para_leer("<p>" + "A" * 500 + "</p>", largo=100)

    assert "[…recortado; son 500 caracteres" in salida


# ─── Devolver un veredicto de la mesa (--deshacer) ───────────────────────────
#
# 14-09-2026. El veredicto de la mesa se escribe en la base de PRODUCCIÓN: una
# RATIFICADA marcada acá pesa lo mismo que una que mandó la EPS de verdad —la
# pantalla «Mi día» la da por cerrada y el tablero de gerencia la cuenta como
# decidida—. Se marcaron diez glosas de alto valor en la primera jornada y no
# había forma de devolverlas.
#
# La regla del arreglo: se devuelve SOLO lo que la propia mesa dejó anotado en
# la bitácora de auditoría, y nunca se pisa lo que tocó alguien más.


def test_deshacer_devuelve_el_estado_y_despinta_los_dos_campos(mesa, db):
    g = _glosa(db, estado="RESPONDIDA")
    mesa.marcar(db, [g.id], "RATIFICADA", "no cita el contrato", None)
    db.refresh(g)
    assert g.estado == "RATIFICADA" and g.decision_eps == "RATIFICADA"

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert g.estado == "RESPONDIDA"
    assert g.decision_eps is None, "el sello de la EPS no puede quedarse puesto"
    assert g.fecha_decision_eps is None


def test_deshacer_borra_la_nota_que_escribio_la_mesa(mesa, db):
    g = _glosa(db)
    mesa.marcar(db, [g.id], "RATIFICADA", "afirma sin probar", None)

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert not (g.observacion_eps or "")


def test_deshacer_respeta_una_nota_que_no_escribio_la_mesa(mesa, db):
    g = _glosa(db, observacion_eps="OJO: la EPS pidió el folio por correo")
    mesa.marcar(db, [g.id], "RATIFICADA", "", None)  # sin nota: no la pisa

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert g.observacion_eps == "OJO: la EPS pidió el folio por correo"


def test_deshacer_devuelve_tambien_la_plata_anotada(mesa, db):
    g = _glosa(db, valor_objetado=146_400)
    mesa.marcar(db, [g.id], "LEVANTADA", "", 146_400.0)
    db.refresh(g)
    assert g.valor_recuperado == 146_400.0

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert not (g.valor_recuperado or 0), "si no, el tablero de plata queda con una cifra fantasma"


def test_deshacer_no_toca_una_glosa_que_la_mesa_no_marco(mesa, db):
    g = _glosa(db, estado="RADICADA_EN_EPS")

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert g.estado == "RADICADA_EN_EPS", "sin rastro de la mesa no se adivina nada"


def test_deshacer_no_pisa_lo_que_cambio_alguien_despues(mesa, db):
    g = _glosa(db)
    mesa.marcar(db, [g.id], "RATIFICADA", "no convenció", None)
    g.estado = "CONCILIADA"  # otra persona, por otra pantalla
    db.commit()

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert g.estado == "CONCILIADA", "devolverla sería borrar el trabajo de otro"


def test_deshacer_dos_veces_no_devuelve_de_mas(mesa, db):
    g = _glosa(db)
    mesa.marcar(db, [g.id], "RATIFICADA", "no convenció", None)
    mesa.deshacer(db, [g.id])
    db.refresh(g)
    assert g.estado == "RESPONDIDA"

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert g.estado == "RESPONDIDA", "la segunda vez no tiene nada que devolver"


def test_queda_constancia_de_que_se_devolvio(mesa, db):
    g = _glosa(db)
    mesa.marcar(db, [g.id], "RATIFICADA", "no convenció", None)

    mesa.deshacer(db, [g.id])

    fila = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.accion == mesa.ACCION_DESHACER)
        .filter(AuditLogRecord.registro_id == g.id)
        .one()
    )
    assert fila.valor_anterior == "RATIFICADA"
    assert fila.valor_nuevo == "RESPONDIDA"


def test_cinco_marcadas_de_un_golpe_se_devuelven_las_cinco(mesa, db):
    """Las cinco de una tanda caben en el mismo segundo: si el orden se tomara
    por la fecha y no por el consecutivo, saldrían barajadas."""
    ids = [_glosa(db, valor_objetado=v).id for v in (1, 2, 3, 4, 5)]
    mesa.marcar(db, ids, "RATIFICADA", "no convenció", None)

    mesa.deshacer(db, ids)

    for gid in ids:
        g = db.query(GlosaRecord).filter(GlosaRecord.id == gid).one()
        assert g.estado == "RESPONDIDA"
        assert g.decision_eps is None


def test_la_orden_deshacer_existe_en_la_linea_de_comandos(mesa, db, monkeypatch):
    g = _glosa(db)
    mesa.marcar(db, [g.id], "RATIFICADA", "no convenció", None)
    monkeypatch.setattr("app.database.SessionLocal", lambda: db)
    monkeypatch.setattr(db, "close", lambda: None)

    assert mesa.main(["--deshacer", str(g.id)]) == 0

    db.refresh(g)
    assert g.estado == "RESPONDIDA"


# ─── Que el veredicto llegue de verdad al cerebro de la IA ───────────────────
#
# 14-09-2026. Hasta hoy la mesa guardaba el veredicto y nada más. Se midió con
# la semilla real del hospital: marcando 4 glosas LEVANTADAS de FAMISANAR EPS +
# TA0801, el prompt de la IA seguía recibiendo el banco genérico del HUS por los
# dos canales, y el dictamen que el auditor aprobó no llegaba nunca. Podíamos
# calificar tres semanas de tarifas y concluir, con razón aparente, que la IA
# no aprende.

_DICTAMEN_LARGO = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4> ESE HUS NO ACEPTA LA GLOSA TA0801 por "
    "cuanto el valor facturado corresponde exactamente a la tarifa pactada en "
    "el anexo tarifario del contrato S-13-1-03-1-04958, liquidada a la UVB "
    "vigente menos el cinco por ciento. Se solicita el levantamiento."
)


def test_levantar_deja_el_argumento_de_ejemplo_para_la_ia(mesa, db):
    from app.models.db import PlantillaGoldRecord

    g = _glosa(db, eps="FAMISANAR EPS", codigo_glosa="TA0801", dictamen=_DICTAMEN_LARGO)

    mesa.marcar(db, [g.id], "LEVANTADA", "citó la cláusula del anexo", None)

    gold = db.query(PlantillaGoldRecord).filter(PlantillaGoldRecord.glosa_origen_id == g.id).one()
    assert gold.eps == "FAMISANAR EPS" and gold.codigo_glosa == "TA0801"
    assert gold.activa == 1
    assert "ESE HUS NO ACEPTA" in gold.argumento


def test_sin_anotar_plata_la_plantilla_igual_se_crea(mesa, db):
    """En la mesa nadie ha pagado todavía: exigir la cifra sería inventarla."""
    from app.models.db import PlantillaGoldRecord

    g = _glosa(db, codigo_glosa="TA0801", dictamen=_DICTAMEN_LARGO)

    mesa.marcar(db, [g.id], "LEVANTADA", "", None)

    db.refresh(g)
    assert not (g.valor_recuperado or 0), "no se inventa plata"
    assert db.query(PlantillaGoldRecord).filter_by(glosa_origen_id=g.id).count() == 1


def test_ratificar_no_crea_plantilla(mesa, db):
    from app.models.db import PlantillaGoldRecord

    g = _glosa(db, codigo_glosa="TA0801", dictamen=_DICTAMEN_LARGO)

    mesa.marcar(db, [g.id], "RATIFICADA", "no convenció", None)

    assert db.query(PlantillaGoldRecord).count() == 0


def test_si_el_aprendizaje_revienta_el_veredicto_no_se_pierde(mesa, db, monkeypatch):
    """Marcar es lo que el auditor vino a hacer. Aprender es lo que el motor
    hace después: si falla, no puede costarle el veredicto."""

    def _explota(*a, **kw):
        raise RuntimeError("la base de plantillas no responde")

    monkeypatch.setattr(
        "app.services.aprendizaje_feedback.aprender_de_decision_eps", _explota, raising=True
    )
    g = _glosa(db, codigo_glosa="TA0801", dictamen=_DICTAMEN_LARGO)

    assert mesa.marcar(db, [g.id], "LEVANTADA", "convenció", None) == 0

    db.refresh(g)
    assert g.estado == "LEVANTADA"
    assert g.decision_eps == "LEVANTADA"


def test_deshacer_no_se_traga_el_error_del_aprendizaje(mesa, db):
    """Devolver una LEVANTADA que dejó plantilla: la plantilla queda, y eso hay
    que saberlo. Se deja anotado acá para que el día que se cierre ese cabo la
    prueba avise, en vez de descubrirlo en producción."""
    from app.models.db import PlantillaGoldRecord

    g = _glosa(db, codigo_glosa="TA0801", dictamen=_DICTAMEN_LARGO)
    mesa.marcar(db, [g.id], "LEVANTADA", "convenció", None)

    mesa.deshacer(db, [g.id])

    db.refresh(g)
    assert g.estado == "RESPONDIDA"
    assert db.query(PlantillaGoldRecord).filter_by(glosa_origen_id=g.id).count() == 1, (
        "hoy la plantilla sobrevive al deshacer; si esto falla es que ya se cerró "
        "ese cabo — actualizá la prueba y la bitácora"
    )
