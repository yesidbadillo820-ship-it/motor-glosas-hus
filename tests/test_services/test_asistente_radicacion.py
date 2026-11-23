"""«Radicación y plazos» como asistente: de la cifra a las facturas (17-11-2026).

Yesid, 17-11-2026 (RF-16): «El sistema informa lo que está mal, pero no ayuda
suficientemente a solucionarlo… puede indicar que existen miles de facturas con
soportes mal nombrados, pero el gestor no encuentra fácilmente cuáles son esas
facturas, qué documentos están mal, dónde están ubicados ni qué debe hacer para
corregirlos». Y su ejemplo: en vez de «6.129 facturas sin RIPS», «Hay 6.129
facturas que todavía no tienen su RIPS disponible en la ubicación revisada»,
con «consultar facturas afectadas», «ver dónde se buscaron» y «descargar
listado».

Aquí se prueba el camino de la cifra a la lista: lo que se guarda del informe,
los hallazgos dichos en una frase, las facturas de cada uno con sus filtros y
el Excel. El detalle de una factura, documento por documento, va en
`test_asistente_radicacion_detalle.py`.

Un servidor de carpetas inventado (Y: y net22), con la forma de las rutas
reales y números de factura que no existen. Nada toca el servidor de verdad.
"""

from __future__ import annotations

import json
import sqlite3
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.db import Base, RadicacionCuentaRecord
from app.services import asistente_radicacion as asi
from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf
from app.services.soportes_autodiscovery_service import SoportesIndexer
from tests.test_services.test_net22_facturas import _armar, factura_xml

NOV = "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
COMP = f"{NOV}/1. COMPARTIDA/NUEVA EPS/ENV-240001"
HOY = datetime(2026, 11, 4).date()
NIT_NUEVA_EPS = "900156264"
NIT_COOSALUD = "900226715"
NUEVA_EPS = "NUEVA EMPRESA PROMOTORA DE SALUD S.A."


def poner(raiz: Path, rel: str, contenido: str | bytes = "x") -> Path:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, bytes):
        p.write_bytes(contenido)
    else:
        p.write_text(contenido, encoding="utf-8")
    return p


def completa(raiz: Path, carpeta: str, n: str, rips_de: str = "", sin: tuple = ()) -> None:
    """Una factura con lo que la norma exige siempre, y cada archivo diciendo
    por dentro de qué factura es. `rips_de`: el RIPS es de OTRA factura."""
    archivos = {
        "hev": (f"HEV_900006037_HUS{n}.pdf", f"historia de la {n}"),
        "xml": (
            f"HUS{n}.xml",
            factura_xml(f"HUS{n}", "2026-10-30", NIT_NUEVA_EPS, "X", "100000.00"),
        ),
        "rips": (f"HUS{n}.json", json.dumps({"numFactura": f"HUS{rips_de or n}", "usuarios": []})),
        "cuv": (f"HUS{n}_CUV.json", json.dumps({"ResultState": True, "NumFactura": f"HUS{n}"})),
    }
    for clave, (nombre, contenido) in archivos.items():
        if clave not in sin:
            poner(raiz, f"{carpeta}/{nombre}", contenido)


