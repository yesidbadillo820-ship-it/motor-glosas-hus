"""Lo que salió en la prueba y error de «Radicar facturas nuevas» (10-11-2026).

Yesid, 11-11-2026: «Sigue con todos los arreglos». Aquí, lo del paso 1
(`app/services/radicar_facturas.py`):

- 4 · la misma entidad salía dos veces en el selector: con el nombre de la
  carpeta de Y: las facturas que estaban allá y con el del DGH o el del NIT las
  que no habían llegado;
- 2 · con un informe viejo, los días hábiles y el «LISTA» quedaban congelados;
- 1 · lo que ya tenía paquete o marca de radicada seguía saliendo «LISTA»;
- 5 · con más de 3.000 facturas no había cómo ver las demás;
- 8 · las cuentas del selector no eran las de lo escogido.

Datos inventados. Los NIT de COOSALUD y de NUEVA EPS son los de la ficha de
entidades del repositorio; el 900000012 no está en ella.
"""

from __future__ import annotations

import io
from datetime import date

import pytest
from openpyxl import load_workbook

from app.services import informe_radicacion_y as inf
from app.services import radicar_facturas as rf

COOSALUD = "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."
NUEVA = "NUEVA EMPRESA PROMOTORA DE SALUD S.A."
NIT_COOSALUD = "900226715"
NIT_NUEVA = "900156264"
NIT_FUERA_DE_LA_FICHA = "900000012"
HOY = date(2026, 11, 10)


def _en_y(numero: str, **campos) -> dict:
    """Una factura pendiente en la carpeta de Facturación, como la deja el informe."""
    carpeta = campos.pop("carpeta", "COOSALUD")
    dgh = campos.pop("dgh", "")
    return {
        "factura": f"HUS{numero}",
        "estado_radicacion": inf.ESTADO_PENDIENTE,
        "veredicto": inf.LISTA_PARA_RADICAR,
        "mes": "NOVIEMBRE 2026",
        "entidad_carpeta": carpeta,
        "entidad_dgh": dgh,
        # Como en el informe: el del DGH; sin él, el de la carpeta.
        "entidad": dgh or carpeta,
        "entidad_xml": "",
        "nit_comprador": "",
        "nit_dgh": "",
        "valor": 100_000.0,
        "f_factura": date(2026, 11, 3),
        "dias_desde_factura": 5,
    } | campos


def _sin_llegar(numero: str, **campos) -> dict:
    """Una factura expedida en net22 que no tiene carpeta en Y:."""
    return {
        "factura": f"HUS{numero}",
        "estado": inf.ESTADO_SIN_LLEGAR,
        "entidad": campos.get("entidad_dgh") or campos.get("entidad_xml") or "",
        "entidad_dgh": "",
        "entidad_xml": "",
        "nit_comprador": "",
        "nit_dgh": "",
        "veredicto": "FACTURACIÓN NO HA DEJADO SUS SOPORTES EN Y:",
        "f_expedicion": date(2026, 11, 6),
        "dias_desde_factura": 2,
        "valor_xml": 50_000.0,
    } | campos


def _nombres(datos: dict) -> dict[str, str]:
    return {f["factura"]: f["entidad"] for f in rf.filas_por_radicar(datos)}


