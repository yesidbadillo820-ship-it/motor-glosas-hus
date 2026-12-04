"""La glosa del motor tiene que cuadrar con la del ADRES: el caso HUS314460.

25-11-2026, Yesid, con la factura HUS314460 del paquete 31142 abierta en la
pantalla «Glosas ADRES»: «necesito que me cuadre» y «deberian ser
1.126.808,50». El detalle de pagos del ADRES (Reclamaciones → Reportes Lupa al
giro) le pone a esa factura $1.126.808,50 de glosa. La pantalla decía:

- **$1.168.742** en «Valor glosado». El reporte del ADRES abre un renglón por
  cada causal: cuatro ERTAGRAM y cuatro CLENOX vienen dos veces (3107 y 4307).
  Los ERTAGRAM vienen en parejas seguidas y el motor los juntaba; los CLENOX
  llegan regados entre las filas 31 y 72, y solo juntaba una de las cuatro
  parejas. Contaba tres CLENOX de más: 3 × $13.978 = $41.934.
- **$1.923.804** en el aviso «El ADRES dice…». No era del ADRES: era la suma
  del mismo reporte, con los repetidos, que había entrado como cifra oficial.
- Los 50 centavos que faltan son un renglón de $0,50 (un ERTAGRAM aprobado por
  $185.270,50). El cargue deja por fuera lo de menos de un peso; la cifra del
  ADRES sí lo trae.

Y, de paso, el libro que mandó trae otras tres hojas («GLOSA», «Hoja3» y
«ASIGNACION»). El motor las leía todas con las columnas de la primera, y de
«Hoja3» salían 1.090 renglones de facturas «0», «1», «10»…

Los valores son los de la factura real, sin datos del paciente.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import (
    ROL_COORDINADOR,
    FacturaAdresRecord,
    GlosaAdresRecord,
    UsuarioRecord,
)
from app.services import preauditoria_adres as svc

openpyxl = pytest.importorskip("openpyxl")

RAIZ = Path(__file__).resolve().parents[2]

CAUSALES = {
    "3106": "3106- Soporte de material  ausente o incompleto",
    "3107": "3107- Soporte de medicamentos ausente o incompleto",
    "3202": "3202- La consulta no esta justificada",
    "4307": "4307- El valor del medicamento o dispositivo médico reclamado es superior al "
    "valor establecido en la normatividad vigente.",
    "4507": "4507- El medicamento hace parte de otro servicio y se cobra adicionalmente.",
}
OME = "OMEPRAZOL 40 MG CAJA PLEGADIZA CON 50 VI"
CEF = "CEFEPIME 1 G FRASCO VIAL DE VIDRIO TIPO "
ERT = "ERTAGRAM® 1 G"
DIP = "DIPIRONA SODICA 2.5 G/5 ML AMPOLLA DE 5 "
CLE = "CLENOX-CAJA POR 1 JERINGA PRELLENADA EN "
MED, DIS, PRO = "Medicamentos", "Dispositivos Médicos", "Procedimientos"

# Los renglones glosados de la HUS314460, en el orden en que los trae el
# reporte: (tipo, código, servicio, cant. reclamada, reclamado, cant. aprobada,
# aprobado, glosado, causal).
HUS314460 = [
    (MED, "19922566-09", OME, 1, 5500, 0, 0, 5500, "3107"),
    (MED, "19963653-01", CEF, 1, 8800, 0, 0, 8800, "3107"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "4307"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "3107"),
    (MED, "19993029-4", DIP, 3, 5100, 0, 0, 5100, "3107"),
    (DIS, "", "JERINGA DESECHABLES 5ML", 3, 2100, 0, 0, 2100, "3106"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "4307"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "3107"),
    (MED, "19922566-09", OME, 1, 5500, 0, 0, 5500, "3107"),
    (MED, "19963653-01", CEF, 3, 26400, 0, 0, 26400, "3107"),
    (DIS, "", "JERINGA DESECHABLE 10 ML", 6, 5400, 0, 0, 5400, "3106"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "3107"),
    (MED, "19993029-4", DIP, 3, 5100, 0, 0, 5100, "3107"),
    (MED, "19993029-4", DIP, 3, 5100, 0, 0, 5100, "3107"),
    (MED, "19963653-01", CEF, 2, 17600, 0, 0, 17600, "3107"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "4307"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "3107"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "4307"),
    (MED, "20117466-1", ERT, 1, 185271, 0, 0, 185271, "3107"),
    (MED, "20117466-1", ERT, 1, 131512, 0, 0, 131512, "3107"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "4307"),
    (MED, "20117466-1", ERT, 1, 185271, 1, 185270.5, 0.5, "4307"),
    (DIS, "", "JERINGA DESECHABLE 10 ML", 4, 3600, 0, 0, 3600, "3106"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "3107"),
    (MED, "19993029-4", DIP, 3, 5100, 0, 0, 5100, "3107"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "4307"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "3107"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "4307"),
    (MED, "19922566-09", OME, 1, 5500, 0, 0, 5500, "3107"),
    (MED, "19922566-09", OME, 1, 5500, 0, 0, 5500, "3107"),
    (MED, "19922566-09", OME, 1, 5500, 0, 0, 5500, "3107"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "3107"),
    (MED, "19950452-109", CLE, 1, 13978, 0, 0, 13978, "4307"),
    (PRO, "39145", "Consulta de urgencias", 1, 81400, 0, 0, 81400, "3202"),
    (MED, "19993029-4", DIP, 3, 5100, 0, 0, 5100, "4507"),
]

DEL_ADRES = 1126808.5  # Reporte detalle reclamaciones: glosado de la HUS314460
SUMA_DEL_REPORTE = 1923804.5  # los 35 renglones, con los repetidos
LO_QUE_DECIA = 1168742.0  # la pantalla antes del arreglo

ENCABEZADO = [
    "Código Habilitación",
    "Número Radicación",
    "Número Factura",
    "Número Paquete",
    "Cantidad Reclamado",
    "Valor Reclamado",
    "Cantidad Aprobada",
    "Valor Aprobado",
    "Valor Glosado",
    "Tip- Num Doc Victima",
    "Consecutivo Item",
    "Tipo Elemento",
    "Cod Elemento",
    "Descripción Elemento",
    "Descripción Glosa",
    "Descripción Anotación",
]


def _renglon(factura, fila):
    tipo, cod, desc, cant_rec, rec, cant_apr, apr, glosado, causal = fila
    return [
        "680010079201",
        "14541009",
        factura,
        31142,
        cant_rec,
        rec,
        cant_apr,
        apr,
        glosado,
        "CC-0",
        "",
        tipo,
        cod,
        desc,
        CAUSALES[causal],
        "",
    ]


def _bytes(wb) -> bytes:
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _reporte(otras_hojas: bool = False, portada: bool = False, extra=None) -> bytes:
    """El ReporteGlosasReclamPJ del ADRES, con su título arriba.

    `otras_hojas` le agrega las copias de trabajo del equipo, como el libro
    real del 31142: «GLOSA» (corrida una columna) y «Hoja3».
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    if portada:
        ws.title = "PORTADA"
        ws.append(["Paquete 31142, preparado por el área"])
        ws = wb.create_sheet("ReporteGlosasReclamPJ_RADICACIO")
    else:
        ws.title = "ReporteGlosasReclamPJ_RADICACIO"
    for _ in range(6):
        ws.append([])
    ws.append(ENCABEZADO)
    # Dos renglones que el ADRES aprobó: no se responden.
    ws.append(
        _renglon("HUS314460", (PRO, "38134", "Habitación", 1, 340800, 1, 340800, 0, "3107"))[:14]
    )
    for fila in HUS314460:
        ws.append(_renglon("HUS314460", fila))
    for factura, fila in extra or []:
        ws.append(_renglon(factura, fila))
    if otras_hojas:
        glosa = wb.create_sheet("GLOSA")
        glosa.append([ENCABEZADO[0], None, *ENCABEZADO[1:], "TIPO GLOSA"])
        for fila in HUS314460:
            r = _renglon("HUS314460", fila)
            glosa.append([r[0], None, *r[1:], "SOPORTE"])
        hoja3 = wb.create_sheet("Hoja3")
        hoja3.append(ENCABEZADO[2:] + ["TIPO GLOSA"])
        for fila in HUS314460[-2:]:
            hoja3.append(_renglon("HUS314460", fila)[2:] + ["PERTINENCIA"])
        asignacion = wb.create_sheet("ASIGNACION")
        asignacion.append(["Número Factura", "TIPO GLOSA", "MEDICO", "TECTNICO"])
        asignacion.append(["HUS314460", "PERTINENCIA", "LEIDY", "CLAUDIA"])
    return _bytes(wb)


