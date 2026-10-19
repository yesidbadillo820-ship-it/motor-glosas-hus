"""Los soportes de la respuesta de glosa ya enviada, en la mesa (19-10-2026).

Yesid (registro, MC-16): «me gustaria que esos soportes aparte de la carpeta
de radicacion y aparte los soportes de lo que se les contesta a la eps en
glosas que quedan en las carpetas de Z:\\…\\RESPUESTA GLOSAS (GI-GR-DEV)».

Las carpetas y los Excel de estas pruebas copian la forma de los listados que
corrió Yesid ese día. El contenido es inventado:

    RESPUESTA GLOSAS (GI-GR-DEV)\\
        10. OCTUBRE\\ALIANZA MEDELLIN - SAVIA SALUD\\GI-13-5588-2026\\
            SOPORTES\\RGI_HUS900001.pdf
            CARGUE EN PLATAFORMA GI-13-5588-2026.pdf
        10 OCTUBRE.xlsx  (INICIAL, RATIFICADA, DEVOLUCIONES)
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.services import mesa_conciliacion as mesa
from app.services import respuestas_glosa_enviadas as enviadas
from tests.test_api.test_mesa_conciliacion import cliente, db  # noqa: F401
from tests.test_api.test_mesa_lo_ya_aceptado_y_el_texto import (
    _abrir_hoja,
    _hoja_nueva_eps,
    _la_factura_del_pantallazo,
)

INICIAL = [
    "RESPONSABLE", "FECHA ENTREGA", "FECHA DE RADICACION", "FECHA DE DOCUMENTO (DGH)",
    "FECHA NOTIFICACION OBJECION", "EMPRESA", "NUMERO DE FACTURA", "CONSECUTIVO DGH",
    " VALOR ", "FECHA DE VENCIMIENTO", "DEVOLUCION\nSI/NO", "DIAS \nRADICACION VS RECEP",
    "NUMERO RADICADO", "REFERENCIA", "OBSERVACION TECNICO", "TECNICO QUE RECEPCIONO",
    "TIPO DE GLOSA", "PROFESIONAL ", "FECHA DILIGENCIAMIENTO PR", "CONSECUTIVO GI",
]  # fmt: skip
RATIFICADA = [
    "GESTOR", "FECHA DE ENTREGA", "FECHA DE DOCUMENTO (DGH)", "FECHA OBJECION ", "ENTIDAD ",
    "FACTURA", "CONSECUTIVO DGH", "VALOR", "VENCE", "OBSERVACION RECEPCION ",
    "TECNICO QUE RECEPCIONO", "CONSECUTIVO GR",
]  # fmt: skip
DEVOLUCIONES = [
    "RESPONSABLE", "FECHA ENTREGA", "FECHA DE RADICACION", "FECHA DE DOCUMENTO (DGH)",
    "FECHA DE FACTURA", "FECHA NOTIFICACION DEVOLU", "EMPRESA", "NUMERO DE FACTURA",
    "CONSECUTIVO DGH", "VALOR FACTURA", "FECHA DE VENCIMIENTO", "REFERENCIA",
    "OBSERVACIONES ", "TECNICO QUE RECEPCIONO", "CONSECUTIVO DEV",
]  # fmt: skip


def _fila(titulos: list[str], **valores) -> list:
    return [valores.get(t.strip(), "X") for t in titulos]


def _excel(ruta: Path) -> None:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "INICIAL"
    hoja.append(INICIAL)
    hoja.append(
        _fila(INICIAL, **{"NUMERO DE FACTURA": "HUS0000900001", "CONSECUTIVO DGH": "193693",
                          "CONSECUTIVO GI": "GI-13-5588-2026"})
    )  # fmt: skip
    # Sin consecutivo todavía (pasa en el Excel real): no se inventa uno.
    hoja.append(_fila(INICIAL, **{"NUMERO DE FACTURA": "HUS0000900003", "CONSECUTIVO GI": None}))
    rat = libro.create_sheet("RATIFICADA")
    rat.append(RATIFICADA)
    rat.append(
        _fila(RATIFICADA, **{"FACTURA": "HUS0000900002", "CONSECUTIVO GR": "GR-29-2250-2026"})
    )
    dev = libro.create_sheet("DEVOLUCIONES")
    dev.append(DEVOLUCIONES)
    # «FECHA DE FACTURA» va antes que «NUMERO DE FACTURA»: no se confunden.
    dev.append(
        _fila(DEVOLUCIONES, **{"FECHA DE FACTURA": "2026-09-10", "NUMERO DE FACTURA":
                               "HUS0000900004", "CONSECUTIVO DEV": "DEV-13-0101-2026"})
    )  # fmt: skip
    libro.save(ruta)


def _carpeta(raiz: Path) -> Path:
    gi = raiz / "10. OCTUBRE" / "ALIANZA MEDELLIN - SAVIA SALUD" / "GI-13-5588-2026"
    (gi / "SOPORTES").mkdir(parents=True)
    (gi / "SOPORTES" / "RGI_HUS900001.pdf").write_bytes(b"%PDF-1.4 respuesta 900001")
    (gi / "SOPORTES" / "RGI_HUS777777.pdf").write_bytes(b"%PDF-1.4 otra factura")
    (gi / "CARGUE EN PLATAFORMA GI-13-5588-2026.pdf").write_bytes(b"%PDF-1.4 cargue")
    gr = raiz / "10. OCTUBRE" / "POSITIVA" / "GR-29-2250-2026"
    gr.mkdir(parents=True)
    (gr / "CARGUE EN PLATAFORMA GR-29-2250-2026.pdf").write_bytes(b"%PDF-1.4 cargue gr")
    (raiz / "10. OCTUBRE" / "ALIANZA MEDELLIN - SAVIA SALUD" / "RESPUESTA GLOSA INICIAL").mkdir()
    (raiz / "10. OCTUBRE" / "~$abierto.xlsx").write_bytes(b"")
    _excel(raiz / "10 OCTUBRE.xlsx")
    return raiz


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    r = _carpeta(tmp_path / "RESPUESTA GLOSAS (GI-GR-DEV)")
    monkeypatch.setenv("RESPUESTAS_GLOSA_RAIZ", str(r))
    monkeypatch.setenv("RESPUESTAS_GLOSA_INDICE", str(tmp_path / "indice.json"))
    enviadas.olvidar()
    yield r
    enviadas.olvidar()


# ══ 1. El número de la factura ═══════════════════════════════════════════
@pytest.mark.parametrize(
    "texto,clave",
    [
        ("HUS0000547353", "547353"),
        ("RGI_HUS547353.pdf", "547353"),
        ("hus 0000547353", "547353"),
        ("0000547353", "547353"),
        ("", ""),
    ],
)
def test_la_mesa_y_el_archivo_hablan_del_mismo_numero(texto, clave):
    assert enviadas.clave_factura(texto) == clave


# ══ 2. El índice ═════════════════════════════════════════════════════════
class TestElIndice:
    def test_la_factura_trae_su_respuesta_y_el_cargue_del_envio(self, raiz):
        enviadas.construir()
        r = enviadas.de_la_factura("HUS0000900001")
        assert r["estado"] == enviadas.CON_RESPUESTA
        nombres = {a["nombre"]: a for a in r["archivos"]}
        assert set(nombres) == {"RGI_HUS900001.pdf", "CARGUE EN PLATAFORMA GI-13-5588-2026.pdf"}
        assert nombres["RGI_HUS900001.pdf"]["por"] == "factura"
        assert nombres["CARGUE EN PLATAFORMA GI-13-5588-2026.pdf"]["por"] == "consecutivo"
        a = nombres["RGI_HUS900001.pdf"]
        assert (a["mes"], a["entidad"], a["consecutivo"]) == (
            "10. OCTUBRE",
            "ALIANZA MEDELLIN - SAVIA SALUD",
            "GI-13-5588-2026",
        )
        assert r["consecutivos"] == ["GI-13-5588-2026"] and r["propios"] == 1

    def test_el_excel_lleva_al_consecutivo_aunque_no_haya_archivo_con_su_numero(self, raiz):
        enviadas.construir()
        r = enviadas.de_la_factura("HUS0000900002")
        assert r["estado"] == enviadas.CON_RESPUESTA
        assert [a["nombre"] for a in r["archivos"]] == ["CARGUE EN PLATAFORMA GR-29-2250-2026.pdf"]
        assert r["consecutivos"] == ["GR-29-2250-2026"]

    def test_devoluciones_toma_el_numero_y_no_la_fecha(self, raiz):
        enviadas.construir()
        r = enviadas.de_la_factura("HUS0000900004")
        assert r["consecutivos"] == ["DEV-13-0101-2026"]
        assert r["estado"] == enviadas.SIN_RESPUESTA
        assert "DEV-13-0101-2026" in r["detalle"]

    def test_sin_consecutivo_en_el_excel_no_se_inventa(self, raiz):
        enviadas.construir()
        r = enviadas.de_la_factura("HUS0000900003")
        assert r["estado"] == enviadas.SIN_RESPUESTA and r["consecutivos"] == []

    def test_no_trae_lo_de_otra_factura(self, raiz):
        enviadas.construir()
        nombres = [a["nombre"] for a in enviadas.de_la_factura("HUS0000900001")["archivos"]]
        assert "RGI_HUS777777.pdf" not in nombres

    def test_se_guarda_y_se_vuelve_a_leer_de_disco(self, raiz, tmp_path):
        enviadas.construir()
        enviadas.olvidar()
        assert enviadas.de_la_factura("HUS0000900001")["cuantos"] == 2
        assert not enviadas.construyendo()  # fresco: no se recorre otra vez

    def test_la_cuenta_sin_la_lista(self, raiz):
        enviadas.construir()
        r = enviadas.de_la_factura("HUS0000900001", con_archivos=False)
        assert r["cuantos"] == 2 and r["archivos"] == []


class TestLoQueTodaviaNoSeSabe:
    def test_sin_carpeta_no_dice_que_no_se_contesto(self, tmp_path, monkeypatch):
        monkeypatch.setenv("RESPUESTAS_GLOSA_RAIZ", str(tmp_path / "no_existe"))
        monkeypatch.setenv("RESPUESTAS_GLOSA_INDICE", str(tmp_path / "indice.json"))
        enviadas.olvidar()
        r = enviadas.de_la_factura("HUS0000900001")
        assert r["estado"] == enviadas.SIN_CARPETA
        assert "NO quiere decir" in r["detalle"]

    def test_la_primera_vez_recorre_en_otro_hilo_y_no_espera(self, raiz, monkeypatch):
        lento = {"listo": False}
        real = enviadas.construir

        def construir_lento(*a, **k):
            time.sleep(0.5)
            lento["listo"] = True
            return real(*a, **k)

        monkeypatch.setattr(enviadas, "construir", construir_lento)
        inicio = time.monotonic()
        r = enviadas.de_la_factura("HUS0000900001")
        assert time.monotonic() - inicio < 0.4, "la consulta esperó el recorrido"
        assert r["estado"] == enviadas.INDEXANDO and "NO se sabe" in r["detalle"]
        for _ in range(100):
            if not enviadas.construyendo():
                break
            time.sleep(0.05)
        assert lento["listo"]
        assert enviadas.de_la_factura("HUS0000900001")["estado"] == enviadas.CON_RESPUESTA

    def test_un_indice_viejo_se_rehace_sin_esperar(self, raiz, monkeypatch):
        enviadas.construir()
        monkeypatch.setattr(enviadas, "VIGENCIA_S", -1)
        llamados = []
        monkeypatch.setattr(enviadas, "actualizar_en_segundo_plano", lambda: llamados.append(1))
        assert enviadas.de_la_factura("HUS0000900001")["estado"] == enviadas.CON_RESPUESTA
        assert llamados == [1]


class TestSoloSeSirveLoDeEsaFactura:
    def test_el_archivo_propio(self, raiz):
        enviadas.construir()
        a = enviadas.de_la_factura("HUS0000900001")["archivos"][0]
        ruta = enviadas.ruta_del_archivo("HUS0000900001", a["id"])
        assert ruta is not None and ruta.name == a["nombre"]

    def test_no_el_de_otra_factura(self, raiz):
        enviadas.construir()
        ajeno = next(
            i
            for i, x in enumerate(enviadas._indice()["archivos"])
            if x["nombre"] == "RGI_HUS777777.pdf"
        )
        assert enviadas.ruta_del_archivo("HUS0000900001", ajeno) is None

    def test_no_fuera_de_la_carpeta(self, raiz, tmp_path):
        enviadas.construir()
        indice = enviadas._indice()
        afuera = tmp_path / "secreto.pdf"
        afuera.write_bytes(b"%PDF")
        i = next(x["id"] for x in indice["archivos"] if x["nombre"] == "RGI_HUS900001.pdf")
        indice["archivos"][i]["ruta"] = str(afuera)
        assert enviadas.ruta_del_archivo("HUS0000900001", i) is None


# ══ 3. En la mesa ════════════════════════════════════════════════════════
def _mesa(cliente):  # noqa: F811
    return _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))


class TestEnLaMesa:
    def test_la_insignia_trae_la_cuenta(self, cliente, raiz):  # noqa: F811
        enviadas.construir()
        m = _mesa(cliente)
        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes").json()
        assert s["HUS0000900001"]["respuesta_glosa"]["cuantos"] == 2
        assert s["HUS0000900001"]["respuesta_glosa"]["estado"] == enviadas.CON_RESPUESTA
        # Lo de radicación sigue donde estaba.
        assert "estado" in s["HUS0000900001"]

    def test_el_detalle_trae_la_lista(self, cliente, raiz):  # noqa: F811
        enviadas.construir()
        m = _mesa(cliente)
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert {a["nombre"] for a in d["respuesta_glosa"]["archivos"]} == {
            "RGI_HUS900001.pdf",
            "CARGUE EN PLATAFORMA GI-13-5588-2026.pdf",
        }

    def test_se_abre_y_queda_en_la_auditoria(self, cliente, db, raiz):  # noqa: F811
        from app.models.db import AuditLogRecord

        enviadas.construir()
        m = _mesa(cliente)
        a = next(
            x
            for x in enviadas.de_la_factura("HUS0000900001")["archivos"]
            if x["nombre"] == "RGI_HUS900001.pdf"
        )
        r = cliente.get(
            f"/conciliaciones/mesa/{m['id']}/respuesta-glosa/archivo",
            params={"factura": "HUS0000900001", "archivo": a["id"]},
        )
        assert r.status_code == 200 and r.content == b"%PDF-1.4 respuesta 900001"
        assert r.headers["content-type"] == "application/pdf"
        acciones = [x.accion for x in db.query(AuditLogRecord).all()]
        assert "VER_RESPUESTA_GLOSA_ENVIADA" in acciones

    def test_no_abre_lo_de_una_factura_que_no_esta_en_la_mesa(self, cliente, raiz):  # noqa: F811
        enviadas.construir()
        m = _mesa(cliente)
        ajeno = next(
            x["id"] for x in enviadas._indice()["archivos"] if x["nombre"] == "RGI_HUS777777.pdf"
        )
        r = cliente.get(
            f"/conciliaciones/mesa/{m['id']}/respuesta-glosa/archivo",
            params={"factura": "HUS0000777777", "archivo": ajeno},
        )
        assert r.status_code == 404
        r = cliente.get(
            f"/conciliaciones/mesa/{m['id']}/respuesta-glosa/archivo",
            params={"factura": "HUS0000900001", "archivo": ajeno},
        )
        assert r.status_code == 404

    def test_si_la_carpeta_falla_la_mesa_sigue(self, cliente, monkeypatch):  # noqa: F811
        def revienta(*a, **k):
            raise OSError("red caída")

        monkeypatch.setattr(enviadas, "de_la_factura", revienta)
        m = _mesa(cliente)
        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes")
        assert s.status_code == 200
        assert s.json()["HUS0000900001"]["respuesta_glosa"]["estado"] == enviadas.SIN_CARPETA
        assert mesa._respuesta_enviada("HUS1")["estado"] == enviadas.SIN_CARPETA