def armar_servidor(base: Path) -> dict:
    """Y:, net22 y el DGH inventados. Devuelve lo que necesitan las pruebas."""
    raiz = base / "radicacion_2026"
    # LISTA: completa y a tiempo.
    completa(raiz, f"{COMP}/HUS910001", "910001")
    # Pasó los 22 días. Además: el RIPS es de otra factura, dos soportes mal
    # nombrados que son copia de dos bien nombrados, y un PDF con solo el número.
    completa(raiz, f"{COMP}/HUS910002", "910002", rips_de="910009")
    poner(raiz, f"{COMP}/HUS910002/EPI_900006037_HUS910002.pdf", "epicrisis de la 910002")
    poner(raiz, f"{COMP}/HUS910002/EPICRISIS HUS910002.pdf", "epicrisis de la 910002")
    poner(raiz, f"{COMP}/HUS910002/ORDEN MEDICA HUS910002.pdf", "la orden")
    poner(raiz, f"{COMP}/HUS910002/HUS910002.pdf", "no se sabe")
    # A tiempo, pero sin el CUV.
    completa(raiz, f"{COMP}/HUS910003", "910003", sin=("cuv",))
    # Completa, y ni el DGH ni net22 dicen de qué fecha es.
    completa(raiz, f"{NOV}/1. COMPARTIDA/COOSALUD/ENV-240002/HUS910004", "910004")
    # El comprimido no se puede abrir: no se sabe si adentro están el RIPS y el CUV.
    completa(raiz, f"{COMP}/HUS910012", "910012", sin=("rips", "cuv"))
    poner(raiz, f"{COMP}/HUS910012/HUS910012.zip", b"esto no es un zip")
    # En su carpeta hay un archivo con el número mal escrito y uno de otra factura.
    completa(raiz, f"{COMP}/HUS910013", "910013")
    poner(raiz, f"{COMP}/HUS910013/CRC_900006037_HUS91013.pdf", "el recibido")
    poner(raiz, f"{COMP}/HUS910013/OPF_900006037_HUS910003.pdf", "la orden de otra")
    # El RIPS y el CUV van dentro del comprimido.
    completa(raiz, f"{COMP}/HUS910014", "910014", sin=("rips", "cuv"))
    (raiz / COMP / "HUS910014").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(raiz / COMP / "HUS910014" / "HUS910014.zip", "w") as z:
        z.writestr("HUS910014.json", json.dumps({"numFactura": "HUS910014"}))
        z.writestr("HUS910014_CUV.json", "{}")
    # Radicada tarde, y la evidencia del envío no dice qué es.
    sanitas = f"{NOV}/SANITAS/VANESSA"
    completa(raiz, f"{sanitas}/ENV-240003-OK/HUS910005", "910005")
    poner(raiz, f"{sanitas}/ENV-240003-OK/238762653.pdf", "raro")
    # Radicada sin evidencia y sin el CUV en Y:.
    completa(raiz, f"{sanitas}/ENV-240005-OK/HUS910007", "910007", sin=("cuv",))
    # Radicada con su certificado. Está en dos carpetas: la de Facturación y la
    # de la entidad (la copia que queda al radicar).
    axa = f"{NOV}/AXA COLPATRIA/KARIN/ENV-240006-OK"
    completa(raiz, f"{axa}/HUS910008", "910008")
    poner(raiz, f"{axa}/Certificado_03112026_10_20.pdf", "certificado")
    completa(raiz, f"{NOV}/1. COMPARTIDA/AXA COLPATRIA/ENV-240006/HUS910008", "910008")
    poner(raiz, "Con inconvenientes/NUEVA EPS/HUS910006/HUS910006.pdf")
    poner(raiz, "Radicacion Digital - Carpeta 2/12. MALLAS SSS/HUS142500/HUS142500.pdf")

    net22 = base / "net22"
    for numero, fecha, nit, rips in (
        ("HUS910001", "2026-10-30", NIT_NUEVA_EPS, True),
        ("HUS910005", "2026-08-01", "800251440", False),  # radicada, y en net22 no hay RIPS
        ("HUS910009", "2026-09-15", NIT_COOSALUD, False),  # no llegó a Y:, vieja y sin RIPS
        ("HUS910011", "2026-10-30", NIT_NUEVA_EPS, True),  # no llegó a Y:, a tiempo
        ("HUS910010", "2026-10-02", NIT_NUEVA_EPS, True),  # radicada en el DGH, sin Y:
    ):
        _armar(net22, "202611", numero, rips=rips, xml=factura_xml(numero, fecha, nit, "X", "1000"))

    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    db = sessionmaker(bind=motor)()

    def dgh(numero, f_factura, f_recibido=None, entidad="NUEVA EPS", envio="240001", valor=100000):
        return RadicacionCuentaRecord(
            factura=f"HUS0000{numero}",
            envio=envio,
            valor=float(valor),
            f_factura=f_factura,
            f_recibido=f_recibido,
            entidad=entidad,
        )

    db.add_all(
        [
            dgh("910001", datetime(2026, 10, 30)),
            dgh("910002", datetime(2026, 9, 1), valor=200000),
            dgh("910003", datetime(2026, 10, 28), valor=300000),
            dgh("910012", datetime(2026, 10, 29)),
            dgh("910013", datetime(2026, 10, 29)),
            dgh("910014", datetime(2026, 10, 29)),
            dgh("910005", datetime(2026, 8, 1), datetime(2026, 10, 20), "SANITAS", "240003"),
            dgh("910007", datetime(2026, 10, 30), datetime(2026, 11, 3), "SANITAS", "240005"),
            dgh("910008", datetime(2026, 10, 30), datetime(2026, 11, 3), "AXA COLPATRIA", "240006"),
            dgh("910010", datetime(2026, 10, 2), datetime(2026, 10, 15)),
        ]
    )
    db.commit()
    indice = SoportesIndexer(raiz=str(raiz))
    indice.rebuild()
    datos = inf.armar_informe(
        db,
        list(indice.todas_las_entradas()),
        str(raiz),
        indice.stats(),
        True,
        hoy=HOY,
        raiz_net22=str(net22),
        cache_net22=base / "cache_net22.json",
    )
    destino = base / "informes" / asi.ARCHIVO
    guardadas = asi.guardar(datos, destino)
    return {
        "raiz": raiz,
        "net22": net22,
        "db": db,
        "indice": indice,
        "datos": datos,
        "destino": destino,
        "guardadas": guardadas,
    }


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("asistente"))
    yield s
    s["db"].close()