def _lupa(valores: dict[str, float]) -> bytes:
    """El «Reporte detalle reclamaciones» del portal del ADRES, con su pinta real."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    ws.append([])
    ws.append([None, None, "ADRES\nREPORTE DETALLE RECLAMACIONES"])
    for _ in range(3):
        ws.append([])
    ws.append(
        [
            None,
            "Habilitación",
            None,
            "Numero Paquete",
            "Número radicación",
            "Factura",
            "Valor Reclamado",
            "Valor aprobado",
            "Valor glosado",
            "Servicios médicos",
            "Honorarios",
            "Compras",
            None,
            "Transporte",
        ]
    )
    for factura, glosado in valores.items():
        ws.append(
            [None, "680010079201", None, "31142", "14541009", factura, 0, 0, glosado, 0, 0, 0]
        )
    wb.create_sheet("Hoja2").append([None, None, "ADRES\nREPORTE DETALLE RECLAMACIONES"])
    return _bytes(wb)


def _tabla_dinamica(valores: dict[str, float]) -> bytes:
    """Lo que había entrado como cifra oficial: la suma del mismo reporte."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Etiquetas de fila", "Suma de Valor Glosado"])
    for factura, glosado in valores.items():
        ws.append([factura, glosado])
    return _bytes(wb)


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    # Como el motor: las sesiones no escriben solas antes de consultar.
    s = sessionmaker(bind=eng, autoflush=False)()
    yield s
    s.close()
    eng.dispose()


