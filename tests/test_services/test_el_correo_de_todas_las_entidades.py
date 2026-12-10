"""El correo de la respuesta, para todas las entidades que se contestan por correo
(27-11-2026).

Yesid, 27-11-2026: «pero es que la idea es que todas queden como hicimos proteger que
desde hay mismo el boton de marcar radicada se envie la respuesta sin entrar a otros
lados», y «no solo fomag quiere que todas las entidades quden como proteger».

Hasta hoy, el motor solo armaba el correo de FAMISANAR (la plantilla
`app/data/correo_de_respuesta_de_glosas.json`, confirmada con el correo del 06-11). Las
demás entidades que la ficha de Cartera tiene «por correo» salían con «Por correo» y
nada más. Ahora:
1. el correo se arma con las direcciones de su ficha (`origen` «FICHA»), con el texto
   general, y nunca con una dirección que la ficha no tenga;
2. PROTEGER no: se contesta en GENESIS (P-252). SALUD TOTAL tampoco: su ficha dice
   FileZilla y su instructivo, un envío con tres carpetas (P-218);
3. la ventana deja desmarcar direcciones, y el envío de verdad de un correo armado con
   la ficha pide que la persona diga que las revisó;
4. la ventana dice por dónde se contesta cada entidad cuando el motor no lo envía solo.

Se prueba contra el servidor de correo falso de `tests/correo_falso.py`: nada sale del
equipo. Las glosas son inventadas; las direcciones son las de la ficha versionada
(`tools/suite_cartera_hus/config/entidades.json`), leída sin claves (`_ficha`).
"""

from __future__ import annotations

import re

import pytest

from app.models.schemas import CanalDeLaVentanaOut
from app.services import envio_de_la_respuesta as er
from app.services import radicacion_entidades as R
from app.services.bandeja_glosas import canal_para_la_ventana, correo_de_la_glosa
from app.services.radicacion_entidades import correo_de_respuesta
from tests.test_services import test_el_motor_envia_la_respuesta as _envio
from tests.test_services.test_el_motor_envia_la_respuesta import (
    GI,
    USUARIO,
    _enviar,
    _nueva_glosa,
    _partes,
)

# Las mismas de las pruebas del envío: la base, el cliente y el servidor de correo falso.
db = _envio.db
client = _envio.client
correo = _envio.correo

# 30-11-2026 (PN-92): hasta ese día el ejemplo era SANITAS, que ya tiene su plantilla
# (el correo del 03-11, GI-33-5664-2026). Después fue ASMET, que también la tiene desde
# el 09-12-2026 (PN-98, el correo del 05-10, GI-19-5557-2026). El correo de la ficha se
# prueba con CAPITAL SALUD.
FICHA = [
    "siscog@capitalsalud.gov.co",
    "glosasyconciliaciones@capitalsalud.gov.co",
    "analistaconciliacion9@capitalsalud.gov.co",
]
CAPITAL = "CAPITAL SALUD ENTIDAD PROMOTORA DE SALUD DEL REGIMEN SUBSIDIADO S.A.S."
CAPITAL_NIT = "900298372"
_RE_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _de_la_ficha(db, **kw):
    datos = dict(eps="CAPITAL SALUD EPS-S", tercero_nombre=CAPITAL, tercero_nit=CAPITAL_NIT)
    datos.update(kw)
    return _nueva_glosa(db, **datos)


# ═══════════════════════════════════════════════════════════════════════
#  1 · El correo sale de la ficha de Cartera
# ═══════════════════════════════════════════════════════════════════════