def _hallazgo(servidor, codigo: str) -> dict:
    for g in asi.hallazgos(servidor["destino"])["grupos"]:
        for h in g["hallazgos"]:
            if h["codigo"] == codigo:
                return h | {"grupo": g["grupo"]}
    raise AssertionError(f"No salió el hallazgo {codigo}")


def _numeros(servidor, codigo: str, **filtros) -> list[str]:
    r = asi.facturas(codigo, asi.Filtros(**filtros), tam=200, origen=servidor["destino"])
    return sorted(f["factura"] for f in r["filas"])


class TestLoQueSeGuarda:
    def test_cada_factura_una_vez(self, servidor):
        """Las de Y: (en carpeta de mes o no) y las de net22 que no han llegado."""
        with sqlite3.connect(servidor["destino"]) as con:
            claves = [c for (c,) in con.execute("SELECT clave FROM factura ORDER BY orden")]
        assert len(claves) == len(set(claves)) == servidor["guardadas"] == 15
        assert {"910001", "910009", "910010", "910011", "142500", "910006"} <= set(claves)

    def test_sin_informe_dice_que_no_hay(self, tmp_path):
        nada = tmp_path / "no_existe.sqlite"
        assert asi.hallazgos(nada)["hay"] is False
        assert asi.hallazgos(nada)["avisos"] == []
        r = asi.facturas(asi.LISTA, origen=nada)
        assert (r["hay"], r["total"], r["filas"]) == (False, 0, [])
        with pytest.raises(ValueError, match="actualice el informe"):
            asi.excel(asi.LISTA, origen=nada)

    def test_una_base_de_otra_version_no_se_lee(self, servidor, tmp_path, monkeypatch):
        """Si cambian las tablas, la base vieja no se lee a medias: se pide
        actualizar el informe."""
        copia = tmp_path / asi.ARCHIVO
        copia.write_bytes(servidor["destino"].read_bytes())
        assert asi.hallazgos(copia)["hay"] is True
        monkeypatch.setattr(asi, "VERSION", "99")
        assert asi.hallazgos(copia)["hay"] is False

    def test_un_archivo_danado_no_tumba_la_pantalla(self, tmp_path):
        malo = tmp_path / asi.ARCHIVO
        malo.write_bytes(b"esto no es una base")
        assert asi.hallazgos(malo)["hay"] is False

    def test_si_la_nueva_falla_queda_la_anterior_entera(self, servidor, tmp_path, monkeypatch):
        """Todo va en una transacción: un guardado que se corta a la mitad (ya
        borró las tablas viejas) no deja la pantalla con media base."""
        copia = tmp_path / asi.ARCHIVO
        copia.write_bytes(servidor["destino"].read_bytes())
        antes = asi.hallazgos(copia)
        monkeypatch.setattr(asi, "_ESQUEMA", asi._ESQUEMA + ("CREATE TABLA rota (x)",))
        with pytest.raises(sqlite3.OperationalError):
            asi.guardar(servidor["datos"], copia)
        despues = asi.hallazgos(copia)
        assert despues["grupos"] == antes["grupos"]
        assert despues["facturas_del_informe"] == antes["facturas_del_informe"]

    def test_guardar_dos_veces_no_duplica(self, servidor, tmp_path):
        copia = tmp_path / asi.ARCHIVO
        assert asi.guardar(servidor["datos"], copia) == asi.guardar(servidor["datos"], copia) == 15
        assert asi.hallazgos(copia)["facturas_del_informe"] == 15