def _cargar(db, *, facturas=None, extra=None) -> int:
    paq = svc.importar_reporte(
        db,
        _reporte(extra=extra),
        nombre_archivo="ReporteGlosasReclamPJ_PAQUETE_31142.xlsx",
        importado_por="coordinador",
        facturas=facturas,
    )
    return paq.id


def _tarjeta(db, paquete_id, factura="HUS314460") -> dict:
    return svc.consultar_factura(db, factura, paquete_id=paquete_id)


def _en_la_lista(db, paquete_id, factura="HUS314460") -> dict:
    return next(
        x for x in svc.listar_facturas(db, paquete_id=paquete_id) if x["factura"] == factura
    )


# ─── La regla ───────────────────────────────────────────────────────────────


def _filas_macro():
    from preauditar_glosas_adres import FilaMacro

    return [
        FilaMacro(
            factura="HUS314460",
            tipo_elemento=tipo,
            codigo=cod,
            descripcion=desc,
            cant_reclamada=cr,
            valor_reclamado=rec,
            cant_aprobada=ca,
            valor_aprobado=apr,
            valor_glosado=glosado,
            descripcion_glosa=CAUSALES[causal],
            codigo_numerico=causal,
        )
        for tipo, cod, desc, cr, rec, ca, apr, glosado, causal in HUS314460
        if glosado >= 1  # el cargue deja por fuera lo de menos de un peso
    ]


def _marcas_nuevas(filas):
    from glosas_adres_por_factura import marcar_conteo_por_servicio

    return marcar_conteo_por_servicio(
        [
            svc._clave_item("314460", f.codigo, f.valor_glosado, f.consecutivo, f.descripcion)
            for f in filas
        ],
        [f.codigo_numerico for f in filas],
    )


