"""SANITAS desde la Bandeja: el Excel de SANITAS se llena con lo contestado (PN-91).

Yesid, 30-11-2026: «este mismo sistema se podria implementar con sanitas que es por
correo y toca reponder el excel que ellos envian». Escogió «El escrito entero» para
OBSERVACIONES_RESPUESTA_GLOSA y, para ACEPTA y NO_ACEPTA, mandó un Excel respondido
(HUS557819, 70 renglones): ACEPTA en 0, NO_ACEPTA con lo glosado del renglón (números) y
el mismo escrito en todos. Contra ese Excel, con un libro simulado, el motor lo llenó
igual: 0 celdas distintas (bitácora del 30-11).

Aquí, con un Excel inventado del mismo formato (66 columnas; ningún nombre, documento
ni cifra es de un paciente), se comprueba que:
  - llena solo ACEPTA, NO_ACEPTA y OBSERVACIONES_RESPUESTA_GLOSA, con números y el
    escrito entero, y no toca nada más;
  - no pisa lo que ya estaba escrito;
  - si un renglón no tiene una respuesta segura, no llena nada y dice cuál;
  - si el grupo acepta todo, ACEPTA lleva lo glosado;
  - un archivo que no es el de SANITAS se dice, no se adivina;
  - la ruta de la ventana revisa y baja el Excel, y el canal sabe que es SANITAS.
"""

from __future__ import annotations

import io
from datetime import datetime

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import ConceptoGlosaRecord, GlosaRecord
from app.services import sanitas_desde_la_bandeja as sn

ENTIDAD = "EPS SANITAS S.A.S."
FACTURA = "HUS0000990301"

COLUMNAS = [
    "TIPO IDENT PRESTADOR", "NUMERO IDENT PRESTADOR", "NOMBRES PRESTADOR", "SUCURSAL IPS",
    "NOMBRE DE LA SUCURSAL IPS", "CIUDAD PRESTADOR IPS", "NUMERO DE FACTURA",
    "FECHA DE FACTURA", "ID GLOSA", "NIVEL GLOSA", "CODIGO CONCEPTO GENERAL",
    "NOMBRE CONCEPTO GENERAL", "CODIGO CONCEPTO ESPECIFICO", "NOMBRE CONCEPTO ESPECIFICO",
    "CODIGO CONCEPTO APLICACION", "NOMBRE CONCEPTO APLICACION", "VALOR TOTAL NEGOCIADO GLOSA",
    "VALOR FACTURADO GLOSA", "PORCENTAJE IVA", "VALOR IVA", "VALOR GLOSADO GLOSA",
    "VALOR IVA GLOSA", "VALOR GLOSADO PRESTADOR", "VALOR REAL GLOSA", "CONCEPTO GLOSA",
    "CONSECUTIVO DEL USUARIO", "TIPO IDENT AFILIADO", "NUMERO IDENT AFILIADO",
    "NOMBRE AFILIADO", "PLAN", "CODIGO PROCEDIMIENTO", "NOMBRE PROCEDIMIENTO",
    "CODIGO PROCEDIMIENTO PRESTADOR", "CODIGO HOMOLOGO", "NOMBRE HOMOLOGO",
    "CODIGO CONCEPTO NORMAL", "NOMBRE CONCEPTO NORMAL", "CODIGO CONCEPTO ADICIONAL",
    "NOMBRE CONCEPTO ADICIONAL", "CODIGO MEDICAMENTO", "NOMBRE MEDICAMENTO",
    "CODIGO MEDICAMENTO PRESTADOR", "CODIGO MEDICAMENTO E INSUMO IPS",
    "DESCRIPCION MEDICAMENTO E INSUMO IPS", "CANTIDAD PROCEDIMIENTO", "CANTIDAD MEDICAMENTO",
    "CANTIDAD CONCEPTO NORMAL", "CANTIDAD CONCEPTO ADICIONAL", "CANTIDAD MEDICAMENTO IPS",
    "FECHA ATENCION", "TIPO ATENCION", "TIPO DE SERVICIO", "NÚMERO DE AUTORIZACIÓN",
    "ESTADO DE LA AUTORIZACIÓN", "CONSECUTIVO", "OBSERVACIONES", "VALIDACION DE LA GLOSA",
    "DESCRIPCIÓN PLAN RADICACIÓN", "REGIONAL SUCURSAL IPS", "PRODUCTO", "NUMERO DE RADICACION",
    "FECHA DE RADICACION", "CLASE DE CUENTA", "ACEPTA", "NO_ACEPTA",
    "OBSERVACIONES_RESPUESTA_GLOSA",
]  # fmt: skip

