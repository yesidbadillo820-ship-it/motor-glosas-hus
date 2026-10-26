"""La mesa muestra lo ya aceptado y arma sola la frase del acta (13-10-2026).

Pedido de Yesid, con la hoja de trabajo de NUEVA EPS (1.299 renglones, 300
facturas):

1. «No me sale los valores aceptados en la glosa inicial y eso nos puede
   llevar a que el gestor acepte algo que ya había aceptado». La hoja titula
   esa columna «VALOR ACEPTADO POR IPS EN RTA TRAMITE GLOSA INICIAL» y el
   motor no la reconocía: la mesa abrió con Glosado = Por conciliar.
2. Que se vea en su propia columna, con la observación de la nota crédito.
   En esa hoja la nota es de la FACTURA (se repite en todos sus renglones), y
   en 62 de 83 facturas viene de un acta anterior, no de la glosa inicial.
3. «En esa celda yo solo colocaría el concepto… y ella me debería traer…
   EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR
   CONCEPTO DE, MAYOR MVC SEGUN CONTRACTO XXXX.» Lo que decidió él mismo:
   TOTAL si se acepta todo lo por conciliar; si la EPS levanta y el hospital
   no acepta nada, la frase fija «EN CONCILIACION EPS LEVANTA GLOSA» sin
   dejar escribir; si acepta una parte y la EPS levanta el resto, las dos
   frases.
4. «Todo esto debe salir en mayúsculas y en un formato de Arial y tamaño de
   10»: escogió «todos los renglones» del acta.

Además, la mesa que él ya tenía abierta (1.299 renglones, con trabajo hecho)
se completa con la hoja sin perder lo decidido.

Los datos de las pruebas son inventados; los títulos son los de la hoja real.
"""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pytest

from app.services import acta_conciliacion_armar as armador
from app.services import mesa_conciliacion as mesa
from tests.test_api.test_mesa_conciliacion import cliente, db  # noqa: F401

MODELO = Path(__file__).resolve().parents[2] / "plantillas" / "ACTA_SINAC_2026.xlsx"

# Los títulos tal como vienen en la fila 3 de la hoja de NUEVA EPS, con sus
# espacios dobles y finales.
TITULOS_NUEVA_EPS = [
    "N°",
    "ENTIDAD",
    "NIT",
    "FACTURA",
    "FECHA DE EGRESO PACIENTE",
    "FECHA DE FACTURA",
    "FECHA DE RADICACION",
    "VALOR FACTURA",
    "SALDO (ACTUALIZADO A LA CONCILIACION   jul 23)",
    "FECHA DE OBJECCION",
    "TIPO GLOSA ",
    "NO GLOSA",
    "CODIGO DE GLOSA ",
    "TIPIFICACION",
    "CONCEPTO DE GLOSA INICIAL",
    "MOTIVO GLOSA INICIAL  ",
    "VALOR DE LA GLOSA INICIAL ",
    "VALOR ACEPTADO POR IPS EN RTA TRAMITE  GLOSA INICIAL ",
    "RESPUESTA GLOSA  INICIAL  ",
    "FECHA DE NOTIFICACION RESPUESTA ENTIDAD",
    "CODIGO DE GLOSA  RATIFICADA",
    "CONCEPTO DE GLOSA RATIFICADA",
    "MOTIVO GLOSA RATIFICADA",
    "VALOR DE LA GLOSA RATIFICADA",
    "CONCEPTO DE NOTA CREDITO ",
    "VALOR NC",
    "CONCEPTO DE NOTA  DEBITO",
    "VALOR ND",
    "ABOGADO ASIGNADO (ACTUALIZADO)",
]

NC_DE_LA_FACTURA = (
    "SE REALIZA NC DE ACUERDO A TRAMITE DE OBJECION 119129 DE 16/06/2025 DONDE: "
    "SO0701 ESE HUS ACEPTA GLOSA PARCIAL POR $600 EN MEDICAMENTO DE PRUEBA"
)


def _renglon(n, factura, cod, glosa, aceptado, nc="-", valor_nc=0, sin_aceptado=False):
    fila = {t: None for t in TITULOS_NUEVA_EPS}
    fila.update(
        {
            "N°": n,
            "ENTIDAD": "NUEVA  E.P.S. S.A. NUEVA EMPRESA PROMOTORA DE SALUD S.A",
            "NIT": 900156264,
            "FACTURA": factura,
            "VALOR FACTURA": 2_000_000,
            "TIPO GLOSA ": "Glosa_Inicial",
            "CODIGO DE GLOSA ": cod,
            "TIPIFICACION": "TARIFAS" if str(cod).startswith(("TA", "2")) else "SOPORTES",
            "MOTIVO GLOSA INICIAL  ": f"SE GLOSA SERVICIO DE PRUEBA {n}",
            "VALOR DE LA GLOSA INICIAL ": glosa,
            "VALOR ACEPTADO POR IPS EN RTA TRAMITE  GLOSA INICIAL ": aceptado,
            "RESPUESTA GLOSA  INICIAL  ": f"{cod} ESE HUS NO ACEPTA GLOSA",
            "CONCEPTO DE NOTA CREDITO ": nc,
            "VALOR NC": valor_nc,
            "ABOGADO ASIGNADO (ACTUALIZADO)": "LEYES Y NEGOCIOS",
        }
    )
    titulos = [t for t in TITULOS_NUEVA_EPS if not (sin_aceptado and "VALOR ACEPTADO" in t)]
    return [fila[t] for t in titulos]


