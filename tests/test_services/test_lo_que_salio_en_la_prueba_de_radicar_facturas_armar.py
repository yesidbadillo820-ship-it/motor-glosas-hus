"""Lo que salió en la prueba y error de «Radicar facturas nuevas» (10-11-2026):
los pasos 2 y 3 (`app/services/armar_paquete.py` y `radicar_marcas.py`).

Yesid, 11-11-2026: «Sigue con todos los arreglos».

- 1 · al armar otro día se armaban otra vez las mismas facturas, y también las
  que el radicador ya había marcado radicadas: el que trabajara con la carpeta
  del día radicaba dos veces;
- 2 · se armaba lo que el informe viejo decía «LISTA», aunque hoy ya hubiera
  pasado los 22 días hábiles;
- 3 · un solo armado para todo el motor, sin decir de quién; la lista que se
  bajaba era «la del último armado», de la entidad que fuera;
- 4 · lo armado antes, en la carpeta del nombre viejo de la entidad, se tiene
  que seguir viendo;
- 6 · la lista para el radicador escondía lo que había que revisar;
- 8 · dentro de la carpeta que el radicador sube quedaba un archivo del motor.

Todo con carpetas inventadas en una temporal: ni Y:, ni net22, ni D:.
"""

from __future__ import annotations

import json
import os
import time
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import RadicacionFacturaMarcaRecord as Marca
from app.services import armar_paquete as ap
from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf
from app.services import radicar_marcas as rm
from tests.test_services import test_armar_paquete as _base

entorno = _base.entorno
_fila, _y, _zip_net22, NIT = _base._fila, _base._y, _base._zip_net22, _base.NIT
HOY = date(2026, 11, 4)
OTRO_DIA = date(2026, 11, 5)
COOSALUD_DE_HOY = "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    yield s
    s.close()


@pytest.fixture(autouse=True)
def sin_armado_corriendo():
    libre = dict(
        estado="LIBRE",
        avance="",
        resultado=None,
        error=None,
        inicio=None,
        fin=None,
        quien=None,
        entidad=None,
        mes=None,
    )
    ap._ESTADO.update(libre)
    yield
    ap._ESTADO.update(libre)


def _contenido(filas: list[dict], **extra) -> dict:
    return {"generado_en": "2026-11-04T15:41:00", "filas": filas, "radicadas": {}} | extra


def _dos_listas(entorno) -> dict:
    _zip_net22(entorno["net22"], "571114")
    _zip_net22(entorno["net22"], "571117", dia="02")
    return _contenido(
        [
            _fila("571114", _y(entorno["y"], "571114", {f"HEV_{NIT}_HUS571114.pdf": "h"})),
            _fila("571117", []),
        ]
    )


def _armar(entorno, contenido, hoy=HOY, entidad="COOSALUD", mes="2026-11", **mas) -> dict:
    return ap.armar(
        entidad,
        mes,
        hoy=hoy,
        destino=entorno["destino"],
        raiz_net22=str(entorno["net22"]),
        contenido=contenido,
        **mas,
    )


def _hojas(ruta) -> dict[str, list[list]]:
    libro = load_workbook(ruta)
    return {h.title: [list(f) for f in h.iter_rows(values_only=True)] for h in libro}


def _paquete_viejo(base: Path, entidad: str, dia: str, factura: str, **extra) -> Path:
    """Como quedaban hasta el 10-11-2026: con su `_ARMADO.json` adentro."""
    c = base / ap.sanitizar(entidad) / dia / factura
    c.mkdir(parents=True)
    (c / f"{factura}.pdf").write_text("%PDF", encoding="utf-8")
    m = {
        "factura": factura,
        "entidad": entidad,
        "valor": 100000.0,
        "f_factura": "2026-10-01",
        "estado": ap.ARMADA,
        "archivos": [{"nombre": f"{factura}.pdf", "origen": "ZIP de net22", "bytes": 4}],
        "faltantes": [],
        "notas": [],
    } | extra
    (c / ap.MANIFIESTO).write_text(json.dumps(m), encoding="utf-8")
    return c