class TestElCorreoDeLaFicha:
    def test_capital_salud_con_las_direcciones_de_su_ficha(self):
        cr = correo_de_respuesta(["CAPITAL SALUD EPS-S"], [CAPITAL_NIT])
        assert cr["origen"] == "FICHA" and cr["por_confirmar"] is True
        assert cr["para"] == FICHA
        assert cr["entidad"] == CAPITAL
        assert cr["asunto"] == f"RESPUESTA GLOSA {CAPITAL} {{gi}}"
        assert cr["texto"].startswith(f"Cordial saludo,\n\nSeñores {CAPITAL},\n\n")
        assert "a las glosas de {facturas} ({gi})" in cr["texto"]
        assert "Valor glosado: {glosado}. Valor aceptado: {aceptado}." in cr["texto"]
        assert "ficha de entidades de Cartera" in cr["fuente"]

    def test_el_texto_solo_usa_los_datos_del_molde_de_la_pantalla(self):
        """`V2.correoConLosDatos` llena {gi}, {facturas}, {glosado} y {aceptado}: otro
        dato quedaría escrito tal cual en el correo."""
        cr = correo_de_respuesta(["CAPITAL SALUD EPS-S"], [CAPITAL_NIT])
        assert set(re.findall(r"\{(\w+)\}", cr["asunto"] + cr["texto"])) <= {
            "gi",
            "facturas",
            "glosado",
            "aceptado",
        }
        lleno = er.con_los_datos(cr["texto"], GI, "HUS0000999901", 523009, 0)
        assert "{" not in lleno and "$ 523.009" in lleno and GI in lleno

    def test_famisanar_sigue_con_su_plantilla(self):
        cr = correo_de_respuesta(["FAMISANAR EPS"], ["830003564-7"])
        assert cr["origen"] == "PLANTILLA" and cr["por_confirmar"] is False
        assert cr["asunto"] == "NOTIFICACION RESPUESTA GLOSA INICIAL FAMISANAR {gi}"

    @pytest.mark.parametrize(
        "nombres,nits",
        [
            (["PROTEGER EPS"], ["901543211"]),  # se contesta en GENESIS (P-252)
            (["SALUD TOTAL EPS"], ["800130907"]),  # FileZilla y tres carpetas (P-218)
            (["FOMAG"], []),  # su robot (G-59)
            (["COOSALUD EPS"], []),
            (["NUEVA EPS"], ["900156264"]),  # la radica una persona
            (["SEGUROS DEL ESTADO"], []),  # su portal
        ],
        ids=["proteger", "salud_total", "fomag", "coosalud", "nueva_eps", "seguros_del_estado"],
    )
    def test_las_que_no_se_contestan_por_correo_no_lo_traen(self, nombres, nits):
        assert correo_de_respuesta(nombres, nits) is None

    def test_una_aseguradora_nunca_por_el_motor_aunque_su_ficha_diga_correo(self, monkeypatch):
        """PRI-28 (Yesid, 26-11-2026): «hay glosas que son de arl osea aseguradoras esas
        vamos analizarlas desde aca y damos respuesta desde aca ya qque esas no se van a
        mandar por el motor». Hoy ninguna aseguradora de la ficha dice «por correo»; si una
        llega a decirlo, el motor igual no le arma el correo."""
        ficha = {
            "fila": {
                "nombre": "SEGUROS DE VIDA SURAMERICANA S.A.",
                "nit": "890903790",
                "medio": "CORREO",
                "correo": "glosas@aseguradora-de-prueba.com",
                "direccion": "",
                "_propias": {"SURAMERICANA"},
            },
            "por_confirmar": False,
            "candidatas": [],
            "motivo": "",
            "nota": "",
        }
        monkeypatch.setattr(R, "buscar_ficha", lambda *a, **k: ficha)
        assert correo_de_respuesta(["SEGUROS DE VIDA SURAMERICANA S.A. ARL"], ["890903790"]) is None
        # Una EPS con la misma ficha sí lo trae: el seguro es solo para las aseguradoras.
        ficha["fila"] = {**ficha["fila"], "nombre": "CAPITAL SALUD EPS", "_propias": {"CAPITAL"}}
        cr = correo_de_respuesta(["CAPITAL SALUD EPS"], ["890903790"])
        assert cr is not None and cr["origen"] == "FICHA"

    def test_con_duda_de_cual_entidad_es_no_se_le_escribe_a_nadie(self):
        """El NIT de CAPITAL SALUD con otro nombre: la ficha queda «por confirmar»."""
        assert correo_de_respuesta(["OTRA EPS DEL CARIBE S.A.S."], [CAPITAL_NIT]) is None

    def test_ninguna_direccion_es_inventada(self):
        """Cada entidad de la ficha que dice «por correo» sale con el correo, salvo las
        de arriba; y cada dirección está escrita en su ficha."""
        armadas = []
        for fila in R._ficha():
            if "CORREO" not in fila["medio"]:
                continue
            cr = correo_de_respuesta([fila["nombre"]], [fila["nit"]] if fila["nit"] else [])
            if cr is None or cr["origen"] != "FICHA":
                continue
            armadas.append(fila["nombre"])
            escritas = {
                m.lower().rstrip(".")
                for m in _RE_CORREO.findall(fila["correo"] + "\n" + fila["direccion"])
            }
            assert cr["para"] and set(cr["para"]) <= escritas, fila["nombre"]
        # Eran 8 hasta el 30-11; SANITAS (PN-92) y ASMET (PN-98, 09-12) pasaron a la
        # plantilla.
        assert len(armadas) >= 6, armadas
        assert not any("SANITAS" in n or "ASMET" in n for n in armadas), armadas
        assert not any("CAJACOPI" in n or "FILEZILLA" in n.upper() for n in armadas), armadas

    def test_la_ventana_lo_trae_con_el_origen(self, db):
        g = _de_la_ficha(db)
        cr = correo_de_la_glosa(g, db)
        assert cr["origen"] == "FICHA" and cr["para"] == FICHA


