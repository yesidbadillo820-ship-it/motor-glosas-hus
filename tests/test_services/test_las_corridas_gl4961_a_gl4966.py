"""Las corridas GL-4961 a GL-4966 del 06-10-2026 (Dispensario, Mutual Ser y COOSALUD).

Yesid pegó en «Texto de la glosa» filas copiadas del Excel de las entidades,
con las columnas separadas por tabuladores, y mandó las pantallas. Las filas de
abajo son esas, tal cual. En la de COOSALUD se acortó el relato clínico: lo que
se prueba es la estructura (los códigos y sus valores), no la historia.

1. **El valor «no se pudo leer» en cinco de las seis.** Excel copia la cifra con
   los espacios del formato de contabilidad («\\t 175.400,00 \\t»). La limpieza
   de texto basura del 02-09 juntaba «\\t » en un espacio, la cifra quedaba
   pegada al texto de las columnas vecinas, y el lector de filas de Excel ya no
   la encontraba. Los escritos salieron con «VALOR EN EL EXPEDIENTE».
"""

from __future__ import annotations

import re

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.glosa_service import GlosaService
from app.services.reglas_casos_fno import limpiar_ruido_glosa
from app.services.tarifa_lookup_service import (
    _lo_objetado_es_la_diferencia,
    evaluar_glosa_tarifa,
)

_OBS_SOAT = (
    "SE GLOSA MAYOR VALOR COBRADO  IPS SIN ACUERDO DE VOLUNTADES VIGENTE NI COTIZACIÓN "
    "PREVIA ANEXA SE RECONOCE SOAT UVB SEGUN DECRETO 1760 DE 2022. SE AJUSTA LA DIFERENCIA"
)
_TA0201 = (
    "El cargo por consulta, interconsulta o atención (visita) domiciliaria que viene "
    "relacionado o justificado en los soportes de cobro, presenta diferencias con los "
    "valores pactados o establecidos por la norma"
)
GL4961 = (
    f"TA0201\t{_TA0201}\t890351H\tCONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIALISTA "
    f"EN HEMATOLOGIA\t 175.400,00 \t{_OBS_SOAT}"
)
GL4962 = (
    f"DISPENSARIO MEDICO BUCARAMANGA \tTA0201\t{_TA0201}\t890378H\tCONSULTA DE CONTROL O "
    f"DE SEGUIMIENTO POR ESPECIALISTA EN ONCOLOGIA\t 175.400,00 \t{_OBS_SOAT}"
)
GL4963 = (
    "DISPENSARIO MEDICO BUCARAMANGA \tFA0302\tLos cargos por honorarios de anestesia que "
    "vienen relacionados o justificados en los soportes de cobro presentan diferencias con "
    "las cantidades que fueron facturadas\t306001\tNASOLARINGOSCOPIA\t 1.268.187,00 \t"
    '"PROCEDIMIENTO FACTURADO CON HONORARIOS DE AYUDANTE Y ANESTESIOLOGIA  NO SOPORTADOS '
    "EN INFORME QUIRURGICO  NO SE ENCUENTRA RECORD DE ANESTESIA  SE RECONOCEN COSTOS DE "
    "DERECHOS DE SALA Y MATERIALES PARA PROCEDIMIENTOS INCRUENTOS SALA PROCEDIMIENTO "
    "INCRUENTO 45 PORCIENTO NUM. 51. MATERIALES PROCEDIMIENTO INCRUENTO  SE OBJETA DIFERENCIA"
)
GL4964 = (
    "HUS0000533024\tDISPENSARIO MEDICO BUCARAMANGA \tSO0801\tExiste ausencia total, parcial "
    "o inconsistencia en los soportes de cobro que evidencian la práctica del apoyo "
    "diagnóstico\t898201\tESTUDIO DE COLORACION BASICA EN ESPECIMEN DE RECONOCIMIENTO\t "
    '190.964,00 \t"SE OBJETA ESTUDIO DE COLORACION BASICA EN ESPECIMEN DE RECONOCIMIENTO '
    "POR 190964  NO SOPORTADO  SIN EVIDENCIA DE SU REALIZACIÓN  NO INTERPRETADO POR MÉDICO "
    "TRATANTE  NO SE EVIDENCIA SU APORTE EN EL MANEJO DE LA PACIENTE."
)
GL4965 = (
    "ASOCIACION MUTUAL SER EMPRESA SOLIDARIA DE SALUD ESS \tTA2901\tEn la factura se "
    "adicionan cobros de recargos no pactados previamente entre las partes o establecidos "
    "por la norma\t901107\tCOLORACION GRAM Y LECTURA PARA CUALQUIER MUESTRA\t 48.177,00 \t"
    '"SE RATIFICA La tarifa facturada 56000 no coincide con la tarifa 7823.0 definida en el '
    "contrato para la tecnologia 901107 - COLORACION GRAM Y LECTURA PARA CUALQUIER MUESTRA ."
)
GL4966 = (
    "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A. \tCL0801\tLos cargos por apoyo diagnóstico "
    "que vienen relacionados en los soportes de cobro no son pertinentes\t906231\tHERPES II "
    "ANTICUERPOS IG M SEMIAUTOMATIZADO O AUTOMATIZADO\t 157.659,00 \t"
    '"TA2901 MAYOR VALOR COBRADO EN SERVICIO (906231-Herpes II ANTICUERPOS Ig M '
    "SEMIAUTOMATIZADO O AUTOMATIZADO)$40659\n"
    "SO3401 GLOSA POR SOPORTE. SE REALIZA VALIDACIÓN DE EPICRISIS IDENTIFICANDO QUE EL "
    "DOCUMENTO NO REGISTRA LAS CONDICIONES CLÍNICAS DE SALIDA. EL SOPORTE NO CONTIENE DE "
    "MANERA COMPLETA LA INFORMACIÓN DEL EGRESO HOSPITALARIO. - SO3401$157659\n"
    "CL0801 GLOSA POR CALIDAD. SE FACTURA EL SERVICIO 906231 - HERPES II ANTICUERPOS IGM "
    "SEMIAUTOMATIZADO O AUTOMATIZADO EN 1 UNIDAD TOTAL. EL EXAMEN NO MOSTRÓ UTILIDAD PARA "
    "DEFINIR EL DIAGNÓSTICO, CONFIGURÁNDOSE FALTA DE PERTINENCIA CLÍNICA. 1 UNIDAD GLOSADA "
    'DE 1 FACTURADA. - CL0801$157659"'
)