class TestLosHallazgos:
    def test_cada_pendiente_cae_en_uno_solo(self, servidor):
        """Las que están en la carpeta de Facturación sin radicar se reparten sin
        repetirse: lista, le falta algo, pasó el plazo o no se sabe la fecha."""
        pendientes = {
            x["factura"]
            for x in servidor["datos"]["facturas"]
            if x["estado_radicacion"] == inf.ESTADO_PENDIENTE
        }
        grupos = {
            c: set(_numeros(servidor, c))
            for c in (
                asi.LISTA,
                asi.PENDIENTE_INCOMPLETA,
                asi.PENDIENTE_VENCIDA,
                asi.PENDIENTE_SIN_FECHA,
            )
        }
        assert grupos[asi.LISTA] == {"HUS910001", "HUS910014"}
        # A la 910013 no le falta nada, pero un soporte suyo tiene el número mal.
        assert grupos[asi.PENDIENTE_INCOMPLETA] == {"HUS910003", "HUS910012", "HUS910013"}
        assert grupos[asi.PENDIENTE_VENCIDA] == {"HUS910002"}
        assert grupos[asi.PENDIENTE_SIN_FECHA] == {"HUS910004"}
        todas = [n for g in grupos.values() for n in g]
        assert len(todas) == len(set(todas)) and set(todas) == pendientes

    def test_las_listas_son_las_mismas_del_paso_1(self, servidor):
        """Una sola regla de LISTA: la de «Radicar facturas nuevas»."""
        del_paso_1 = {
            f["factura"] for f in rf.filas_por_radicar(servidor["datos"]) if f["estado"] == rf.LISTA
        }
        assert set(_numeros(servidor, asi.LISTA)) == del_paso_1

    def test_salen_en_orden_y_solo_los_que_tienen_facturas(self, servidor):
        grupos = asi.hallazgos(servidor["destino"])["grupos"]
        assert [g["grupo"] for g in grupos] == ["hacer", "decidir", "revisar", "esperar", "saber"]
        assert grupos[0]["titulo"] == "Se puede resolver ya"
        assert all(h["facturas"] > 0 for g in grupos for h in g["hallazgos"])

    def test_la_frase_dice_cuantas_son(self, servidor):
        assert _hallazgo(servidor, asi.LISTA)["frase"] == "Hay 2 facturas listas para radicar"
        # En singular no dice «1 facturas».
        assert _hallazgo(servidor, asi.PENDIENTE_VENCIDA)["frase"] == (
            "Hay 1 factura sin radicar que ya pasó los 22 días hábiles"
        )

    def test_los_miles_van_con_punto(self):
        assert asi._frase(asi.SIN_LLEGAR, 13812).startswith("Hay 13.812 facturas expedidas")

    @pytest.mark.parametrize("codigo", list(asi.CATALOGO))
    def test_cada_uno_explica_que_pasa_que_hacer_y_donde_se_busco(self, codigo):
        h = asi.CATALOGO[codigo]
        assert h.grupo in dict(asi.GRUPOS)
        for texto in (h.corto, h.una, h.que_pasa, h.que_hacer, h.donde):
            assert len(texto.strip()) > 10
        assert "{n}" in h.varias and "{n}" not in h.una

    def test_lo_que_falta_en_net22_se_parte_por_documento(self, servidor):
        """El ejemplo de Yesid: de «facturas sin RIPS» a cuáles son."""
        h = _hallazgo(servidor, asi.FALTA_EN_NET22)
        assert h["grupo"] == "esperar"
        assert {"que": "El RIPS", "facturas": 2} in h["desglose"]
        assert _numeros(servidor, asi.FALTA_EN_NET22, que="El RIPS") == ["HUS910005", "HUS910009"]
        assert "ubicación revisada" in h["que_pasa"]
        assert "net22" in h["donde_se_busco"]

    def test_la_cuenta_de_net22_es_la_misma_de_las_cifras(self, servidor):
        pantalla = inf.para_la_pantalla(servidor["datos"])["recorrido"]["faltan_en_net22"]
        h = _hallazgo(servidor, asi.FALTA_EN_NET22)
        assert {d["que"].lower(): d["facturas"] for d in h["desglose"]} == {
            x["que"].lower(): x["facturas"] for x in pantalla
        }

    def test_las_que_no_han_llegado_se_separan_por_el_plazo(self, servidor):
        h = _hallazgo(servidor, asi.SIN_LLEGAR)
        assert h["facturas"] == 2  # la radicada en el DGH sin carpeta no cuenta
        assert _numeros(servidor, asi.SIN_LLEGAR, que=asi.A_TIEMPO) == ["HUS910011"]
        assert _numeros(servidor, asi.SIN_LLEGAR, que=asi.YA_PASARON) == ["HUS910009"]

    def test_la_evidencia_del_envio(self, servidor):
        assert _numeros(servidor, asi.POR_ACLARAR) == ["HUS910005"]
        assert _numeros(servidor, asi.SIN_EVIDENCIA) == ["HUS910007"]
        con_evidencia = {"HUS910008"}
        for codigo in (asi.POR_ACLARAR, asi.SIN_EVIDENCIA, asi.SOLO_ERROR):
            assert not con_evidencia & set(_numeros(servidor, codigo))

    def test_lo_radicado_que_sirve_saber(self, servidor):
        assert _numeros(servidor, asi.RADICADA_TARDE) == ["HUS910005"]
        assert _numeros(servidor, asi.RADICADA_SIN_OBLIGATORIOS) == ["HUS910007"]
        assert _hallazgo(servidor, asi.RADICADA_SIN_OBLIGATORIOS)["desglose"] == [
            {"que": "Falta: CUV", "facturas": 1}
        ]

    def test_las_de_carpetas_internas_dicen_cual(self, servidor):
        h = _hallazgo(servidor, asi.FUERA_DE_CARPETAS)
        # Con su primera subcarpeta, que ya no sale como entidad.
        assert h["desglose"] == [
            {"que": "Radicacion Digital - Carpeta 2\\12. MALLAS SSS", "facturas": 1}
        ]
        (fila,) = asi.facturas(asi.FUERA_DE_CARPETAS, origen=servidor["destino"])["filas"]
        assert fila["entidad"] == "(sin entidad)"
        assert _numeros(servidor, asi.CON_INCONVENIENTES) == ["HUS910006"]

    def test_los_mal_nombrados_se_parten_por_el_motivo(self, servidor):
        h = _hallazgo(servidor, asi.MAL_NOMBRADOS)
        assert h["grupo"] == "revisar"
        motivos = {d["que"]: d["facturas"] for d in h["desglose"]}
        assert motivos["Sin abreviatura del Anexo 2"] == 1
        # El CRC con el número mal escrito y la orden guardada en la carpeta de otra.
        assert motivos["Número de otra factura"] == 2

    def test_el_valor_es_el_de_las_facturas_del_hallazgo(self, servidor):
        assert _hallazgo(servidor, asi.PENDIENTE_VENCIDA)["valor"] == 200000
        # Sin el valor del DGH se toma el del XML de net22.
        assert _hallazgo(servidor, asi.SIN_LLEGAR)["valor"] == 2000

    def test_dice_de_cuando_es_y_que_no_se_miro(self, servidor, tmp_path):
        h = asi.hallazgos(servidor["destino"])
        assert h["hay"] is True and h["informe_dias"] == 0 and h["avisos"] == []
        assert h["generado_en"] and h["indice_construido"]
        # Un informe armado sin abrir las carpetas ni leer net22 lo dice.
        sin = dict(servidor["datos"])
        sin["resumen"] = servidor["datos"]["resumen"] | {
            "revisar_carpetas": False,
            "net22": {"leida": False, "motivo": "No se pidió."},
        }
        otra = tmp_path / asi.ARCHIVO
        asi.guardar(sin, otra)
        avisos = " ".join(asi.hallazgos(otra)["avisos"])
        assert "sin abrir las carpetas" in avisos and "net22" in avisos and "No se pidió." in avisos