class TestLoAnotadoVaFueraDeLaCarpetaDeLaFactura:
    """El menor de la prueba: dentro de la carpeta de cada factura quedaba
    `_ARMADO.json`, y la lista dice «el radicador sube cada carpeta»."""

    def test_la_carpeta_de_la_factura_solo_trae_soportes(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        de_y = _y(entorno["y"], "571114", {f"HEV_{NIT}_HUS571114.pdf": "h", "HUS571114.json": "{}"})
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        ap.armar_factura(_fila("571114", de_y), dia, str(entorno["net22"]), {})
        adentro = {p.name for p in (dia / "HUS571114").iterdir()}
        assert ap.MANIFIESTO not in adentro
        assert not any(n.startswith("_") for n in adentro), adentro
        anotado = json.loads((dia / ap.CARPETA_DEL_MOTOR / "HUS571114.json").read_text("utf-8"))
        assert anotado["estado"] == ap.ARMADA and anotado["mes"] == "2026-11"
        assert {a["nombre"] for a in anotado["archivos"]} == adentro
        # Lo que no se copió queda dicho archivo por archivo, para la lista.
        assert anotado["omitidos"] == [
            {
                "nombre": "HUS571114.json",
                "origen": "Y:",
                "motivo": "no se copió; el ZIP de net22 ya trae lo de la DIAN, el RIPS y el CUV",
            }
        ]
        assert ap.CARPETA_DEL_MOTOR == "_MOTOR_NO_SUBIR"  # el nombre lo dice

    def test_lo_armado_antes_se_sigue_leyendo_donde_esta(self, entorno):
        base = entorno["destino"]
        _paquete_viejo(base, "COOSALUD", "2026-11-03", "HUS571114")
        dia = base / "COOSALUD" / "2026-11-03"
        assert ap.leer_manifiesto(dia, "HUS571114")["factura"] == "HUS571114"
        assert ap.armadas("COOSALUD", base) == {"571114": "2026-11-03"}
        assert [p["factura"] for p in ap.paquetes_armados("COOSALUD", base)] == ["HUS571114"]
        # Y el paso 2, ese mismo día, no lo arma encima.
        r = ap.armar_factura(_fila("571114", []), dia, str(entorno["net22"]), {})
        assert r["estado"] == ap.YA_ESTABA
        assert (dia / "HUS571114" / ap.MANIFIESTO).is_file()

    def test_la_carpeta_que_quedo_sin_anotar_se_arma_de_nuevo(self, entorno):
        """Si se corta entre dejar la carpeta y anotarla, la próxima vez se arma."""
        _zip_net22(entorno["net22"], "571114")
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        (dia / "HUS571114").mkdir(parents=True)
        (dia / "HUS571114" / "a_medias.txt").write_text("x", encoding="utf-8")
        assert ap.leer_manifiesto(dia, "HUS571114") is None
        assert ap.armadas("COOSALUD", entorno["destino"]) == {}
        r = ap.armar_factura(_fila("571114", []), dia, str(entorno["net22"]), {})
        assert r["estado"] == ap.ARMADA
        assert not (dia / "HUS571114" / "a_medias.txt").exists()
        assert ap.armadas("COOSALUD", entorno["destino"]) == {"571114": "2026-11-04"}

    def test_lo_anotado_sin_su_carpeta_no_cuenta_como_armado(self, entorno):
        """Si alguien borra la carpeta de la factura a mano, ya no está armada."""
        _zip_net22(entorno["net22"], "571114")
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        ap.armar_factura(_fila("571114", []), dia, str(entorno["net22"]), {})
        import shutil

        shutil.rmtree(dia / "HUS571114")
        assert ap.leer_manifiesto(dia, "HUS571114") is None
        assert ap.armadas("COOSALUD", entorno["destino"]) == {}
        assert ap.paquetes_armados("COOSALUD", entorno["destino"]) == []


class TestNoSeArmaDosVeces:
    """Lo que no cuadra 1. En la prueba: armar «como si fuera otro día» dio
    «ARMADAS 2: carpetas nuevas», con las mismas dos facturas."""

    def test_otro_dia_no_repite_lo_que_ya_tiene_paquete(self, entorno):
        contenido = _dos_listas(entorno)
        primero = _armar(entorno, contenido)
        assert (primero["armadas"], primero["ya_estaban"]) == (2, 0)
        segundo = _armar(entorno, contenido, hoy=OTRO_DIA)
        assert (segundo["facturas"], segundo["armadas"], segundo["ya_estaban"]) == (2, 0, 2)
        assert segundo["lista"] is None
        assert segundo["mensaje"] == (
            "No se armó nada nuevo: de las 2 LISTAS, 2 ya tienen su paquete armado."
        )
        # Ni siquiera se crea la carpeta del día.
        assert sorted(d.name for d in (entorno["destino"] / "COOSALUD").iterdir()) == ["2026-11-04"]

    def test_solo_se_arma_la_que_falta(self, entorno):
        contenido = _dos_listas(entorno)
        _armar(entorno, contenido)
        _zip_net22(entorno["net22"], "571118", dia="03")
        contenido["filas"].append(_fila("571118", []))
        r = _armar(entorno, contenido, hoy=OTRO_DIA)
        assert (r["facturas"], r["armadas"], r["ya_estaban"]) == (3, 1, 2)
        dia = entorno["destino"] / "COOSALUD" / "2026-11-05"
        assert sorted(p.name for p in dia.iterdir() if p.name.startswith("HUS")) == ["HUS571118"]
        # La lista de ese día trae lo de ese día, que es lo nuevo.
        assert [f[1] for f in _hojas(r["lista"])["LISTA"][3:]] == ["HUS571118"]

    def test_la_que_el_radicador_ya_marco_no_se_arma(self, entorno):
        contenido = _dos_listas(entorno)
        r = _armar(entorno, contenido, marcadas={"571114"})
        assert (r["facturas"], r["armadas"], r["marcadas"]) == (2, 1, 1)
        dia = entorno["destino"] / "COOSALUD" / "2026-11-04"
        assert not (dia / "HUS571114").exists() and (dia / "HUS571117").is_dir()

    def test_volver_a_armar_deja_el_paquete_nuevo_en_la_carpeta_de_hoy(self, entorno):
        """Para cuando Facturación corrigió algo: la casilla de la pantalla."""
        contenido = _dos_listas(entorno)
        _armar(entorno, contenido)
        r = _armar(entorno, contenido, hoy=OTRO_DIA, de_nuevo=True)
        assert (r["armadas"], r["ya_estaban"]) == (2, 0)
        por_factura = {p["factura"]: p for p in ap.paquetes_armados("COOSALUD", entorno["destino"])}
        assert {p["armado"] for p in por_factura.values()} == {"2026-11-05"}
        # El de antes queda donde estaba: no se borra nada de otro día.
        assert (entorno["destino"] / "COOSALUD" / "2026-11-04" / "HUS571114").is_dir()

    def test_volver_a_armar_el_mismo_dia_trae_lo_corregido(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        de_y = _y(entorno["y"], "571114", {f"HEV_{NIT}_HUS571114.pdf": "con error"})
        contenido = _contenido([_fila("571114", de_y)])
        _armar(entorno, contenido)
        copia = entorno["destino"] / "COOSALUD" / "2026-11-04" / "HUS571114" / Path(de_y[0]).name
        assert copia.read_text(encoding="utf-8") == "con error"
        Path(de_y[0]).write_text("corregido", encoding="utf-8")
        assert _armar(entorno, contenido)["armadas"] == 0  # sin la casilla no se toca
        assert copia.read_text(encoding="utf-8") == "con error"
        r = _armar(entorno, contenido, de_nuevo=True)
        assert (r["armadas"], r["ya_estaban"]) == (1, 0)
        assert copia.read_text(encoding="utf-8") == "corregido"

    def test_volver_a_armar_tampoco_arma_la_marcada(self, entorno):
        contenido = _dos_listas(entorno)
        _armar(entorno, contenido)
        r = _armar(entorno, contenido, hoy=OTRO_DIA, de_nuevo=True, marcadas={"571114"})
        assert (r["armadas"], r["marcadas"]) == (1, 1)
        assert not (entorno["destino"] / "COOSALUD" / "2026-11-05" / "HUS571114").exists()

    @pytest.mark.parametrize(
        "marcadas,mensaje",
        [
            (
                {"571114"},
                "No se armó nada nuevo: de las 2 LISTAS, 1 ya tiene su paquete armado y "
                "1 ya está marcada como radicada.",
            ),
            (
                {"571114", "571117"},
                "No se armó nada nuevo: de las 2 LISTAS, 2 ya están marcadas como radicadas.",
            ),
        ],
    )
    def test_dice_por_que_no_armo_nada(self, entorno, marcadas, mensaje):
        contenido = _dos_listas(entorno)
        _armar(entorno, contenido)
        assert _armar(entorno, contenido, hoy=OTRO_DIA, marcadas=marcadas)["mensaje"] == mensaje

    def test_con_una_sola_lista_el_mensaje_va_en_singular(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        contenido = _contenido([_fila("571114", [])])
        _armar(entorno, contenido)
        assert _armar(entorno, contenido, hoy=OTRO_DIA)["mensaje"] == (
            "No se armó nada nuevo: de la LISTA, 1 ya tiene su paquete armado."
        )

    def test_solo_arma_la_que_esta_lista_hoy(self, entorno):
        """Lo que no cuadra 2: el informe del 26-10 decía «LISTA · 13 días
        hábiles»; el 10-11 ya lleva 23 y la entidad la puede devolver (DE56)."""
        _zip_net22(entorno["net22"], "571114", dia="06")
        vieja = _fila("571114", []) | {
            "f_factura": "2026-10-06",
            "dias_desde_factura": 13,
            "situacion": inf.ESTADO_PENDIENTE,
            "motivos": [],
        }
        contenido = _contenido([vieja], generado_en="2026-10-26T08:00:00")
        el_26 = _armar(entorno, contenido, hoy=date(2026, 10, 26))
        assert el_26["armadas"] == 1
        otra = _contenido([vieja | {"factura": "HUS571115"}], generado_en="2026-10-26T08:00:00")
        el_10 = _armar(entorno, otra, hoy=date(2026, 11, 10))
        assert (el_10["facturas"], el_10["armadas"]) == (0, 0)
        assert el_10["mensaje"].startswith("No hay facturas LISTAS")


class TestLaListaParaElRadicador:
    """Lo que no cuadra 6."""

    def test_que_mirar_lleva_solo_lo_que_hay_que_mirar(self, entorno):
        _zip_net22(entorno["net22"], "571114")
        _zip_net22(entorno["net22"], "571117", dia="02")
        normal = _y(
            entorno["y"],
            "571114",
            {f"HEV_{NIT}_HUS571114.pdf": "h", "HUS571114.xml": "<x/>", "HUS571114.json": "{}"},
        )
        con_aviso = _y(
            entorno["y"], "571117", {"HUS571117.pdf": "historia clínica", "HUS571117.json": "{}"}
        )
        r = _armar(entorno, _contenido([_fila("571114", normal), _fila("571117", con_aviso)]))
        hojas = _hojas(r["lista"])
        cabeza = hojas["LISTA"][2]
        que_mirar = cabeza.index("Qué mirar")
        filas = {f[1]: f for f in hojas["LISTA"][3:]}
        # Antes: tres renglones de «no se copió…» en TODAS, y el aviso en la mitad.
        assert filas["HUS571114"][que_mirar] in (None, "")
        estado = cabeza.index("Estado")
        assert filas["HUS571114"][estado] == "ARMADA"
        assert filas["HUS571117"][estado] == "REVISAR"
        assert filas["HUS571117"][que_mirar] == (
            "HUS571117.pdf viene en el ZIP de net22 y en Y: con distinto contenido; "
            "el de Y: quedó como HUS571117__de_Y.pdf"
        )
        # Lo normal no se pierde: va en ARCHIVOS, archivo por archivo.
        assert hojas["ARCHIVOS"][0] == [
            "Factura",
            "Archivo",
            "De dónde salió",
            "Tamaño (bytes)",
            "Qué pasó",
        ]
        de_la_normal = [f for f in hojas["ARCHIVOS"] if f[0] == "HUS571114"]
        assert ["HUS571114", f"HEV_{NIT}_HUS571114.pdf", "Y:", 1, "Copiado"] in de_la_normal
        no_van = sorted(f[1] for f in de_la_normal if str(f[4]).startswith("No va en la carpeta"))
        assert no_van == ["HUS571114.json", "HUS571114.xml"]
        leame = " ".join(str(f[0]) for f in hojas["LEAME"])
        assert "«_MOTOR_NO_SUBIR»" in leame and "no se sube a ninguna entidad" in leame

    def test_trae_todos_los_paquetes_del_dia_aunque_se_armen_en_dos_tandas(self, entorno):
        """Armar dos meses el mismo día dejaba la lista con el último: el
        archivo se llama igual y se pisaba."""
        _zip_net22(entorno["net22"], "571114")
        _zip_net22(entorno["net22"], "571117", dia="02")
        contenido = _contenido([_fila("571114", []), _fila("571117", []) | {"mes": "2026-10"}])
        de_noviembre = _armar(entorno, contenido)
        de_octubre = _armar(entorno, contenido, mes="2026-10")
        assert de_noviembre["lista"] == de_octubre["lista"]
        hojas = _hojas(de_octubre["lista"])
        assert hojas["LISTA"][0][0] == "Lista para radicar · COOSALUD · armada el 2026-11-04"
        mes = hojas["LISTA"][2].index("Mes")
        assert [(f[1], f[mes]) for f in hojas["LISTA"][3:]] == [
            ("HUS571114", "NOVIEMBRE 2026"),
            ("HUS571117", "OCTUBRE 2026"),
        ]

    def test_la_que_ya_estaba_armada_conserva_su_revisar(self, entorno):
        """Al armar otra vez el mismo día, el estado pasaba de «REVISAR» a «YA
        ESTABA ARMADA» y el contador decía «REVISAR 0»."""
        _zip_net22(entorno["net22"], "571117", dia="02")
        con_aviso = _y(entorno["y"], "571117", {"HUS571117.pdf": "historia clínica"})
        contenido = _contenido([_fila("571117", con_aviso)])
        assert _armar(entorno, contenido)["revisar"] == 1
        _zip_net22(entorno["net22"], "571114")
        contenido["filas"].append(_fila("571114", []))
        r = _armar(entorno, contenido)
        assert (r["armadas"], r["ya_estaban"], r["revisar"]) == (1, 1, 1)
        lista = _hojas(r["lista"])["LISTA"]
        estado = lista[2].index("Estado")
        estados = {f[1]: f[estado] for f in lista[3:]}
        assert estados == {"HUS571114": "ARMADA", "HUS571117": "REVISAR"}

    def test_un_paquete_de_antes_lleva_sus_notas_a_la_hoja_de_archivos(self, entorno):
        dia = entorno["destino"] / "COOSALUD" / "2026-11-03"
        _paquete_viejo(
            entorno["destino"],
            "COOSALUD",
            "2026-11-03",
            "HUS571114",
            notas=["HUS571114.json (Y:): no se copió; el ZIP de net22 ya trae lo de la DIAN"],
        )
        lista = ap.escribir_lista(dia, "COOSALUD", "", ap.paquetes_del_dia(dia))
        hojas = _hojas(lista)
        cabeza = hojas["LISTA"][2]
        fila = hojas["LISTA"][3]
        assert fila[cabeza.index("Estado")] == "ARMADA"
        assert fila[cabeza.index("Qué mirar")] in (None, "")
        assert hojas["ARCHIVOS"][-1][4] == (
            "No va en la carpeta: HUS571114.json (Y:): no se copió; el ZIP de net22 ya trae "
            "lo de la DIAN"
        )


class TestUnSoloArmadoALaVez:
    """Lo que no cuadra 3: a dos pedidos a la vez el motor les contestaba a los
    dos «Armando… COOSALUD», y el segundo no arrancaba sin decirlo."""

    def _corriendo(self):
        ap._ESTADO.update(
            estado="ARMANDO",
            avance="Armando 411 de 1500: HUS960411…",
            inicio="2026-11-10T10:15:02",
            quien="Karin Radicadora",
            entidad="COOSALUD",
            mes="2026-11",
        )

    def test_al_segundo_se_le_dice_quien_esta_armando_y_que(self, monkeypatch):
        self._corriendo()
        monkeypatch.setattr(ap.threading, "Thread", lambda **_k: pytest.fail("no debe arrancar"))
        with pytest.raises(ap.Ocupado) as e:
            ap.iniciar("NUEVA EPS", "2026-11", "Otra Persona")
        assert str(e.value) == (
            "Ahora mismo se está armando el paquete de COOSALUD (NOVIEMBRE 2026), que pidió "
            "Karin Radicadora a las 10:15. El de NUEVA EPS no arrancó: espere a que ese termine "
            "y vuelva a oprimir el botón."
        )
        # El que está corriendo sigue siendo el de la primera persona.
        assert ap.estado_actual()["entidad"] == "COOSALUD"

    def test_otro_mes_de_la_misma_entidad_tambien_espera(self):
        self._corriendo()
        with pytest.raises(ap.Ocupado):
            ap.iniciar("COOSALUD", "2026-10", "Otra Persona")

    def test_el_mismo_pedido_dos_veces_no_arranca_dos(self, monkeypatch):
        self._corriendo()
        monkeypatch.setattr(ap.threading, "Thread", lambda **_k: pytest.fail("no debe arrancar"))
        e = ap.iniciar("coosalud", "2026-11", "Karin Radicadora")
        assert (e["estado"], e["avance"]) == ("ARMANDO", "Armando 411 de 1500: HUS960411…")

    def test_libre_arranca_y_anota_de_quien_es(self, monkeypatch):
        pedido = {}

        def armar(entidad, mes, avance, marcadas=(), de_nuevo=False):
            pedido.update(entidad=entidad, mes=mes, marcadas=set(marcadas), de_nuevo=de_nuevo)
            return {"entidad": entidad, "mes": mes, "armadas": 0}

        monkeypatch.setattr(ap, "armar", armar)
        e = ap.iniciar("COOSALUD", "2026-11", "Karin Radicadora", {"571114"}, True)
        assert (e["quien"], e["entidad"], e["mes"]) == ("Karin Radicadora", "COOSALUD", "2026-11")
        for _ in range(200):
            if ap.estado_actual()["estado"] != "ARMANDO":
                break
            time.sleep(0.01)
        fin = ap.estado_actual()
        assert fin["estado"] == "LISTO" and fin["quien"] == "Karin Radicadora"
        assert pedido == {
            "entidad": "COOSALUD",
            "mes": "2026-11",
            "marcadas": {"571114"},
            "de_nuevo": True,
        }


class TestLaListaSeBajaPorEntidad:
    """Lo que no cuadra 3: «Bajar la lista» le bajó a administración, con
    COOSALUD escogida, la lista de la entidad que acababa de armar el gestor."""

    def test_la_mas_nueva_de_esa_entidad(self, entorno):
        contenido = _dos_listas(entorno)
        contenido["filas"][1]["entidad"] = "NUEVA EPS"
        de_coosalud = _armar(entorno, contenido)
        de_nueva = _armar(entorno, contenido, entidad="NUEVA EPS")
        base = entorno["destino"]
        assert ap.lista_de("COOSALUD", base) == Path(de_coosalud["lista"])
        assert ap.lista_de("NUEVA EPS", base) == Path(de_nueva["lista"])
        assert ap.lista_de("COOSALUD", base).name == "LISTA_PARA_RADICAR_COOSALUD_2026-11-04.xlsx"
        assert ap.lista_de("OTRA", base) is None
        assert ap.lista_de("PILOTO", base) is None
        # Otro día, otra lista: se baja la más nueva.
        _zip_net22(entorno["net22"], "571118", dia="03")
        contenido["filas"].append(_fila("571118", []))
        del_5 = _armar(entorno, contenido, hoy=OTRO_DIA)
        assert ap.lista_de("COOSALUD", base) == Path(del_5["lista"])

    def test_el_paso_3_dice_cual_es_la_lista_de_la_entidad(self, entorno, db):
        contenido = _dos_listas(entorno)
        _armar(entorno, contenido)
        v = rm.vista(db, "COOSALUD", contenido, entorno["destino"])
        assert v["lista"] == {
            "nombre": "LISTA_PARA_RADICAR_COOSALUD_2026-11-04.xlsx",
            "fecha": "2026-11-04",
        }
        assert rm.vista(db, "NUEVA EPS", contenido, entorno["destino"])["lista"] is None


class TestLoArmadoConElNombreViejoDeLaEntidad:
    """Lo que no cuadra 4, por el otro lado: la entidad ahora lleva el nombre
    de su NIT, y lo que se armó antes está en la carpeta del nombre de Y:."""

    @pytest.fixture
    def viejo(self, entorno):
        base = entorno["destino"]
        _paquete_viejo(base, "COOSALUD", "2026-11-03", "HUS571114")
        contenido = _contenido(
            [_fila("571114", []) | {"entidad": COOSALUD_DE_HOY}],
            alias={"COOSALUD": COOSALUD_DE_HOY, "COOSALUD EPS (DGH)": COOSALUD_DE_HOY},
        )
        return base, contenido

    def test_las_carpetas_de_la_entidad_son_la_de_hoy_y_las_viejas(self, viejo):
        base, contenido = viejo
        alias = contenido["alias"]
        assert [c.name for c in ap.carpetas_de(COOSALUD_DE_HOY, base, alias)] == ["COOSALUD"]
        (base / ap.sanitizar(COOSALUD_DE_HOY)).mkdir()
        (base / "NUEVA EPS").mkdir()
        (base / "PILOTO" / "COOSALUD").mkdir(parents=True)
        nombres = [c.name for c in ap.carpetas_de(COOSALUD_DE_HOY, base, alias)]
        # Primero la del nombre de hoy (sin el punto final: Windows no lo acepta).
        assert nombres == ["COOSALUD ENTIDAD PROMOTORA DE SALUD S.A", "COOSALUD"]
        assert ap.carpetas_de(COOSALUD_DE_HOY, base) == [
            base / nombres[0]
        ]  # sin los nombres viejos

    def test_el_paso_1_y_el_paso_3_ven_lo_armado_antes(self, viejo, db):
        base, contenido = viejo
        assert rm.trabajo(db, contenido, "", base) == {"571114": {"armado": "2026-11-03"}}
        v = rm.vista(db, COOSALUD_DE_HOY, contenido, base)
        assert [f["factura"] for f in v["filas"]] == ["HUS571114"]
        # Y si llega el nombre viejo (un enlace de antes), es la misma entidad.
        assert rm.vista(db, "COOSALUD", contenido, base)["entidad"] == COOSALUD_DE_HOY
        # La pantalla dice dónde están de verdad: en la carpeta del nombre viejo.
        assert v["carpeta"] == str(base / "COOSALUD")
        # Cuando ya hay carpeta con el nombre de hoy, esa es la que se dice.
        (base / ap.sanitizar(COOSALUD_DE_HOY)).mkdir()
        de_hoy = rm.vista(db, COOSALUD_DE_HOY, contenido, base)
        assert de_hoy["carpeta"] == str(base / ap.sanitizar(COOSALUD_DE_HOY))
        # Sin ningún paquete, la que se va a usar.
        assert rm.vista(db, "NUEVA EPS", contenido, base)["carpeta"] == str(base / "NUEVA EPS")

    def test_el_paso_2_no_lo_arma_otra_vez(self, viejo, entorno):
        base, contenido = viejo
        _zip_net22(entorno["net22"], "571114")
        r = _armar(entorno, contenido, entidad=COOSALUD_DE_HOY)
        assert (r["armadas"], r["ya_estaban"]) == (0, 1)
        assert not (base / ap.sanitizar(COOSALUD_DE_HOY)).exists()

    def test_se_puede_marcar_y_queda_dicho_donde_esta_el_paquete(self, viejo, db):
        base, contenido = viejo
        r = rm.marcar(
            db, COOSALUD_DE_HOY, ["HUS571114"], HOY, quien="r@hus", hoy=HOY, base=base,
            contenido=contenido,
        )  # fmt: skip
        assert r["marcadas"] == ["HUS571114"]
        marca = db.query(Marca).one()
        assert marca.paquete == "COOSALUD\\2026-11-03\\HUS571114"
        assert marca.entidad == COOSALUD_DE_HOY


class TestElTrabajoYaHecho:
    """De dónde saca el paso 1 lo que ya se armó y lo que ya se marcó."""

    def test_el_paquete_y_la_marca_de_cada_factura(self, entorno, db):
        contenido = _dos_listas(entorno)
        contenido["filas"].append(_fila("571120", []))
        _armar(entorno, contenido)  # arma las tres… la 571120 sin ZIP
        base = entorno["destino"]
        rm.marcar(
            db, "COOSALUD", ["HUS571114"], HOY, "RAD-7", quien="r@hus", hoy=HOY, base=base,
            contenido=contenido,
        )  # fmt: skip
        assert rm.trabajo(db, contenido, "COOSALUD", base) == {
            "571114": {
                "armado": "2026-11-04",
                "marca": {"fecha": "2026-11-04", "radicado": "RAD-7"},
            },
            "571117": {"armado": "2026-11-04"},
            "571120": {"armado": "2026-11-04"},
        }
        assert rm.marcadas(db, contenido, "COOSALUD", "2026-11") == {"571114"}
        assert rm.marcadas(db, contenido, "COOSALUD", "2026-10") == set()
        # Con eso, el paso 1 ya no las muestra como listas por armar.
        r = rf.revisar(
            contenido, "COOSALUD", "2026-11", dia=HOY, trabajo=rm.trabajo(db, contenido, "", base)
        )
        assert {f["factura"]: f["grupo"] for f in r["filas"]} == {
            "HUS571114": "marcada",
            "HUS571117": "armada",
            "HUS571120": "armada",
        }
        assert r["totales"]["listas"] == 0

    def test_la_marca_quitada_deja_de_contar(self, entorno, db):
        contenido = _dos_listas(entorno)
        _armar(entorno, contenido)
        base = entorno["destino"]
        rm.marcar(
            db, "COOSALUD", ["HUS571114"], HOY, quien="r@hus", hoy=HOY, base=base,
            contenido=contenido,
        )  # fmt: skip
        rm.quitar_marca(db, db.query(Marca).one().id, "r@hus", "se marcó la que no era")
        assert rm.trabajo(db, contenido, "", base)["571114"] == {"armado": "2026-11-04"}
        assert rm.marcadas(db, contenido, "COOSALUD", "2026-11") == set()

    def test_solo_trae_lo_de_las_facturas_del_informe(self, entorno, db):
        """Los paquetes de facturas que el informe ya no tiene por radicar no
        entran: el paso 1 no pregunta por ellas."""
        base = entorno["destino"]
        _paquete_viejo(base, "COOSALUD", "2026-11-03", "HUS571114")
        _paquete_viejo(base, "COOSALUD", "2026-11-03", "HUS999999")
        contenido = _contenido([_fila("571114", [])])
        assert rm.trabajo(db, contenido, "", base) == {"571114": {"armado": "2026-11-03"}}
        assert rm.trabajo(db, None, "", base) == {}


class TestLasCarpetasDeDiasPasadosNoSeVuelvenAListar:
    """Para que el paso 1 siga abriendo rápido con meses de paquetes armados."""

    @pytest.fixture
    def dia_viejo(self, entorno, monkeypatch):
        base = entorno["destino"]
        _paquete_viejo(base, "COOSALUD", "2026-10-01", "HUS571114")
        dia = base / "COOSALUD" / "2026-10-01"
        hace_rato = time.time() - 60
        os.utime(dia, (hace_rato, hace_rato))
        veces = []
        de_verdad = ap._listar_armados
        monkeypatch.setattr(ap, "_listar_armados", lambda d: veces.append(d) or de_verdad(d))
        ap._DIAS_LEIDOS.clear()
        return base, dia, veces

    def test_la_que_no_cambio_se_lista_una_sola_vez(self, dia_viejo):
        base, _dia, veces = dia_viejo
        for _ in range(3):
            assert ap.armadas("COOSALUD", base) == {"571114": "2026-10-01"}
        assert len(veces) == 1

    def test_si_le_llega_un_paquete_se_vuelve_a_listar(self, dia_viejo):
        base, _dia, veces = dia_viejo
        assert ap.armadas("COOSALUD", base) == {"571114": "2026-10-01"}
        _paquete_viejo(base, "COOSALUD", "2026-10-01", "HUS571115")
        assert ap.armadas("COOSALUD", base) == {"571114": "2026-10-01", "571115": "2026-10-01"}
        assert len(veces) == 2

    def test_si_le_borran_un_paquete_tambien(self, dia_viejo):
        import shutil

        base, dia, _veces = dia_viejo
        assert ap.armadas("COOSALUD", base) == {"571114": "2026-10-01"}
        shutil.rmtree(dia / "HUS571114")
        assert ap.armadas("COOSALUD", base) == {}

    def test_la_recien_tocada_no_se_guarda(self, entorno, monkeypatch):
        """El reloj de Windows avanza de a 15 ms: dos cambios seguidos pueden
        quedar con la misma hora, y lo guardado quedaría viejo."""
        base = entorno["destino"]
        _paquete_viejo(base, "COOSALUD", "2026-11-04", "HUS571114")
        veces = []
        de_verdad = ap._listar_armados
        monkeypatch.setattr(ap, "_listar_armados", lambda d: veces.append(d) or de_verdad(d))
        ap._DIAS_LEIDOS.clear()
        ap.armadas("COOSALUD", base)
        ap.armadas("COOSALUD", base)
        assert len(veces) == 2 and ap._DIAS_LEIDOS == {}