def _hoja_nueva_eps(*renglones, sin_aceptado=False) -> bytes:
    """Como la hoja real: dos filas de título y los encabezados en la 3.
    Con `sin_aceptado`, sin la columna de lo aceptado (así abrió la mesa
    real antes del arreglo: el motor no la reconocía)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "HOJA DE TRABAJO"
    ws.append(["CONCILIACION NUEVA EPS"])
    ws.append([])
    ws.append([t for t in TITULOS_NUEVA_EPS if not (sin_aceptado and "VALOR ACEPTADO" in t)])
    for r in renglones:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _la_factura_del_pantallazo(sin_aceptado=False):
    """La HUS0000363784 del pantallazo, con datos de prueba: cinco glosas, la
    NC de $600 repetida en todas, y solo la SO0701 con $600 aceptados."""
    f = "HUS0000900001"
    return [
        _renglon(1, f, "TA0201", 3436, 0, NC_DE_LA_FACTURA, 600, sin_aceptado),
        _renglon(2, f, "TA0801", 189945, 0, NC_DE_LA_FACTURA, 600, sin_aceptado),
        _renglon(3, f, "TA2301", 77921, 0, NC_DE_LA_FACTURA, 600, sin_aceptado),
        _renglon(4, f, "TA0101", 34580, 0, NC_DE_LA_FACTURA, 600, sin_aceptado),
        _renglon(5, f, "SO0701", 15700, 600, NC_DE_LA_FACTURA, 600, sin_aceptado),
        _renglon(6, "HUS0000900002", "TA0201", 50000, 0, " ", 0, sin_aceptado),
    ]


def _abrir_hoja(cliente, contenido):  # noqa: F811
    r = cliente.post(
        "/conciliaciones/mesa/abrir",
        files={"facturas": ("hoja.xlsx", contenido)},
        data={"numero_acta": "900"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def _guardar(cliente, m, n, cambios):  # noqa: F811
    r = cliente.patch(f"/conciliaciones/mesa/{m['id']}/linea/{m['lineas'][n]['id']}", json=cambios)
    assert r.status_code == 200, r.text
    return r.json()


# ══ 1. La hoja de NUEVA EPS se lee completa ═══════════════════════════════
class TestLaHojaDeNuevaEps:
    def test_lee_lo_aceptado_en_la_glosa_inicial(self):
        filas, indice = armador.leer_archivo_eps(_hoja_nueva_eps(*_la_factura_del_pantallazo()))
        assert "valor_aceptado_tramite" in indice
        assert [f["valor_aceptado_tramite"] for f in filas] == [0, 0, 0, 0, 600, 0]

    def test_lee_la_nota_credito_de_la_factura(self):
        entrada = armador.preparar_un_archivo(
            _hoja_nueva_eps(*_la_factura_del_pantallazo()), armador.Encabezado()
        )
        lineas = entrada.resultado.acta.lineas
        assert [x.nota_credito_previa for x in lineas[:5]] == [NC_DE_LA_FACTURA] * 5
        assert [x.valor_nc_previa for x in lineas[:5]] == [600] * 5
        # «-» y un espacio no son una nota.
        assert lineas[5].nota_credito_previa == "" and lineas[5].valor_nc_previa == 0

    def test_lo_por_conciliar_descuenta_lo_ya_aceptado(self):
        entrada = armador.preparar_un_archivo(
            _hoja_nueva_eps(*_la_factura_del_pantallazo()), armador.Encabezado()
        )
        so = entrada.resultado.acta.lineas[4]
        assert (so.glosa_inicial, so.valor_aceptado_tramite, so.por_conciliar) == (
            15700,
            600,
            15100,
        )

    @pytest.mark.parametrize("valor", ["-", " ", None, "N/A", "0"])
    def test_lo_que_no_es_una_nota(self, valor):
        assert armador._nota_de_la_hoja(valor) == ""

    def test_los_saltos_de_excel_se_vuelven_espacios(self):
        assert armador._nota_de_la_hoja("SE REALIZA NC_x000D_\nPOR X  ") == "SE REALIZA NC POR X"


class TestLosCodigosDelManualAnterior:
    """1.129 de las 1.299 glosas de la hoja traen el código viejo (202, 208…):
    el motor los dejaba en blanco y la mesa decía «Falta definir 1.135»."""

    @pytest.mark.parametrize(
        "valor,codigo", [(208, "208"), ("202", "202"), (545.0, "545"), (" 307 ", "307")]
    )
    def test_se_escriben_como_los_trae_la_hoja(self, valor, codigo):
        assert armador.codigo_del_manual_anterior(valor) == codigo

    @pytest.mark.parametrize("valor", [None, "", 12, 1234, "TA08", "20A", True, 99, 0])
    def test_lo_que_no_es_un_codigo_viejo(self, valor):
        assert armador.codigo_del_manual_anterior(valor) == ""

    def test_la_mesa_no_los_marca_en_ambar(self):
        hoja = _hoja_nueva_eps(_renglon(1, "HUS0000900003", 208, 231000, 0))
        r = armador.preparar_un_archivo(hoja, armador.Encabezado()).resultado
        assert r.acta.lineas[0].cod_glosa == "208"
        assert r.acta.lineas[0].tipificacion == "TARIFAS"
        assert r.acta.lineas[0].tipo_glosa == "ADMINISTRATIVA"
        assert r.avisos == []

    def test_sin_tipificacion_dice_que_es_del_manual_anterior(self):
        fila = _renglon(1, "HUS0000900003", 847, 1000, 0)
        fila[TITULOS_NUEVA_EPS.index("TIPIFICACION")] = None
        r = armador.preparar_un_archivo(_hoja_nueva_eps(fila), armador.Encabezado()).resultado
        assert "del manual de glosas anterior" in r.avisos[0].motivo


# ══ 2. La frase del acta ═════════════════════════════════════════════════
class TestLaFraseDelActa:
    """Los ejemplos son los del mensaje de Yesid (13-10-2026).

    Desde el 19-10-2026 quien acepta es la entidad («EN CONCILIACION EPS
    ACEPTA GLOSA…»): lo escogió Yesid (MC-14) y cambió «ESE HUS ACEPTA»."""

    def test_acepta_una_parte(self):
        assert mesa.texto_de_la_conciliacion(
            "mayor mvc segun contracto xxxx",
            acepta=2000,
            levanta=0,
            ratificado=1000,
            por_conciliar=3000,
        ) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 "
            "POR CONCEPTO DE, MAYOR MVC SEGUN CONTRACTO XXXX."
        )

    def test_acepta_todo(self):
        assert mesa.texto_de_la_conciliacion(
            "mayor mvc segun contracto xxxx",
            acepta=3000,
            levanta=0,
            ratificado=0,
            por_conciliar=3000,
        ) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $3.000 "
            "POR CONCEPTO DE, MAYOR MVC SEGUN CONTRACTO XXXX."
        )

    def test_total_es_todo_lo_por_conciliar_aunque_antes_se_aceptara_algo(self):
        """Glosa $15.700, ya aceptado $600: aceptar los $15.100 es TOTAL."""
        frase = mesa.texto_de_la_conciliacion("X", 15100, 0, 0, por_conciliar=15100)
        assert frase.startswith(
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $15.100"
        )

    def test_si_la_eps_levanta_la_frase_es_fija(self):
        assert mesa.texto_de_la_conciliacion("LO QUE SEA", 0, 3000, 0, 3000) == (
            "EN CONCILIACION EPS LEVANTA GLOSA"
        )

    def test_acepta_una_parte_y_la_eps_levanta_el_resto(self):
        assert mesa.texto_de_la_conciliacion(
            "mayor mvc segun contrato xxxx", 2000, 1000, 0, 3000
        ) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO "
            "DE, MAYOR MVC SEGUN CONTRATO XXXX. EPS LEVANTA LA DIFERENCIA POR EL VALOR DE $1.000."
        )

    def test_si_ademas_queda_ratificado_no_es_toda_la_diferencia(self):
        frase = mesa.texto_de_la_conciliacion("X", 2000, 500, 500, 3000)
        assert frase.endswith("EPS LEVANTA GLOSA POR EL VALOR DE $500.")

    def test_sin_concepto_va_la_frase_sin_concepto(self):
        assert mesa.texto_de_la_conciliacion(None, 2000, 0, 1000, 3000) == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000."
        )

    def test_sin_decidir_queda_lo_escrito_en_mayuscula(self):
        # Sin valores en el renglón. Si queda ratificado, la frase es fija
        # (ver test_mesa_eliminar_ratifica_y_por_conciliar.py).
        assert mesa.texto_de_la_conciliacion("en revision", 0, 0, 0, 3000) == "EN REVISION"
        assert mesa.texto_de_la_conciliacion(None, 0, 0, 0, 3000) == ""

    def test_el_concepto_no_repite_por_concepto_de_ni_el_punto(self):
        frase = mesa.texto_de_la_conciliacion("Por concepto de: mayor valor.", 2000, 0, 0, 3000)
        assert frase.endswith("POR CONCEPTO DE, MAYOR VALOR.")

    def test_las_tildes_se_conservan_en_mayuscula(self):
        assert "MEDICACIÓN" in mesa.texto_de_la_conciliacion("medicación", 1, 0, 0, 3)

    @pytest.mark.parametrize(
        "valor,escrito",
        [(2000, "$2.000"), (15100, "$15.100"), (1234567, "$1.234.567"), (25074.9, "$25.074,90")],
    )
    def test_la_plata_se_escribe_como_en_colombia(self, valor, escrito):
        assert mesa.pesos_del_texto(valor) == escrito


class TestLeerLoEscrito:
    def test_la_frase_del_motor_devuelve_su_concepto(self):
        frase = mesa.texto_de_la_conciliacion("mayor mvc", 2000, 1000, 0, 3000)
        assert mesa.leer_lo_escrito(frase) == ("MAYOR MVC", None)

    def test_un_concepto_con_puntos_adentro(self):
        frase = mesa.texto_de_la_conciliacion("contrato 02-01-06. ver anexo", 2000, 0, 0, 3000)
        assert mesa.leer_lo_escrito(frase) == ("CONTRATO 02-01-06. VER ANEXO", None)

    def test_la_frase_de_levanta_no_es_concepto(self):
        assert mesa.leer_lo_escrito("en conciliación eps levanta glosa.") == (None, None)

    def test_un_texto_entero_se_respeta(self):
        assert mesa.leer_lo_escrito("En conciliación se acuerda pagar") == (
            None,
            "EN CONCILIACIÓN SE ACUERDA PAGAR",
        )

    def test_lo_demas_es_el_concepto(self):
        assert mesa.leer_lo_escrito("  mayor   mvc  ") == ("MAYOR MVC", None)
        assert mesa.leer_lo_escrito("   ") == (None, None)

    @pytest.mark.parametrize(
        "retocada",
        [
            # sin el punto final
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO DE, MAYOR MVC",
            # con tilde y en minúscula
            "En conciliación ESE HUS acepta glosa parcial por el valor de $2.000 por concepto de, mayor mvc.",
            # sin la coma, y «ACEPTA LA GLOSA»
            "EN CONCILIACION ESE HUS ACEPTA LA GLOSA TOTAL POR EL VALOR DE $2.000 POR CONCEPTO DE MAYOR MVC.",
        ],
    )
    def test_la_frase_retocada_a_mano_se_sigue_reconociendo(self, retocada):
        """Revisión del 13-10: si no se reconocía, la frase quedaba congelada
        con el valor viejo aunque cambiara «Acepta IPS»."""
        assert mesa.leer_lo_escrito(retocada) == ("MAYOR MVC", None)

    @pytest.mark.parametrize(
        "escrito, concepto",
        [
            ("por concepto del mayor valor", "MAYOR VALOR"),
            ("Por concepto de: mayor valor.", "MAYOR VALOR"),
            ("por concepto deportivo", "POR CONCEPTO DEPORTIVO"),
        ],
    )
    def test_por_concepto_del_no_se_come_la_letra(self, escrito, concepto):
        """Antes, «por concepto del mayor valor» salía «L MAYOR VALOR»."""
        assert mesa.leer_lo_escrito(escrito) == (concepto, None)


# ══ 3. En la mesa ════════════════════════════════════════════════════════
class TestLaMesaMuestraLoYaAceptado:
    def test_cada_renglon_trae_lo_aceptado_y_la_nota_de_su_factura(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        so = m["lineas"][4]
        assert so["valor_aceptado_tramite"] == 600 and so["por_conciliar"] == 15100
        assert all(x["nota_credito_previa"] == NC_DE_LA_FACTURA for x in m["lineas"][:5])
        assert all(x["valor_nc_previa"] == 600 for x in m["lineas"][:5])
        assert m["lineas"][5]["nota_credito_previa"] == ""
        assert m["resumen"]["aceptado_en_tramite"] == 600
        assert m["resumen"]["facturas_con_nota_credito"] == 1
        assert m["resumen"]["por_conciliar"] == m["resumen"]["glosado"] - 600


class TestLaFraseEnLaMesa:
    def test_se_escribe_el_concepto_y_vuelve_la_frase(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        d = _guardar(cliente, m, 0, {"acepta_ips": "2.000", "texto_conciliacion": "mayor mvc"})
        assert d["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO "
            "DE, MAYOR MVC."
        )
        assert d["concepto_conciliacion"] == "MAYOR MVC"
        assert d["texto_bloqueado"] is False and d["falta_concepto"] is False

    def test_si_cambia_el_valor_la_frase_se_rehace_con_el_mismo_concepto(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        _guardar(cliente, m, 0, {"acepta_ips": "2.000", "texto_conciliacion": "mayor mvc"})
        d = _guardar(cliente, m, 0, {"acepta_ips": "3.436"})
        assert d["texto_conciliacion"].startswith(
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $3.436"
        )
        assert d["texto_conciliacion"].endswith("POR CONCEPTO DE, MAYOR MVC.")

    def test_levanta_todo_bloquea_y_aceptar_despues_recupera_el_concepto(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        _guardar(cliente, m, 0, {"acepta_ips": "2.000", "texto_conciliacion": "mayor mvc"})
        d = _guardar(cliente, m, 0, {"acepta_ips": 0, "levanta_entidad": 3436, "ratificado": 0})
        assert d["texto_conciliacion"] == "EN CONCILIACION EPS LEVANTA GLOSA"
        assert d["texto_bloqueado"] is True
        # Lo que se escriba con la EPS levantando no cambia la frase.
        d = _guardar(cliente, m, 0, {"texto_conciliacion": "otra cosa"})
        assert d["texto_conciliacion"] == "EN CONCILIACION EPS LEVANTA GLOSA"
        d = _guardar(cliente, m, 0, {"acepta_ips": 3436, "levanta_entidad": 0, "ratificado": 0})
        assert d["texto_conciliacion"].endswith("POR CONCEPTO DE, OTRA COSA.")

    def test_aceptar_sin_concepto_avisa(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        d = _guardar(cliente, m, 0, {"acepta_ips": "2.000"})
        assert d["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000."
        )
        assert d["falta_concepto"] is True
        linea = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][0]
        assert linea["falta_concepto"] is True

    def test_la_frase_sobrevive_si_se_vuelve_a_abrir(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        _guardar(cliente, m, 4, {"acepta_ips": "Acepta", "texto_conciliacion": "x"})
        _guardar(cliente, m, 4, {"acepta_ips": 15100})
        linea = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][4]
        assert linea["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR EL VALOR DE $15.100 POR CONCEPTO DE, X."
        )
        assert linea["concepto_conciliacion"] == "X"

    def test_un_texto_de_antes_no_se_vuelve_el_concepto(self, cliente, db):  # noqa: F811
        """Una mesa abierta antes del 13-10: el gestor escribió el texto
        entero, con su valor. Si se volviera el concepto, la frase saldría
        con dos valores («…$3.000 POR CONCEPTO DE, SE ACEPTA $2.000…»)."""
        from app.models.db import MesaLineaRecord

        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][0]["id"]).first()
        renglon.acepta_ips, renglon.texto_conciliacion = 2000, "SE ACEPTA $2.000 POR MAYOR VALOR"
        db.commit()
        d = _guardar(cliente, m, 0, {"acepta_ips": 3000})
        assert d["texto_conciliacion"] == "SE ACEPTA $2.000 POR MAYOR VALOR"
        assert d["texto_a_mano"] is True and d["falta_concepto"] is False
        linea = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][0]
        assert linea["texto_a_mano"] is True
        # Cuando el gestor escribe el concepto, la frase sale sola.
        d = _guardar(cliente, m, 0, {"texto_conciliacion": "mayor valor"})
        assert d["texto_conciliacion"] == (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $3.000 POR CONCEPTO "
            "DE, MAYOR VALOR."
        )
        assert d["texto_a_mano"] is False

    def test_un_texto_entero_que_ya_empieza_por_en_conciliacion_se_respeta(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        d = _guardar(
            cliente,
            m,
            0,
            {"acepta_ips": 1000, "texto_conciliacion": "en conciliacion se acuerda algo distinto"},
        )
        assert d["texto_conciliacion"] == "EN CONCILIACION SE ACUERDA ALGO DISTINTO"


# ══ 4. Completar la mesa que ya estaba abierta ═══════════════════════════
class TestCompletarLaMesaConLaHoja:
    def _mesa_vieja(self, cliente):  # noqa: F811
        """Como la mesa real: abierta sin la columna de lo aceptado."""
        m = _abrir_hoja(
            cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo(True), sin_aceptado=True)
        )
        assert m["lineas"][4]["valor_aceptado_tramite"] == 0
        return m

    def _completar(self, cliente, m, contenido=None):  # noqa: F811
        contenido = contenido or _hoja_nueva_eps(*_la_factura_del_pantallazo())
        return cliente.post(
            f"/conciliaciones/mesa/{m['id']}/completar-con-hoja",
            files={"archivo": ("hoja.xlsx", contenido)},
        )

    def test_llena_lo_aceptado_y_la_nota_sin_borrar_lo_decidido(self, cliente):  # noqa: F811
        m = self._mesa_vieja(cliente)
        _guardar(cliente, m, 0, {"acepta_ips": "2.000", "texto_conciliacion": "mayor mvc"})
        r = self._completar(cliente, m)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["con_aceptado_en_glosa_inicial"] == 1
        assert d["aceptado_en_glosa_inicial"] == 600
        assert d["facturas_con_nota_credito"] == 1
        assert d["total_sin_pareja"] == 0 and d["total_revisar"] == 0
        lineas = d["mesa"]["lineas"]
        assert lineas[4]["valor_aceptado_tramite"] == 600 and lineas[4]["por_conciliar"] == 15100
        assert lineas[0]["acepta_ips"] == 2000  # lo decidido sigue ahí
        assert lineas[0]["texto_conciliacion"].endswith("POR CONCEPTO DE, MAYOR MVC.")
        assert lineas[0]["nota_credito_previa"] == NC_DE_LA_FACTURA

    def test_lo_que_ahora_reparte_de_mas_se_devuelve_para_revisar(self, cliente):  # noqa: F811
        """La SO0701 se aceptó toda ($15.700) antes de saber que ya se habían
        aceptado $600: ahora reparte $600 de más. Puede ser aceptar dos veces."""
        m = self._mesa_vieja(cliente)
        _guardar(cliente, m, 4, {"acepta_ips": 15700, "levanta_entidad": 0, "ratificado": 0})
        d = self._completar(cliente, m).json()
        assert d["total_revisar"] == 1
        assert d["revisar"][0]["cod_glosa"] == "SO0701" and d["revisar"][0]["de_mas"] == 600
        so = d["mesa"]["lineas"][4]
        assert so["acepta_ips"] == 15700 and so["ratificado"] == 0  # no se toca lo decidido
        assert so["pendiente"] == -600

    def test_el_ratificado_de_un_renglon_decidido_se_recalcula(self, cliente):  # noqa: F811
        m = self._mesa_vieja(cliente)
        _guardar(cliente, m, 4, {"acepta_ips": 5000})  # ratifica 10.700 de 15.700
        so = self._completar(cliente, m).json()["mesa"]["lineas"][4]
        assert so["ratificado"] == 15100 - 5000 and so["pendiente"] == 0

    def test_un_renglon_sin_decidir_sigue_sin_decidir(self, cliente):  # noqa: F811
        m = self._mesa_vieja(cliente)
        so = self._completar(cliente, m).json()["mesa"]["lineas"][4]
        assert so["acepta_ips"] == 0 and so["ratificado"] == 0 and so["texto_conciliacion"] == ""

    def test_una_mesa_cerrada_no_se_toca(self, cliente, db):  # noqa: F811
        from app.models.db import MESA_CERRADA, MesaConciliacionRecord

        m = self._mesa_vieja(cliente)
        db.query(MesaConciliacionRecord).filter_by(id=m["id"]).update({"estado": MESA_CERRADA})
        db.commit()
        assert self._completar(cliente, m).status_code == 409

    def test_un_archivo_que_no_es_la_hoja_se_dice(self, cliente):  # noqa: F811
        m = self._mesa_vieja(cliente)
        wb = openpyxl.Workbook()
        wb.active.append(["NADA QUE VER"])
        buf = io.BytesIO()
        wb.save(buf)
        r = self._completar(cliente, m, buf.getvalue())
        assert r.status_code == 422 and "No se reconoció el archivo" in r.json()["detail"]

    def test_completa_el_codigo_que_la_mesa_no_tenia(self, cliente, db):  # noqa: F811
        """La mesa real se abrió con los códigos viejos en blanco (y en ámbar)."""
        from app.models.db import MesaLineaRecord

        m = self._mesa_vieja(cliente)
        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][5]["id"]).first()
        renglon.cod_glosa, renglon.aviso = "", "No se pudo leer el código de glosa de «208»"
        db.commit()
        d = self._completar(cliente, m).json()
        assert d["codigos_completados"] == 1 and d["total_sin_pareja"] == 0
        linea = d["mesa"]["lineas"][5]
        assert linea["cod_glosa"] == "TA0201" and linea["aviso"] == ""

    def test_el_acta_de_la_mesa_no_sirve_para_completar(self, cliente):  # noqa: F811
        """El acta que descarga la mesa no trae la nota crédito de la factura:
        completar con ella la borraba en toda la mesa (revisión del 13-10)."""
        if not MODELO.is_file():
            pytest.skip("falta el modelo del acta")
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        acta = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx").content
        r = self._completar(cliente, m, acta)
        assert r.status_code == 422 and "es un acta" in r.json()["detail"]
        linea = cliente.get(f"/conciliaciones/mesa/{m['id']}").json()["lineas"][0]
        assert linea["nota_credito_previa"] == NC_DE_LA_FACTURA

    def test_una_hoja_sin_la_columna_no_borra_lo_que_ya_se_sabia(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        _guardar(cliente, m, 4, {"acepta_ips": 15100, "texto_conciliacion": "x"})
        sin_columna = _hoja_nueva_eps(*_la_factura_del_pantallazo(True), sin_aceptado=True)
        d = self._completar(cliente, m, sin_columna).json()
        so = d["mesa"]["lineas"][4]
        assert so["valor_aceptado_tramite"] == 600 and so["por_conciliar"] == 15100
        assert so["ratificado"] == 0 and "TOTAL" in so["texto_conciliacion"]
        assert d["aceptado_en_glosa_inicial"] == 600 and d["total_revisar"] == 0

    def test_solo_la_nota_credito_no_reescribe_el_texto_decidido(self, cliente, db):  # noqa: F811
        """Completar trae la NC a toda la factura; el texto de un renglón ya
        decidido, escrito antes del cambio, no se toca por eso."""
        from app.models.db import MesaLineaRecord

        m = self._mesa_vieja(cliente)
        renglon = db.query(MesaLineaRecord).filter_by(id=m["lineas"][0]["id"]).first()
        renglon.acepta_ips, renglon.texto_conciliacion = 2000, "se acepta $2.000 por mayor valor"
        db.commit()
        d = self._completar(cliente, m).json()
        linea = d["mesa"]["lineas"][0]
        assert linea["nota_credito_previa"] == NC_DE_LA_FACTURA
        # Lo guardado no se tocó; en la pantalla y en el acta va en mayúscula.
        db.refresh(renglon)
        assert renglon.texto_conciliacion == "se acepta $2.000 por mayor valor"
        assert linea["texto_conciliacion"] == "SE ACEPTA $2.000 POR MAYOR VALOR"

    def test_un_renglon_que_la_hoja_no_trae_queda_como_estaba(self, cliente):  # noqa: F811
        m = self._mesa_vieja(cliente)
        solo_cinco = _hoja_nueva_eps(*_la_factura_del_pantallazo()[:5])
        d = self._completar(cliente, m, solo_cinco).json()
        assert d["total_sin_pareja"] == 1 and d["sin_pareja"][0]["factura"] == "HUS0000900002"


# ══ 5. El Excel del acta: renglones en MAYÚSCULAS y Arial 10 ═════════════
@pytest.mark.skipif(not MODELO.is_file(), reason="falta el modelo del acta")
class TestLosRenglonesDelActaEnArial10:
    def _acta(self, cliente):  # noqa: F811
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*_la_factura_del_pantallazo()))
        _guardar(cliente, m, 0, {"acepta_ips": "2.000", "texto_conciliacion": "mayor mvc"})
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        assert r.status_code == 200
        return openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]

    def test_cada_celda_de_los_renglones_va_en_arial_10(self, cliente):  # noqa: F811
        ws = self._acta(cliente)
        for fila in range(12, 18):
            for col in range(3, 24):  # C..W
                letra = ws.cell(fila, col).font
                assert (letra.name, letra.sz) == ("Arial", 10), ws.cell(fila, col).coordinate

    def test_todo_el_texto_de_los_renglones_va_en_mayuscula(self, cliente):  # noqa: F811
        ws = self._acta(cliente)
        assert ws["J12"].value == "SE GLOSA SERVICIO DE PRUEBA 1"
        assert ws["S12"].value == "LEYES Y NEGOCIOS"
        for fila in range(12, 18):
            for col in range(3, 24):
                valor = ws.cell(fila, col).value
                if isinstance(valor, str) and not valor.startswith("="):
                    assert valor == valor.upper(), ws.cell(fila, col).coordinate

    def test_la_frase_va_al_texto_y_a_la_nota_credito(self, cliente):  # noqa: F811
        ws = self._acta(cliente)
        frase = (
            "EN CONCILIACION ESE HUS ACEPTA GLOSA PARCIAL POR EL VALOR DE $2.000 POR CONCEPTO "
            "DE, MAYOR MVC."
        )
        assert ws["Q12"].value == frase and ws["R12"].value == frase
        assert ws["T16"].value == 600  # VALOR ACEPTADO EN GLOSA INICIAL

    def test_el_encabezado_y_los_titulos_quedan_con_la_letra_del_modelo(self, cliente):  # noqa: F811
        """La letra del modelo (Bookman), achicada a la escala de los
        renglones desde el 14-10-2026 (ver test_mesa_encabezado_y_nombre)."""
        ws = self._acta(cliente)
        assert ws["C11"].font.name == "Bookman Old Style" and ws["C11"].font.sz == 10
        assert ws["D7"].font.name == "Bookman Old Style"

    def test_la_fila_de_totales_tambien_y_conserva_su_alto(self, cliente):  # noqa: F811
        ws = self._acta(cliente)
        assert (ws["L18"].font.name, ws["L18"].font.sz, ws["L18"].font.b) == ("Arial", 10, True)
        assert ws.row_dimensions[18].height == 48.75

    def test_un_renglon_corto_no_queda_del_alto_de_la_letra_de_17(self, cliente):  # noqa: F811
        ws = self._acta(cliente)
        assert ws.row_dimensions[17].height < 21.75

    def test_un_texto_larguisimo_no_achica_la_letra_de_los_demas(self, cliente):  # noqa: F811
        """Acta real de NUEVA EPS (13-10): con más renglones que el modelo,
        los renglones nuevos compartían el formato, y un solo motivo
        larguísimo dejó 1.248 celdas de la columna J en Arial 8."""
        renglones = [_renglon(n, f"HUS{n:010d}", "TA0201", 1000 + n, 0) for n in range(1, 281)]
        renglones[270][TITULOS_NUEVA_EPS.index("MOTIVO GLOSA INICIAL  ")] = "MOTIVO LARGO " * 400
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*renglones))
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(r.content))["ACTA"]
        tamanos = [ws.cell(f, 10).font.sz for f in range(12, 12 + 280)]
        assert tamanos[270] < 10  # solo ese baja, para que quepa
        assert tamanos.count(10) == 279

    def test_un_motivo_que_empieza_por_total_no_corta_el_acta(self, cliente):  # noqa: F811
        """El PDF y el Excel optimizado leen el acta hasta la fila TOTAL: un
        motivo «TOTAL FACTURADO…» cortaba ahí la lectura."""
        from app.services.acta_conciliacion_excel import leer_acta

        renglones = _la_factura_del_pantallazo()
        renglones[1][TITULOS_NUEVA_EPS.index("MOTIVO GLOSA INICIAL  ")] = (
            "TOTAL FACTURADO NO CORRESPONDE"
        )
        m = _abrir_hoja(cliente, _hoja_nueva_eps(*renglones))
        r = cliente.get(f"/conciliaciones/mesa/{m['id']}/acta.xlsx")
        acta = leer_acta(r.content)
        assert len(acta.lineas) == 6 and acta.fila_total == 18


class TestLaRevisionDelActa:
    def test_aceptada_sin_concepto_sale_en_la_revision(self):
        """Con la frase armada, un renglón aceptado sin concepto ya no queda
        vacío; la revisión lo seguía dejando pasar (revisión del 13-10)."""
        from app.services.acta_conciliacion_excel import Acta, LineaActa, revisar

        def linea(fila, texto):
            return LineaActa(
                fila_excel=fila,
                item=str(fila),
                factura=f"HUS{fila}",
                glosa_inicial=3000,
                pendiente=3000,
                acepta_ips=2000,
                ratificado=1000,
                texto_conciliacion=texto,
            )

        acta = Acta(
            lineas=[
                linea(12, mesa.texto_de_la_conciliacion(None, 2000, 0, 1000, 3000)),
                linea(13, mesa.texto_de_la_conciliacion("mayor mvc", 2000, 0, 1000, 3000)),
            ]
        )
        problemas = [(x["fila_excel"], x["problema"]) for x in revisar(acta)["hallazgos"]]
        assert (12, "aceptada sin concepto") in problemas
        assert (13, "aceptada sin concepto") not in problemas


# ══ 6. La pantalla ═══════════════════════════════════════════════════════
class TestLaPantallaDeLaMesa:
    HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(
        encoding="utf-8"
    )

    def test_lo_aceptado_en_la_glosa_inicial_tiene_su_columna(self):
        assert ">Aceptado glosa inicial</th>" in self.HTML
        fila = self.HTML[self.HTML.index("function mesaPintar()") :][:9000]
        assert "l.valor_aceptado_tramite" in fila and "mesa-previo" in fila
        # Una columna más: el detalle desplegado ocupa toda la fila.
        assert 'colspan="18"' in fila

    def test_la_nota_credito_de_la_factura_se_ve(self):
        celda = self.HTML[self.HTML.index("function mesaCeldaNotaPrevia") :][:700]
        assert "NC de la factura" in celda and "l.nota_credito_previa" in celda

    def test_la_casilla_del_texto_vuelve_con_la_frase_del_servidor(self):
        guardar = self.HTML[self.HTML.index("async function _mesaGuardar(") :][:2500]
        assert "linea.texto_conciliacion = d.texto_conciliacion" in guardar
        assert "mesaRepintarTexto(linea)" in guardar

    def test_si_la_eps_levanta_la_casilla_no_se_escribe(self):
        celda = self.HTML[self.HTML.index("function mesaCeldaTexto") :][:1200]
        assert "l.texto_bloqueado" in celda and "disabled" in celda
        # En la casilla queda el concepto; la frase entera, debajo.
        assert "l.concepto_conciliacion" in celda and "mesaInfoTexto(l, cerrada)" in celda
        info = self.HTML[self.HTML.index("function mesaInfoTexto") :][:1200]
        assert "mesa-frase" in info and "falta escribir el concepto" in info

    def test_bloqueado_muestra_lo_que_sale_en_el_acta(self):
        """Un renglón viejo en el que solo levanta la EPS: la casilla queda
        bloqueada, y el texto que imprime el acta se ve debajo."""
        info = self.HTML[self.HTML.index("function mesaInfoTexto") :][:1200]
        assert "l.texto_bloqueado && frase" in info

    def test_el_texto_escrito_a_mano_se_marca(self):
        info = self.HTML[self.HTML.index("function mesaInfoTexto") :][:1200]
        assert "l.texto_a_mano" in info and "texto escrito a mano" in info
        guardar = self.HTML[self.HTML.index("async function _mesaGuardar(") :][:2500]
        assert "linea.texto_a_mano = d.texto_a_mano" in guardar

    def test_no_se_corta_lo_que_el_gestor_esta_escribiendo(self):
        """Guardar «Acepta IPS» y pasar a escribir el concepto: la respuesta
        llegaba, se repintaba la casilla y el concepto quedaba «MAYO»."""
        repintar = self.HTML[self.HTML.index("function mesaRepintarTexto") :][:900]
        assert "document.activeElement === casilla" in repintar
        assert "[data-txt-info]" in repintar

    def test_el_resumen_de_completar_es_de_su_mesa(self):
        pintar = self.HTML[self.HTML.index("function mesaPintar()") :][:900]
        assert "getAttribute('data-mesa') !== String(MESA.id)" in pintar
        cuerpo = self.HTML[self.HTML.index("async function mesaCompletarConHoja") :][:5000]
        assert "caja.hidden = true" in cuerpo and "setAttribute('data-mesa', MESA.id)" in cuerpo

    def test_el_filtro_muestra_lo_que_ya_tiene_algo_aceptado(self):
        assert 'value="previo"' in self.HTML
        # Desde la mesa por páginas (23-10-2026) la regla del filtro vive en
        # mesaPasaFiltro (filtra los datos, no esconde filas).
        filtro = self.HTML[self.HTML.index("function mesaPasaFiltro(") :][:1500]
        assert "f.estado !== 'previo'" in filtro

    def test_el_boton_de_completar_usa_la_ruta(self):
        assert 'onchange="mesaCompletarConHoja(this)"' in self.HTML
        cuerpo = self.HTML[self.HTML.index("async function mesaCompletarConHoja") :][:2500]
        assert "'/completar-con-hoja'" in cuerpo and "d.total_revisar" in cuerpo

    def test_la_guia_explica_la_frase_y_lo_ya_aceptado(self):
        guia = self.HTML[self.HTML.index('class="mesa-guia"') :][:6000]
        for idea in (
            "solo el concepto",
            "EN CONCILIACION EPS LEVANTA GLOSA",
            "Aceptado glosa inicial",
        ):
            assert idea in guia