class TestLaReglaPorServicio:
    def test_la_regla_vieja_contaba_siete_clenox(self):
        """El defecto, tal cual: solo juntaba la pareja de las filas 71 y 72."""
        from glosas_adres_por_factura import marcar_conteo

        filas = _filas_macro()
        marcas = marcar_conteo(filas)
        assert sum(1 for f, m in zip(filas, marcas, strict=True) if m and f.descripcion == CLE) == 7
        assert sum(f.valor_glosado for f, m in zip(filas, marcas, strict=True) if m) == LO_QUE_DECIA

    def test_los_clenox_salteados_son_cuatro(self):
        filas = _filas_macro()
        marcas = _marcas_nuevas(filas)
        clenox = [(f, m) for f, m in zip(filas, marcas, strict=True) if f.descripcion == CLE]
        assert len(clenox) == 8
        assert sum(1 for _f, m in clenox if m) == 4
        # Cuentan los de la causal del primero que trae el reporte (3107).
        assert {f.codigo_numerico for f, m in clenox if m} == {"3107"}

    def test_los_ertagram_pegados_siguen_siendo_cuatro(self):
        filas = _filas_macro()
        marcas = _marcas_nuevas(filas)
        ertagram = [
            (f, m)
            for f, m in zip(filas, marcas, strict=True)
            if f.descripcion == ERT and f.valor_glosado == 185271
        ]
        assert len(ertagram) == 8
        assert sum(1 for _f, m in ertagram if m) == 4
        assert {f.codigo_numerico for f, m in ertagram if m} == {"4307"}

    def test_la_suma_es_la_del_adres_menos_los_50_centavos(self):
        filas = _filas_macro()
        marcas = _marcas_nuevas(filas)
        assert sum(f.valor_glosado for f, m in zip(filas, marcas, strict=True) if m) == 1126808

    def test_la_misma_causal_repetida_son_servicios_distintos(self):
        """Las cinco DIPIRONA (cuatro 3107 y una 4507) son cinco: así las cuenta el ADRES."""
        filas = _filas_macro()
        marcas = _marcas_nuevas(filas)
        dipirona = [m for f, m in zip(filas, marcas, strict=True) if f.descripcion == DIP]
        assert dipirona == [True] * 5

    def test_si_el_ciclo_no_esta_completo_cuentan_todos(self):
        """HUS423752 del mismo paquete: 3108 una vez y 3209 tres. Ante la duda, alto."""
        from glosas_adres_por_factura import marcar_conteo_por_servicio

        assert marcar_conteo_por_servicio(["A"] * 4, ["3108", "3209", "3209", "3209"]) == [True] * 4

    def test_sin_causal_cuentan_todos(self):
        from glosas_adres_por_factura import marcar_conteo_por_servicio

        assert marcar_conteo_por_servicio(["A", "A"], ["", None]) == [True, True]

    def test_cada_renglon_necesita_su_causal(self):
        from glosas_adres_por_factura import marcar_conteo_por_servicio

        with pytest.raises(ValueError):
            marcar_conteo_por_servicio(["A", "A"], ["3107"])


# ─── La lectura del libro ───────────────────────────────────────────────────


class TestSoloLaHojaDelAdres:
    def _leer(self, tmp_path, contenido: bytes):
        from preauditar_glosas_adres import leer_reporte

        ruta = tmp_path / "ReporteGlosasReclamPJ_PAQUETE_31142.xlsx"
        ruta.write_bytes(contenido)
        return leer_reporte(ruta)

    def test_las_copias_del_equipo_no_meten_facturas_que_no_existen(self, tmp_path):
        filas = self._leer(tmp_path, _reporte(otras_hojas=True))
        assert {f.factura for f in filas} == {"HUS314460"}
        assert len(filas) == 34  # los 35 glosados menos el de $0,50

    def test_si_la_primera_hoja_no_es_el_reporte_lo_busca_en_las_demas(self, tmp_path):
        filas = self._leer(tmp_path, _reporte(portada=True))
        assert len(filas) == 34

    def test_el_cargue_del_libro_del_equipo_queda_igual_al_del_adres(self, db):
        paq = svc.importar_reporte(
            db,
            _reporte(otras_hojas=True),
            nombre_archivo="ReporteGlosasReclamPJ_PAQUETE_31142.xlsx",
            importado_por="coordinador",
        )
        assert paq.total_facturas == 1
        assert paq.total_filas == 34
        assert _tarjeta(db, paq.id)["resumen"]["valor_glosado_adres"] == 1126808


