"""GL-4680, 29-09-2026: el CL0801 de la estancia (HUS0000548749, Dispensario).

La entidad objetó la INTERNACION PEDIATRICA COMPLEJIDAD ALTA HABITACION
MULTIPLE (130A02H, $426.481): la menor ingresó por urgencias a esperar el
reporte de unos paraclínicos y, según la entidad, eso no ameritaba observación
ni hospitalización. Es la factura que vence el 02-10.

Dos fallas del motor salieron en esa pantalla:

1. **El escrito tenía dos encabezados.** La plantilla de pertinencia del banco
   HUS pide la razón clínica en un párrafo «FRENTE A LA GLOSA …» justo antes
   del cierre. La IA la puso arriba, con su propio «ESE HUS NO ACEPTA LA GLOSA
   CL0801 POR CONCEPTO DE…», y debajo copió la plantilla con el suyo. Salió con
   ✓ VALIDADO: la regla ④ mira que la razón esté, no dónde.
2. **La fila 10 de la tabla de soportes salió distinta de la 11 y la 12.** La
   red de la norma derogada tomó la «Res. 3047/2008» de la tabla por una cita
   sin fecha, le pegó su aclaración y avisó en «Revisado» de un arreglo que el
   escrito no necesitaba. La tabla ya decía «si el servicio es anterior al
   01-04-2026»; no decía quién la derogó, que es lo que la red y el revisor de
   citas buscan.

Lo que no arregla un control, y queda para el auditor: el escrito dice que la
epicrisis «confirma estado vivo y egreso el mismo día» —el mismo hecho que
alega la entidad— y concluye que la estancia era pertinente.

Los textos son los de la pantalla, sin el nombre de la paciente.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from app.services.validador_dictamen import (
    contar_encabezados_de_la_casa,
    detectar_defectos_criticos,
)

RAIZ = Path(__file__).resolve().parents[2]

GLOSA = (
    "CL0801 - Los cargos por apoyo diagnóstico que vienen relacionados en los soportes de "
    "cobro no son pertinentes - CUPS 130A02H - INTERNACION PEDIATRICA COMPLEJIDAD ALTA "
    "HABITACION MULTIPLE - Valor objetado: $ 426.481 - NO SE RECONOICE ESTANCIA MENOR "
    "CON INGESO A URGENCIAS CON ESPERA DE REPORTE DE PARALCINICOS NOI AMERITA INGRESO A "
    "OBSERVACION Y HGOSPITALIZACION PACIENTE EN ESPERA DE PARACLINICOS"
)

RAZON = (
    "SEGÚN LA HISTORIA CLÍNICA (HEV_900006037_HUS548749.PDF) PÁG 1, FECHA DE INGRESO "
    "07/08/2026, SE REGISTRA TRIAJE III Y CAMA DE URGENCIAS, Y LA EPICRISIS "
    "(EPI_900006037_HUS548749.PDF) PÁG 1 CONFIRMA ESTADO VIVO Y EGRESO EL MISMO DÍA, "
    "DOCUMENTANDO LA NECESIDAD DE OBSERVACIÓN Y GESTIÓN DE PARACLÍNICOS, POR LO QUE EL "
    "INGRESO Y ESTANCIA RESULTAN CLÍNICAMENTE JUSTIFICADOS."
)


def _plantilla_de_pertinencia() -> str:
    """La plantilla del banco HUS que el motor le dio a la IA (pertinencia clínica)."""
    banco = json.loads((RAIZ / "data" / "plantillas_hus_base.json").read_text(encoding="utf-8"))
    (plantilla,) = [
        p["argumento"]
        for p in banco["plantillas"]
        if p["argumento"].startswith(
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA"
        )
    ]
    return plantilla


_CIERRE = "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."

# Lo que escribió la IA en la GL-4680: la razón clínica arriba, con su propio
# encabezado, y la plantilla debajo con el suyo.
ESCRITO = (
    "ESE HUS NO ACEPTA LA GLOSA CL0801 POR CONCEPTO DE PRESUNTA NO PERTINENCIA CLÍNICA DEL "
    "SERVICIO PRESTADO, VALOR OBJETADO $ 426.481, RELATIVO AL PROCEDIMIENTO FACTURADO CON "
    "CUPS 130A02H CORRESPONDIENTE A INTERNACIÓN PEDIÁTRICA DE COMPLEJIDAD ALTA HABITACIÓN "
    "MÚLTIPLE. "
    + RAZON
    + " "
    + _plantilla_de_pertinencia().replace("LA ENTIDAD PAGADORA", "DISPENSARIO MEDICO")
)

# Lo que pide la regla ④: un solo encabezado, el de la plantilla, y la razón
# clínica en su párrafo «FRENTE A LA GLOSA …» justo antes del cierre.
ESCRITO_BIEN_ARMADO = (
    _plantilla_de_pertinencia()
    .replace("LA ENTIDAD PAGADORA", "DISPENSARIO MEDICO")
    .replace(
        _CIERRE,
        "FRENTE A LA GLOSA CL0801 POR $ 426.481, " + RAZON + " " + _CIERRE,
    )
)

SOPORTES_548749 = [
    ("factura_electronica", "FEV_900006037_HUS548749.pdf"),
    ("historia_clinica", "HEV_900006037_HUS548749.pdf"),
    ("rips", "RIPS_900006037_HUS548749.json"),
    ("comprobante_recibido_cobro", "CRC_900006037_HUS548749.PDF"),
    ("xml_cufe", "XML_900006037_HUS548749.xml"),
    ("cuv", "CUV_900006037_HUS548749.json"),
    ("epicrisis", "EPI_900006037_HUS548749.pdf"),
    ("hoja_administracion_medicamentos", "HAM_900006037_HUS548749.pdf"),
    ("hoja_atencion_urgencias", "HAU_900006037_HUS548749.pdf"),
    ("otros_procedimientos", "OPF_900006037_HUS548749.pdf"),
    ("pde", "PDE_900006037_HUS548749.pdf"),
    ("pdx", "PDX_900006037_HUS548749.pdf"),
]


class _Indice:
    def lookup(self, numero_factura):
        return [{"tipo": t, "nombre_archivo": n} for t, n in SOPORTES_548749]

    def stats(self):
        return {}


async def _motor(monkeypatch, respuestas: list[str]):
    """El motor completo con la plantilla del banco HUS y sin la IA.

    La IA contesta `respuestas` en orden (la última se repite): la primera es
    la respuesta y la segunda, el reintento.
    """
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput
    from app.services.rips_fechas_atencion import FechasAtencion

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    plantilla = _plantilla_de_pertinencia()
    monkeypatch.setattr(
        fsg,
        "obtener_ejemplos_gold",
        lambda *a, **k: [{"fuente": "BANCO_HUS", "argumento": plantilla, "id": 40}],
    )
    monkeypatch.setattr(sas, "get_indexer", lambda: _Indice())
    rips = FechasAtencion(
        factura="HUS0000548749",
        fecha_ingreso=datetime(2026, 8, 7),
        tipo_atencion="HOSPITALIZACION",
        archivo="RIPS_900006037_HUS548749.json",
    )
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: rips)
    llamadas: list[str] = []

    async def fake(self, system, user, eps="", codigo="", **k):
        texto = respuestas[min(len(llamadas), len(respuestas) - 1)]
        llamadas.append(user)
        return f"<paciente>N/A</paciente><argumento>{texto}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=GLOSA,
        valor_aceptado="0",
        numero_factura="HUS0000548749",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, llamadas


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


# ── 1. Los dos encabezados ────────────────────────────────────────────
class TestLosDosEncabezados:
    def test_el_validador_los_ve(self):
        defectos = detectar_defectos_criticos(
            f"<argumento>{ESCRITO}</argumento>", codigo_glosa="CL0801"
        )
        assert "dos_encabezados" in [d["regla"] for d in defectos]

    def test_la_sugerencia_dice_donde_va_la_razon_clinica(self):
        (d,) = [
            d
            for d in detectar_defectos_criticos(
                f"<argumento>{ESCRITO}</argumento>", codigo_glosa="CL0801"
            )
            if d["regla"] == "dos_encabezados"
        ]
        assert "FRENTE A LA GLOSA" in d["sugerencia"]
        assert "antes del cierre" in d["sugerencia"]

    def test_el_escrito_bien_armado_no_es_defecto(self):
        defectos = detectar_defectos_criticos(
            f"<argumento>{ESCRITO_BIEN_ARMADO}</argumento>", codigo_glosa="CL0801"
        )
        assert "dos_encabezados" not in [d["regla"] for d in defectos]

    def test_el_cierre_que_repite_la_formula_no_cuenta(self):
        texto = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PERTINENCIA CLÍNICA. LA ESTANCIA ERA "
            "NECESARIA. POR LO ANTERIOR, LA ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE "
            "PERTINENCIA Y SOLICITA SU LEVANTAMIENTO."
        )
        assert contar_encabezados_de_la_casa(texto) == 1

    def test_cuenta_el_que_arranca_despues_de_un_salto_de_renglon(self):
        texto = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE PERTINENCIA CLÍNICA, DADO QUE X\n"
            "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE PERTINENCIA, PORQUE Y"
        )
        assert contar_encabezados_de_la_casa(texto) == 2
        assert contar_encabezados_de_la_casa(texto.replace("\n", "<br/>")) == 2

    def test_el_numero_de_la_glosa_con_punto_no_lo_esconde(self):
        texto = (
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X. ESE HUS NO ACEPTA LA GLOSA N° 12.345 "
            "POR CONCEPTO DE Y."
        )
        assert contar_encabezados_de_la_casa(texto) == 2

    def test_los_papeles_reales_grabados_tienen_uno_solo(self):
        """Ningún papel real del juego dorado tiene dos: el control no frena lo bueno."""
        casos = json.loads(
            (RAIZ / "tests" / "golden" / "casos_glosas.json").read_text(encoding="utf-8")
        )
        papeles = casos["papeles_reales"]
        assert papeles
        for p in papeles:
            assert contar_encabezados_de_la_casa(p["texto"]) <= 1, p["id"]

    @pytest.mark.asyncio
    async def test_el_motor_pide_el_reintento_y_se_queda_con_el_bueno(self, monkeypatch):
        resultado, llamadas = await _motor(monkeypatch, [ESCRITO, ESCRITO_BIEN_ARMADO])
        assert len(llamadas) == 2, "el escrito de la GL-4680 tenía que pedir el reintento"
        assert "encabezados «ESE HUS NO ACEPTA" in llamadas[1]
        texto = _texto(resultado.dictamen)
        assert len(re.findall(r"ESE HUS NO ACEPTA", texto)) == 1
        assert "FRENTE A LA GLOSA CL0801" in texto
        assert not any("dos encabezados" in c for c in resultado.correcciones or [])

    @pytest.mark.asyncio
    async def test_si_el_reintento_no_lo_arregla_lo_dice(self, monkeypatch):
        resultado, llamadas = await _motor(monkeypatch, [ESCRITO])
        assert len(llamadas) == 2
        assert any(
            c.startswith("OJO: el escrito tiene dos encabezados")
            for c in resultado.correcciones or []
        ), resultado.correcciones


# ── 2. La tabla de soportes y la norma derogada ───────────────────────
_FILAS_DE_LA_3047 = ("resultados_msps", "otros_procedimientos", "pde", "pdx")


def _marco(clave: str) -> str:
    from app.services.glosa_service import GlosaService

    return GlosaService._MARCO_LEGAL_SOPORTE[clave][1]  # noqa: SLF001


class TestLaTablaDeSoportes:
    def test_las_cuatro_filas_dicen_quien_derogo_la_3047(self):
        for clave in _FILAS_DE_LA_3047:
            marco = _marco(clave)
            assert "Res. 3047/2008" in marco, clave
            assert "01-04-2026" in marco, clave
            assert "2335/2023" in marco, f"{clave}: no dice quién la derogó"
            assert "2284/2023" in marco, clave

    def test_la_red_de_la_norma_derogada_no_toca_la_tabla(self):
        """Con el texto viejo de la tabla, la red le pegaba su aclaración a la fila 10."""
        from app.services.glosa_service import _completar_norma_derogada

        filas = "".join(
            f"<tr><td>{i}</td><td>Soporte</td><td>{_marco(c)}</td></tr>"
            for i, c in enumerate(("otros_procedimientos", "pde", "pdx"), 10)
        )
        dictamen = (
            f"<div>{ESCRITO_BIEN_ARMADO}</div>"
            "<div><div>📎 RELACIÓN DE SOPORTES APORTADOS</div><table><tbody>"
            f"{filas}</tbody></table></div>"
        )
        assert _completar_norma_derogada(dictamen) == dictamen

    def test_el_revisor_de_citas_no_marca_la_tabla(self):
        from app.services.citation_verifier import verificar_citas

        for clave in _FILAS_DE_LA_3047:
            tipos = [i["tipo"] for i in verificar_citas(_marco(clave)).get("issues") or []]
            assert "NORMA_DEROGADA" not in tipos, clave

    def test_la_red_ya_no_entra_a_la_cita_textual_del_contrato(self):
        """El caso real de la 549506 (CO0701, FAMISANAR).

        El escrito cita entre comillas la cláusula del contrato, que nombra la
        Res. 3047 de 2008. La red le metió su aclaración DENTRO de las comillas:
        el hospital le atribuía al contrato una frase que el contrato no dice.
        Con la tabla nombrando a la 2335, la red la deja como está.
        """
        from app.services.glosa_service import _completar_norma_derogada

        clausula = (
            "“LA FACTURACIÓN, PAGO, GLOSAS Y DEVOLUCIONES SE REALIZARÁN DE CONFORMIDAD CON "
            "LO ESTABLECIDO EN LAS LEYES VIGENTES, EN ESPECIAL LA LEY 1438 DE 2011, EL "
            "DECRETO 441 DE 2022, LA RESOLUCIÓN 3047 DE 2008 ADICIONADA Y MODIFICADA POR LA "
            "RESOLUCIÓN 4331 DE 2012, LA RESOLUCIÓN 2275 DE 2023 Y LA RESOLUCIÓN 2284 DE "
            "2023 DEL MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL”"
        )
        dictamen = (
            f"<div>ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE COBERTURA. {clausula}</div>"
            "<div>📎 RELACIÓN DE SOPORTES APORTADOS</div>"
            f"<table><tr><td>{_marco('pde')}</td></tr>"
            f"<tr><td>{_marco('rips')}</td></tr></table>"
        )
        assert clausula in _completar_norma_derogada(dictamen)

    def test_lo_que_se_cede_la_aclaracion_la_da_la_tabla(self):
        """La decisión, escrita para que nadie la tome por un descuido.

        Si el escrito cita la 3047 pelada y la tabla trae alguna de estas filas,
        la aclaración ya no va pegada al párrafo: la da la tabla, que nombra la
        fecha y a la 2335. Así ya funcionaba la 2275: las filas del RIPS, el
        CUV y el XML nombran a la 948. Sin la tabla, la red sigue completando
        el escrito.
        """
        from app.services.glosa_service import _completar_norma_derogada

        escrito = "CONFORME AL ANEXO TÉCNICO 5 DE LA RESOLUCIÓN 3047 DE 2008, LOS SOPORTES BASTAN."
        con_tabla = f"<div>{escrito}</div><div>📎 RELACIÓN DE SOPORTES</div>{_marco('pdx')}"
        assert _completar_norma_derogada(con_tabla) == con_tabla
        assert "RESOLUCIÓN 2335 DE 2023" in _completar_norma_derogada(escrito)

    @pytest.mark.asyncio
    async def test_el_motor_no_avisa_de_un_arreglo_que_no_hizo(self, monkeypatch):
        resultado, _ = await _motor(monkeypatch, [ESCRITO_BIEN_ARMADO])
        assert not any("Le puse a una norma derogada" in c for c in resultado.correcciones or []), (
            resultado.correcciones
        )
        texto = _texto(resultado.dictamen)
        assert "vigente para servicios anteriores" not in texto.lower()
        # Las tres filas de la 3047 salen iguales.
        assert texto.count(_marco("otros_procedimientos")) == 3
