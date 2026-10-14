"""Mesa: eliminar mesas, la frase del ratificado, «Motivo de la glosa» y
«Por conciliar» escrito a mano (13-10-2026).

Pedido de Yesid, con la mesa de CLINICA CHICAMOCHA abierta (68 renglones):

1. «Quiero tener la opción para eliminar actas que ya he subido.» La lista
   tenía la misma mesa dos veces (#16 y #18) y varias de prueba. Se quita de
   la lista sin borrar nada, y se recupera.
2. «Cuando se le dé ratificado salga una respuesta fija, que diga se ratifica
   y una frase corta que veas pertinente.» Como la de «EPS LEVANTA»: si
   queda todo ratificado, la frase es fija y la casilla no se escribe.
3. «Que en donde dice SERVICIO salga MOTIVO DE LA GLOSA»: la columna muestra
   el motivo que escribió la EPS.
4. «En Por conciliar se deje modificar el valor sin exceder el valor del ítem
   glosado.» Lo glosado no cambia: lo que no entra a la mesa queda como
   aceptado en la glosa inicial, y el acta sigue cuadrando.

Los datos de las pruebas son inventados.
"""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pytest

from app.services import mesa_conciliacion as mesa
from tests.test_api.test_mesa_conciliacion import cliente, db  # noqa: F401
from tests.test_api.test_mesa_lo_ya_aceptado_y_el_texto import (
    MODELO,
    _abrir_hoja,
    _guardar,
    _hoja_nueva_eps,
    _la_factura_del_pantallazo,
)

FRASE_RATIFICA = "EN CONCILIACION SE RATIFICA GLOSA, SIN ACUERDO ENTRE LAS PARTES"


def _mesa(cliente):  # noqa: F811
    return _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))


def _patch(cliente, m, n, cambios):  # noqa: F811
    return cliente.patch(
        f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][n]['id']}", json=cambios
    )


def _linea(cliente, m, n):  # noqa: F811
    return cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][n]


