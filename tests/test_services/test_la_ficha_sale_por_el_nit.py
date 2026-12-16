"""La ficha de entidades sale por el NIT del pagador (17-11-2026).

Yesid, 17-11-2026, con 15 facturas del libro del día: «YA TENGO LAS FACTURAS A
TRABAJAR UNA DE CADA ENTIDAD PARA PROBAR TODO EL TRABAJO QUE SE ESTA HACIENDO».

Lo que salió al pasarlas por el motor. «Radicar respuestas por entidad» mostraba
el correo de CAPITAL SALUD para SALUD TOTAL y para PROTEGER, y el portal de AXA
COLPATRIA para MUNDIAL y para SEGUROS DEL ESTADO, sin avisar. La búsqueda de la
ficha contaba palabras en común, y «SOAT», «SUBSIDIADO» y «REGIMEN» mandaban a
la ficha de otra entidad. Estaba anotado desde el 06-11 («se equivoca en 39 de
189 nombres reales») y solo se avisaba en «Subir Excel».

La causa: se buscaba por el nombre teniendo el NIT. El export de DGH trae el NIT
del pagador (`FacturaCartera.Tercero.Documento`), la glosa lo guarda
(`tercero_nit`) y la ficha también lo tiene.

Los nombres y los NIT de estas pruebas son de ENTIDADES, tal como vienen en los
libros reales del 26-10 y del 17-11. No hay ningún dato de pacientes ni de
personal.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from io import BytesIO

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import GlosaRecord, UsuarioRecord
from app.services import radicacion_entidades as re_
from app.services.entrada_unica import REGLAS, analizar_libro
from app.services.recepcion_service import _normalizar_eps_canonica

COORD = UsuarioRecord(id=1, email="coord@hus.gov.co", nombre="Coord", rol="COORDINADOR", activo=1)

FOMAG = "FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A. - FOMAG"
FIDUPREVISORA = "FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A."
SALUD_TOTAL = (
    "SALUD TOTAL ENTIDAD PROMOTORA DE SALUD DEL REGIMEN CONTRIBUTIVO Y DEL REGIMEN SUBSIDIADO S.A."
)
FAMISANAR = (
    "ENTIDAD PROMOTORA DE SALUD FAMISANAR SAS EN INTERVENCION BAJO LA MEDIDA DE TOMA DE POSESION"
)

# (el plan como lo escribe DGH, el tercero, su NIT, la ficha que le toca)
REALES = [
    (
        "U220341 - ALIANZA MEDELLIN ANTIOQUIA EPS SAS SUBSIDIADO",
        "ALIANZA MEDELLIN ANTIOQUIA EPS SAS",
        "900604350",
        "ALIANZA MEDELLIN ANTIOQUIA EPS SAS",
    ),
    (
        "U220073 - AXA COLPATRIA SEGUROS S.A. SOAT UVB",
        "AXA COLPATRIA SEGUROS S.A.",
        "860002184",
        "AXA COLPATRIA SEGUROS S.A. SOAT",
    ),
    (
        "U220154 - COMPAÑIA MUNDIAL DE SEGUROS S.A.  SOAT UVB",
        "COMPAÑIA MUNDIAL DE SEGUROS S.A.",
        "860037013",
        "COMPAÑIA MUNDIAL DE SEGUROS S.A.",
    ),
    (
        "U220311 - DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG",
        "DISPENSARIO MEDICO BUCARAMANGA",
        "901541137",
        "DISPENSARIO MEDICO BUCARAMANGA",
    ),
    (
        "C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S  CONTRIBUTIVO",
        FAMISANAR,
        "830003564",
        "FAMISANAR S A S - FTP FILEZILLA",
    ),
    (
        "U240061 - FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A.  FOMAG",
        FIDUPREVISORA,
        "830053105",
        FOMAG,
    ),
    (
        "C250051 - FUNDACION SALUD MIA EPS CONTRIBUTIVO",
        "FUNDACION SALUD MIA EPS",
        "900914254",
        "FUNDACION SALUD MIA EPS",
    ),
    (
        "U220092 - LA PREVISORA S A COMPAÑIA DE SEGUROS SOAT - UVT",
        "LA PREVISORA S A COMPAÑIA DE SEGUROS",
        "860002400",
        "LA PREVISORA S A COMPAÑIA DE SEGUROS",
    ),
    (
        "U220251 - MUTUAL SER EPS",
        "ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS",
        "806008394",
        "MUTUAL SER",
    ),
    (
        "C220019 - NUEVA  E.P.S. S.A.  - SUBSIDIADO",
        "NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
        "900156264",
        "NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
    ),
    (
        "C220018 - NUEVA  E.P.S. S.A.  - SUBSIDIADO SERVICIOS AMBULATORIOS",
        "NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
        "900156264",
        "NUEVA EMPRESA PROMOTORA DE SALUD S.A.",
    ),
    (
        "C220081 - POSITIVA COMPAÑIA DE SEGUROS S.A.",
        "POSITIVA COMPAÑIA DE SEGUROS S.A.",
        "860011153",
        "POSITIVA COMPAÑIA DE SEGUROS S.A.",
    ),
    (
        "U220281 - REGIONAL DE ASEGURAMIENTO EN SALUD N°. 5  POLICIA NACIONAL",
        "REGIONAL DE ASEGURAMENTO EN SALUD N°. 5",
        "804012688",
        "REGIONAL DE ASEGURAMENTO EN SALUD N°. 5",
    ),
    (
        "C260032 - REGIONAL DE ASEGURAMIENTO EN SALUD N°. 5 ONCOLOGIA AMBULATORIOS",
        "REGIONAL DE ASEGURAMENTO EN SALUD N°. 5",
        "804012688",
        "REGIONAL DE ASEGURAMENTO EN SALUD N°. 5",
    ),
    (
        "U220231 - SALUD TOTAL EPS CONTRIBUTIVO",
        SALUD_TOTAL,
        "800130907",
        "SALUD TOTAL - Por filezilla",
    ),
    (
        "U220201 - SANITAS S.A.S. EPS SUBSIDIDADO",
        "ENTIDAD PROMOTORA DE SALUD SANITAS S.A.S",
        "800251440",
        "SANITAS S.A.S",
    ),
    (
        "U220082 - SEGUROS COMERCIALES BOLIVAR S.A.  SOAT - UVT",
        "SEGUROS COMERCIALES BOLIVAR S.A.",
        "860002180",
        "SEGUROS COMERCIALES BOLIVAR S.A.",
    ),
    (
        "U220371 - SEGUROS DE VIDA SURAMERICANA S.A.   ARL",
        "SEGUROS DE VIDA SURAMERICANA S.A.",
        "890903790",
        "SEGUROS DE VIDA SURAMERICANA S.A.",
    ),
    (
        "U220113 - SEGUROS DEL ESTADO S.A SOAT UVB",
        "SEGUROS DEL ESTADO S.A.",
        "860009578",
        "SEGUROS DEL ESTADO S.A.",
    ),
    (
        "U220123 - SEGUROS GENERALES SURAMERICANA S. A. SOAT UVB",
        "SEGUROS GENERALES SURAMERICANA S. A.",
        "890903407",
        "SEGUROS GENERALES SURAMERICANA S. A.",
    ),
]
PROTEGER = ("U230061 - PROTEGER EPS S.A.S. SUBSIDIADO", "PROTEGER EPS S.A.S.", "901543211")
PPL = (
    "C24011 - FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A.  PPL 2024",
    FIDUPREVISORA,
    "830053105",
)


def _corto(plan: str) -> str:
    return plan.split(" - ", 1)[1][:44]


class TestConElNitCadaUnaCaeEnSuFicha:
    """Las 20 combinaciones de plan y pagador de los dos libros reales que no
    tienen ninguna duda: con el NIT, cada una sale con su ficha y sin aviso."""

    @pytest.mark.parametrize(
        "plan, tercero, nit, ficha", REALES, ids=[_corto(r[0]) for r in REALES]
    )
    def test_por_el_nit(self, plan, tercero, nit, ficha):
        nombre = _normalizar_eps_canonica(plan)
        c = re_.canal_de(nombre, nit, [plan, tercero])
        assert c["ficha"] == ficha
        assert c["hallada_por"] == "NIT"
        assert c["por_confirmar"] is False, c["motivo"]
        assert c["candidatas"] == [] and c["motivo"] == ""

    def test_el_nit_con_digito_de_verificacion_o_con_puntos(self):
        for nit in ("860037013-7", "860.037.013", " 8600370137 "):
            assert (
                re_.buscar_ficha("CUALQUIER NOMBRE", nit)["fila"]["nombre"]
                == "COMPAÑIA MUNDIAL DE SEGUROS S.A."
            )

    def test_un_nit_que_la_ficha_no_tiene_se_busca_por_el_nombre(self):
        r = re_.buscar_ficha("COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB", "999999999")
        assert r["por"] == "NOMBRE" and r["fila"]["nombre"] == "COMPAÑIA MUNDIAL DE SEGUROS S.A."

    def test_un_nit_de_muy_pocas_cifras_no_cuenta(self):
        assert re_._fichas_del_nit("86") == [] and re_._fichas_del_nit("") == []


class TestLoQueMostrabaLaPantallaConLasQuinceFacturas:
    """Lo que salía el 17-11 en «Radicar respuestas por entidad», con el nombre
    con que la bandeja muestra cada grupo (el del tercero o el del plan)."""

    @pytest.mark.parametrize(
        "nombre, nit, antes, ahora",
        [
            (SALUD_TOTAL, "800130907", "CAPITAL SALUD", "SALUD TOTAL - Por filezilla"),
            (
                "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB",
                "860037013",
                "AXA COLPATRIA",
                "COMPAÑIA MUNDIAL DE SEGUROS S.A.",
            ),
            (
                "SEGUROS DEL ESTADO S.A SOAT UVB",
                "860009578",
                "AXA COLPATRIA",
                "SEGUROS DEL ESTADO S.A.",
            ),
        ],
    )
    def test_ya_no_sale_la_ficha_de_otra_entidad(self, nombre, nit, antes, ahora):
        for c in (re_.canal_de(nombre, nit), re_.canal_de(nombre)):  # con el NIT y sin él
            assert c["ficha"] == ahora
            assert antes not in c["ficha"]
            assert c["por_confirmar"] is False

    def test_salud_total_va_por_correo_y_no_al_de_capital_salud(self):
        c = re_.canal_de(SALUD_TOTAL, "800130907")
        assert c["modo"] == "CORREO"
        assert "capitalsalud" not in (c["correo"] + c["direccion"]).lower()

    def test_famisanar_por_correo_como_dice_p160(self):
        """P-160: la glosa inicial de FAMISANAR se contesta por correo. El NIT
        tiene dos fichas («FTP FILEZILLA» y «PLATAFORMA», una por canal de
        radicar facturas); solo una dice por dónde se contestan las glosas."""
        for c in (re_.canal_de("FAMISANAR EPS", "830003564"), re_.canal_de("FAMISANAR EPS")):
            assert c["ficha"] == "FAMISANAR S A S - FTP FILEZILLA"
            assert c["modo"] == "CORREO" and c["por_confirmar"] is False
            assert "respuestaglosas@famisanar.com.co" in (c["direccion"] + c["correo"])

    def test_la_glosa_de_fomag_conserva_su_portal_aunque_se_muestre_por_el_tercero(self):
        """La bandeja muestra a FOMAG con el nombre del tercero, que no dice
        «FOMAG». El portal se reconoce por el `eps` de la glosa."""
        c = re_.canal_de(FIDUPREVISORA, "830053105", ["FOMAG"])
        # 27-11-2026 (G-59): FOMAG tiene robot. Antes decía «PERSONA».
        assert c["portal_rpa"] == "FOMAG" and c["modo"] == "ROBOT"
        assert c["ficha"] == FOMAG and c["por_confirmar"] is False


class TestLasDosQueConfirmoCartera:
    """Con las 15 facturas quedaron dos dudas, que el motor no decidió (P-223).
    Yesid las contestó el 18-11-2026 (OT-13):

    - «cajacopi era como se llamaba ahora se llama proteger entonces se le
      contesta a proteger»;
    - «ppl puede ser fomag o policia guiarse por el numero nit».
    """

    def test_proteger_es_la_que_antes_se_llamaba_cajacopi(self):
        plan, tercero, nit = PROTEGER
        c = re_.canal_de(_normalizar_eps_canonica(plan), nit, [plan, tercero])
        assert c["ficha"] == "CAJACOPI EPS S.A.S." and c["hallada_por"] == "NIT"
        assert c["por_confirmar"] is False and c["motivo"] == "" and c["candidatas"] == []
        assert c["nota"] == (
            "PROTEGER es el nombre de hoy de «CAJACOPI EPS S.A.S.»: es la misma entidad."
        )
        # Se contesta en GENESIS (P-252, G-59): lo muestran las fotos de Yesid del 24-11.
        # Desde el 09-12-2026 (G-73) la ficha ya lo dice, así que no hay aviso. Al correo
        # no se le manda nada. Y desde ese día tiene su robot (P-263): modo ROBOT, con la
        # dirección del portal y no la de la ficha.
        assert c["medio"] == "PLATAFORMA"
        assert c["modo"] == "ROBOT" and c["portal_rpa"] == "GENESIS"
        assert c["direccion"] == "https://genesis.protegereps.com"
        assert c["aviso"] == ""
        assert c["correo_de_respuesta"] is None

    def test_si_una_ficha_dijera_correo_el_aviso_vuelve(self, monkeypatch):
        """El aviso de P-252 sigue para una ficha que diga otro medio."""
        original = re_.buscar_ficha

        def con_correo(*a, **k):
            hallada = original(*a, **k)
            if hallada["fila"]:
                hallada = {**hallada, "fila": {**hallada["fila"], "medio": "CORREO"}}
            return hallada

        monkeypatch.setattr(re_, "buscar_ficha", con_correo)
        plan, tercero, nit = PROTEGER
        c = re_.canal_de(_normalizar_eps_canonica(plan), nit, [plan, tercero])
        assert c["modo"] == "ROBOT" and "GENESIS" in c["aviso"] and "P-252" in c["aviso"]
        assert c["direccion"] == "https://genesis.protegereps.com"

    def test_con_un_nombre_que_no_dice_proteger_se_contesta_en_genesis_a_mano(self):
        """Por el NIT sale la ficha de PROTEGER, pero el robot toma las glosas por el
        nombre («PROTEGER», `radicacion_eps.portal_de`): esta va a GENESIS a mano."""
        c = re_.canal_de("CAJACOPI EPS S.A.S.", "901543211")
        assert c["modo"] == "PORTAL" and c["portal_rpa"] == "GENESIS"
        assert c["direccion"] == "https://genesis.protegereps.com"

    def test_la_caja_de_compensacion_cajacopi_es_otra_y_no_toma_esa_nota(self):
        """Hay dos fichas que se llaman CAJACOPI, con NIT distinto: la EPS (hoy
        PROTEGER) y la caja de compensación. La nota es solo de la primera."""
        c = re_.canal_de("CAJA DE COMPENSACION FAMILIAR CAJACOPI", "890102044")
        assert c["ficha"] == "CAJA DE COMPENSACION FAMILIAR CAJACOPI" and c["nota"] == ""
        con_su_nombre = re_.canal_de("CAJACOPI EPS S.A.S.", "901543211")
        assert con_su_nombre["por_confirmar"] is False and con_su_nombre["nota"] == ""

    def test_otro_nombre_con_el_nit_de_proteger_si_se_confirma(self):
        """La respuesta de Yesid es de PROTEGER, no de cualquier nombre."""
        c = re_.canal_de("OTRA EPS DEL CARIBE S.A.S.", "901543211")
        assert c["por_confirmar"] is True and c["nota"] == ""

    def test_en_ppl_manda_el_nit(self):
        plan, tercero, nit = PPL
        c = re_.canal_de(_normalizar_eps_canonica(plan), nit, [plan, tercero])
        assert c["ficha"] == FOMAG and c["hallada_por"] == "NIT"
        assert c["por_confirmar"] is False and c["motivo"] == ""
        assert c["nota"] == (
            "En las glosas de PPL manda el NIT del pagador: esta es la ficha de ese NIT."
        )

    def test_a_ppl_no_se_le_ofrece_el_robot_de_fomag(self):
        """La ficha sale por el NIT, y con ella el canal (la plataforma). El
        robot es otra cosa: no se le pone a PPL sin un piloto y la orden de Yesid."""
        plan, tercero, nit = PPL
        c = re_.canal_de(_normalizar_eps_canonica(plan), nit, [plan, tercero])
        assert c["portal_rpa"] == "" and c["modo"] == "PORTAL"

    def test_el_mismo_nit_con_el_nombre_de_fomag_no_tiene_duda_ni_nota(self):
        plan, tercero, nit, _ = next(r for r in REALES if r[3] == FOMAG)
        c = re_.canal_de("FOMAG", nit, [plan, tercero])
        assert c["por_confirmar"] is False and c["portal_rpa"] == "FOMAG" and c["nota"] == ""


@pytest.fixture
def ficha_inventada(tmp_path, monkeypatch):
    """Una ficha armada aquí, para probar la regla sin depender de la real."""

    def entidad(nombre, nit="", medio="", correo="", link_rad=""):
        return {
            "nombre": nombre,
            "nit": nit,
            "radicacion": {"link": link_rad},
            "glosas": {"medio": medio, "medio_contacto": correo},
        }

    archivo = tmp_path / "entidades.json"
    archivo.write_text(
        json.dumps(
            {
                "entidades": [
                    entidad("ASEGURADORA UNO S.A. SOAT", "900000001", "PLATAFORMA"),
                    entidad("ASEGURADORA UNO SEGUROS DE VIDA S.A.", "900000002", "CORREO"),
                    entidad("COMPAÑIA DOS DE SEGUROS S.A.", "900000003", "CORREO", "dos@dos.co"),
                    entidad("EPS TRES DEL REGIMEN SUBSIDIADO S.A.S.", "900000004", "CORREO"),
                    entidad("CUATRO S A S - FTP FILEZILLA", "900000005", "CORREO", "g@cuatro.co"),
                    entidad("CUATRO S A S - PLATAFORMA", "900000005", "", "", "https://cuatro.co"),
                    entidad("CINCO S A S - FTP FILEZILLA", "900000006", "CORREO", "a@cinco.co"),
                    entidad("CINCO S A S - PLATAFORMA", "900000006", "PLATAFORMA"),
                    entidad("FIDUCIARIA SEIS S.A. - FONDO UNO", "900000007", "PLATAFORMA"),
                    entidad("SIETE VIEJA EPS S.A.S.", "900000008", "CORREO"),
                    entidad("SEGUROS DEL OCHO S.A.", "900000009", "PLATAFORMA"),
                    entidad("SEGUROS DE VIDA DEL OCHO S.A.", "900000010", "CORREO"),
                    entidad("NUEVE", "", ""),
                    entidad("CAJA DIEZ", "900000011", "CORREO"),
                    entidad("DIEZ EPS S.A.S.", "900000012", "PLATAFORMA"),
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(re_, "FICHA", archivo)
    re_._ficha.cache_clear()
    yield
    re_._ficha.cache_clear()


class TestLaReglaPorElNombre:
    """Sin NIT (un libro sin las hojas de DGH, una glosa vieja) se busca por el
    nombre. Estas son las tres cosas que fallaban, con una ficha inventada."""

    def test_las_palabras_del_plan_solas_no_escogen_ficha(self, ficha_inventada):
        """«SOAT UVB» mandaba a cualquier aseguradora a la ficha «… SOAT»."""
        r = re_.buscar_ficha("COMPAÑIA DOS DE SEGUROS S.A. SOAT UVB")
        assert r["fila"]["nombre"] == "COMPAÑIA DOS DE SEGUROS S.A."
        assert r["por"] == "NOMBRE" and r["por_confirmar"] is False
        assert re_.buscar_ficha("OTRA COMPAÑIA QUE NO ESTA S.A. SOAT UVB")["fila"] is None
        assert re_.buscar_ficha("EPS QUE NO ESTA DEL REGIMEN SUBSIDIADO")["fila"] is None

    def test_pero_si_desempatan_entre_fichas_de_la_misma_entidad(self, ficha_inventada):
        soat = re_.buscar_ficha("ASEGURADORA UNO S.A. SOAT UVB")
        assert soat["fila"]["nombre"] == "ASEGURADORA UNO S.A. SOAT"
        assert soat["por_confirmar"] is False
        vida = re_.buscar_ficha("ASEGURADORA UNO SEGUROS DE VIDA S.A. ARL")
        assert vida["fila"]["nombre"] == "ASEGURADORA UNO SEGUROS DE VIDA S.A."

    def test_gana_la_ficha_que_cabe_entera_en_el_nombre(self, ficha_inventada):
        """«SEGUROS DEL ESTADO S.A SOAT UVB» empataba con «SEGUROS DE VIDA DEL
        ESTADO S.A.» y con todo lo que dijera «ESTADO»."""
        r = re_.buscar_ficha("SEGUROS DEL OCHO S.A SOAT UVB")
        assert r["fila"]["nombre"] == "SEGUROS DEL OCHO S.A." and r["por_confirmar"] is False
        vida = re_.buscar_ficha("SEGUROS DE VIDA DEL OCHO S.A.")
        assert vida["fila"]["nombre"] == "SEGUROS DE VIDA DEL OCHO S.A."

    def test_si_dos_fichas_distintas_siguen_empatadas_no_adivina(self, ficha_inventada):
        r = re_.buscar_ficha("CAJA DE COMPENSACION FAMILIAR DIEZ ATLANTICO")
        assert r["por_confirmar"] is True
        assert sorted(r["candidatas"]) == ["CAJA DIEZ", "DIEZ EPS S.A.S."]
        assert "no se distingue entre" in r["motivo"] and r["fila"]["nombre"] in r["candidatas"]

    def test_el_nombre_que_dgh_corta_se_completa(self):
        """«…DISPENSARIO MEDICO BUCARAMANG» empataba con los otros dos
        Dispensarios de la ficha (Bogotá y Bahía Málaga). Con la ficha real."""
        r = re_.buscar_ficha("DIRECCION DE SANIDAD EJERCITO - DISPENSARIO MEDICO BUCARAMANG")
        assert r["fila"]["nombre"] == "DISPENSARIO MEDICO BUCARAMANGA"
        assert r["por_confirmar"] is False

    def test_los_apellidos_del_plan_no_se_suman_al_nombre(self):
        """El nombre del motor manda. El plan trae «SERVICIOS AMBULATORIOS», que
        casa con fichas ajenas: solo sirve para desempatar. Con la ficha real."""
        r = re_.buscar_ficha("NUEVA EPS", "", ["NUEVA EPS - CONTRIBUTIVO SERVICIOS AMBULATORIOS"])
        assert r["fila"]["nombre"] == "NUEVA EMPRESA PROMOTORA DE SALUD S.A."
        assert r["por_confirmar"] is False


class TestLaReglaPorElNit:
    def test_dos_fichas_del_mismo_nit_y_una_sola_dice_el_canal_de_glosas(self, ficha_inventada):
        for r in (re_.buscar_ficha("CUATRO EPS", "900000005"), re_.buscar_ficha("CUATRO EPS")):
            assert r["fila"]["nombre"] == "CUATRO S A S - FTP FILEZILLA"
            assert r["por_confirmar"] is False

    def test_para_radicar_la_factura_se_mira_el_canal_de_radicacion(self, ficha_inventada):
        r = re_.buscar_ficha("CUATRO EPS", "900000005", para="radicacion")
        assert r["fila"]["nombre"] == "CUATRO S A S - PLATAFORMA" and r["por_confirmar"] is False

    def test_dos_fichas_del_mismo_nit_y_las_dos_dicen_canal_no_adivina(self, ficha_inventada):
        r = re_.buscar_ficha("CINCO EPS", "900000006")
        assert r["por_confirmar"] is True and r["por"] == "NIT"
        assert r["candidatas"] == ["CINCO S A S - FTP FILEZILLA", "CINCO S A S - PLATAFORMA"]
        assert "varias fichas" in r["motivo"]

    def test_la_ficha_del_nit_se_llama_distinto(self, ficha_inventada):
        """PROTEGER EPS con el NIT de la ficha «CAJACOPI EPS S.A.S.»."""
        r = re_.buscar_ficha("SIETE NUEVA EPS S.A.S.", "900000008")
        assert r["fila"]["nombre"] == "SIETE VIEJA EPS S.A.S." and r["por_confirmar"] is True
        assert "no dice «VIEJA»" in r["motivo"]

    def test_la_ficha_del_nit_es_de_otro_fondo_de_la_misma_fiduciaria(self, ficha_inventada):
        """«… LA PREVISORA S.A. PPL 2024» con el NIT de la ficha «… - FOMAG»."""
        r = re_.buscar_ficha("FIDUCIARIA SEIS S.A. FONDO DOS 2024", "900000007")
        assert r["por_confirmar"] is True and "no dice «UNO»" in r["motivo"]
        mismo = re_.buscar_ficha("FONDO UNO", "900000007", ["FIDUCIARIA SEIS S.A."])
        assert mismo["por_confirmar"] is False

    def test_un_nombre_mas_corto_o_mas_largo_no_es_otro_nombre(self, ficha_inventada):
        """«NUEVA EPS» y «NUEVA EMPRESA PROMOTORA DE SALUD S.A.»: solo uno dice
        de más. Y el plan trae apellidos que la ficha no tiene."""
        assert re_.buscar_ficha("SIETE", "900000008")["por_confirmar"] is False
        largo = re_.buscar_ficha("SIETE VIEJA EPS S.A.S. SUBSIDIADO AMBULATORIOS", "900000008")
        assert largo["por_confirmar"] is False

    def test_un_grupo_con_nit_de_fichas_distintas_no_es_una_sola_entidad(self, ficha_inventada):
        c = re_.canal_de_un_grupo("DIEZ", ["900000011", "900000011", "900000012"])
        assert c["ficha"] == "CAJA DIEZ"  # el NIT que más se repite
        assert c["por_confirmar"] is True
        assert c["candidatas"] == ["CAJA DIEZ", "DIEZ EPS S.A.S."] and "2 NIT" in c["motivo"]

    def test_un_grupo_sin_nit_va_por_el_nombre(self, ficha_inventada):
        c = re_.canal_de_un_grupo("COMPAÑIA DOS DE SEGUROS S.A. SOAT UVB", ["", None])
        assert c["ficha"] == "COMPAÑIA DOS DE SEGUROS S.A." and c["hallada_por"] == "NOMBRE"


class TestNadaDeEstoTraeClaves:
    def test_lo_nuevo_del_canal_no_nombra_un_usuario_ni_una_clave(self):
        """RF-02. El motivo y las candidatas son nombres de fichas; se revisan
        las 146, buscadas por su NIT y con un nombre que no es el suyo."""
        fichas = re_._ficha()
        assert len(fichas) > 100
        for f in fichas:
            canal = re_.canal_de("OTRO NOMBRE QUE NO ES", f["nit"])
            assert not ({"usuario", "contrasena", "credenciales", "clave"} & set(canal))
            for campo, valor in canal.items():
                fuera = re_._RE_DIRECCION.sub(" ", str(valor or ""))
                assert not re_._RE_CREDENCIAL.search(fuera), (campo, f["nombre"])


# ── «Radicar respuestas por entidad», con glosas en la base ───────────────


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()

    def g(i, eps, tercero, nit):
        return GlosaRecord(
            id=i,
            eps=eps,
            tercero_nombre=tercero,
            tercero_nit=nit,
            factura=f"HUS{i:07d}",
            codigo_glosa="TA0801",
            valor_objetado=100000,
            estado="RESPONDIDA",
            veredicto_radicar="LISTO",
            fecha_vencimiento=datetime(2026, 12, 3),
            dictamen="<p>escrito</p>",
            creado_en=datetime(2026, 11, 17),
        )

    s.add_all(
        [
            # Como las guarda «Importar recepción»: el `eps` del motor, el tercero y su NIT.
            g(1, "SALUD TOTAL EPS", SALUD_TOTAL, "800130907"),
            g(2, "SALUD TOTAL EPS", SALUD_TOTAL, "800130907"),
            g(
                3,
                "COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB",
                "COMPAÑIA MUNDIAL DE SEGUROS S.A.",
                "860037013",
            ),
            g(4, "PROTEGER EPS S.A.S. SUBSIDIADO", "PROTEGER EPS S.A.S.", "901543211"),
            g(5, "FOMAG", FIDUPREVISORA, "830053105"),
            g(6, FIDUPREVISORA + " PPL 2024", FIDUPREVISORA, "830053105"),
            g(7, "SEGUROS DEL ESTADO S.A SOAT UVB", None, None),  # una glosa vieja, sin NIT
        ]
    )
    s.commit()
    yield s
    s.close()


class TestRadicarRespuestasPorEntidad:
    def _por_ficha(self, db):
        return {e["entidad"]: e["canal"] for e in re_.resumen(db, COORD, "todas")}

    def test_cada_grupo_sale_con_la_ficha_de_su_nit(self, db):
        canales = self._por_ficha(db)
        assert canales[SALUD_TOTAL]["ficha"] == "SALUD TOTAL - Por filezilla"
        assert canales[SALUD_TOTAL]["modo"] == "CORREO"
        mundial = canales["COMPAÑIA MUNDIAL DE SEGUROS S.A. SOAT UVB"]
        assert mundial["ficha"] == "COMPAÑIA MUNDIAL DE SEGUROS S.A."
        for c in (canales[SALUD_TOTAL], mundial):
            assert c["hallada_por"] == "NIT" and c["por_confirmar"] is False

    def test_la_glosa_vieja_sin_nit_sale_por_el_nombre(self, db):
        c = self._por_ficha(db)["SEGUROS DEL ESTADO S.A SOAT UVB"]
        assert c["ficha"] == "SEGUROS DEL ESTADO S.A." and c["hallada_por"] == "NOMBRE"
        assert c["por_confirmar"] is False

    def test_fomag_se_puede_mandar_al_libro_y_ppl_sale_por_su_nit(self, db):
        canales = self._por_ficha(db)
        # FOMAG se muestra con el nombre del tercero; el portal sale de su `eps`.
        fomag = canales[FIDUPREVISORA]
        assert fomag["modo"] == "ROBOT" and fomag["portal_rpa"] == "FOMAG"  # G-59, 27-11-2026
        assert fomag["por_confirmar"] is False
        # 18-11-2026 (OT-13): «guiarse por el numero nit». Ya no queda en duda.
        ppl = canales[FIDUPREVISORA + " PPL 2024"]
        assert ppl["por_confirmar"] is False and ppl["ficha"] == FOMAG
        assert "manda el NIT" in ppl["nota"] and ppl["portal_rpa"] == ""

    def test_proteger_sale_con_la_ficha_que_se_llamaba_cajacopi(self, db):
        c = self._por_ficha(db)["PROTEGER EPS S.A.S. SUBSIDIADO"]
        assert c["por_confirmar"] is False and c["ficha"] == "CAJACOPI EPS S.A.S."
        assert c["nota"].startswith("PROTEGER es el nombre de hoy de «CAJACOPI EPS S.A.S.»")

    def test_el_detalle_de_una_entidad_dice_lo_mismo_que_la_lista(self, db):
        canales = self._por_ficha(db)
        for entidad in (SALUD_TOTAL, "PROTEGER EPS S.A.S. SUBSIDIADO", FIDUPREVISORA + " PPL 2024"):
            assert re_.lote(db, COORD, entidad, "todas")["canal"] == canales[entidad]

    def test_la_ruta_entrega_el_motivo_a_la_pantalla(self, db):
        from fastapi.testclient import TestClient

        from app.api.deps import get_usuario_actual
        from app.database import get_db
        from app.main import app

        app.dependency_overrides[get_db] = lambda: iter([db]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: COORD
        try:
            r = TestClient(app).get("/radicacion/entidades").json()["entidades"]
        finally:
            app.dependency_overrides.clear()
        # 18-11-2026 (OT-13): las dos que quedaban en duda ya las contestó
        # Cartera. A la pantalla le llega la nota, no el «por confirmar».
        assert not [e["entidad"] for e in r if e["canal"]["por_confirmar"]]
        con_nota = {e["entidad"]: e["canal"]["nota"] for e in r if e["canal"]["nota"]}
        assert set(con_nota) == {"PROTEGER EPS S.A.S. SUBSIDIADO", FIDUPREVISORA + " PPL 2024"}
        assert "contrasena" not in str(r) and "credenciales" not in str(r)


# ── «Subir Excel»: el libro con las hojas de DGH trae el NIT ──────────────

CAB_INICIAL = [
    "GESTOR",
    "FECHA DE ENTREGA",
    "FECHA RADICACION",
    "FECHA DOCUMENTO DGH",
    "FECHA RECEPCION",
    "ENTIDAD",
    "FACTURA",
    "CONSECUTIVO DGH",
    "VALOR GLOSA",
    "VENCE",
]
CAB_DGH = [
    "FacturaCartera.PlanBeneficio.Contrato.Entidad.NombreEntidad",
    "FacturaCartera.Factura",
    "Consecutivo",
    "FacturaCartera.Valor",
    "FacturaCartera.Tercero.Documento",
    "FacturaCartera.Tercero.NombreCompletoNA",
    "ListadoConceptos.ConceptoObjecion.Codigo",
    "ListadoConceptos.Oid",
    "ListadoConceptos.ValorObjecion",
    "ListadoConceptos.Observaciones",
]


def _libro(casos, con_dgh=True) -> bytes:
    """Un libro con la forma del real: `casos` es [(plan, tercero, nit)], una
    factura por caso. Sin `con_dgh`, solo la lista de Cartera (sin NIT)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "INICIAL"
    ws.append(["ENTREGA GLOSA INICIAL"])
    ws.append(CAB_INICIAL)
    dia = datetime(2026, 11, 10)
    for n, (plan, _, _) in enumerate(casos, start=1):
        ws.append(
            [
                "GESTOR 1",
                None,
                dia,
                dia,
                dia,
                plan,
                f"HUS{n:010d}",
                100 + n,
                1000,
                datetime(2026, 12, 1),
            ]
        )
    if con_dgh:
        hoja = wb.create_sheet("I")
        hoja.append(CAB_DGH)
        for n, (plan, tercero, nit) in enumerate(casos, start=1):
            entidad = plan.split(" - ", 1)[1]
            hoja.append(
                [
                    entidad,
                    f"HUS{n:010d}",
                    100 + n,
                    5000,
                    nit,
                    tercero,
                    "TA0801",
                    f"A{n}",
                    1000,
                    "tarifa",
                ]
            )
    salida = BytesIO()
    wb.save(salida)
    return salida.getvalue()