def _como_lo_lee_el_motor(texto: str) -> str:
    """Lo que hace `GlosaService.analizar` antes de leer el código y el valor."""
    return limpiar_ruido_glosa(texto.strip().upper())


# ── 1. La cifra de la fila de Excel ─────────────────────────────────────────


class TestLaCifraDeLaFilaDeExcel:
    @pytest.mark.parametrize(
        "texto,valor",
        [
            (GL4961, "$ 175.400,00"),
            (GL4962, "$ 175.400,00"),
            (GL4963, "$ 1.268.187,00"),
            (GL4964, "$ 190.964,00"),
            (GL4965, "$ 48.177,00"),
        ],
        ids=["GL-4961", "GL-4962", "GL-4963", "GL-4964", "GL-4965"],
    )
    def test_se_lee_el_valor_de_la_columna(self, texto, valor):
        servicio = GlosaService(groq_api_key=None)
        assert servicio._extraer_valor(_como_lo_lee_el_motor(texto)) == valor

    def test_la_limpieza_deja_el_tabulador_y_le_quita_los_espacios(self):
        assert limpiar_ruido_glosa("HEMATOLOGIA\t 175.400,00 \tSE GLOSA") == (
            "HEMATOLOGIA\t175.400,00\tSE GLOSA"
        )

    def test_los_espacios_dobles_se_siguen_juntando(self):
        assert limpiar_ruido_glosa("MAYOR VALOR COBRADO  IPS") == "MAYOR VALOR COBRADO IPS"


# ── 1b. Con el objetado leído, el facturado no se supone si es una diferencia ──


def _tarifa(**kw):
    datos = {
        "id": 9,
        "eps": "DISPENSARIO",
        "codigo_cups": "890378",
        "codigo_ips": None,
        "descripcion": "CONSULTA DE CONTROL O DE SEGUIMIENTO POR ESPECIALISTA EN ONCOLOGIA",
        "contrato_numero": "CONTRATO 440-DIGSA-DMBUG-2025",
        "valor_pactado": 231_556.0,
        "tipo_tarifa": "VALOR_FIJO",
        "factor_ajuste": 0.0,
        "modalidad": "TARIFA PROPIA",
        "fuente_archivo": "PROPUESTA ECONOMICA CONTRATO 440-DIGSA-DMBUG-2025.XLSX",
        "vigencia_desde": datetime(2025, 7, 31),
        "vigencia_hasta": datetime(2026, 7, 30),
        "activa": 1,
    }
    datos.update(kw)
    return SimpleNamespace(**datos)


