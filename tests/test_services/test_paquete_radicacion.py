"""«Preparar paquete de radicación» (17-11-2026, RF-17).

Yesid, 17-11-2026: «Cuando seleccione una factura o un grupo de facturas, debe
poder solicitar: Preparar paquete de radicación». Y tres condiciones: «No debe
marcar como completo un paquete que tenga documentos obligatorios pendientes»,
«Tampoco debe modificar ni eliminar los archivos originales» y «No inventes
estructuras documentales. Revisa primero los instructivos».

Un servidor de carpetas inventado (Y: y net22), con la forma de las rutas
reales, facturas que no existen y entidades que sí tienen instructivo. Nada
toca el servidor de verdad ni se envía a ninguna parte.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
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
from app.services import armar_paquete as ap
from app.services import asistente_radicacion as asi
from app.services import informe_radicacion_y as inf
from app.services import paquete_radicacion as pr
from app.services.radicacion_entidades import entidad_por_nit
from app.services.soportes_autodiscovery_service import SoportesIndexer
from tests.test_services.test_net22_facturas import _armar, factura_xml

NOV = "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
HOY = datetime(2026, 11, 4).date()
ASMET, MUTUAL, COMPENSAR, SUMI = "900935126", "806008394", "860066942", "900033371"
E_ASMET = "ASMET SALUD EPS S.A.S"
E_COMPENSAR = "CAJA DE COMPENSACION FAMILIAR COMPENSAR"


def poner(raiz: Path, rel: str, contenido: str | bytes = "x") -> Path:
    p = raiz / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, bytes):
        p.write_bytes(contenido)
    else:
        p.write_text(contenido, encoding="utf-8")
    return p


def carpeta_de(entidad: str, envio: str, n: str) -> str:
    return f"{NOV}/1. COMPARTIDA/{entidad}/ENV-{envio}/HUS{n}"


def zip_de_la_factura(raiz: Path, carpeta: str, n: str, sin: tuple = ()) -> None:
    """El ZIP que deja Facturación: la factura en PDF, el XML, el RIPS y el CUV."""
    (raiz / carpeta).mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(raiz / carpeta / f"HUS{n}.zip", "w") as z:
        z.writestr(f"HUS{n}.pdf", f"la factura {n}")
        z.writestr(
            f"ad0900006037000{n}.xml",
            factura_xml(f"HUS{n}", "2026-10-30", "1", "X", "100000.00"),
        )
        if "rips" not in sin:
            z.writestr(f"RIPS_HUS{n}.json", json.dumps({"numFactura": f"HUS{n}", "usuarios": []}))
        if "cuv" not in sin:
            z.writestr(
                f"RIPS_CUV_HUS{n}.json", json.dumps({"ResultState": True, "NumFactura": f"HUS{n}"})
            )


def armar_servidor(base: Path) -> dict:
    """Y:, net22 y el DGH inventados. Devuelve lo que necesitan las pruebas."""
    raiz = base / "radicacion_2026"
    # ASMET SALUD, completa. Un soporte con la extensión en mayúscula y otro
    # con un espacio en el nombre (la abreviatura ya la trae).
    c = carpeta_de("ASMET SALUD", "250001", "920001")
    zip_de_la_factura(raiz, c, "920001")
    poner(raiz, f"{c}/HEV_900006037_HUS920001.PDF", "historia de la 920001")
    poner(raiz, f"{c}/EPI_900006037_ HUS920001.pdf", "epicrisis de la 920001")
    # MUTUAL SER, completa: el PDF de la factura se llama FVS.
    c = carpeta_de("MUTUAL SER", "250002", "920002")
    zip_de_la_factura(raiz, c, "920002")
    poner(raiz, f"{c}/HEV_900006037_HUS920002.pdf", "historia de la 920002")
    # COMPENSAR: le falta el CUV.
    c = carpeta_de("COMPENSAR", "250003", "920003")
    zip_de_la_factura(raiz, c, "920003", sin=("cuv",))
    poner(raiz, f"{c}/HEV_900006037_HUS920003.pdf", "historia de la 920003")
    # Sin instructivo, completa.
    c = carpeta_de("NUEVA EPS", "250004", "920004")
    zip_de_la_factura(raiz, c, "920004")
    poner(raiz, f"{c}/HEV_900006037_HUS920004.pdf", "historia de la 920004")
    # ASMET SALUD: un repetido, un archivo con el número de otra factura y un
    # RIPS suelto que por dentro es de otra.
    c = carpeta_de("ASMET SALUD", "250001", "920005")
    zip_de_la_factura(raiz, c, "920005", sin=("rips",))
    poner(raiz, f"{c}/HEV_900006037_HUS920005.pdf", "historia de la 920005")
    poner(raiz, f"{c}/Copia de HEV HUS920005.pdf", "historia de la 920005")
    poner(raiz, f"{c}/OPF_900006037_HUS920009.pdf", "la orden de la 920009")
    poner(raiz, f"{c}/HUS920005.json", json.dumps({"numFactura": "HUS920001", "usuarios": []}))
    # SUMIMEDICAL, completa: su instructivo dice que nada se comprime.
    c = carpeta_de("SUMIMEDICAL", "250006", "920006")
    zip_de_la_factura(raiz, c, "920006")
    poner(raiz, f"{c}/HEV_900006037_HUS920006.pdf", "historia de la 920006")
    # Sin instructivo, completa, y ya pasó los 22 días hábiles.
    c = carpeta_de("NUEVA EPS", "250004", "920007")
    zip_de_la_factura(raiz, c, "920007")
    poner(raiz, f"{c}/HEV_900006037_HUS920007.pdf", "historia de la 920007")
    # Un soporte suyo está guardado en la carpeta de otra factura (la 920009).
    c = carpeta_de("NUEVA EPS", "250004", "920008")
    zip_de_la_factura(raiz, c, "920008")
    poner(raiz, f"{c}/HEV_900006037_HUS920008.pdf", "historia de la 920008")
    c = carpeta_de("NUEVA EPS", "250004", "920009")
    zip_de_la_factura(raiz, c, "920009")
    poner(raiz, f"{c}/HEV_900006037_HUS920009.pdf", "historia de la 920009")
    poner(raiz, f"{c}/EPI_900006037_HUS920008.pdf", "epicrisis de la 920008")
    # Ya radicada: el DGH la tiene recibida.
    c = f"{NOV}/SANITAS/VANESSA/ENV-250010-OK/HUS920010"
    zip_de_la_factura(raiz, c, "920010")
    poner(raiz, f"{c}/HEV_900006037_HUS920010.pdf", "historia de la 920010")
    # La 920012 no tiene RIPS propio: el de su envío está en TXT, el formato
    # viejo (y por eso no hay CUV).
    c = carpeta_de("NUEVA EPS", "250012", "920012")
    zip_de_la_factura(raiz, c, "920012", sin=("rips", "cuv"))
    poner(raiz, f"{c}/HEV_900006037_HUS920012.pdf", "historia de la 920012")
    poner(raiz, f"{NOV}/RIPS/ENV-250012/AF250012.TXT", "rips viejo")
    # La 920011 se expidió y no ha llegado a Y:.
    net22 = base / "net22"
    _armar(
        net22,
        "202611",
        "HUS920011",
        xml=factura_xml("HUS920011", "2026-10-30", ASMET, "X", "1000"),
    )

    motor = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(motor)
    db = sessionmaker(bind=motor)()

    def dgh(n, entidad, nit, envio, f_factura=datetime(2026, 10, 30), f_recibido=None):
        return RadicacionCuentaRecord(
            factura=f"HUS0000{n}",
            envio=envio,
            valor=100000.0,
            f_factura=f_factura,
            f_recibido=f_recibido,
            entidad=entidad,
            nit=nit,
        )

    db.add_all(
        [
            dgh("920001", E_ASMET, ASMET, "250001"),
            dgh("920002", "MUTUAL SER", MUTUAL, "250002"),
            dgh("920003", E_COMPENSAR, COMPENSAR, "250003"),
            dgh("920004", "NUEVA EPS", "", "250004"),
            dgh("920005", E_ASMET, ASMET, "250001"),
            dgh("920006", "SUMIMEDICAL S.A.S", SUMI, "250006"),
            dgh("920007", "NUEVA EPS", "", "250004", f_factura=datetime(2026, 9, 1)),
            dgh("920008", "NUEVA EPS", "", "250004"),
            dgh("920009", "NUEVA EPS", "", "250004"),
            dgh("920010", "SANITAS", "", "250010", f_recibido=datetime(2026, 11, 3)),
            dgh("920012", "NUEVA EPS", "", "250012"),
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
    asi.guardar(datos, destino)
    return {"raiz": raiz, "net22": net22, "db": db, "indice": indice, "destino": destino}


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("paquetes"))
    yield s
    s["db"].close()


def preparar(servidor, destino: Path, numero: str, **mas) -> dict:
    return pr.preparar_factura(
        numero,
        indexer=servidor["indice"],
        origen=servidor["destino"],
        destino=destino,
        hoy=HOY,
        raiz_net22=str(servidor["net22"]),
        **mas,
    )


def varias(servidor, destino: Path, numeros, **mas) -> dict:
    return pr.preparar(
        numeros,
        indexer=servidor["indice"],
        origen=servidor["destino"],
        destino=destino,
        hoy=HOY,
        raiz_net22=str(servidor["net22"]),
        **mas,
    )


def huellas(raiz: Path) -> dict[str, str]:
    return {
        str(p.relative_to(raiz)): hashlib.sha1(p.read_bytes()).hexdigest()
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    }


def en_la_carpeta(r: dict) -> list[str]:
    return sorted(p.name for p in Path(r["carpeta"]).iterdir())


def del_zip(r: dict) -> list[str]:
    ruta = Path(r["carpeta"]).parent / pr.CARPETA_ZIP / r["zip"]["nombre"]
    with zipfile.ZipFile(ruta) as z:
        return sorted(z.namelist())


def hojas(r: dict) -> dict[str, list[list]]:
    ruta = Path(r["carpeta"]).parent / ap.CARPETA_DEL_MOTOR / r["validacion"]
    libro = load_workbook(ruta, read_only=True)
    return {h.title: [list(f) for f in h.iter_rows(values_only=True)] for h in libro.worksheets}


def documento(r: dict, nombre: str) -> dict:
    (d,) = [x for x in r["documentos"] if x["nombre"] == nombre]
    return d


class TestLasReglasSalenDeLosInstructivos:
    """«No inventes estructuras documentales. Revisa primero los instructivos»."""

    def test_cada_regla_dice_de_que_renglon_del_instructivo_sale(self):
        reglas = pr.reglas()
        assert len(reglas) == 9
        assert len({r["id"] for r in reglas}) == 9
        for r in reglas:
            assert r["instructivo"].endswith(".txt"), r["id"]
            assert r["dice"] and all(len(t) > 10 for t in r["dice"]), r["id"]

    def test_el_archivo_no_trae_usuarios_claves_ni_enlaces(self):
        """Los instructivos traían las claves de los portales: aquí no entran."""
        texto = pr.ARCHIVO_DE_REGLAS.read_text(encoding="utf-8")
        assert not re.search(r"https?://|www\.|@[a-z]+\.", texto, re.I)
        assert not re.search(r"contrase|password|passw|usuario\s*[:=]|clave\s*[:=]", texto, re.I)

    def test_los_nit_son_los_de_la_ficha_de_entidades(self):
        for r in pr.reglas():
            for nit in r["nits"]:
                assert entidad_por_nit(nit), (r["id"], nit)

    def test_la_entidad_se_reconoce_por_el_nit(self):
        assert pr.regla_de("como sea que se llame", ASMET)["id"] == "ASMET_SALUD"
        assert pr.regla_de("", "900935126-1")["id"] == "ASMET_SALUD"
        assert pr.regla_de("", "890102044")["id"] == "CAJACOPI_PROTEGER"
        assert pr.regla_de("", "901543211")["id"] == "CAJACOPI_PROTEGER"

    def test_sin_nit_por_el_nombre_exacto_y_nunca_por_uno_parecido(self):
        assert pr.regla_de("Asmet Salud EPS S.A.S")["id"] == "ASMET_SALUD"
        assert pr.regla_de("UNIVERSIDAD INDUSTRIAL DE SANTANDER")["id"] == "UIS"
        assert pr.regla_de("ASMET") is None
        assert pr.regla_de("MUTUAL SER DEL NORTE") is None
        assert pr.regla_de("NUEVA EPS") is None
        assert pr.regla_de("") is None

    def test_un_nit_de_otra_entidad_no_toma_la_regla_por_el_nombre_viejo(self):
        # Manda el NIT: si es de una entidad sin instructivo, se mira el nombre.
        assert pr.regla_de("NUEVA EPS", "900156264") is None

    def test_maisfen_no_esta_en_la_ficha_y_no_toma_la_regla_de_sumimedical(self):
        assert pr.regla_de("UNION TEMPORAL SALUD INTEGRAL MAISFEN") is None
        assert pr.regla_de("SUMIMEDICAL S.A.S", SUMI)["id"] == "SUMIMEDICAL"


class TestElPaqueteDeUnaFactura:
    def test_asmet_completa_con_el_comprimido_que_pide_su_instructivo(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "HUS0000920001", pedido_por="la radicadora")
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]
        assert r["pendiente"] == []
        assert r["como"] == pr.ARMADO_DE_Y
        assert Path(r["carpeta"]) == tmp_path / E_ASMET / "2026-11-04" / "HUS920001"
        # La copia: lo del ZIP de la factura y los soportes, con el nombre corregido.
        assert en_la_carpeta(r) == [
            "EPI_900006037_HUS920001.pdf",
            "HEV_900006037_HUS920001.pdf",
            "HUS920001.pdf",
            "RIPS_CUV_HUS920001.json",
            "RIPS_HUS920001.json",
            "ad0900006037000920001.xml",
        ]
        assert {(c["antes"], c["despues"]) for c in r["cambios"]} == {
            ("EPI_900006037_ HUS920001.pdf", "EPI_900006037_HUS920001.pdf"),
            ("HEV_900006037_HUS920001.PDF", "HEV_900006037_HUS920001.pdf"),
        }
        por_que = {c["antes"]: c["por_que"] for c in r["cambios"]}
        assert "Anexo Técnico 2" in por_que["EPI_900006037_ HUS920001.pdf"]
        assert "ASMET SALUD: no recibe extensiones" in por_que["HEV_900006037_HUS920001.PDF"]
        # «se comprimen todos los soportes pdf, 900006037_HUSXXXX.zip».
        assert r["zip"]["nombre"] == "900006037_HUS920001.zip"
        assert r["zip"]["como_lo_pide_la_entidad"] is True
        assert del_zip(r) == [
            "EPI_900006037_HUS920001.pdf",
            "HEV_900006037_HUS920001.pdf",
            "HUS920001.pdf",
        ]
        assert r["instructivo"]["entidad"] == "ASMET SALUD"
        assert any("validador de RIPS" in t for t in r["instructivo"]["a_mano"])

    def test_la_factura_en_pdf_que_salio_del_zip_no_queda_en_duda(self, servidor, tmp_path):
        """En el ZIP de la factura, `HUS….pdf` es la factura (RF-09)."""
        d = documento(preparar(servidor, tmp_path, "920001"), "HUS920001.pdf")
        assert (d["tipo"], d["estado"]) == ("FACTURA", asi.VALIDADO)
        assert "ASMET SALUD en su instructivo" in d["por_que"]
        d = documento(preparar(servidor, tmp_path, "920004"), "HUS920004.pdf")
        assert (d["tipo"], d["estado"]) == ("FACTURA", asi.VALIDADO)
        assert d["por_que"] == "La factura en PDF: salió del ZIP de la factura."

    def test_el_indice_dice_como_se_llamaba_cada_archivo_y_donde_esta_el_original(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920001")
        origen = servidor["raiz"] / carpeta_de("ASMET SALUD", "250001", "920001")
        epi = documento(r, "EPI_900006037_HUS920001.pdf")
        assert epi["original"] == "EPI_900006037_ HUS920001.pdf"
        assert epi["origen"] == ap.SUELTO_DE_Y
        assert Path(epi["ruta_original"]) == origen / "EPI_900006037_ HUS920001.pdf"
        assert Path(epi["ruta_original"]).is_file()
        rips = documento(r, "RIPS_HUS920001.json")
        assert rips["origen"] == ap.ZIP_DE_Y
        assert rips["ruta_original"] == f"{origen / 'HUS920001.zip'} » RIPS_HUS920001.json"
        assert epi["en_el_zip"] is True and rips["en_el_zip"] is False

    def test_mutual_ser_la_factura_se_llama_fvs_y_el_comprimido_lleva_solo_soportes(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920002")
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]
        assert [(c["antes"], c["despues"]) for c in r["cambios"]] == [
            ("HUS920002.pdf", "FVS_900006037_HUS920002.pdf")
        ]
        assert r["zip"]["nombre"] == "HUS920002.zip"
        # El XML, el RIPS y el CUV se cargan aparte: no van en el comprimido.
        assert del_zip(r) == ["FVS_900006037_HUS920002.pdf", "HEV_900006037_HUS920002.pdf"]
        # P-216 (PN-76, 23-11-2026): Yesid lo confirmó; ya no sale «por confirmar».
        assert not any("#factura" in t for t in r["instructivo"]["por_confirmar"])

    def test_sin_instructivo_el_paquete_es_la_carpeta_y_el_comprimido_es_para_bajarlo(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920004")
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]
        assert r["instructivo"] is None and r["cambios"] == []
        assert r["zip"]["nombre"] == "PAQUETE_HUS920004.zip"
        assert r["zip"]["como_lo_pide_la_entidad"] is False
        assert "no tiene instructivo" in r["zip"]["nota"]
        assert del_zip(r) == en_la_carpeta(r)

    def test_sumimedical_nada_se_comprime_y_la_validacion_lo_dice(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920006")
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]
        assert r["zip"]["nombre"] == "PAQUETE_HUS920006.zip"
        assert r["zip"]["como_lo_pide_la_entidad"] is False
        assert "no pide un comprimido por factura" in r["zip"]["nota"]
        assert any("UN SOLO PDF" in t for t in r["instructivo"]["a_mano"])
        # P-217 (PN-76, 23-11-2026): Yesid lo confirmó; ya no sale «por confirmar».
        assert not any("MAISFEN" in t for t in r["instructivo"]["por_confirmar"])


class TestNoSaleCompletoLoQueNoLoEsta:
    """«No debe marcar como completo un paquete que tenga documentos
    obligatorios pendientes»."""

    def test_sin_el_cuv_sale_incompleto_y_sin_comprimido(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920003")
        assert r["estado"] == asi.PAQUETE_INCOMPLETO
        assert r["pendiente"] == ["Le falta: CUV."]
        assert r["zip"] is None and "No se armó el comprimido" in r["sin_zip"]
        assert not (Path(r["carpeta"]).parent / pr.CARPETA_ZIP).exists()
        cuv = [o for o in r["obligatorios"] if o["que"] == "CUV"][0]
        assert cuv["estado"] == asi.FALTA
        # La factura quedó como la pide COMPENSAR, y eso no es un nombre malo.
        d = documento(r, "FV_900006037_HUS920003.pdf")
        assert (d["tipo"], d["estado"]) == ("FACTURA", asi.VALIDADO)

    def test_lo_que_se_comprobo_que_no_va_se_deja_por_fuera_y_se_dice(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920005")
        fuera = {x["nombre"]: x for x in r["no_copiados"]}
        assert set(fuera) == {
            "Copia de HEV HUS920005.pdf",
            "OPF_900006037_HUS920009.pdf",
            "HUS920005.json",
        }
        assert fuera["Copia de HEV HUS920005.pdf"]["motivo"].startswith(
            "Está repetido. Tiene el mismo contenido de HEV_900006037_HUS920005.pdf"
        )
        assert "Por el nombre es de la HUS920009" in fuera["OPF_900006037_HUS920009.pdf"]["motivo"]
        assert "Por dentro dice que es de otra factura" in fuera["HUS920005.json"]["motivo"]
        # Cada uno dice dónde está el original.
        assert all(Path(x["origen"]).is_file() for x in r["no_copiados"])
        assert en_la_carpeta(r) == [
            "HEV_900006037_HUS920005.pdf",
            "HUS920005.pdf",
            "RIPS_CUV_HUS920005.json",
            "ad0900006037000920005.xml",
        ]
        # El RIPS que había era de otra factura: no cuenta, y falta.
        assert r["estado"] == asi.PAQUETE_INCOMPLETO
        assert r["pendiente"] == ["Le falta: RIPS."]
        assert r["zip"] is None

    def test_el_rips_en_txt_que_esta_en_la_carpeta_del_envio_no_esta_en_el_paquete(
        self, servidor, tmp_path
    ):
        """En Y: el informe lo deja como una nota («RIPS en TXT del envío»),
        para que el auditor decida. El paquete no lo trae: le falta."""
        en_y = asi.detalle("920012", indexer=servidor["indice"], origen=servidor["destino"])
        rips = [o for o in en_y["obligatorios"] if o["que"] == "RIPS"][0]
        assert rips["estado"] == asi.VER_LA_NOTA and "TXT del envío" in rips["detalle"]
        # Con eso los soportes no salen «completos»: lo decide una persona.
        assert en_y["paquete"]["estado"] == asi.PAQUETE_PARA_REVISAR
        assert any("RIPS en TXT del envío" in t for t in en_y["paquete"]["pendiente"])
        r = preparar(servidor, tmp_path, "920012")
        assert r["estado"] == asi.PAQUETE_INCOMPLETO
        assert r["pendiente"][0] == "Le falta: RIPS, CUV."
        assert r["zip"] is None

    def test_completa_pero_pasada_de_los_22_dias_queda_para_que_alguien_decida(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920007")
        assert r["estado"] == asi.PAQUETE_PARA_REVISAR
        (unico,) = r["pendiente"]
        assert unico.startswith("Pasaron 44 días hábiles desde la factura (01/09/2026)")
        assert "DE56" in unico and "Decida si se radica" in unico
        # El comprimido sale, y avisa.
        assert "Antes de subirlo, mire lo pendiente" in r["zip"]["nota"]

    def test_el_soporte_guardado_en_la_carpeta_de_otra_factura_se_copia_con_aviso(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920008")
        assert r["estado"] == asi.PAQUETE_PARA_REVISAR
        assert r["pendiente"] == [
            "EPI_900006037_HUS920008.pdf: en Y: está guardado en la carpeta de la HUS920009. "
            "Confirme que es de esta factura."
        ]
        assert "EPI_900006037_HUS920008.pdf" in en_la_carpeta(r)

    def test_la_que_ya_esta_radicada_se_prepara_y_se_avisa(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920010")
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]
        assert r["avisos"] == [
            "El informe dice que esta factura ya está radicada (envío 250010). Este paquete es "
            "una copia nueva: no cambia lo que ya se radicó."
        ]

    def test_la_que_no_ha_llegado_a_y_no_tiene_con_que_armarse(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920011")
        assert r["estado"] == asi.PAQUETE_SIN_ARCHIVOS
        assert "En Y: no hay ningún archivo" in r["pendiente"][0]
        assert r["carpeta"] == "" and r["zip"] is None
        assert list(tmp_path.iterdir()) == []

    def test_la_que_no_esta_en_el_informe_no_se_prepara(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "HUS999999")
        assert r["estado"] == pr.NO_SE_PREPARO
        assert "No está en el último informe" in r["pendiente"][0]
        assert list(tmp_path.iterdir()) == []

    def test_la_que_el_radicador_ya_marco_radicada_no_se_toca(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920001", marcadas={"920001"})
        assert r["estado"] == pr.NO_SE_PREPARO
        assert "marcada como radicada" in r["pendiente"][0]
        assert list(tmp_path.iterdir()) == []

    def test_un_numero_que_no_es_de_factura_se_rechaza(self, servidor, tmp_path):
        with pytest.raises(ValueError, match="no es un número de factura"):
            preparar(servidor, tmp_path, "sin número")


class TestLosOriginalesNoSeTocan:
    """«Tampoco debe modificar ni eliminar los archivos originales»."""

    def test_despues_de_preparar_todas_y_y_net22_estan_igual(self, servidor, tmp_path):
        antes = huellas(servidor["raiz"]), huellas(servidor["net22"])
        r = varias(servidor, tmp_path, [f"9200{i:02d}" for i in range(1, 13)], de_nuevo=True)
        assert r["pedidas"] == 12
        assert (huellas(servidor["raiz"]), huellas(servidor["net22"])) == antes

    def test_no_se_escribe_dentro_de_una_carpeta_de_origen(self, servidor):
        with pytest.raises(ValueError, match="queda dentro de una carpeta de origen"):
            varias(servidor, servidor["net22"] / "paquetes", ["920001"])
        assert not (servidor["net22"] / "paquetes").exists()


class TestLaValidacionSeExplicaSola:
    def test_el_excel_trae_la_validacion_el_indice_lo_que_no_se_copio_y_el_leame(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920005", pedido_por="la radicadora")
        h = hojas(r)
        assert list(h) == ["VALIDACION", "DOCUMENTOS", "NO_SE_COPIARON", "LEAME"]
        validacion = {f[0]: f[1] for f in h["VALIDACION"] if f and f[0]}
        assert validacion["Factura"] == "HUS920005"
        assert validacion["Entidad"] == E_ASMET
        assert validacion["Estado del paquete"] == asi.PAQUETE_INCOMPLETO
        assert validacion["Lo pidió"] == "la radicadora"
        assert validacion["RIPS"].startswith("FALTA")
        assert validacion["Instructivo"] == "ASMET SALUD (ASMETSALUD.txt)"
        textos = [str(f[1]) for f in h["VALIDACION"] if f and len(f) > 1 and f[1]]
        assert "Le falta: RIPS." in textos
        assert any(t.startswith("No se armó el comprimido") for t in textos)
        assert any("900006037_HUSXXXX.zip" in t for t in textos)  # el renglón del instructivo
        assert h["DOCUMENTOS"][0][:3] == ["N°", "En el paquete se llama", "Qué es"]
        assert [f[1] for f in h["DOCUMENTOS"][1:]] == [d["nombre"] for d in r["documentos"]]
        assert {f[0] for f in h["NO_SE_COPIARON"][1:]} == {x["nombre"] for x in r["no_copiados"]}
        leame = " ".join(f[0] for f in h["LEAME"])
        assert "Los originales no se tocaron" in leame
        assert "Nada se envió a ninguna entidad" in leame
        assert "No quiere decir que estén todos los soportes médicos" in leame

    def test_sin_instructivo_la_validacion_lo_dice(self, servidor, tmp_path):
        h = hojas(preparar(servidor, tmp_path, "920004"))
        textos = [str(f[1]) for f in h["VALIDACION"] if f and len(f) > 1 and f[1]]
        assert pr.SIN_REGLA in textos
        assert "Nada: tiene el XML, el RIPS y el CUV, y ningún documento quedó para revisar." in (
            textos
        )


class TestSiUnArchivoEstaAbierto:
    """En Windows, un Excel o un comprimido abierto no se puede reemplazar."""

    def test_si_no_se_puede_guardar_la_validacion_el_paquete_queda_y_se_avisa(
        self, servidor, tmp_path, monkeypatch
    ):
        def abierta(*_a):
            raise PermissionError(13, "El archivo está siendo usado por otro proceso")

        monkeypatch.setattr(pr, "_escribir_validacion", abierta)
        r = preparar(servidor, tmp_path, "920004")
        assert r["estado"] == asi.PAQUETE_COMPLETO and r["zip"]["nombre"] == "PAQUETE_HUS920004.zip"
        assert r["validacion"] == ""
        (aviso,) = r["avisos"]
        assert "No se pudo guardar la validación VALIDACION_HUS920004.xlsx" in aviso
        assert "ciérrela y vuelva a preparar" in aviso
        assert pr.resumen_de("920004", servidor["destino"], tmp_path)["validacion"] == ""

    def test_si_no_se_puede_guardar_el_comprimido_se_dice_y_no_se_ofrece(
        self, servidor, tmp_path, monkeypatch
    ):
        def abierto(*_a):
            raise PermissionError(13, "El archivo está siendo usado por otro proceso")

        monkeypatch.setattr(pr, "hacer_zip", abierto)
        r = preparar(servidor, tmp_path, "920004")
        assert r["estado"] == asi.PAQUETE_COMPLETO
        assert r["zip"] is None
        assert "No se pudo guardar el comprimido PAQUETE_HUS920004.zip" in r["sin_zip"]
        assert pr.resumen_de("920004", servidor["destino"], tmp_path)["zip"] == ""

    def test_un_comprimido_viejo_abierto_no_tumba_la_preparacion(
        self, servidor, tmp_path, monkeypatch
    ):
        r = preparar(servidor, tmp_path, "920003")
        poner(
            Path(r["carpeta"]),
            "RIPS_CUV_HUS920003.json",
            json.dumps({"ResultState": True, "NumFactura": "HUS920003"}),
        )
        r = preparar(servidor, tmp_path, "920003")
        comprimido = Path(r["carpeta"]).parent / pr.CARPETA_ZIP / r["zip"]["nombre"]
        assert comprimido.is_file()
        de_verdad = Path.unlink

        def abierto(self, *a, **k):
            if self == comprimido:
                raise PermissionError(13, "El archivo está siendo usado por otro proceso")
            return de_verdad(self, *a, **k)

        monkeypatch.setattr(Path, "unlink", abierto)
        # Se arma de nuevo desde Y:, donde sigue sin CUV: el comprimido ya no vale.
        r = preparar(servidor, tmp_path, "920003", de_nuevo=True)
        assert r["estado"] == asi.PAQUETE_INCOMPLETO and r["zip"] is None
        assert "no se pudo quitar" in r["sin_zip"] and "Ya no vale." in r["sin_zip"]
        # Aunque el archivo siga ahí, el motor ya no lo ofrece.
        assert pr.resumen_de("920003", servidor["destino"], tmp_path)["zip"] == ""

    def test_las_rutas_se_comparan_sin_depender_de_las_barras(self):
        assert pr._ruta_igual("/y/noviembre//ENV-1/./HUS1/a.pdf") == pr._ruta_igual(
            "/y/noviembre/ENV-1/HUS1/a.pdf"
        )
        assert pr._ruta_igual("/y/ENV-1/HUS1/a.pdf") != pr._ruta_igual("/y/ENV-1/HUS2/a.pdf")


class TestVolverAPreparar:
    def test_sin_cambios_a_mano_se_arma_otra_vez_de_y_y_queda_igual(self, servidor, tmp_path):
        uno = preparar(servidor, tmp_path, "920001")
        dos = preparar(servidor, tmp_path, "920001")
        assert dos["como"] == pr.ARMADO_DE_Y
        assert en_la_carpeta(dos) == en_la_carpeta(uno)
        assert dos["cambios"] == uno["cambios"]
        assert dos["estado"] == asi.PAQUETE_COMPLETO

    def test_con_cambios_a_mano_se_revisa_como_esta_y_no_se_pierden(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920003")
        assert r["estado"] == asi.PAQUETE_INCOMPLETO
        # Alguien consigue el CUV y lo deja en la carpeta del paquete.
        poner(
            Path(r["carpeta"]),
            "RIPS_CUV_HUS920003.json",
            json.dumps({"ResultState": True, "NumFactura": "HUS920003"}),
        )
        r = preparar(servidor, tmp_path, "920003")
        assert r["como"] == pr.REVISADO_COMO_ESTABA
        assert "tiene cambios hechos a mano" in r["como_texto"]
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]
        assert "RIPS_CUV_HUS920003.json" in en_la_carpeta(r)
        cuv = documento(r, "RIPS_CUV_HUS920003.json")
        assert cuv["origen"] == pr.A_MANO and cuv["ruta_original"] == ""
        # Ya está completo: ahora sí sale el comprimido que pide COMPENSAR.
        assert r["zip"]["nombre"] == "HUS920003.zip"
        assert del_zip(r) == ["FV_900006037_HUS920003.pdf", "HEV_900006037_HUS920003.pdf"]
        # Lo que el motor cambió la primera vez se sigue diciendo.
        assert [(c["antes"], c["despues"]) for c in r["cambios"]] == [
            ("HUS920003.pdf", "FV_900006037_HUS920003.pdf")
        ]

    def test_armar_de_nuevo_vuelve_a_y_y_quita_el_comprimido_que_ya_no_vale(
        self, servidor, tmp_path
    ):
        r = preparar(servidor, tmp_path, "920003")
        poner(
            Path(r["carpeta"]),
            "RIPS_CUV_HUS920003.json",
            json.dumps({"ResultState": True, "NumFactura": "HUS920003"}),
        )
        r = preparar(servidor, tmp_path, "920003")
        comprimido = Path(r["carpeta"]).parent / pr.CARPETA_ZIP / r["zip"]["nombre"]
        assert comprimido.is_file()
        r = preparar(servidor, tmp_path, "920003", de_nuevo=True)
        assert r["como"] == pr.ARMADO_DE_Y
        assert r["estado"] == asi.PAQUETE_INCOMPLETO
        assert "RIPS_CUV_HUS920003.json" not in en_la_carpeta(r)
        # Un comprimido de un paquete incompleto no se deja a la mano.
        assert not comprimido.exists()

    def test_en_una_copia_tocada_a_mano_no_se_borra_nada(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920004")
        # Alguien deja una copia igual de la historia, con otro nombre.
        poner(Path(r["carpeta"]), "historia otra vez.pdf", "historia de la 920004")
        r = preparar(servidor, tmp_path, "920004")
        assert r["como"] == pr.REVISADO_COMO_ESTABA
        assert "historia otra vez.pdf" in en_la_carpeta(r)
        assert documento(r, "historia otra vez.pdf")["estado"] == asi.DUPLICADO
        assert r["estado"] == asi.PAQUETE_PARA_REVISAR
        assert "1 documento repetido." in r["pendiente"]


class TestCuandoUnPaqueteEstaTocadoAMano:
    """Un paquete tocado no se vuelve a armar solo: se perdería lo que alguien
    le hizo. Ante la duda, está tocado."""

    def _listo(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920004")
        carpeta = Path(r["carpeta"])
        anotado = ap.leer_manifiesto(carpeta.parent, carpeta.name)
        cuando = pr._anotado_en(carpeta.parent, carpeta.name)
        assert pr._tocado_a_mano(carpeta, anotado, cuando) is False
        return carpeta, anotado, cuando

    def test_un_archivo_cambiado_por_dentro_sin_cambiarle_el_peso(self, servidor, tmp_path):
        import os

        carpeta, anotado, cuando = self._listo(servidor, tmp_path)
        historia = carpeta / "HEV_900006037_HUS920004.pdf"
        historia.write_text("historia de la 920004"[::-1], encoding="utf-8")  # el mismo peso
        os.utime(historia, (cuando + 60, cuando + 60))
        assert pr._tocado_a_mano(carpeta, anotado, cuando) is True
        r = preparar(servidor, tmp_path, "920004")
        assert r["como"] == pr.REVISADO_COMO_ESTABA
        assert historia.read_text(encoding="utf-8") == "historia de la 920004"[::-1]

    def test_una_subcarpeta_que_alguien_creo(self, servidor, tmp_path):
        carpeta, anotado, cuando = self._listo(servidor, tmp_path)
        poner(carpeta, "lo que falta/nota.txt", "pedir el CUV")
        assert pr._tocado_a_mano(carpeta, anotado, cuando) is True
        r = preparar(servidor, tmp_path, "920004")
        assert r["como"] == pr.REVISADO_COMO_ESTABA
        assert (carpeta / "lo que falta" / "nota.txt").is_file()

    def test_si_lo_anotado_no_se_puede_leer_no_se_arma_encima(self, servidor, tmp_path):
        carpeta, _anotado, _cuando = self._listo(servidor, tmp_path)
        ap._ruta_manifiesto(carpeta.parent, carpeta.name).write_text("{ roto", encoding="utf-8")
        poner(carpeta, "lo que agregué.pdf", "un soporte que no está en Y:")
        r = preparar(servidor, tmp_path, "920004")
        assert r["como"] == pr.REVISADO_COMO_ESTABA
        assert (carpeta / "lo que agregué.pdf").is_file()

    def test_lo_que_deja_windows_no_cuenta_como_un_cambio(self, servidor, tmp_path):
        import os

        carpeta, anotado, cuando = self._listo(servidor, tmp_path)
        poner(carpeta, "Thumbs.db", "miniaturas")
        os.utime(carpeta / "Thumbs.db", (cuando + 60, cuando + 60))
        assert pr._tocado_a_mano(carpeta, anotado, cuando) is False
        r = preparar(servidor, tmp_path, "920004")
        assert r["como"] == pr.ARMADO_DE_Y
        assert "Thumbs.db" not in [d["nombre"] for d in r["documentos"]]


class TestLoAnotadoParaElPaso3:
    """El paquete queda en la misma carpeta del paso 2 de «Radicar facturas
    nuevas», y el paso 3 lo muestra con lo que le quedó pendiente."""

    def test_el_incompleto_sale_en_el_paso_3_con_revisar_y_el_porque(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920003")
        (p,) = ap.Paquetes(tmp_path).paquetes_armados(E_COMPENSAR)
        assert p["factura"] == "HUS920003"
        assert p["estado_paquete"] == ap.REVISAR
        assert p["revisar"] == [ap.NOTA_DE_VALIDACION + "Le falta: CUV."]
        assert p["n_archivos"] == len(en_la_carpeta(r))

    def test_cuando_queda_completo_deja_de_decir_revisar(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920003")
        poner(
            Path(r["carpeta"]),
            "RIPS_CUV_HUS920003.json",
            json.dumps({"ResultState": True, "NumFactura": "HUS920003"}),
        )
        preparar(servidor, tmp_path, "920003")
        (p,) = ap.Paquetes(tmp_path).paquetes_armados(E_COMPENSAR)
        assert p["estado_paquete"] == ap.ARMADA
        assert p["revisar"] == []

    def test_lo_anotado_dice_lo_que_hay_en_la_carpeta(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920001")
        dia = Path(r["carpeta"]).parent
        m = ap.leer_manifiesto(dia, "HUS920001")
        assert sorted(a["nombre"] for a in m["archivos"]) == en_la_carpeta(r)
        epi = [a for a in m["archivos"] if a["nombre"] == "EPI_900006037_HUS920001.pdf"][0]
        assert epi["antes"] == "EPI_900006037_ HUS920001.pdf"
        assert m["validacion"]["estado"] == asi.PAQUETE_COMPLETO
        assert m["validacion"]["zip"] == "900006037_HUS920001.zip"
        assert m["validacion"]["instructivo"] == "ASMET_SALUD"
        assert m["estado"] == ap.ARMADA

    def test_la_carpeta_de_los_comprimidos_no_cuenta_como_un_paquete(self, servidor, tmp_path):
        r = preparar(servidor, tmp_path, "920001")
        dia = Path(r["carpeta"]).parent
        assert sorted(p.name for p in dia.iterdir()) == [
            "HUS920001",
            pr.CARPETA_ZIP,
            ap.CARPETA_DEL_MOTOR,
        ]
        assert ap._listar_armados(dia) == ["HUS920001"]

    def test_un_paquete_que_armo_el_paso_2_se_puede_validar(self, servidor, tmp_path):
        dia = tmp_path / "NUEVA EPS" / "2026-11-03"
        origen = servidor["raiz"] / carpeta_de("NUEVA EPS", "250004", "920004")
        fila = {
            "factura": "HUS920004",
            "entidad": "NUEVA EPS",
            "archivos": [str(p) for p in sorted(origen.iterdir())],
        }
        ap.armar_factura(fila, dia, "", {})
        # Sin tocar: se arma otra vez, en la carpeta de hoy.
        r = preparar(servidor, tmp_path, "920004")
        assert Path(r["carpeta"]).parent.name == "2026-11-04"
        assert r["estado"] == asi.PAQUETE_COMPLETO, r["pendiente"]


class TestVariasDeUnaVez:
    def test_cuenta_cada_estado_y_deja_la_lista_del_dia(self, servidor, tmp_path):
        r = varias(
            servidor,
            tmp_path,
            ["HUS920001", "920001", "920003", "920007", "920011", "HUS999999"],
            pedido_por="la radicadora",
        )
        assert r["pedidas"] == 5  # la repetida cuenta una vez
        assert (r["completos"], r["para_revisar"], r["incompletos"]) == (1, 1, 1)
        assert (r["sin_archivos"], r["no_preparadas"], r["con_zip"]) == (1, 1, 2)
        assert [f["factura"] for f in r["facturas"]] == [
            "HUS920001",
            "HUS920003",
            "HUS920007",
            "HUS920011",
            "HUS999999",
        ]
        assert r["carpeta"] == str(tmp_path) and r["fecha"] == "2026-11-04"
        # La lista para el radicador (RF-10) trae también estos paquetes.
        (lista,) = (tmp_path / E_ASMET / "2026-11-04").glob(f"{ap.PREFIJO_LISTA}*.xlsx")
        filas = list(load_workbook(lista, read_only=True)["LISTA"].iter_rows(values_only=True))
        assert [f[1] for f in filas[3:]] == ["HUS920001"]

    def test_una_que_falla_no_detiene_a_las_demas(self, servidor, tmp_path, monkeypatch):
        de_verdad = pr.preparar_factura

        def con_una_mala(numero, *a, **k):
            if numero == "920003":
                raise OSError("se cayó la red")
            return de_verdad(numero, *a, **k)

        monkeypatch.setattr(pr, "preparar_factura", con_una_mala)
        avances: list[str] = []
        r = varias(servidor, tmp_path, ["920003", "920004"], avance=avances.append)
        assert [f["estado"] for f in r["facturas"]] == [pr.NO_SE_PREPARO, asi.PAQUETE_COMPLETO]
        assert r["facturas"][0]["pendiente"] == ["No se pudo preparar: se cayó la red"]
        assert avances[:2] == ["Preparando 1 de 2: HUS920003…", "Preparando 2 de 2: HUS920004…"]

    def test_tiene_tope_y_pide_al_menos_una(self, servidor, tmp_path):
        with pytest.raises(ValueError, match="máximo 100 facturas"):
            varias(servidor, tmp_path, [str(930000 + i) for i in range(101)])
        with pytest.raises(ValueError, match="al menos una factura"):
            varias(servidor, tmp_path, ["", "sin número"])

    def test_el_informe_del_pedido_trae_una_fila_por_factura(self, servidor, tmp_path):
        r = varias(servidor, tmp_path, ["920001", "920003"])
        libro = load_workbook(BytesIO(pr.informe_del_lote(r)), read_only=True)
        assert libro.sheetnames == ["PAQUETES", "LEAME"]
        filas = list(libro["PAQUETES"].iter_rows(values_only=True))
        assert filas[0][:4] == ("N°", "Factura", "Entidad", "Estado del paquete")
        assert [(f[1], f[3]) for f in filas[1:]] == [
            ("HUS920001", asi.PAQUETE_COMPLETO),
            ("HUS920003", asi.PAQUETE_INCOMPLETO),
        ]
        assert filas[2][4] == "Le falta: CUV."
        assert filas[1][6] == "900006037_HUS920001.zip"
        assert str(filas[2][6]).startswith("No se armó el comprimido")

    def test_bajar_todo_trae_los_comprimidos_las_validaciones_y_el_informe(
        self, servidor, tmp_path
    ):
        r = varias(servidor, tmp_path, ["920001", "920003", "HUS999999"])
        ruta = pr.todo_del_lote(r)
        try:
            with zipfile.ZipFile(ruta) as z:
                assert sorted(z.namelist()) == [
                    f"{E_ASMET}/900006037_HUS920001.zip",
                    f"{E_ASMET}/{ap.CARPETA_DEL_MOTOR}/VALIDACION_HUS920001.xlsx",
                    # La incompleta no tiene comprimido: va su validación, que dice por qué.
                    f"{E_COMPENSAR}/{ap.CARPETA_DEL_MOTOR}/VALIDACION_HUS920003.xlsx",
                    "INFORME_DE_VALIDACION.xlsx",
                ]
        finally:
            ruta.unlink()

    def test_bajar_todo_tiene_tope_y_dice_que_hacer(self, servidor, tmp_path, monkeypatch):
        r = varias(servidor, tmp_path, ["920001"])
        monkeypatch.setattr(pr, "TOPE_LOTE", 10)
        with pytest.raises(ValueError, match="Bájelos factura por factura"):
            pr.todo_del_lote(r)


class TestLoQueQuedo:
    def test_se_lee_de_la_carpeta_y_no_de_la_memoria_del_motor(self, servidor, tmp_path):
        assert pr.resumen_de("920001", servidor["destino"], tmp_path) == {"hay": False}
        r = preparar(servidor, tmp_path, "920001", pedido_por="la radicadora")
        u = pr.ubicar("HUS0000920001", servidor["destino"], tmp_path)
        assert u["zip"].name == "900006037_HUS920001.zip" and u["zip"].is_file()
        assert u["validacion"].name == "VALIDACION_HUS920001.xlsx" and u["validacion"].is_file()
        s = pr.resumen_de("920001", servidor["destino"], tmp_path)
        assert s == {
            "hay": True,
            "factura": "HUS920001",
            "entidad": E_ASMET,
            "dia": "2026-11-04",
            "carpeta": r["carpeta"],
            "validado": True,
            "estado": asi.PAQUETE_COMPLETO,
            "pendiente": [],
            "avisos": [],
            "preparado_en": r["preparado_en"],
            "pedido_por": "la radicadora",
            "zip": "900006037_HUS920001.zip",
            "validacion": "VALIDACION_HUS920001.xlsx",
        }

    def test_el_incompleto_no_ofrece_comprimido(self, servidor, tmp_path):
        preparar(servidor, tmp_path, "920003")
        s = pr.resumen_de("920003", servidor["destino"], tmp_path)
        assert (s["estado"], s["zip"]) == (asi.PAQUETE_INCOMPLETO, "")
        assert s["validacion"] == "VALIDACION_HUS920003.xlsx"
        assert s["pendiente"] == ["Le falta: CUV."]

    def test_la_que_no_esta_en_el_informe_no_tiene_paquete(self, servidor, tmp_path):
        assert pr.resumen_de("HUS999999", servidor["destino"], tmp_path) == {"hay": False}
        with pytest.raises(ValueError):
            pr.ubicar("sin número", servidor["destino"], tmp_path)


class TestEnSegundoPlano:
    """Un solo trabajo a la vez escribe en la carpeta de los paquetes."""

    @pytest.fixture(autouse=True)
    def _limpio(self, monkeypatch):
        libre = {"estado": "LIBRE", "avance": "", "resultado": None, "error": None, "pedidas": []}
        monkeypatch.setattr(pr, "_ESTADO", dict(pr._ESTADO) | libre)
        monkeypatch.setattr(ap, "_ESTADO", dict(ap._ESTADO) | {"estado": "LIBRE"})

    def _esperar(self, estado: str) -> dict:
        for _ in range(200):
            e = pr.estado_actual()
            if e["estado"] == estado:
                return e
            time.sleep(0.02)
        raise AssertionError(f"No llegó a {estado}: {pr.estado_actual()}")

    def test_arranca_avanza_y_termina_con_su_resultado(self, monkeypatch):
        seguir = threading.Event()

        def falso(claves, de_nuevo, marcadas, avance, quien):
            avance("Preparando 1 de 2: HUS920001…")
            seguir.wait(5)
            return {"pedidas": len(claves), "de_nuevo": de_nuevo, "marcadas": sorted(marcadas)}

        monkeypatch.setattr(pr, "preparar", falso)
        e = pr.iniciar(["HUS0000920001", "920002"], "la radicadora", {"920002"}, True)
        assert (e["estado"], e["facturas"], e["quien"]) == ("PREPARANDO", 2, "la radicadora")
        assert "pedidas" not in e
        # Un doble clic no arranca otro: devuelve cómo va el mismo.
        assert pr.iniciar(["920001", "920002"], "la radicadora")["estado"] == "PREPARANDO"
        assert "que pidió la radicadora" in pr.ocupado()
        seguir.set()
        e = self._esperar("LISTO")
        assert e["resultado"] == {"pedidas": 2, "de_nuevo": True, "marcadas": ["920002"]}
        assert pr.ocupado() == ""

    def test_si_ya_corre_otro_pedido_no_arranca_y_dice_de_quien_es(self, monkeypatch):
        seguir = threading.Event()
        monkeypatch.setattr(pr, "preparar", lambda *a: seguir.wait(5) and {})
        pr.iniciar(["920001"], "la radicadora")
        with pytest.raises(ap.Ocupado, match="que pidió la radicadora.*El suyo no arrancó"):
            pr.iniciar(["920002"], "otra persona")
        seguir.set()
        self._esperar("LISTO")

    def test_no_arranca_mientras_el_paso_2_esta_armando(self, monkeypatch):
        monkeypatch.setattr(
            ap,
            "_ESTADO",
            dict(ap._ESTADO)
            | {"estado": "ARMANDO", "entidad": "NUEVA EPS", "mes": "2026-11", "quien": "Karin"},
        )
        with pytest.raises(ap.Ocupado, match="armando el paquete de NUEVA EPS.*pidió Karin"):
            pr.iniciar(["920001"], "la radicadora")
        assert pr.estado_actual()["estado"] == "LIBRE"

    def test_el_paso_2_no_arranca_mientras_se_prepara_un_paquete(self, monkeypatch):
        monkeypatch.setattr(
            pr,
            "_ESTADO",
            dict(pr._ESTADO) | {"estado": "PREPARANDO", "facturas": 3, "quien": "la radicadora"},
        )
        with pytest.raises(ap.Ocupado, match="preparando el paquete de 3 facturas.*no arrancó"):
            ap.iniciar("NUEVA EPS", "2026-11", "Karin")
        assert ap.estado_actual()["estado"] == "LIBRE"

    def test_un_error_se_muestra_y_deja_libre_para_el_siguiente(self, monkeypatch):
        def roto(*a):
            raise ValueError("La carpeta de los paquetes queda dentro de una carpeta de origen")

        monkeypatch.setattr(pr, "preparar", roto)
        pr.iniciar(["920001"], "la radicadora")
        e = self._esperar("ERROR")
        assert "queda dentro de una carpeta de origen" in e["error"]
        assert pr.ocupado() == ""

    def test_si_el_trabajo_se_corta_no_queda_preparando_para_siempre(self, monkeypatch):
        """Mientras diga «preparando», nadie puede preparar ni armar en el paso 2."""

        def cortado(*a):
            raise SystemExit(1)

        monkeypatch.setattr(pr, "preparar", cortado)
        monkeypatch.setattr(threading, "excepthook", lambda _a: None)
        pr.iniciar(["920001"], "la radicadora")
        e = self._esperar("ERROR")
        assert "se cortó antes de terminar" in e["error"]
        assert pr.ocupado() == ""

    def test_pide_al_menos_una_y_tiene_tope(self):
        with pytest.raises(ValueError, match="al menos una factura"):
            pr.iniciar([], "la radicadora")
        with pytest.raises(ValueError, match="máximo 100"):
            pr.iniciar([str(930000 + i) for i in range(101)], "la radicadora")


# ── P-216 y P-217 confirmados (PN-76, 23-11-2026) ─────────────────────────────
# Yesid, a P-216: «Con el prefijo: HUS576677.zip (Recomendado)», «El del hospital,
# 900006037 (Recomendado)» y «Como hoy: FVS_900006037_HUS576677.pdf (Recomendado)»;
# a P-217: «Solo SUMIMEDICAL, como hoy (Recomendado)». Lo confirmado ya no sale como
# «Por confirmar» en la validación del paquete: queda en «confirmado», con la fecha.


@pytest.mark.parametrize(
    ("entidad", "nit"),
    [
        ("MUTUAL SER", ""),
        ("COMPENSAR", ""),
        ("CAPITAL SALUD", ""),
        ("ASOCIACION INDIGENA DEL CAUCA (AIC)", ""),
        ("SUMIMEDICAL - MAISFEN", "900033371"),
    ],
)
def test_lo_confirmado_ya_no_sale_por_confirmar(entidad, nit):
    from app.services import paquete_radicacion as pr

    regla = next(r for r in pr.reglas() if r["entidad"] == entidad)
    assert regla.get("por_confirmar") == []
    assert regla["confirmado"] and all("PN-76" in t for t in regla["confirmado"])
    mostrada = pr._regla_para_mostrar(regla, "576677")
    assert mostrada["por_confirmar"] == []


def test_lo_que_no_se_pregunto_sigue_por_confirmar():
    """El PDF «solo con el número de la factura» de ASMET SALUD y de PROTEGER no
    entró en P-216: sigue por confirmar."""
    from app.services import paquete_radicacion as pr

    por_entidad = {r["entidad"]: r for r in pr.reglas()}
    for entidad in ("ASMET SALUD", "PROTEGER - CAJACOPI"):
        (pendiente,) = por_entidad[entidad]["por_confirmar"]
        assert "solo con el numero de la factura" in pendiente
    assert any("nit_#factura" in t for t in por_entidad["PROTEGER - CAJACOPI"]["confirmado"])