class TestSubirExcelConElNitDelLibro:
    HOY = date(2026, 11, 17)

    def _revisar(self, casos, con_dgh=True):
        a = analizar_libro(_libro(casos, con_dgh), hoy=self.HOY)
        return a, {e["entidad"]: e for e in a.entidades}

    def test_las_que_fallaban_salen_con_su_ficha_y_sin_incidencia(self):
        casos = [(p, t, n) for p, t, n, _ in REALES]
        a, entidades = self._revisar(casos)
        assert not [h for h in a.hallazgos if h.regla == "FICHA_AMBIGUA"]
        # La única sin canal es la que tiene vacío el canal de glosas en su ficha.
        sin_canal = [h for h in a.hallazgos if h.regla == "SIN_CANAL"]
        assert len(sin_canal) == 2 and all("REGIONAL DE ASEGURAM" in h.entidad for h in sin_canal)
        assert all("«REGIONAL DE ASEGURAMENTO EN SALUD N°. 5»" in h.detalle for h in sin_canal)
        esperada = {_normalizar_eps_canonica(p): f for p, _, _, f in REALES}
        for nombre, e in entidades.items():
            assert e["canal"]["ficha"] == esperada[nombre], nombre
            assert e["canal"]["hallada_por"] == "NIT" and e["canal"]["por_confirmar"] is False

    def test_el_robot_del_dispensario_y_el_de_fomag_siguen_saliendo(self):
        _, entidades = self._revisar([(p, t, n) for p, t, n, _ in REALES])
        dispensario = next(e for k, e in entidades.items() if "DISPENSARIO" in k)
        assert dispensario["canal"]["bot"] == "simed-responder"
        assert entidades["FOMAG"]["canal"]["bot"] == "fomag-responder"

    def test_las_dos_que_confirmo_cartera_ya_no_van_al_buzon(self):
        """18-11-2026 (OT-13). Antes cada libro con PROTEGER o con PPL dejaba
        una incidencia «confirme por dónde se contesta»."""
        a, entidades = self._revisar([PROTEGER, PPL])
        assert not [h for h in a.hallazgos if h.regla == "FICHA_AMBIGUA"]
        for e in entidades.values():
            paso = next(p for p in e["pasos"] if p["paso"] == "Responder a la entidad")
            assert e["canal"]["por_confirmar"] is False and e["canal"]["nota"]
            assert "Confirme por dónde se contesta" not in paso["como"]

    def test_otra_ficha_que_se_llame_distinto_si_va_al_buzon(self, ficha_inventada):
        """La regla sigue: lo que Cartera no ha contestado se pregunta."""
        a, entidades = self._revisar(
            [("X230001 - SIETE NUEVA EPS S.A.S. SUBSIDIADO", "SIETE NUEVA EPS S.A.S.", "900000008")]
        )
        (duda,) = [h for h in a.hallazgos if h.regla == "FICHA_AMBIGUA"]
        assert "«SIETE VIEJA EPS S.A.S.»" in duda.detalle
        assert "NIT del pagador en DGH: 900000008" in duda.evidencia
        (e,) = entidades.values()
        paso = next(p for p in e["pasos"] if p["paso"] == "Responder a la entidad")
        assert e["canal"]["por_confirmar"] is True and e["canal"]["nota"] == ""
        assert "Confirme por dónde se contesta" in paso["como"]
        assert e["canal"]["motivo"] in paso["como"]

    def test_la_duda_la_arregla_una_persona_en_la_ficha(self):
        regla = REGLAS["FICHA_AMBIGUA"]
        assert regla.categoria == "HUMANA" and regla.al_buzon is True
        assert "RADICAR_FACTURAS_ENTIDADES.xlsx" in regla.recomendacion
        assert not [r.id for r in REGLAS.values() if r.categoria == "CODIGO"]

    def test_sin_las_hojas_de_dgh_va_por_el_nombre(self):
        casos = [r[:3] for r in REALES if "MUNDIAL" in r[0] or "ESTADO" in r[0]]
        a, entidades = self._revisar(casos, con_dgh=False)
        assert not [h for h in a.hallazgos if h.regla == "FICHA_AMBIGUA"]
        assert {e["canal"]["ficha"] for e in entidades.values()} == {
            "COMPAÑIA MUNDIAL DE SEGUROS S.A.",
            "SEGUROS DEL ESTADO S.A.",
        }
        assert {e["canal"]["hallada_por"] for e in entidades.values()} == {"NOMBRE"}