class TestLasFacturasDeUnHallazgo:
    def test_un_hallazgo_que_no_existe_se_rechaza(self, servidor):
        with pytest.raises(ValueError):
            asi.facturas("INVENTADO", origen=servidor["destino"])

    def test_cada_fila_dice_lo_que_tiene(self, servidor):
        r = asi.facturas(asi.PENDIENTE_VENCIDA, origen=servidor["destino"])
        (fila,) = r["filas"]
        assert fila["factura"] == "HUS910002" and fila["entidad"] == NUEVA_EPS
        assert fila["estado_texto"] == "Por radicar (en la carpeta de Facturación)"
        assert fila["mes_texto"] == "NOVIEMBRE 2026" and fila["dias"] > 22
        # Lo que dijo el informe, escrito en frase (no en mayúsculas sostenidas).
        assert fila["que_tiene"].startswith("Pasaron ") and "DE56" in fila["que_tiene"]
        assert fila["que_tiene"].endswith("2 soportes con el nombre mal")
        assert (r["total"], r["todas"], r["valor"]) == (1, 1, 200000)
        assert r["frase"].startswith("Hay 1 factura sin radicar")
        assert r["que_hacer"] and r["donde_se_busco"]

    def test_la_fila_de_una_radicada_dice_el_archivo_dudoso(self, servidor):
        (fila,) = asi.facturas(asi.POR_ACLARAR, origen=servidor["destino"])["filas"]
        assert "por aclarar (238762653.pdf)" in fila["que_tiene"]
        assert fila["quien"] == "VANESSA" and fila["envio"] == "240003"

    def test_un_solo_nombre_por_entidad_como_en_el_paso_1(self, servidor):
        del_paso_1 = {f["factura"]: f["entidad"] for f in rf.filas_por_radicar(servidor["datos"])}
        r = asi.facturas(asi.LISTA, origen=servidor["destino"])
        assert {f["factura"]: f["entidad"] for f in r["filas"]} == {
            n: del_paso_1[n] for n in ("HUS910001", "HUS910014")
        }
        assert set(del_paso_1.values()) >= {NUEVA_EPS}

    def test_filtra_por_entidad_mes_estado_y_quien(self, servidor):
        todas = _numeros(servidor, asi.FALTA_EN_NET22)
        assert todas == ["HUS910005", "HUS910009"]
        assert _numeros(servidor, asi.FALTA_EN_NET22, estado=inf.ESTADO_RADICADA) == ["HUS910005"]
        assert _numeros(servidor, asi.FALTA_EN_NET22, estado=inf.ESTADO_SIN_LLEGAR) == ["HUS910009"]
        assert _numeros(servidor, asi.FALTA_EN_NET22, quien="VANESSA") == ["HUS910005"]
        assert _numeros(servidor, asi.FALTA_EN_NET22, mes="2026-09") == ["HUS910009"]
        assert _numeros(servidor, asi.FALTA_EN_NET22, mes="2026-01") == []
        coosalud = "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."
        assert _numeros(servidor, asi.FALTA_EN_NET22, entidad=coosalud) == ["HUS910009"]

    def test_lo_que_se_puede_escoger_trae_sus_cuentas(self, servidor):
        r = asi.facturas(asi.FALTA_EN_NET22, origen=servidor["destino"])
        assert {e["texto"]: e["facturas"] for e in r["estados"]} == {
            "Radicada": 1,
            "Expedida, sin carpeta en Y:": 1,
        }
        assert [m["clave"] for m in r["meses"]] == ["2026-11", "2026-09"]  # el más nuevo primero
        assert r["quienes"] == [{"nombre": "VANESSA", "facturas": 1}]
        assert len(r["entidades"]) == 2 and r["mas_entidades"] == 0

    def test_las_cuentas_son_las_de_lo_ya_escogido(self, servidor):
        """Con un estado puesto, los meses cuentan solo las de ese estado."""
        r = asi.facturas(
            asi.FALTA_EN_NET22,
            asi.Filtros(estado=inf.ESTADO_SIN_LLEGAR),
            origen=servidor["destino"],
        )
        assert [(m["clave"], m["facturas"]) for m in r["meses"]] == [("2026-09", 1)]
        # Y el estado sigue ofreciendo los dos, para poder cambiarlo.
        assert len(r["estados"]) == 2
        assert (r["total"], r["todas"]) == (1, 2)

    @pytest.mark.parametrize(
        "texto", ["910013", "HUS910013", "HUS0000910013", " hus 910013 ", "10013"]
    )
    def test_busca_por_el_numero_como_se_escriba(self, servidor, texto):
        assert _numeros(servidor, asi.PENDIENTE_INCOMPLETA, buscar=texto) == ["HUS910013"]

    def test_busca_por_el_nombre_de_la_entidad(self, servidor):
        assert _numeros(servidor, asi.SIN_EVIDENCIA, buscar="sanit") == ["HUS910007"]
        assert _numeros(servidor, asi.SIN_EVIDENCIA, buscar="coosalud") == []
        # Con tilde o sin ella.
        assert _numeros(servidor, asi.LISTA, buscar="promotóra") == ["HUS910001", "HUS910014"]

    def test_va_por_paginas_sin_repetir_ni_saltar(self, servidor):
        vistas = []
        codigo = asi.PENDIENTE_INCOMPLETA
        for pagina in (1, 2, 3):
            r = asi.facturas(codigo, pagina=pagina, tam=1, origen=servidor["destino"])
            assert (r["total"], r["pagina"], r["tam"]) == (3, pagina, 1)
            vistas += [f["factura"] for f in r["filas"]]
        assert sorted(vistas) == ["HUS910003", "HUS910012", "HUS910013"]
        assert asi.facturas(codigo, pagina=4, tam=1, origen=servidor["destino"])["filas"] == []

    def test_el_tamano_de_la_pagina_tiene_tope(self, servidor):
        r = asi.facturas(asi.LISTA, tam=100000, origen=servidor["destino"])
        assert r["tam"] == asi.TOPE_PAGINA

    def test_lo_mas_viejo_va_primero(self, servidor):
        r = asi.facturas(asi.SIN_LLEGAR, origen=servidor["destino"])
        assert [f["factura"] for f in r["filas"]] == ["HUS910009", "HUS910011"]
        assert r["filas"][0]["dias"] > r["filas"][1]["dias"]

    def test_muchas_entidades_no_llenan_la_lista_de_escoger(self, servidor, tmp_path, monkeypatch):
        """Los particulares salen con su nombre como entidad: son miles. Se
        ofrecen las que más facturas tienen y las demás se buscan por el nombre."""
        monkeypatch.setattr(asi, "TOPE_ENTIDADES", 1)
        r = asi.facturas(asi.FALTA_EN_NET22, origen=servidor["destino"])
        assert len(r["entidades"]) == 1 and r["mas_entidades"] == 1


