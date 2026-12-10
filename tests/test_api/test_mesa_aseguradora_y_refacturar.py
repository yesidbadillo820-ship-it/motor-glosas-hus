"""Mesa: la frase dice EPS o ASEGURADORA, y «Refacturar» va en la frase
(19-10-2026).

Pedido de Yesid, con la mesa del acta 897 de POSITIVA COMPAÑÍA DE SEGUROS
abierta (la frase decía «EN CONCILIACION EPS LEVANTA GLOSA»): «al momento de
que le de refacturar, tambien hay de desprecesiar cuando son aseguradoras y
eps para tener esas dos respuestas una, EN CONCILIACION EPS ACEPTA GLOSA O
LEVANTA GLOSA Y LA OTRA QUE DIGA EN CONCILIACION ASEGURADORA ACPETA O LEVANTA
GLOSA». Lo que escogió ese día (registro, MC-13 a MC-15):

1. Lo de levantar nombra a la entidad: «EN CONCILIACION EPS LEVANTA GLOSA» o
   «… ASEGURADORA LEVANTA GLOSA». Lo de aceptar también la nombró ese día,
   pero Yesid lo corrigió el mismo 19-10: «me había equivocado y es EN
   CONCILIACION ESE HUS ACEPTA GLOSA…», «DEBE SER FIJO». Quien acepta es el
   hospital: siempre «ESE HUS ACEPTA».
2. «Refacturar» se agrega al final: «… SE REFACTURA POR EL VALOR DE $X.»; si
   solo hay refacturar: «EN CONCILIACION SE REFACTURA POR EL VALOR DE $X».
3. EPS o ASEGURADORA se escoge en «Datos del acta»; el motor marca
   ASEGURADORA si la razón social lo dice.
4. Las que no son ni EPS ni aseguradora (ADRES, Dispensario…) siguen con EPS.

Los datos de las pruebas son inventados.
"""

from __future__ import annotations

import io

import openpyxl
import pytest

from app.services import mesa_conciliacion as mesa
from tests.test_api.test_mesa_conciliacion import cliente, db  # noqa: F401
from tests.test_api.test_mesa_lo_ya_aceptado_y_el_texto import (
    MODELO,
    _abrir_hoja,
    _hoja_nueva_eps,
    _la_factura_del_pantallazo,
)

ASEG = "ASEGURADORA"


# ══ 1. La frase ═════════════════════════════════════════════════════════
class TestLaFraseConLaEntidad:
    def test_con_aseguradora_acepta_el_hospital(self):
        """«DEBE SER FIJO» (Yesid, 19-10-2026): quien acepta es el hospital."""
        assert mesa.texto_de_la_conciliacion("mayor mvc", 2000, 0, 1000, 3000, quien=ASEG) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC."
        )

    def test_con_eps_acepta_el_hospital(self):
        assert mesa.texto_de_la_conciliacion("mayor mvc", 3000, 0, 0, 3000) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $3.000 "
            "POR CONCEPTO DE, MAYOR MVC."
        )

    @pytest.mark.parametrize("quien", ["EPS", ASEG, "ARL", ""])
    def test_aceptar_nunca_nombra_a_la_entidad(self, quien):
        frase = mesa.texto_de_la_conciliacion("x", 1000, 0, 0, 3000, quien=quien)
        assert frase.startswith("EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL")

    def test_aseguradora_levanta(self):
        assert mesa.texto_de_la_conciliacion(None, 0, 3000, 0, 3000, quien=ASEG) == (
            "EN CONCILIACION ASEGURADORA LEVANTA GLOSA"
        )
        assert mesa.texto_de_la_conciliacion(None, 0, 3000, 0, 3000) == mesa.FRASE_EPS_LEVANTA

    def test_aseguradora_acepta_y_levanta_la_diferencia(self):
        assert mesa.texto_de_la_conciliacion("x", 2000, 1000, 0, 3000, quien=ASEG) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, X. ASEGURADORA LEVANTA LA DIFERENCIA POR EL VALOR DE $1.000."
        )

    def test_el_ratificado_no_nombra_a_nadie(self):
        assert (
            mesa.texto_de_la_conciliacion(None, 0, 0, 3000, 3000, quien=ASEG) == mesa.FRASE_RATIFICA
        )

    def test_una_palabra_rara_vale_como_eps(self):
        assert mesa.texto_de_la_conciliacion(None, 0, 3000, 0, 3000, quien="ARL") == (
            mesa.FRASE_EPS_LEVANTA
        )


