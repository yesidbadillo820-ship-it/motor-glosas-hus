"""«Salud Total» después de la prueba y error.

13-11-2026 (PN-37). Lo que salió al probar la pantalla, y aquí se vigila que no
vuelva:

- **el archivo de respuesta salía con 14 columnas en vez de 12** cuando la
  respuesta era de extemporaneidad: el texto traía «20 DÍAS EPS FORMULAR | 15
  DÍAS IPS RESPONDER | 10 DÍAS EPS DECIDIR», y la barra «|» es la que separa
  las columnas del archivo;
- con «Analizar con IA», «Vista previa» pasaba cada glosa por la IA y
  «Descargar respuesta» las volvía a pasar todas: el doble de tiempo y de cupo,
  y lo descargado podía no ser lo que se vio;
- si la fecha de recepción que se ponía era posterior a la de la glosa, la
  pantalla decía «ingrese la fecha», y la persona ya la había puesto;
- el texto de extemporaneidad no cabe en las 500 letras que admite Salud Total y
  se recorta sin avisar (cómo acortarlo lo decide Yesid: P-209).

Los datos son inventados.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models.db import UsuarioRecord
from app.services import salud_total_service as servicio

RADICADO = "990000000000001"

CABECERA = (
    "FechaRad_|NumeroRad_|PrefijoFac_|NumeroFac_|Numreg|NumeroDocAfl_|NombreComplAfl|Nap|"
    "NombreServicio|ValorTotalServ|CantidadFac|ValorUnitario|ValorGlosaFinal|"
    "ValorGlosaTotalxServ|DescripcionMotivo|Observaciones|CodMotvGlosaGeneral|"
    "MotvGlosaGeneral|CodMotvGlosaEspc|MotvGlosaEspc|DescripcionDevolucion|"
    "CausalDevolucion|MotivoDevolucion|ValorBrutoFactura|"
)


def _fila(numreg: int, servicio_: str, glosa: int, cod: str, nombre: str, esp: str) -> str:
    # La glosa es del 10 de julio de 2026: el archivo trae mes/día/año.
    return (
        f"07/10/2026 2:07:00 AM|{RADICADO}|CE|900201|{numreg}|00000000|PACIENTE FICTICIO|0|"
        f"{servicio_}|{glosa}.00|1|{glosa}.00|{glosa}.00|{glosa}|"
        f"Motivo de la glosa||{cod}|{nombre}|{esp}|Detalle||||1589100.00|"
    )


NOTIFICACION = (
    "\r\n".join(
        [
            CABECERA,
            _fila(700000001, "RADIOGRAFIA DE TORAX", 93340, "TA", "Tarifas", "TA23"),
            _fila(700000002, "CONSULTA DE URGENCIAS", 68000, "SO", "Soportes", "SO21"),
            _fila(700000003, "HEMOGRAMA IV", 21000, "FA", "Facturacion", "FA27"),
        ]
    )
    + "\r\n"
)

ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS = "2026-05-04"
ANTES_DE_LA_GLOSA_Y_EN_TERMINOS = "2026-07-01"
DESPUES_DE_LA_GLOSA = "2026-09-01"


def _archivo(texto: str = NOTIFICACION, nombre: str = "NotificacionGLS.txt"):
    return {"file": (nombre, texto.encode("latin-1"), "text/plain")}


@pytest.fixture(autouse=True)
def _sin_analisis_guardados():
    from app.api.routers import salud_total

    salud_total._analisis_ia.clear()
    yield
    salud_total._analisis_ia.clear()


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture
def entrar(db_session):
    from app.api.deps import get_usuario_actual
    from app.main import app

    def _como(rol: str, correo: str | None = None) -> TestClient:
        quien = UsuarioRecord(
            id=7, email=correo or f"{rol.lower()}@ejemplo.test", nombre=rol, rol=rol, activo=1
        )
        app.dependency_overrides[get_db] = lambda: iter([db_session]).__next__()
        app.dependency_overrides[get_usuario_actual] = lambda: quien
        return TestClient(app)

    yield _como
    app.dependency_overrides.clear()


def _descargar(cliente, tipo: str = "extemporanea", fecha: str | None = None, archivo=None):
    datos = {"tipo_respuesta": tipo}
    if fecha:
        datos["fecha_recepcion"] = fecha
    return cliente.post("/api/salud-total/procesar", files=archivo or _archivo(), data=datos)


def _vista_previa(cliente, tipo: str = "extemporanea", fecha: str | None = None):
    datos = {"tipo_respuesta": tipo}
    if fecha:
        datos["fecha_recepcion"] = fecha
    r = cliente.post("/api/salud-total/preview", files=_archivo(), data=datos)
    assert r.status_code == 200, r.text
    return r.json()


# ─── El archivo que se carga en el portal ──────────────────────────────────


@pytest.mark.parametrize(
    "tipo, fecha",
    [
        ("extemporanea", ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS),
        ("extemporanea", ANTES_DE_LA_GLOSA_Y_EN_TERMINOS),
        ("extemporanea", None),
        ("ratificada", None),
    ],
)
def test_cada_renglon_del_archivo_tiene_las_doce_columnas(entrar, tipo, fecha):
    """Con extemporaneidad cada renglón salía con 14: la observación llegaba
    cortada en «(20 DÍAS EPS FORMULAR» y sobraban dos columnas."""
    r = _descargar(entrar("AUDITOR"), tipo, fecha)
    assert r.status_code == 200, r.text
    renglones = r.content.decode("cp1252").split("\n")
    assert len(renglones) == 4
    assert [len(x.split("|")) for x in renglones] == [12, 12, 12, 12]
    assert r.headers["X-Filas"] == "3"


def test_la_extemporaneidad_sale_completa_y_con_la_peticion(entrar):
    """13-11-2026 (P-209, Yesid: «Corto y sin esa frase»): el texto corto cabe
    entero, con la petición de levantar la glosa, y ya no dice «marco
    contractual vigente» (con Salud Total no hay contrato)."""
    r = _descargar(entrar("AUDITOR"), "extemporanea", ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS)
    for renglon in r.content.decode("cp1252").split("\n")[1:]:
        celdas = renglon.split("|")
        assert celdas[9] == "RE9502"
        observacion = celdas[11]
        assert "HAN TRANSCURRIDO 50 DÍAS HÁBILES" in observacion
        # La petición llega entera. «Se exige» sale como «se solicita
        # respetuosamente» por la regla de tono que ya tiene el motor.
        assert observacion.endswith(
            "SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA TOTALIDAD DE LAS "
            "GLOSAS. CARTERA@HUS.GOV.CO."
        )
        for quitado in ("MARCO CONTRACTUAL", "CRITERIO INSTITUCIONAL", "20 DÍAS EPS FORMULAR"):
            assert quitado not in observacion
        assert len(observacion) <= servicio.OBS_MAX_CARACTERES


def test_ningun_texto_fijo_lleva_el_separador_del_archivo():
    textos = {
        "OBS_EXTEMPORANEA": servicio.OBS_EXTEMPORANEA,
        "OBS_RATIFICADA": servicio.OBS_RATIFICADA,
        **{f"OBS_TA_POR_TIPO[{k}]": v for k, v in servicio.OBS_TA_POR_TIPO.items()},
        **{f"MOTIVOS[{k}]": v for k, v in servicio.MOTIVOS_SALUD_TOTAL.items()},
        **{f"CONCEPTOS[{k}]": v for k, v in servicio.CONCEPTOS.items()},
    }
    con_barra = [nombre for nombre, texto in textos.items() if "|" in texto]
    assert not con_barra, f"llevan la barra que separa las columnas: {con_barra}"


def test_una_barra_que_escriba_la_ia_tampoco_parte_el_renglon():
    """Lo escriba una plantilla o la IA: la barra sale como «/»."""
    txt = servicio.generar_txt_respuesta(
        [
            {
                "NumeroRad": RADICADO,
                "PrefijoFac": "CE",
                "NumeroFac": "900201",
                "NUMREG": 700000001,
                "NombreServicio": "CONSULTA | CONTROL",
                "ValorGlosaTotalxServ": 68000,
                "CodMotvGlosaGeneral": "SO",
                "CodMotvGlosaEspc": "SO21",
                "ValorAceptadoIPS": 0,
                "Codigo_Respuesta_a_glosas": "RE9901",
                "ConceptoRespuesta": "Concepto",
                "Observacion_IPS": "Primero | segundo\ncon salto | y otra barra.",
            }
        ]
    )
    encabezado, renglon = txt.split("\n")
    celdas = renglon.split("|")
    assert len(encabezado.split("|")) == len(celdas) == 12
    assert celdas[4] == "CONSULTA / CONTROL"
    assert celdas[3] == "700000001"
    assert celdas[11] == "Primero / segundo con salto / y otra barra."


def test_un_registro_en_cero_no_se_queda_vacio():
    """El número no se pierde al limpiar la casilla."""
    txt = servicio.generar_txt_respuesta([{"NumeroRad": 0, "NUMREG": 0, "Observacion_IPS": None}])
    celdas = txt.split("\n")[1].split("|")
    assert celdas[0] == "0" and celdas[3] == "0" and celdas[11] == ""


def test_sin_respuestas_no_hay_archivo():
    assert servicio.generar_txt_respuesta([]) == ""


# ─── El plazo, explicado ───────────────────────────────────────────────────


def test_sin_fecha_no_se_alega_y_se_dice(entrar):
    d = _vista_previa(entrar("AUDITOR"))
    assert d["sin_fecha_recepcion"] is True
    assert d["fecha_recepcion_posterior"] is False
    assert d["fecha_de_la_glosa"] == "10/07/2026"
    assert {g["Codigo_Respuesta_a_glosas"] for g in d["glosas"]} <= {"RE9602", "RE9901"}


def test_con_una_fecha_posterior_a_la_glosa_se_dice_que_no_sirve(entrar):
    """Decía «ingrese la fecha», y la persona ya la había puesto."""
    d = _vista_previa(entrar("AUDITOR"), fecha=DESPUES_DE_LA_GLOSA)
    assert d["sin_fecha_recepcion"] is True
    assert d["fecha_recepcion_posterior"] is True
    assert d["fecha_de_la_glosa"] == "10/07/2026"
    assert "RE9502" not in {g["Codigo_Respuesta_a_glosas"] for g in d["glosas"]}


def test_fuera_de_terminos_alega_extemporaneidad(entrar):
    d = _vista_previa(entrar("AUDITOR"), fecha=ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS)
    assert d["sin_fecha_recepcion"] is False and d["fecha_recepcion_posterior"] is False
    assert {g["Codigo_Respuesta_a_glosas"] for g in d["glosas"]} == {"RE9502"}
    assert d["total_registros"] == 3
    assert d["total_glosado"] == 93340 + 68000 + 21000
    assert d["total_rechazado"] == d["total_glosado"] and d["total_aceptado"] == 0


def test_en_terminos_responde_de_fondo_sin_avisar_nada(entrar):
    d = _vista_previa(entrar("AUDITOR"), fecha=ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)
    assert d["sin_fecha_recepcion"] is False and d["fecha_recepcion_posterior"] is False
    assert "RE9502" not in {g["Codigo_Respuesta_a_glosas"] for g in d["glosas"]}


def test_una_fecha_mal_escrita_cuenta_como_sin_fecha(entrar):
    d = _vista_previa(entrar("AUDITOR"), fecha="13 de noviembre")
    assert d["sin_fecha_recepcion"] is True and d["fecha_recepcion_posterior"] is False


# ─── El recorte a 500 letras, avisado ──────────────────────────────────────


def test_la_extemporaneidad_ya_no_se_recorta(entrar):
    """13-11-2026 (P-209): el texto corto cabe aun con 9.999 días."""
    largo = servicio.OBS_EXTEMPORANEA.replace("{DIAS}", "9999")
    assert len(largo) <= servicio.OBS_MAX_CARACTERES
    d = _vista_previa(entrar("AUDITOR"), fecha=ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS)
    assert d["observaciones_recortadas"] == 0
    for g in d["glosas"]:
        assert "EL LEVANTAMIENTO DE LA TOTALIDAD DE LAS GLOSAS" in g["Observacion_IPS"]


def test_si_un_texto_no_cabe_la_vista_previa_dice_a_cuantas_se_les_recorto(entrar, monkeypatch):
    """El aviso sigue vivo para cualquier texto que no quepa."""
    monkeypatch.setattr(servicio, "OBS_EXTEMPORANEA", "TEXTO LARGO. " * 50 + "{DIAS}")
    d = _vista_previa(entrar("AUDITOR"), fecha=ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS)
    assert d["observaciones_recortadas"] == 3
    for g in d["glosas"]:
        assert len(g["Observacion_IPS"]) <= servicio.OBS_MAX_CARACTERES


def test_cuando_todo_cabe_no_avisa_recortes(entrar):
    d = _vista_previa(entrar("AUDITOR"), "ratificada")
    assert d["observaciones_recortadas"] == 0


# ─── La IA no se paga dos veces ────────────────────────────────────────────


@pytest.fixture
def ia_de_mentira(monkeypatch):
    """Cuenta cuántas veces se le pide analizar. No llama a ninguna IA."""
    from app.services import salud_total_ia

    llamadas = []

    async def _analizar(glosas, fecha_recepcion=None, **_):
        llamadas.append(fecha_recepcion)
        vez = len(llamadas)
        respuestas = [
            {
                "NumeroRad": g.get("NumeroRad", RADICADO),
                "PrefijoFac": "CE",
                "NumeroFac": "900201",
                "NUMREG": g.get("NUMREG") or g.get("Numreg") or n,
                "NombreServicio": "SERVICIO",
                "ValorGlosaTotalxServ": 1000,
                "CodMotvGlosaGeneral": "TA",
                "CodMotvGlosaEspc": "TA23",
                "ValorAceptadoIPS": 0,
                "Codigo_Respuesta_a_glosas": "RE9602",
                "ConceptoRespuesta": "Concepto",
                "Observacion_IPS": f"Respuesta de la IA, análisis número {vez}.",
                "AnalizadaPorIA": True,
            }
            for n, g in enumerate(glosas)
        ]
        return respuestas, {
            "total": len(glosas),
            "analizadas_con_ia": len(glosas),
            "por_plantilla": 0,
        }

    monkeypatch.setattr(salud_total_ia, "analizar_notificacion", _analizar)
    return llamadas


def _analizar(cliente, fecha: str | None = None, archivo=None):
    datos = {"fecha_recepcion": fecha} if fecha else {}
    r = cliente.post("/api/salud-total/analizar-ia", files=archivo or _archivo(), data=datos)
    assert r.status_code == 200, r.text
    return r.json()


def test_descargar_baja_lo_mismo_que_se_vio_sin_volver_a_la_ia(entrar, ia_de_mentira):
    """«Vista previa» y «Descargar» pasaban todo por la IA, cada una."""
    c = entrar("AUDITOR")
    visto = _analizar(c, ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)
    assert len(ia_de_mentira) == 1
    assert visto["se_guarda_minutos"] == 30
    assert visto["total_glosado"] == 3000

    r = _descargar(c, "ia", ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)
    assert r.status_code == 200
    assert len(ia_de_mentira) == 1, "no se volvió a analizar"
    assert r.headers["X-Analisis-De-La-Vista-Previa"] == "si"
    texto = r.content.decode("cp1252")
    assert texto.count("análisis número 1.") == 3 and "número 2" not in texto

    # Y otra descarga de lo mismo, igual.
    _descargar(c, "ia", ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)
    assert len(ia_de_mentira) == 1


def test_con_otra_fecha_otro_archivo_u_otra_persona_si_se_analiza(entrar, ia_de_mentira):
    c = entrar("AUDITOR")
    _analizar(c, ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)

    r = _descargar(c, "ia", ANTES_DE_LA_GLOSA_Y_FUERA_DE_TERMINOS)
    assert len(ia_de_mentira) == 2 and r.headers["X-Analisis-De-La-Vista-Previa"] == "no"

    otro = _archivo(NOTIFICACION.replace("HEMOGRAMA IV", "HEMOGRAMA III"))
    _descargar(c, "ia", ANTES_DE_LA_GLOSA_Y_EN_TERMINOS, archivo=otro)
    assert len(ia_de_mentira) == 3

    _descargar(entrar("AUDITOR", "otra@ejemplo.test"), "ia", ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)
    assert len(ia_de_mentira) == 4, "lo analizado es de quien lo analizó"


def test_la_vista_previa_siempre_analiza_de_nuevo(entrar, ia_de_mentira):
    """«Vista previa» es pedirle a la IA: si se repite, se analiza otra vez y
    eso es lo que queda para descargar."""
    c = entrar("AUDITOR")
    _analizar(c)
    _analizar(c)
    assert len(ia_de_mentira) == 2
    texto = _descargar(c, "ia").content.decode("cp1252")
    assert len(ia_de_mentira) == 2
    assert "análisis número 2." in texto and "número 1." not in texto


def test_lo_guardado_vence(entrar, ia_de_mentira, monkeypatch):
    from app.api.routers import salud_total

    reloj = {"ahora": 1000.0}
    monkeypatch.setattr(salud_total.time, "monotonic", lambda: reloj["ahora"])
    c = entrar("AUDITOR")
    _analizar(c)
    reloj["ahora"] += salud_total.MINUTOS_QUE_SE_GUARDA_EL_ANALISIS * 60 - 1
    assert _descargar(c, "ia").headers["X-Analisis-De-La-Vista-Previa"] == "si"
    reloj["ahora"] += 2
    r = _descargar(c, "ia")
    assert r.headers["X-Analisis-De-La-Vista-Previa"] == "no"
    assert len(ia_de_mentira) == 2


def test_no_se_guardan_mas_de_la_cuenta(entrar, ia_de_mentira):
    from app.api.routers import salud_total

    c = entrar("AUDITOR")
    for n in range(salud_total.ANALISIS_QUE_SE_GUARDAN + 3):
        _analizar(c, archivo=_archivo(NOTIFICACION.replace("HEMOGRAMA IV", f"HEMOGRAMA {n}")))
    assert len(salud_total._analisis_ia) == salud_total.ANALISIS_QUE_SE_GUARDAN


def test_descargar_sin_vista_previa_analiza_una_vez_y_lo_dice(entrar, ia_de_mentira):
    r = _descargar(entrar("AUDITOR"), "ia")
    assert r.status_code == 200 and len(ia_de_mentira) == 1
    assert r.headers["X-Analisis-De-La-Vista-Previa"] == "no"


def test_sin_ia_no_se_guarda_nada(entrar, ia_de_mentira):
    from app.api.routers import salud_total

    _descargar(entrar("AUDITOR"), "extemporanea", ANTES_DE_LA_GLOSA_Y_EN_TERMINOS)
    assert ia_de_mentira == [] and salud_total._analisis_ia == {}


# ─── Quién puede ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("ruta", ["preview", "procesar", "analizar-ia"])
def test_quien_solo_consulta_no_arma_respuestas(entrar, ia_de_mentira, ruta):
    """Por eso «Salud Total» ya no le sale en el menú a consulta."""
    r = entrar("VIEWER").post(f"/api/salud-total/{ruta}", files=_archivo())
    assert r.status_code == 403
    assert ia_de_mentira == []


@pytest.mark.parametrize("rol", ["AUDITOR", "COORDINADOR", "SUPER_ADMIN"])
def test_los_que_trabajan_glosas_si(entrar, rol):
    assert _descargar(entrar(rol)).status_code == 200


def test_un_archivo_que_no_es_la_notificacion_se_dice(entrar):
    r = entrar("AUDITOR").post(
        "/api/salud-total/preview",
        files=_archivo("esto no es una notificación\nni tiene columnas\n"),
        data={"tipo_respuesta": "extemporanea"},
    )
    assert r.status_code == 400
    assert "No se pudo procesar ninguna línea del archivo" in r.json()["detail"]