class TestLoQueDiceElInformeEnFrase:
    """El veredicto del informe va en mayúsculas sostenidas; en una lista de 50
    renglones no se deja leer. Dice lo mismo, escrito como frase."""

    def test_conserva_las_siglas_y_lo_que_dice(self):
        v = inf.veredicto_antes_de_radicar(52, "XML de la factura, RIPS, CUV", 2)
        assert asi.en_frase(v) == (
            "Pasaron 52 días hábiles desde la factura: la entidad la puede devolver por DE56 "
            "(más de 22 días hábiles); Le falta: XML de la factura, RIPS, CUV; "
            "2 soportes con el nombre mal"
        )

    def test_sin_fecha_y_con_inconvenientes(self):
        v = asi.en_frase(inf.veredicto_antes_de_radicar(None, "", 1, True))
        assert v.startswith("Le falta un soporte médico (está en «Con inconvenientes»); ")
        assert "ni el DGH ni el XML de net22 la traen. Confirme que" in v
        assert v.endswith("1 soporte con el nombre mal")

    def test_lo_que_dice_net22(self):
        assert asi.en_frase(
            "FACTURACIÓN NO HA DEJADO SUS SOPORTES EN Y:; EN NET22 LE FALTA: el RIPS"
        ) == ("Facturación no ha dejado sus soportes en Y:; En net22 le falta: el RIPS")

    def test_vacio_y_lista(self):
        assert asi.en_frase("") == "" and asi.en_frase(None) == ""
        assert asi.en_frase(inf.LISTA_PARA_RADICAR) == "Lista para radicar"