def _db(tarifa):
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.first.return_value = tarifa
    db.query.return_value = q
    return db


class TestLoObjetadoEsLaDiferencia:
    """GL-4962: objetado $175.400, pactado $231.556, facturado sin leer.

    Suponer «facturado = $175.400» daba «facturó menos de lo pactado, la glosa es
    INJUSTIFICADA». La entidad dice que reconoció el SOAT y ajustó la diferencia:
    los $175.400 son el excedente, no la factura.
    """

    def test_la_glosa_lo_dice(self):
        assert _lo_objetado_es_la_diferencia(GL4962)
        assert _lo_objetado_es_la_diferencia("SE OBJETA DIFERENCIA")
        assert _lo_objetado_es_la_diferencia("se reconoce tarifa SOAT menos 20%")

    @pytest.mark.parametrize(
        "motivo",
        [
            # La definición de la causal habla de «diferencias», en plural.
            _TA0201,
            "NO SE RECONOCE EL SERVICIO POR NO ESTAR PACTADO",
            "SE GLOSA EL VALOR TOTAL DEL SERVICIO",
            "",
        ],
    )
    def test_cuando_no_lo_dice(self, motivo):
        assert not _lo_objetado_es_la_diferencia(motivo)

    def test_no_se_supone_el_facturado_ni_se_concluye_injustificada(self):
        r = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="890378H",
            valor_facturado=0.0,
            valor_objetado=175_400.0,
            motivo_glosa=GL4962,
        )
        assert r["valor_facturado"] == 0.0
        assert r["facturado_asumido"] is False
        assert r["recomendacion"]["accion"] == "REVISAR"
        assert "INJUSTIFICADA" not in r["recomendacion"]["razon"]

    def test_si_objeta_el_renglon_entero_el_supuesto_sigue(self):
        """La regla del 17-09 no cambia cuando el texto no dice otra cosa."""
        r = evaluar_glosa_tarifa(
            _db(_tarifa()),
            eps="DISPENSARIO",
            cups="890378H",
            valor_facturado=0.0,
            valor_objetado=175_400.0,
            motivo_glosa="NO SE RECONOCE EL SERVICIO",
        )
        assert r["valor_facturado"] == 175_400.0
        assert r["facturado_asumido"] is True


# ── 2. COOSALUD, varios códigos: cada causal con su valor ───────────────────


class TestCadaCausalConSuValorDeCoosalud:
    """GL-4966: los tres bloques decían $40.659, que es solo el del TA2901.

    COOSALUD cierra cada causal con su código pegado al valor («- SO3401$157659»).
    El reparto exigía que cada código apareciera una vez y que los montos fueran
    distintos, y aquí el código se repite (abre y cierra su párrafo) y dos
    causales valen lo mismo: se rendía, y todos quedaban con el primer «$».
    """

    def test_el_reparto_de_la_glosa_real(self):
        from app.services.multi_codigo import valores_por_codigo

        texto = _como_lo_lee_el_motor(GL4966)
        codigos = GlosaService(groq_api_key=None)._extraer_codigos_glosa(texto)
        assert codigos == ["CL0801", "TA2901", "SO3401"]
        assert valores_por_codigo(texto, codigos) == {
            "CL0801": "$ 157.659",
            "TA2901": "$ 40.659",
            "SO3401": "$ 157.659",
        }

    @pytest.mark.parametrize(
        "texto,por_que",
        [
            (
                "SO3401 $80.000 FALTA EPICRISIS SO3401 $80.000 TA2902 $150.000",
                "el código se repite con su monto: son renglones, no un cierre",
            ),
            (
                "SO3401 FALTA EPICRISIS $5.000 - SO3401$80000 TA2902 $150.000",
                "adentro del párrafo hay otro monto",
            ),
            (
                "SO3401 FALTA EPICRISIS - SO3401$80000 TA2902 POR TARIFA SIN VALOR",
                "al código que no se cierra no le toca ningún monto",
            ),
            (
                "TA2902 $80.000 y SO3401 $80.000",
                "el caso del GL-206: el mismo monto suelto en los dos",
            ),
        ],
    )
    def test_ante_la_duda_no_se_reparte(self, texto, por_que):
        from app.services.multi_codigo import valores_por_codigo

        assert valores_por_codigo(texto, ["SO3401", "TA2902"]) == {}, por_que

    def test_la_glosa_entera_es_la_columna_de_la_fila(self):
        """Y no el primer «$» de la observación, que es el del TA2901."""
        servicio = GlosaService(groq_api_key=None)
        assert servicio._extraer_valor(_como_lo_lee_el_motor(GL4966)) == "$ 157.659,00"

    def test_con_dos_celdas_de_plata_sigue_como_antes(self):
        """Facturado y objetado en dos columnas: no se sabe cuál es cuál."""
        fila = "TA0801\t882298\tECOGRAFIA\t100.000\t50.000\tSE GLOSA $50.000 POR TARIFA"
        assert GlosaService(groq_api_key=None)._extraer_valor(fila.upper()) == "$ 50.000"


