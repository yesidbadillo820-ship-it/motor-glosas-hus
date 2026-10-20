"""Las rutas de las mallas de la entidad (19-10-2026).

· «Abrir mesa en pantalla» con las mallas: la mesa abre ya llena, lista para
  descargar el acta. Sin mallas, todo sigue igual que antes.
· «Completar con las mallas de la entidad»: lo mismo sobre una mesa abierta.
· Los errores se dicen claro: ningún archivo, nada que sea una malla, un .zip
  muy grande, mesa cerrada, mesa que no existe.

Los datos son inventados (ver `tests/test_services/test_mallas_conciliacion_entidad.py`).
"""

from __future__ import annotations

from pathlib import Path

from app.models.db import MESA_CERRADA, MesaConciliacionRecord
from app.services import mallas_conciliacion_entidad as mallas
from app.services import mesa_conciliacion as mesa_svc
from app.services.acta_conciliacion_excel import leer_acta
from tests.test_api.test_mesa_conciliacion import (  # noqa: F401
    ENCABEZADO,
    _eps,
    _lista,
    cliente,
    db,
)
from tests.test_services.test_mallas_conciliacion_entidad import (
    FA0603,
    SO0801,
    Glosa,
    Renglon,
    _levanta_todo,
    _malla,
    _zip,
)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _archivos_de_la_mesa():
    return {
        "facturas": ("l.xlsx", _lista("HUS0000900001", "HUS0000900002")),
        "archivo_eps": (
            "e.xlsx",
            _eps(("HUS0000900001", "FA0603", 50_000), ("HUS0000900002", "SO0801", 30_000)),
        ),
    }


def _mallas_de_prueba():
    parcial = Renglon(
        factura=900002,
        bloques={"FINANCIERA": Glosa(SO0801, 30_000, 10_000, 20_000, "mayor valor")},
    )
    return [
        ("mallas", ("RAD 1 DE 2025_RTA.xlsx", _malla(_levanta_todo(900001)), XLSX)),
        ("mallas", ("RAD 2 DE 2025_RTA.xlsx", _malla(parcial), XLSX)),
    ]


def _abrir(c, mallas_=None):
    archivos = list(_archivos_de_la_mesa().items()) + list(mallas_ or [])
    return c.post("/conciliaciones/mesa/abrir", files=archivos, data=ENCABEZADO)


def _por_factura(m: dict) -> dict:
    return {x["factura"]: x for x in m["lineas"]}