class TestCadaEntidadSaleUnaSolaVez:
    """Lo que no cuadra 4."""

    def test_la_carpeta_el_dgh_y_el_nit_son_la_misma_entidad(self):
        """Como en la prueba: «COOSALUD · 6» y «COOSALUD ENTIDAD PROMOTORA DE
        SALUD S.A. · 1» eran la misma, y al escoger una no salía la otra."""
        datos = {
            "facturas": [
                # En Y: y en net22: trae el NIT del XML.
                _en_y("950001", nit_comprador=NIT_COOSALUD, entidad_xml=COOSALUD),
                # En Y: y en el DGH, que la nombra a su manera, con su NIT.
                _en_y("950002", dgh="COOSALUD EPS SUBSIDIADO", nit_dgh=NIT_COOSALUD),
            ],
            "sin_llegar_a_y": [
                _sin_llegar("950010", nit_comprador=NIT_COOSALUD, entidad_xml=COOSALUD)
            ],
        }
        assert set(_nombres(datos).values()) == {COOSALUD}
        guardado = {"filas": rf.filas_por_radicar(datos)}
        assert [e["nombre"] for e in rf.opciones(guardado, dia=HOY)["entidades"]] == [COOSALUD]
        assert rf.revisar(guardado, COOSALUD, dia=HOY)["totales"]["facturas"] == 3

    def test_el_nit_del_dgh_con_puntos_y_digito_de_verificacion(self):
        datos = {"facturas": [_en_y("950002", dgh="COOSALUD EPS", nit_dgh="900.226.715-9")]}
        assert _nombres(datos) == {"HUS950002": COOSALUD}

    def test_sin_nit_toma_el_de_su_carpeta_si_esa_carpeta_es_de_un_solo_nit(self):
        """La que no está en net22 ni en el DGH solo trae el nombre de la carpeta."""
        datos = {
            "facturas": [
                _en_y("950001", nit_comprador=NIT_COOSALUD, entidad_xml=COOSALUD),
                _en_y("950011"),  # sin NIT: carpeta «COOSALUD»
            ]
        }
        assert _nombres(datos)["HUS950011"] == COOSALUD

    def test_una_carpeta_con_facturas_de_dos_nit_no_se_le_pega_a_ninguna(self):
        """Juntar por parecido sería radicar una factura donde no es: si la
        carpeta trae facturas de dos entidades, la que no tiene NIT se queda
        con el nombre de su carpeta."""
        datos = {
            "facturas": [
                _en_y("1", carpeta="SOAT", nit_comprador=NIT_COOSALUD, entidad_xml=COOSALUD),
                _en_y("2", carpeta="SOAT", nit_comprador=NIT_NUEVA, entidad_xml=NUEVA),
                _en_y("3", carpeta="SOAT"),
            ]
        }
        assert _nombres(datos) == {"HUS1": COOSALUD, "HUS2": NUEVA, "HUS3": "SOAT"}

    def test_dos_nombres_parecidos_con_nit_distinto_siguen_siendo_dos(self):
        datos = {
            "facturas": [
                _en_y("1", carpeta="ASEGURADORA UNO", nit_dgh="900000012", dgh="ASEGURADORA UNO"),
                _en_y("2", carpeta="ASEGURADORA UNO SOAT", nit_dgh="900000013", dgh="ASEGURADORA"),
            ]
        }
        assert len(set(_nombres(datos).values())) == 2

    def test_con_nit_que_no_esta_en_la_ficha_manda_el_nombre_del_dgh(self):
        datos = {
            "facturas": [
                _en_y(
                    "1",
                    carpeta="FICTICIA",
                    dgh="ENTIDAD FICTICIA S.A.",
                    nit_dgh=NIT_FUERA_DE_LA_FICHA,
                ),
                _en_y(
                    "2",
                    carpeta="FICTICIA",
                    nit_comprador=NIT_FUERA_DE_LA_FICHA,
                    entidad_xml="Entidad Ficticia SA",
                ),
            ]
        }
        assert set(_nombres(datos).values()) == {"ENTIDAD FICTICIA S.A."}

    def test_sin_nada_mas_queda_el_nombre_de_siempre(self):
        """Un informe sin net22 y sin NIT en el DGH: nada cambia."""
        datos = {"facturas": [_en_y("1", carpeta="NUEVA EPS", dgh="NUEVA EPS")]}
        assert _nombres(datos) == {"HUS1": "NUEVA EPS"}
        assert rf._filas_y_alias(datos)[1] == {}

    def test_guarda_los_nombres_viejos_para_encontrar_lo_que_ya_se_armo(self, tmp_path):
        datos = {
            "facturas": [
                _en_y(
                    "950001",
                    dgh="COOSALUD EPS SUBSIDIADO",
                    nit_dgh=NIT_COOSALUD,
                    nit_comprador=NIT_COOSALUD,
                    entidad_xml=COOSALUD,
                )
            ]
        }
        destino = tmp_path / "revisar.json"
        rf.guardar(datos, destino)
        contenido = rf.leer(destino)
        assert contenido["alias"] == {"COOSALUD": COOSALUD, "COOSALUD EPS SUBSIDIADO": COOSALUD}
        # Un enlace o una carpeta con el nombre viejo llevan al de hoy.
        assert rf.nombre_unico("coosalud", contenido) == COOSALUD
        assert rf.nombre_unico("Coosalud EPS subsidiado", contenido) == COOSALUD
        assert rf.nombre_unico("OTRA", contenido) == "OTRA"
        assert rf.revisar(contenido, "COOSALUD", dia=HOY)["entidad"] == COOSALUD
        assert rf.revisar(contenido, "COOSALUD", dia=HOY)["totales"]["facturas"] == 1

    def test_un_nombre_que_sigue_siendo_de_una_entidad_no_es_alias_de_otra(self):
        """Si «SOAT» sigue en el selector (la factura sin NIT), no puede llevar
        a otra entidad."""
        datos = {
            "facturas": [
                _en_y("1", carpeta="SOAT", nit_comprador=NIT_COOSALUD, entidad_xml=COOSALUD),
                _en_y("2", carpeta="SOAT", nit_comprador=NIT_NUEVA, entidad_xml=NUEVA),
                _en_y("3", carpeta="SOAT"),
            ]
        }
        assert "SOAT" not in rf._filas_y_alias(datos)[1]