# ─── La pantalla ────────────────────────────────────────────────────────────


class TestLaPantallaCuadraConElAdres:
    def test_sin_cifra_oficial_la_tarjeta_ya_no_cuenta_los_clenox_de_mas(self, db):
        d = _tarjeta(db, _cargar(db))
        assert d["resumen"]["valor_glosado_adres"] == 1126808
        assert d["aviso_descuadre"] == ""

    def test_con_la_lupa_dice_1126808_50_y_no_avisa_nada(self, db):
        paq = _cargar(db)
        svc.importar_cifras_oficiales(db, _lupa({"HUS314460": DEL_ADRES}), paquete_id=paq)
        d = _tarjeta(db, paq)
        assert d["resumen"]["valor_glosado_adres"] == DEL_ADRES
        assert d["valor_glosado_oficial"] == DEL_ADRES
        assert d["aviso_descuadre"] == ""
        fila = _en_la_lista(db, paq)
        assert fila["valor_glosado"] == DEL_ADRES
        assert fila["cuadra"] is True

    def test_la_lupa_tambien_sirve_en_el_cargue(self, db):
        paq = _cargar(db, facturas=_lupa({"HUS314460": DEL_ADRES}))
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == DEL_ADRES

    def test_la_suma_del_reporte_como_cifra_oficial_avisa_con_sus_centavos(self, db):
        """Lo que pasó en el 31142: el aviso decía «$1.923.804» y era 1.923.804,50."""
        paq = _cargar(db, facturas=_tabla_dinamica({"HUS314460": SUMA_DEL_REPORTE}))
        aviso = _tarjeta(db, paq)["aviso_descuadre"]
        assert "$1.923.804,50" in aviso
        assert "$1.126.808" in aviso
        # Si no cuadra, la tarjeta muestra el detalle, que es lo que el gestor tiene enfrente.
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == 1126808

    def test_la_lupa_reemplaza_la_cifra_equivocada_sin_recargar(self, db):
        paq = _cargar(db, facturas=_tabla_dinamica({"HUS314460": SUMA_DEL_REPORTE}))
        resumen = svc.importar_cifras_oficiales(db, _lupa({"HUS314460": DEL_ADRES}), paquete_id=paq)
        assert resumen["facturas_con_cifra"] == 1
        assert resumen["cuadran"] == 1
        assert resumen["no_cuadran"] == []
        assert _tarjeta(db, paq)["aviso_descuadre"] == ""

    def test_la_respuesta_para_el_adres_no_cambia(self, db):
        """El texto que se radica sale de lo aceptado, no del glosado."""
        paq = _cargar(db)
        antes = svc.texto_respuesta_factura(db, "HUS314460", paquete_id=paq)
        svc.importar_cifras_oficiales(db, _lupa({"HUS314460": DEL_ADRES}), paquete_id=paq)
        assert svc.texto_respuesta_factura(db, "HUS314460", paquete_id=paq) == antes


# ─── La cifra oficial en un paquete ya cargado ──────────────────────────────

OTRA = [("HUS999001", (PRO, "39145", "Consulta de urgencias", 1, 81400, 0, 0, 81400, "3202"))]