class TestRefacturar:
    def test_se_agrega_a_la_frase_de_aceptar(self):
        assert mesa.texto_de_la_conciliacion(
            "mayor mvc", 2000, 0, 0, 2000, refacturar=2000, quien=ASEG
        ) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC. SE REFACTURA POR EL VALOR DE $2.000."
        )

    def test_va_despues_de_lo_que_levanta(self):
        assert mesa.texto_de_la_conciliacion("x", 2000, 1000, 0, 3000, refacturar=500) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO "
            "DE, X. EPS LEVANTA LA DIFERENCIA POR EL VALOR DE $1.000. SE REFACTURA POR EL "
            "VALOR DE $500."
        )

    def test_con_las_frases_fijas(self):
        assert mesa.texto_de_la_conciliacion(None, 0, 3000, 0, 3000, refacturar=3000) == (
            "EN CONCILIACION EPS LEVANTA GLOSA. SE REFACTURA POR EL VALOR DE $3.000."
        )
        assert mesa.texto_de_la_conciliacion(None, 0, 0, 3000, 3000, refacturar=100) == (
            mesa.FRASE_RATIFICA + ". SE REFACTURA POR EL VALOR DE $100."
        )

    def test_solo_refacturar(self):
        assert mesa.texto_de_la_conciliacion("lo que sea", 0, 0, 0, 3000, refacturar=3000) == (
            "EN CONCILIACION SE REFACTURA POR EL VALOR DE $3.000"
        )

    def test_sin_refacturar_la_frase_no_cambia(self):
        assert "REFACTURA" not in mesa.texto_de_la_conciliacion("x", 2000, 0, 0, 3000)

    def test_un_texto_escrito_a_mano_no_se_toca(self):
        escrito = "EN CONCILIACION SE ACUERDA PAGO PARCIAL"
        assert (
            mesa.texto_de_la_conciliacion(None, 2000, 0, 0, 3000, libre=escrito, refacturar=1)
            == escrito
        )


class TestLoQueYaEstaEscrito:
    """Lo guardado se vuelve a leer: de una frase del motor sale su concepto,
    y una frase fija no se vuelve concepto."""

    @pytest.mark.parametrize(
        "escrito",
        [
            "EN CONCILIACION ASEGURADORA ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC.",
            "EN CONCILIACION EPS ACEPTA GLOSA TOTAL POR EL VALOR DE $2.000 POR CONCEPTO "
            "DE, MAYOR MVC. SE REFACTURA POR EL VALOR DE $2.000.",
            "EN CONCILIACION ASEGURADORA ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR "
            "CONCEPTO DE, MAYOR MVC. ASEGURADORA LEVANTA LA DIFERENCIA POR EL VALOR DE "
            "$1.000. SE REFACTURA POR EL VALOR DE $500.",
            # La de siempre (MC-01), que es la de hoy otra vez.
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR "
            "CONCEPTO DE, MAYOR MVC.",
        ],
    )
    def test_de_la_frase_sale_el_concepto(self, escrito):
        assert mesa.leer_lo_escrito(escrito) == ("MAYOR MVC", None)
        assert mesa.es_frase_armada(escrito)

    @pytest.mark.parametrize(
        "escrito",
        [
            "EN CONCILIACION ASEGURADORA LEVANTA GLOSA",
            "en conciliación aseguradora levanta glosa.",
            "EN CONCILIACION EPS LEVANTA GLOSA. SE REFACTURA POR EL VALOR DE $3.000.",
            "EN CONCILIACION SE REFACTURA POR EL VALOR DE $3.000",
            "EN CONCILIACION SE RATIFICA GLOSA, SIN ACUERDO ENTRE LAS PARTES. SE "
            "REFACTURA POR EL VALOR DE $100.",
        ],
    )
    def test_las_frases_fijas_no_son_concepto(self, escrito):
        assert mesa.leer_lo_escrito(escrito) == (None, None)
        assert mesa.es_frase_armada(escrito)

    def test_un_texto_que_solo_empieza_igual_se_respeta(self):
        escrito = "EN CONCILIACION ASEGURADORA LEVANTA GLOSA Y PAGA EN 30 DIAS"
        assert mesa.leer_lo_escrito(escrito) == (None, escrito)


