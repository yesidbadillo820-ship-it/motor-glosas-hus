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
   ✓ VALIDADO: la regla ④ mira que la razón esté, no dónde. Ahora el motor lo
   AVISA. No lo reescribe ni pide reintento: la revisión del 29-09 mostró que
   un reintento con un solo encabezado pero sin la razón clínica ganaba.
2. **La fila 10 de la tabla de soportes salió distinta de la 11 y la 12.** La
   red de la norma derogada tomó la «Res. 3047/2008» de la tabla por una cita
   sin fecha, le pegó su aclaración y avisó en «Revisado» de un arreglo que el
   escrito no necesitaba. Ahora la red revisa solo el escrito —lo que se radica
   en DGH va sin la tabla— y nunca escribe entre comillas; y la tabla nombra a
   la Res. 2335/2023, para que el revisor de citas no la marque.

Lo que no arregla un control, y queda para el auditor: el escrito dice que la
epicrisis «confirma estado vivo y egreso el mismo día» —el mismo hecho que
alega la entidad— y concluye que la estancia era pertinente.

Los textos son los de la pantalla, sin el nombre de la paciente.
"""

from __future__ import annotations

import json
import re
import types
from datetime import datetime
from pathlib import Path

import pytest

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


async def _motor(monkeypatch, respuesta: str, glosa: str = GLOSA, seccion: str | None = None):
    """El motor completo con la plantilla del banco HUS y sin la IA.

    `seccion` es lo que contesta el Quality Gate en la sección de otro código,
    cuando la glosa trae dos.
    """
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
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
        llamadas.append(user)
        return f"<paciente>N/A</paciente><argumento>{respuesta}</argumento>", "stub"

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake)
    if seccion is not None:

        async def fake_qg(**k):
            return types.SimpleNamespace(
                estado="APROBADO", dictamen_final=seccion, score_final=95, modelo_final="stub"
            )

        monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps="DISPENSARIO MEDICO",
        etapa="RESPUESTA A GLOSA",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura="HUS0000548749",
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, llamadas


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _avisa_dos_encabezados(resultado) -> bool:
    return any(
        c.startswith("OJO: el escrito tiene dos encabezados") for c in resultado.correcciones or []
    )


# ── 1. Los dos encabezados ────────────────────────────────────────────
class TestElContadorDeEncabezados:
    def test_el_escrito_de_la_gl4680_tiene_dos(self):
        from app.services.validador_dictamen import contar_encabezados_de_la_casa

        assert contar_encabezados_de_la_casa(ESCRITO) == 2

    def test_el_escrito_bien_armado_tiene_uno(self):
        from app.services.validador_dictamen import contar_encabezados_de_la_casa

        assert contar_encabezados_de_la_casa(ESCRITO_BIEN_ARMADO) == 1

    @pytest.mark.parametrize(
        "texto",
        [
            # El cierre que repite la fórmula dentro de una oración.
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X. LA ESTANCIA ERA NECESARIA. POR LO "
            "ANTERIOR, LA ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE X Y PIDE SU LEVANTAMIENTO.",
            # Lo mismo con negrilla: el formato no parte la oración.
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X. POR LO ANTERIOR, <b>LA ESE HUS NO "
            "ACEPTA LA GLOSA POR CONCEPTO DE X</b> Y PIDE SU LEVANTAMIENTO.",
            # Una conclusión con dos puntos.
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X. EN CONSECUENCIA: LA ESE HUS NO ACEPTA "
            "LA GLOSA POR CONCEPTO DE X.",
            # Una enumeración de objeciones dentro del mismo escrito.
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X, ASÍ: PRIMERO: ESE HUS NO ACEPTA LA "
            "GLOSA POR CONCEPTO DE A; SEGUNDO: ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE B.",
            # Una sigla con puntos no cierra la oración.
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X, APLICADA POR LA E.P.S. ESE HUS NO "
            "ACEPTA LA GLOSA POR SER EXTEMPORÁNEA.",
        ],
    )
    def test_lo_que_no_es_un_segundo_encabezado(self, texto):
        from app.services.validador_dictamen import contar_encabezados_de_la_casa

        assert contar_encabezados_de_la_casa(texto) == 1

    @pytest.mark.parametrize(
        "texto",
        [
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X, DADO QUE A\n"
            "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE X, PORQUE B",
            "ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE X, DADO QUE A<br/>"
            "ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE X, PORQUE B",
            # La forma de los papeles c18 y c21: sin «POR CONCEPTO DE».
            "ESE HUS NO ACEPTA LA GLOSA TA0801 INTERPUESTA POR FAMISANAR POR VALOR DE $ 13.500, "
            "TODA VEZ QUE A. ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE TARIFAS, DADO QUE B.",
        ],
    )
    def test_lo_que_si_es_un_segundo_encabezado(self, texto):
        from app.services.validador_dictamen import contar_encabezados_de_la_casa

        assert contar_encabezados_de_la_casa(texto) == 2

    def test_los_textos_reales_grabados_tienen_uno_o_ninguno(self):
        """Ningún papel real del juego dorado tiene dos: el aviso no sale de más."""
        from app.services.validador_dictamen import contar_encabezados_de_la_casa

        casos = json.loads(
            (RAIZ / "tests" / "golden" / "casos_glosas.json").read_text(encoding="utf-8")
        )
        papeles = casos["papeles_reales"]
        assert papeles
        for p in papeles:
            assert contar_encabezados_de_la_casa(p["texto"]) <= 1, p["id"]

    def test_no_se_atasca_con_etiquetas_sin_cerrar(self):
        import time

        from app.services.validador_dictamen import contar_encabezados_de_la_casa

        inicio = time.perf_counter()
        contar_encabezados_de_la_casa("<" * 50_000)
        assert time.perf_counter() - inicio < 0.5


class TestElAvisoDeLosDosEncabezados:
    def test_no_pide_reintento(self):
        """La revisión del 29-09: un reintento podía botar la razón clínica.

        La cuenta del reintento no vuelve a mirar la regla ④. Con este defecto
        pidiendo reintento, un segundo escrito con un solo encabezado pero sin la
        razón clínica ganaba. Se deja como aviso.
        """
        from app.services.validador_dictamen import detectar_defectos_criticos

        defectos = detectar_defectos_criticos(
            f"<argumento>{ESCRITO}</argumento>", codigo_glosa="CL0801"
        )
        assert not [d for d in defectos if "encabezado" in d["regla"]]

    @pytest.mark.asyncio
    async def test_el_motor_lo_dice_y_no_toca_el_escrito(self, monkeypatch):
        resultado, llamadas = await _motor(monkeypatch, ESCRITO)
        # 14-10-2026 (batería b5dd0fd1, SM-03): fijaba que no hubiera ningún
        # segundo intento. En este arnés el motor no lee el texto de los soportes
        # (el índice solo da los nombres), y desde ese día «SEGÚN LA HISTORIA
        # CLÍNICA… SE REGISTRA TRIAJE III» cuenta como decir qué dice un documento
        # no leído (MG-02), que pide su propio segundo intento. Lo que esta prueba
        # cuida es que los dos encabezados no lo pidan.
        pedidos = [ll.split("TU RESPUESTA ANTERIOR TUVO DEFECTOS")[-1] for ll in llamadas[1:]]
        assert not any("ENCABEZADO" in p.upper() for p in pedidos), "no hay reintento por esto"
        assert _avisa_dos_encabezados(resultado), resultado.correcciones
        # La razón clínica sigue en el escrito: el auditor decide cómo unirlo.
        assert "EGRESO EL MISMO DÍA" in _texto(resultado.dictamen)

    @pytest.mark.asyncio
    async def test_con_el_escrito_bien_armado_no_avisa(self, monkeypatch):
        resultado, _ = await _motor(monkeypatch, ESCRITO_BIEN_ARMADO)
        assert not _avisa_dos_encabezados(resultado), resultado.correcciones

    @pytest.mark.asyncio
    async def test_un_dictamen_de_dos_codigos_no_es_un_escrito_con_dos(self, monkeypatch):
        """Cada sección de otro código trae su propio encabezado, y está bien."""
        glosa = (
            GLOSA + " TA0201 - Diferencia en valores pactados - CUPS 890602 - Valor objetado: "
            "$ 12.000 - NO CORRESPONDE A LA TARIFA PACTADA."
        )
        seccion = (
            "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS, DADO QUE EL VALOR "
            "FACTURADO CORRESPONDE A LA TARIFA PACTADA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        )
        resultado, _ = await _motor(monkeypatch, ESCRITO_BIEN_ARMADO, glosa=glosa, seccion=seccion)
        texto = _texto(resultado.dictamen)
        assert "LA GLOSA TA0201 POR CONCEPTO DE TARIFAS" in texto, "no salió la segunda sección"
        assert len(re.findall(r"ESE HUS NO ACEPTA", texto)) == 2
        assert not _avisa_dos_encabezados(resultado), resultado.correcciones


# ── 2. La tabla de soportes y la norma derogada ───────────────────────
_FILAS_DE_LA_3047 = ("resultados_msps", "otros_procedimientos", "pde", "pdx")


def _marco(clave: str) -> str:
    from app.services.glosa_service import GlosaService

    return GlosaService._MARCO_LEGAL_SOPORTE[clave][1]  # noqa: SLF001


def _con_tabla(escrito: str, *claves: str) -> str:
    filas = "".join(f"<tr><td>{i}</td><td>{_marco(c)}</td></tr>" for i, c in enumerate(claves, 1))
    return (
        f"<div>{escrito}</div>"
        '<div><div style="font-weight:bold;">📎 RELACIÓN DE SOPORTES APORTADOS</div>'
        f"<table><tbody>{filas}</tbody></table></div>"
    )


_CLAUSULA_FAMISANAR = (
    "“LA FACTURACIÓN, PAGO, GLOSAS Y DEVOLUCIONES SE REALIZARÁN DE CONFORMIDAD CON LO "
    "ESTABLECIDO EN LAS LEYES VIGENTES, EN ESPECIAL LA LEY 1438 DE 2011, EL DECRETO 441 DE "
    "2022, LA RESOLUCIÓN 3047 DE 2008 ADICIONADA Y MODIFICADA POR LA RESOLUCIÓN 4331 DE 2012, "
    "LA RESOLUCIÓN 2275 DE 2023 Y LA RESOLUCIÓN 2284 DE 2023 DEL MINISTERIO DE SALUD Y "
    "PROTECCIÓN SOCIAL”"
)
_CITA_PELADA = "CONFORME AL ANEXO TÉCNICO 5 DE LA RESOLUCIÓN 3047 DE 2008, LOS SOPORTES BASTAN."


class TestLaTablaDeSoportes:
    def test_las_cuatro_filas_dicen_quien_derogo_la_3047(self):
        for clave in _FILAS_DE_LA_3047:
            marco = _marco(clave)
            assert "Res. 3047/2008" in marco, clave
            assert "01-04-2026" in marco, clave
            assert "2335/2023" in marco, f"{clave}: no dice quién la derogó"
            assert "2284/2023" in marco, clave

    def test_la_red_no_toca_la_tabla(self):
        from app.services.glosa_service import _completar_norma_derogada

        dictamen = _con_tabla(ESCRITO_BIEN_ARMADO, "otros_procedimientos", "pde", "pdx")
        assert _completar_norma_derogada(dictamen) == dictamen

    def test_ni_con_el_texto_viejo_de_la_tabla(self):
        """Con la fila sin la 2335, la red le pegaba su aclaración a la fila 10."""
        from app.services.glosa_service import _completar_norma_derogada

        vieja = "Res. 2284/2023 Anexo 1 (sust. Res. 1885/2024); Res. 3047/2008 Anexo 5 si el servicio es anterior al 01-04-2026"
        dictamen = (
            f"<div>{ESCRITO_BIEN_ARMADO}</div><div>📎 RELACIÓN DE SOPORTES APORTADOS</div>"
            f"<table><tr><td>{vieja}</td></tr></table>"
        )
        assert _completar_norma_derogada(dictamen) == dictamen

    def test_el_revisor_de_citas_no_marca_la_tabla(self):
        from app.services.citation_verifier import verificar_citas

        for clave in _FILAS_DE_LA_3047:
            tipos = [i["tipo"] for i in verificar_citas(_marco(clave)).get("issues") or []]
            assert "NORMA_DEROGADA" not in tipos, clave

    def test_el_escrito_que_la_cita_sin_fecha_sigue_llevando_su_aclaracion(self):
        """Lo que dijo la tabla no cuenta para el escrito (hallazgo de la revisión)."""
        from app.services.glosa_service import _completar_norma_derogada

        salida = _completar_norma_derogada(_con_tabla(_CITA_PELADA, "pde", "pdx"))
        escrito, tabla = salida.split("📎", 1)
        assert "RESOLUCIÓN 2335 DE 2023" in escrito
        assert "VIGENTE PARA SERVICIOS ANTERIORES" not in tabla.upper()

    def test_lo_que_se_radica_en_dgh_lleva_la_aclaracion(self):
        """El texto de DGH va sin la tabla: la aclaración tiene que estar en el escrito."""
        from app.services.exportar_dgh import limpiar_dictamen_para_dgh
        from app.services.glosa_service import _completar_norma_derogada

        dictamen = _completar_norma_derogada(
            "<h4>ARGUMENTACIÓN JURÍDICA</h4><div>" + _CITA_PELADA + "</div>"
            '<div style="x"><div>📎 RELACIÓN DE SOPORTES APORTADOS</div>'
            f"<table><tr><td>{_marco('pde')}</td></tr></table></div>"
        )
        radicado = limpiar_dictamen_para_dgh(dictamen, types.SimpleNamespace(modelo_ia="stub"))
        assert "RESOLUCIÓN 3047 DE 2008" in radicado
        assert "1 DE ABRIL DE 2026" in radicado.upper()

    @pytest.mark.parametrize("con_tabla", [True, False])
    def test_la_red_no_escribe_dentro_de_una_cita_textual(self, con_tabla):
        """El caso real de la 549506 (CO0701, FAMISANAR).

        El escrito cita entre comillas la cláusula del contrato, que nombra la
        Res. 3047 de 2008 y la 2275 de 2023. La red le metió su aclaración de la
        3047 DENTRO de las comillas: el escrito le atribuía al contrato una frase
        que el contrato no dice.
        """
        from app.services.glosa_service import _completar_norma_derogada

        escrito = f"ESE HUS NO ACEPTA GLOSA POR CONCEPTO DE COBERTURA. {_CLAUSULA_FAMISANAR}"
        dictamen = _con_tabla(escrito, "pde", "rips") if con_tabla else escrito
        assert _CLAUSULA_FAMISANAR in _completar_norma_derogada(dictamen)

    def test_aclara_la_cita_de_afuera_aunque_la_de_adentro_vaya_primero(self):
        from app.services.glosa_service import _completar_norma_derogada

        escrito = f"SEGÚN EL CONTRATO, {_CLAUSULA_FAMISANAR}. ADEMÁS, {_CITA_PELADA}"
        salida = _completar_norma_derogada(escrito)
        assert _CLAUSULA_FAMISANAR in salida
        assert "RESOLUCIÓN 3047 DE 2008 (VIGENTE PARA SERVICIOS ANTERIORES" in salida

    def test_las_comillas_de_los_atributos_html_no_cuentan(self):
        from app.services.glosa_service import _completar_norma_derogada

        salida = _completar_norma_derogada(f'<div style="color:#000">{_CITA_PELADA}</div>')
        assert "RESOLUCIÓN 2335 DE 2023" in salida

    def test_la_2275_del_escrito_lleva_su_fecha_aunque_la_tabla_nombre_la_948(self):
        """Antes la 948 de la tabla la callaba, y la tabla no llega a DGH."""
        from app.services.glosa_service import _completar_norma_derogada

        escrito = "LOS RIPS SE RADICARON CONFORME A LA RESOLUCIÓN 2275 DE 2023."
        salida = _completar_norma_derogada(_con_tabla(escrito, "rips", "factura_electronica"))
        assert "DESDE ESA FECHA RIGE LA RESOLUCIÓN 948 DE 2026" in salida.split("📎", 1)[0]

    @pytest.mark.asyncio
    async def test_el_motor_no_avisa_de_un_arreglo_que_no_hizo(self, monkeypatch):
        resultado, _ = await _motor(monkeypatch, ESCRITO_BIEN_ARMADO)
        assert not any("Le puse a una norma derogada" in c for c in resultado.correcciones or []), (
            resultado.correcciones
        )
        texto = _texto(resultado.dictamen)
        assert "vigente para servicios anteriores" not in texto.lower()
        # Las tres filas de la 3047 salen iguales.
        assert texto.count(_marco("otros_procedimientos")) == 3
        tipos = [i["tipo"] for i in (resultado.verificacion_citas or {}).get("issues") or []]
        assert "NORMA_DEROGADA" not in tipos
