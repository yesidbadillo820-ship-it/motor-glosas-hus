"""El silencio que seguía vivo y lo que se perdía en el Formato DGH (batería 9c39ebc3, 13-10-2026).

Salieron de los informes de la primera tanda de arreglos de la batería del 13-10
(`BATERIA_IA_20261013_b2.xlsx`).

1. EL SILENCIO POSITIVO EN EL ESTILO DEL GESTOR. Decisiones de Yesid: el 05-10, la
   frase del silencio es «DE NO HACERLO, SE ACUDIRÁ A LA CONCILIACIÓN Y, DE SER
   NECESARIO, A LA SUPERINTENDENCIA NACIONAL DE SALUD»; el 09-10, la nota del
   silencio positivo se borra. La regla 8.undecies del prompt lo prohíbe.
   Pero la memoria del gestor (`memoria_gestor.py`), cuando el auditor había
   refinado dos veces un escrito hablando del silencio administrativo, positivo o
   favorable, le mandaba a la IA «Menciona el silencio favorable al prestador
   (Art. 57 Ley 1438/2011)». Y lo hacía aunque el auditor hubiera pedido QUITAR el
   silencio: el patrón no mira si la orden es poner o quitar. Esa pista entra al
   prompt como un ejemplo más (/glosas/generar-lote y /glosas/{id}/reanalizar).
   Lo que se espera: la pista lleva la frase aprobada y no pide el silencio
   favorable.

   Los otros textos que se revisaron NO llegan a ningún escrito, y por eso no se
   tocaron: la cláusula transversal de `clausulas_anti_rebatimiento.py` («EL
   SILENCIO DE LA ENTIDAD… GENERANDO EL LEVANTAMIENTO TÁCITO») no la llama nadie;
   el grafo de normas solo lo lee la herramienta de consulta con el uso de
   herramientas apagado; la sentencia del Consejo de Estado del corpus no está en
   las normas que se le ofrecen a ningún código. Una prueba de control vigila que
   la cláusula transversal siga sin llegar.

2. EL FORMATO DGH PERDÍA LAS DEMÁS CAUSALES. El botón «📥 Formato DGH» del
   Historial arma el Excel que se carga a DGH (`exportar_dgh`, una fila por
   concepto). La columna OBSERVACION cortaba el dictamen en la primera «RELACIÓN
   DE SOPORTES APORTADOS» o en la nota «Generado con asistencia de IA», y en un
   dictamen de varios códigos las secciones de las demás causales van DESPUÉS de
   las dos. Con el N24 de la batería (SO0101 $200.000 + SO0801 $50.000, glosa
   inventada): la fila del SO0801 llevaba el escrito del SO0101 y el del SO0801 no
   llegaba a DGH por ningún lado. Ninguna parte del motor llena el dictamen por
   concepto, así que todas las filas toman el de la glosa. Además, sin expediente,
   llegaba a DGH el aviso para el auditor «RELACIÓN DE SOPORTES — POR VERIFICAR…
   Antes de radicarlo, anexe la relación real de lo aportado».
   Lo que se espera: se quita solo la tabla de soportes y el pie, hasta donde
   empieza la sección de otro código, y los recuadros que son para el auditor
   salen como en el PDF y el Excel radicables (`quitar_cuadros_de_trabajo`).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.exportar_dgh import generar_filas_dgh, limpiar_dictamen_para_dgh
from app.services.memoria_gestor import _clasificar_mensaje, _hint_de_etiqueta, patron_gestor

RAIZ = Path(__file__).resolve().parents[2]

FRASE_APROBADA = "se acudirá a la conciliación y, de ser necesario, a la superintendencia"
GESTOR = "gestor.prueba@prueba.local"

GLOSA_N13 = (
    "SO0101 - Ausencia o inconsistencia en la epicrisis que soporta la estancia u observación "
    "de urgencias - SE GLOSA POR NO CUMPLIR EL ANEXO TECNICO 5 DE LA RESOLUCION 3047 DE 2008: "
    "NO SE APORTA HOJA DE ATENCION DE URGENCIAS - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 286.000"
)
GLOSA_N24 = (
    "SO0101 - NO SE EVIDENCIA EPICRISIS DE LA ESTANCIA - CUPS 129A02 - INTERNACION GENERAL - "
    "Valor objetado: $ 200.000. SO0801 - NO SE ADJUNTA LECTURA DE LA RADIOGRAFIA DE TORAX - "
    "CUPS 871121 - RADIOGRAFIA DE TORAX - Valor objetado: $ 50.000"
)
ESCRITO_SO0101 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0101 POR CONCEPTO DE EPICRISIS DE LA ESTANCIA. LA ENTIDAD "
    "NO PRECISA QUÉ DOCUMENTO NI QUÉ FOLIO ECHA DE MENOS; EL HOSPITAL OFRECE EL DOCUMENTO QUE "
    "LA ENTIDAD ECHA DE MENOS Y LE EXIGE PRECISAR CUÁL FALTA. SE SOLICITA EL LEVANTAMIENTO DE "
    "LA GLOSA."
)
ESCRITO_SO0801 = (
    "ESE HUS NO ACEPTA LA GLOSA SO0801 POR CONCEPTO DE LECTURA DE LA RADIOGRAFÍA DE TÓRAX. "
    "LA ENTIDAD NO PRECISA QUÉ DOCUMENTO ECHA DE MENOS; EL HOSPITAL OFRECE EL DOCUMENTO Y LE "
    "EXIGE PRECISAR CUÁL FALTA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)
# Lo que identifica la tabla de soportes en el texto: el nombre del archivo.
ARCHIVO_DEL_EXPEDIENTE = "EPICRISIS_HUS9924001000.pdf"


# ═════════════════════════════════════════════════════════════════════════
# 1. El silencio en la memoria del gestor
# ═════════════════════════════════════════════════════════════════════════
def _sesion_con_refinamientos(mensajes: list[str]):
    """Base en memoria con una glosa y los refinamientos del gestor."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base
    from app.models.db import DictamenVersionRecord, GlosaRecord

    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng)
    db = sessionmaker(bind=eng)()
    g = GlosaRecord(eps="NUEVA EPS", factura="HUS0000999905", codigo_glosa="SO0101")
    db.add(g)
    db.commit()
    ahora = datetime.now(timezone.utc)
    for i, m in enumerate(mensajes):
        db.add(
            DictamenVersionRecord(
                glosa_id=g.id,
                dictamen_html="<div>ESE HUS NO ACEPTA LA GLOSA SO0101.</div>",
                accion="REFINAR",
                mensaje_refinar=m,
                autor_email=GESTOR,
                creado_en=ahora - timedelta(days=i + 1),
            )
        )
    db.commit()
    return db