class _SinExpediente:
    def lookup(self, factura, auto_rebuild=True):
        return []

    def stats(self):
        return {}


async def _motor(monkeypatch, glosa: str, eps: str, factura: str):
    """El motor completo; la IA y las secciones de los otros códigos, falsas."""
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs
    import app.services.multi_codigo as mc
    import app.services.soportes_autodiscovery_service as sas
    from app.models.schemas import GlosaInput

    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(sas, "get_indexer", lambda: _SinExpediente())
    monkeypatch.setattr(gs, "_fechas_del_rips", lambda data: None)
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)
    principal: list[str] = []
    secciones: list[dict] = []

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        principal.append(user)
        return (
            "<paciente>N/A</paciente><argumento>ESE HUS NO ACEPTA LA GLOSA POR CONCEPTO DE "
            "PERTINENCIA. EL EXAMEN FUE ORDENADO POR EL MÉDICO TRATANTE CON BASE EN LOS "
            "HALLAZGOS CLÍNICOS REGISTRADOS EN LA HISTORIA CLÍNICA. SE SOLICITA EL "
            "LEVANTAMIENTO DE LA GLOSA.</argumento>",
            "stub",
        )

    async def fake_qg(**kwargs):
        secciones.append(kwargs)
        return None

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", fake_qg)
    data = GlosaInput(
        eps=eps,
        etapa="INICIAL",
        tabla_excel=glosa,
        valor_aceptado="0",
        numero_factura=factura,
    )
    resultado = await gs.GlosaService(groq_api_key=None).analizar(data, contratos_db={})
    return resultado, principal, secciones, data


@pytest.mark.asyncio
async def test_el_motor_le_da_a_cada_codigo_su_valor(monkeypatch):
    resultado, principal, secciones, _ = await _motor(
        monkeypatch, GL4966, "COOSALUD", "HUS0000999966"
    )
    assert resultado.valor_objetado == "$ 157.659"
    assert resultado.valor_objetado_glosa == "$ 157.659,00"
    assert "Valor objetado    : $ 157.659" in principal[0]
    assert {s["codigo_glosa"]: s["valor_objetado"] for s in secciones} == {
        "TA2901": "$ 40.659",
        "SO3401": "$ 157.659",
    }


# ── 3. La entidad del papel es la del contrato y la de la base ──────────────


