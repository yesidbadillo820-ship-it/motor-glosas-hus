"""El MASIVO para el Ing. Nelson desde «Subir Excel» (01-12-2026).

Yesid: «RECUERDA LO QUE HEMOS ECHO CUANDO TENEMOS QUE ENVIAR EL MASIVO A EL ING DE
TRAMITE CON LA RESPUESTA AL DIA DE HOY» y «SI SE PODRIA COLOCAR ESE EXPORT CON LOS OID EN
EL MOTOR»; luego, «dale, hágalo primero».

Con un libro armado a propósito (la lista de Cartera y las hojas I, R y D con las 34
columnas del export de SEGUIMIENTO), cada prueba cuida una regla:
- el archivo es el del modelo (CO-26): la hoja, las 34 columnas tal cual y las cuatro del
  cargue llenas, con aceptado 0 (CO-28) y la FECHA DE CARGUE;
- solo va la factura con todos sus renglones listos (CO-27, DS-28), y lo demás queda en el
  REVISAR con su motivo: NO LISTO, sin importar, calidad (MG-26), plata, instrucciones;
- las anuladas y lo que ya salió en un MASIVO anterior no van; lo segundo vuelve si se pide;
- máximo de facturas por archivo, el correo de CO-30 y la comprobación del archivo escrito.
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import (
    AuditLogRecord,
    ConceptoGlosaRecord,
    GlosaRecord,
    ProcesoEntradaRecord,
    UsuarioRecord,
)
from app.services import masivo_del_ing as m
from app.services import procesos_entrada, veredicto_guardado
from app.services.glosa_service import TEXTO_RATIFICADA, generar_texto_extemporanea
from app.services.recepcion_service import _normalizar_eps_canonica
from tests.test_services.test_entrada_unica import CAB_INICIAL, _fila_inicial

RAIZ = Path(__file__).resolve().parents[2]
COORD = UsuarioRecord(id=9, email="coord@hus.test", nombre="Coord", rol="COORDINADOR", activo=1)
FECHA = date(2026, 12, 1)
VENCE = datetime(2030, 1, 31)
DISPENSARIO = "DISPENSARIO MEDICO BUCARAMANGA"

#: Las 34 columnas del export de SEGUIMIENTO de DGH, como en los masivos reales.
COLUMNAS = [
    "EstadoCxCObjecion",
    "TipoObjecionTramite",
    "Referencia",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Saldo",
    "UsuarioConfirmacion.Descripcion",
    "UsuarioConfirmacion.Nombre",
    "UsuarioCreacion.Descripcion",
    "UsuarioCreacion.Nombre",
    "FacturaCartera.PlanBeneficio.CodigoNombrePlanBeneficios",
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.CodigoEntidad",
    "FacturaCartera.Factura",
    "FechaDocumento",
    "Consecutivo",
    "Observaciones",
    "EstadoActual",
    "FacturaCartera.Valor",
    "FacturaCartera.Fecha",
    "FacturaCartera.Tercero.Documento",
    "FacturaCartera.Tercero.NombreCompletoAN",
    "FechaObjecion",
    "ConceptoObjecion.Codigo",
    "Oid",
    "ConceptoObjecion.Nombre",
    "ValorObjecion",
    "FacturaCartera.Tercero.NombreCompletoNA",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ConceptoObjecion.Nombre",
    "ListadoConceptos.ServicioProductoFactura.Codigo",
    "ListadoConceptos.ServicioProductoFactura.Descripcion",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.ServicioProductoFactura.CentroCosto.CodigoNombreCentro",
    "ListadoConceptos.Observaciones",
]
ESCRITO = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4><p>La tarifa facturada es la pactada en el contrato "
    "vigente para la fecha del servicio, según su anexo tarifario.</p>"
)
OTRO_ESCRITO = (
    "<h4>ARGUMENTACIÓN JURÍDICA</h4><p>El servicio se prestó y está soportado en la historia "
    "clínica, con la orden médica y el registro de enfermería del mismo día.</p>"
)
CON_INSTRUCCIONES = (
    "<argumento>ESE HUS NO ACEPTA LA GLOSA TA0201. EL CONTRATO Y LA TARIFA SE DECLARAN "
    "NO AFIRMAR (FALTA LA FECHA DEL SERVICIO). LA AFIRMACION DE LA AUDITORIA NO SE "
    "AJUSTA A LA NORMATIVA VIGENTE.</argumento>"
)


def _fila(factura, consecutivo, oid, codigo="TA0801", valor=1000.0, estado="Confirmado", obs=None):
    fila = dict.fromkeys(COLUMNAS)
    fila.update(
        {
            "EstadoCxCObjecion": "Glosa_Inicial",
            "TipoObjecionTramite": "Clínico" if codigo.startswith("CL") else "Administrativo",
            "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad": DISPENSARIO,
            "FacturaCartera.Factura": factura,
            "FechaDocumento": datetime(2026, 11, 4, 11, 52, 26),
            "Consecutivo": consecutivo,
            "EstadoActual": estado,
            "FechaObjecion": datetime(2026, 11, 4),
            "Oid": 637422,
            "ValorObjecion": 0,
            "ListadoConceptos.ConceptoObjecion.Codigo": codigo,
            "ListadoConceptos.Oid": oid,
            "ListadoConceptos.ConceptoObjecion.Nombre": "LOS CARGOS PRESENTAN DIFERENCIAS",
            "ListadoConceptos.ServicioProductoFactura.Codigo": "911116",
            "ListadoConceptos.ValorObjecion": valor,
            "ListadoConceptos.Observaciones": obs or "SE GLOSA LA DIFERENCIA DE TARIFA_x000d_\n",
        }
    )
    return [fila[c] for c in COLUMNAS]


def _libro(i=(), r=(), d=(), inicial=(), columnas_i=COLUMNAS) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"])
    ws.append(CAB_INICIAL)
    for f in inicial:
        ws.append(f)
    for nombre, filas, cabeza in (("I", i, columnas_i), ("R", r, COLUMNAS), ("D", d, COLUMNAS)):
        if not filas:
            continue
        h = wb.create_sheet(nombre)
        h.append(cabeza)
        for f in filas:
            h.append(f)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


@pytest.fixture
def base(monkeypatch, tmp_path):
    monkeypatch.setenv("ENTRADA_UNICA_DIR", str(tmp_path / "entrada"))
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "gi"))
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine)
    monkeypatch.setattr(procesos_entrada, "fabrica_sesion", fabrica)
    s = fabrica()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


def _proceso(base, libro: bytes) -> ProcesoEntradaRecord:
    p = procesos_entrada.crear(base, usuario=COORD, archivo_nombre="LIBRO.xlsx", contenido=libro)
    procesos_entrada.correr(p.id, libro)
    base.expire_all()
    p = base.get(ProcesoEntradaRecord, p.id)
    assert p.estado == procesos_entrada.TERMINADO, p.error
    return p


def _glosa(base, factura, consecutivo, **campos) -> GlosaRecord:
    datos = dict(
        eps="MUTUAL SER EPS",
        factura=factura,
        consecutivo_dgh=str(consecutivo),
        codigo_glosa="TA0801",
        valor_objetado=1000.0,
        estado="RADICADA",
        dictamen=ESCRITO,
        codigo_respuesta="RE9901",
    )
    datos.update(campos)
    g = GlosaRecord(**datos)
    base.add(g)
    base.commit()
    return g


def _listo(base, g, veredicto=veredicto_guardado.LISTO, motivos=None):
    g.veredicto_radicar = veredicto
    g.veredicto_huella = veredicto_guardado.huella(g.dictamen)
    g.veredicto_motivos = json.dumps(motivos or [])
    base.commit()


def _concepto(base, g, oid, codigo="TA0801", valor=1000.0, **campos) -> ConceptoGlosaRecord:
    c = ConceptoGlosaRecord(
        glosa_id=g.id,
        factura=g.factura,
        consecutivo_dgh=g.consecutivo_dgh,
        codigo_glosa=codigo,
        oid_dgh=str(oid),
        valor_objetado=valor,
        observacion_eps="SE GLOSA LA DIFERENCIA DE TARIFA",
        **campos,
    )
    base.add(c)
    base.commit()
    return c


def _contestado(base, c, escrito=ESCRITO, veredicto=veredicto_guardado.LISTO, **campos):
    """El concepto contestado en «Analizar» (PN-82): su escrito y la copia oculta."""
    copia = GlosaRecord(
        eps="MUTUAL SER EPS",
        factura="N/A",
        codigo_glosa=c.codigo_glosa,
        valor_objetado=c.valor_objetado,
        estado="DUPLICADA_OCULTA",
        dictamen=escrito,
        responde_concepto_id=c.id,
        **campos,
    )
    base.add(copia)
    c.dictamen_html = escrito
    c.respondido_en = datetime(2026, 12, 1, 14, tzinfo=timezone.utc)
    base.commit()
    _listo(base, copia, veredicto)
    return copia


def _leer_zip(contenido: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        return {n: z.read(n) for n in z.namelist()}


def _hoja(contenido: bytes, nombre: str | None = None) -> list[list]:
    wb = load_workbook(io.BytesIO(contenido), data_only=True)
    ws = wb[nombre] if nombre else wb[wb.sheetnames[0]]
    return [list(f) for f in ws.iter_rows(values_only=True)]


# ── El formato es el de la herramienta ─────────────────────────────────────


def _herramienta():
    sys.path.insert(0, str(RAIZ / "tools"))
    import masivo_tramites_dgh
    import respuesta_tramites_dgh

    return masivo_tramites_dgh, respuesta_tramites_dgh


def test_las_columnas_la_hoja_y_el_tope_son_los_de_la_herramienta():
    herramienta, cargue = _herramienta()
    assert m.COLS_NUEVAS == cargue.COLS_NUEVAS
    assert m.MAX_FACTURAS_LOTE == cargue.MAX_FACTURAS_LOTE == 400
    assert m.HOJA == herramienta.HOJA
    assert m.CODIGOS_SIN_ACEPTAR == herramienta.CODIGOS_SIN_ACEPTAR
    assert m.REQUERIDAS == herramienta.REQUERIDAS
    assert m.COLUMNAS_DEL_EXPORT == len(COLUMNAS)


def test_el_correo_es_el_de_la_herramienta():
    herramienta, _ = _herramienta()
    archivos = [("MASIVO X 01122026.xlsx", 3, 7, 1234567.5), ("MASIVO X LOTE 02.xlsx", 1, 1, 500)]
    esperado = herramienta.correo("DISPENSARIO", [(Path(n), f, i, v) for n, f, i, v in archivos])
    assert m.correo("DISPENSARIO", archivos) == esperado
    assert "Asunto: Cargue masivo trámite de objeciones - DISPENSARIO" in esperado


# ── Leer el export del libro ───────────────────────────────────────────────


def test_lee_las_hojas_i_y_r_tal_cual_y_deja_la_d():
    libro = _libro(
        i=[_fila("HUS0000000001", 101, 1001), _fila("HUS0000000002", 102, 1002)],
        r=[_fila("HUS0000000003", 103, 1003)],
        d=[_fila("HUS0000000009", 109, 1009, codigo="DE1601")],
    )
    export = m.leer_export(libro)
    assert export.encabezado == COLUMNAS
    assert export.hojas == ["I", "R"]
    assert [r.oid for r in export.renglones] == ["1001", "1002", "1003"]
    primero = export.renglones[0]
    assert primero.hoja == "I" and primero.fila == 2
    assert primero.valores == _fila("HUS0000000001", 101, 1001)
    assert primero.factura == "HUS0000000001" and primero.consecutivo == "101"
    assert any("«D»" in a and "DS-22" in a for a in export.avisos)


def test_sin_el_oid_no_hay_masivo():
    sin_oid = [c for c in COLUMNAS if c != "ListadoConceptos.Oid"]
    fila = _fila("HUS0000000001", 101, 1001)
    del fila[COLUMNAS.index("ListadoConceptos.Oid")]
    with pytest.raises(m.SinElExport) as e:
        m.leer_export(_libro(i=[fila], columnas_i=sin_oid))
    assert "ListadoConceptos.Oid" in str(e.value) and "RECEPCIÓN" in str(e.value)


def test_avisa_si_el_export_no_trae_34_columnas():
    cortas = COLUMNAS[:-1]
    fila = _fila("HUS0000000001", 101, 1001)[:-1]
    export = m.leer_export(_libro(i=[fila], columnas_i=cortas))
    assert any("33 columnas" in a and "CO-26" in a for a in export.avisos)


# ── El MASIVO de un libro, de punta a punta ────────────────────────────────


def _escenario(base):
    """Ocho facturas del Dispensario en el libro; cada una prueba una regla."""
    inicial = [
        _fila_inicial(f"HUS000000000{n}", 100 + n, 1000 * n, VENCE, entidad="DISPENSARIO MEDICO")
        for n in range(1, 9)
    ]
    hoja_i = [
        _fila("HUS0000000001", 101, 1001),  # 1: lista, el escrito de la factura
        _fila("HUS0000000001", 101, 1002, codigo="TA0201", valor=500),
        _fila("HUS0000000002", 102, 2001),  # 2: un concepto NO LISTO
        _fila("HUS0000000002", 102, 2002),
        _fila("HUS0000000004", 104, 4001),  # 4: no está en el motor
        _fila("HUS0000000005", 105, 5001),  # 5: lista, con un renglón anulado
        _fila("HUS0000000005", 105, 5002, estado="Anulado"),
        _fila("HUS0000000006", 106, 6001, codigo="CL0201"),  # 6: calidad a tiempo
        _fila("HUS0000000007", 107, 7001),  # 7: acepta plata
        _fila("HUS0000000008", 108, 8001),  # 8: el escrito trae instrucciones
    ]
    hoja_r = [_fila("HUS0000000003", 103, 3001)]  # 3: ratificada con su texto fijo
    p = _proceso(base, _libro(i=hoja_i, r=hoja_r, inicial=inicial))

    g1 = _glosa(base, "HUS0000000001", 101)
    _listo(base, g1)
    _concepto(base, g1, 1001)
    _concepto(base, g1, 1002, codigo="TA0201", valor=500)

    g2 = _glosa(base, "HUS0000000002", 102, dictamen="Pendiente de análisis")
    _contestado(base, _concepto(base, g2, 2001))
    _contestado(
        base, _concepto(base, g2, 2002), escrito=OTRO_ESCRITO, veredicto=veredicto_guardado.NO_LISTO
    )

    g3 = _glosa(
        base,
        "HUS0000000003",
        103,
        estado="RATIFICADA",
        dictamen=TEXTO_RATIFICADA,
        codigo_respuesta=None,
        modelo_ia="texto_fijo/ratificada",
    )
    _concepto(base, g3, 3001)

    g5 = _glosa(base, "HUS0000000005", 105, workflow_state="RESPONDIDA")
    _concepto(base, g5, 5001)
    _concepto(base, g5, 5002)

    g6 = _glosa(base, "HUS0000000006", 106, dictamen="Pendiente de análisis")
    _contestado(base, _concepto(base, g6, 6001, codigo="CL0201"), escrito=OTRO_ESCRITO)

    g7 = _glosa(base, "HUS0000000007", 107, dictamen="Pendiente de análisis")
    _contestado(base, _concepto(base, g7, 7001), valor_aceptado=300.0, codigo_respuesta="RE9801")

    g8 = _glosa(base, "HUS0000000008", 108, dictamen=CON_INSTRUCCIONES)
    _listo(base, g8)
    _concepto(base, g8, 8001)
    return p


def _motivos(masivo) -> dict[str, set[str]]:
    salida: dict[str, set[str]] = {}
    for r in masivo.revisar + masivo.no_van:
        salida.setdefault(r.renglon.factura, set()).add(r.motivo.clave)
    return salida


def test_el_masivo_lleva_solo_las_facturas_listas_y_lo_demas_queda_en_el_revisar(base):
    p = _escenario(base)
    masivo = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)

    assert sorted(masivo.facturas) == ["HUS0000000001", "HUS0000000003", "HUS0000000005"]
    (archivo,) = masivo.archivos
    entidad = _normalizar_eps_canonica("DISPENSARIO MEDICO")
    assert archivo.entidad == entidad
    assert archivo.nombre == f"MASIVO {entidad.upper()} 01122026.xlsx"

    filas = _hoja(archivo.contenido)
    assert load_workbook(io.BytesIO(archivo.contenido)).sheetnames == [m.HOJA]
    assert filas[0] == COLUMNAS + m.COLS_NUEVAS
    oid = COLUMNAS.index("ListadoConceptos.Oid")
    assert [f[oid] for f in filas[1:]] == [1001, 1002, 5001, 3001]
    for f in filas[1:]:
        assert f[34] == datetime(2026, 12, 1)
        assert f[36] == 0
        assert f[37]
    por_oid = {f[oid]: f for f in filas[1:]}
    assert por_oid[1001][35] == "RE9901"
    assert "La tarifa facturada es la pactada" in por_oid[1001][37]
    assert por_oid[3001][35] == "RE9901"
    assert por_oid[3001][37] == TEXTO_RATIFICADA
    # Las 34 columnas, tal cual las trae el libro.
    assert por_oid[1001][:34] == _fila("HUS0000000001", 101, 1001)

    motivos = _motivos(masivo)
    assert motivos["HUS0000000002"] == {"NO_LISTO", "FACTURA_A_MEDIAS"}
    assert motivos["HUS0000000004"] == {"NO_ESTA"}
    assert motivos["HUS0000000005"] == {"ANULADA"}
    assert motivos["HUS0000000006"] == {"CALIDAD"}
    assert motivos["HUS0000000007"] == {"CODIGO"}
    assert motivos["HUS0000000008"] == {"INSTRUCCIONES"}
    assert masivo.quejas == []

    # La calidad va al REVISAR con el texto que tiene el motor, para decidir con él.
    (cl,) = [r for r in masivo.revisar if r.renglon.factura == "HUS0000000006"]
    assert "historia clínica" in cl.texto and "DS-28" in cl.motivo.texto


def test_el_zip_trae_el_masivo_el_correo_el_revisar_y_el_leame(base):
    p = _escenario(base)
    masivo = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)
    archivos = _leer_zip(masivo.zip)
    entidad = masivo.archivos[0].entidad.upper()
    assert set(archivos) == {
        f"MASIVO {entidad} 01122026.xlsx",
        f"MASIVO {entidad} 01122026 - CORREO ING NELSON.txt",
        "MASIVO 01122026 - REVISAR (no se sube).xlsx",
        "LEAME - MASIVO 01122026.txt",
    }
    correo = archivos[f"MASIVO {entidad} 01122026 - CORREO ING NELSON.txt"].decode()
    assert f"Asunto: Cargue masivo trámite de objeciones - {entidad}" in correo
    assert "3 facturas, 4 ítems, valor $3.500" in correo

    revisar = _hoja(archivos["MASIVO 01122026 - REVISAR (no se sube).xlsx"], "REVISAR")
    assert revisar[0] == m.COLS_REVISAR
    assert {f[1] for f in revisar[1:]} == {
        "HUS0000000002",
        "HUS0000000004",
        "HUS0000000006",
        "HUS0000000007",
        "HUS0000000008",
    }
    no_van = _hoja(archivos["MASIVO 01122026 - REVISAR (no se sube).xlsx"], "NO_VAN_EN_EL_MASIVO")
    assert [(f[1], f[6]) for f in no_van[1:]] == [("HUS0000000005", "Objeción anulada en DGH")]

    leame = archivos["LEAME - MASIVO 01122026.txt"].decode()
    assert "FECHA DE CARGUE 01/12/2026" in leame
    assert "3 facturas, 4 ítems" in leame
    assert "Hoja REVISAR: 6 renglones de 5 facturas" in leame
    assert "Hoja NO_VAN_EN_EL_MASIVO: 1 renglón:" in leame
    assert "DS-28" in leame and "Bien: las columnas del export no cambiaron" in leame
    assert "Coord <coord@hus.test>" in leame


def test_queda_anotado_y_lo_que_ya_salio_no_se_repite_salvo_que_se_pida(base):
    p = _escenario(base)
    primero = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)
    guardado = json.loads(base.get(ProcesoEntradaRecord, p.id).resumen_json)[m.LLAVE_EN_EL_PROCESO]
    assert len(guardado) == 1 and sorted(guardado[0]["facturas"]) == sorted(primero.facturas)
    eventos = base.query(AuditLogRecord).filter(AuditLogRecord.accion == m.ACCION).all()
    assert len(eventos) == 1 and "3 facturas" in eventos[0].detalle
    assert eventos[0].registro_id == p.id

    segundo = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)
    assert segundo.archivos == [] and segundo.ya_salieron == 3
    ya = [r for r in segundo.no_van if r.motivo.clave == "YA_SALIO"]
    assert {r.renglon.factura for r in ya} == set(primero.facturas)
    assert all("Ya salió en el MASIVO del" in r.motivo.texto for r in ya)

    tercero = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD, incluir_ya_salieron=True)
    assert sorted(tercero.facturas) == sorted(primero.facturas)
    # Sin lista de facturas en la pantalla: solo cuántas, cuándo y quién.
    detalle = procesos_entrada.detalle(base, base.get(ProcesoEntradaRecord, p.id))
    anteriores = detalle["resultado"][m.LLAVE_EN_EL_PROCESO]
    assert [a["facturas"] for a in anteriores] == [3, 3]
    assert anteriores[0]["por"] == "Coord" and anteriores[0]["en"].endswith("+00:00")


def test_maximo_de_facturas_por_archivo_sin_partir_ninguna(base):
    p = _escenario(base)
    masivo = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD, maximo=2)
    assert [a.nombre.rsplit(" ", 2)[-2:] for a in masivo.archivos] == [
        ["LOTE", "01.xlsx"],
        ["LOTE", "02.xlsx"],
    ]
    assert [a.facturas for a in masivo.archivos] == [
        ["HUS0000000001", "HUS0000000005"],
        ["HUS0000000003"],
    ]
    correo = next(iter(masivo.correos.values()))
    assert "LOTE 01.xlsx: 2 facturas, 3 ítems" in correo and "LOTE 02.xlsx: 1 facturas" in correo


def test_la_calidad_extemporanea_va_con_su_texto_fijo(base):
    texto = generar_texto_extemporanea(25)
    p = _proceso(
        base,
        _libro(
            i=[_fila("HUS0000000011", 111, 11001, codigo="CL0101")],
            inicial=[
                _fila_inicial("HUS0000000011", 111, 1000, VENCE, entidad="DISPENSARIO MEDICO")
            ],
        ),
    )
    g = _glosa(base, "HUS0000000011", 111, dictamen="Pendiente de análisis")
    _contestado(
        base,
        _concepto(base, g, 11001, codigo="CL0101"),
        escrito=texto,
        codigo_respuesta="RE9502",
        modelo_ia="texto_fijo/extemporanea",
        dias_radicacion_dgh=25,
    )
    masivo = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)
    assert masivo.facturas == ["HUS0000000011"]
    (fila,) = _hoja(masivo.archivos[0].contenido)[1:]
    assert fila[35] == "RE9502" and fila[36] == 0 and fila[37] == texto


def test_sin_oid_y_oid_repetido_van_al_revisar(base):
    p = _proceso(
        base,
        _libro(
            i=[
                _fila("HUS0000000021", 121, None),
                _fila("HUS0000000022", 122, 22001),
                _fila("HUS0000000022", 122, 22001),
            ]
        ),
    )
    masivo = m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)
    assert masivo.archivos == []
    assert _motivos(masivo) == {"HUS0000000021": {"SIN_OID"}, "HUS0000000022": {"OID_REPETIDO"}}
    # Sin lista de Cartera, la entidad es la del export.
    assert {r.entidad for r in masivo.revisar} == {_normalizar_eps_canonica(DISPENSARIO)}


def test_sin_el_libro_guardado_lo_dice(base):
    p = _escenario(base)
    procesos_entrada.ruta_del_libro(p).unlink()
    from app.services.avance_del_libro import SinElLibro

    with pytest.raises(SinElLibro) as e:
        m.del_proceso(base, p, fecha_cargue=FECHA, usuario=COORD)
    assert "export de SEGUIMIENTO" in str(e.value)


def test_un_export_subido_aparte_usa_la_entidad_del_export(base):
    g = _glosa(base, "HUS0000000031", 131)
    _listo(base, g)
    _concepto(base, g, 31001)
    wb = Workbook()
    ws = wb.active
    ws.title = m.HOJA
    ws.append(COLUMNAS)
    ws.append(_fila("HUS0000000031", 131, 31001))
    contenido = io.BytesIO()
    wb.save(contenido)
    masivo = m.de_un_export(
        base, contenido.getvalue(), nombre="export.xlsx", fecha_cargue=FECHA, usuario=COORD
    )
    assert masivo.facturas == ["HUS0000000031"]
    assert masivo.archivos[0].entidad == _normalizar_eps_canonica(DISPENSARIO)
    assert (
        "el export «export.xlsx», subido aparte"
        in _leer_zip(masivo.zip)["LEAME - MASIVO 01122026.txt"].decode()
    )
    # El export suelto no queda anotado en ningún proceso.
    assert base.query(AuditLogRecord).filter(AuditLogRecord.accion == m.ACCION).count() == 0


# ── El archivo escrito ─────────────────────────────────────────────────────


def test_un_texto_que_empieza_con_igual_no_se_vuelve_formula():
    fila = _fila("HUS0000000001", 101, 1001, obs="=SUMA(A1:A2) NO ES UNA FORMULA")
    contenido = m.escribir_masivo(COLUMNAS, [fila + [FECHA, "RE9901", 0, "=TEXTO"]])
    ws = load_workbook(io.BytesIO(contenido))[m.HOJA]
    obs = COLUMNAS.index("ListadoConceptos.Observaciones") + 1
    assert ws.cell(row=2, column=obs).value == "=SUMA(A1:A2) NO ES UNA FORMULA"
    assert ws.cell(row=2, column=obs).data_type == "s"
    assert ws.cell(row=2, column=38).value == "=TEXTO"
    assert m.comprobar(contenido, COLUMNAS, [fila + [FECHA, "RE9901", 0, "=TEXTO"]]) == []


def test_la_comprobacion_ve_lo_que_cambio_lo_vacio_y_los_oid_repetidos():
    fila = _fila("HUS0000000001", 101, 1001) + [FECHA, "RE9901", 0, "TEXTO"]
    contenido = m.escribir_masivo(COLUMNAS, [fila, list(fila[:-1]) + [""]])
    otra = list(fila)
    otra[COLUMNAS.index("Consecutivo")] = 999
    quejas = m.comprobar(contenido, COLUMNAS, [otra, fila])
    assert any("celdas de las columnas del export cambiaron" in q for q in quejas)
    assert any("celdas vacías en las cuatro columnas del cargue" in q for q in quejas)
    assert any("Oid salen más de una vez" in q for q in quejas)