def _pista(mensajes: list[str]) -> str:
    db = _sesion_con_refinamientos(mensajes)
    try:
        return patron_gestor(db, autor_email=GESTOR, codigo_glosa="SO0101", eps="NUEVA EPS")[
            "hint_para_prompt"
        ]
    finally:
        db.close()


def _empuja_el_silencio(texto: str) -> bool:
    t = texto.lower()
    return (
        "silencio favorable" in t
        or "a favor del prestador" in t
        or "levantamiento tácito" in t
        or "menciona el silencio" in t
    )


class TestElEstiloDelGestorNoPideElSilencioFavorable:
    def test_quien_pidio_el_silencio_recibe_la_frase_aprobada(self):
        pista = _pista(["agrega lo del silencio administrativo positivo"] * 2)
        assert pista, "el gestor refinó dos veces: tiene que haber pista"
        assert not _empuja_el_silencio(pista), pista
        assert FRASE_APROBADA in pista.lower(), pista

    def test_quien_pidio_quitarlo_no_recibe_la_orden_de_ponerlo(self):
        """El patrón no distingue poner de quitar: la pista no puede ordenar ponerlo."""
        pista = _pista(["quita el silencio positivo, eso no va"] * 2)
        assert not _empuja_el_silencio(pista), pista

    def test_la_pista_no_nombra_el_art_57(self):
        """El art. 57 solo se cita si el plazo es el argumento (regla 8.quaterdecies)."""
        for etiqueta in _clasificar_mensaje("silencio favorable"):
            assert "Art. 57" not in _hint_de_etiqueta(etiqueta)

    @pytest.mark.asyncio
    async def test_el_prompt_de_la_ia_no_recibe_el_silencio_favorable(self, monkeypatch, banco_hus):
        """De punta a punta: la pista entra al prompt del sistema como un ejemplo."""
        from tests.test_services.test_la_arl_sin_el_regimen_de_salud import _prompts_del_motor

        pista = _pista(["incluye el silencio favorable, por favor"] * 2)
        sistema, _user = await _prompts_del_motor(
            monkeypatch, banco_hus, "NUEVA EPS", GLOSA_N13, hint_gestor=pista
        )
        assert "ESTILO DEL GESTOR" in sistema
        assert "silencio favorable al prestador" not in sistema.lower()
        assert FRASE_APROBADA in sistema.lower()