# ══ 1. Eliminar una mesa ══════════════════════════════════════════════════
class TestEliminarUnaMesa:
    def test_sale_de_la_lista_y_no_se_borra_nada(self, cliente, db):  # noqa: F811
        from app.models.db import MesaLineaRecord

        m = _mesa(cliente)
        _guardar(cliente, m, 0, {"acepta_ips": 2000, "texto_conciliacion": "mayor mvc"})
        r = cliente.delete(f"/conciliaciones/mesa/{m['id']}")
        assert r.status_code == 200 and r.json()["estado"] == "ELIMINADA"
        assert m["id"] not in [x["id"] for x in cliente.get("/conciliaciones/mesa").json()]
        eliminadas = cliente.get("/conciliaciones/mesa?estado=ELIMINADA").json()
        assert [x["id"] for x in eliminadas] == [m["id"]]
        assert eliminadas[0]["eliminada_por"]
        # Con su zona: sin ella, el navegador mostraba otro día después de las 7 p. m.
        assert eliminadas[0]["eliminada_en"].endswith("+00:00")
        # Los renglones y lo decidido siguen guardados.
        lineas = db.query(MesaLineaRecord).filter_by(mesa_id=m["id"]).all()
        assert len(lineas) == 6 and lineas[0].acepta_ips == 2000

    def test_una_mesa_eliminada_no_se_trabaja(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        cliente.delete(f"/conciliaciones/mesa/{m['id']}")
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}")
        assert r.status_code == 404 and "se eliminó" in r.json()["detail"]
        r = _patch(cliente, m, 0, {"acepta_ips": 1000})
        assert r.status_code == 404 and "se eliminó" in r.json()["detail"]
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 404
        assert cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx").status_code == 404
        assert (
            cliente.put(
                f"/conciliaciones/mesa/{m['id']}/encabezado", json={"numero_acta": "1"}
            ).status_code
            == 404
        )
        assert cliente.delete(f"/conciliaciones/mesa/{m['id']}").status_code == 404

    def test_recuperar_la_devuelve_como_estaba(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        _guardar(cliente, m, 0, {"acepta_ips": 2000, "texto_conciliacion": "mayor mvc"})
        cliente.delete(f"/conciliaciones/mesa/{m['id']}")
        r = cliente.post(f"/conciliaciones/mesa/{m['id']}/restaurar")
        assert r.status_code == 200 and r.json()["estado"] == "ABIERTA"
        assert m["id"] in [x["id"] for x in cliente.get("/conciliaciones/mesa").json()]
        linea = _linea(cliente, m, 0)
        assert linea["acepta_ips"] == 2000 and linea["texto_conciliacion"].endswith("MAYOR MVC.")

    def test_queda_en_la_auditoria(self, cliente, db):  # noqa: F811
        from app.models.db import AuditLogRecord

        m = _mesa(cliente)
        cliente.delete(f"/conciliaciones/mesa/{m['id']}")
        cliente.post(f"/conciliaciones/mesa/{m['id']}/restaurar")
        acciones = [
            x.accion for x in db.query(AuditLogRecord).filter_by(tabla="mesas_conciliacion").all()
        ]
        assert acciones == ["MESA_ELIMINAR", "MESA_RESTAURAR"]

    def test_una_mesa_cerrada_vuelve_cerrada(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        assert cliente.post(f"/conciliaciones/mesa/{m['id']}/cerrar").status_code == 200
        cliente.delete(f"/conciliaciones/mesa/{m['id']}")
        r = cliente.post(f"/conciliaciones/mesa/{m['id']}/restaurar")
        assert r.json()["estado"] == "CERRADA"

    def test_una_mesa_eliminada_no_propone_firmantes(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        firma = {"nombre": "PERSONA DE PRUEBA", "cargo": "TECNICO", "correo": ""}
        r = cliente.put(f"/conciliaciones/mesa/{m['id']}/firmas", json={"firmas": [firma]})
        assert r.status_code == 200, r.text
        nombres = lambda: str(cliente.get("/conciliaciones/mesa/firmantes").json())  # noqa: E731
        assert "PERSONA DE PRUEBA" in nombres()
        cliente.delete(f"/conciliaciones/mesa/{m['id']}")
        assert "PERSONA DE PRUEBA" not in nombres()

    def test_recuperar_una_que_no_existe(self, cliente):  # noqa: F811
        assert cliente.post("/conciliaciones/mesa/99999/restaurar").status_code == 404

    def test_recuperar_una_que_no_se_elimino_no_la_cambia(self, cliente, db):  # noqa: F811
        from app.models.db import AuditLogRecord

        m = _mesa(cliente)
        r = cliente.post(f"/conciliaciones/mesa/{m['id']}/restaurar")
        assert r.status_code == 200 and r.json()["estado"] == "ABIERTA"
        # Nada cambió: no queda un «restaurada» falso en la auditoría.
        assert db.query(AuditLogRecord).filter_by(tabla="mesas_conciliacion").count() == 0


# ══ 2. La frase del ratificado ════════════════════════════════════════════
class TestLaFraseDelRatificado:
    def test_todo_ratificado_es_la_frase_fija(self):
        assert mesa.FRASE_RATIFICA == FRASE_RATIFICA
        assert mesa.texto_de_la_conciliacion(None, 0, 0, 3000, 3000) == FRASE_RATIFICA
        # Lo que se haya escrito no cambia la frase: es fija.
        assert mesa.texto_de_la_conciliacion("mayor mvc", 0, 0, 3000, 3000) == FRASE_RATIFICA

    def test_las_otras_frases_no_cambian(self):
        """MC-01 a MC-04 siguen iguales: si la EPS levanta algo, manda su
        frase; si el hospital acepta una parte, la de aceptar."""
        assert (
            mesa.texto_de_la_conciliacion(None, 0, 1000, 2000, 3000)
            == "EN CONCILIACION EPS LEVANTA GLOSA"
        )
        assert mesa.texto_de_la_conciliacion("x", 2000, 0, 1000, 3000) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR "
            "CONCEPTO DE, X."
        )

    def test_se_reconoce_como_frase_del_motor(self):
        assert mesa.leer_lo_escrito(FRASE_RATIFICA) == (None, None)
        assert mesa.leer_lo_escrito(FRASE_RATIFICA.lower() + ".") == (None, None)
        assert mesa.es_frase_armada(FRASE_RATIFICA)

    def test_ratifica_todo_pone_la_frase_y_bloquea_la_casilla(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = _guardar(cliente, m, 1, {"acepta_ips": 0, "levanta_entidad": 0, "ratificado": 189945})
        assert d["texto_conciliacion"] == FRASE_RATIFICA
        assert d["texto_bloqueado"] is True and d["falta_concepto"] is False

    def test_escribir_el_concepto_sin_aceptar_nada_ratifica(self, cliente):  # noqa: F811
        """Si no se acepta ni se levanta nada, el ratificado se calcula solo
        (todo lo por conciliar) y la frase es la fija. El concepto se guarda:
        si después se acepta algo, vuelve."""
        m = _mesa(cliente)
        d = _guardar(cliente, m, 1, {"texto_conciliacion": "mayor mvc"})
        assert d["texto_conciliacion"] == FRASE_RATIFICA and d["texto_bloqueado"] is True
        d = _guardar(cliente, m, 1, {"acepta_ips": "189.945"})
        assert d["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $189.945 POR CONCEPTO "
            "DE, MAYOR MVC."
        )
        assert d["texto_bloqueado"] is False

    def test_un_ratificado_de_antes_sin_texto_sale_con_la_frase(self, cliente, db):  # noqa: F811
        """Un renglón que se ratificó antes de este cambio quedó sin texto: en
        la pantalla y en el acta sale con la frase que le toca."""
        from app.models.db import MesaLineaRecord

        m = _mesa(cliente)
        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][1]["id"]).first()
        renglon.ratificado, renglon.texto_conciliacion = 189945, None
        db.commit()
        linea = _linea(cliente, m, 1)
        assert linea["texto_conciliacion"] == FRASE_RATIFICA and linea["texto_bloqueado"] is True
        # Uno sin decidir sigue en blanco.
        assert _linea(cliente, m, 2)["texto_conciliacion"] == ""

    def test_un_ratificado_parcial_no_es_sin_acuerdo(self, cliente):  # noqa: F811
        """Un ratificado que no cubre todo deja plata por decidir: no va la
        frase de «sin acuerdo» y la casilla no se bloquea."""
        m = _mesa(cliente)
        d = _guardar(cliente, m, 1, {"ratificado": 1000})
        assert d["texto_conciliacion"] != FRASE_RATIFICA and d["texto_bloqueado"] is False
        assert mesa.texto_de_la_conciliacion(None, 0, 0, 1000, 189945) == ""

    def test_la_frase_sin_la_coma_tambien_es_la_fija(self):
        sin_coma = "EN CONCILIACION SE RATIFICA GLOSA SIN ACUERDO ENTRE LAS PARTES."
        assert mesa.leer_lo_escrito(sin_coma) == (None, None)
        assert mesa.es_frase_armada(sin_coma)

    def test_lo_escrito_a_mano_no_se_pierde_bajo_la_frase_fija(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = _guardar(cliente, m, 1, {"texto_conciliacion": "en conciliacion se acuerda revisar"})
        assert d["texto_conciliacion"] == FRASE_RATIFICA  # sin valores: todo ratificado
        d = _guardar(cliente, m, 1, {"acepta_ips": 1000})
        assert d["texto_conciliacion"] == "EN CONCILIACION SE ACUERDA REVISAR"
        assert d["texto_a_mano"] is True


class TestLaFraseSaleDeLosValores:
    """Revisión del 13-10: lo guardado podía contradecir las cifras. Ahora lo
    que se ve y lo que sale en el acta se arma siempre con los valores."""

    def _renglon(self, db, m, n, **campos):  # noqa: F811
        from app.models.db import MesaLineaRecord

        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][n]["id"]).first()
        for k, v in campos.items():
            setattr(renglon, k, v)
        db.commit()

    def test_un_acta_cambiada_en_excel_no_dice_ratifica_si_acepta(self, cliente, db):  # noqa: F811
        m = _mesa(cliente)
        self._renglon(
            db, m, 1, acepta_ips=1000, ratificado=188945, texto_conciliacion=FRASE_RATIFICA
        )
        linea = _linea(cliente, m, 1)
        assert linea["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $1.000."
        )
        assert linea["falta_concepto"] is True

    def test_un_ratificado_con_concepto_de_la_version_anterior(self, cliente, db):  # noqa: F811
        """Con el PR #950, escribir solo el concepto sin valores dejaba el
        concepto suelto como texto, con todo ratificado."""
        m = _mesa(cliente)
        self._renglon(
            db,
            m,
            1,
            ratificado=189945,
            concepto_conciliacion="NO ANEXA AUTORIZACION",
            texto_conciliacion="NO ANEXA AUTORIZACION",
        )
        assert _linea(cliente, m, 1)["texto_conciliacion"] == FRASE_RATIFICA

    def test_guardar_otra_casilla_devuelve_lo_mismo_que_la_mesa(self, cliente, db):  # noqa: F811
        m = _mesa(cliente)
        self._renglon(db, m, 1, ratificado=189945, texto_conciliacion=None)
        d = _guardar(cliente, m, 1, {"tipo_glosa": "MEDICO"})
        assert (
            d["texto_conciliacion"] == FRASE_RATIFICA == _linea(cliente, m, 1)["texto_conciliacion"]
        )

    def test_la_revision_marca_la_frase_que_no_cuadra(self):
        from app.services.acta_conciliacion_excel import Acta, LineaActa, revisar

        def linea(fila, acepta, texto):
            return LineaActa(
                fila_excel=fila,
                item=str(fila),
                factura=f"HUS{fila}",
                glosa_inicial=3000,
                pendiente=3000,
                acepta_ips=acepta,
                ratificado=3000 - acepta,
                texto_conciliacion=texto,
            )

        acta = Acta(
            lineas=[
                linea(12, 1000, FRASE_RATIFICA),
                linea(13, 0, "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $3.000."),
                linea(14, 0, FRASE_RATIFICA),
            ]
        )
        problemas = [(x["fila_excel"], x["problema"]) for x in revisar(acta)["hallazgos"]]
        assert (12, "la frase no cuadra con los valores") in problemas
        assert (13, "la frase no cuadra con los valores") in problemas
        assert (14, "la frase no cuadra con los valores") not in problemas

    @pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
    def test_la_frase_va_al_acta(self, cliente, db):  # noqa: F811
        from app.models.db import MesaLineaRecord

        m = _mesa(cliente)
        _guardar(cliente, m, 0, {"acepta_ips": 0, "levanta_entidad": 0, "ratificado": 3436})
        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][1]["id"]).first()
        renglon.ratificado, renglon.texto_conciliacion = 189945, None
        db.commit()
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        assert ws["Q12"].value == FRASE_RATIFICA and ws["Q13"].value == FRASE_RATIFICA
        assert ws["R12"].value is None  # la observación de la NC es solo si acepta