class TestCifraOficialSinRecargar:
    def test_las_que_no_vienen_en_el_archivo_conservan_su_cifra(self, db):
        """El detalle de pagos no trae las glosadas completas: el ADRES no les pagó nada."""
        paq = _cargar(
            db,
            extra=OTRA,
            facturas=_tabla_dinamica({"HUS314460": SUMA_DEL_REPORTE, "HUS999001": 81400}),
        )
        resumen = svc.importar_cifras_oficiales(db, _lupa({"HUS314460": DEL_ADRES}), paquete_id=paq)
        assert resumen["facturas_sin_cifra"] == ["HUS999001"]
        assert _tarjeta(db, paq, "HUS999001")["valor_glosado_oficial"] == 81400

    def test_la_plata_del_paquete_es_la_del_adres_y_si_no_la_del_detalle(self, db):
        paq = _cargar(db, extra=OTRA)
        resumen = svc.importar_cifras_oficiales(db, _lupa({"HUS314460": DEL_ADRES}), paquete_id=paq)
        assert resumen["valor_glosado"] == DEL_ADRES + 81400

    def test_el_archivo_de_otro_paquete_no_cambia_nada(self, db):
        paq = _cargar(db)
        with pytest.raises(ValueError, match="Ninguna factura"):
            svc.importar_cifras_oficiales(db, _lupa({"HUS000001": 5}), paquete_id=paq)
        assert _tarjeta(db, paq)["valor_glosado_oficial"] is None

    def test_un_archivo_sin_columnas_de_factura_y_glosado_dice_cual_usar(self, db):
        paq = _cargar(db)
        wb = openpyxl.Workbook()
        wb.active.append(["Nada", "que", "ver"])
        with pytest.raises(ValueError, match="Lupa al giro"):
            svc.importar_cifras_oficiales(db, _bytes(wb), paquete_id=paq)

    def test_paquete_que_no_existe(self, db):
        with pytest.raises(LookupError):
            svc.importar_cifras_oficiales(db, _lupa({"HUS314460": DEL_ADRES}), paquete_id=999)


# ─── Lo que ya estaba cargado ───────────────────────────────────────────────


def _con_la_marca_vieja(db, paquete_id):
    """Deja la base como la tienen los paquetes cargados antes del arreglo."""
    from glosas_adres_por_factura import marcar_conteo
    from preauditar_glosas_adres import FilaMacro

    glosas = (
        db.query(GlosaAdresRecord)
        .filter(GlosaAdresRecord.paquete_id == paquete_id)
        .order_by(GlosaAdresRecord.id)
        .all()
    )
    filas = [
        FilaMacro(
            consecutivo=g.consecutivo or "",
            tipo_elemento=g.tipo_elemento or "",
            codigo=g.codigo or "",
            descripcion=g.descripcion or "",
            cant_reclamada=g.cant_reclamada or 0,
            valor_reclamado=g.valor_reclamado or 0,
            cant_aprobada=g.cant_aprobada or 0,
            valor_aprobado=g.valor_aprobado or 0,
            valor_glosado=g.valor_glosado or 0,
            descripcion_glosa=g.causal_texto or "",
        )
        for g in glosas
    ]
    for g, marca in zip(glosas, marcar_conteo(filas), strict=True):
        g.cuenta_valor = marca
    db.commit()


def _cerrar(db, paquete_id):
    ficha = db.query(FacturaAdresRecord).filter(FacturaAdresRecord.paquete_id == paquete_id).one()
    ficha.estado = "CERRADA"
    db.commit()


class TestLoQueYaEstabaCargado:
    def test_se_arregla_sin_recargar_el_paquete(self, db):
        paq = _cargar(db)
        _con_la_marca_vieja(db, paq)
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == LO_QUE_DECIA
        assert svc.recalcular_conteo(db) > 0
        db.commit()
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == 1126808

    def test_la_segunda_vez_no_cambia_nada(self, db):
        paq = _cargar(db)
        _con_la_marca_vieja(db, paq)
        svc.recalcular_conteo(db)
        db.commit()
        assert svc.recalcular_conteo(db) == 0

    def test_una_factura_cerrada_no_se_toca(self, db):
        """Se respondió y se radicó con esa cifra (15-09-2026)."""
        paq = _cargar(db)
        _con_la_marca_vieja(db, paq)
        _cerrar(db, paq)
        assert svc.recalcular_conteo(db) == 0
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == LO_QUE_DECIA

    def test_al_reabrirla_se_cuenta_con_la_regla_de_hoy(self, db):
        paq = _cargar(db)
        _con_la_marca_vieja(db, paq)
        _cerrar(db, paq)
        svc.cambiar_estado_factura(
            db, "HUS314460", estado="EN PROCESO", paquete_id=paq, usuario="g"
        )
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == 1126808

    def test_recargar_una_cerrada_conserva_la_regla_vieja(self, db):
        paq = _cargar(db)
        _cerrar(db, paq)
        paq = _cargar(db)
        assert _tarjeta(db, paq)["estado"] == "CERRADA"
        assert _tarjeta(db, paq)["resumen"]["valor_glosado_adres"] == LO_QUE_DECIA

    def test_el_motor_lo_arregla_al_arrancar(self):
        """Los paquetes que ya están en la base se ponen al día solos."""
        from tests.codigo_del_arranque import codigo_del_arranque

        main = codigo_del_arranque()
        assert "recalcular_conteo(db)" in main