def _fila(numero: str, **campos) -> dict:
    """Una fila como queda guardada en `revisar.json`."""
    return {
        "factura": f"HUS{numero}",
        "entidad": "COOSALUD",
        "mes": "2026-11",
        "estado": rf.LISTA,
        "motivos": [],
        "situacion": inf.ESTADO_PENDIENTE,
        "donde": "En Y:, en la carpeta de Facturación de NOVIEMBRE 2026",
        "valor": 100_000.0,
        "f_factura": "2026-11-03",
        "dias_desde_factura": 5,
    } | campos


class TestLosDiasHabilesSeCuentanAHoy:
    """Lo que no cuadra 2: con un informe de dos semanas, la factura que ya
    había pasado los 22 días hábiles seguía saliendo «LISTA · a tiempo»."""

    def test_la_que_ya_paso_de_22_deja_de_estar_lista(self):
        # El 26-10 llevaba 13 días hábiles (del 6-10); al 10-11, 23.
        vieja = _fila("1", f_factura="2026-10-06", dias_desde_factura=13)
        hoy = rf.al_dia(vieja, HOY)
        assert hoy["dias_desde_factura"] == 23
        assert hoy["estado"] == rf.NO_LISTA
        assert hoy["motivos"] == [
            "PASARON 23 DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver por DE56 "
            "(más de 22 días hábiles)"
        ]
        # La fila guardada no se toca: es la del informe.
        assert (vieja["estado"], vieja["dias_desde_factura"]) == (rf.LISTA, 13)

    def test_la_que_sigue_a_tiempo_solo_cambia_el_numero(self):
        f = rf.al_dia(_fila("1", f_factura="2026-10-20", dias_desde_factura=4), HOY)
        assert (f["estado"], f["dias_desde_factura"], f["motivos"]) == (rf.LISTA, 14, [])

    def test_exactamente_22_todavia_esta_a_tiempo(self):
        # Del 1-10 al 4-11 son 22 días hábiles (festivos del 12-10 y del 2-11).
        f = rf.al_dia(_fila("1", f_factura="2026-10-01", dias_desde_factura=10), date(2026, 11, 4))
        assert (f["dias_desde_factura"], f["estado"]) == (22, rf.LISTA)
        f = rf.al_dia(_fila("1", f_factura="2026-10-01", dias_desde_factura=10), date(2026, 11, 5))
        assert (f["dias_desde_factura"], f["estado"]) == (23, rf.NO_LISTA)

    def test_el_numero_del_motivo_tambien_se_actualiza(self):
        f = _fila(
            "1",
            estado=rf.NO_LISTA,
            f_factura="2026-09-01",
            dias_desde_factura=38,
            motivos=[
                "PASARON 38 DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver por DE56 "
                "(más de 22 días hábiles)",
                "LE FALTA: RIPS",
            ],
        )
        hoy = rf.al_dia(f, HOY)
        assert hoy["dias_desde_factura"] == 48
        assert hoy["motivos"][0].startswith("PASARON 48 DÍAS HÁBILES")
        assert hoy["motivos"][1:] == ["LE FALTA: RIPS"]

    def test_el_motivo_de_los_dias_va_despues_del_soporte_medico(self):
        """En el mismo orden del informe (`veredicto_antes_de_radicar`)."""
        f = _fila(
            "1",
            estado=rf.NO_LISTA,
            situacion=inf.ESTADO_CON_INCONVENIENTES,
            f_factura="2026-10-06",
            dias_desde_factura=13,
            motivos=[inf.FALTA_SOPORTE_MEDICO, "LE FALTA: CUV"],
        )
        motivos = rf.al_dia(f, HOY)["motivos"]
        assert motivos[0] == inf.FALTA_SOPORTE_MEDICO
        assert motivos[1].startswith("PASARON 23 DÍAS HÁBILES")
        assert motivos[2] == "LE FALTA: CUV"

    def test_a_la_que_le_falta_algo_no_la_vuelve_lista(self):
        f = _fila("1", estado=rf.NO_LISTA, motivos=["LE FALTA: XML de la factura"])
        hoy = rf.al_dia(f, HOY)
        assert (hoy["estado"], hoy["motivos"]) == (rf.NO_LISTA, ["LE FALTA: XML de la factura"])
        assert hoy["dias_desde_factura"] == 5  # del 3-11 al 10-11

    def test_donde_el_informe_no_conto_no_se_cuenta(self):
        """Sin fecha, o donde el informe no lleva días (fuera de las carpetas
        de mes), la fila queda como está."""
        sin_fecha = _fila("1", f_factura=None, dias_desde_factura=None, motivos=["nota"])
        assert rf.al_dia(sin_fecha, HOY) is sin_fecha
        sin_conteo = _fila("2", estado=rf.NO_LISTA, dias_desde_factura=None, motivos=["x"])
        assert rf.al_dia(sin_conteo, HOY) is sin_conteo

    def test_la_pantalla_y_el_selector_usan_los_dias_de_hoy(self):
        contenido = {
            "generado_en": "2026-10-26T08:00:00",
            "filas": [
                _fila("1", f_factura="2026-10-06", dias_desde_factura=13),
                _fila("2", f_factura="2026-10-20", dias_desde_factura=4),
            ],
        }
        r = rf.revisar(contenido, dia=HOY)
        assert [(f["factura"], f["estado"], f["dias_desde_factura"]) for f in r["filas"]] == [
            ("HUS2", rf.LISTA, 14),
            ("HUS1", rf.NO_LISTA, 23),
        ]
        assert (r["totales"]["listas"], r["totales"]["no_listas"]) == (1, 1)
        assert rf.opciones(contenido, dia=HOY)["entidades"][0]["listas"] == 1

    def test_dice_cuantos_dias_tiene_el_informe(self):
        contenido = {"generado_en": "2026-10-26T08:00:00", "filas": [_fila("1")]}
        assert rf.dias_del_informe(contenido, HOY) == 15
        assert rf.revisar(contenido, dia=HOY)["informe_dias"] == 15
        assert rf.opciones(contenido, dia=HOY)["informe_dias"] == 15
        de_hoy = {"generado_en": "2026-11-10T07:00:00", "filas": []}
        assert rf.dias_del_informe(de_hoy, HOY) == 0
        assert rf.dias_del_informe(None, HOY) is None