# ══ 3. «Motivo de la glosa» ═══════════════════════════════════════════════
class TestLaColumnaDelMotivo:
    HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )

    def test_la_columna_se_llama_motivo_de_la_glosa(self):
        encabezado = self.HTML[self.HTML.index('<table class="mesa-tabla" id="mesa-tabla">') :][
            :600
        ]
        assert "<th>Motivo de la glosa</th>" in encabezado
        assert "<th>Servicio</th>" not in encabezado
        assert 'placeholder="Factura, código o motivo"' in self.HTML


# ══ 4. «Por conciliar» escrito a mano ═════════════════════════════════════
class TestPorConciliarAMano:
    def test_lo_que_no_entra_queda_como_aceptado_en_la_glosa_inicial(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = _guardar(cliente, m, 1, {"por_conciliar": "100.000"})
        assert d["por_conciliar"] == 100000 and d["valor_aceptado_tramite"] == 89945
        assert d["por_conciliar_a_mano"] is True
        linea = _linea(cliente, m, 1)
        assert linea["glosa_inicial"] == 189945  # lo glosado no cambia
        assert linea["por_conciliar"] == 100000 and linea["por_conciliar_a_mano"] is True
        # Un renglón sin decidir sigue sin decidir.
        assert linea["ratificado"] == 0 and linea["texto_conciliacion"] == ""

    @pytest.mark.parametrize("valor", [0, "0", "189.945", 189945])
    def test_de_cero_a_lo_glosado(self, cliente, valor):  # noqa: F811
        m = _mesa(cliente)
        assert _patch(cliente, m, 1, {"por_conciliar": valor}).status_code == 200

    @pytest.mark.parametrize(
        "valor, dice",
        [
            ("189.946", "no puede pasar de lo glosado en este renglón ($189.945)"),
            (500000, "no puede pasar de lo glosado"),
            ("-5", "no puede ser negativo"),
            ("abc", "Escriba el valor"),
            ("", "Escriba el valor"),
            # Errores de tecleo con números: el lector general los perdona
            # («1O0.000» → 10.000, «1e9» → 19) y movería plata al «aceptado».
            ("1O0.000", "Escriba el valor"),
            ("1e9", "Escriba el valor"),
            ("150.000x", "Escriba el valor"),
            ("15100.5", "Escriba el valor"),
            # Los que el revisor vio pasar como $0 (13-10-2026).
            ("189.945,00.", "Escriba el valor"),
            ("25.100,5.0", "Escriba el valor"),
            ("1.000,00,0", "Escriba el valor"),
        ],
    )
    def test_lo_que_no_se_deja(self, cliente, valor, dice):  # noqa: F811
        """Un texto sin números no es cero: toda la glosa pasaría a «aceptado
        en la glosa inicial» por un error de digitación."""
        m = _mesa(cliente)
        r = _patch(cliente, m, 1, {"por_conciliar": valor, "acepta_ips": 1000})
        assert r.status_code == 422 and dice in r.json()["detail"]
        linea = _linea(cliente, m, 1)  # no quedó nada a medio guardar
        assert linea["por_conciliar"] == 189945 and linea["acepta_ips"] == 0

    def test_true_no_es_un_peso(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        assert _patch(cliente, m, 1, {"por_conciliar": True}).status_code == 422
        assert _linea(cliente, m, 1)["por_conciliar"] == 189945

    def test_nan_no_pasa(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        r = cliente.patch(
            f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][1]['id']}",
            content='{"por_conciliar": NaN}',
            headers={"Content-Type": "application/json"},
        )
        assert r.status_code == 422
        assert _linea(cliente, m, 1)["por_conciliar"] == 189945

    @pytest.mark.parametrize("valor", ["$ 150.000", "150.000,50", "150000"])
    def test_lo_que_si_se_lee(self, cliente, valor):  # noqa: F811
        m = _mesa(cliente)
        d = _guardar(cliente, m, 1, {"por_conciliar": valor})
        assert 150000 <= d["por_conciliar"] <= 150000.5

    def test_escribir_el_mismo_valor_no_lo_vuelve_a_mano(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        d = _guardar(cliente, m, 4, {"por_conciliar": "15.100"})  # lo mismo que trae la hoja
        assert d["por_conciliar_a_mano"] is False and d["valor_aceptado_tramite"] == 600

    def test_un_renglon_decidido_se_recalcula(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        _guardar(cliente, m, 1, {"acepta_ips": "50.000", "texto_conciliacion": "x"})
        d = _guardar(cliente, m, 1, {"por_conciliar": "100.000"})
        assert d["valores"]["ratificado"] == 50000 and d["pendiente"] == 0
        assert "PARCIAL POR EL VALOR DE $50.000" in d["texto_conciliacion"]
        d = _guardar(cliente, m, 1, {"por_conciliar": "50.000"})
        assert d["valores"]["ratificado"] == 0
        assert "TOTAL POR EL VALOR DE $50.000" in d["texto_conciliacion"]

    def test_completar_con_la_hoja_no_lo_pisa(self, cliente):  # noqa: F811
        m = _mesa(cliente)  # la SO0701 trae $600 aceptados en la glosa inicial
        _guardar(cliente, m, 4, {"por_conciliar": "15.700"})
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-hoja",
            files={"archivo": ("hoja.xlsx", _hoja_nueva_eps(*_la_factura_del_pantallazo()))},
        )
        so = r.json()["mesa"]["lineas"][4]
        assert so["por_conciliar"] == 15700 and so["valor_aceptado_tramite"] == 0
        # No se descarta en silencio lo que dice la hoja: se avisa.
        assert r.json()["total_a_mano"] == 1
        assert r.json()["a_mano"][0]["aceptado_en_la_hoja"] == 600

    def test_una_hoja_sin_la_columna_no_avisa_de_mas(self, cliente):  # noqa: F811
        m = _mesa(cliente)
        _guardar(cliente, m, 1, {"por_conciliar": "100.000"})
        sin_columna = _hoja_nueva_eps(*_la_factura_del_pantallazo(True), sin_aceptado=True)
        r = cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-hoja",
            files={"archivo": ("hoja.xlsx", sin_columna)},
        )
        assert r.json()["total_a_mano"] == 0
        assert r.json()["mesa"]["lineas"][1]["por_conciliar"] == 100000

    @pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
    def test_el_acta_sigue_cuadrando(self, cliente):  # noqa: F811
        from app.services.acta_conciliacion_excel import leer_acta, revisar

        m = _mesa(cliente)
        _guardar(cliente, m, 1, {"por_conciliar": "100.000"})
        _guardar(cliente, m, 1, {"acepta_ips": "100.000", "texto_conciliacion": "x"})
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        assert ws["M13"].value == 100000 and ws["T13"].value == 89945
        problemas = [h["problema"] for h in revisar(leer_acta(r.content))["hallazgos"]]
        assert "el pendiente no cuadra" not in problemas
        assert "reparte más de lo glosado" not in problemas


# ══ La pantalla ═══════════════════════════════════════════════════════════
class TestLaPantalla:
    HTML = TestLaColumnaDelMotivo.HTML

    def test_por_conciliar_se_escribe(self):
        fila = self.HTML[self.HTML.index("function mesaPintar()") :][:9000]
        assert "mesaCeldaPorConciliar(l, cerrada)" in fila
        celda = self.HTML[self.HTML.index("function mesaCeldaPorConciliar") :][:900]
        assert 'class="num mesa-porc"' in celda
        assert "mesaGuardarPorConciliar(' + l.id + ', this)" in celda
        cuerpo = self.HTML[self.HTML.index("async function mesaGuardarPorConciliar") :][:1400]
        # Si no se guarda, la casilla vuelve a lo que tenía; si se guarda, se
        # repinta solo ese renglón (no la tabla: borraría lo que se escribe).
        assert "if(!ok){" in cuerpo and "casilla.value = previa" in cuerpo
        assert "mesaPintar()" not in cuerpo and "data-previo" in cuerpo
        celda = self.HTML[self.HTML.index("function mesaCeldaPorConciliar") :][:900]
        assert "fmtNumCentavos(" in celda  # los centavos se ven, con el formato único
        ux = (Path(__file__).resolve().parents[2] / "static" / "sinac-ux.js").read_text(
            encoding="utf-8"
        )
        assert "numCentavos: formatoNumeroCentavos" in ux
        # Los botones «… todo» dicen el nuevo valor.
        assert "querySelectorAll('.mesa-todo button')" in cuerpo
        guardar = self.HTML[self.HTML.index("async function mesaGuardar(") :][:2600]
        assert "linea.por_conciliar = d.por_conciliar" in guardar and "return false" in guardar

    def test_eliminar_y_recuperar(self):
        assert 'id="mesa-eliminar" onclick="mesaEliminar()"' in self.HTML
        # .btn trae display:inline-flex: sin esta regla, hidden no lo esconde.
        assert "#mesa-eliminar[hidden]{display:none}" in self.HTML
        assert 'onclick="mesaVerEliminadas()"' in self.HTML
        eliminar = self.HTML[self.HTML.index("async function mesaEliminar") :][:1500]
        assert "confirm(" in eliminar and "method:'DELETE'" in eliminar
        ver = self.HTML[self.HTML.index("async function mesaVerEliminadas") :][:1600]
        assert "estado=ELIMINADA" in ver and "mesaRestaurar(" in ver
        restaurar = self.HTML[self.HTML.index("async function mesaRestaurar") :][:600]
        assert "/restaurar'" in restaurar

    def test_la_frase_del_ratificado_se_muestra(self):
        armada = self.HTML[self.HTML.index("function mesaFraseArmada") :][:500]
        assert "SE RATIFICA GLOSA,? SIN ACUERDO ENTRE LAS PARTES" in armada
        guia = self.HTML[self.HTML.index('class="mesa-guia"') :][:7000]
        assert FRASE_RATIFICA in guia and "de $0 a lo glosado" in guia