class TestLoQueNoCambia:
    def test_los_demas_estilos_siguen_igual(self):
        assert _hint_de_etiqueta("T-760") == (
            "Cita Sentencia T-760/2008 cuando aplique al PBS y obligaciones EPS."
        )
        assert _hint_de_etiqueta("SuperSalud") == (
            "Menciona escalamiento a SuperSalud (Art. 126 Ley 1438/2011)."
        )
        assert _hint_de_etiqueta("conciliación") == (
            "Menciona la mesa de conciliación (Art. 23 Decreto 4747/2007)."
        )

    def test_sin_hablar_del_silencio_no_hay_pista_del_silencio(self):
        pista = _pista(["baja el tono, hazlo más conciliador"] * 2)
        assert "silencio" not in pista.lower()
        assert "superintendencia" not in pista.lower()

    def test_la_clausula_transversal_del_silencio_no_llega_a_ningun_codigo(self):
        """La cláusula del levantamiento tácito existe en el módulo pero nadie la
        ofrece. Si alguien la conecta, choca con las decisiones del 05-10 y del
        09-10: esta prueba lo avisa."""
        from app.services.clausulas_anti_rebatimiento import clausulas_para_codigo

        for prefijo in ("TA", "SO", "AU", "CO", "CL", "PE", "FA", "IN", "ME", "DE"):
            for texto in ("", "URGENCIAS", "PROGRAMADO", "SOLICITUD DE AUTORIZACIÓN"):
                for c in clausulas_para_codigo(prefijo + "0101", 10, texto_glosa=texto):
                    assert "LEVANTAMIENTO TÁCITO" not in c, (prefijo, texto)
        usos = [
            str(p.relative_to(RAIZ))
            for p in (RAIZ / "app").rglob("*.py")
            if p.name != "clausulas_anti_rebatimiento.py"
            and re.search(
                r"clausulas_transversales|CLAUSULAS_TRANSVERSALES", p.read_text(encoding="utf-8")
            )
        ]
        assert usos == [], usos


# ═════════════════════════════════════════════════════════════════════════
# 2. El Formato DGH con varias causales
# ═════════════════════════════════════════════════════════════════════════
class _ConExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return [{"tipo": "epicrisis", "nombre_archivo": ARCHIVO_DEL_EXPEDIENTE}]

    def stats(self):
        return {}


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


def _principal(monkeypatch, con_expediente: bool) -> str:
    """El dictamen del código principal, armado por el motor."""
    import app.services.soportes_autodiscovery_service as sas
    from app.services.glosa_service import GlosaService

    monkeypatch.setattr(
        sas, "get_indexer", lambda: _ConExpediente() if con_expediente else _SinExpediente()
    )
    svc = GlosaService.__new__(GlosaService)
    return svc._generar_dictamen_html(
        "SO0101",
        "$ 200.000",
        "RE9901",
        "GLOSA NO ACEPTADA",
        ESCRITO_SO0101,
        "FAMISANAR EPS",
        "SO",
        numero_factura="HUS9924001000",
    )


def _multicodigo(principal: str) -> str:
    """Como lo junta `analizar`: encabezado + principal + secciones + nota."""
    from app.services import multi_codigo as mc

    return (
        mc.construir_encabezado_html(["SO0101", "SO0801", "TA0201"])
        + principal
        + mc._wrap_seccion_html("SO0801", ESCRITO_SO0801, mc._nota_revision_qg_html(55))
        + mc.construir_nota_fallidos_html(["TA0201"])
    )


_GLOSA = SimpleNamespace(modelo_ia="stub")
_AVISOS_INTERNOS = (
    "REVISAR ESTE BLOQUE",
    "escalado por Quality Gate",
    "no pudieron procesarse",
    "POR VERIFICAR",
    "Antes de radicarlo",
    "Generado con asistencia de IA",
)