# ═══════════════════════════════════════════════════════════════════════
#  2 · Solo a las direcciones marcadas
# ═══════════════════════════════════════════════════════════════════════


class TestAQuienes:
    CR = {"entidad": CAPITAL, "para": FICHA}

    def test_sin_eleccion_van_todas(self):
        assert er.a_quienes(self.CR, None) == FICHA

    def test_solo_las_marcadas_y_en_el_orden_de_la_ficha(self):
        assert er.a_quienes(self.CR, [FICHA[1].upper()]) == [FICHA[1]]
        assert er.a_quienes(self.CR, list(reversed(FICHA))) == FICHA

    def test_una_que_no_es_de_la_ficha_no_pasa(self):
        with pytest.raises(er.NoSeEnvia) as e:
            er.a_quienes(self.CR, [FICHA[0], "alguien@otro.com"])
        assert e.value.motivo == "DIRECCION_AJENA" and "alguien@otro.com" in e.value.mensaje

    def test_sin_ninguna_marcada_no_pasa(self):
        with pytest.raises(er.NoSeEnvia) as e:
            er.a_quienes(self.CR, [])
        assert e.value.motivo == "SIN_DESTINATARIOS"


# ═══════════════════════════════════════════════════════════════════════
#  3 · El envío, por la ruta de la ventana y por la del paquete
# ═══════════════════════════════════════════════════════════════════════


class TestElEnvio:
    def test_sin_confirmar_las_direcciones_no_sale(self, client, db, correo):
        g = _de_la_ficha(db)
        r = _enviar(client, g.id)
        assert r.status_code == 409 and r.json()["detail"]["motivo"] == "DIRECCIONES_POR_CONFIRMAR"
        assert correo.recibidos == []
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA"

    def test_ni_confirmadas_por_el_gestor_salen_hasta_que_cartera_las_revise(
        self, client, db, correo
    ):
        """P-264 (G-73, 09-12-2026). Yesid: «Cartera revisa las ocho direcciones antes del
        primer envío real. No se manda nada "como está".» Antes, con la casilla del gestor
        («confirmo_direcciones») el correo salía y la glosa quedaba radicada."""
        g = _de_la_ficha(db)
        r = _enviar(client, g.id, para=[FICHA[1]], confirmo_direcciones=True)
        assert r.status_code == 409, r.text
        detalle = r.json()["detail"]
        assert detalle["motivo"] == "DIRECCIONES_POR_CONFIRMAR"
        assert "Cartera todavía no las ha revisado" in detalle["mensaje"]
        assert (
            "P-264" in detalle["mensaje"] and "La prueba al buzón sí se puede" in detalle["mensaje"]
        )
        assert correo.recibidos == []
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA" and not g.numero_radicado

    def test_la_prueba_no_pide_confirmar_y_nombra_solo_las_marcadas(self, client, db, correo):
        g = _de_la_ficha(db)
        r = _enviar(client, g.id, prueba=True, para=[FICHA[0]])
        assert r.status_code == 200, r.text
        assert [x["para"] for x in correo.recibidos] == [[USUARIO]]
        _, texto, _, _ = _partes(correo.recibidos[0]["datos"])
        assert FICHA[0] in texto and FICHA[1] not in texto

    def test_una_direccion_ajena_no_sale(self, client, db, correo):
        g = _de_la_ficha(db)
        r = _enviar(client, g.id, para=["alguien@otro.com"], confirmo_direcciones=True)
        assert r.status_code == 409 and r.json()["detail"]["motivo"] == "DIRECCION_AJENA"
        assert correo.recibidos == []

    def test_famisanar_no_pide_confirmar(self, client, db, correo):
        g = _nueva_glosa(db)
        assert _enviar(client, g.id).status_code == 200
        assert len(correo.recibidos) == 1

    def test_el_paquete_tampoco_sale_con_las_de_la_ficha(self, client, db, correo):
        """P-264: el paquete de «Radicar respuestas por entidad» tampoco sale con las
        direcciones de la ficha, ni con la casilla del gestor; la prueba sí, y solo nombra
        las marcadas."""
        a = _de_la_ficha(db, factura="HUS0000999911")
        b = _de_la_ficha(db, factura="HUS0000999912")
        cuerpo = {"glosa_ids": [a.id, b.id], "consecutivo": GI}
        r = client.post("/radicacion/entidades/enviar-correo", json=cuerpo)
        assert r.status_code == 409 and r.json()["detail"]["motivo"] == "DIRECCIONES_POR_CONFIRMAR"
        r = client.post(
            "/radicacion/entidades/enviar-correo",
            json={**cuerpo, "para": [FICHA[0]], "confirmo_direcciones": True},
        )
        assert r.status_code == 409 and r.json()["detail"]["motivo"] == "DIRECCIONES_POR_CONFIRMAR"
        assert correo.recibidos == []
        r = client.post(
            "/radicacion/entidades/enviar-correo",
            json={**cuerpo, "prueba": True, "para": [FICHA[0]]},
        )
        assert r.status_code == 200, r.text
        assert [x["para"] for x in correo.recibidos] == [[USUARIO]]
        _, texto, _, _ = _partes(correo.recibidos[0]["datos"])
        assert FICHA[0] in texto and FICHA[1] not in texto