# ══ 2. Quién es aseguradora ═════════════════════════════════════════════
class TestElTipoDeEntidad:
    @pytest.mark.parametrize(
        "razon_social,tipo",
        [
            ("POSITIVA COMPAÑIA DE SEGUROS S.A.", "ASEGURADORA"),
            ("LA PREVISORA S.A. COMPAÑÍA DE SEGUROS", "ASEGURADORA"),
            ("SEGUROS DEL ESTADO S.A.", "ASEGURADORA"),
            ("ASEGURADORA SOLIDARIA DE COLOMBIA", "ASEGURADORA"),
            ("AXA COLPATRIA SEGUROS S.A.", "ASEGURADORA"),
            ("NUEVA EPS S.A.", "EPS"),
            ("EPS SURAMERICANA S.A.", "EPS"),
            ("ADMINISTRADORA DE LOS RECURSOS DEL SISTEMA - ADRES", "EPS"),
            ("DISPENSARIO MEDICO BUCARAMANGA", "EPS"),
            ("", "EPS"),
        ],
    )
    def test_lo_sugiere_la_razon_social(self, razon_social, tipo):
        assert mesa.tipo_de_entidad_sugerido(razon_social) == tipo

    def test_manda_lo_que_escoge_el_gestor(self):
        class M:
            razon_social = "POSITIVA COMPAÑIA DE SEGUROS S.A."
            tipo_entidad = "EPS"

        assert mesa.tipo_de_entidad(M) == "EPS"
        M.tipo_entidad = None
        assert mesa.tipo_de_entidad(M) == "ASEGURADORA"
        M.tipo_entidad = "CUALQUIER COSA"
        assert mesa.tipo_de_entidad(M) == "ASEGURADORA"


# ══ 3. En la mesa ═══════════════════════════════════════════════════════
def _mesa(cliente):  # noqa: F811
    return _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))


def _patch(cliente, m, n, cambios):  # noqa: F811
    r = cliente.patch(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][n]['id']}", json=cambios)
    assert r.status_code == 200, r.text
    return r.json()


def _linea(cliente, m, n):  # noqa: F811
    return cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][n]


def _encabezado(cliente, m, datos):  # noqa: F811
    r = cliente.put(f"/conciliaciones/mesa/{m['id']}/encabezado", json=datos)
    assert r.status_code == 200, r.text
    return r.json()