class TestAbrirConLasMallas:
    def test_sin_mallas_todo_sigue_igual(self, cliente):  # noqa: F811
        r = _abrir(cliente)
        assert r.status_code == 201, r.text
        m = r.json()
        assert "mallas" not in m
        assert all(
            (x["acepta_ips"], x["levanta_entidad"], x["ratificado"]) == (0, 0, 0)
            for x in m["lineas"]
        )

    def test_con_mallas_la_mesa_abre_llena_y_el_acta_sale_lista(self, cliente):  # noqa: F811
        r = _abrir(cliente, _mallas_de_prueba())
        assert r.status_code == 201, r.text
        m = r.json()
        assert m["mallas"]["aplicadas"] == 2
        assert m["mallas"]["totales_aplicado"] == {
            "acepta_ips": 10_000,
            "levanta_entidad": 70_000,
            "ratificado": 0,
        }
        lineas = _por_factura(m)
        uno, dos = lineas["HUS0000900001"], lineas["HUS0000900002"]
        assert (uno["levanta_entidad"], uno["texto_conciliacion"]) == (
            50_000,
            mesa_svc.FRASE_EPS_LEVANTA,
        )
        assert (dos["acepta_ips"], dos["levanta_entidad"], dos["pendiente"]) == (10_000, 20_000, 0)
        assert dos["texto_conciliacion"].startswith(
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $10.000 POR "
            "CONCEPTO DE, MAYOR VALOR."
        )
        assert m["resumen"]["pendiente"] == 0

        acta = leer_acta(cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx").content)
        textos = {x.factura: x.texto_conciliacion for x in acta.lineas}
        assert textos["HUS0000900001"] == mesa_svc.FRASE_EPS_LEVANTA

    def test_si_nada_es_malla_no_se_abre_la_mesa(self, cliente, db):  # noqa: F811
        r = _abrir(cliente, [("mallas", ("RAD 9.pdf", b"%PDF-1.4", "application/pdf"))])
        assert r.status_code == 422
        assert "Ninguno de los archivos" in r.json()["detail"]
        assert db.query(MesaConciliacionRecord).count() == 0


class TestCompletarConLasMallas:
    def _mesa(self, c) -> dict:
        r = _abrir(c)
        assert r.status_code == 201, r.text
        return r.json()

    def test_llena_la_mesa_abierta(self, cliente):  # noqa: F811
        m = self._mesa(cliente)
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas", files=_mallas_de_prueba()
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["archivos_leidos"], d["decisiones"], d["aplicadas"]) == (2, 2, 2)
        assert _por_factura(d["mesa"])["HUS0000900001"]["levanta_entidad"] == 50_000

    def test_con_un_zip_de_carpetas(self, cliente):  # noqa: F811
        m = self._mesa(cliente)
        contenido = _zip(
            {
                "RAD 1 DE 2025 ok/RAD 1 DE 2025_RTA.xlsx": _malla(_levanta_todo(900001)),
                "RAD 1 DE 2025 ok/RAD 1 DE 2025.pdf": b"%PDF-1.4",
            }
        )
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas",
            files=[("mallas", ("MALLAS.zip", contenido, "application/zip"))],
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["aplicadas"], d["saltados"], d["total_sin_malla"]) == (1, 1, 1)

    def test_sin_archivos(self, cliente):  # noqa: F811
        m = self._mesa(cliente)
        r = cliente.post(f"/conciliaciones/mesa/{m['id']}/completar-con-mallas")
        assert r.status_code == 422
        assert "No llegó ningún archivo" in r.json()["detail"]

    def test_un_zip_muy_grande(self, cliente, monkeypatch):  # noqa: F811
        m = self._mesa(cliente)
        monkeypatch.setattr(mallas, "MAX_BYTES_ZIP", 50)
        contenido = _zip({"a.xlsx": _malla(_levanta_todo())})
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas",
            files=[("mallas", ("GRANDE.zip", contenido, "application/zip"))],
        )
        assert r.status_code == 413
        assert "Súbalo en partes" in r.json()["detail"]

    def test_mesa_cerrada(self, cliente, db):  # noqa: F811
        m = self._mesa(cliente)
        db.query(MesaConciliacionRecord).filter_by(id=m["id"]).update({"estado": MESA_CERRADA})
        db.commit()
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas", files=_mallas_de_prueba()
        )
        assert r.status_code == 409

    def test_mesa_que_no_existe(self, cliente):  # noqa: F811
        r = cliente.post("/conciliaciones/mesa/999/completar-con-mallas", files=_mallas_de_prueba())
        assert r.status_code == 404

    def test_lo_que_no_cuadra_vuelve_para_revisar(self, cliente):  # noqa: F811
        m = self._mesa(cliente)
        de_mas = Renglon(
            factura=900001,
            bloques={"FINANCIERA": Glosa(FA0603, 50_000, 30_000, 30_000, "X")},
        )
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas",
            files=[("mallas", ("RAD 1.xlsx", _malla(de_mas), XLSX))],
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert (d["aplicadas"], d["total_revisar"]) == (0, 1)
        assert "pasa de lo glosado" in d["revisar"][0]["motivo"]


class TestLaPantalla:
    """La casilla 3 de «Armar el acta» y el botón de la mesa."""

    HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )

    def _funcion(self, nombre: str) -> str:
        i = self.HTML.index(f"function {nombre}(")
        fin = self.HTML.find("\nfunction ", i + 1)
        return self.HTML[i:fin]

    def test_la_casilla_3_acepta_una_carpeta_o_archivos(self):
        assert 'id="armar-mallas-carpeta" webkitdirectory' in self.HTML
        assert 'id="armar-mallas-archivos" accept=".xlsx,.xlsm,.xls,.zip" multiple' in self.HTML
        assert "3 · Trabajo de conciliación de la entidad (opcional)" in self.HTML

    def test_de_una_carpeta_no_se_suben_los_pdf(self):
        filtro = self._funcion("mallasDeLaLista")
        assert "xlsx|xlsm|xls|zip" in filtro and "~$" in filtro

    def test_abrir_la_mesa_manda_las_mallas(self):
        cuerpo = self._funcion("mesaAbrir")
        assert "mallasAlFormulario(fd, ARMAR_MALLAS)" in cuerpo
        assert "mesaMostrarParteMallas(MESA.mallas)" in cuerpo
        assert "fd.append('mallas'" in self._funcion("mallasAlFormulario")

    def test_el_boton_de_la_mesa_llama_la_ruta_nueva(self):
        assert "Completar con las mallas de la entidad" in self.HTML
        cuerpo = self._funcion("mesaCompletarConMallas")
        assert "'/conciliaciones/mesa/' + MESA.id + '/completar-con-mallas'" in cuerpo
        assert "auto-error" in cuerpo and "auto-corriendo" in cuerpo

    def test_el_parte_muestra_la_plata_con_el_formato_unico(self):
        parte = self._funcion("mesaParteMallasHtml")
        assert "fmtCOP(ap.acepta_ips" in parte and "fmtCOP(ap.levanta_entidad" in parte
        assert "fmtCOP(ap.ratificado" in parte
        assert "toLocaleString" not in parte
        assert "sds-estado" in parte