class TestLaSegundaCausalLlegaADGH:
    @pytest.mark.parametrize("con_expediente", [True, False])
    def test_la_seccion_del_so0801_no_se_pierde(self, monkeypatch, con_expediente):
        texto = limpiar_dictamen_para_dgh(
            _multicodigo(_principal(monkeypatch, con_expediente)), _GLOSA
        )
        assert "ESE HUS NO ACEPTA LA GLOSA SO0101" in texto
        assert "ESE HUS NO ACEPTA LA GLOSA SO0801" in texto, texto[-400:]
        assert texto.index("GLOSA SO0101") < texto.index("GLOSA SO0801")

    @pytest.mark.parametrize("con_expediente", [True, False])
    def test_la_tabla_de_soportes_y_los_avisos_no_llegan(self, monkeypatch, con_expediente):
        principal = _principal(monkeypatch, con_expediente)
        if con_expediente:
            assert "RELACIÓN DE SOPORTES APORTADOS" in principal  # la tabla de verdad
        texto = limpiar_dictamen_para_dgh(_multicodigo(principal), _GLOSA)
        assert ARCHIVO_DEL_EXPEDIENTE not in texto
        assert "RELACIÓN DE SOPORTES" not in texto
        for aviso in _AVISOS_INTERNOS:
            assert aviso.lower() not in texto.lower(), aviso

    @pytest.mark.asyncio
    async def test_n24_de_punta_a_punta(self, monkeypatch, banco_hus):
        """El N24 por el motor (IA falsa) y por el exportador, con sus dos conceptos."""
        import app.database as database
        import app.services.dictamen_directo as dd
        import app.services.glosa_service as gs
        import app.services.soportes_autodiscovery_service as sas
        from app.models.db import ConceptoGlosaRecord, GlosaRecord
        from app.models.schemas import GlosaInput

        for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
            monkeypatch.delenv(v, raising=False)
        monkeypatch.setattr(database, "SessionLocal", banco_hus)
        monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
        monkeypatch.setattr(sas, "get_indexer", lambda: _ConExpediente())
        monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
        escritos = {"SO0101": ESCRITO_SO0101, "SO0801": ESCRITO_SO0801}
        llamadas: list[str] = []

        async def fake_ia(self, system, user, eps="", codigo="", **k):
            c = codigo if codigo in escritos else "SO0101"
            if codigo not in escritos and "SECCIÓN ADICIONAL" in user.upper():
                c = "SO0801"
            llamadas.append(c)
            return (
                "<paciente>N/A</paciente><accion>DEFENDER_TOTAL</accion>"
                f"<argumento>{escritos[c]}</argumento>",
                "stub",
            )

        monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
        r = await gs.GlosaService(groq_api_key=None).analizar(
            GlosaInput(
                eps="FAMISANAR EPS",
                etapa="INICIAL",
                tabla_excel=GLOSA_N24,
                valor_aceptado="0",
                numero_factura="HUS9924001000",
            ),
            contratos_db={},
        )
        assert "SO0801" in llamadas, "el motor no generó la sección del SO0801"
        assert "RESPUESTA AL CÓDIGO SO0801" in r.dictamen
        assert "RELACIÓN DE SOPORTES APORTADOS" in r.dictamen

        db = banco_hus()
        try:
            g = GlosaRecord(
                eps="FAMISANAR EPS",
                factura="HUS9924001000",
                codigo_glosa="SO0101",
                valor_objetado=250_000,
                estado="RESPONDIDA",
                dictamen=r.dictamen,
                modelo_ia=r.modelo_ia,
            )
            db.add(g)
            db.commit()
            for cod, cups, valor in (("SO0101", "129A02", 200_000), ("SO0801", "871121", 50_000)):
                db.add(
                    ConceptoGlosaRecord(
                        glosa_id=g.id,
                        factura=g.factura,
                        codigo_glosa=cod,
                        cups_codigo=cups,
                        valor_objetado=valor,
                    )
                )
            db.commit()
            filas = {
                f["ListadoConceptos.ConceptoObjecion.Codigo"]: f["OBSERVACION"]
                for f in generar_filas_dgh(db, [g])
            }
        finally:
            db.close()
        assert set(filas) == {"SO0101", "SO0801"}
        assert "NO ACEPTA LA GLOSA SO0801" in filas["SO0801"], filas["SO0801"][-400:]
        for obs in filas.values():
            assert ARCHIVO_DEL_EXPEDIENTE not in obs
            assert "Generado con asistencia de IA" not in obs


class TestUnaSolaCausalSaleComoAntes:
    def test_con_la_tabla(self, monkeypatch):
        texto = limpiar_dictamen_para_dgh(_principal(monkeypatch, True), _GLOSA)
        assert texto.startswith("ESE HUS NO ACEPTA LA GLOSA SO0101")
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in texto
        assert ARCHIVO_DEL_EXPEDIENTE not in texto
        assert "Generado con asistencia" not in texto
        assert "SO0801" not in texto

    def test_el_texto_suelto_de_siempre(self):
        """El caso de la prueba de la Ronda 39: se corta en la relación y en el pie."""
        texto = limpiar_dictamen_para_dgh(
            "ARGUMENTACIÓN JURÍDICA ESE HUS NO ACEPTA LA GLOSA. "
            "RELACIÓN DE SOPORTES APORTADOS # Documento Marco legal 1 Historia clínica "
            "Nota: Generado con asistencia de IA. Verificar antes de radicar ante la EPS.",
            _GLOSA,
        )
        assert texto == "ESE HUS NO ACEPTA LA GLOSA."
