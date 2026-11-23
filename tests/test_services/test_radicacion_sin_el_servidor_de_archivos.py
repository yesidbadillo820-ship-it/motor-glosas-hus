"""«No se pudo mirar» no es «no hay» (18-11-2026).

Ese día el PC del motor perdió la entrada al servidor de soportes. Con el
servidor sin contestar, «Radicación y plazos» y «Radicar facturas nuevas» no se
caían, y por eso nadie lo notó, pero decían cosas que no eran ciertas:

- «Revisar soportes» mostraba la factura INCOMPLETA: «Le falta: XML de la
  factura, RIPS, CUV», y de su ZIP, que «está dañado o no es un ZIP».
- «Preparar paquete» armaba una carpeta vacía, la ponía encima del paquete
  bueno de ese día y contestaba «En Y: no hay ningún archivo con el número de
  esta factura».
- «Armar paquete» dejaba cada factura con un paquete vacío, anotado como «ya
  armado»: al volver el servidor ya no las armaba.
- «Actualizar el informe» habría armado un informe con lo que no pudo mirar, y
  con ese habría reemplazado al bueno.

Aquí el servidor es una carpeta de mentira a la que se le quita la entrada
(`tests/_servidor_caido.py`): contesta lo mismo que Windows ese día.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.core import carpetas_del_servidor
from app.services import armar_paquete as ap
from app.services import asistente_radicacion as asi
from app.services import informe_radicacion_y as inf
from app.services import paquete_radicacion as pr
from tests._servidor_caido import MENSAJE, tumbar_el_servidor
from tests.test_services import test_armar_paquete as tap
from tests.test_services.test_paquete_radicacion import (
    HOY,
    armar_servidor,
    carpeta_de,
    huellas,
    preparar,
)

WINDOWS = f"Windows contestó: {MENSAJE}."
NO_LA_ABRE = (
    f"El motor no pudo abrir la carpeta de esta factura en el servidor de soportes. {WINDOWS}"
)


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("sin_servidor"))
    yield s
    s["db"].close()


def _detalle(servidor, numero: str, **mas) -> dict:
    return asi.detalle(numero, indexer=servidor["indice"], origen=servidor["destino"], **mas)


def _doc(d: dict, nombre: str) -> dict:
    (x,) = [x for x in d["documentos"] if x["nombre"] == nombre]
    return x


class TestRevisarSoportes:
    def test_con_el_servidor_bien_dice_lo_de_siempre(self, servidor):
        d = _detalle(servidor, "HUS920001")
        assert d["paquete"]["estado"] == asi.PAQUETE_PARA_REVISAR and d["sin_mirar"] == ""
        assert {o["estado"] for o in d["obligatorios"]} == {asi.DENTRO_DEL_ZIP}

    def test_no_dice_que_falta_lo_que_no_pudo_mirar(self, servidor, monkeypatch):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        d = _detalle(servidor, "HUS920001")
        assert d["paquete"]["estado"] == asi.PAQUETE_SIN_MIRAR == "NO SE PUDO REVISAR"
        assert [(o["que"], o["estado"]) for o in d["obligatorios"]] == [
            ("XML de la factura", "NO SE PUDO MIRAR"),
            ("RIPS", "NO SE PUDO MIRAR"),
            ("CUV", "NO SE PUDO MIRAR"),
        ]
        # Nada «falta»: ni en la lista, ni en la cuenta, ni en lo pendiente.
        assert d["faltantes"] == [] and d["cuenta"]["faltantes"] == 0
        assert not any("Le falta" in p for p in d["paquete"]["pendiente"])
        assert d["sin_mirar"] == NO_LA_ABRE

    def test_lo_primero_que_se_lee_es_por_que_y_que_hacer(self, servidor, monkeypatch):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        primero = _detalle(servidor, "HUS920001")["paquete"]["pendiente"][0]
        assert primero == (
            f"{NO_LA_ABRE} Lo que se ve aquí sale de lo que el motor ya conocía: no se "
            "abrieron los archivos y no se puede decir qué falta. Vuelva a leerla cuando el "
            "servidor conteste."
        )
        # Sin la ruta del servidor ni el código del error.
        assert str(servidor["raiz"]) not in primero and "1396" not in primero

    def test_de_lo_que_no_abrio_no_dice_que_esta_danado(self, servidor, monkeypatch):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        d = _detalle(servidor, "HUS920001")
        comprimido = _doc(d, "HUS920001.zip")
        assert comprimido["estado"] == asi.CON_OBSERVACION
        assert comprimido["por_que"].endswith(asi.NO_SE_ABRIO)
        assert "dañado" not in comprimido["por_que"]
        # No queda como algo «que alguien tiene que mirar»: es volver a leer.
        assert d["cuenta"]["revision_humana"] == 0
        for o in d["obligatorios"]:
            assert o["detalle"] == (
                "No se sabe si está: el motor no pudo abrir la carpeta de la factura. Puede "
                "estar dentro de HUS920001.zip, que no se abrió."
            )

    def test_el_nombre_si_se_revisa_porque_no_necesita_el_servidor(self, servidor, monkeypatch):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        d = _detalle(servidor, "HUS920001")
        assert _doc(d, "EPI_900006037_ HUS920001.pdf")["estado"] == asi.MAL_NOMBRADO
        assert d["cuenta"]["documentos"] == 3

    def test_no_intenta_abrir_ningun_archivo(self, servidor, monkeypatch):
        """Con la red caída cada intento espera antes de fallar: no se hace."""
        tumbar_el_servidor(monkeypatch, servidor["raiz"])

        def no(*_a, **_k):
            raise AssertionError("se intentó abrir un archivo de una carpeta que no se dejó mirar")

        for nombre in (
            "comprobar_xml",
            "_leer_pequeno",
            "_dentro_del_zip",
            "_huella",
            "_mirar_pdf",
        ):
            monkeypatch.setattr(asi, nombre, no)
        d = _detalle(servidor, "HUS920005", mirar_pdf=True)
        assert d["paquete"]["estado"] == asi.PAQUETE_SIN_MIRAR
        suelto = _doc(d, "HUS920005.json")
        assert suelto["contenido_de_esta_factura"] == "" and asi.NO_SE_ABRIO in suelto["por_que"]

    def test_lo_que_el_nombre_si_deja_ver_sale_encontrado(self, servidor, monkeypatch):
        """El RIPS suelto de la 920005 está en el índice: se sabe que está,
        aunque no se haya podido abrir para ver de qué factura es."""
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        estados = {o["que"]: o["estado"] for o in _detalle(servidor, "HUS920005")["obligatorios"]}
        assert estados == {
            "XML de la factura": asi.SIN_MIRAR,
            "RIPS": asi.ENCONTRADO,
            "CUV": asi.SIN_MIRAR,
        }

    def test_el_aviso_de_la_carpeta_dice_lo_que_contesto_windows(self, servidor, monkeypatch):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        (aviso,) = _detalle(servidor, "HUS920001")["avisos"]
        assert aviso.startswith("No se pudo leer la carpeta 11. NOVIEMBRE 2026")
        assert aviso.endswith(f"HUS920001: El motor no la alcanza en este momento. {WINDOWS}")

    def test_la_red_que_no_se_encuentra_no_es_una_carpeta_borrada(self, servidor, monkeypatch):
        """A una ruta de red que no encuentra, Windows le contesta «no
        encontrado» (53), igual que a una carpeta borrada. Antes salía «Ya no
        existe: la renombraron o la movieron» y, debajo, «Le falta…»."""
        tumbar_el_servidor(
            monkeypatch,
            servidor["raiz"],
            codigo=53,
            clase=FileNotFoundError,
            errno=2,
            mensaje="No se ha encontrado la ruta de acceso de la red",
        )
        d = _detalle(servidor, "HUS920001")
        assert d["paquete"]["estado"] == asi.PAQUETE_SIN_MIRAR
        assert "Ya no existe" not in d["avisos"][0]
        assert (
            "Windows contestó: No se ha encontrado la ruta de acceso de la red." in d["avisos"][0]
        )

    def test_sin_permiso_tampoco_se_concluye_que_falta(self, servidor, monkeypatch):
        tumbar_el_servidor(
            monkeypatch,
            servidor["raiz"],
            codigo=5,
            clase=PermissionError,
            errno=13,
            mensaje="Acceso denegado",
        )
        d = _detalle(servidor, "HUS920001")
        assert d["paquete"]["estado"] == asi.PAQUETE_SIN_MIRAR
        assert "no tiene permiso sobre esa carpeta" in d["sin_mirar"]
        assert d["avisos"][0].endswith("El motor no tiene permiso para abrirla.")

    def test_la_carpeta_que_de_verdad_ya_no_esta_sigue_como_antes(self, servidor, tmp_path):
        """Una carpeta que movieron sí deja concluir: lo que tenía ya no está."""
        s = armar_servidor(tmp_path)
        try:
            shutil.rmtree(s["raiz"] / carpeta_de("ASMET SALUD", "250001", "920001"))
            d = asi.detalle("HUS920001", indexer=s["indice"], origen=s["destino"])
        finally:
            s["db"].close()
        assert d["sin_mirar"] == "" and d["paquete"]["estado"] == asi.PAQUETE_INCOMPLETO
        assert "Ya no existe" in d["avisos"][0]
        assert {o["estado"] for o in d["obligatorios"]} == {asi.FALTA}

    def test_la_que_no_tiene_archivos_avisa_que_no_alcanza_el_servidor(self, servidor, monkeypatch):
        """«En Y: no hay ningún archivo» sale del último recorrido, no de hoy."""
        assert _detalle(servidor, "HUS920011")["avisos"] == []
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        d = _detalle(servidor, "HUS920011")
        assert d["paquete"]["estado"] == asi.PAQUETE_SIN_ARCHIVOS
        assert d["avisos"] == [
            f"El motor no alcanza el servidor de soportes en este momento. {WINDOWS} Lo que se "
            "dice aquí es lo que sabía de su último recorrido."
        ]


class TestPrepararPaquete:
    def test_no_arma_un_paquete_vacio_ni_dice_que_no_hay_archivos(
        self, servidor, tmp_path, monkeypatch
    ):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        destino = tmp_path / "RADICACION"
        r = preparar(servidor, destino, "HUS920001")
        assert r["estado"] == pr.NO_SE_PREPARO
        assert r["pendiente"] == [
            f"{NO_LA_ABRE} No se armó el paquete. Vuelva a prepararlo cuando el servidor conteste."
        ]
        assert r["carpeta"] == "" and r["zip"] is None and r["documentos"] == []
        # Ni una carpeta, ni un archivo.
        assert not destino.exists() or not list(destino.rglob("*"))

    @pytest.mark.parametrize("de_nuevo", [False, True])
    def test_el_paquete_bueno_de_ese_dia_queda_como_estaba(
        self, servidor, tmp_path, monkeypatch, de_nuevo
    ):
        """Lo grave: el vacío se ponía encima del bueno, en la misma carpeta."""
        destino = tmp_path / "RADICACION"
        bueno = preparar(servidor, destino, "HUS920001")
        assert bueno["estado"] == asi.PAQUETE_COMPLETO and bueno["zip"]
        antes = huellas(destino)
        assert antes
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        r = preparar(servidor, destino, "HUS920001", de_nuevo=de_nuevo)
        assert r["estado"] == pr.NO_SE_PREPARO
        assert r["pendiente"] == [
            f"{NO_LA_ABRE} No se armó el paquete: el que ya tenía quedó como estaba. Vuelva a "
            "prepararlo cuando el servidor conteste."
        ]
        assert huellas(destino) == antes
        # Y sigue siendo el paquete de la factura.
        guardado = pr.resumen_de("HUS920001", origen=servidor["destino"], destino=destino)
        assert guardado["hay"] and guardado["estado"] == asi.PAQUETE_COMPLETO

    def test_si_se_cae_entre_la_lectura_y_la_copia_tampoco_arma(
        self, servidor, tmp_path, monkeypatch
    ):
        """La lectura salió bien y el servidor se cayó antes de copiar."""
        destino = tmp_path / "RADICACION"
        leida = _detalle(servidor, "HUS920001")
        assert leida["sin_mirar"] == ""
        monkeypatch.setattr(asi, "detalle", lambda *a, **k: leida)
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        r = preparar(servidor, destino, "HUS920001")
        assert r["estado"] == pr.NO_SE_PREPARO
        assert r["pendiente"] == [
            "El motor no alcanza la carpeta de esta factura en el servidor de soportes. "
            f"{WINDOWS} No se armó su paquete: si ya tenía uno, quedó como estaba."
        ]
        assert not list(destino.rglob("HUS920001*"))

    def test_varias_de_una_vez_cada_una_dice_por_que(self, servidor, tmp_path, monkeypatch):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        r = pr.preparar(
            ["HUS920001", "HUS920002"],
            indexer=servidor["indice"],
            origen=servidor["destino"],
            destino=tmp_path / "RADICACION",
            hoy=HOY,
            raiz_net22=str(servidor["net22"]),
        )
        assert (r["pedidas"], r["no_preparadas"], r["sin_archivos"], r["con_zip"]) == (2, 2, 0, 0)
        assert all(f["pendiente"][0].startswith(NO_LA_ABRE) for f in r["facturas"])

    def test_la_que_no_tiene_archivos_lleva_el_aviso_del_servidor(
        self, servidor, tmp_path, monkeypatch
    ):
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        r = preparar(servidor, tmp_path / "RADICACION", "HUS920011")
        assert r["estado"] == asi.PAQUETE_SIN_ARCHIVOS
        assert r["avisos"][0].startswith("El motor no alcanza el servidor de soportes")

    def test_con_el_servidor_de_vuelta_se_prepara_normal(self, servidor, tmp_path, monkeypatch):
        destino = tmp_path / "RADICACION"
        with monkeypatch.context() as m:
            tumbar_el_servidor(m, servidor["raiz"])
            assert preparar(servidor, destino, "HUS920001")["estado"] == pr.NO_SE_PREPARO
        r = preparar(servidor, destino, "HUS920001")
        assert r["estado"] == asi.PAQUETE_COMPLETO and r["zip"]


@pytest.fixture
def paso2(tmp_path, monkeypatch):
    """Tres facturas LISTAS de COOSALUD, con su ZIP en net22 y un soporte en Y:."""
    y, net22, destino = tmp_path / "Y", tmp_path / "net22", tmp_path / "RADICACION"
    monkeypatch.setattr(ap, "_raices_de_origen", lambda raiz: [str(y), str(net22), raiz])
    monkeypatch.setattr(ap, "carpeta_de_soportes", lambda: str(y))
    filas = []
    for i, n in enumerate(("571114", "571117", "571119"), 1):
        tap._zip_net22(net22, n, dia=f"0{i}")
        filas.append(tap._fila(n, tap._y(y, n, {f"HEV_{tap.NIT}_HUS{n}.pdf": f"historia {n}"})))
    contenido = {"generado_en": "2026-11-04T15:41:00", "filas": filas}

    def armar(avance=lambda _t: None, **mas):
        return ap.armar(
            "COOSALUD",
            "2026-11",
            avance,
            hoy=tap.HOY,
            destino=destino,
            raiz_net22=str(net22),
            contenido=contenido,
            **mas,
        )

    return {"y": y, "destino": destino, "dia": destino / "COOSALUD" / "2026-11-04", "armar": armar}


class TestArmarPaqueteDelPaso2:
    def test_con_el_servidor_caido_no_arma_ninguno_y_lo_dice(self, paso2, monkeypatch):
        tumbar_el_servidor(monkeypatch, paso2["y"])
        with pytest.raises(carpetas_del_servidor.SinServidor) as e:
            paso2["armar"]()
        assert str(e.value) == (
            f"El motor no alcanza el servidor de soportes en este momento. {WINDOWS} No se "
            "armó ningún paquete: los que ya había quedaron como estaban. Vuelva a oprimir "
            "«Armar paquete» cuando el servidor conteste."
        )
        # Ni la carpeta del día vacía, ni una lista sin paquetes.
        assert not paso2["dia"].exists()

    def test_no_quedan_anotadas_como_ya_armadas(self, paso2, monkeypatch):
        """Antes quedaba el paquete vacío con su anotación, y al volver el
        servidor el motor decía «ya tienen su paquete armado» y no las armaba."""
        with monkeypatch.context() as m:
            tumbar_el_servidor(m, paso2["y"])
            with pytest.raises(carpetas_del_servidor.SinServidor):
                paso2["armar"]()
        r = paso2["armar"]()
        assert (r["armadas"], r["ya_estaban"], r["revisar"]) == (3, 0, 0)
        for n in ("571114", "571117", "571119"):
            assert (paso2["dia"] / f"HUS{n}" / f"HEV_{tap.NIT}_HUS{n}.pdf").is_file()

    def test_armar_de_nuevo_no_pisa_los_paquetes_buenos(self, paso2, monkeypatch):
        assert paso2["armar"]()["armadas"] == 3
        antes = huellas(paso2["destino"])
        tumbar_el_servidor(monkeypatch, paso2["y"])
        with pytest.raises(carpetas_del_servidor.SinServidor):
            paso2["armar"](de_nuevo=True)
        assert huellas(paso2["destino"]) == antes

    def test_si_se_cae_a_la_mitad_dice_cuantas_faltaron(self, paso2, monkeypatch):
        def avance(texto: str) -> None:
            if texto.startswith("Armando 2 de 3"):
                tumbar_el_servidor(monkeypatch, paso2["y"])

        r = paso2["armar"](avance)
        assert (r["armadas"], r["revisar"]) == (1, 0)
        assert r["mensaje"] == (
            f"El servidor de soportes dejó de contestar: 2 de las 3 no se armaron. {WINDOWS} "
            "Vuelva a oprimir «Armar paquete» cuando conteste: se arman solo las que faltan."
        )
        # La que sí se armó quedó entera y está en la lista del radicador.
        assert sorted(p.name for p in paso2["dia"].iterdir() if p.is_dir()) == [
            "HUS571114",
            ap.CARPETA_DEL_MOTOR,
        ]
        assert Path(r["lista"]).is_file()
        # Nada a medias de la segunda.
        assert not list(paso2["dia"].glob("*.armando"))

    def test_despues_de_la_caida_arma_solo_las_que_faltaban(self, paso2, monkeypatch):
        with monkeypatch.context() as m:

            def avance(texto: str) -> None:
                if texto.startswith("Armando 2 de 3"):
                    tumbar_el_servidor(m, paso2["y"])

            assert paso2["armar"](avance)["armadas"] == 1
        r = paso2["armar"]()
        assert (r["armadas"], r["ya_estaban"], r["mensaje"]) == (2, 1, "")

    def test_una_sola_carpeta_que_no_se_deja_abrir_no_detiene_a_las_demas(self, paso2, monkeypatch):
        """La carpeta de soportes contesta: es esa factura, no el servidor."""
        una = next(p for p in paso2["y"].rglob("HUS571117") if p.is_dir())
        tumbar_el_servidor(monkeypatch, una)
        r = paso2["armar"]()
        # La que no se armó no cuenta como armada (antes sí contaba).
        assert (r["armadas"], r["revisar"], r["mensaje"]) == (2, 1, "")
        assert not (paso2["dia"] / "HUS571117").exists()

    def test_si_se_cae_mientras_copia_no_reemplaza_al_paquete_que_habia(
        self, paso2, monkeypatch, tmp_path
    ):
        """El servidor contesta al empezar y se cae a la mitad de la copia."""
        assert paso2["armar"]()["armadas"] == 3
        antes = huellas(paso2["destino"])
        fila = tap._fila("571114", [str(p) for p in (paso2["y"]).rglob("HEV_*HUS571114.pdf")])
        real, veces = ap._que_y_deje_mirar, []

        def se_cae_despues_de_mirar(f: dict) -> None:
            veces.append(1)
            real(f)
            if len(veces) == 1:
                tumbar_el_servidor(monkeypatch, paso2["y"])

        monkeypatch.setattr(ap, "_que_y_deje_mirar", se_cae_despues_de_mirar)
        with pytest.raises(carpetas_del_servidor.SinServidor):
            ap.armar_factura(fila, paso2["dia"], str(tmp_path / "net22"), {}, de_nuevo=True)
        assert len(veces) == 2  # se volvió a preguntar antes de dejar el paquete
        assert huellas(paso2["destino"]) == antes
        assert not list(paso2["dia"].glob("*.armando"))

    def test_un_archivo_que_ya_no_esta_no_es_el_servidor(self, paso2, tmp_path):
        """Un soporte que movieron sale como siempre: REVISAR, con su porqué."""
        fila = tap._fila("571114", [str(paso2["y"] / "no_esta" / "HEV_x_HUS571114.pdf")])
        r = ap.armar_factura(fila, paso2["dia"], str(tmp_path / "net22"), {})
        assert r["estado"] == ap.REVISAR
        assert any("no se pudo copiar de Y:" in f for f in r["faltantes"])


class TestElInformeDeY:
    def _armar(self, servidor, **mas) -> dict:
        indice = servidor["indice"]
        return inf.armar_informe(
            servidor["db"],
            list(indice.todas_las_entradas()),
            str(servidor["raiz"]),
            indice.stats(),
            True,
            hoy=HOY,
            **mas,
        )

    def test_no_arranca_si_el_servidor_no_contesta(self, servidor, tmp_path, monkeypatch):
        informes = tmp_path / "informes"
        monkeypatch.setattr(inf, "carpeta_informes", lambda: informes)
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        with pytest.raises(inf.SinServidor) as e:
            inf.generar(servidor["db"], servidor["indice"], True)
        assert str(e.value) == (
            "El motor no alcanza el servidor de soportes en este momento, así que el informe "
            f"no se actualizó: sigue valiendo el anterior. {WINDOWS} Vuelva a oprimir "
            "«Actualizar el informe» cuando el servidor conteste."
        )
        # No se escribió nada: ni el Excel ni las cifras de la pantalla.
        assert not informes.exists() or not list(informes.rglob("*"))

    def test_el_detalle_guardado_de_antes_sigue_ahi(self, servidor, tmp_path, monkeypatch):
        antes = servidor["destino"].read_bytes()
        monkeypatch.setattr(inf, "carpeta_informes", lambda: tmp_path / "informes")
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        with pytest.raises(inf.SinServidor):
            inf.generar(servidor["db"], servidor["indice"], True)
        assert servidor["destino"].read_bytes() == antes

    def test_si_se_cae_a_la_mitad_del_recorrido_tampoco_se_arma(self, servidor, monkeypatch):
        def avance(texto: str) -> None:
            if texto.startswith("Revisando los nombres de los soportes en"):
                tumbar_el_servidor(monkeypatch, servidor["raiz"])

        with pytest.raises(inf.SinServidor, match="el informe no se actualizó"):
            self._armar(servidor, avance=avance)

    def test_una_carpeta_suelta_que_no_se_deja_leer_no_detiene_el_informe(
        self, servidor, monkeypatch
    ):
        """Pasó de verdad el 08-10 con una carpeta de COMFAORIENTE: el informe
        sale, y la carpeta va en su lista con el motivo."""
        una = servidor["raiz"] / carpeta_de("ASMET SALUD", "250001", "920001")
        tumbar_el_servidor(monkeypatch, una)
        datos = self._armar(servidor)
        assert datos["resumen"]["carpetas_ilegibles"] == 1
        (ilegible,) = datos["ilegibles"]
        assert f"El motor no la alcanza en este momento. {WINDOWS}" in str(ilegible)

    def test_con_el_servidor_bien_el_informe_sale_como_siempre(self, servidor):
        datos = self._armar(servidor)
        assert datos["resumen"]["carpetas_ilegibles"] == 0 and datos["resumen"]["facturas"] > 0

    def test_sin_revisar_carpetas_no_se_le_pregunta_al_servidor(self, servidor, monkeypatch):
        """El informe rápido sale del índice: no necesita el servidor."""
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        indice = servidor["indice"]
        datos = inf.armar_informe(
            servidor["db"],
            list(indice.todas_las_entradas()),
            str(servidor["raiz"]),
            indice.stats(),
            False,
            hoy=HOY,
        )
        assert datos["resumen"]["facturas"] > 0

    def test_las_notificaciones_dicen_por_que_no_se_leyeron(self, tmp_path, monkeypatch):
        carpeta = tmp_path / "notificaciones"
        carpeta.mkdir()
        tumbar_el_servidor(monkeypatch, carpeta)
        _notif, meta = inf.leer_notificaciones(str(carpeta))
        assert meta["leida"] is False and meta["motivo"] == (
            f"El motor no alcanza la carpeta de las notificaciones en este momento. {WINDOWS}"
        )

    def test_las_notificaciones_que_no_existen_dicen_lo_de_siempre(self, tmp_path):
        _notif, meta = inf.leer_notificaciones(str(tmp_path / "no_hay"))
        assert meta["motivo"] == "No se encontró la carpeta (¿el motor tiene acceso a ella?)."


class TestLaEvidenciaDelEnvio:
    def test_el_envio_que_no_se_deja_leer_dice_lo_que_contesto_windows(self, servidor, monkeypatch):
        from app.services import evidencia_radicacion as ev

        envio = str(servidor["raiz"] / Path(carpeta_de("SANITAS", "250010", "920010")).parent)
        tumbar_el_servidor(monkeypatch, servidor["raiz"])
        nombres, ilegibles = ev.listar_envios([envio])
        assert not nombres
        assert ilegibles[envio] == f"El motor no la alcanza en este momento. {WINDOWS}"