class TestLoQueEncontroLaRevision:
    """19-10-2026: un solo tope para todo el envío, la lectura fuera del hilo
    del motor y la pantalla que muestra todo lo que hay que revisar."""

    def _mesa(self, c) -> dict:
        r = _abrir(c)
        assert r.status_code == 201, r.text
        return r.json()

    def test_el_tope_es_de_todo_lo_que_se_sube_de_una_vez(self, cliente, monkeypatch):  # noqa: F811
        m = self._mesa(cliente)
        libro = _malla(_levanta_todo(900001))
        monkeypatch.setattr(mallas, "MAX_TOTAL_ENVIO", len(libro) + 10)
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas",
            files=[("mallas", ("a.xlsx", libro, XLSX)), ("mallas", ("b.xlsx", libro, XLSX))],
        )
        assert r.status_code == 413
        assert "de una vez" in r.json()["detail"]

    def test_las_mallas_se_leen_fuera_del_hilo_del_motor(self, cliente, monkeypatch):  # noqa: F811
        """Abrir cien libros tarda: en el hilo del motor, todas las demás
        pantallas (y los bots) se quedaban esperando hasta que terminara."""
        import asyncio

        donde: list[str] = []
        leer = mallas.leer_mallas

        def espia(archivos):
            try:
                asyncio.get_running_loop()
                donde.append("en el hilo del motor")
            except RuntimeError:
                donde.append("en otro hilo")
            return leer(archivos)

        monkeypatch.setattr(mallas, "leer_mallas", espia)
        m = self._mesa(cliente)
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-mallas", files=_mallas_de_prueba()
        )
        assert r.status_code == 200, r.text
        assert donde == ["en otro hilo"]


class TestLaPantallaDespuesDeLaRevision:
    HTML = TestLaPantalla.HTML
    _funcion = TestLaPantalla._funcion

    def test_soltar_una_carpeta_entra_en_ella(self):
        """Arrastrar la carpeta «RESPUESTA PARA ACTA OK 30 MALLAS» decía «ahí
        no había ningún Excel»: dataTransfer.files trae la carpeta sin lo de
        adentro."""
        soltar = self._funcion("armarMallasSoltar")
        assert "webkitGetAsEntry" in soltar and "isDirectory" in soltar
        recorrer = self._funcion("mallasDeLasEntradas")
        assert "createReader" in recorrer and "readEntries" in recorrer
        assert "_rutaMalla" in self._funcion("mallasAlFormulario")

    def test_armar_y_descargar_no_ignora_las_mallas_en_silencio(self):
        assert "if(ARMAR_MALLAS.length)" in self._funcion("armarDescargar")
        assert "MALLAS_SOLO_EN_LA_MESA" in self._funcion("armarDescargar")
        assert "MALLAS_SOLO_EN_LA_MESA" in self._funcion("armarVer")

    def test_el_parte_muestra_lo_que_decidio_la_entidad_y_toda_la_lista(self):
        parte = self._funcion("mesaParteMallasHtml")
        assert "fmtCOP(x.acepta_ips" in parte and "fmtCOP(x.sin_conciliar" in parte
        assert "glosa(x) + laMalla(x)" in parte
        assert "d.repetidas" in parte and "x.avisos" in parte
        lista = self._funcion("mesaListaDelParte")
        assert "<details>" in lista and "restantes" in lista