class TestLaEntidadCorregidaLlegaATodo:
    """GL-4965: el desplegable decía DISPENSARIO y la fila era de MUTUAL SER.

    El escrito salió a nombre de MUTUAL SER, pero la tarifa se buscó en el
    contrato 440-DIGSA del Dispensario («se facturó $18.989 por encima de lo
    pactado») y la base guardó DISPENSARIO MEDICO.
    """

    @pytest.mark.parametrize(
        "desplegable,texto,entidad",
        [
            ("DISPENSARIO MEDICO", GL4965, "MUTUAL SER EPS"),
            ("DISPENSARIO MEDICO", GL4966, "COOSALUD"),
            ("DISPENSARIO MEDICO", GL4962, "DISPENSARIO MEDICO"),
            ("OTRA / SIN DEFINIR", GL4961, "OTRA / SIN DEFINIR"),
        ],
    )
    def test_la_entidad_de_la_glosa(self, desplegable, texto, entidad):
        from app.services.tarifa_lookup_service import la_entidad_de_la_glosa

        assert la_entidad_de_la_glosa(desplegable, texto) == entidad

    def test_la_tarifa_se_busca_en_el_contrato_de_la_entidad_del_texto(self, monkeypatch):
        import app.services.tarifa_lookup_service as tls

        pedidas: list[str] = []

        def evaluar(db, eps, cups, **kw):
            pedidas.append(eps)
            return {"encontrada": False}

        monkeypatch.setattr(tls, "evaluar_glosa_tarifa", evaluar)
        monkeypatch.setattr(
            "app.services.tarifas_oficiales.tarifa_a_banner_dict", lambda cups: None
        )
        tls.pre_lookup_tarifa(MagicMock(), "TA2901", "DISPENSARIO MEDICO", GL4965)
        assert pedidas == ["MUTUAL SER EPS"]

    def test_la_base_guarda_la_entidad_del_escrito(self):
        import asyncio

        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool

        from app.api.routers import analizar as router
        from app.database import Base
        from app.models.db import GlosaRecord
        from app.models.schemas import GlosaInput, GlosaResult

        motor = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(bind=motor)
        db = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
        # Así queda `data` después del motor: con la entidad corregida.
        data = GlosaInput(eps="MUTUAL SER EPS", etapa="INICIAL", tabla_excel=GL4965)
        resultado = GlosaResult(
            tipo="RESPUESTA RE9901",
            resumen="defensa",
            dictamen="<p>ESE HUS NO ACEPTA LA GLOSA TA2901. SE SOLICITA EL LEVANTAMIENTO.</p>",
            codigo_glosa="TA2901",
            valor_objetado="$ 48.177,00",
            paciente="P",
            mensaje_tiempo="",
            color_tiempo="",
        )
        usuario = SimpleNamespace(id=1, email="prueba@prueba.local", nombre="P", rol="AUDITOR")
        try:
            asyncio.run(
                router._persistir_y_responder(
                    db,
                    resultado,
                    "DISPENSARIO MEDICO",  # lo que decía el desplegable
                    "INICIAL",
                    "0",
                    GL4965,
                    "",
                    "HUS0000999965",
                    None,
                    data,
                    usuario,
                    "prueba-4965",
                )
            )
            (fila,) = db.query(GlosaRecord).all()
            assert fila.eps == "MUTUAL SER EPS"
        finally:
            db.close()


# ── 4. Los avisos del análisis tratan de usted ─────────────────────────────

# Formas que solo existen con «vos» o «tú». Las de «usted» («verifique»,
# «vuelva a analizar») y las de tercera persona («el motor verifica») no caen.
_VOSEO = re.compile(
    r"\b(?:reintentá|avisá|reanalizá|verificá|escribí|revisá|refiná|esperá|corregilo|corregila"
    r"|ingresalas|seleccionaste)\b",
    re.IGNORECASE,
)