@pytest.fixture
def contenido():
    return {
        "generado_en": "2026-11-10T08:00:00",
        "filas": [
            _fila("950001"),
            _fila("950002"),
            _fila("950003"),
            _fila("950004", estado=rf.NO_LISTA, motivos=["LE FALTA: XML de la factura"]),
            _fila("950005", estado=rf.NO_LISTA, motivos=["LE FALTA: RIPS"]),
            _fila("950009", mes="2026-10", f_factura="2026-10-20", dias_desde_factura=14),
            _fila("960001", entidad="OTRA EPS"),
        ],
    }


#: Lo que ya se trabajó: una con paquete, otra marcada radicada, y una NO LISTA
#: que alcanzó a armarse y otra que alcanzó a marcarse.
TRABAJO = {
    "950002": {"armado": "2026-11-06"},
    "950003": {"armado": "2026-11-06", "marca": {"fecha": "2026-11-07", "radicado": "RAD-1"}},
    "950004": {"armado": "2026-11-05"},
    "950005": {"marca": {"fecha": "2026-11-07", "radicado": ""}},
}


class TestLoYaTrabajadoNoVuelveASalirComoLista:
    """Lo que no cuadra 1: con dos marcadas radicadas, el paso 1 seguía
    diciendo «LISTAS 2: se pueden radicar» y el botón, «Armar el paquete de las
    2 facturas LISTAS»."""

    def test_cada_fila_dice_en_que_grupo_esta(self, contenido):
        r = rf.revisar(contenido, "COOSALUD", "2026-11", dia=HOY, trabajo=TRABAJO)
        assert [(f["factura"], f["grupo"]) for f in r["filas"]] == [
            ("HUS950001", "lista"),
            ("HUS950002", "armada"),
            # La marca manda: el radicador dice que ya la radicó.
            ("HUS950003", "marcada"),
            ("HUS950005", "marcada"),
            # Con paquete, pero hoy no está lista: sale NO LISTA y dice que lo tiene.
            ("HUS950004", "no_lista"),
        ]
        por_factura = {f["factura"]: f for f in r["filas"]}
        assert por_factura["HUS950002"]["armado"] == "2026-11-06"
        assert por_factura["HUS950003"]["marca_fecha"] == "2026-11-07"
        assert por_factura["HUS950003"]["marca_radicado"] == "RAD-1"
        assert por_factura["HUS950004"]["armado"] == "2026-11-05"
        assert por_factura["HUS950001"]["armado"] is None

    def test_las_cuentas_parten_las_facturas_en_cuatro(self, contenido):
        t = rf.revisar(contenido, "COOSALUD", "2026-11", dia=HOY, trabajo=TRABAJO)["totales"]
        assert t == {
            "facturas": 5,
            "listas": 1,
            "armadas": 1,
            "marcadas": 2,
            "no_listas": 1,
            "urgentes": 0,
            "valor": 500_000.0,
            "valor_listas": 100_000.0,
        }
        assert t["listas"] + t["armadas"] + t["marcadas"] + t["no_listas"] == t["facturas"]

    def test_el_selector_cuenta_las_listas_por_armar(self, contenido):
        op = rf.opciones(contenido, dia=HOY, trabajo=TRABAJO)
        coosalud = next(e for e in op["entidades"] if e["nombre"] == "COOSALUD")
        # Sin el trabajo eran 4 «listas»; por armar quedan 2 (950001 y la de octubre).
        assert (coosalud["facturas"], coosalud["listas"]) == (6, 2)

    def test_ver_deja_un_solo_grupo(self, contenido):
        def ver(cual):
            r = rf.revisar(contenido, "COOSALUD", "2026-11", ver=cual, dia=HOY, trabajo=TRABAJO)
            return [f["factura"] for f in r["filas"]]

        assert ver(rf.LISTA) == ["HUS950001"]
        assert ver(rf.ARMADA) == ["HUS950002", "HUS950003", "HUS950005"]
        assert ver(rf.NO_LISTA) == ["HUS950004"]
        assert len(ver("")) == 5

    def test_sin_trabajo_todo_queda_como_antes(self, contenido):
        r = rf.revisar(contenido, "COOSALUD", "2026-11", dia=HOY)
        assert [f["grupo"] for f in r["filas"]] == ["lista"] * 3 + ["no_lista"] * 2
        assert (r["totales"]["armadas"], r["totales"]["marcadas"]) == (0, 0)


