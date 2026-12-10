"""La mesa de conciliación: el acta vive en el motor mientras se trabaja.

Antes el acta se bajaba en Excel y se llenaba por fuera. Una audiencia con
la EPS dura horas: si se cerraba el archivo sin guardar, o dos personas lo
abrían a la vez, el trabajo se perdía o se pisaba.

Lo que estas pruebas cuidan:

  · que lo que trajo la EPS **no se pueda editar** — si el valor objetado se
    pudiera cambiar, el acta dejaría de cuadrar con lo que la EPS mandó y la
    mesa se discutiría sobre cifras distintas;
  · que lo que decide la mesa se guarde renglón por renglón y sobreviva a
    cerrar el navegador;
  · que la contabilidad salga del DGH cuando se puede, y **no se invente**
    cuando el centro de costo no está en el catálogo;
  · que una mesa cerrada no admita cambios, y que al cerrarla se aprenda.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.database import Base, get_db
from app.main import app
from app.models.db import (
    ConceptoGlosaRecord,
    ConciliacionTipificacionRecord,
    MesaConciliacionRecord,
    MesaLineaRecord,
    UsuarioRecord,
)
from tests.test_services.test_acta_un_solo_archivo import (
    SOS,
    _acta_empezada,
    _hoja_de_trabajo,
)

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_2026.xlsx"

CABECERA = [
    "RADICADO",
    "PREFIJO",
    "FACTURA",
    "FECHA ATENCION",
    "FECHA RADICACION",
    "VALOR FACTURA",
    "CODIGO CONCEPTO DE GLOSA",
    "MOTIVO DE GLOSA",
    "VALOR OBJETADO",
    "SERVICIO OBJETADO",
    "NUMERO ACTA RESPUESTA",
]


def _excel(filas):
    wb = openpyxl.Workbook()
    for f in filas:
        wb.active.append(f)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _eps(*glosas):
    filas = [CABECERA]
    for factura, cod, valor in glosas:
        filas.append(
            [
                "560611",
                "HUS",
                factura,
                date(2025, 9, 1),
                date(2025, 10, 7),
                1_000_000,
                cod,
                "MOTIVO",
                valor,
                "SERVICIO",
                "AR002328",
            ]
        )
    return _excel(filas)


def _lista(*facturas):
    return _excel([[f] for f in facturas])


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    s = sessionmaker(bind=eng)()
    try:
        yield s
    finally:
        s.close()
        eng.dispose()


@pytest.fixture
def cliente(db):
    usuario = UsuarioRecord(id=1, email="aud@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    for d in (deps.get_auditor_o_superior, deps.get_coordinador_o_admin, deps.get_usuario_actual):
        app.dependency_overrides[d] = lambda: usuario
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


ENCABEZADO = {
    "nit": "901541137",
    "razon_social": "DISPENSARIO MEDICO",
    "numero_acta": "710",
    "periodo": "SEP 2026",
    "fecha_conciliacion": "2026-09-08",
}


def _abrir(cliente, lista, eps, **extra):
    return cliente.post(
        "/conciliaciones/mesa/abrir",
        files={"facturas": ("l.xlsx", lista), "archivo_eps": ("e.xlsx", eps)},
        data={**ENCABEZADO, **extra},
    )


# ══════════════════════════════════════════════════════════════════════════
class TestAbrirLaMesa:
    def test_el_acta_queda_guardada_con_sus_renglones(self, cliente, db):
        r = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685)))
        assert r.status_code == 201, r.text
        m = r.json()
        assert m["estado"] == "ABIERTA"
        assert m["resumen"]["lineas"] == 1
        assert db.query(MesaLineaRecord).filter_by(mesa_id=m["id"]).count() == 1

    def test_nada_llega_repartido(self, cliente):
        """Aceptar, levantar y ratificar se escriben EN la audiencia."""
        linea = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()[
            "lineas"
        ][0]
        assert (linea["acepta_ips"], linea["levanta_entidad"], linea["ratificado"]) == (0, 0, 0)
        assert linea["pendiente"] == linea["glosa_inicial"] == 6685

    def test_lo_que_falta_decidir_viene_marcado(self, cliente):
        linea = _abrir(cliente, _lista("542497"), _eps(("542497", "CL0301", 100))).json()["lineas"][
            0
        ]
        assert linea["tipo_glosa"] == ""
        assert "MIXTA" in linea["aviso"]

    def test_dos_tandas_distintas_se_rechazan_diciendo_por_que(self, cliente):
        r = _abrir(cliente, _lista("542497"), _eps(("420099", "TA0201", 1)))
        assert r.status_code == 422 and "misma tanda" in r.json()["detail"]

    def test_y_no_dejan_una_mesa_vacia_en_la_lista_de_retomar(self, cliente, db):
        """Antes la mesa se creaba y DESPUÉS se avisaba el error: quedaba una
        mesa sin renglones en «Retomar una mesa…»."""
        _abrir(cliente, _lista("542497"), _eps(("420099", "TA0201", 1)))
        assert db.query(MesaConciliacionRecord).count() == 0

    def test_el_aviso_va_solo_en_el_renglon_que_lo_necesita(self, cliente):
        """Caso real (05-10-2026): una factura con un TA y un CL pintaba los
        DOS renglones en ámbar, aunque el TA ya tenía su tipo."""
        m = _abrir(
            cliente, _lista("542497"), _eps(("542497", "TA0201", 100), ("542497", "CL0301", 50))
        ).json()
        por_cod = {x["cod_glosa"]: x for x in m["lineas"]}
        assert not por_cod["TA0201"]["aviso"]
        assert "MIXTA" in por_cod["CL0301"]["aviso"]
        assert m["resumen"]["con_aviso"] == 1


def _abrir_con_uno(cliente, contenido, casilla="facturas", **extra):
    return cliente.post(
        "/conciliaciones/mesa/abrir",
        files={casilla: ("hoja.xlsx", contenido)},
        data=extra,
    )


class TestAbrirLaMesaConUnSoloArchivo:
    """Pedido de Yesid (05-10-2026): «con solo subir un archivo como este me
    arme el acta». La hoja de trabajo ya trae facturas y glosas juntas."""

    def test_con_la_hoja_de_trabajo(self, cliente):
        r = _abrir_con_uno(cliente, _hoja_de_trabajo(*SOS), razon_social="S.O.S.")
        assert r.status_code == 201, r.text
        m = r.json()
        assert m["entrada"]["forma"] == "HOJA_DE_TRABAJO"
        assert m["entrada"]["hoja"] == "BASE TOTAL"
        assert m["resumen"]["lineas"] == 3 and m["resumen"]["glosado"] == 47700
        assert m["razon_social"] == "S.O.S."
        assert {x["radicado"] for x in m["lineas"]} == {""}
        assert {x["tipo_glosa"] for x in m["lineas"]} == {"ADMINISTRATIVA"}

    def test_da_igual_en_cual_casilla_se_suba(self, cliente):
        r = _abrir_con_uno(cliente, _hoja_de_trabajo(*SOS), casilla="archivo_eps")
        assert r.status_code == 201 and r.json()["resumen"]["lineas"] == 3

    def test_el_mismo_archivo_en_las_dos_casillas_cuenta_como_uno(self, cliente):
        """Lo que hizo Yesid el 05-10-2026: subió la hoja de trabajo en las dos."""
        hoja = _hoja_de_trabajo(*SOS)
        r = cliente.post(
            "/conciliaciones/mesa/abrir",
            files={"facturas": ("a.xlsx", hoja), "archivo_eps": ("a.xlsx", hoja)},
        )
        assert r.status_code == 201, r.text
        assert r.json()["entrada"]["forma"] == "HOJA_DE_TRABAJO"

    def test_las_otras_hojas_del_libro_se_dicen(self, cliente):
        hoja = _hoja_de_trabajo(*SOS, otras_hojas={"GLOSAS": [["FACTURA"], ["HUS0000461686"]]})
        m = _abrir_con_uno(cliente, hoja).json()
        assert m["entrada"]["otras_hojas"] == ["GLOSAS"]
        assert {x["factura"] for x in m["lineas"]} == {"HUS0000515888"}

    def test_un_archivo_que_no_es_hoja_ni_acta_se_explica(self, cliente, db):
        r = _abrir_con_uno(cliente, _excel([["hola"], ["mundo"]]))
        assert r.status_code == 422
        assert "VALOR GLOSA INICIAL" in r.json()["detail"]
        assert db.query(MesaConciliacionRecord).count() == 0

    def test_sin_ningun_archivo(self, cliente):
        r = cliente.post("/conciliaciones/mesa/abrir", data=ENCABEZADO)
        assert r.status_code == 422 and "hoja de trabajo" in r.json()["detail"]


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestAbrirLaMesaConUnActaYaEmpezada:
    def test_sigue_desde_donde_iba(self, cliente):
        r = _abrir_con_uno(cliente, _acta_empezada())
        assert r.status_code == 201, r.text
        m = r.json()
        assert m["entrada"]["forma"] == "ACTA"
        assert m["numero_acta"] == "SOS-01"
        x = m["lineas"][0]
        assert (x["acepta_ips"], x["levanta_entidad"], x["pendiente"]) == (300, 700, 0)
        assert x["texto_conciliacion"] == "SE ACEPTA EL MAYOR VALOR DE LA CONSULTA"
        assert m["resumen"]["sin_repartir"] == 2

    def test_y_al_descargarla_sale_con_todo_lo_que_traia(self, cliente):
        from app.services.acta_conciliacion_excel import leer_acta

        m = _abrir_con_uno(cliente, _acta_empezada()).json()
        acta = leer_acta(cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx").content)
        assert (acta.lineas[0].acepta_ips, acta.lineas[0].levanta_entidad) == (300, 700)
        assert acta.lineas[0].texto_conciliacion == "SE ACEPTA EL MAYOR VALOR DE LA CONSULTA"


class TestLaContabilidadSaleDelDGH:
    def test_con_el_centro_de_costo_cargado_se_llena_sola(self, cliente, db):
        db.add(
            ConceptoGlosaRecord(
                glosa_id=1,
                factura="HUS0000542497",
                codigo_glosa="TA0201",
                centro_costo="732101 - UCI ADULTOS",
            )
        )
        db.commit()
        linea = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()[
            "lineas"
        ][0]
        assert linea["centro_costo"] == "732101 - UCI ADULTOS"
        assert linea["cuenta_contable"] == "43122801"
        # 020 es el concepto de ACTAS. El de glosa inicial (004) sería otro
        # asiento: una conciliación es siempre por acta.
        assert linea["concepto_nota"] == "020"

    def test_un_centro_que_no_esta_en_el_catalogo_no_se_inventa(self, cliente, db):
        """El DGH maneja más centros que el catálogo de contabilidad.
        Acercarlo al más parecido sería un asiento mal hecho."""
        db.add(
            ConceptoGlosaRecord(
                glosa_id=1,
                factura="HUS0000542497",
                codigo_glosa="TA0201",
                centro_costo="734005 - LABORATORIO - INMUNOLOGIA",
            )
        )
        db.commit()
        linea = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()["lineas"][
            0
        ]
        assert linea["centro_costo"] == "734005 - LABORATORIO - INMUNOLOGIA"
        assert linea["cuenta_contable"] == "" and linea["concepto_nota"] == ""

    def test_sin_dato_del_dgh_las_tres_van_vacias(self, cliente):
        linea = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()["lineas"][
            0
        ]
        assert (linea["centro_costo"], linea["cuenta_contable"]) == ("", "")


class TestLaPlataSeEscribeComoEnColombia:
    """CASO REAL (05-10-2026, mesa con S.O.S., ACTA_SINAC_5.xlsm). Yesid
    escribió «25.100» en LEVANTA y el motor guardó 25,1: el punto de miles
    leído como decimal. Los 9 renglones quedaron así; la mesa decía «Levanta
    EPS $551» de $551.000, y el acta descargada traía 25,1 en la casilla O12.

    Se rompía en DOS sitios: la casilla de la pantalla era de tipo número
    (`parseFloat("25.100")` = 25,1) y la ruta declaraba el valor como
    decimal, que convierte el texto «25.100» en 25,1 antes de leerlo.
    """

    def _una(self, cliente, valor=93400):
        m = _abrir(cliente, _lista("515888"), _eps(("515888", "CO0801", valor))).json()
        return m["id"], m["lineas"][0]["id"]

    @pytest.mark.parametrize(
        "escrito, guardado",
        [
            ("25.100", 25100),  # el caso real
            ("25,100", 25100),
            ("25100", 25100),
            ("$ 25.100", 25100),  # lo que muestra la casilla después de guardar
            ("1.234.567", 1234567),
            ("25.100,50", 25100.5),
            (25100, 25100),  # «todo L» manda el número
        ],
    )
    def test_el_valor_escrito_se_lee_en_pesos_colombianos(self, cliente, escrito, guardado):
        mid, lid = self._una(cliente, valor=2_000_000)
        r = cliente.patch(
            f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"levanta_entidad": escrito}
        )
        assert r.status_code == 200, r.text
        assert r.json()["valores"]["levanta_entidad"] == guardado
        linea = cliente.get(f"/conciliaciones/mesa/{mid}").json()["lineas"][0]
        assert linea["levanta_entidad"] == guardado

    def test_el_renglon_real_de_sos_queda_en_cero_pendiente(self, cliente):
        mid, lid = self._una(cliente, valor=25100)
        d = cliente.patch(
            f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"levanta_entidad": "25.100"}
        ).json()
        assert d["pendiente"] == 0
        assert d["resumen"]["levanta_entidad"] == 25100

    @pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
    def test_y_el_acta_descargada_trae_los_pesos_bien(self, cliente):
        from app.services.acta_conciliacion_excel import leer_acta

        mid, lid = self._una(cliente, valor=25100)
        cliente.patch(f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"levanta_entidad": "25.100"})
        acta = leer_acta(cliente.get(f"/conciliaciones/mesa/{mid}/acta.xlsx").content)
        assert acta.lineas[0].levanta_entidad == 25100

    def test_un_valor_que_no_es_plata_no_rompe_la_mesa(self, cliente):
        mid, lid = self._una(cliente)
        r = cliente.patch(f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"acepta_ips": "abc"})
        assert r.status_code == 200 and r.json()["valores"]["acepta_ips"] == 0

    def test_la_casilla_de_la_pantalla_manda_lo_escrito_sin_convertirlo(self):
        html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
            encoding="utf-8"
        )
        # Desde el 06-10-2026 el ratificado se calcula solo: las casillas de
        # plata son Acepta IPS, Levanta EPS y Refacturar.
        bloque = html[html.index("['acepta_ips','levanta_entidad'].map") :][:3200]
        assert 'type="number"' not in bloque
        assert "parseFloat(this.value)" not in bloque
        assert "inputmode=" in bloque and "fmtNum(" in bloque
        assert "{valor_refacturar: this.value}, this)" in bloque
        guardar = html[html.index("async function _mesaGuardar(") :][:1500]
        assert "d.valores" in guardar


class TestTrabajarLaMesa:
    def _una(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        return m["id"], m["lineas"][0]["id"]

    def test_lo_que_se_escribe_se_guarda_y_sobrevive(self, cliente):
        mid, lid = self._una(cliente)
        r = cliente.patch(
            f"/conciliaciones/mesa/{mid}/linea/{lid}",
            json={"levanta_entidad": 6685, "texto_conciliacion": "SE LEVANTA LA GLOSA"},
        )
        assert r.status_code == 200 and r.json()["pendiente"] == 0

        # Como si el auditor cerrara el navegador y volviera.
        linea = cliente.get(f"/conciliaciones/mesa/{mid}").json()["lineas"][0]
        assert linea["levanta_entidad"] == 6685
        # Si la EPS levanta y el hospital no acepta nada, la frase es fija
        # (decisión de Yesid, 13-10-2026): lo escrito no reemplaza la frase.
        assert linea["texto_conciliacion"] == "EN CONCILIACION EPS LEVANTA GLOSA"
        assert linea["texto_bloqueado"] is True

    def test_lo_que_trajo_la_eps_no_se_puede_cambiar(self, cliente):
        """El valor objetado y el código son de la EPS. Si se pudieran editar,
        el acta dejaría de cuadrar con lo que ella mandó."""
        mid, lid = self._una(cliente)
        cliente.patch(
            f"/conciliaciones/mesa/{mid}/linea/{lid}",
            json={"glosa_inicial": 1, "cod_glosa": "XX9999", "factura": "OTRA"},
        )
        linea = cliente.get(f"/conciliaciones/mesa/{mid}").json()["lineas"][0]
        assert linea["glosa_inicial"] == 6685
        assert linea["cod_glosa"] == "TA0201"

    def test_el_resumen_se_recalcula_a_cada_cambio(self, cliente):
        mid, lid = self._una(cliente)
        r = cliente.patch(f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"acepta_ips": 6685})
        assert r.json()["resumen"]["acepta_ips"] == 6685
        assert r.json()["resumen"]["sin_repartir"] == 0

    def test_se_puede_repartir_de_mas_sin_que_el_motor_estorbe(self, cliente):
        """En una mesa se tantea y se corrige. Bloquear a mitad de una
        negociación molesta; el descuadre se ve en el pendiente."""
        mid, lid = self._una(cliente)
        r = cliente.patch(f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"ratificado": 99999})
        assert r.status_code == 200 and r.json()["pendiente"] < 0

    def test_resolver_el_tipo_le_quita_el_aviso(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "CL0301", 100))).json()
        assert m["lineas"][0]["aviso"]
        cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}",
            json={"tipo_glosa": "MEDICO"},
        )
        assert cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][0]["aviso"] == ""

    def test_un_renglon_de_otra_mesa_no_se_toca(self, cliente):
        mid_a, _ = self._una(cliente)
        _, lid_b = self._una(cliente)
        r = cliente.patch(f"/conciliaciones/mesa/{mid_a}/linea/{lid_b}", json={"acepta_ips": 1})
        assert r.status_code == 404


class TestCerrarYReabrir:
    def _una(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        return m["id"], m["lineas"][0]["id"]

    def test_al_cerrar_se_aprende_la_tipificacion(self, cliente, db):
        mid, _ = self._una(cliente)
        r = cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
        assert r.status_code == 200 and r.json()["aprendido"]["nuevas"] == 1
        fila = db.query(ConciliacionTipificacionRecord).one()
        assert (fila.factura_clave, fila.cod_glosa, fila.tipo_glosa) == (
            "542497",
            "TA0201",
            "ADMINISTRATIVA",
        )

    def test_una_mesa_cerrada_no_admite_cambios(self, cliente):
        mid, lid = self._una(cliente)
        cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
        r = cliente.patch(f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"acepta_ips": 1})
        assert r.status_code == 409

    def test_se_puede_cerrar_con_renglones_pendientes(self, cliente):
        """Hay actas que quedan a medias para una segunda sesión. Se cierra,
        pero el parte dice cuántos quedaron."""
        mid, _ = self._una(cliente)
        r = cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
        assert r.json()["resumen"]["sin_repartir"] == 1

    def test_si_la_memoria_falla_la_mesa_SE_CIERRA_IGUAL(self, cliente, monkeypatch):
        """Aprender es un extra; cerrar es lo que el auditor vino a hacer.

        Caso real (07-09-2026): en el PC del hospital cerrar contestó «no se
        pudo» sobre una mesa de 146 renglones ya trabajada. La audiencia
        terminada y el acta sin cerrar por un accesorio.
        """
        from app.services import acta_conciliacion_armar as armador

        mid, _ = self._una(cliente)

        def revienta(*a, **kw):
            raise RuntimeError("no such table: conciliacion_tipificacion")

        monkeypatch.setattr(armador, "aprender", revienta)
        r = cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
        assert r.status_code == 200
        assert r.json()["estado"] == "CERRADA"
        # Y se dice qué pasó, en vez de fingir que se guardó.
        assert "no se pudo guardar la tipificación" in r.json()["aviso_memoria"]
        assert "conciliacion_tipificacion" in r.json()["aviso_memoria"]

    def test_y_queda_cerrada_de_verdad(self, cliente, monkeypatch):
        from app.services import acta_conciliacion_armar as armador

        mid, lid = self._una(cliente)
        monkeypatch.setattr(
            armador, "aprender", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("x"))
        )
        cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
        assert (
            cliente.patch(
                f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"acepta_ips": 1}
            ).status_code
            == 409
        )

    def test_reabrir_devuelve_la_mesa_al_trabajo(self, cliente):
        mid, lid = self._una(cliente)
        cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
        assert cliente.post(f"/conciliaciones/mesa/{mid}/reabrir").status_code == 200
        assert (
            cliente.patch(
                f"/conciliaciones/mesa/{mid}/linea/{lid}", json={"acepta_ips": 1}
            ).status_code
            == 200
        )

    def test_lo_aprendido_llena_la_proxima_mesa(self, cliente):
        """«Son las mismas cuentas de siempre»: lo que decidió el médico
        auditor no se vuelve a preguntar."""
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "CL0301", 100))).json()
        cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}",
            json={"tipo_glosa": "MEDICO"},
        )
        cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar")

        otra = _abrir(cliente, _lista("542497"), _eps(("542497", "CL0301", 100))).json()
        assert otra["lineas"][0]["tipo_glosa"] == "MEDICO"
        assert otra["lineas"][0]["aviso"] == ""


class TestElDetalleParaRefutarEnLaMesa:
    """Cuando la EPS sostiene una glosa: ¿qué tenemos para refutarla?"""

    def _con_glosa_en_el_motor(self, cliente, db):
        from app.models.db import GlosaRecord

        db.add(
            GlosaRecord(
                eps="COOSALUD",
                factura="HUS0000542497",
                codigo_glosa="TA0201",
                valor_objetado=6685,
                estado="PENDIENTE",
                workflow_state="RESPONDIDA",
                etapa="OBJECION",
                dictamen="<div>ESE HUS NO ACEPTA LA GLOSA</div>",
            )
        )
        db.commit()
        return _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()

    def test_el_renglon_se_enlaza_con_la_glosa_del_motor(self, cliente, db):
        m = self._con_glosa_en_el_motor(cliente, db)
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
        assert d["glosa_id"]
        assert d["glosa"]["dictamen"], "sin el dictamen no hay con qué refutar en la mesa"
        assert d["glosa"]["workflow_state"] == "RESPONDIDA"

    def test_una_glosa_que_el_motor_no_tiene_lo_dice_sin_fallar(self, cliente):
        """Hay facturas que la EPS glosa y que nunca entraron por recepción."""
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
        assert d["glosa_id"] is None and d["glosa"] is None
        assert "no está en el historial del motor" in d["nota"]

    def test_el_enlace_respeta_el_codigo_no_solo_la_factura(self, cliente, db):
        """Una factura tiene varias glosas: traerse la primera sería mostrar
        el historial de otra."""
        from app.models.db import GlosaRecord

        db.add(
            GlosaRecord(
                eps="X",
                factura="HUS0000542497",
                codigo_glosa="SO9999",
                valor_objetado=1,
                estado="P",
                dictamen="OTRA COSA",
            )
        )
        db.commit()
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
        assert d["glosa_id"] is None, "se enlazó a una glosa de otro código"

    def test_los_soportes_dicen_cual_de_los_tres_estados(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
        assert d["soportes"]["estado"] in (
            "CON_SOPORTES",
            "SIN_SOPORTES",
            "INDEXANDO",
            "SIN_INDICE",
        )

    def test_el_soporte_llega_con_su_nombre_y_no_en_blanco(self, cliente, monkeypatch):
        """El indexador contesta con DICCIONARIOS, no con objetos.

        Si se leen con `getattr` en vez de `.get`, el cajón muestra la
        cantidad correcta pero la lista sale con los nombres vacíos: el
        auditor ve «3 soportes» y tres renglones en blanco, y en una
        audiencia eso es lo mismo que no tener nada.
        """
        from app.services import soportes_autodiscovery_service as sas

        class _IndiceFalso:
            def stats(self):
                return {"construyendo": False}

            def lookup(self, factura, auto_rebuild=True):
                return [
                    {
                        "nombre_archivo": "FEV-HUS542497.pdf",
                        "tipo": "factura_electronica",
                        "tipo_codigo": "FEV",
                        "tamano_kb": 210,
                        "ruta": "/soportes/FEV-HUS542497.pdf",
                    }
                ]

        monkeypatch.setattr(sas, "get_indexer", lambda: _IndiceFalso())
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()

        sop = d["soportes"]
        assert sop["estado"] == "CON_SOPORTES" and sop["cuantos"] == 1
        assert sop["archivos"][0]["nombre"] == "FEV-HUS542497.pdf"
        assert sop["archivos"][0]["tipo_codigo"] == "FEV"

    def test_los_soportes_de_la_mesa_se_piden_por_factura_no_por_renglon(self, cliente):
        """Una factura con doce glosas comparte sus soportes."""
        m = _abrir(
            cliente,
            _lista("542497"),
            _eps(("542497", "TA0201", 100), ("542497", "SO3601", 200)),
        ).json()
        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes").json()
        assert len(s) == 1 and "HUS0000542497" in s

    def test_un_renglon_de_otra_mesa_no_se_puede_espiar(self, cliente, db):
        a = self._con_glosa_en_el_motor(cliente, db)
        b = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        r = cliente.get(f"/conciliaciones/mesa/{a['id']}/linea/{b['lineas'][0]['id']}")
        assert r.status_code == 404


class TestComentariosDelEquipo:
    def test_se_guardan_contra_la_glosa_para_que_sirvan_la_proxima_vez(self, cliente, db):
        from app.models.db import ComentarioGlosaRecord, GlosaRecord

        db.add(
            GlosaRecord(
                eps="COOSALUD",
                factura="HUS0000542497",
                codigo_glosa="TA0201",
                valor_objetado=6685,
                estado="P",
                dictamen="<div>X</div>",
            )
        )
        db.commit()
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        lid = m["lineas"][0]["id"]

        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/linea/{lid}/comentario",
            json={"texto": "La EPS insiste; buscar la factura de compra."},
        )
        assert r.status_code == 201
        # Contra la glosa, no contra la mesa: la misma glosa puede volver a
        # otra audiencia y lo anotado sirve las dos veces.
        assert db.query(ComentarioGlosaRecord).one().glosa_id == r.json()["glosa_id"]

        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{lid}").json()
        assert d["comentarios"][0]["texto"].startswith("La EPS insiste")
        assert d["comentarios"][0]["autor"] == "aud@hus.gov.co"

    def test_sin_glosa_enlazada_se_explica_en_vez_de_perder_el_comentario(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}/comentario",
            json={"texto": "algo"},
        )
        assert r.status_code == 409
        assert "no está enlazado" in r.json()["detail"]

    def test_un_comentario_vacio_se_rechaza(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}/comentario",
            json={"texto": "   "},
        )
        assert r.status_code in (409, 422)


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElActaQueSaleDeLaMesa:
    def test_sale_con_lo_conciliado_en_xlsx(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}",
            json={"levanta_entidad": 6685, "texto_conciliacion": "SE LEVANTA"},
        )
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        assert r.status_code == 200
        # Como manda la gestión documental de SINAC (14-10-2026).
        assert (
            "filename*=UTF-8''ACTA%20N%C2%BA%20710%20ESE%20HUS%20-%20"
            in r.headers["content-disposition"]
        )
        assert r.headers["content-disposition"].endswith(".xlsx")
        assert not any("vbaProject" in n for n in zipfile.ZipFile(io.BytesIO(r.content)).namelist())

        from app.services.acta_conciliacion_excel import leer_acta, revisar

        acta = leer_acta(r.content)
        assert acta.lineas[0].levanta_entidad == 6685
        assert acta.lineas[0].resultado == "LEVANTADA TOTAL"
        assert revisar(acta)["hallazgos"] == []

    def test_una_mesa_cerrada_igual_se_puede_descargar(self, cliente):
        """El acta se firma DESPUÉS de cerrar: bloquear la descarga sería
        dejar la audiencia sin su documento."""
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar")
        assert cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx").status_code == 200

    def test_la_direccion_vieja_xlsm_sigue_respondiendo(self, cliente):
        """Una pantalla que quedó abierta con el código de antes pide .xlsm:
        no se le contesta «Not Found», se le entrega el .xlsx."""
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        for ruta in ("acta.xlsm", "acta-optimizada.xlsm"):
            r = cliente.get(f"/conciliaciones/mesa/{m['id']}/{ruta}")
            assert r.status_code == 200 and ".xlsx" in r.headers["content-disposition"]


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElActaOptimizadaQueSaleDeLaMesa:
    """Pedido de Yesid (05-10-2026): al terminar la mesa, bajar también el
    Excel optimizado sin tener que volverlo a subir en otra pantalla."""

    def _mesa(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}",
            json={"levanta_entidad": 6685, "texto_conciliacion": "SE LEVANTA"},
        )
        return m

    def test_sale_con_la_hoja_revision_y_la_columna_de_resultado(self, cliente):
        m = self._mesa(cliente)
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta-optimizada.xlsx")
        assert r.status_code == 200
        assert "%20-%20OPTIMIZADA.xlsx" in r.headers["content-disposition"]
        assert "ACTA%20N%C2%BA%20710%20ESE%20HUS" in r.headers["content-disposition"]
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        assert "REVISION" in wb.sheetnames
        encabezados = [c.value for c in wb["ACTA"][11]]
        assert "RESULTADO DE LA MESA (auto)" in encabezados

    def test_el_resultado_va_pegado_a_la_tabla_y_sale_al_imprimir(self, cliente):
        """Antes quedaba en la columna BQ, 45 columnas a la derecha del acta
        (visto el 06-10-2026 con la mesa de S.O.S.)."""
        m = self._mesa(cliente)
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta-optimizada.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        assert ws["X11"].value == "RESULTADO DE LA MESA (auto)"
        assert ws["X12"].value == "LEVANTADA TOTAL"
        assert str(ws.print_area).split(":")[-1].startswith("$X$")

    def test_sale_en_xlsx_sin_macros(self, cliente):
        m = self._mesa(cliente)
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta-optimizada.xlsx")
        assert r.headers["content-type"].startswith(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        nombres = zipfile.ZipFile(io.BytesIO(r.content)).namelist()
        assert not any("vbaProject" in n for n in nombres)

    def test_dice_en_la_cabecera_si_quedo_lista_para_firmar(self, cliente):
        m = self._mesa(cliente)
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta-optimizada.xlsx")
        assert r.headers["x-hallazgos"] == "0"
        assert r.headers["x-lista-para-firmar"] == "1"

    def test_lo_que_sigue_sin_repartir_se_dice_aparte(self, cliente):
        """«Lista para firmar» es la regla de siempre del optimizador: que el
        acta CUADRE. Un renglón sin repartir cuadra, pero no está terminado,
        y la pantalla lo tiene que poder decir."""
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta-optimizada.xlsx")
        assert r.status_code == 200
        assert r.headers["x-renglones-pendientes"] == "1"
        repartida = self._mesa(cliente)
        r2 = cliente.get(f"/conciliaciones/mesa/{repartida['id']}/acta-optimizada.xlsx")
        assert r2.headers["x-renglones-pendientes"] == "0"

    def test_una_mesa_que_no_existe(self, cliente):
        assert cliente.get("/conciliaciones/mesa/999/acta-optimizada.xlsx").status_code == 404


# ═══════════════════════════════════════════════════════════════════════
#  Subir soportes EN la mesa
# ═══════════════════════════════════════════════════════════════════════

_PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40


def _subir(cliente, mesa_id, nombre, datos, mime, factura="HUS0000542497", nota=""):
    return cliente.post(
        f"/conciliaciones/mesa/{mesa_id}/soportes-subidos",
        files={"archivo": (nombre, datos, mime)},
        data={"factura": factura, "nota": nota},
    )


@pytest.fixture(autouse=True)
def carpeta_de_soportes_aparte(tmp_path, monkeypatch):
    """Los archivos de prueba NO se escriben en el repositorio.

    Sin esto, la suite dejaba 47 MB de PDF de mentiras en `data/`, que es
    donde el motor de verdad guarda los soportes del hospital.
    """
    monkeypatch.setenv("SOPORTES_MESA_ROOT", str(tmp_path / "soportes_mesa"))
    yield


class TestDondeQuedanLosArchivos:
    """El motor se actualiza solo cada cinco minutos.

    Si los soportes cayeran en una ruta del contenedor y no en el volumen
    persistente, la evidencia de una audiencia duraría minutos.
    """

    def test_van_al_volumen_persistente_del_hospital(self, monkeypatch, tmp_path):
        from app.services import mesa_conciliacion as svc

        monkeypatch.delenv("SOPORTES_MESA_ROOT", raising=False)
        # Es lo que el docker-compose del hospital le pone al contenedor.
        monkeypatch.setenv("SOPORTES_ROOT", str(tmp_path / "data" / "soportes"))
        carpeta = svc.carpeta_de_soportes()
        assert carpeta == tmp_path / "data" / "soportes_mesa", (
            "los soportes tienen que quedar junto a la base, en /data — el volumen "
            "que sobrevive a las actualizaciones"
        )
        assert carpeta.is_dir()

    def test_se_puede_mandar_a_otra_carpeta_a_proposito(self, monkeypatch, tmp_path):
        from app.services import mesa_conciliacion as svc

        monkeypatch.setenv("SOPORTES_MESA_ROOT", str(tmp_path / "otra"))
        assert svc.carpeta_de_soportes() == tmp_path / "otra"


class TestSubirSoportesEnLaMesa:
    """El indexador solo LEE lo ya archivado. Lo que aparece en la audiencia
    —el correo del médico, la autorización que la EPS pide en el momento—
    no está ahí y no puede esperar a la próxima pasada del indexador."""

    def _mesa(self, cliente):
        return _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()

    def test_un_pdf_entra_y_se_puede_volver_a_bajar(self, cliente):
        m = self._mesa(cliente)
        r = _subir(
            cliente, m["id"], "autorizacion.pdf", _PDF, "application/pdf", nota="La autorización"
        )
        assert r.status_code == 201, r.text
        subido = r.json()
        assert subido["nombre"] == "autorizacion.pdf"
        assert subido["tamano_bytes"] == len(_PDF)
        assert subido["subido_por"], "hay que dejar constancia de quién lo subió"

        listado = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos").json()
        assert len(listado) == 1 and listado[0]["nota"] == "La autorización"

        bajado = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos/{subido['id']}")
        assert bajado.status_code == 200
        assert bajado.content == _PDF, "lo que se baja tiene que ser lo mismo que se subió"

    def test_una_imagen_tambien(self, cliente):
        m = self._mesa(cliente)
        assert _subir(cliente, m["id"], "foto.png", _PNG, "image/png").status_code == 201

    def test_un_excel_se_rechaza_con_su_motivo(self, cliente):
        """Solo PDF e imágenes. Un Excel hay que pasarlo antes a PDF."""
        m = self._mesa(cliente)
        r = _subir(
            cliente,
            m["id"],
            "glosas.xlsx",
            b"PK\x03\x04algo",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        assert r.status_code == 422
        detalle = r.json()["detail"]
        assert "PDF" in detalle and "imágenes" in detalle
        assert "glosas.xlsx" in detalle, "el motivo tiene que nombrar el archivo"

    def test_un_ejecutable_disfrazado_de_pdf_no_pasa(self, cliente):
        """El content-type lo manda el navegador y se puede poner a mano."""
        m = self._mesa(cliente)
        r = _subir(cliente, m["id"], "virus.pdf", b"MZ\x90\x00" + b"\x00" * 50, "application/pdf")
        assert r.status_code == 422
        assert "no lo es" in r.json()["detail"]

    def test_un_escaneo_de_los_de_verdad_entra(self, cliente):
        """Los escaneos de cartera pesan entre 25 y 40 MB.

        El tope nació en 15 MB —un número que puse yo, no un dato— y los
        dejaba a TODOS afuera. Esta prueba es la que impide que alguien lo
        vuelva a bajar sin darse cuenta.
        """
        m = self._mesa(cliente)
        escaneo = _PDF + b"\x00" * (30 * 1024 * 1024)
        r = _subir(cliente, m["id"], "historia_escaneada.pdf", escaneo, "application/pdf")
        assert r.status_code == 201, r.text
        assert r.json()["tamano_bytes"] == len(escaneo)

    def test_un_archivo_muy_pesado_se_rechaza_diciendo_cuanto_pesa(self, cliente, monkeypatch):
        """Se baja el tope a propósito para no mover 50 MB en una prueba."""
        from app.services import mesa_conciliacion as svc

        monkeypatch.setattr(svc, "MAX_BYTES_SOPORTE", 2 * 1024 * 1024)
        m = self._mesa(cliente)
        grande = _PDF + b"\x00" * (3 * 1024 * 1024)
        r = _subir(cliente, m["id"], "escaneo.pdf", grande, "application/pdf")
        assert r.status_code == 422
        detalle = r.json()["detail"]
        assert "MB" in detalle and "escaneo.pdf" in detalle
        assert "Herramientas PDF" in detalle, "hay que decirle cómo bajarle el peso"

    def test_la_pantalla_no_carga_el_archivo_entero(self, cliente, monkeypatch):
        """24-10-2026, inventario con evidencia: la ruta hacía archivo.read()
        y tenía el archivo entero en memoria antes de mirar el tope."""
        from starlette.datastructures import UploadFile

        from app.services import mesa_conciliacion as svc

        def no_por_aca(*a, **k):
            raise AssertionError("la ruta volvió a cargar el archivo entero")

        monkeypatch.setattr(svc, "subir_soporte", no_por_aca)
        pedidos = []
        leer = UploadFile.read

        async def anotar(self, size=-1):
            pedidos.append(size)
            return await leer(self, size)

        m = self._mesa(cliente)  # abrir la mesa lee sus dos Excel enteros: va antes
        monkeypatch.setattr(UploadFile, "read", anotar)
        r = _subir(
            cliente, m["id"], "escaneo.pdf", _PDF + b"\x00" * (3 * 1024 * 1024), "application/pdf"
        )
        assert r.status_code == 201, r.text
        assert pedidos and all(0 < n <= 1024 * 1024 for n in pedidos), pedidos

    def test_sin_factura_no_queda_un_archivo_suelto(self, cliente):
        from app.services import mesa_conciliacion as svc

        m = self._mesa(cliente)
        r = _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf", factura="   ")
        assert r.status_code == 422 and "factura" in r.json()["detail"]
        assert not [x for x in svc.carpeta_de_soportes().rglob("*") if x.is_file()]

    def test_si_la_base_falla_el_archivo_no_queda_huerfano(self, cliente, monkeypatch):
        from app.services import mesa_conciliacion as svc

        def falla(*a, **k):
            raise RuntimeError("database is locked")

        monkeypatch.setattr(svc, "registrar_soporte", falla)
        m = self._mesa(cliente)
        with pytest.raises(RuntimeError, match="database is locked"):
            _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf")
        assert not [x for x in svc.carpeta_de_soportes().rglob("*") if x.is_file()]

    def test_si_falla_despues_de_guardar_el_archivo_se_queda(self, cliente, db, monkeypatch):
        """Revisión en contra del 24-10-2026 (arreglo 11). Si el error llegaba
        después de guardar el renglón del soporte, el archivo se borraba igual:
        el soporte salía en la lista y al bajarlo decía que ya no estaba."""
        from app.models.db import SoporteMesaRecord
        from app.services import mesa_conciliacion as svc

        real = svc.registrar_soporte

        def guarda_y_falla(*a, **k):
            real(*a, **k)
            raise RuntimeError("se cayó después del commit")

        monkeypatch.setattr(svc, "registrar_soporte", guarda_y_falla)
        m = self._mesa(cliente)
        with pytest.raises(RuntimeError):
            _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf")
        (reg,) = db.query(SoporteMesaRecord).all()
        assert (svc.carpeta_de_soportes() / reg.ruta_relativa).is_file()

    def test_lo_que_pasa_del_tope_no_queda_ocupando_disco(self, cliente, monkeypatch):
        """Se corta MIENTRAS se escribe; lo escrito a medias se borra."""
        from app.services import mesa_conciliacion as svc

        monkeypatch.setattr(svc, "MAX_BYTES_SOPORTE", 2 * 1024 * 1024)
        m = self._mesa(cliente)
        antes = sum(1 for _ in svc.carpeta_de_soportes().rglob("*") if _.is_file())
        _subir(
            cliente, m["id"], "enorme.pdf", _PDF + b"\x00" * (5 * 1024 * 1024), "application/pdf"
        )
        despues = sum(1 for _ in svc.carpeta_de_soportes().rglob("*") if _.is_file())
        assert despues == antes, "quedó un archivo a medio escribir ocupando disco"

    def test_el_archivo_no_se_guarda_en_la_base(self, cliente, db):
        """Un escaneo de 40 MB en base64 son 53 MB de texto.

        El contenedor del hospital corre con 640 MB y su propio compose
        documenta que el OOM killer ya mató procesos. Guardarlos en la base
        obligaba a cargarlos enteros hasta para listarlos.
        """
        from app.models.db import SoporteMesaRecord

        m = self._mesa(cliente)
        subido = _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf").json()
        reg = db.query(SoporteMesaRecord).filter(SoporteMesaRecord.id == subido["id"]).first()
        assert not reg.contenido_b64, "el contenido no puede quedar en la base"
        assert reg.ruta_relativa, "tiene que decir dónde quedó el archivo"
        assert len(reg.sha256 or "") == 64, "sin resumen no se puede saber si se dañó"

    def test_listar_no_lee_el_contenido_de_los_archivos(self, cliente, db):
        """Listar diez soportes de 40 MB no puede cargar 400 MB a memoria."""
        from app.models.db import SoporteMesaRecord

        m = self._mesa(cliente)
        _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf")
        # Se simula un soporte VIEJO, de los que sí tienen el contenido en la
        # base: listar no lo debe traer.
        db.add(
            SoporteMesaRecord(
                mesa_id=m["id"],
                factura="HUS0000542497",
                nombre="viejo.pdf",
                mime_type="application/pdf",
                tamano_bytes=10,
                contenido_b64="X" * 200000,
            )
        )
        db.commit()
        listado = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos").json()
        assert len(listado) == 2
        for fila in listado:
            assert "contenido_b64" not in fila, "el contenido no puede salir en el listado"

    def test_un_soporte_viejo_de_la_base_todavia_se_puede_bajar(self, cliente, db):
        """Lo que ya se subió antes del cambio no se puede perder."""
        import base64

        from app.models.db import SoporteMesaRecord

        m = self._mesa(cliente)
        reg = SoporteMesaRecord(
            mesa_id=m["id"],
            factura="HUS0000542497",
            nombre="antiguo.pdf",
            mime_type="application/pdf",
            tamano_bytes=len(_PDF),
            contenido_b64=base64.b64encode(_PDF).decode("ascii"),
        )
        db.add(reg)
        db.commit()
        db.refresh(reg)
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos/{reg.id}")
        assert r.status_code == 200 and r.content == _PDF

    def test_si_el_archivo_desaparecio_del_disco_se_dice_claro(self, cliente, db):
        from app.models.db import SoporteMesaRecord
        from app.services import mesa_conciliacion as svc

        m = self._mesa(cliente)
        subido = _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf").json()
        reg = db.query(SoporteMesaRecord).filter(SoporteMesaRecord.id == subido["id"]).first()
        (svc.carpeta_de_soportes() / reg.ruta_relativa).unlink()
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos/{subido['id']}")
        assert r.status_code == 404
        assert "volver a cargarlo" in r.json()["detail"]

    def test_al_borrarlo_tambien_se_va_el_archivo(self, cliente, db):
        from app.models.db import SoporteMesaRecord
        from app.services import mesa_conciliacion as svc

        m = self._mesa(cliente)
        subido = _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf").json()
        reg = db.query(SoporteMesaRecord).filter(SoporteMesaRecord.id == subido["id"]).first()
        ruta = svc.carpeta_de_soportes() / reg.ruta_relativa
        assert ruta.is_file()
        cliente.delete(f"/conciliaciones/mesa/{m['id']}/soportes-subidos/{subido['id']}")
        assert not ruta.exists(), "el archivo quedó ocupando disco para siempre"

    def test_el_nombre_del_usuario_no_escribe_fuera_de_la_carpeta(self, cliente, db):
        """Un nombre con `../` no puede sacar el archivo de su sitio."""
        from app.models.db import SoporteMesaRecord
        from app.services import mesa_conciliacion as svc

        m = self._mesa(cliente)
        subido = _subir(cliente, m["id"], "../../../etc/pasado.pdf", _PDF, "application/pdf").json()
        reg = db.query(SoporteMesaRecord).filter(SoporteMesaRecord.id == subido["id"]).first()
        destino = (svc.carpeta_de_soportes() / reg.ruta_relativa).resolve()
        assert destino.is_relative_to(svc.carpeta_de_soportes().resolve())

    def test_un_archivo_vacio_se_rechaza(self, cliente):
        m = self._mesa(cliente)
        r = _subir(cliente, m["id"], "vacio.pdf", b"", "application/pdf")
        assert r.status_code == 422
        assert "vac" in r.json()["detail"].lower()

    def test_sin_factura_no_se_guarda(self, cliente):
        m = self._mesa(cliente)
        r = _subir(cliente, m["id"], "x.pdf", _PDF, "application/pdf", factura="   ")
        assert r.status_code == 422

    def test_los_soportes_se_filtran_por_factura(self, cliente):
        m = _abrir(
            cliente,
            _lista("542497", "542498"),
            _eps(("542497", "TA0201", 100), ("542498", "SO3601", 200)),
        ).json()
        _subir(cliente, m["id"], "a.pdf", _PDF, "application/pdf", factura="HUS0000542497")
        _subir(cliente, m["id"], "b.pdf", _PDF, "application/pdf", factura="HUS0000542498")
        r = cliente.get(
            f"/conciliaciones/mesa/{m['id']}/soportes-subidos?factura=HUS0000542497"
        ).json()
        assert len(r) == 1 and r[0]["nombre"] == "a.pdf"

    def test_una_mesa_cerrada_no_recibe_soportes(self, cliente):
        """El acta ya se firmó: meterle evidencia después la descuadra."""
        m = self._mesa(cliente)
        linea = m["lineas"][0]
        cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{linea['id']}",
            json={"valor_aceptado": 100, "tipo_glosa": "ADMINISTRATIVA"},
        )
        cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar")
        r = _subir(cliente, m["id"], "tarde.pdf", _PDF, "application/pdf")
        assert r.status_code == 409
        assert "cerrada" in r.json()["detail"].lower()

    def test_no_se_pueden_espiar_los_soportes_de_otra_mesa(self, cliente):
        """Cambiar el número en la dirección no puede abrir otra audiencia."""
        a = self._mesa(cliente)
        b = self._mesa(cliente)
        subido = _subir(cliente, a["id"], "reservado.pdf", _PDF, "application/pdf").json()
        r = cliente.get(f"/conciliaciones/mesa/{b['id']}/soportes-subidos/{subido['id']}")
        assert r.status_code == 404

    def test_un_soporte_subido_por_error_se_puede_quitar(self, cliente):
        m = self._mesa(cliente)
        subido = _subir(cliente, m["id"], "equivocado.pdf", _PDF, "application/pdf").json()
        assert (
            cliente.delete(
                f"/conciliaciones/mesa/{m['id']}/soportes-subidos/{subido['id']}"
            ).status_code
            == 200
        )
        assert cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos").json() == []

    def test_el_nombre_no_puede_romper_la_cabecera_al_bajarlo(self, cliente):
        """Un nombre con comillas o saltos de línea inyecta otra cabecera."""
        m = self._mesa(cliente)
        subido = _subir(
            cliente, m["id"], 'malo";\r\nX-Inyectado: si.pdf', _PDF, "application/pdf"
        ).json()
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/soportes-subidos/{subido['id']}")
        assert r.status_code == 200
        assert "x-inyectado" not in {k.lower() for k in r.headers}
        assert "\r" not in r.headers.get("content-disposition", "")


# ═══════════════════════════════════════════════════════════════════════
#  La sugerencia del motor (06-10-2026)
# ═══════════════════════════════════════════════════════════════════════


class TestLaSugerenciaDelMotor:
    """Pedido de Yesid: «que le sugiera al gestor si debe aceptar o no». Las
    reglas finas están en tests/test_services/test_sugerencia_mesa.py; acá,
    que lleguen a la pantalla y al panel."""

    def _glosa_del_motor(self, db, factura="HUS0000542497", cod="TA0201", **campos):
        from app.models.db import GlosaRecord

        g = GlosaRecord(
            eps="DISPENSARIO", factura=factura, codigo_glosa=cod, valor_objetado=100, **campos
        )
        db.add(g)
        db.commit()
        return g

    def test_cada_renglon_trae_su_sugerencia(self, cliente):
        m = _abrir(
            cliente, _lista("542497"), _eps(("542497", "CO0801", 100), ("542497", "CL0301", 50))
        ).json()
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/sugerencias")
        assert r.status_code == 200
        por_cod = {x["cod_glosa"]: r.json()[str(x["id"])] for x in m["lineas"]}
        assert por_cod["CO0801"]["accion"] == "NO_ACEPTAR"
        assert por_cod["CL0301"]["accion"] == "DECIDE_EL_MEDICO"
        assert all(s["razones"] for s in por_cod.values())

    def test_lo_que_respondio_el_hospital_en_el_tramite_manda(self, cliente, db):
        g = self._glosa_del_motor(db, codigo_respuesta="RE9901", estado="RADICADA")
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/sugerencias").json()
        s = s[str(m["lineas"][0]["id"])]
        assert s["accion"] == "NO_ACEPTAR"
        assert f"GL-{g.id}" in s["razones"][0] and "RE9901" in s["razones"][0]

    def test_el_panel_gestionar_la_muestra_primero(self, cliente, db):
        self._glosa_del_motor(db, codigo_respuesta="RE9702", estado="ACEPTADA", valor_aceptado=100)
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
        # P-260 (09-12-2026): la glosa ya aceptada en el trámite se «revisa».
        assert d["sugerencia"]["accion"] == "REVISAR"
        assert d["sugerencia"]["aceptado_en_el_tramite"] > 0

    def test_la_factura_vecina_no_se_enlaza(self, cliente, db):
        """El enlace buscaba «por parecido»: `%51588%` también trae la
        HUS0000515888. Con la sugerencia leyendo el trámite, sugeriría con la
        glosa de otra factura."""
        self._glosa_del_motor(db, factura="HUS0000515888", codigo_respuesta="RE9702")
        m = _abrir(cliente, _lista("51588"), _eps(("51588", "TA0201", 100))).json()
        d = cliente.get(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}").json()
        assert d["glosa_id"] is None, "se enlazó con la glosa de la HUS0000515888"
        s = cliente.get(f"/conciliaciones/mesa/{m['id']}/sugerencias").json()
        assert s[str(m["lineas"][0]["id"])]["accion"] == "REVISAR"

    def test_lo_que_paso_en_mesas_anteriores_con_la_misma_eps_se_cuenta(self, cliente):
        vieja = _abrir(cliente, _lista("542497"), _eps(("542497", "CO0801", 100))).json()
        cliente.patch(
            f"/conciliaciones/mesa/{vieja['id']}/linea/{vieja['lineas'][0]['id']}",
            json={"levanta_entidad": 100},
        )
        cliente.post(f"/conciliaciones/mesa/{vieja['id']}/cerrar")
        nueva = _abrir(cliente, _lista("542500"), _eps(("542500", "CO0801", 70))).json()
        s = cliente.get(f"/conciliaciones/mesa/{nueva['id']}/sugerencias").json()
        razones = s[str(nueva["lineas"][0]["id"])]["razones"]
        assert any("En 1 mesa(s) anterior(es)" in x and "levantada 1" in x for x in razones)

    def test_una_mesa_que_no_existe(self, cliente):
        assert cliente.get("/conciliaciones/mesa/999/sugerencias").status_code == 404


class TestLaPantallaDeLaMesaSeExplicaSola:
    """Yesid: «me salen botones como todo A o todo L». La pantalla tiene que
    decir qué es cada cosa sin que alguien la explique."""

    HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )

    def test_los_botones_dicen_lo_que_hacen(self):
        for nombre in ("Acepta todo", "Levanta todo", "Ratifica todo"):
            assert nombre in self.HTML
        assert ">todo ' + letra" not in self.HTML

    def test_hay_una_guia_de_como_se_trabaja(self):
        guia = self.HTML[self.HTML.index('class="mesa-guia"') :][:4000]
        for idea in (
            "Acepta IPS",
            "Levanta EPS",
            "Ratificado",
            "Por conciliar",
            "sin decidir",
            "decide usted",
        ):
            assert idea in guia

    def test_la_tabla_tiene_la_columna_de_sugerencia(self):
        assert ">Sugerencia del motor</th>" in self.HTML
        assert "'/sugerencias'" in self.HTML
        assert "mesaInsigniaSugerencia(l.id)" in self.HTML

    def test_el_panel_muestra_la_sugerencia_con_sus_razones(self):
        assert "mesaPintarSugerencia(d.sugerencia)" in self.HTML
        cuerpo = self.HTML[self.HTML.index("function mesaPintarSugerencia") :][:900]
        assert "razones" in cuerpo and "decide el gestor" in cuerpo


# ══════════════════════════════════════════════════════════════════════════
#  El modelo 2026 en la mesa (06-10-2026)
# ══════════════════════════════════════════════════════════════════════════
from tests.test_services.test_acta_modelo_2026 import (  # noqa: E402
    _hoja_del_ingeniero,
    _renglon as _renglon_ingeniero,
)


def _mesa_del_ingeniero(cliente, *renglones):
    hoja = _hoja_del_ingeniero(
        *(
            renglones
            or (
                _renglon_ingeniero(
                    1, "HUS0000353483", "AU0101", "ADM", "AUTORIZACION", "HABITACION", 25100, 5100
                ),
            )
        )
    )
    r = _abrir_con_uno(cliente, hoja, numero_acta="868")
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElRatificadoSeCalculaSolo:
    """Decisión de Yesid (06-10-2026): «Automático, como el modelo». En la
    mesa se escriben Acepta IPS y Levanta EPS; el ratificado es lo demás."""

    def test_la_hoja_del_ingeniero_trae_lo_aceptado_en_tramite(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        linea = m["lineas"][0]
        assert linea["valor_aceptado_tramite"] == 5100
        assert linea["por_conciliar"] == 20000
        assert linea["pendiente"] == 20000
        assert linea["abogado"] == "GROW"
        assert m["razon_social"] == "COLMENA ARL" and m["nit"] == "800226175"
        assert m["resumen"]["por_conciliar"] == 20000
        assert m["resumen"]["aceptado_en_tramite"] == 5100

    def test_lo_que_no_se_acepta_ni_se_levanta_queda_ratificado(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        r = cliente.patch(ruta, json={"acepta_ips": "10.000"}).json()
        assert r["valores"]["ratificado"] == 10000 and r["pendiente"] == 0
        r = cliente.patch(ruta, json={"levanta_entidad": "10.000"}).json()
        assert r["valores"]["ratificado"] == 0

    def test_escribir_solo_el_texto_tambien_decide(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        r = cliente.patch(ruta, json={"texto_conciliacion": "LA EPS RATIFICA"}).json()
        assert r["valores"]["ratificado"] == 20000
        assert r["resumen"]["sin_repartir"] == 0

    def test_un_renglon_sin_tocar_sigue_sin_decidir(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        assert m["lineas"][0]["ratificado"] == 0
        assert m["resumen"]["sin_repartir"] == 1

    def test_ratifica_todo_se_respeta_como_viene(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        r = cliente.patch(
            ruta, json={"acepta_ips": 0, "levanta_entidad": 0, "ratificado": 20000}
        ).json()
        assert r["valores"]["ratificado"] == 20000

    def test_el_valor_a_refacturar_se_guarda_en_pesos(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        assert (
            cliente.patch(ruta, json={"valor_refacturar": "5.000"}).json()["valores"][
                "valor_refacturar"
            ]
            == 5000
        )
        assert (
            cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][0]["valor_refacturar"]
            == 5000
        )


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElActa2026QueSaleDeLaMesa:
    def _acta(self, cliente, firmas=None):
        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        cliente.patch(
            ruta,
            json={
                "acepta_ips": "12.000",
                "levanta_entidad": "8.000",
                "texto_conciliacion": "ESE HUS ACEPTA PARCIAL",
                "valor_refacturar": "3.000",
            },
        )
        if firmas is not None:
            cliente.put(f"/conciliaciones/mesa/{m['id']}/firmas", json={"firmas": firmas})
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        assert r.status_code == 200
        return openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"], r.content

    def test_las_columnas_nuevas_van_llenas(self, cliente):
        ws, _ = self._acta(cliente)
        assert ws["M12"].value == 20000  # pendiente por conciliar
        assert ws["N12"].value == 12000 and ws["O12"].value == 8000
        assert ws["P12"].value == "=M12-N12-O12"
        # La frase del acta se arma con el concepto (13-10-2026) y va también
        # a la observación de la nota crédito, como en el acta N° 868. Desde
        # el 19-10-2026 lleva al final lo que se refactura (MC-13).
        frase = (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $12.000 POR "
            "CONCEPTO DE, ESE HUS ACEPTA PARCIAL. EPS LEVANTA LA DIFERENCIA POR EL VALOR "
            "DE $8.000. SE REFACTURA POR EL VALOR DE $3.000."
        )
        assert ws["Q12"].value == frase
        assert ws["R12"].value == frase  # obs. nota crédito
        assert ws["S12"].value == "GROW"
        assert ws["T12"].value == 5100
        assert (ws["U12"].value, ws["V12"].value) == ("N/A", "N/A")
        assert ws["W12"].value == 3000

    def test_sin_aceptar_no_hay_observacion_de_nota_credito(self, cliente):
        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        cliente.patch(ruta, json={"levanta_entidad": "20.000", "texto_conciliacion": "LEVANTA"})
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        assert ws["Q12"].value == "EN CONCILIACION EPS LEVANTA GLOSA"
        assert ws["R12"].value is None

    def test_cuadra_al_leerla_de_vuelta(self, cliente):
        from app.services.acta_conciliacion_excel import leer_acta, revisar

        _, crudo = self._acta(cliente)
        acta = leer_acta(crudo)
        assert acta.lineas[0].ratificado == 0
        assert revisar(acta)["hallazgos"] == []

    def test_las_firmas_salen_al_pie(self, cliente):
        firmas = [
            {"nombre": "JOHAN SEBASTIAN ACUÑA RESTREPO", "cargo": "TÉCNICO", "correo": ""},
            {"nombre": "LEYDI ZULAY GONZALEZ CONTRERAS", "cargo": "AUDITOR MÉDICO"},
        ]
        _, crudo = self._acta(cliente, firmas)
        from app.services.acta_conciliacion_excel import leer_acta

        assert [f["nombre"] for f in leer_acta(crudo).firmas] == [
            "JOHAN SEBASTIAN ACUÑA RESTREPO",
            "LEYDI ZULAY GONZALEZ CONTRERAS",
        ]


class TestLasFirmasDeLaMesa:
    def test_se_guardan_y_vuelven_siempre_cuatro(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        assert len(m["firmas"]) == 4 and m["casillas_de_firma"][0] == "Técnico de glosas"
        r = cliente.put(
            f"/conciliaciones/mesa/{m['id']}/firmas",
            json={"firmas": [{"nombre": "  JOHAN ", "cargo": "TÉCNICO"}]},
        )
        assert r.status_code == 200
        firmas = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["firmas"]
        assert firmas[0] == {"nombre": "JOHAN", "cargo": "TÉCNICO", "correo": ""}
        assert firmas[3] == {"nombre": "", "cargo": "", "correo": ""}

    def test_no_se_aceptan_mas_de_cuatro(self, cliente):
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        r = cliente.put(
            f"/conciliaciones/mesa/{m['id']}/firmas", json={"firmas": [{"nombre": "X"}] * 5}
        )
        assert r.status_code == 422

    def test_en_una_mesa_que_no_existe(self, cliente):
        assert (
            cliente.put("/conciliaciones/mesa/999/firmas", json={"firmas": []}).status_code == 404
        )

    def test_los_que_ya_firmaron_se_pueden_escoger(self, cliente):
        """Las del hospital, de cualquier mesa; las de la entidad, solo de
        mesas con esa misma entidad: el auditor de una EPS no firma por otra."""
        m = _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 100))).json()
        cliente.put(
            f"/conciliaciones/mesa/{m['id']}/firmas",
            json={
                "firmas": [
                    {"nombre": "JOHAN", "cargo": "TÉCNICO"},
                    {},
                    {"nombre": "ANA DE LA EPS", "cargo": "AUDITORA"},
                ]
            },
        )
        misma = cliente.get("/conciliaciones/mesa/firmantes", params={"nit": "901541137"}).json()
        assert [f["nombre"] for f in misma["hospital"]] == ["JOHAN"]
        assert [f["nombre"] for f in misma["entidad"]] == ["ANA DE LA EPS"]
        otra = cliente.get("/conciliaciones/mesa/firmantes", params={"nit": "1"}).json()
        assert otra["entidad"] == [] and otra["hospital"][0]["cargo"] == "TÉCNICO"


class TestElFiltroDeLaMesa:
    """Yesid (06-10-2026): «me gustaría que esta parte tuviera una especie de
    filtro por si llegara más de una factura»."""

    HTML = TestLaPantallaDeLaMesaSeExplicaSola.HTML

    def test_hay_filtro_por_factura_por_texto_y_por_lo_que_falta(self):
        for pieza in ('id="mesa-f-factura"', 'id="mesa-f-texto"', 'id="mesa-f-estado"'):
            assert pieza in self.HTML
        assert 'value="sin">Solo los sin decidir' in self.HTML
        assert "function mesaFiltrar()" in self.HTML and "function mesaFiltroLimpiar()" in self.HTML

    def test_la_lista_de_facturas_dice_cuantos_renglones_y_cuanto(self):
        cuerpo = self.HTML[self.HTML.index("function mesaFiltroOpciones") :][:1200]
        assert "renglón(es)" in cuerpo and "fmtCOP(d.glosado)" in cuerpo

    def test_al_repintar_la_tabla_el_filtro_se_mantiene(self):
        """Repintar la tabla (por ejemplo, después de guardar un renglón) no
        pierde el filtro ni la página. Desde la mesa por páginas (23-10-2026)
        mesaPintar llama a mesaPintarFilas, que pinta la lista que escogió el
        filtro y se queda en la página donde iba el gestor. La lista se vuelve
        a escoger solo al cambiar el filtro (mesaFiltrar) o al llegar otra
        mesa: si se escogiera en cada repintado, «Siguiente ›» se saltaría
        renglones (revisión del 23-10). Solo cambiar el filtro o abrir otra
        mesa vuelve a la página 1."""
        pintar = self.HTML[self.HTML.index("function mesaPintar()") :][:2500]
        assert "mesaFiltroOpciones();" in pintar and "mesaPintarFilas();" in pintar
        i = self.HTML.index("function mesaPintarFilas()")
        filas = self.HTML[i : self.HTML.index("\n}\n", i)]
        assert "if(MESA_VISIBLES_DE !== MESA) mesaEscogerVisibles();" in filas
        assert "mesaPasaFiltro" not in filas
        i = self.HTML.index("function mesaEscogerVisibles()")
        escoger = self.HTML[i : self.HTML.index("\n}\n", i)]
        assert "mesaFiltroActual()" in escoger and "mesaPasaFiltro(l, f)" in escoger
        # La única vuelta a la página 1 es al abrir otra mesa.
        assert filas.count("MESA_PAGINA = 0") == 1
        assert "if(MESA_PAGINA_DE !== MESA.id){ MESA_PAGINA = 0;" in filas

    def test_las_insignias_no_dependen_del_numero_de_columna(self):
        """Con la columna «Por conciliar», la sugerencia dejó de ser la 8.ª."""
        assert "tr.cells[" not in self.HTML
        assert 'data-celda="sug"' in self.HTML and 'data-celda="sop"' in self.HTML

    def test_el_ratificado_no_se_escribe_a_mano(self):
        pintar = self.HTML[self.HTML.index("function mesaPintar()") :][:9000]
        assert "['acepta_ips','levanta_entidad'].map" in pintar
        assert "{ratificado: this.value}" not in pintar

    def test_las_firmas_tienen_su_seccion(self):
        assert 'id="mesa-firmas"' in self.HTML and "function mesaGuardarFirmas()" in self.HTML
        assert "'/conciliaciones/mesa/firmantes?nit='" in self.HTML


# ══════════════════════════════════════════════════════════════════════════
#  El PDF del acta y el visor de soportes (06-10-2026)
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestElPdfDeLaMesa:
    def test_sale_un_pdf_con_lo_mismo_que_el_excel(self, cliente):
        import pdfplumber

        m = _mesa_del_ingeniero(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][0]['id']}"
        cliente.patch(
            ruta,
            json={
                "acepta_ips": "12.000",
                "levanta_entidad": "8.000",
                "texto_conciliacion": "ACUERDO",
            },
        )
        cliente.put(
            f"/conciliaciones/mesa/{m['id']}/firmas",
            json={"firmas": [{"nombre": "TECNICO DE PRUEBA", "cargo": "TECNICO"}]},
        )
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.pdf")
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/pdf"
        assert "ACTA%20N%C2%BA%20868%20ESE%20HUS%20-%20" in r.headers["content-disposition"]
        assert r.headers["content-disposition"].endswith(".pdf")
        with pdfplumber.open(io.BytesIO(r.content)) as doc:
            texto = "\n".join(p.extract_text() or "" for p in doc.pages)
            assert len(doc.pages[0].images) == 2  # los logos del modelo
        for dato in ("COLMENA ARL", "HUS0000353483", "$ 12.000", "$ 8.000", "$ 20.000", "GROW"):
            assert dato in texto, dato
        assert "TECNICO DE PRUEBA" in texto

    def test_una_mesa_que_no_existe(self, cliente):
        assert cliente.get("/conciliaciones/mesa/999/acta.pdf").status_code == 404


class TestElVisorDeSoportes:
    """Yesid (06-10-2026): «que en esa área se tuviera una opción para ver
    esos archivos… para que el gestor mire los soportes ahí mismo»."""

    HTML = TestLaPantallaDeLaMesaSeExplicaSola.HTML

    def test_cada_soporte_tiene_su_boton_ver(self):
        lista = self.HTML[self.HTML.index("function mesaPintarSoportes") :][:3000]
        # 19-10-2026: el visor tiene dos listas (radicación y lo enviado en la
        # respuesta de glosa, MC-16); cada botón abre la suya.
        assert "mesaVisorAbrirLista(\\'rad\\', ' + i + ')" in lista and "👁 Ver" in lista
        assert "mesaPintarSoportes(d.soportes, d.factura)" in self.HTML

    def test_usa_la_ruta_que_solo_sirve_lo_que_el_indice_conoce(self):
        """La ruta del disco nunca viaja desde la pantalla: se pide por
        factura y NOMBRE, y la apertura queda en la auditoría."""
        assert "'/soportes-auto/archivo?factura=' + encodeURIComponent(factura" in self.HTML

    def test_muestra_pdf_imagen_y_texto_y_ofrece_bajar_el_resto(self):
        visor = self.HTML[self.HTML.index("async function mesaVisorMostrar") :][:4000]
        for pieza in (
            "<iframe",
            "<img",
            "<pre>",
            "JSON.stringify",
            "comprimido",
            "mesaVisorDescargar()",
        ):
            assert pieza in visor, pieza

    def test_se_cierra_con_escape_y_se_recorre_con_las_flechas(self):
        assert "if(ev.key === 'Escape') mesaVisorCerrar();" in self.HTML
        assert "ev.key === 'ArrowRight'" in self.HTML

    def test_lo_subido_en_la_mesa_tambien_se_ve(self):
        assert "mesaVisorSubido(' + a.id + ')" in self.HTML

    def test_va_encima_del_panel(self):
        assert ".mesa-visor{position:fixed;inset:0;z-index:2100" in self.HTML
        assert ".mesa-drawer{position:fixed;inset:0;z-index:1200" in self.HTML

    def test_el_pdf_de_la_mesa_tiene_su_boton(self):
        assert 'onclick="mesaDescargarPdf()"' in self.HTML
        assert "'/acta.pdf'" in self.HTML


# ══════════════════════════════════════════════════════════════════════════
#  Los datos del acta se escriben en la mesa (06-10-2026, acta 14)
# ══════════════════════════════════════════════════════════════════════════


def _mesa_sin_encabezado(cliente):
    """Como la del acta 14: la hoja de S.O.S. no trae NIT ni entidad y la
    pantalla se dejó en blanco."""
    hoja = _hoja_de_trabajo(
        [
            "HUS0000515888",
            555100,
            None,
            None,
            date(2026, 5, 21),
            None,
            "180270",
            None,
            "CO0801",
            "COBERTURA",
            "NO ESTA EN EL ACUERDO",
            25100,
            None,
            None,
        ]
    )
    r = cliente.post("/conciliaciones/mesa/abrir", files={"facturas": ("h.xlsx", hoja)})
    assert r.status_code == 201, r.text
    return r.json()


class TestLosDatosDelActa:
    """CASO REAL (06-10-2026): el acta 14 salió con el NIT, la razón social,
    el número, la fecha y el periodo en blanco, y una vez abierta la mesa no
    había dónde escribirlos."""

    def test_la_mesa_dice_lo_que_le_falta(self, cliente):
        m = _mesa_sin_encabezado(cliente)
        assert m["faltan_en_el_acta"] == [
            "NIT",
            "razón social",
            "número de acta",
            "fecha de la conciliación",
            "periodo",
        ]

    def test_se_escriben_despues_de_abrir_la_mesa(self, cliente):
        m = _mesa_sin_encabezado(cliente)
        r = cliente.put(
            f"/conciliaciones/mesa/{m['id']}/encabezado",
            json={
                "nit": " 805001157 ",
                "razon_social": "S.O.S.",
                "numero_acta": "14",
                "fecha_conciliacion": "2026-10-06",
                "periodo": "MAYO 2026",
            },
        )
        assert r.status_code == 200 and r.json()["faltan"] == []
        mesa = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()
        assert (mesa["nit"], mesa["numero_acta"], mesa["fecha_conciliacion"]) == (
            "805001157",
            "14",
            "2026-10-06",
        )

    def test_solo_cambia_lo_que_llega(self, cliente):
        m = _mesa_sin_encabezado(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/encabezado"
        cliente.put(ruta, json={"nit": "805001157", "razon_social": "S.O.S."})
        r = cliente.put(ruta, json={"numero_acta": "14"})
        assert "NIT" not in r.json()["faltan"] and "número de acta" not in r.json()["faltan"]
        r = cliente.put(ruta, json={"razon_social": ""})
        assert "razón social" in r.json()["faltan"]

    def test_se_puede_con_la_mesa_cerrada(self, cliente):
        """El acta se firma después de cerrar: los datos del encabezado no
        cambian ninguna cifra."""
        m = _mesa_sin_encabezado(cliente)
        cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar")
        r = cliente.put(f"/conciliaciones/mesa/{m['id']}/encabezado", json={"nit": "1"})
        assert r.status_code == 200

    def test_lo_que_no_cabe_o_no_es_fecha_se_rechaza(self, cliente):
        m = _mesa_sin_encabezado(cliente)
        ruta = f"/conciliaciones/mesa/{m['id']}/encabezado"
        assert cliente.put(ruta, json={"nit": "9" * 31}).status_code == 422
        assert cliente.put(ruta, json={"fecha_conciliacion": "06/10/2026"}).status_code == 422
        assert cliente.put("/conciliaciones/mesa/999/encabezado", json={}).status_code == 404

    @pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
    def test_salen_en_el_excel_y_en_el_pdf(self, cliente):
        import pdfplumber

        m = _mesa_sin_encabezado(cliente)
        cliente.put(
            f"/conciliaciones/mesa/{m['id']}/encabezado",
            json={
                "nit": "805001157",
                "razon_social": "S.O.S.",
                "numero_acta": "14",
                "fecha_conciliacion": "2026-10-06",
                "periodo": "MAYO 2026",
            },
        )
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        assert (ws["D7"].value, ws["H7"].value, ws["V7"].value, ws["F9"].value) == (
            "805001157",
            "S.O.S.",
            "14",
            "MAYO 2026",
        )
        pdf = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.pdf").content
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            texto = doc.pages[0].extract_text() or ""
        for dato in ("805001157", "S.O.S.", "06/10/2026", "MAYO 2026"):
            assert dato in texto, dato


class TestLaPantallaPideLosDatosDelActa:
    HTML = TestLaPantallaDeLaMesaSeExplicaSola.HTML

    def test_tiene_su_seccion_con_las_cinco_casillas(self):
        assert 'id="mesa-datos-acta"' in self.HTML
        for casilla in (
            "mesa-d-nit",
            "mesa-d-razon",
            "mesa-d-acta",
            "mesa-d-fecha",
            "mesa-d-periodo",
        ):
            assert f'id="{casilla}"' in self.HTML
        assert "'/encabezado'" in self.HTML

    def test_avisa_antes_de_descargar_sin_ellos(self):
        for funcion in ("mesaDescargar", "mesaDescargarPdf", "mesaDescargarOptimizada"):
            cuerpo = self.HTML[self.HTML.index(f"async function {funcion}(") :][:200]
            assert "mesaAvisarDatosQueFaltan()" in cuerpo, funcion
        assert "¿Descargarla así?" in self.HTML


# ══════════════════════════════════════════════════════════════════════════
# 24-10-2026, inventario con evidencia (cobertura de conciliación): los errores
# de las tres descargas no tenían ni una prueba. Si un despliegue pierde la
# plantilla plantillas/ACTA_SINAC_2026.xlsx, o una corrección rompe el mensaje,
# nadie se entera hasta que el acta no baja en plena audiencia.
DESCARGAS_DEL_ACTA = ["acta.xlsx", "acta.pdf", "acta-optimizada.xlsx"]


def _mesa_para_descargar(cliente) -> int:
    return _abrir(cliente, _lista("542497"), _eps(("542497", "TA0201", 6685))).json()["id"]


@pytest.mark.parametrize("descarga", DESCARGAS_DEL_ACTA)
def test_sin_la_plantilla_dice_que_falta(cliente, monkeypatch, tmp_path, descarga):
    from app.api.routers import conciliacion as rutas

    mid = _mesa_para_descargar(cliente)
    monkeypatch.setattr(rutas, "RUTA_MODELO_ACTA", str(tmp_path / "no-esta.xlsx"))
    r = cliente.get(f"/conciliaciones/mesa/{mid}/{descarga}")
    assert r.status_code == 503
    assert "Falta el modelo del acta" in r.json()["detail"]


@pytest.mark.parametrize(
    "descarga,funcion,dice",
    [
        ("acta.xlsx", "a_excel", "No se pudo generar el acta"),
        ("acta.pdf", "a_pdf", "No se pudo generar el PDF del acta"),
        ("acta-optimizada.xlsx", "a_excel", "No se pudo generar el acta optimizada"),
    ],
)
def test_si_el_armado_falla_lo_dice(cliente, monkeypatch, descarga, funcion, dice):
    from app.services import mesa_conciliacion as svc_mesa

    if not MODELO.is_file():
        pytest.skip("falta el modelo del acta")
    mid = _mesa_para_descargar(cliente)

    def revienta(*a, **k):
        raise RuntimeError("la hoja ACTA no está")

    monkeypatch.setattr(svc_mesa, funcion, revienta)
    r = cliente.get(f"/conciliaciones/mesa/{mid}/{descarga}")
    assert r.status_code == 500
    assert dice in r.json()["detail"]


def test_cerrar_dos_veces_no_vuelve_a_aprender(cliente):
    mid = _mesa_para_descargar(cliente)
    primera = cliente.post(f"/conciliaciones/mesa/{mid}/cerrar").json()
    assert primera["estado"] == "CERRADA"
    segunda = cliente.post(f"/conciliaciones/mesa/{mid}/cerrar")
    assert segunda.status_code == 200
    assert segunda.json() == {"estado": "ya_cerrada"}


def test_la_pantalla_no_cuenta_como_suyo_un_cierre_ajeno():
    html = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    i = html.index("async function mesaCerrar(")
    cuerpo = html[i : html.index("\n}\n", i)]
    assert "d.estado === 'ya_cerrada'" in cuerpo
    assert cuerpo.index("ya_cerrada") < cuerpo.index("'Mesa cerrada. Se guardaron '")
    # Revisión en contra del 24-10-2026: la que ya está cerrada en esta
    # pestaña no pregunta al motor ni culpa a otra persona.
    revisa = cuerpo.index("(MESA.estado || '').toUpperCase() === 'CERRADA'")
    assert revisa < cuerpo.index("confirm(") < cuerpo.index("fetch(")
    assert "Esta mesa ya está cerrada. No se cambió nada." in cuerpo