class TestLaArlDeSuraNoEsSuraEps:
    """La HUS0000574652 del 17-11 es de la ARL («U220371 - SEGUROS DE VIDA
    SURAMERICANA S.A. ARL») y quedó guardada como «SURA EPS»: «SURA» está dentro
    de «SURAMERICANA». Con ese nombre el motor no la trata como aseguradora."""

    @pytest.mark.parametrize(
        "plan",
        [
            "U220371 - SEGUROS DE VIDA SURAMERICANA S.A.   ARL",
            "U220123 - SEGUROS GENERALES SURAMERICANA S. A. SOAT UVB",
            "ARL SURA",
            "SURA COMPAÑIA SURAMERICANA RIESGOS PROFESIONALES S.A.",
        ],
    )
    def test_las_aseguradoras_del_grupo_conservan_su_nombre(self, plan):
        nombre = _normalizar_eps_canonica(plan)
        assert nombre != "SURA EPS"
        assert nombre == " ".join(plan.split(" - ", 1)[-1].split())

    @pytest.mark.parametrize(
        "plan",
        [
            "U220191 - EPS SURA CONTRIBUTIVO",
            "EPS SURAMERICANA S.A.",
            "EPS Y MEDICINA PREPAGADA SURAMERICANA S.A",
            "SURA",
        ],
    )
    def test_la_eps_sigue_siendo_sura_eps(self, plan):
        assert _normalizar_eps_canonica(plan) == "SURA EPS"

    def test_con_su_nombre_el_motor_la_reconoce_como_aseguradora(self):
        from app.services.glosa_service import _es_aseguradora_soat, _ratificada_va_al_analisis

        nombre = _normalizar_eps_canonica("U220371 - SEGUROS DE VIDA SURAMERICANA S.A.   ARL")
        assert _ratificada_va_al_analisis(nombre) and _es_aseguradora_soat(nombre)
        assert not _ratificada_va_al_analisis("SURA EPS")

    def test_las_demas_canonicas_no_cambian(self):
        for plan, canonica in (
            ("C260043 - ENTIDAD PROMOTORA DE SALUD FAMISANAR S A S  CONTRIBUTIVO", "FAMISANAR EPS"),
            (
                "U240061 - FIDEICOMISOS PATRIMONIOS AUTONOMOS FIDUCIARIA LA PREVISORA S.A.  FOMAG",
                "FOMAG",
            ),
            ("U220251 - MUTUAL SER EPS", "MUTUAL SER EPS"),
            ("C220081 - POSITIVA COMPAÑIA DE SEGUROS S.A.", "POSITIVA"),
            ("U220231 - SALUD TOTAL EPS CONTRIBUTIVO", "SALUD TOTAL EPS"),
        ):
            assert _normalizar_eps_canonica(plan) == canonica


class TestUisalud:
    """P-160 (G-73, 09-12-2026): «Así, y se completa la ficha». UISALUD se contesta por
    correo a las dos direcciones de los envíos de verdad (GI-33-4728-2026 y
    GI-30-5502-2026). La ficha se llama «UIS», y las glosas llegan como «UNIVERSIDAD
    INDUSTRIAL DE SANTANDER UISALUD»: antes quedaban por confirmar entre tres fichas de
    Santander."""

    @pytest.mark.parametrize(
        "nombre", ["UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD", "UISALUD", "UIS"]
    )
    def test_la_ficha_de_uisalud_se_encuentra_y_dice_correo(self, nombre):
        c = re_.canal_de(nombre)
        assert c["ficha"] == "UIS" and c["modo"] == "CORREO"
        assert c["por_confirmar"] is False and c["candidatas"] == []
        assert "salud@uis.edu.co" in c["direccion"]
        assert "facturacion.uisalud@uis.edu.co" in c["direccion"]

    def test_las_otras_de_santander_siguen_en_la_suya(self):
        c = re_.canal_de("CRUZ ROJA COLOMBIANA SECCIONAL SANTANDER")
        assert c["ficha"] == "CRUZ ROJA COLOMBIANA SECCIONAL SANTANDER"