class TestLasCuentasDelSelectorSonLasDeLoEscogido:
    """El menor de la prueba: con COOSALUD escogida, el mes decía «NOVIEMBRE
    2026 · 6» y la tarjeta de al lado, «Por radicar 3»."""

    def test_con_la_entidad_cada_mes_dice_las_de_esa_entidad(self, contenido):
        op = rf.opciones(contenido, "COOSALUD", dia=HOY)
        assert [(m["clave"], m["facturas"]) for m in op["meses"]] == [
            ("2026-11", 5),
            ("2026-10", 1),
        ]
        assert rf.revisar(contenido, "COOSALUD", "2026-11", dia=HOY)["totales"]["facturas"] == 5

    def test_con_el_mes_cada_entidad_dice_las_de_ese_mes(self, contenido):
        op = rf.opciones(contenido, "", "2026-11", dia=HOY)
        assert [(e["nombre"], e["facturas"]) for e in op["entidades"]] == [
            ("COOSALUD", 5),
            ("OTRA EPS", 1),
        ]

    def test_sin_escoger_nada_son_las_de_todo(self, contenido):
        op = rf.opciones(contenido, dia=HOY)
        assert [(e["nombre"], e["facturas"]) for e in op["entidades"]] == [
            ("COOSALUD", 6),
            ("OTRA EPS", 1),
        ]
        assert [(m["clave"], m["facturas"]) for m in op["meses"]] == [
            ("2026-11", 6),
            ("2026-10", 1),
        ]

    def test_la_entidad_escrita_de_otra_manera_vuelve_como_esta_en_el_informe(self, contenido):
        """El selector compara el nombre letra por letra: si llega «otra  eps»,
        el motor contesta «OTRA EPS», que es la opción que hay."""
        assert rf.nombre_unico("otra  eps", contenido) == "OTRA EPS"
        assert rf.opciones(contenido, "otra eps", dia=HOY)["entidad"] == "OTRA EPS"
        r = rf.revisar(contenido, "Otra EPS", dia=HOY)
        assert (r["entidad"], r["totales"]["facturas"]) == ("OTRA EPS", 1)
        assert rf.nombre_unico("NO ESTÁ", contenido) == "NO ESTÁ"
        assert rf.nombre_unico("COOSALUD", None) == "COOSALUD"

    def test_lo_escogido_no_desaparece_aunque_quede_en_cero(self, contenido):
        """«OTRA EPS» no tiene nada en octubre: sigue en el selector, con 0."""
        op = rf.opciones(contenido, "OTRA EPS", "2026-10", dia=HOY)
        assert {"nombre": "OTRA EPS", "facturas": 0, "listas": 0} in op["entidades"]
        assert [m["clave"] for m in op["meses"]] == ["2026-11", "2026-10"]
        assert (op["entidad"], op["mes"]) == ("OTRA EPS", "2026-10")