# ═══════════════════════════════════════════════════════════════════════
#  4 · La ventana dice el canal de cada entidad
# ═══════════════════════════════════════════════════════════════════════


class TestElCanalEnLaVentana:
    def _canal(self, db, **kw):
        g = _nueva_glosa(db, **kw)
        canal = canal_para_la_ventana(db, g, correo_de_la_glosa(g, db))
        CanalDeLaVentanaOut(**canal)  # el modelo de la ficha lo acepta tal cual
        return canal

    def test_proteger_se_contesta_en_genesis_con_su_robot(self, db):
        """09-12-2026 (P-263, G-73): «Se construye, como el de Horus». La ventana ya no
        dice «falta conectarlo»: trae el robot de GENESIS, y la dirección sigue siendo
        la del portal (P-252), no la de la ficha."""
        c = self._canal(
            db, eps="PROTEGER EPS", tercero_nombre="PROTEGER EPS", tercero_nit="901543211"
        )
        assert c["modo"] == "ROBOT" and c["portal"] == "GENESIS"
        assert c["direccion"] == "https://genesis.protegereps.com"
        assert c["robot"]["bot_id"] == "genesis-radicar"
        assert c["robot"]["nombre"] == "GENESIS (PROTEGER)"
        assert "ABRIR_CHROME_GENESIS" in c["robot"]["persona"]
        assert c["texto"] == ""

    def test_la_de_proteger_cuyo_nombre_no_lo_dice_va_a_mano(self, db):
        """La ficha la halla por el NIT y se contesta en GENESIS, pero el robot toma las
        glosas por el nombre de la entidad («PROTEGER»): la ventana dice por qué no."""
        c = self._canal(
            db,
            eps="CAJACOPI EPS S.A.S.",
            tercero_nombre="CAJACOPI EPS S.A.S.",
            tercero_nit="901543211",
        )
        assert c["modo"] == "PORTAL" and c["portal"] == "GENESIS" and c["robot"] is None
        assert "no dice PROTEGER" in c["texto"] and "CAJACOPI EPS S.A.S." in c["texto"]
        assert "falta conectarlo" not in c["texto"]

    def test_salud_total_dice_que_va_por_ftp(self, db):
        c = self._canal(
            db, eps="SALUD TOTAL EPS", tercero_nombre="SALUD TOTAL", tercero_nit="800130907"
        )
        assert c["modo"] == "CORREO" and "FTP" in c["texto"]

    def test_un_portal_sin_robot(self, db):
        c = self._canal(
            db,
            eps="SEGUROS DEL ESTADO S.A.",
            tercero_nombre="SEGUROS DEL ESTADO S.A.",
            tercero_nit=None,
        )
        assert c["modo"] == "PORTAL" and "todavía no tiene su robot" in c["texto"]

    def test_la_que_radica_una_persona(self, db):
        c = self._canal(
            db, eps="NUEVA EPS", tercero_nombre="NUEVA EPS S.A.", tercero_nit="900156264"
        )
        assert c["modo"] == "PERSONA" and "captcha" in c["texto"]

    def test_coosalud_su_robot_cierra_lo_del_paquete(self, db):
        c = self._canal(
            db, eps="COOSALUD EPS", tercero_nombre="COOSALUD EPS S.A.", tercero_nit=None
        )
        assert c["modo"] == "ROBOT" and c["robot"] is None and "en paquete" in c["texto"]

    def test_por_correo_con_el_correo_armado_no_dice_mas(self, db):
        c = self._canal(
            db, eps="SANITAS EPS", tercero_nombre="EPS SANITAS S.A.S.", tercero_nit="800251440-6"
        )
        assert c["modo"] == "CORREO" and c["texto"] == ""

    def test_la_que_la_ficha_no_conoce(self, db):
        c = self._canal(
            db, eps="ENTIDAD INVENTADA DE PRUEBA SAS", tercero_nombre=None, tercero_nit=None
        )
        assert c["modo"] == "SIN_DEFINIR" and "no dice por dónde" in c["texto"]
