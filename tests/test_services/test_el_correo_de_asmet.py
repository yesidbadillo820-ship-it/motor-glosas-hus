"""El correo de ASMET SALUD es el del 05-10-2026, a sus cuatro direcciones (PN-98).

Yesid, 09-12-2026, con el pantallazo del correo que salió el 05-10-2026
(GI-19-5557-2026), en el que se le mandó a ASMET SALUD la respuesta a una glosa inicial:
«estos son los correos que tengo revisar si son los mismo que tiene la plataforma».

No eran los mismos. El correo fue a cuatro direcciones:
- notificacionglosasydevoluciones@asmetsalud.com;
- enfermero20@caresolutions.com.co;
- popayan@asmetsalud.com;
- bogota@asmetsalud.com.

El motor armaba el de ASMET con la ficha de Cartera, y salía con las dos primeras, «por
confirmar» y con casillas. Las otras dos están en la ficha partidas con espacios
(«POPAYAN@ASM ETSALU D.COM», «BOGOTA@ASM ETSALU D.COM»), y el motor no adivina una
dirección partida: no las tomaba.

Desde ese día, ASMET está en la plantilla (`app/data/correo_de_respuesta_de_glosas.json`),
como FAMISANAR, SANITAS y SALUD MIA:
1. las cuatro direcciones, sin casillas, porque un correo enviado las confirmó;
2. el asunto y el texto del correo del 05-10, con el GI del gestor. Del texto se quitó
   «objetada en el mes de SEPTIEMBRE/2026», porque el mes cambia con cada glosa;
3. el PDF de cada factura, con el número de la factura por nombre, como antes.

Se prueba contra el servidor de correo falso de `tests/correo_falso.py`: nada sale del
equipo. Las glosas son inventadas.
"""

from __future__ import annotations

import re

from app.services import envio_de_la_respuesta as er
from app.services.bandeja_glosas import correo_de_la_glosa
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

ASMET = "ASMET SALUD EPS S.A.S"
NIT = "900935126"
PARA = [
    "notificacionglosasydevoluciones@asmetsalud.com",
    "enfermero20@caresolutions.com.co",
    "popayan@asmetsalud.com",
    "bogota@asmetsalud.com",
]


def _de_asmet(db, **kw):
    datos = dict(eps="ASMET SALUD EPS", tercero_nombre=ASMET, tercero_nit=NIT)
    datos.update(kw)
    return _nueva_glosa(db, **datos)


class TestLaPlantilla:
    def test_las_cuatro_direcciones_del_correo_del_05_10_sin_casillas(self):
        cr = correo_de_respuesta([ASMET], [NIT])
        assert cr["origen"] == "PLANTILLA" and cr["por_confirmar"] is False
        assert cr["para"] == PARA
        assert cr["entidad"] == "ASMET SALUD"
        assert "GI-19-5557-2026" in cr["fuente"] and "PN-98" in cr["fuente"]

    def test_por_el_nombre_o_por_el_nit(self):
        """Como lo trae DGH («… - SUBSIDIADO»), solo con el nombre, o solo con el NIT."""
        for nombres, nits in (
            (["ASMET SALUD EPS S.A.S - SUBSIDIADO"], []),
            (["ASMET SALUD"], []),
            (["SIN NOMBRE"], ["900935126-1"]),
        ):
            cr = correo_de_respuesta(nombres, nits)
            assert cr is not None and cr["para"] == PARA, (nombres, nits)

    def test_el_asunto_y_el_texto_del_correo_del_05_10(self):
        cr = correo_de_respuesta([ASMET], [NIT])
        assert er.con_los_datos(cr["asunto"], GI, "", 0, 0) == (
            f"NOTIFICACION RESPUESTA GLOSA INICIAL {GI} ASMET SALUD EPS SAS"
        )
        texto = er.con_los_datos(cr["texto"], GI, "HUS0000999901", 166600, 0)
        assert texto.startswith("Buen dia,\n\nSeñores\nASMET SALUD EPS S.A.S\nCiudad\n\n")
        assert "se emite trámite de respuesta a GLOSA INICIAL" in texto
        assert f"bajo el consecutivo:\n\n{GI}\n" in texto
        assert texto.endswith("Cordialmente")

    def test_el_mes_del_correo_del_05_10_no_queda_escrito(self):
        """«objetada en el mes de SEPTIEMBRE/2026» era el mes de esa glosa: escrito tal
        cual, saldría en la respuesta de una glosa de cualquier otro mes."""
        cr = correo_de_respuesta([ASMET], [NIT])
        assert "SEPTIEMBRE" not in cr["texto"] and "objetada en el mes" not in cr["texto"]

    def test_solo_usa_los_datos_del_molde_de_la_pantalla(self):
        cr = correo_de_respuesta([ASMET], [NIT])
        usados = set(re.findall(r"\{(\w+)\}", cr["asunto"] + cr["texto"]))
        assert usados <= {"gi", "facturas", "glosado", "aceptado"}, usados

    def test_la_ventana_lo_trae_sin_casillas(self, db):
        cr = correo_de_la_glosa(_de_asmet(db), db)
        assert cr["origen"] == "PLANTILLA" and cr["para"] == PARA


class TestElEnvio:
    def test_sale_a_las_cuatro_sin_pedir_que_se_confirmen(self, client, db, correo):
        g = _de_asmet(db)
        r = _enviar(client, g.id)
        assert r.status_code == 200, r.text
        assert [x["para"] for x in correo.recibidos] == [PARA]
        m, texto, nombre, _ = _partes(correo.recibidos[0]["datos"])
        assert m["Subject"] == f"NOTIFICACION RESPUESTA GLOSA INICIAL {GI} ASMET SALUD EPS SAS"
        # El correo viaja con los renglones de SMTP (\r\n).
        texto = texto.replace("\r\n", "\n")
        assert "Señores\nASMET SALUD EPS S.A.S\nCiudad" in texto and nombre == f"{g.factura}.pdf"
        db.refresh(g)
        assert g.workflow_state == "RADICADA_EN_EPS" and g.numero_radicado == GI

    def test_la_prueba_va_al_buzon_y_nombra_las_cuatro(self, client, db, correo):
        g = _de_asmet(db)
        r = _enviar(client, g.id, prueba=True)
        assert r.status_code == 200, r.text
        assert [x["para"] for x in correo.recibidos] == [[USUARIO]]
        _, texto, _, _ = _partes(correo.recibidos[0]["datos"])
        assert all(d in texto for d in PARA)
        db.refresh(g)
        assert g.workflow_state == "RESPONDIDA"

    def test_el_paquete_de_varias_facturas_va_en_un_solo_correo(self, client, db, correo):
        a = _de_asmet(db, factura="HUS0000999921")
        b = _de_asmet(db, factura="HUS0000999922")
        r = client.post(
            "/radicacion/entidades/enviar-correo",
            json={"glosa_ids": [a.id, b.id], "consecutivo": GI},
        )
        assert r.status_code == 200, r.text
        assert [x["para"] for x in correo.recibidos] == [PARA]