# Como la manda SANITAS: sin espacios.
OBS = (
    "SEOBJETA{servicio}NOSERECONOCELATOTALIDADDELAFACTURANOSEEVIDENCIALOSSOPORTESCOMPLETOS"
    "DELASFACTURASDIRIGIDASALPAGADORDELSOAT"
)
ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA SO3601 POR LOS SIGUIENTES SERVICIOS. LA ENTIDAD OBJETA LA "
    "FACTURA COMPLETA PORQUE NO SE ADJUNTÓ LA FACTURA EN LA QUE SE VERIFIQUE LA SUPERACIÓN "
    "DEL TOPE DEL SOAT. SEGÚN EL DECRETO 780 DE 2016, LA PÓLIZA SOAT RESPONDE PRIMERO HASTA "
    "SU TOPE. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
RENGLONES = [
    ("GLUCOMETRIA", 4700.0),
    ("HEMOGRAMA", 21978.0),
    ("TERAPIA RESPIRATORIA", 44900.0),
]


def _excel(
    renglones=RENGLONES,
    *,
    ya: dict | None = None,
    factura: str = "HUS990301",
    valor_en_texto: bool = True,
) -> bytes:
    """`valor_en_texto`: SANITAS manda VALOR GLOSADO GLOSA como texto («102700»); así
    venían los 70 renglones del respondido de la HUS557819."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Glosa"
    ws.append(COLUMNAS)
    for n, (servicio, valor) in enumerate(renglones, start=1):
        fila = {c: None for c in COLUMNAS}
        fila.update(
            {
                "TIPO IDENT PRESTADOR": "NI",
                "NUMERO IDENT PRESTADOR": 900006037,
                "NUMERO DE FACTURA": factura,
                "ID GLOSA": 7000 + n,
                "NIVEL GLOSA": "PROCEDIMIENTO",
                "CODIGO CONCEPTO GENERAL": "SO",
                "CODIGO CONCEPTO ESPECIFICO": "36",
                "VALOR GLOSADO GLOSA": str(int(valor)) if valor_en_texto else valor,
                "NOMBRE AFILIADO": "PACIENTE DE PRUEBA",
                "NOMBRE PROCEDIMIENTO": servicio,
                "OBSERVACIONES": OBS.format(servicio=servicio.replace(" ", "")),
            }
        )
        fila.update((ya or {}).get(n, {}))
        ws.append([fila[c] for c in COLUMNAS])
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def _html(escrito: str) -> str:
    return f'<div style="font-size:12px;line-height:1.9;">{escrito}</div>'


@pytest.fixture()
def db():
    motor = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=motor)
    ses = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    yield ses
    ses.close()


def _libro(db, *, sin_respuesta: tuple = (), aceptado: bool = False) -> GlosaRecord:
    """La glosa del libro con un renglón por servicio, como lo deja el bot de OBJECIONES
    de SANITAS («<código> <servicio>: <observación>$<valor>»), contestada en la Bandeja."""
    libro = GlosaRecord(
        eps=ENTIDAD,
        factura=FACTURA,
        codigo_glosa="SO3601",
        etapa="INICIAL",
        estado="RESPONDIDA",
        workflow_state="RESPONDIDA",
        texto_glosa_original="",
        creado_en=datetime(2026, 11, 20, 9, 0),
    )
    db.add(libro)
    db.commit()
    for servicio, valor in RENGLONES:
        obs = OBS.format(servicio=servicio.replace(" ", ""))
        contestado = servicio not in sin_respuesta
        c = ConceptoGlosaRecord(
            glosa_id=libro.id,
            factura=FACTURA,
            codigo_glosa="SO3601",
            valor_objetado=valor,
            observacion_eps=f"SO3601 {servicio}: {obs}${int(valor)}",
            cups_descripcion=f"9000 {servicio}",
            dictamen_html=_html(ESCRITO) if contestado else None,
            respondido_en=datetime(2026, 11, 28) if contestado else None,
        )
        db.add(c)
        db.commit()
        if contestado:
            db.add(
                GlosaRecord(
                    eps=ENTIDAD,
                    factura=FACTURA,
                    codigo_glosa="SO3601",
                    valor_objetado=valor,
                    valor_aceptado=valor if aceptado else 0.0,
                    etapa="INICIAL",
                    estado="DUPLICADA_OCULTA",
                    responde_concepto_id=c.id,
                    codigo_respuesta="RE9702" if aceptado else "RE9901",
                    dictamen=_html(ESCRITO),
                )
            )
            db.commit()
    return libro


def _hoja(contenido: bytes):
    ws = load_workbook(io.BytesIO(contenido)).worksheets[0]
    col = {c.value: c.column - 1 for c in ws[1]}
    return ws, col


@pytest.mark.parametrize("valor_en_texto", [True, False], ids=["valor-en-texto", "valor-numero"])
def test_llena_las_tres_columnas_como_el_respondido(db, valor_en_texto):
    _libro(db)
    original = _excel(valor_en_texto=valor_en_texto)
    salida = sn.armar(db, original)
    assert salida["excel"] is not None
    assert (salida["renglones"], salida["llenados"], salida["ya_traian_respuesta"]) == (3, 3, 0)
    ws, col = _hoja(salida["excel"])
    for fila, (_servicio, valor) in zip(ws.iter_rows(min_row=2), RENGLONES):
        assert fila[col["ACEPTA"]].value == 0 and isinstance(fila[col["ACEPTA"]].value, int)
        assert fila[col["NO_ACEPTA"]].value == int(valor)
        assert isinstance(fila[col["NO_ACEPTA"]].value, int)
        assert fila[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value == ESCRITO  # el entero
    # Nada más cambió: las otras 63 columnas, celda por celda.
    antes, _ = _hoja(original)
    for a, b in zip(antes.iter_rows(), ws.iter_rows()):
        for x, y in zip(a[:63], b[:63]):
            assert x.value == y.value, x.coordinate


def test_no_pisa_lo_que_ya_estaba_escrito(db):
    _libro(db)
    ya = {2: {"NO_ACEPTA": 1, "OBSERVACIONES_RESPUESTA_GLOSA": "ESCRITO A MANO"}}
    salida = sn.armar(db, _excel(ya=ya))
    assert (salida["llenados"], salida["ya_traian_respuesta"]) == (2, 1)
    ws, col = _hoja(salida["excel"])
    segunda = list(ws.iter_rows(min_row=3, max_row=3))[0]
    assert segunda[col["NO_ACEPTA"]].value == 1
    assert segunda[col["OBSERVACIONES_RESPUESTA_GLOSA"]].value == "ESCRITO A MANO"
    assert segunda[col["ACEPTA"]].value is None


def test_sin_una_respuesta_segura_no_se_llena_nada(db):
    _libro(db, sin_respuesta=("HEMOGRAMA",))
    salida = sn.armar(db, _excel())
    assert salida["excel"] is None and salida["llenados"] == 0
    (factura,) = salida["facturas"]
    assert not factura["completa"] and not factura["incluida"]
    assert factura["cuantos_problemas"] >= 1
    assert "no tiene respuesta" in factura["problemas"][0]["motivo"]


def test_si_el_grupo_acepta_todo_acepta_lleva_lo_glosado(db):
    _libro(db, aceptado=True)
    ws, col = _hoja(sn.armar(db, _excel())["excel"])
    for fila, (_servicio, valor) in zip(ws.iter_rows(min_row=2), RENGLONES):
        assert fila[col["ACEPTA"]].value == int(valor)
        assert fila[col["NO_ACEPTA"]].value == 0


def test_la_factura_que_no_esta_en_la_bandeja(db):
    salida = sn.armar(db, _excel())
    (factura,) = salida["facturas"]
    assert factura["glosa_id"] is None and salida["excel"] is None
    assert factura["problemas"][0]["motivo"] == "la factura no está en la Bandeja"


def test_un_archivo_que_no_es_el_de_sanitas(db):
    wb = Workbook()
    wb.active.append(["FACTURA", "VALOR"])
    b = io.BytesIO()
    wb.save(b)
    with pytest.raises(sn.ExcelMalo, match="le faltan las columnas"):
        sn.armar(db, b.getvalue())
    with pytest.raises(sn.ExcelMalo, match="no se pudo abrir"):
        sn.armar(db, b"esto no es un Excel")


def test_cual_es_sanitas():
    assert sn.es_de_sanitas("EPS SANITAS S.A.S.")
    assert sn.es_de_sanitas("SANITAS EPS")
    assert not sn.es_de_sanitas("COLSANITAS MEDICINA PREPAGADA")
    assert not sn.es_de_sanitas("SALUD TOTAL EPS")


# ── La ruta de la ventana y el canal ─────────────────────────────────────


@pytest.fixture()
def como(db):
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.database import get_db
    from app.main import app

    quien = {"u": None}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_usuario_actual] = lambda: quien["u"]

    def _como(usuario):
        quien["u"] = usuario
        return TestClient(app)

    try:
        yield _como
    finally:
        app.dependency_overrides.clear()


def _coordinacion():
    from app.models.db import UsuarioRecord

    return UsuarioRecord(id=8, email="coordinacion@hus.test", rol="COORDINADOR", activo=1)


def _subir(cliente, glosa_id: int, contenido: bytes, descargar: bool = False):
    url = f"/glosas/{glosa_id}/sanitas/excel" + ("?descargar=1" if descargar else "")
    return cliente.post(
        url, files={"excel": ("900006037.xlsx", contenido, "application/octet-stream")}
    )


def test_la_ruta_revisa_y_baja_el_excel(db, como):
    libro = _libro(db)
    c = como(_coordinacion())
    r = _subir(c, libro.id, _excel())
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["trae_esta_factura"] and d["registros"] == 3 and d["nombre"] == "900006037.xlsx"
    assert d["facturas"][0]["incluida"]
    baja = _subir(c, libro.id, _excel(), descargar=True)
    assert baja.status_code == 200, baja.text
    assert 'filename="900006037.xlsx"' in baja.headers["content-disposition"]
    assert baja.headers["x-registros"] == "3"
    ws, col = _hoja(baja.content)
    assert ws.cell(row=2, column=col["OBSERVACIONES_RESPUESTA_GLOSA"] + 1).value == ESCRITO


def test_la_ruta_no_baja_un_excel_a_medias(db, como):
    libro = _libro(db, sin_respuesta=("HEMOGRAMA",))
    r = _subir(como(_coordinacion()), libro.id, _excel(), descargar=True)
    assert r.status_code == 409
    assert "sin una respuesta segura" in r.text


def test_la_ruta_dice_que_el_archivo_no_es_el_de_sanitas(db, como):
    libro = _libro(db)
    r = _subir(como(_coordinacion()), libro.id, b"no es un Excel")
    assert r.status_code == 400


def test_una_glosa_de_otra_entidad_no_tiene_excel_de_sanitas(db, como):
    libro = _libro(db)
    libro.eps = "SALUD TOTAL EPS"
    db.commit()
    assert _subir(como(_coordinacion()), libro.id, _excel()).status_code == 400


def test_la_ventana_sabe_que_es_sanitas(db):
    from app.services.bandeja_glosas import canal_para_la_ventana

    canal = canal_para_la_ventana(db, _libro(db), None)
    assert canal["sanitas"] is True and canal["salud_total"] is False