def _textos_del_codigo(ruta: str) -> list[str]:
    """Los textos de un módulo (no sus comentarios): lo que puede salir en pantalla."""
    import ast
    from pathlib import Path

    arbol = ast.parse(Path(ruta).read_text(encoding="utf-8"))
    return [
        n.value for n in ast.walk(arbol) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


class TestLosAvisosTratanDeUsted:
    def test_el_aviso_de_la_entidad_corregida(self):
        """GL-4965 y GL-4966: «Seleccionaste… corregilo y reanalizá»."""
        from app.services.glosa_ia_prompts import resolver_eps_efectiva

        _, corregida, aviso = resolver_eps_efectiva("DISPENSARIO MEDICO", GL4965)
        assert corregida
        assert not _VOSEO.search(aviso), aviso
        assert "vuelva a analizar" in aviso

    @pytest.mark.parametrize(
        "ruta", ["app/services/glosa_service.py", "app/api/routers/analizar.py"]
    )
    def test_los_textos_del_analisis(self, ruta):
        con_voseo = [t for t in _textos_del_codigo(ruta) if _VOSEO.search(t)]
        assert not con_voseo, con_voseo


# ── 5. La fila pegada es de otra factura ───────────────────────────────────


class TestLaFilaEsDeOtraFactura:
    """GL-4964: el campo decía HUS0000528024 y la fila, HUS0000533024."""

    @pytest.mark.parametrize(
        "campo,otra",
        [
            ("HUS0000528024", "HUS0000533024"),
            ("HUS0000533024", ""),
            ("HUS533024", ""),  # los ceros de relleno no hacen otra factura
            ("", ""),  # sin campo, la ruta ya rescata la del texto
        ],
    )
    def test_la_comparacion(self, campo, otra):
        from app.services.glosa_service import factura_de_otra_fila

        assert factura_de_otra_fila(GL4964.upper(), campo) == otra

    @pytest.mark.parametrize(
        "texto",
        [
            # Doble facturación: la entidad nombra la OTRA factura, donde ya se cobró.
            "FA2702\tSERVICIO YA COBRADO EN LA FACTURA HUS0000123456\t 50.000,00 \tSE GLOSA",
            "FA2702 - DOBLE FACTURACION, YA COBRADO EN HUS0000123456 - VALOR 50.000",
        ],
    )
    def test_la_factura_que_nombra_la_observacion_no_es_la_de_la_fila(self, texto):
        from app.services.glosa_service import factura_de_otra_fila

        assert factura_de_otra_fila(texto, "HUS0000528024") == ""

    def test_un_texto_sin_factura_no_avisa(self):
        from app.services.glosa_service import factura_de_otra_fila

        assert factura_de_otra_fila(GL4963.upper(), "HUS0000528024") == ""

    @pytest.mark.asyncio
    async def test_el_escrito_queda_no_listo_y_dice_por_que(self, monkeypatch):
        resultado, *_ = await _motor(monkeypatch, GL4964, "DISPENSARIO MEDICO", "HUS0000528024")
        assert "La glosa pegada es de otra factura" in resultado.motivos_bloqueo
        assert resultado.bloqueado_para_radicar is True
        assert "HUS0000533024" in resultado.dictamen and "HUS0000528024" in resultado.dictamen

    @pytest.mark.asyncio
    async def test_con_la_factura_correcta_no_hay_aviso(self, monkeypatch):
        resultado, *_ = await _motor(monkeypatch, GL4964, "DISPENSARIO MEDICO", "HUS0000533024")
        assert "La glosa pegada es de otra factura" not in (resultado.motivos_bloqueo or [])
        assert "LA FILA PEGADA ES DE OTRA FACTURA" not in resultado.dictamen


# ── 6. El texto fijo de tarifa y el párrafo del acuerdo de voluntades ───────


class TestElTextoFijoDeTarifa:
    """GL-4961 (texto fijo) y GL-4962 (IA), las dos con «IPS SIN ACUERDO DE
    VOLUNTADES VIGENTE»: dos peticiones, el párrafo del área después de los
    correos, «EN SEGUNDO LUGAR» sin primero, el 871 citado dos veces, y dos
    «correcciones» del motor sobre su propia plantilla."""

    @pytest.fixture(scope="class")
    def escrito(self):
        from app.services.glosa_service import generar_texto_injustificada

        return generar_texto_injustificada(
            "OTRA / SIN DEFINIR", "TA0201", "$ 175.400,00", GL4961.upper()
        )

    def test_una_sola_peticion(self, escrito):
        assert len(re.findall(r"SE SOLICITA[^.]*LEVANTAMIENTO", escrito.upper())) == 1

    def test_el_parrafo_del_area_cierra_la_argumentacion(self, escrito):
        from app.services import acuerdo_de_voluntades as adv

        assert adv.TEXTO in escrito
        assert escrito.index(adv.TEXTO) < escrito.index("DE PERSISTIR LA OBJECIÓN")
        assert escrito.rstrip().endswith("GLOSASYDEVOLUCIONES@HUS.GOV.CO.")

    def test_la_enumeracion_empieza_por_el_primer_lugar(self, escrito):
        assert "EN PRIMER LUGAR, LA FACTURACIÓN SE REALIZÓ" in escrito
        assert "NO EXISTE CONTRATO PACTADO" not in escrito

    def test_el_871_una_vez_y_sin_el_177(self, escrito):
        assert escrito.count("871") == 1
        assert "177" not in escrito

    def test_la_mesa_de_conciliacion_cita_el_23(self, escrito):
        assert "ART. 23 DEC. 4747/2007" in escrito
        assert "ART. 20 DEC." not in escrito

    def test_nombra_la_glosa_sin_presentarla_como_codigo(self, escrito):
        assert escrito.startswith(
            "ESE HUS NO ACEPTA LA GLOSA TA0201 APLICADA POR CONCEPTO DE TARIFAS"
        )
        assert "EL CÓDIGO TA0201" not in escrito

    def test_sin_codigo_no_queda_un_hueco(self):
        from app.services.glosa_service import generar_texto_injustificada

        escrito = generar_texto_injustificada("COOSALUD", "", "$ 10.000", "TA0201 - DIFERENCIA")
        assert escrito.startswith("ESE HUS NO ACEPTA LA GLOSA APLICADA POR CONCEPTO DE TARIFAS, ")


class TestElParrafoDelAreaEnElEscritoDeLaIA:
    """GL-4962: el escrito de la IA ya traía su petición, y el párrafo del área
    —que trae la suya— se pegaba detrás."""

    ESCRITO_IA = (
        "ESE HUS NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE TARIFAS. LA TARIFA APLICADA "
        "CONSTA EN EL ANEXO TARIFARIO DEL CONTRATO 440-DIGSA/DMBUG-2025: $ 231.556. LA "
        "SUSTITUCIÓN UNILATERAL DE LA TARIFA VULNERA EL ART. 1602 DEL CÓDIGO CIVIL. EN ESE "
        "ORDEN DE IDEAS, SE SOLICITA RESPETUOSAMENTE EL LEVANTAMIENTO DE LA GLOSA TA0201 Y "
        "EL RECONOCIMIENTO INTEGRO DEL VALOR FACTURADO."
    )

    def test_va_en_el_lugar_de_la_peticion(self):
        from app.services import acuerdo_de_voluntades as adv
        from app.services.glosa_service import _con_el_acuerdo_de_voluntades

        salida, toco = _con_el_acuerdo_de_voluntades(self.ESCRITO_IA, GL4962.upper())
        assert toco
        assert salida.endswith(adv.TEXTO)
        assert "EN ESE ORDEN DE IDEAS, SE SOLICITA" not in salida
        # Lo de antes de la petición queda entero, con sus cifras.
        assert "ART. 1602 DEL CÓDIGO CIVIL." in salida and "$ 231.556." in salida

    def test_sin_peticion_va_al_final_como_antes(self):
        from app.services import acuerdo_de_voluntades as adv

        assert adv.con_el_parrafo("ESE HUS NO ACEPTA LA GLOSA.") == (
            "ESE HUS NO ACEPTA LA GLOSA. " + adv.TEXTO
        )


class TestElCodigoDeLaGlosaSinLlenar:
    def test_el_prompt_lleva_el_codigo_real(self):
        from app.services.glosa_ia_prompts import _codigo_del_ejemplo

        assert _codigo_del_ejemplo("ta0201") == "TA0201"
        assert _codigo_del_ejemplo("N/A") == "[CÓDIGO DE GLOSA]"

    @pytest.mark.asyncio
    async def test_la_ia_recibe_la_glosa_con_su_codigo(self, monkeypatch):
        _, principal, *_ = await _motor(monkeypatch, GL4962, "DISPENSARIO MEDICO", "HUS0000999962")
        assert "[CÓDIGO DE GLOSA]" not in principal[0]
        assert "NO ACEPTA LA GLOSA TA0201 POR CONCEPTO DE [TIPO]" in principal[0]
        assert "NO escribas 'SOBRE TA0201'" in principal[0]

    def test_el_freno_lo_ve_aunque_venga_sin_corchetes(self):
        from app.services.glosa_service import anotaciones_del_prompt

        escrito = (
            "ESE HUS NO ACEPTA LA GLOSA APLICADA SOBRE EL CÓDIGO DE LA GLOSA, INTERPUESTA POR "
            "LA ENTIDAD. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA CÓDIGO DE LA GLOSA."
        )
        assert len(anotaciones_del_prompt(escrito)) == 2
        assert anotaciones_del_prompt("LA ENTIDAD NO PRECISA EL CÓDIGO DE LA GLOSA.") == []


# ── 7. GL-4966: «1602) Y EN LA BUENA FE» y el aviso falso «SOAT − 1» ─────────


class TestLasOracionesNoSePartenEnUnaAbreviatura:
    """Dos redes de citas partían el texto en cualquier punto seguido de espacio:
    «(CÓDIGO CIVIL ART. 1602) Y EN LA BUENA FE…» quedaba en dos «oraciones», se
    borraba la primera por la cita inventada que traía, y el escrito decía
    «…ADJUNTOS. 1602) Y EN LA BUENA FE CONTRACTUAL…». El texto exacto de la IA
    no se tiene: este es uno armado que, con el código de antes, da esa salida."""

    TEXTO = (
        "ESE HUS NO ACEPTA LA GLOSA TA2901 POR CONCEPTO DE MAYOR VALOR COBRADO. EL "
        "SERVICIO SE FACTURÓ CONFORME AL CONTRATO, CUMPLIÉNDOSE LOS REQUISITOS DE LOS "
        "SOPORTES CLÍNICOS ADJUNTOS. CON FUNDAMENTO EN EL ARTÍCULO 10 DE LA LEY 1438 DE "
        "2011, EN EL PRINCIPIO PACTA SUNT SERVANDA (CÓDIGO CIVIL ART. 1602) Y EN LA BUENA "
        "FE CONTRACTUAL (CÓDIGO DE COMERCIO ART. 871), SE RECHAZA CUALQUIER RECARGO NO "
        "PACTADO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )

    def test_la_red_de_citas_inventadas_no_deja_pedazos(self):
        from app.services.dictamen_postprocesor import quitar_parrafos_con_citas_inventadas

        salida = quitar_parrafos_con_citas_inventadas(self.TEXTO)
        assert "1602)" not in salida
        assert salida.endswith("ADJUNTOS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.")

    @pytest.mark.parametrize(
        "texto,oraciones",
        [
            ("RIGE EL ART. 87 DEL DECRETO. SE PIDE.", ["RIGE EL ART. 87 DEL DECRETO.", "SE PIDE."]),
            ("LA E.S.E. HOSPITAL COBRA. BIEN.", ["LA E.S.E. HOSPITAL COBRA.", "BIEN."]),
            ("FACTURÓ $ 12.300.000. NO. 5 PAGÓ.", ["FACTURÓ $ 12.300.000.", "NO. 5 PAGÓ."]),
            ("¿SE OBJETA? SÍ.", ["¿SE OBJETA?", "SÍ."]),
        ],
    )
    def test_donde_se_parte(self, texto, oraciones):
        from app.services.dictamen_postprocesor import partir_en_oraciones

        assert partir_en_oraciones(texto) == oraciones

    def test_la_concesion_del_contrato_se_quita_entera(self):
        from app.services import acuerdo_de_voluntades as adv

        arg = (
            "ESE HUS NO ACEPTA LA GLOSA. NO EXISTE CONTRATO PACTADO ENTRE LAS PARTES, POR LO "
            "QUE RIGE EL ART. 87 DEL DECRETO 2423 DE 1996. SE SOLICITA EL LEVANTAMIENTO."
        )
        assert (
            adv.sin_la_concesion(arg) == "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO."
        )


class TestElSoatDelContratoNoEsPlataInventada:
    """GL-4966: «OJO: la argumentación afirma cosas de dinero que el motor no
    calculó (SOAT − 1)». La IA escribió «SOAT − 15 %», que es la tarifa del
    contrato de COOSALUD que el propio motor tiene («SOAT -15 %»)."""

    ARG = "SE FACTURÓ DE ACUERDO CON LA TARIFA SOAT − 15 % ESTABLECIDA EN EL CONTRATO VIGENTE."

    def test_con_la_ficha_del_contrato_no_se_avisa(self):
        from app.services.glosa_service import _afirmacion_financiera_del_modelo

        assert _afirmacion_financiera_del_modelo(self.ARG, "SOAT -15 %") == []

    def test_sin_respaldo_se_nombra_el_porcentaje_entero(self):
        from app.services.glosa_service import _afirmacion_financiera_del_modelo

        assert _afirmacion_financiera_del_modelo(self.ARG, "") == ["SOAT − 15 %"]

    def test_un_pedazo_del_porcentaje_no_es_el_porcentaje(self):
        """«SOAT -1» no está en «SOAT -15 %»."""
        from app.services.glosa_service import _afirmacion_financiera_del_modelo

        assert _afirmacion_financiera_del_modelo(
            "RIGE SOAT -1 SOBRE LO FACTURADO.", "SOAT -15 %"
        ) == ["SOAT -1"]

    def test_otro_porcentaje_que_el_del_contrato_si_se_avisa(self):
        from app.services.glosa_service import _afirmacion_financiera_del_modelo

        assert _afirmacion_financiera_del_modelo("RIGE SOAT -20% PACTADO.", "SOAT -15 %") == [
            "SOAT -20%"
        ]