# ─── La ruta y la pantalla ──────────────────────────────────────────────────


@pytest.fixture
def client(db):
    from app.api.deps import get_coordinador_o_admin, get_usuario_actual
    from app.main import app

    coordinador = UsuarioRecord(
        id=1, email="coordinador@hus.gov.co", rol=ROL_COORDINADOR, activo=1, nombre="Coord"
    )
    app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
    app.dependency_overrides[get_usuario_actual] = lambda: coordinador
    app.dependency_overrides[get_coordinador_o_admin] = lambda: coordinador
    yield TestClient(app)
    app.dependency_overrides.clear()


class TestLaRuta:
    def _subir(self, client, paquete_id, contenido, nombre="Reporte_DetalleReclamaciones.xlsx"):
        return client.post(
            "/glosas-adres/importar-cifra-oficial",
            data={"paquete_id": str(paquete_id)},
            files={"archivo": (nombre, contenido)},
        )

    def test_sube_la_cifra_y_dice_cuantas_cuadran(self, client, db):
        paq = _cargar(db)
        r = self._subir(client, paq, _lupa({"HUS314460": DEL_ADRES}))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        assert d["facturas_con_cifra"] == 1
        assert d["cuadran"] == 1
        d = client.get("/glosas-adres/factura/HUS314460", params={"paquete_id": paq}).json()
        assert d["resumen"]["valor_glosado_adres"] == DEL_ADRES

    def test_paquete_que_no_existe_da_404(self, client):
        assert self._subir(client, 999, _lupa({"HUS314460": DEL_ADRES})).status_code == 404

    def test_archivo_vacio_da_400(self, client, db):
        assert self._subir(client, _cargar(db), b"").status_code == 400

    def test_lo_que_no_es_excel_da_400_y_no_500(self, client, db):
        r = self._subir(client, _cargar(db), b"esto no es un excel", "cifra.xlsx")
        assert r.status_code == 400

    def test_el_archivo_de_otro_paquete_da_400(self, client, db):
        r = self._subir(client, _cargar(db), _lupa({"HUS000001": 5}))
        assert r.status_code == 400
        assert "Ninguna factura" in r.json()["detail"]


class TestLaPagina:
    @pytest.fixture(scope="class")
    def html(self) -> str:
        return (RAIZ / "static" / "index.html").read_text(encoding="utf-8")

    def test_el_boton_sube_el_archivo_a_la_ruta(self, html):
        assert 'id="ga-btn-cifra-oficial"' in html
        assert 'id="ga-file-cifra-oficial"' in html
        assert "/glosas-adres/importar-cifra-oficial" in html

    def test_la_tarjeta_y_la_lista_muestran_los_centavos(self, html):
        """fmtCOP redondea: $1.126.808,50 salía $ 1.126.809."""
        assert "_paPesos(gaValorGlosadoAdres(r))" in html
        assert "_paPesos(f.valor_glosado)" in html
        assert "_paPesos(f.valor_glosado_oficial)" in html

    def test_el_cargue_dice_cual_es_la_cifra_del_adres(self, html):
        i = html.index('id="ga-modal-cargue"')
        cargue = html[i : html.index("</div>\n    </div>", i)]
        assert "Reportes Lupa al giro" in cargue
        assert "tabla dinámica" in cargue