def _muchas(n: int, listas: int) -> dict:
    return {
        "generado_en": "2026-11-10T08:00:00",
        "filas": [
            _fila(str(960000 + i))
            if i < listas
            else _fila(str(960000 + i), estado=rf.NO_LISTA, motivos=["LE FALTA: RIPS"])
            for i in range(n)
        ],
    }


class TestConMasDe3000SeBuscaYSeBaja:
    """Lo que no cuadra 5: se veían 3.000 y decía «escoja una entidad o un mes
    para ver el resto», aunque ya estuvieran escogidos."""

    def test_buscar_encuentra_la_que_quedo_despues_del_corte(self):
        contenido = _muchas(3200, 0)
        todas = rf.revisar(contenido, "COOSALUD", "2026-11", dia=HOY)
        assert (len(todas["filas"]), todas["encontradas"], todas["recortadas"]) == (3000, 3200, 200)
        assert "HUS963150" not in {f["factura"] for f in todas["filas"]}
        r = rf.revisar(contenido, "COOSALUD", "2026-11", buscar="963150", dia=HOY)
        assert [f["factura"] for f in r["filas"]] == ["HUS963150"]
        assert (r["encontradas"], r["recortadas"]) == (1, 0)
        # Las tarjetas siguen siendo las de la entidad y el mes.
        assert r["totales"]["facturas"] == 3200

    @pytest.mark.parametrize("texto", ["963150", "HUS963150", "hus 0000963150", " 963150 "])
    def test_se_busca_por_el_numero_como_venga_escrito(self, texto):
        r = rf.revisar(_muchas(3200, 0), buscar=texto, dia=HOY)
        assert [f["factura"] for f in r["filas"]] == ["HUS963150"]

    def test_un_pedazo_del_numero_trae_todas_las_que_lo_tienen(self):
        r = rf.revisar(_muchas(3200, 0), buscar="96315", dia=HOY)
        assert len(r["filas"]) == 10  # 963150 … 963159

    def test_lo_que_no_existe_no_trae_nada(self):
        r = rf.revisar(_muchas(50, 0), buscar="777777", dia=HOY)
        assert (r["filas"], r["encontradas"]) == ([], 0)

    def test_ver_se_aplica_antes_del_corte(self):
        """Con 3.100 listas y 300 que no lo están, «solo las NO LISTAS» traía
        nada: el corte dejaba solo las primeras 3.000, que eran las listas."""
        r = rf.revisar(_muchas(3400, 3100), ver=rf.NO_LISTA, dia=HOY)
        assert (len(r["filas"]), r["encontradas"], r["recortadas"]) == (300, 300, 0)
        assert {f["estado"] for f in r["filas"]} == {rf.NO_LISTA}

    def test_el_excel_las_trae_todas_y_se_explica_solo(self):
        contenido = _muchas(3200, 2)
        revisado = rf.revisar(contenido, "COOSALUD", "2026-11", None, dia=HOY, trabajo=TRABAJO)
        assert len(revisado["filas"]) == 3200
        libro = load_workbook(io.BytesIO(rf.excel(revisado, dia=HOY)))
        assert libro.sheetnames == ["POR RADICAR", "LEAME"]
        hoja = libro["POR RADICAR"]
        assert hoja.max_row == 3201
        cabeza = [c.value for c in hoja[1]]
        assert cabeza[:3] == ["N°", "Factura", "Entidad"]
        assert "Paquete armado el" in cabeza and "Radicada según el radicador el" in cabeza
        primera = {k: c.value for k, c in zip(cabeza, hoja[2])}
        assert primera["Factura"] == "HUS960000"
        assert primera["Estado"] == "LISTA" and primera["Por qué"] == "Completa y a tiempo"
        assert primera["Fecha de la factura"].date() == date(2026, 11, 3)
        assert primera["Días hábiles desde la factura"] == 5
        leame = " ".join(str(f[0].value) for f in libro["LEAME"].iter_rows())
        assert "Radicar facturas nuevas" in leame
        assert "10/11/2026 08:00" in leame  # de qué informe sale
        assert "el 10/11/2026" in leame  # cuándo se bajó
        assert "Son 3200 factura(s)" in leame
        assert rf.QUE_ES_LISTA in leame
        assert "Nada de esto se envió a ninguna entidad" in leame

    def test_el_excel_dice_lo_que_se_pidio_ver_y_buscar(self):
        revisado = rf.revisar(_muchas(40, 3), ver=rf.NO_LISTA, buscar="96001", dia=HOY)
        libro = load_workbook(io.BytesIO(rf.excel(revisado, rf.NO_LISTA, "96001", dia=HOY)))
        leame = " ".join(str(f[0].value) for f in libro["LEAME"].iter_rows())
        assert "solo las que no están listas" in leame
        assert "facturas con «96001» en el número" in leame
        assert libro["POR RADICAR"].max_row == 1 + len(revisado["filas"])

    def test_el_nombre_del_excel_dice_la_entidad_el_mes_y_el_dia(self):
        assert (
            rf.nombre_del_excel(COOSALUD, "2026-11", HOY)
            == "POR_RADICAR_COOSALUD_ENTIDAD_PROMOTORA_DE_SALUD_S_A_NOVIEMBRE_2026_10-11-2026.xlsx"
        )
        assert (
            rf.nombre_del_excel("", "", HOY) == "POR_RADICAR_TODAS_TODOS_LOS_MESES_10-11-2026.xlsx"
        )
        assert rf.nombre_del_excel("Ñandú EPS", "sin-mes", HOY).startswith(
            "POR_RADICAR_NANDU_EPS_SIN_MES_"
        )