class TestElExcel:
    def _hojas(self, servidor, codigo, **filtros):
        contenido, nombre = asi.excel(codigo, asi.Filtros(**filtros), origen=servidor["destino"])
        libro = load_workbook(BytesIO(contenido))
        return libro, nombre

    def test_trae_las_mismas_del_listado(self, servidor):
        libro, nombre = self._hojas(servidor, asi.LISTA)
        assert nombre.startswith("FACTURAS_LISTA_") and nombre.endswith(".xlsx")
        filas = list(libro["FACTURAS"].iter_rows(values_only=True))
        assert filas[0][:3] == ("N°", "Factura", "Entidad")
        assert sorted(f[1] for f in filas[1:]) == _numeros(servidor, asi.LISTA)
        assert filas[1][7] == datetime(2026, 10, 30)  # la fecha va como fecha, no como texto

    def test_se_explica_solo(self, servidor):
        libro, _ = self._hojas(servidor, asi.SIN_LLEGAR, que=asi.YA_PASARON)
        leame = " ".join(str(f[0]) for f in libro["LEAME"].iter_rows(values_only=True))
        assert "Hay 1 factura expedida que todavía no tiene carpeta en Y:" in leame
        assert "Dónde se buscó" in leame and "net22" in leame
        assert f"solo: {asi.YA_PASARON}" in leame
        assert "Nada de esto se envió a ninguna entidad" in leame
        assert [f[1] for f in list(libro["FACTURAS"].iter_rows(values_only=True))[1:]] == [
            "HUS910009"
        ]

    def test_los_mal_nombrados_traen_cada_documento_con_su_nombre_esperado(self, servidor):
        """«No quiero alertas genéricas que digan simplemente "soportes mal
        nombrados". Quiero identificar exactamente cuáles son»."""
        libro, _ = self._hojas(servidor, asi.MAL_NOMBRADOS)
        filas = list(libro["DOCUMENTOS"].iter_rows(values_only=True))
        assert filas[0][2] == "Archivo (como se llama hoy)"
        por_nombre = {f[2]: f for f in filas[1:]}
        epi = por_nombre["EPICRISIS HUS910002.pdf"]
        assert epi[0] == "HUS910002" and epi[4] == inf.ESTADO_NO_CUMPLE
        assert epi[6] == "EPI_900006037_HUS910002.pdf" and "Propuesta" in epi[7]
        assert "HUS910002" in epi[8]  # la carpeta
        crc = por_nombre["CRC_900006037_HUS91013.pdf"]
        assert crc[6] == "CRC_900006037_HUS910013.pdf" and "no es el de la carpeta" in crc[5]

    def test_un_listado_sin_documentos_no_trae_esa_hoja(self, servidor):
        libro, _ = self._hojas(servidor, asi.SIN_LLEGAR)
        assert libro.sheetnames == ["FACTURAS", "LEAME"]