class TestEnLaMesa:
    def test_la_aseguradora_cambia_la_frase_de_toda_la_mesa(self, cliente, db, monkeypatch):  # noqa: F811
        # P-73: la sugerencia sale del NIT en la ficha de entidades. Aquí el NIT
        # no está en la ficha, así que manda la razón social, como antes.
        monkeypatch.setattr("app.services.radicacion_entidades.entidad_por_nit", lambda nit: None)
        m = _mesa(cliente)
        _patch(cliente, m, 0, {"levanta_entidad": "999.999.999"})
        assert _linea(cliente, m, 0)["texto_conciliacion"] == mesa.FRASE_EPS_LEVANTA
        r = _encabezado(cliente, m, {"razon_social": "POSITIVA COMPAÑIA DE SEGUROS S.A."})
        assert r["frases_cambian"] is True
        assert r["tipo_entidad"] == "" and r["tipo_entidad_efectivo"] == "ASEGURADORA"
        assert _linea(cliente, m, 0)["texto_conciliacion"] == mesa.FRASE_ASEGURADORA_LEVANTA
        # Lo guardado también queda con la palabra de hoy.
        from app.models.db import MesaLineaRecord

        guardado = db.get(MesaLineaRecord, m["lineas"][0]["id"]).texto_conciliacion
        assert guardado == mesa.FRASE_ASEGURADORA_LEVANTA

    def test_el_gestor_la_cambia_y_la_devuelve(self, cliente):  # noqa: F811
        """Cambia quien LEVANTA; quien acepta sigue siendo el hospital."""
        m = _mesa(cliente)
        _patch(
            cliente,
            m,
            0,
            {"acepta_ips": 2000, "levanta_entidad": 1436, "texto_conciliacion": "mayor mvc"},
        )
        r = _encabezado(cliente, m, {"tipo_entidad": "ASEGURADORA"})
        assert r["frases_cambian"] is True
        frase = _linea(cliente, m, 0)["texto_conciliacion"]
        assert frase.startswith("EN CONCILIACION ESE HUS ACEPTA GLOSA")
        assert "ASEGURADORA LEVANTA LA DIFERENCIA" in frase
        # Vacío: vuelve a la de la razón social (NUEVA EPS → EPS).
        r = _encabezado(cliente, m, {"tipo_entidad": ""})
        assert r["tipo_entidad_efectivo"] == "EPS" and r["frases_cambian"] is True
        frase = _linea(cliente, m, 0)["texto_conciliacion"]
        assert frase.startswith("EN CONCILIACION ESE HUS ACEPTA GLOSA")
        assert "EPS LEVANTA LA DIFERENCIA" in frase
        # Lo mismo otra vez: nada cambia.
        assert _encabezado(cliente, m, {"tipo_entidad": ""})["frases_cambian"] is False

    def test_lo_guardado_con_aseguradora_acepta_sale_con_ese_hus(self, cliente, db):  # noqa: F811
        """Lo que se trabajó entre el 19-10 y la corrección quedó guardado
        con «ASEGURADORA ACEPTA»: sin tocarlo, sale con «ESE HUS ACEPTA» en la
        mesa y en el acta (la frase se arma con los valores de hoy)."""
        from app.models.db import MesaLineaRecord

        m = _mesa(cliente)
        renglon = db.get(MesaLineaRecord, m["lineas"][0]["id"])
        renglon.acepta_ips, renglon.ratificado = 2000, 1436
        renglon.concepto_conciliacion = None
        renglon.texto_conciliacion = (
            "EN CONCILIACION ASEGURADORA ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR "
            "CONCEPTO DE, MAYOR MVC."
        )
        db.commit()
        assert _linea(cliente, m, 0)["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR "
            "CONCEPTO DE, MAYOR MVC."
        )

    def test_otro_tipo_no_se_acepta(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        r = cliente.put(f"/conciliaciones/mesa/{m['id']}/encabezado", json={"tipo_entidad": "ARL"})
        assert r.status_code == 422

    def test_la_mesa_dice_el_tipo(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()
        assert d["tipo_entidad"] == "" and d["tipo_entidad_efectivo"] == "EPS"
        assert d["tipo_entidad_sugerido"] == "EPS"

    def test_refacturar_rehace_la_frase_al_instante(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        _patch(cliente, m, 0, {"acepta_ips": 2000, "texto_conciliacion": "mayor mvc"})
        d = _patch(cliente, m, 0, {"valor_refacturar": "2.000"})
        assert d["texto_conciliacion"].endswith("MAYOR MVC. SE REFACTURA POR EL VALOR DE $2.000.")
        # Y si se borra, la frase vuelve a la de antes.
        d = _patch(cliente, m, 0, {"valor_refacturar": "0"})
        assert d["texto_conciliacion"].endswith("MAYOR MVC.")

    def test_solo_refacturar_bloquea_la_casilla(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = _patch(cliente, m, 0, {"valor_refacturar": "5.000"})
        assert d["texto_conciliacion"] == "EN CONCILIACION SE REFACTURA POR EL VALOR DE $5.000"
        assert d["texto_bloqueado"] is True
        linea = _linea(cliente, m, 0)
        assert linea["texto_conciliacion"] == d["texto_conciliacion"]

    def test_un_renglon_sin_nada_sigue_en_blanco(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        assert _linea(cliente, m, 1)["texto_conciliacion"] == ""


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElActa:
    def test_el_acta_y_la_nota_credito_dicen_aseguradora(self, cliente, monkeypatch):  # noqa: F811
        """Con una aseguradora: acepta el hospital y levanta la ASEGURADORA."""
        # P-73: la sugerencia sale del NIT en la ficha de entidades. Aquí el NIT
        # no está en la ficha, así que manda la razón social, como antes.
        monkeypatch.setattr("app.services.radicacion_entidades.entidad_por_nit", lambda nit: None)
        m = _mesa(cliente)
        _encabezado(cliente, m, {"razon_social": "LA PREVISORA S.A. COMPAÑIA DE SEGUROS"})
        _patch(
            cliente,
            m,
            0,
            {
                "acepta_ips": 2000,
                "levanta_entidad": 1436,
                "texto_conciliacion": "mayor mvc",
                "valor_refacturar": "2.000",
            },
        )
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        assert r.status_code == 200
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        textos = [
            str(c.value)
            for fila in ws.iter_rows(min_row=12)
            for c in fila
            if isinstance(c.value, str) and c.value.startswith("EN CONCILIACION")
        ]
        assert textos, "el acta no trae la frase"
        assert all(t.startswith("EN CONCILIACION ESE HUS ACEPTA") for t in textos)
        assert all("ASEGURADORA LEVANTA LA DIFERENCIA" in t for t in textos)
        assert all(t.endswith("SE REFACTURA POR EL VALOR DE $2.000.") for t in textos)

    def test_la_revision_del_acta_entiende_las_frases_nuevas(self):
        from app.services import acta_conciliacion_excel as acta

        nueva = "EN CONCILIACION ASEGURADORA ACEPTA GLOSA TOTAL POR EL VALOR DE $1.000."
        assert acta._acepta_sin_concepto(nueva)
        assert acta._frase_contradice(nueva, acepta=0)
        assert not acta._frase_contradice(nueva, acepta=1000)
        assert acta._frase_contradice("EN CONCILIACION ASEGURADORA LEVANTA GLOSA", acepta=500)
        # Las de antes se siguen revisando.
        vieja = "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $1.000."
        assert acta._acepta_sin_concepto(vieja) and acta._frase_contradice(vieja, acepta=0)


# ══ 4. Lo que encontró la revisión en contra del 19-10-2026 ══════════════
class TestSoloRefacturarNoDecideElRenglon:
    def test_no_queda_ratificado_al_cambiar_por_conciliar(self, cliente, db):  # noqa: F811
        from app.models.db import MesaLineaRecord

        m = _mesa(cliente)
        d = _patch(cliente, m, 0, {"valor_refacturar": "5.000"})
        assert d["texto_conciliacion"].startswith("EN CONCILIACION SE REFACTURA")
        assert db.get(MesaLineaRecord, m["lineas"][0]["id"]).texto_conciliacion is None
        glosado = m["lineas"][0]["glosa_inicial"]
        d = _patch(cliente, m, 0, {"por_conciliar": str(int(glosado) - 100)})
        linea = _linea(cliente, m, 0)
        assert linea["ratificado"] == 0, "quedó RATIFICADO sin que nadie lo decidiera"
        assert linea["texto_conciliacion"].startswith("EN CONCILIACION SE REFACTURA")

    def test_el_acta_bajada_y_subida_sigue_sin_decidir(self):
        from app.services.acta_conciliacion_excel import LineaActa

        ln = LineaActa(
            fila_excel=12,
            glosa_inicial=5000,
            ratificado=5000,
            texto_conciliacion="EN CONCILIACION SE REFACTURA POR EL VALOR DE $5.000",
            valor_refacturar=5000,
        )
        assert ln.sin_decidir

    def test_con_un_ratificado_parcial_la_casilla_sigue_abierta(self):
        assert (
            mesa.texto_de_la_conciliacion("mayor mvc", 0, 0, 1000, 3000, refacturar=500)
            == "MAYOR MVC"
        )

        class L:
            acepta_ips, levanta_entidad, ratificado, por_conciliar = 0.0, 0.0, 1000.0, 3000.0
            valor_refacturar = 500.0
            concepto_conciliacion, texto_conciliacion = "MAYOR MVC", None

        assert mesa.estado_del_texto(L)["texto_bloqueado"] is False

    def test_la_revision_del_acta_ve_la_contradiccion(self):
        from app.services import acta_conciliacion_excel as acta

        frase = "EN CONCILIACION SE REFACTURA POR EL VALOR DE $1.000"
        assert acta._frase_contradice(frase, acepta=1000)


class TestLaMesaCerrada:
    def test_no_cambia_el_tipo_ni_las_frases(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        _patch(cliente, m, 0, {"levanta_entidad": "999.999.999"})
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 200
        r = _encabezado(cliente, m, {"tipo_entidad": "ASEGURADORA"})
        assert r["frases_cambian"] is False and r["tipo_entidad_efectivo"] == "EPS"
        assert _linea(cliente, m, 0)["texto_conciliacion"] == mesa.FRASE_EPS_LEVANTA

    def test_sale_con_la_frase_que_tenia_al_cerrarla(self, cliente, db):  # noqa: F811
        from app.models.db import MesaConciliacionRecord, MesaLineaRecord

        m = _mesa(cliente)
        _patch(cliente, m, 0, {"acepta_ips": 2000, "texto_conciliacion": "mayor mvc"})
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 200
        # Un acta firmada con la frase que salió la mañana del 19-10-2026,
        # antes de la corrección («DEBE SER FIJO»).
        vieja = (
            "EN CONCILIACION ASEGURADORA ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC."
        )
        db.get(MesaLineaRecord, m["lineas"][0]["id"]).texto_conciliacion = vieja
        db.get(MesaConciliacionRecord, m["id"]).razon_social = "POSITIVA COMPAÑIA DE SEGUROS"
        db.commit()
        assert _linea(cliente, m, 0)["texto_conciliacion"] == vieja

    def test_reabrir_y_cerrar_la_deja_con_ese_hus(self, cliente, db):  # noqa: F811
        """Lo que se le dice a Yesid: una mesa que se cerró el 19-10 con
        «ASEGURADORA ACEPTA» se arregla con «Reabrir» y volver a cerrar."""
        from app.models.db import MesaConciliacionRecord, MesaLineaRecord

        m = _mesa(cliente)
        _patch(cliente, m, 0, {"acepta_ips": 2000, "texto_conciliacion": "mayor mvc"})
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 200
        db.get(MesaLineaRecord, m["lineas"][0]["id"]).texto_conciliacion = (
            "EN CONCILIACION ASEGURADORA ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC."
        )
        db.get(MesaConciliacionRecord, m["id"]).razon_social = "POSITIVA COMPAÑIA DE SEGUROS"
        db.commit()
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/reabrir").status_code == 200
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 200
        bien = (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC."
        )
        assert _linea(cliente, m, 0)["texto_conciliacion"] == bien
        db.expire_all()
        assert db.get(MesaLineaRecord, m["lineas"][0]["id"]).texto_conciliacion == bien


class TestElServidorDiceSiEsFraseDelMotor:
    def test_viene_en_el_renglon(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = _patch(cliente, m, 0, {"acepta_ips": 2000, "texto_conciliacion": "mayor mvc"})
        assert d["frase_armada"] is True
        assert _linea(cliente, m, 0)["frase_armada"] is True
        d = _patch(cliente, m, 0, {"texto_conciliacion": "EN CONCILIACION EPS ACEPTA GLOSA"})
        assert d["frase_armada"] is False
