"""Un dictamen por código para glosas multi-código (jun-2026).

Las glosas de EPS a veces agrupan VARIOS códigos en una misma fila/texto
("SO0601 + TA0201 + TA0701" — casos reales de producción). Antes el motor
procesaba SOLO el primero y el dictamen mezclaba argumentos de las otras
familias sin declararlas: un encabezado "SO0601 SOPORTES" con párrafos de
tarifas adentro confundía a la EPS y facilitaba la ratificación.

Decisión de diseño (jun-2026, opción elegida por el usuario): UN dictamen
por código, CONCATENADOS en el mismo registro de glosa. Sin tocar esquema
de BD (el campo `codigo` sigue siendo el principal), sin dividir en
sub-glosas, sin cambios en dashboard/radicación.

Ensamblado del dictamen final:
  encabezado declarando TODOS los códigos
  + sección del código principal (flujo existente, intacto)
  + "═══ RESPUESTA AL CÓDIGO XX#### — FAMILIA ═══" por cada adicional.

Cada sección adicional sale de una llamada IA propia que SIEMPRE pasa por
el Quality Gate (`ejecutar_con_quality_gate`) con el codigo_glosa del
código adicional — así el pre/post-validator (valores fabricados,
contratos fabricados, citas inválidas) protege cada bloque aunque
QUALITY_GATE_ENABLED esté OFF para el flujo principal. Si el QG escala a
humano, se incluye el mejor intento con nota visible de revisión.

Flag: MULTI_CODIGO_DICTAMENES (default ON="1"). En "0" se vuelve al
comportamiento anterior (solo el primero + warning de pérdida).

Cap de seguridad: máximo MAX_CODIGOS_DICTAMEN códigos por glosa
(principal + 2 adicionales). Los restantes se declaran en el encabezado
como "requieren respuesta separada". Un fallo en un código adicional
NUNCA rompe el dictamen principal: se anota el código como no procesado.
"""

import logging
import os
import re

from app.services.quality_gate_adapter import (
    ejecutar_con_quality_gate,
    registrar_estadistica_qg,
)
from app.services.routing_complejidad import detectar_complejidad_critica
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger("motor_glosas.multi_codigo")

# Ronda 7 (16-jun-2026 — fix Q): subido de 3 a 5. Evidencia caso 13
# NUEVA EPS trasplante: 4 conceptos (TA0201, IN0401, ME0701, CO0701) y
# el CO0701 quedaba siempre excluido como "excedente". Caso 6 Famisanar
# cardio: 5 conceptos (AU0301, TA0201, IN0401, ME0501, SO0601) — 2
# excluidos. La mayoría de glosas hospitalarias complejas tienen 4-5
# códigos. Override por env: MAX_CODIGOS_DICTAMEN_OVERRIDE.
_MAX_CODIGOS_OVERRIDE = os.getenv("MAX_CODIGOS_DICTAMEN_OVERRIDE", "").strip()
MAX_CODIGOS_DICTAMEN = int(_MAX_CODIGOS_OVERRIDE) if _MAX_CODIGOS_OVERRIDE.isdigit() else 5

# Nombre legible de cada familia de código — espejo de _ABREV_A_NOMBRE /
# _NOMBRE_TIPO (glosa_service / glosa_ia_prompts). Se duplica aquí para no
# importar privados de otros módulos a nivel de módulo.
_NOMBRE_FAMILIA = {
    "TA": "TARIFAS",
    "SO": "SOPORTES",
    "AU": "AUTORIZACIÓN",
    "CO": "COBERTURA",
    "CL": "PERTINENCIA CLÍNICA",
    "PE": "PERTINENCIA CLÍNICA",
    "FA": "FACTURACIÓN",
    "IN": "INSUMOS",
    "ME": "MEDICAMENTOS",
    "SE": "SIN ESPECIFICACIÓN",
    "EX": "EXTEMPORANEIDAD",
}

# Colores por familia — espejo del dict `colores` de
# GlosaService._generar_dictamen_html para que las secciones adicionales
# se vean consistentes con el bloque del código principal.
_COLOR_FAMILIA = {
    "TA": "#1e40af",
    "SO": "#7c3aed",
    "AU": "#059669",
    "CO": "#dc2626",
    "CL": "#d97706",
    "PE": "#d97706",
    "FA": "#0891b2",
    "IN": "#e11d48",
    "ME": "#4f46e5",
    "EX": "#991b1b",
}
_COLOR_DEFAULT = "#1e3a8a"


def multi_codigo_habilitado() -> bool:
    """True salvo que MULTI_CODIGO_DICTAMENES esté explícitamente en OFF.

    Default ON: el problema que resuelve (dictámenes que mezclan familias
    sin declararlas) está activo en producción hoy; el flag existe como
    kill-switch si el costo de las llamadas IA adicionales se dispara.
    """
    flag = os.environ.get("MULTI_CODIGO_DICTAMENES", "1").lower().strip()
    return flag not in ("0", "false", "no", "off")


def _nombre_familia(codigo: str) -> str:
    return _NOMBRE_FAMILIA.get((codigo or "")[:2].upper(), "CONCEPTO")


def _color_familia(codigo: str) -> str:
    return _COLOR_FAMILIA.get((codigo or "")[:2].upper(), _COLOR_DEFAULT)


def construir_encabezado_html(
    codigos: list[str],
    no_procesados: list[str] | None = None,
) -> str:
    """Bloque que declara TODOS los códigos detectados al inicio del
    dictamen. La EPS debe ver de entrada que la respuesta cubre varios
    códigos — el reclamo original era justamente que el dictamen los
    mezclaba "sin declararlas"."""
    lista = ", ".join(codigos)
    extra = ""
    if no_procesados:
        extra = (
            "<div style='margin-top:6px;color:#92400e;'>"
            f"⚠ Los códigos {', '.join(no_procesados)} exceden el límite de "
            f"procesamiento automático ({MAX_CODIGOS_DICTAMEN} códigos por glosa) "
            "y requieren respuesta separada.</div>"
        )
    return (
        '<div style="background:#eef2ff;border:2px solid #6366f1;border-radius:8px;'
        'padding:10px 14px;margin-bottom:12px;font-size:12px;color:#312e81;">'
        f"<b>CÓDIGOS GLOSA: {lista}</b> — La glosa agrupa varios códigos; este "
        "documento contiene una respuesta por cada código."
        f"{extra}</div>"
    )


#: Lo que dice el aviso de un código que quedó sin contestar. Es también la
#: marca con que el motor deja el escrito NO LISTO (`marcas_de_bloqueo`) y la
#: glosa en revisión (`analizar._persistir_y_responder`): una sola frase, para
#: que el aviso y los frenos no se separen.
FRASE_DE_CODIGO_SIN_CONTESTAR = "no pudieron procesarse automáticamente"


def construir_nota_fallidos_html(codigos_fallidos: list[str]) -> str:
    """Nota visible cuando uno o más códigos adicionales no pudieron
    procesarse (excepción, QG sin dictamen). El gestor debe responderlos
    manualmente — nunca silenciamos la pérdida."""
    if not codigos_fallidos:
        return ""
    lista = ", ".join(codigos_fallidos)
    return (
        '<div style="margin-top:12px;padding:12px;background:#fef3c7;'
        'border:2px solid #f59e0b;border-radius:8px;font-size:11px;color:#78350f;">'
        f"⚠ <b>ATENCIÓN:</b> Los códigos {lista} {FRASE_DE_CODIGO_SIN_CONTESTAR} "
        "— responder manualmente.</div>"
    )


def quedo_un_codigo_sin_contestar(dictamen_html) -> bool:
    """¿El escrito trae el aviso de `construir_nota_fallidos_html`?"""
    return FRASE_DE_CODIGO_SIN_CONTESTAR in str(dictamen_html or "")


def _nota_revision_qg_html(score: int) -> str:
    """Banner cuando el QG escaló a humano: se entrega el mejor intento
    pero el gestor DEBE revisarlo antes de radicar."""
    return (
        '<div style="margin-bottom:10px;padding:8px 10px;background:#fef2f2;'
        "border:1px solid #dc2626;border-radius:6px;font-size:11px;"
        'color:#991b1b;font-weight:700;">'
        f"⚠ REVISAR ESTE BLOQUE — escalado por Quality Gate (score={score})</div>"
    )


def _wrap_seccion_html(codigo: str, argumento_html: str, nota_qg_html: str = "") -> str:
    """Sección visual de un código adicional, consistente con el bloque
    "ARGUMENTACIÓN JURÍDICA" del dictamen principal. El título usa "═══"
    como texto para que sobreviva legible en Excel-respuesta
    (dictamen_a_texto_plano) y en el PDF radicable."""
    color = _color_familia(codigo)
    titulo = f"═══ RESPUESTA AL CÓDIGO {codigo} — {_nombre_familia(codigo)} ═══"
    return (
        f'<div style="margin:18px 0 6px 0;text-align:center;font-size:12px;'
        f'font-weight:700;letter-spacing:1px;color:{color};">{titulo}</div>'
        f'<div style="background:#f8fafc;border-radius:12px;padding:20px;'
        f'border-left:4px solid {color};margin-top:8px;">'
        f"{nota_qg_html}"
        f'<h4 style="color:#0f172a;margin:0 0 10px 0;font-size:14px;">'
        f"ARGUMENTACIÓN JURÍDICA — CÓDIGO {codigo}</h4>"
        f'<div style="font-size:12px;line-height:1.9;color:#334155;'
        f'white-space:pre-wrap;">{argumento_html}</div></div>'
    )


def cada_codigo_con_su_seccion(
    codigos: list[str],
    *,
    modo_resp: str,
    es_ratificacion: bool,
    es_extemporanea: bool,
) -> bool:
    """¿Los códigos adicionales van a salir cada uno en su propia sección?

    Es la regla con que `analizar` decide generar las secciones. Vive aquí para
    que el código principal la consulte antes de llamar a la IA (09-10-2026): si
    los otros códigos van aparte, el principal contesta solo lo suyo. No aplica
    a ratificadas ni extemporáneas (defensas que cubren la glosa completa) ni a
    aceptaciones o auditoría previa.
    """
    return (
        len(codigos) > 1
        and multi_codigo_habilitado()
        and modo_resp == "defender"
        and not es_ratificacion
        and not es_extemporanea
    )


def _regla_del_valor(codigo: str, valor_objetado: str, valor_es_del_codigo: bool) -> str:
    """Cómo debe nombrar la IA el valor de la sección: el suyo, el total o ninguno."""
    hay_valor = bool(valor_objetado) and valor_objetado.strip() not in ("$ 0.00", "$0.00", "$ 0")
    if hay_valor and valor_es_del_codigo:
        return (
            f"El valor objetado de ESTE código es {valor_objetado}: así lo discrimina la "
            "glosa. Cítalo como el valor objetado del código "
            f"{codigo}; NO lo llames «valor total» ni menciones el total de la glosa.\n"
        )
    if hay_valor:
        return (
            f"El valor objetado ({valor_objetado}) corresponde a la GLOSA COMPLETA, "
            "no a este código individual — referéncialo como 'valor total objetado' "
            "si lo necesitas, NUNCA lo atribuyas solo a este código ni inventes "
            "desgloses por código.\n"
        )
    return (
        "La glosa no trae valor desglosado por código — NO menciones cifras "
        "monetarias ni inventes desgloses.\n"
    )


def construir_bloque_instruccion_principal(
    codigo_principal: str,
    todos_los_codigos: list[str],
    valor_objetado: str,
) -> str:
    """La instrucción multi-código, ahora también para el código PRINCIPAL.

    09-10-2026 (batería 71cab92a, N24). Los códigos adicionales llevaban desde
    junio «el código X ya tiene su propia respuesta en otra sección»; el
    principal no llevaba nada, leía la glosa entera y contestaba también las
    otras causales: el bloque del SO0101 salió «POR VALOR OBJETADO DE $ 200.000
    Y $ 50.000 RESPECTIVAMENTE», y los $ 50.000 del SO0801 quedaron reclamados
    dos veces en el mismo papel.

    Solo se usa cuando el principal recibe su tramo de la glosa
    (`tramo_del_codigo`), y eso exige un reparto seguro: el valor que llega es
    el de este código.
    """
    familia = (codigo_principal or "")[:2].upper()
    otros = [c for c in todos_los_codigos if c != codigo_principal]
    if len(otros) == 1:
        aparte = f"El código {otros[0]} tiene su propia respuesta en otra sección del documento."
    else:
        aparte = (
            f"Los códigos {', '.join(otros)} tienen cada uno su propia respuesta en otra "
            "sección del documento."
        )
    return (
        "\n\n═══ INSTRUCCIÓN MULTI-CÓDIGO (PRIORITARIA — anula cualquier "
        "instrucción en conflicto) ═══\n"
        f"La glosa agrupa VARIOS códigos en el mismo texto: {', '.join(todos_los_codigos)}.\n"
        f"{aparte}\n"
        f"Genera SOLO la argumentación para el código {codigo_principal} "
        f"(familia {familia} — {_nombre_familia(codigo_principal)}). En el BLOQUE 3 va "
        "solo el tramo de la glosa que le corresponde a este código.\n"
        f"NO contestes los otros códigos ({', '.join(otros)}) ni menciones sus valores; "
        "limítate a los hechos y normas de SU objeción.\n"
        f"{_regla_del_valor(codigo_principal, valor_objetado, True)}"
    )


def construir_bloque_instruccion_adicional(
    codigo: str,
    codigo_principal: str,
    todos_los_codigos: list[str],
    valor_objetado: str,
    valor_es_del_codigo: bool = False,
) -> str:
    """Instrucción que se anexa al user prompt estándar (build_user_prompt
    del código adicional) para acotar la respuesta a UNA familia.

    Crítico: el valor objetado de la glosa es GLOBAL — si la IA lo
    atribuye a un solo código o inventa desgloses, la EPS lo usa para
    ratificar por inconsistencia aritmética.

    30-09-2026 (batería de prueba, B10 y B11): cuando el reparto por código
    SÍ es seguro (`valores_por_codigo`), el valor que llega es el de este
    código, y la instrucción decía lo contrario —«corresponde a la GLOSA
    COMPLETA… referéncialo como valor total objetado»—. La sección del SO0801
    salió «VALOR TOTAL OBJETADO DE $ 480.000» con un total de $600.000. Con
    `valor_es_del_codigo` la instrucción dice la verdad.
    """
    familia = (codigo or "")[:2].upper()
    otros = [c for c in todos_los_codigos if c != codigo]
    regla_valor = _regla_del_valor(codigo, valor_objetado, valor_es_del_codigo)
    return (
        "\n\n═══ INSTRUCCIÓN MULTI-CÓDIGO (PRIORITARIA — anula cualquier "
        "instrucción en conflicto) ═══\n"
        f"La glosa agrupa VARIOS códigos en el mismo texto: {', '.join(todos_los_codigos)}.\n"
        f"El código {codigo_principal} ya tiene su propia respuesta en otra sección "
        "del documento.\n"
        f"Genera SOLO la argumentación para el código {codigo} "
        f"(familia {familia} — {_nombre_familia(codigo)}). "
        "El texto de la glosa completo está en el BLOQUE 3.\n"
        f"NO repitas la argumentación de los otros códigos ({', '.join(otros)}); "
        "limítate a los hechos y normas de SU familia.\n"
        f"{regla_valor}"
        "LONGITUD: máximo 2 párrafos (120-200 palabras) — es una sección "
        "complementaria del documento, no un dictamen completo. Conserva el "
        "cierre 'SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA…' referido a este código.\n"
    )


def _sanitizar_argumento(
    texto: str,
    eps: str,
    es_ratificacion: bool,
    es_extemporanea: bool,
    codigo: str = "",
    valor_objetado: str = "",
) -> str:
    """Aplica a la sección adicional los mismos sanitizers deterministas
    (sin IA) del flujo principal: tono institucional, palabra prohibida
    "injustific*", coda procesal indebida, citas inventadas/inválidas,
    placeholders crudos (ronda 2, 12-jun-2026), coda post-levantamiento,
    runaway y MAYÚSCULAS. Cualquier fallo de un sanitizer degrada al texto
    previo — el QG ya validó lo esencial.

    Imports locales: glosa_service importa este módulo dentro de
    analizar(), así que importar glosa_service arriba crearía un ciclo.
    """
    try:
        from app.services.dictamen_postprocesor import (
            quitar_citas_invalidas_dinamico,
            quitar_parrafos_con_citas_inventadas,
            truncar_despues_de_levantamiento,
        )
        from app.services.glosa_service import (
            _con_guiones_normales,
            _expandir_abreviaturas_tipo,
            _rellenar_placeholders,
            _suavizar_tono,
            _truncar_runaway,
            limpiar_cierre_extemporanea_indebido,
            limpiar_palabra_injustificado,
        )

        # Lo primero, el guion especial de la IA (25-09-2026, GL-4643): la
        # sección entra por aquí, no por donde se convierte el del escrito
        # principal, y las limpiezas de después solo conocen el guion normal.
        texto = _con_guiones_normales(texto)
        t = _suavizar_tono(texto)
        t = limpiar_palabra_injustificado(t)
        t = limpiar_cierre_extemporanea_indebido(
            t,
            es_ratificacion=es_ratificacion,
            es_extemporanea=es_extemporanea,
        )
        t = quitar_parrafos_con_citas_inventadas(t)
        t = quitar_citas_invalidas_dinamico(t, eps=eps)
        # Placeholders crudos [ENTIDAD]/[VALOR REAL]/[CODIGO] — mismo
        # sanitizer del flujo principal (ronda 2, 12-jun-2026, fix #6).
        t = _rellenar_placeholders(t, eps=eps, codigo=codigo, valor=valor_objetado)
        t = truncar_despues_de_levantamiento(t)
        t = _truncar_runaway(t)
        t = _expandir_abreviaturas_tipo(t)
        # Estándar institucional: respuestas en MAYÚSCULAS (mismo umbral
        # del flujo principal, paso 15 de analizar()).
        letras = [c for c in t if c.isalpha()]
        if letras and (sum(1 for c in letras if c.isupper()) / len(letras)) < 0.80:
            t = t.upper()
        return t or texto
    except Exception as e:
        logger.debug(f"[MULTI-CODIGO] sanitizers no aplicados: {e}")
        return texto


def _corregir_palabras_de_la_seccion(
    texto: str, codigo: str, correcciones: list[str] | None
) -> str:
    """Las palabras mal escritas de la sección de una causal adicional: el paso 10
    de la limpieza del escrito principal (`palabras_mal_escritas`), que aquí no
    llegaba.

    12-11-2026 (batería «al límite», tercera corrida). «LA TARIFA APLICABLE ES LA
    SULETORIA SOAT PLENO» salió así en la sección de tarifa del L086, y esa errata
    está en la lista fija desde el 28-10: el corrector solo se aplicaba al código
    principal. Es la misma lista, sin nada nuevo que adivinar. Lo que se cambia se
    anota en `correcciones`, que el auditor ve en «lo que el motor corrigió», con
    el código de la sección. Nunca tumba la sección.
    """
    try:
        from app.services.palabras_mal_escritas import corregir_palabras_mal_escritas

        nuevo, cambios = corregir_palabras_mal_escritas(texto or "")
    except Exception as e:  # noqa: BLE001 — sin el corrector, el texto como venía
        logger.debug(f"[MULTI-CODIGO] {codigo}: palabras mal escritas no revisadas: {e}")
        return texto
    if cambios:
        pares = ", ".join(f"«{antes}» por «{despues}»" for antes, despues in cambios[:8])
        if correcciones is not None:
            correcciones.append(
                f"Se corrigieron palabras mal escritas en la respuesta al código {codigo}: {pares}."
            )
        logger.info(f"[MULTI-CODIGO] {codigo}: palabras mal escritas: {pares}")
    return nuevo


# ── A cada código, SU valor ────────────────────────────────────────────────
#
# POR QUÉ (24-08-2026). El dictamen GL-206 (PPL) respondió una glosa con dos
# códigos. El texto decía:
#
#     «TA2902 $150.000 por tarifa Y ADEMÁS SO3401 $80.000 por falta de epicrisis»
#
# El motor extrae UN SOLO valor para toda la glosa —el primero que aparece— y
# se lo entrega a todas las secciones con la orden «copia ese número exacto».
# Así que la respuesta del SO3401 salió impresa diciendo «RESPECTO DEL VALOR
# OBJETADO DE $ 150.000», que es la plata del OTRO código. Los $80.000 no
# aparecieron en ninguna parte del documento, y el total «a defender» de la
# pantalla tampoco los sumó.
#
# LA REGLA ES ESTRECHA A PROPÓSITO. Repartir plata adivinando es peor que no
# repartirla: si al SO3401 se le cuelga el monto equivocado, el hospital radica
# una cifra falsa. Por eso solo se reparte cuando el texto no deja lugar a duda,
# y ante la menor sombra se devuelve vacío y todo sigue como antes.


_RE_MONTO = re.compile(r"\$\s*[\d][\d\.,]*")
_RE_TOTAL_DECLARADO = re.compile(
    r"TOTAL\s+(?:OBJETADO|GLOSADO)\s*:?\s*(\$\s*[\d][\d\.,]*)", re.IGNORECASE
)


def _a_numero(monto: str) -> float:
    """«$ 6.898.700,00» → 6898700.0. Devuelve 0.0 si no se puede leer."""
    s = re.sub(r"[^\d,\.]", "", monto or "").strip(".,")
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = (
            s.replace(".", "").replace(",", ".")
            if s.rfind(",") > s.rfind(".")
            else s.replace(",", "")
        )
    elif re.fullmatch(r"\d+[.,]\d{1,2}", s):
        s = s.replace(",", ".")
    else:
        s = s.replace(".", "").replace(",", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _formatear(valor: float) -> str:
    return "$ " + f"{valor:,.0f}".replace(",", ".")


# 10-11-2026 (batería masiva, tanda 2; D11 del 28-10). La tabla pegada de Excel
# cuyo encabezado dice cuál columna es lo glosado: cada fila trae su código y su
# cifra, y no hay nada que adivinar. Antes el reparto se rendía (dos cifras por
# fila) y cada sección recibía como «valor total» lo FACTURADO de la primera.
def _valores_de_la_tabla_pegada(texto_glosa: str, codigos: list[str]) -> dict[str, str]:
    """A cada código, lo glosado de sus filas. `{}` si no es esa tabla o no cuadra."""
    from app.utils.tabla_pegada import filas_de_la_tabla_pegada

    filas = filas_de_la_tabla_pegada(texto_glosa)
    if not filas:
        return {}
    buscados = {str(c).upper() for c in codigos}
    cifras: dict[str, list[str]] = {}
    for fila in filas:
        suyos = {c.upper() for c in fila["celdas"] if c.upper() in buscados}
        if len(suyos) != 1:
            return {}  # una fila sin su código, o con dos: no se reparte
        cifras.setdefault(suyos.pop(), []).append(fila["glosado"])
    if set(cifras) != buscados:
        return {}
    reparto: dict[str, str] = {}
    for codigo in codigos:
        suyas = cifras[str(codigo).upper()]
        if len(suyas) == 1:
            reparto[codigo] = "$ " + suyas[0]  # tal como la escribió la entidad
            continue
        total = round(sum(_a_numero(c) for c in suyas), 2)
        centavos = round((total - int(total)) * 100)
        reparto[codigo] = _formatear(int(total)) + (f",{centavos:02d}" if centavos else "")
    return reparto


# 10-11-2026 (batería masiva, tandas 1 y 2: M070, M113 y M130). La glosa abre con
# «VALOR FACTURADO DEL SERVICIO: $ 106.300.» y después trae cada causal con su
# «Valor objetado». Esa primera cifra bloqueaba el reparto («huele a total
# global»), cada sección recibía como «valor total» el de la primera causal, y el
# escrito quedaba NO LISTO por una cifra que estaba bien. Lo que el texto rotula
# como FACTURADO no es plata objetada: no cuenta como «una cifra antes del primer
# código».
#
# 12-11-2026 (batería «al límite», L086 a L089). Lo mismo con «VALOR TOTAL DE LA
# FACTURA: $ 774.000.»: es el valor de la factura, no plata objetada. El motor ya
# lo lee así cuando busca el valor de la glosa (`glosa_service`, «TOTAL (DE LA)
# FACTURA»); aquí faltaba, y las tres causales, cada una con su «Valor objetado»,
# se quedaban sin reparto y sin su pedazo de la glosa.
_RE_LO_FACTURADO_ROTULADO = re.compile(
    r"\bVALOR\s+(?:TOTAL\s+)?(?:FACTURAD[OA](?:\s+(?:DEL?|POR)\s+(?:EL\s+|LA\s+)?"
    r"(?:SERVICIO|FACTURA|IPS))?|(?:DE\s+(?:LA\s+)?)?FACTURA)\s*:?\s*\$\s*[\d][\d\.,]*",
    re.IGNORECASE,
)


# El monto pegado al código, sin palabras en medio: «SO3401$157659».
_RE_MONTO_PEGADO = re.compile(r"[ \t]{0,2}\$\s*[\d][\d\.,]*")


def _valores_de_los_cierres(
    texto_glosa: str, codigos: list[str], apariciones: list[tuple[int, int, str]]
) -> dict[str, str]:
    """Cada causal con el valor con que COOSALUD la cierra. `{}` si no es esa forma.

    06-10-2026 (GL-4966). COOSALUD escribe cada causal así:

        SO3401 GLOSA POR SOPORTE. … EL SOPORTE NO CONTIENE … - SO3401$157659

    El código abre el párrafo y lo vuelve a cerrar pegado a su valor: el valor
    queda atado a su código por escrito, y no hay nada que suponer. Por eso
    aquí dos causales sí pueden valer lo mismo (el SO3401 y el CL0801 objetan
    cada uno el renglón entero, $157.659), cosa que la regla estrecha de abajo
    rechaza con razón cuando el valor va suelto.

    Se exige todo, o no se reparte: cada cierre con su apertura justo antes, la
    apertura sin monto propio (si lo trae, son renglones y no un cierre), ningún
    otro monto adentro del párrafo, un solo valor por código, y a los códigos
    que no se cierran (el TA2901 de la misma glosa) un solo monto en su tramo.
    """
    valor_de: dict[str, float] = {}
    usadas: set[int] = set()
    for i in range(1, len(apariciones)):
        ini, fin, codigo = apariciones[i]
        _ini_ant, fin_ant, codigo_ant = apariciones[i - 1]
        pegado = _RE_MONTO_PEGADO.match(texto_glosa, fin)
        if not pegado or codigo_ant != codigo:
            continue
        if _RE_MONTO_PEGADO.match(texto_glosa, fin_ant):
            return {}  # la apertura también trae su monto: son renglones
        valor = _a_numero(pegado.group(0))
        adentro = [_a_numero(m) for m in _RE_MONTO.findall(texto_glosa[fin_ant:ini])]
        if valor <= 0 or any(v != valor for v in adentro):
            return {}
        if valor_de.get(codigo, valor) != valor:
            return {}  # el mismo código cerrado con dos valores: no se adivina
        valor_de[codigo] = valor
        usadas.update((i - 1, i))
    if not valor_de:
        return {}

    for codigo in codigos:
        montos: list[float] = []
        for j, (_ini, fin, cod) in enumerate(apariciones):
            if cod != codigo or j in usadas:
                continue
            limite = apariciones[j + 1][0] if j + 1 < len(apariciones) else len(texto_glosa)
            montos += [_a_numero(m) for m in _RE_MONTO.findall(texto_glosa[fin:limite])]
        if codigo in valor_de:
            if any(v != valor_de[codigo] for v in montos):
                return {}
            continue
        if len(montos) != 1 or montos[0] <= 0:
            return {}
        valor_de[codigo] = montos[0]

    declarado = _RE_TOTAL_DECLARADO.search(texto_glosa)
    if declarado and abs(sum(valor_de.values()) - _a_numero(declarado.group(1))) > 1:
        return {}
    return {c: _formatear(valor_de[c]) for c in codigos}


# 03-11-2026 (HUS0000569605, lote del 03-11) — EL TEXTO DE LA IMPORTACIÓN.
# `recepcion_service.componer_texto_desde_conceptos` arma cada renglón en su
# bloque («CONCEPTO n: SO4201 — …», «Valor objetado: $…», «Observación EPS:
# …»). Con ese texto el reparto por apariciones no salía —cada código aparece
# también dentro de su observación— y el código principal leía la glosa entera:
# un TA0301 de $1.779 se contestó como osteosíntesis por $507.420. Aquí la
# causal y el valor de cada bloque ya vienen dichos; no hay nada que adivinar.
_BLOQUE_DEL_LOTE = re.compile(r"^CONCEPTO\s+\d+:\s*([A-Z]{2}\d{4})\b", re.IGNORECASE | re.MULTILINE)
_VALOR_DEL_BLOQUE = re.compile(
    r"^VALOR OBJETADO:\s*\$\s*([\d][\d.,]*)", re.IGNORECASE | re.MULTILINE
)
_SERVICIO_DEL_BLOQUE = re.compile(r"^SERVICIO/CUPS:\s*(\S+)", re.IGNORECASE | re.MULTILINE)


def _bloques_del_lote(texto_glosa: str) -> tuple[str, list[tuple[str, float, str]]] | None:
    """(encabezado, [(causal, valor, bloque)]) del texto de la importación, o
    None si no es ese texto o algún bloque no trae su valor."""
    texto = texto_glosa or ""
    marcas = list(_BLOQUE_DEL_LOTE.finditer(texto))
    # En MAYÚSCULAS también: así lo recibe el motor. Desde el 01-12-2026 el texto se
    # corta entre bloques y el último bloque queda entero, así que esta marca es lo único
    # que dice que faltan conceptos.
    if not marcas or "[... TRUNCADO]" in texto.upper():
        return None
    bloques = []
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        bloque = texto[m.start() : fin].strip()
        valor = _VALOR_DEL_BLOQUE.search(bloque)
        if not valor:
            return None
        bloques.append((m.group(1).upper(), _a_numero(valor.group(1)), bloque))
    return texto[: marcas[0].start()].strip(), bloques


def _apariciones(texto_glosa: str, codigos: list[str]) -> list[tuple[int, int, str]]:
    """Todas las apariciones de todos los códigos, en orden. `[]` si falta alguno."""
    apariciones: list[tuple[int, int, str]] = []
    for codigo in codigos:
        encontrado = False
        for m in re.finditer(r"\b" + re.escape(codigo) + r"\b", texto_glosa, re.IGNORECASE):
            apariciones.append((m.start(), m.end(), codigo))
            encontrado = True
        if not encontrado:
            return []
    apariciones.sort()
    return apariciones


def renglones_de_la_glosa(texto_glosa: str, codigos: list[str]) -> list[tuple[str, str]]:
    """Los renglones de una glosa de varios códigos, en orden: (código, pedazo).
    `[]` si algún código no aparece en el texto.

    30-11-2026 (HUS0000577180, SALUD MIA). Para leer las cifras de un renglón sin
    mezclarlas con las de otro. Se corta como `tramo_del_codigo`:
    - en la glosa importada del DGH, cada «CONCEPTO n» es un renglón, aunque la
      observación repita el código;
    - en las demás, cada aparición de un código manda hasta la siguiente de
      cualquier código, y un código repetido da un renglón por cada vez que sale.

    Lo de antes del primer código (el encabezado) va primero y con el código "":
    sus cifras son de la factura entera, no de un renglón.
    """
    texto = texto_glosa or ""
    if not texto or not codigos:
        return []
    lote = _bloques_del_lote(texto)
    if lote is not None:
        encabezado, bloques = lote
        renglones = [(causal, bloque) for causal, _valor, bloque in bloques]
    else:
        apariciones = _apariciones(texto, list(codigos))
        if not apariciones:
            return []
        encabezado = texto[: apariciones[0][0]].strip()
        renglones = []
        for i, (ini, _fin, codigo) in enumerate(apariciones):
            limite = apariciones[i + 1][0] if i + 1 < len(apariciones) else len(texto)
            renglones.append((codigo, texto[ini:limite].strip()))
    return ([("", encabezado)] if encabezado else []) + renglones


def tramo_del_codigo(texto_glosa: str, codigo: str, codigos: list[str]) -> str:
    """El pedazo de la glosa que le toca a `codigo`. "" si no se sabe con certeza.

    09-10-2026 (batería 71cab92a, N24). El código principal recibía su propio
    valor pero el TEXTO de la glosa entera, y contestaba también las causales
    que tienen su propia sección. Con esto lee solo lo suyo.

    Se corta igual que `valores_por_codigo` reparte la plata: cada aparición del
    código manda hasta la siguiente aparición de cualquier código. Y solo cuando
    ese reparto salió seguro para este código: si la plata no se pudo repartir,
    tampoco se sabe dónde termina cada causal, y quien llama sigue con la glosa
    entera, como antes.

    El encabezado (lo que va antes del primer código: la entidad, la factura) se
    conserva si no trae plata. Con plata —el valor de la factura, el total
    objetado— se deja por fuera: es justo lo que este código no discute.
    """
    lote = _bloques_del_lote(texto_glosa)
    if lote is not None:
        encabezado, bloques = lote
        suyos = [b for c, _v, b in bloques if c == (codigo or "").upper()]
        return "\n\n".join(([encabezado] if encabezado else []) + suyos) if suyos else ""
    if not valores_por_codigo(texto_glosa, codigos).get(codigo):
        return ""
    apariciones = _apariciones(texto_glosa, codigos)
    tramos: list[tuple[int, int]] = []
    if apariciones[0][0] > 0 and not _RE_MONTO.search(texto_glosa[: apariciones[0][0]]):
        tramos.append((0, apariciones[0][0]))
    for i, (ini, _fin, cod) in enumerate(apariciones):
        if cod.upper() != codigo.upper():
            continue
        limite = apariciones[i + 1][0] if i + 1 < len(apariciones) else len(texto_glosa)
        if tramos and tramos[-1][1] == ini:
            tramos[-1] = (tramos[-1][0], limite)  # seguido del anterior: un solo pedazo
        else:
            tramos.append((ini, limite))
    pedazos = [texto_glosa[a:b].strip() for a, b in tramos]
    return "\n".join(p for p in pedazos if p)


def valores_por_codigo(texto_glosa: str, codigos: list[str]) -> dict[str, str]:
    """Cuánto le corresponde a CADA causal. `{}` si no se puede saber con certeza.

    10-09-2026 — POR QUÉ SE REESCRIBIÓ.
    ------------------------------------
    Caso real de Yesid, objeción N° 189801 de la factura HUS0000541440: OCHO
    renglones, SIETE de SO4201 (soportes, $55.882.100) y UNO de FA0701
    (cantidades de medicamento, $103.000). El dictamen salió con **los dos
    bloques diciendo $55.985.100** — el total de la glosa entera. Un bloque de
    ciento tres mil pesos afirmando que contesta cincuenta y cinco millones.
    La entidad lo lee como que el hospital no entendió qué le glosaron.

    La versión anterior se rendía (devolvía `{}`) apenas encontraba una cifra
    ANTES del primer código, porque «huele a total global». En la objeción de
    verdad esa cifra es el VALOR FACTURA del encabezado, y el reparto nunca
    llegaba a intentarse.

    CÓMO SE REPARTE AHORA, y por qué esto no es adivinar
    -----------------------------------------------------
    Cada código puede aparecer VARIAS veces (SO4201 sale siete). A cada
    aparición se le atribuye el primer monto que venga después, antes de la
    siguiente aparición de cualquier código. Los de un mismo código se suman.

    Y entonces viene lo que convierte esto en un hecho comprobable: **si el
    texto declara un TOTAL OBJETADO, la suma de todas las causales tiene que
    dar exactamente eso**. Si cuadra, la atribución es correcta y no hay nada
    que suponer. Si no cuadra, se devuelve `{}` — mejor que cada bloque
    muestre el total conocido a que muestre una cifra inventada.

    Sin total declarado se conserva la regla vieja, estrecha: un monto por
    código, todos distintos, ninguno antes del primero.
    """
    lote = _bloques_del_lote(texto_glosa)
    if lote is not None:
        suma: dict[str, float] = {}
        for causal, valor, _b in lote[1]:
            suma[causal] = suma.get(causal, 0.0) + valor
        return {c: _formatear(suma[c]) for c in codigos if suma.get(c)}
    if not texto_glosa or len(codigos) < 2:
        return {}

    de_la_tabla = _valores_de_la_tabla_pegada(texto_glosa, codigos)
    if de_la_tabla:
        return de_la_tabla

    apariciones = _apariciones(texto_glosa, codigos)
    if not apariciones:
        return {}  # falta un código en el texto: no se reparte nada

    # COOSALUD cierra cada causal con su código pegado al valor (GL-4966).
    cierres = _valores_de_los_cierres(texto_glosa, codigos, apariciones)
    if cierres:
        return cierres

    # A cada aparición, el primer monto de su tramo.
    suma: dict[str, float] = {c: 0.0 for c in codigos}
    hubo_monto = False
    for i, (_ini, fin, codigo) in enumerate(apariciones):
        limite = apariciones[i + 1][0] if i + 1 < len(apariciones) else len(texto_glosa)
        m = _RE_MONTO.search(texto_glosa[fin:limite])
        if m:
            suma[codigo] += _a_numero(m.group(0))
            hubo_monto = True
    if not hubo_monto:
        return {}

    declarado = _RE_TOTAL_DECLARADO.search(texto_glosa)
    if declarado:
        # El camino de la certeza: cuadrar contra lo que la entidad declaró.
        total_declarado = _a_numero(declarado.group(1))
        # Un peso de diferencia por redondeos no invalida el reparto; más, sí.
        if total_declarado > 0 and abs(sum(suma.values()) - total_declarado) <= 1:
            return {c: _formatear(v) for c, v in suma.items() if v > 0}
        return {}

    # Sin total declarado, la regla estrecha de siempre: exactamente un monto
    # por código, ninguno antes del primero, y todos distintos entre sí.
    if _RE_MONTO.search(_RE_LO_FACTURADO_ROTULADO.sub(" ", texto_glosa[: apariciones[0][0]])):
        return {}
    if len(apariciones) != len(codigos):
        return {}  # con repeticiones y sin total no hay cómo comprobarlo
    reparto: dict[str, str] = {}
    for i, (_ini, fin, codigo) in enumerate(apariciones):
        limite = apariciones[i + 1][0] if i + 1 < len(apariciones) else len(texto_glosa)
        montos = _RE_MONTO.findall(texto_glosa[fin:limite])
        if len(montos) != 1:
            return {}  # ninguno o varios: no se puede atribuir con certeza
        reparto[codigo] = "$ " + montos[0].lstrip("$").strip().rstrip(".,")
    if len(set(reparto.values())) != len(reparto):
        return {}  # montos repetidos: probablemente un solo valor global
    return reparto


def cups_del_tramo(tramo: str) -> str:
    """El CUPS de ESTA causal, del pedazo de la glosa que le toca; vacío si no se sabe.

    13-10-2026 (batería 9c39ebc3, EF-14): el #942 lo arregló solo en la principal,
    y el SO0801 de N24 recibía «NO hay CUPS confiable». Con la misma guarda: el
    pedazo manda solo si trae su propio renglón («CUPS x - servicio - Valor
    objetado»); en una tabla con el CUPS antes del código, termina con el CUPS del
    renglón siguiente. Lo usa también el freno de MP-13 (`glosa_service`), para
    ubicar en Y: el soporte de la sección con su propio CUPS (28-10-2026).
    """
    if not tramo:
        return ""
    if _BLOQUE_DEL_LOTE.search(tramo):
        servicios = {m.group(1).strip().upper() for m in _SERVICIO_DEL_BLOQUE.finditer(tramo)}
        return servicios.pop() if len(servicios) == 1 else ""
    try:
        from app.utils.parsers_glosa import (
            _extraer_cups_servicio as _cups_del_pedazo,
            _servicio_del_renglon_del_concepto as _renglon_del_pedazo,
        )

        if _renglon_del_pedazo(tramo):
            return (_cups_del_pedazo(tramo, "") or ("", ""))[0] or ""
    except Exception as e:  # noqa: BLE001 — sin CUPS, como antes
        logger.debug(f"[MULTI-CODIGO] CUPS del pedazo no leído: {e}")
    return ""


#: Lo que `_seccion_la_regla_y_el_cierre` le devuelve a `_generar_seccion_codigo`.
_SALIDAS_DE_SECCION_3 = (
    "nota_qg",
    "texto",
)


async def _seccion_la_regla_y_el_cierre(
    *,
    _hechos,
    _limpio,
    _modelo_forzado,
    _regla,
    _sin_soporte_alguno,
    _tramo,
    _valor_sec,
    clausulas,
    codigo,
    contexto_pdf,
    correcciones,
    eps,
    es_extemporanea,
    es_ratificacion,
    proveedores_disponibles,
    resultado,
    servicio,
    system_prompt,
    texto_glosa,
    user_prompt,
    afirma_soportes=_NO_EXISTE,
    construir_instruccion_retry=_NO_EXISTE,
    correccion=_NO_EXISTE,
    e=_NO_EXISTE,
    segundo=_NO_EXISTE,
    texto=_NO_EXISTE,
) -> dict:
    """La sección de un código adicional, 3 de 3: el segundo intento por la regla de la
    causal, el texto saneado y la nota del control de calidad.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_generar_seccion_codigo`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `_generar_seccion_codigo` lee después.
    """
    # Lo que no existía en `_generar_seccion_codigo` tampoco existe aquí.
    if afirma_soportes is _NO_EXISTE:
        del afirma_soportes
    if construir_instruccion_retry is _NO_EXISTE:
        del construir_instruccion_retry
    if correccion is _NO_EXISTE:
        del correccion
    if e is _NO_EXISTE:
        del e
    if segundo is _NO_EXISTE:
        del segundo
    if texto is _NO_EXISTE:
        del texto
    # 14-10-2026 (decisión de Yesid del 14-10, «Si lo niega, segundo intento y NO
    # LISTO»; revisión en contra, R-07). La sección que niega el hecho de SU
    # causal quedaba NO LISTO de una vez, sin el segundo intento que sí recibe el
    # código principal. Se pide una vez, con la misma frase y la misma fórmula, y
    # solo se cambia si la nueva ya no lo niega (ni afirma un soporte, si no hay
    # ninguno). Si insiste, el freno del final la deja NO LISTO.
    if _hechos:
        from app.services.hecho_sin_historia_clinica import (
            defecto_del_segundo_intento,
            donde_niega_el_hecho,
        )
        from app.services.validador_dictamen import construir_instruccion_retry

        _glosa_hecho = _tramo or texto_glosa

        def _niega(dictamen_final: str):
            return donde_niega_el_hecho(
                re.sub(r"<[^>]+>", " ", _limpio(dictamen_final)), _hechos, _glosa_hecho, [codigo]
            )

        _m_hecho = _niega(resultado.dictamen_final)
        if _m_hecho:
            logger.warning(
                f"[MULTI-CODIGO] {codigo}: la sección niega el hecho que afirma la entidad sin "
                "la historia clínica — se le pide corregirlo"
            )
            correccion = construir_instruccion_retry(
                [defecto_del_segundo_intento(_hechos, _m_hecho, _glosa_hecho, eps)]
            )
            try:
                segundo = await ejecutar_con_quality_gate(
                    servicio=servicio,
                    eps=eps,
                    codigo_glosa=codigo,
                    valor_objetado=_valor_sec,
                    texto_glosa=texto_glosa,
                    es_ratificacion=es_ratificacion,
                    es_extemporanea=es_extemporanea,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt + correccion,
                    glosa_id=None,
                    proveedores_disponibles=proveedores_disponibles,
                    clausulas_contrato=clausulas,
                    modelo_override_forzado=_modelo_forzado,
                    contexto_pdf=contexto_pdf or "",
                    origen="varios códigos",
                )
                _vale = (
                    segundo.estado != "RECHAZADO_PRE"
                    and (segundo.dictamen_final or "").strip()
                    and not _niega(segundo.dictamen_final)
                )
                if _vale and _sin_soporte_alguno:
                    from app.services.few_shot_gold import afirma_soportes

                    _vale = not afirma_soportes(_limpio(segundo.dictamen_final))
                if _vale:
                    resultado = segundo
                    logger.info(f"[MULTI-CODIGO] {codigo}: el segundo intento ya no niega el hecho")
                else:
                    logger.warning(
                        f"[MULTI-CODIGO] {codigo}: el segundo intento sigue negando el hecho; se "
                        "queda el primero"
                    )
            except Exception as e:  # noqa: BLE001 — se queda la primera, como antes
                logger.warning(f"[MULTI-CODIGO] {codigo}: segundo intento falló: {e}")

    # 12-11-2026 (batería «al límite», segunda corrida, L086) — MG-01, TAMBIÉN EN LA
    # SECCIÓN. La sección de la causal de cantidades recibió la regla del caso y aun
    # así escribió «…SIN QUE EXISTAN INCONSISTENCIAS EN LAS CANTIDADES», sin la
    # fórmula; el escrito salió LISTO. Al código principal se le pide un segundo
    # intento cuando niega o cuando no trae la fórmula (09-10 y 11-11-2026); a la
    # sección no se lo pedía nadie. Es la misma comprobación, con las mismas
    # palabras (`defecto_del_caso_que_decide_el_auditor`): se pide una vez, y solo
    # se cambia si la nueva queda mejor (deja de negar, o trae la fórmula) y no
    # afirma un soporte ni niega el hecho de esta causal. Si insiste en negar, el
    # freno del final la deja NO LISTO. Como en el principal, solo sin soportes
    # leídos. Y solo cuando la regla es de ESTA causal: con su pedazo de la glosa,
    # o sin él si es la causal de cantidades. Si la glosa no se pudo partir, el
    # cobro doble puede ser de otra causal, y a esta no se le insiste.
    _la_regla_es_de_esta_causal = bool(_tramo)
    if _regla and not _tramo:
        from app.services.glosa_service import _cobro_doble_concreto

        _la_regla_es_de_esta_causal = not _cobro_doble_concreto(texto_glosa)
    if _regla and _la_regla_es_de_esta_causal and not (contexto_pdf or "").strip():
        from app.services.glosa_service import defecto_del_caso_que_decide_el_auditor
        from app.services.validador_dictamen import construir_instruccion_retry

        _que_tan_grave = {"niega_lo_que_decide_el_auditor": 2, "falta_la_formula_del_caso": 1}

        def _defecto_mg01(dictamen_final: str) -> dict | None:
            return defecto_del_caso_que_decide_el_auditor(
                _tramo or texto_glosa,
                codigo,
                _limpio(dictamen_final),
                la_glosa_entera_de_varias_causales=not _tramo,
            )

        _d_mg01 = _defecto_mg01(resultado.dictamen_final)
        if _d_mg01:
            logger.warning(
                f"[MULTI-CODIGO] {codigo}: {_d_mg01['regla']} en la sección — se le pide corregirlo"
            )
            correccion = construir_instruccion_retry([_d_mg01])
            try:
                segundo = await ejecutar_con_quality_gate(
                    servicio=servicio,
                    eps=eps,
                    codigo_glosa=codigo,
                    valor_objetado=_valor_sec,
                    texto_glosa=texto_glosa,
                    es_ratificacion=es_ratificacion,
                    es_extemporanea=es_extemporanea,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt + correccion,
                    glosa_id=None,
                    proveedores_disponibles=proveedores_disponibles,
                    clausulas_contrato=clausulas,
                    modelo_override_forzado=_modelo_forzado,
                    contexto_pdf=contexto_pdf or "",
                    origen="varios códigos",
                )
                _vale = segundo.estado != "RECHAZADO_PRE" and bool(
                    (segundo.dictamen_final or "").strip()
                )
                if _vale:
                    _d_segundo = _defecto_mg01(segundo.dictamen_final)
                    _vale = (
                        _que_tan_grave.get((_d_segundo or {}).get("regla"), 0)
                        < _que_tan_grave[_d_mg01["regla"]]
                    )
                if _vale and _sin_soporte_alguno:
                    from app.services.few_shot_gold import afirma_soportes

                    _vale = not afirma_soportes(_limpio(segundo.dictamen_final))
                if _vale and _hechos:
                    from app.services.hecho_sin_historia_clinica import donde_niega_el_hecho

                    _vale = not donde_niega_el_hecho(
                        re.sub(r"<[^>]+>", " ", _limpio(segundo.dictamen_final)),
                        _hechos,
                        _tramo or texto_glosa,
                        [codigo],
                    )
                if _vale:
                    resultado = segundo
                    logger.info(f"[MULTI-CODIGO] {codigo}: el segundo intento quedó mejor")
                else:
                    logger.warning(
                        f"[MULTI-CODIGO] {codigo}: el segundo intento no quedó mejor; se "
                        "queda el primero"
                    )
            except Exception as e:  # noqa: BLE001 — se queda la primera, como antes
                logger.warning(f"[MULTI-CODIGO] {codigo}: segundo intento falló: {e}")

    texto = _sanitizar_argumento(
        resultado.dictamen_final,
        eps=eps,
        es_ratificacion=es_ratificacion,
        es_extemporanea=es_extemporanea,
        codigo=codigo,
        valor_objetado=_valor_sec,
    )
    texto = _corregir_palabras_de_la_seccion(texto, codigo, correcciones)
    texto = texto.replace("\n", "<br/>").replace("*", "")

    nota_qg = ""
    if resultado.estado != "APROBADO":
        # Mejor intento del QG (ESCALAR_HUMANO): se entrega con banner de
        # revisión — preferible a perder el bloque, pero el gestor decide.
        # F6 (02-12-2026): con QUALITY_GATE_ENABLED encendido, el aviso lleva la
        # marca del freno y todo el escrito queda NO LISTO, como en el código
        # principal («si el refinamiento falla, sale NO LISTO con el motivo»).
        # Apagada, el aviso de siempre, que no frena.
        from app.services.quality_gate_adapter import (
            es_quality_gate_activo,
            nota_de_seccion_no_aprobada,
        )

        if es_quality_gate_activo():
            nota_qg = nota_de_seccion_no_aprobada(codigo, resultado)
        else:
            nota_qg = _nota_revision_qg_html(resultado.score_final)

    logger.info(
        f"[MULTI-CODIGO] {codigo}: sección generada "
        f"(estado={resultado.estado}, score={resultado.score_final}, "
        f"modelo={resultado.modelo_final})"
    )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_SECCION_3}


#: Lo que `_seccion_sin_soporte_y_los_hechos` le devuelve a `_generar_seccion_codigo`.
_SALIDAS_DE_SECCION_2 = (
    "_limpio",
    "resultado",
    "afirma_soportes",
    "construir_instruccion_retry",
    "correccion",
    "e",
    "segundo",
)


async def _seccion_sin_soporte_y_los_hechos(
    *,
    _documento,
    _modelo_forzado,
    _regla,
    _sin_soporte_alguno,
    _valor_sec,
    clausulas,
    codigo,
    como_ofrecer_el_soporte,
    contexto_pdf,
    eps,
    es_extemporanea,
    es_ratificacion,
    proveedores_disponibles,
    resultado,
    servicio,
    system_prompt,
    texto_glosa,
    user_prompt,
    e=_NO_EXISTE,
) -> dict:
    """La sección de un código adicional, 2 de 3: el segundo intento cuando no hay soporte
    alguno y cuando se afirman hechos sin respaldo.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_generar_seccion_codigo`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `_generar_seccion_codigo` lee después.
    """
    # Lo que no existía en `_generar_seccion_codigo` tampoco existe aquí.
    if e is _NO_EXISTE:
        del e

    # 09-10-2026 (batería 1775d4c6, N24-1 y N24-2) — EL SEGUNDO INTENTO, TAMBIÉN
    # AQUÍ. Sin ningún soporte leído, la sección que dice que un documento está en
    # el expediente deja todo el escrito NO LISTO (decisión de Yesid del 09-10), y
    # el código principal se lo pide corregir a la IA pero las secciones no: en
    # N24 la radiografía «INTEGRADA EN EL EXPEDIENTE INSTITUCIONAL» salió así en
    # las tres vueltas con «Segundo intento: no se pidió». Se pide una vez, y solo
    # se cambia si la nueva ya no lo afirma. Se mira el texto ya limpio, el que
    # va al papel (revisión del 09-10): un «SE ANEXAN…» que la limpieza corta
    # después de la petición no vale otra llamada a la IA.
    def _limpio(dictamen_final: str) -> str:
        return _sanitizar_argumento(
            dictamen_final,
            eps=eps,
            es_ratificacion=es_ratificacion,
            es_extemporanea=es_extemporanea,
            codigo=codigo,
            valor_objetado=_valor_sec,
        )

    if _sin_soporte_alguno:
        from app.services.few_shot_gold import afirma_soportes
        from app.services.validador_dictamen import construir_instruccion_retry

        if afirma_soportes(_limpio(resultado.dictamen_final)):
            logger.warning(
                f"[MULTI-CODIGO] {codigo}: la sección afirma soportes sin ninguno a la "
                "vista — se le pide corregirlo"
            )
            correccion = construir_instruccion_retry(
                [
                    {
                        "regla": "afirma_soportes_sin_soportes",
                        "mensaje": (
                            "El escrito dice que un soporte está en el expediente o que se "
                            "adjuntó, y a este análisis no se le adjuntó ningún soporte."
                        ),
                        "sugerencia": (
                            "No digas que un documento está, reposa, consta o se adjuntó: "
                            "nadie lo ha visto. Contesta con lo que sí está en el caso y "
                            + como_ofrecer_el_soporte(bool(_regla), _documento)
                            + "."
                        ),
                    }
                ]
            )
            try:
                segundo = await ejecutar_con_quality_gate(
                    servicio=servicio,
                    eps=eps,
                    codigo_glosa=codigo,
                    valor_objetado=_valor_sec,
                    texto_glosa=texto_glosa,
                    es_ratificacion=es_ratificacion,
                    es_extemporanea=es_extemporanea,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt + correccion,
                    glosa_id=None,
                    proveedores_disponibles=proveedores_disponibles,
                    clausulas_contrato=clausulas,
                    modelo_override_forzado=_modelo_forzado,
                    contexto_pdf=contexto_pdf or "",
                    origen="varios códigos",
                )
                if (
                    segundo.estado != "RECHAZADO_PRE"
                    and (segundo.dictamen_final or "").strip()
                    and not afirma_soportes(_limpio(segundo.dictamen_final))
                ):
                    resultado = segundo
                    logger.info(f"[MULTI-CODIGO] {codigo}: el segundo intento quitó la afirmación")
                else:
                    logger.warning(
                        f"[MULTI-CODIGO] {codigo}: el segundo intento no la quitó; se queda "
                        "el primero"
                    )
            except Exception as e:  # noqa: BLE001 — se queda la primera, como antes
                logger.warning(f"[MULTI-CODIGO] {codigo}: segundo intento falló: {e}")
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_SECCION_2}


#: Lo que `_seccion_el_pedido_a_la_ia` le devuelve a `_generar_seccion_codigo`.
_SALIDAS_DE_SECCION_1 = (
    "_documento",
    "_hechos",
    "_modelo_forzado",
    "_regla",
    "_sin_soporte_alguno",
    "_tramo",
    "_valor_sec",
    "clausulas",
    "como_ofrecer_el_soporte",
    "system_prompt",
    "user_prompt",
    "e",
)


def _seccion_el_pedido_a_la_ia(
    *,
    codigo,
    codigo_principal,
    con_regla_del_auditor,
    contexto_pdf,
    dias_habiles,
    eps,
    es_extemporanea,
    fecha_hecho,
    numero_factura,
    numero_radicado,
    primer_dia_del_servicio,
    servicio,
    texto_glosa,
    todos_los_codigos,
    tono,
    valor_objetado,
) -> dict:
    """La sección de un código adicional, 1 de 3: el reparto de la glosa, la regla del
    auditor, el pedido a la IA (system y user) y la complejidad.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `_generar_seccion_codigo`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `_generar_seccion_codigo` lee después.
    """
    from app.services.glosa_ia_prompts import (
        build_user_prompt,
        como_ofrecer_el_soporte,  # noqa: F401 (sale del tramo por _SALIDAS_DE_SECCION_1)
        get_system_prompt,
    )

    # El valor de ESTE código, si el texto lo dice sin ambigüedad. Si no, se
    # queda el de siempre (el de toda la glosa): no se inventa un reparto.
    _reparto = valores_por_codigo(texto_glosa, todos_los_codigos)
    _valor_sec = _reparto.get(codigo) or valor_objetado
    if _reparto.get(codigo) and _reparto[codigo] != valor_objetado:
        logger.info(
            f"[MULTI-CODIGO] {codigo}: el texto le atribuye {_reparto[codigo]} "
            f"(el valor global de la glosa es {valor_objetado})"
        )

    # El pedazo de la glosa que le toca a ESTE código ("" si no se sabe dónde
    # termina): de ahí salen su regla, su documento y su CUPS.
    _tramo = ""
    try:
        _tramo = tramo_del_codigo(texto_glosa, codigo, todos_los_codigos)
    except Exception as e:  # noqa: BLE001 — sin pedazo, la glosa entera, como antes
        logger.debug(f"[MULTI-CODIGO] {codigo}: pedazo de la glosa no leído: {e}")

    # 09-10-2026 (revisión de la batería 1775d4c6): el cobro doble o la
    # diferencia de cantidades que precisa la entidad en ESTA causal va en su
    # sección, con la misma regla que recibe el código principal. 13-10-2026
    # (batería 9c39ebc3, EF-5): se calcula antes del system prompt, que con ella
    # deja de pedir que se le cargue la prueba a la entidad.
    _regla = ""
    if con_regla_del_auditor:
        try:
            from app.services.glosa_service import regla_del_caso_que_decide_el_auditor

            # 12-11-2026: sin su pedazo, la diferencia de cantidades dicha de otra
            # forma puede ser de otra causal; ahí la regla va solo a la de cantidades.
            _regla = regla_del_caso_que_decide_el_auditor(
                _tramo or texto_glosa, codigo, la_glosa_entera_de_varias_causales=not _tramo
            )
        except Exception as e:  # noqa: BLE001 — sin la regla la sección sale como antes
            logger.debug(f"[MULTI-CODIGO] {codigo}: regla del caso no calculada: {e}")
    # 14-10-2026 (decisión de Yesid del 14-10, batería b5dd0fd1, H08 y N09-B): el
    # hecho que la entidad afirma en ESTA causal y que no se puede desmentir sin
    # la historia clínica, con la misma regla del código principal. Esta sección
    # solo lee el texto de los soportes. Revisión en contra del 14-10 (R-04):
    # con solo la factura o el RIPS leídos, tampoco tiene la historia clínica.
    _hechos: list[str] = []
    _regla_hecho = ""
    if con_regla_del_auditor:
        try:
            from app.services.hecho_sin_historia_clinica import (
                hechos_del_caso,
                historia_a_la_vista,
                regla_para_la_ia,
            )

            if not historia_a_la_vista(contexto_pdf or ""):
                _hechos = hechos_del_caso(_tramo or texto_glosa, [codigo], eps)
            _regla_hecho = regla_para_la_ia(_tramo or texto_glosa, _hechos, eps) if _hechos else ""
        except Exception as e:  # noqa: BLE001 — sin la regla la sección sale como antes
            logger.debug(f"[MULTI-CODIGO] {codigo}: hecho sin historia clínica no leído: {e}")
    # 13-10-2026 (batería 9c39ebc3, BB-4, N24-1): el documento que la entidad ya
    # nombró en ESTA causal. Solo de su pedazo: el de otra causal es otro.
    _documento = ""
    if _tramo:
        try:
            from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

            _documento = documento_que_ya_preciso(_tramo)
        except Exception as e:  # noqa: BLE001 — sin el documento, como antes
            logger.debug(f"[MULTI-CODIGO] {codigo}: documento no leído: {e}")
    _cups_sec = cups_del_tramo(_tramo)

    prefijo = codigo[:2].upper()
    system_prompt = get_system_prompt(
        prefijo=prefijo,
        eps=eps,
        fecha_hecho=fecha_hecho,
        regla_del_caso=bool(_regla),
        documento_que_precisa=_documento,
        # P-61 (09-12-2026): el mismo texto que recibe el user prompt.
        texto_glosa=texto_glosa,
    )
    # 30-09-2026 (GL-4683) — si la factura no tiene ningún soporte a la vista,
    # este código también lo sabe (ver `anexos_soportes.aviso_de_expediente_vacio`).
    # Esta sección no lleva PDF para lectura directa: solo cuenta el texto.
    _aviso_vacio = ""
    try:
        from app.services.anexos_soportes import aviso_de_expediente_vacio

        _aviso_vacio = aviso_de_expediente_vacio(
            str(numero_factura or ""),
            hay_documentos=bool((contexto_pdf or "").strip()),
            regla_del_caso=bool(_regla),
            documento_que_precisa=_documento,
        )
        if _aviso_vacio:
            system_prompt = system_prompt + "\n\n" + _aviso_vacio
    except Exception as e:  # noqa: BLE001 — sin el aviso la sección sale como antes
        logger.debug(f"[MULTI-CODIGO] {codigo}: aviso de expediente vacío no inyectado: {e}")

    # 09-10-2026 (revisión de la batería 1775d4c6): el mismo «sin soportes» del
    # código principal: ni texto leído ni archivo conocido en el servidor.
    _en_el_servidor = False
    if not (contexto_pdf or "").strip():
        try:
            from app.services.anexos_soportes import el_servidor_tiene_soportes

            _en_el_servidor = el_servidor_tiene_soportes(numero_factura)
        except Exception as e:  # noqa: BLE001 — sin índice no se sabe de ninguno
            logger.debug(f"[MULTI-CODIGO] {codigo}: servidor no consultado: {e}")
    _sin_soporte_alguno = not (contexto_pdf or "").strip() and not _en_el_servidor

    # La regla del caso (calculada arriba), en el mismo lugar de siempre.
    if _regla:
        system_prompt = system_prompt + "\n\n" + _regla
    if _regla_hecho:
        # R-08: y sin el «pago del 100 %» de la ARL que empuja a negarlo.
        from app.services.hecho_sin_historia_clinica import con_la_regla

        system_prompt = con_la_regla(system_prompt, _tramo or texto_glosa, _hechos, eps)

    # Cláusulas literales del contrato filtradas por la familia del código
    # ADICIONAL (no la del principal) — el QG también las necesita para no
    # marcar como "fabricado" un contrato real citado.
    clausulas: list[dict] = []
    try:
        from app.services.glosa_ia_prompts import get_clausulas_para_glosa

        clausulas = get_clausulas_para_glosa(eps=eps, codigo_glosa=codigo, max_clausulas=5)
    except Exception as e:
        logger.debug(f"[MULTI-CODIGO] clausulas no disponibles para {codigo}: {e}")

    # contexto_pdf recortado a presupuesto "simple" (2000 chars, mismo tope
    # de build_user_prompt para casos de baja complejidad): la sección
    # adicional es complementaria — mandarle 40K chars de PDF a cada código
    # extra triplicaría el costo del análisis sin mejorar el bloque.
    user_prompt = build_user_prompt(
        texto_glosa=texto_glosa,
        contexto_pdf=(contexto_pdf or "")[:2000],
        codigo=codigo,
        eps=eps,
        numero_factura=numero_factura,
        numero_radicado=numero_radicado,
        dias_habiles=dias_habiles,
        es_extemporanea=es_extemporanea,
        valor_objetado=_valor_sec,
        tono=tono,
        clausulas_contrato=clausulas,
        sin_soportes=bool(_aviso_vacio),
        soportes_en_el_servidor=_en_el_servidor,
        cups_verificado=_cups_sec or None,
        regla_del_caso=bool(_regla),
        documento_que_precisa=_documento,
        hecho_sin_historia=bool(_regla_hecho),
        # La misma fecha del servicio del código principal: con ella, el mismo
        # contrato (o la misma nota de que no regía) en las dos secciones.
        fecha_hecho=fecha_hecho,
        primer_dia_del_servicio=primer_dia_del_servicio,
    ) + construir_bloque_instruccion_adicional(
        codigo=codigo,
        codigo_principal=codigo_principal,
        todos_los_codigos=todos_los_codigos,
        valor_objetado=_valor_sec,
        valor_es_del_codigo=bool(_reparto.get(codigo)),
    )

    # SIEMPRE vía Quality Gate (no gateado por QUALITY_GATE_ENABLED): cada
    # bloque adicional es una llamada IA nueva sin el resto de guard-rails
    # del flujo principal (R-CEREBRO, auto-crítica), así que el pre/post-
    # validator es su única defensa contra valores/contratos fabricados.
    #
    # Ronda 17 (26-jun-2026): re-evaluar complejidad para cada código
    # adicional. Antes el R-CEREBRO #5 corría solo sobre el código
    # principal, así que un caso Cart-T multi-código tenía el principal
    # en Claude y los adicionales en Llama (= alucina justo en estos
    # casos). Ahora cada sección detecta complejidad y propaga override.
    num_pdfs_route = (contexto_pdf or "").count("═══ DOCUMENTO:")
    try:
        from app.services.auto_pilot_decision import _parse_valor as _pval

        valor_num = int(_pval(valor_objetado)) if valor_objetado else 0
    except Exception:
        valor_num = 0
    _complejidad = detectar_complejidad_critica(
        valor=valor_num,
        num_pdfs=num_pdfs_route,
        num_codigos=len(todos_los_codigos),
        texto_glosa=texto_glosa,
        contexto_pdf=contexto_pdf or "",
    )
    _modelo_forzado = None
    if _complejidad.es_complejo and getattr(servicio, "anthropic_key", None):
        _modelo_forzado = getattr(servicio, "anthropic_model", None) or "claude-sonnet-5"
        logger.warning(
            f"[MULTI-CODIGO] {codigo}: FORZANDO ANTHROPIC en sección adicional "
            f"({', '.join(_complejidad.motivos)}) — modelo={_modelo_forzado}"
        )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_SECCION_1}


async def _generar_seccion_codigo(
    *,
    servicio,
    codigo: str,
    codigo_principal: str,
    todos_los_codigos: list[str],
    texto_glosa: str,
    eps: str,
    valor_objetado: str,
    contexto_pdf: str,
    numero_factura: str | None,
    numero_radicado: str | None,
    dias_habiles: int | None,
    es_extemporanea: bool,
    es_ratificacion: bool,
    tono: str,
    proveedores_disponibles: set[str],
    con_regla_del_auditor: bool = False,
    fecha_hecho=None,
    correcciones: list[str] | None = None,
    primer_dia_del_servicio=None,
) -> str | None:
    """Genera el HTML de la sección de UN código adicional.

    `primer_dia_del_servicio` (25-11-2026, tarea 52): el del RIPS, el mismo del
    código principal. Con él la sección no recibe para citar la cláusula que nombra
    una norma que ya no regía (`glosa_ia_prompts.clausulas_que_se_pueden_citar`).

    `correcciones` (12-11-2026): la lista de «lo que el motor corrigió» del
    escrito. Aquí se le anotan las palabras mal escritas que se arreglaron en
    esta sección.

    `fecha_hecho` (13-10-2026, batería 9c39ebc3): la fecha del servicio con que
    se armó el código principal. Decide qué contrato regía (`get_contrato`); sin
    ella la sección tomaba la de hoy y podía decir «FALTA LA FECHA» o nombrar un
    contrato distinto del de la sección principal, en el mismo escrito.

    Devuelve None si el bloque no pudo producirse (QG sin dictamen) —
    el caller lo anota como fallido. Las excepciones suben al caller,
    que también las trata como fallo del bloque (nunca del principal).
    """
    # Mismo seam del flujo principal: si existe plantilla curada para el
    # código, se usa directa (0 tokens) en vez de llamar a la IA.
    from app.services.glosa_service import _suavizar_tono, obtener_plantilla_por_codigo

    plantilla = obtener_plantilla_por_codigo(codigo)
    if plantilla:
        texto = _suavizar_tono(plantilla["plantilla"])
        texto = texto.replace("\n", "<br/>").replace("*", "")
        logger.info(f"[MULTI-CODIGO] {codigo}: plantilla curada usada (0 tokens)")
        return _wrap_seccion_html(codigo, texto)

    # Fase 2b: movido tal cual a `_seccion_el_pedido_a_la_ia`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _seccion_1 = _seccion_el_pedido_a_la_ia(
        codigo=codigo,
        codigo_principal=codigo_principal,
        con_regla_del_auditor=con_regla_del_auditor,
        contexto_pdf=contexto_pdf,
        dias_habiles=dias_habiles,
        eps=eps,
        es_extemporanea=es_extemporanea,
        fecha_hecho=fecha_hecho,
        numero_factura=numero_factura,
        numero_radicado=numero_radicado,
        primer_dia_del_servicio=primer_dia_del_servicio,
        servicio=servicio,
        texto_glosa=texto_glosa,
        todos_los_codigos=todos_los_codigos,
        tono=tono,
        valor_objetado=valor_objetado,
    )
    _documento = _seccion_1["_documento"]
    _hechos = _seccion_1["_hechos"]
    _modelo_forzado = _seccion_1["_modelo_forzado"]
    _regla = _seccion_1["_regla"]
    _sin_soporte_alguno = _seccion_1["_sin_soporte_alguno"]
    _tramo = _seccion_1["_tramo"]
    _valor_sec = _seccion_1["_valor_sec"]
    clausulas = _seccion_1["clausulas"]
    como_ofrecer_el_soporte = _seccion_1["como_ofrecer_el_soporte"]
    system_prompt = _seccion_1["system_prompt"]
    user_prompt = _seccion_1["user_prompt"]
    if _seccion_1["e"] is not _NO_EXISTE:
        e = _seccion_1["e"]

    resultado = await ejecutar_con_quality_gate(
        servicio=servicio,
        eps=eps,
        codigo_glosa=codigo,
        valor_objetado=_valor_sec,
        texto_glosa=texto_glosa,
        es_ratificacion=es_ratificacion,
        es_extemporanea=es_extemporanea,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        glosa_id=None,
        proveedores_disponibles=proveedores_disponibles,
        clausulas_contrato=clausulas,
        modelo_override_forzado=_modelo_forzado,
        contexto_pdf=contexto_pdf or "",
        origen="varios códigos",
    )
    try:
        registrar_estadistica_qg(resultado)
    except Exception:
        pass  # adorno: la estadística del control de calidad es para el tablero; el dictamen sigue

    if resultado.estado == "RECHAZADO_PRE" or not (resultado.dictamen_final or "").strip():
        logger.warning(
            f"[MULTI-CODIGO] {codigo}: QG sin dictamen utilizable "
            f"(estado={resultado.estado}) — bloque marcado para respuesta manual."
        )
        return None

    # Fase 2b: movido tal cual a `_seccion_sin_soporte_y_los_hechos`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _seccion_2 = await _seccion_sin_soporte_y_los_hechos(
        _documento=_documento,
        _modelo_forzado=_modelo_forzado,
        _regla=_regla,
        _sin_soporte_alguno=_sin_soporte_alguno,
        _valor_sec=_valor_sec,
        clausulas=clausulas,
        codigo=codigo,
        como_ofrecer_el_soporte=como_ofrecer_el_soporte,
        contexto_pdf=contexto_pdf,
        eps=eps,
        es_extemporanea=es_extemporanea,
        es_ratificacion=es_ratificacion,
        proveedores_disponibles=proveedores_disponibles,
        resultado=resultado,
        servicio=servicio,
        system_prompt=system_prompt,
        texto_glosa=texto_glosa,
        user_prompt=user_prompt,
        e=locals().get("e", _NO_EXISTE),
    )
    _limpio = _seccion_2["_limpio"]
    resultado = _seccion_2["resultado"]
    if _seccion_2["afirma_soportes"] is not _NO_EXISTE:
        afirma_soportes = _seccion_2["afirma_soportes"]
    if _seccion_2["construir_instruccion_retry"] is not _NO_EXISTE:
        construir_instruccion_retry = _seccion_2["construir_instruccion_retry"]
    if _seccion_2["correccion"] is not _NO_EXISTE:
        correccion = _seccion_2["correccion"]
    if _seccion_2["e"] is not _NO_EXISTE:
        e = _seccion_2["e"]
    if _seccion_2["segundo"] is not _NO_EXISTE:
        segundo = _seccion_2["segundo"]

    # Fase 2b: movido tal cual a `_seccion_la_regla_y_el_cierre`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _seccion_3 = await _seccion_la_regla_y_el_cierre(
        _hechos=_hechos,
        _limpio=_limpio,
        _modelo_forzado=_modelo_forzado,
        _regla=_regla,
        _sin_soporte_alguno=_sin_soporte_alguno,
        _tramo=_tramo,
        _valor_sec=_valor_sec,
        clausulas=clausulas,
        codigo=codigo,
        contexto_pdf=contexto_pdf,
        correcciones=correcciones,
        eps=eps,
        es_extemporanea=es_extemporanea,
        es_ratificacion=es_ratificacion,
        proveedores_disponibles=proveedores_disponibles,
        resultado=resultado,
        servicio=servicio,
        system_prompt=system_prompt,
        texto_glosa=texto_glosa,
        user_prompt=user_prompt,
        afirma_soportes=locals().get("afirma_soportes", _NO_EXISTE),
        construir_instruccion_retry=locals().get("construir_instruccion_retry", _NO_EXISTE),
        correccion=locals().get("correccion", _NO_EXISTE),
        e=locals().get("e", _NO_EXISTE),
        segundo=locals().get("segundo", _NO_EXISTE),
        texto=locals().get("texto", _NO_EXISTE),
    )
    nota_qg = _seccion_3["nota_qg"]
    texto = _seccion_3["texto"]
    return _wrap_seccion_html(codigo, texto, nota_qg)


def _seccion_de_factura_de_compra(
    codigo: str, texto_glosa: str, fecha, numero_factura, fecha_limite, eps: str | None = None
) -> str | None:
    """La sección del texto del 17-09 con sus avisos de NO LISTO, o None."""
    from html import escape

    try:
        from app.services import factura_de_compra as fdc

        r = fdc.respuesta_para_el_codigo(
            texto_glosa, codigo, fecha, numero_factura, fecha_limite, eps
        )
    except Exception as e:  # noqa: BLE001 — sin el texto fijo, escribe la IA como antes
        logger.warning(f"[MULTI-CODIGO] {codigo}: texto de factura de compra no evaluado: {e}")
        return None
    if not r or not r.get("argumento"):
        return None
    avisos = fdc.avisos_del_texto(r)
    logger.info(f"[MULTI-CODIGO] {codigo}: texto del 17-09 ({r.get('tipo')}), sin la IA")
    return _wrap_seccion_html(codigo, escape(r["argumento"]) + ("\n\n" + avisos if avisos else ""))


def _seccion_del_cobro_doble_o_las_cantidades(
    codigo: str,
    texto_glosa: str,
    todos_los_codigos: list[str],
    *,
    eps: str,
    valor_objetado: str,
    numero_factura: str | None,
) -> str | None:
    """La sección del cobro doble o de la diferencia de cantidades, armada por el motor
    (MG-21, 17-11-2026), o None si le toca a la IA. Las mismas condiciones que el código
    principal; las de la defensa, sin «Valor aceptado» y sin soportes leídos, las mira
    quien la llama."""
    from html import escape

    try:
        from app.services import cobro_doble_y_cantidades as cdc

        if not cdc.habilitado():
            return None
        tramo = tramo_del_codigo(texto_glosa, codigo, todos_los_codigos)
        texto = cdc.escrito(
            tramo or texto_glosa,
            codigo,
            eps=eps,
            valor_objetado=valores_por_codigo(texto_glosa, todos_los_codigos).get(codigo)
            or valor_objetado,
            numero_factura=numero_factura or "",
            texto_contextual=texto_glosa,
            la_glosa_entera_de_varias_causales=not tramo,
        )
    except Exception as e:  # noqa: BLE001 — sin el texto del motor, escribe la IA como antes
        logger.warning(f"[MULTI-CODIGO] {codigo}: el motor no armó la sección (MG-21): {e}")
        return None
    if not texto:
        return None
    logger.info(f"[MULTI-CODIGO] {codigo}: sección armada por el motor, sin la IA (MG-21)")
    return _wrap_seccion_html(codigo, escape(texto))


async def generar_secciones_adicionales(
    *,
    servicio,
    codigos: list[str],
    codigo_principal: str,
    todos_los_codigos: list[str],
    texto_glosa: str,
    eps: str,
    valor_objetado: str,
    contexto_pdf: str = "",
    numero_factura: str | None = None,
    numero_radicado: str | None = None,
    dias_habiles: int | None = 0,
    es_extemporanea: bool = False,
    es_ratificacion: bool = False,
    tono: str = "conciliador",
    proveedores_disponibles: set[str] | None = None,
    con_regla_del_auditor: bool = False,
    fecha_hecho=None,
    fecha_del_anexo=None,
    fecha_limite=None,
    correcciones: list[str] | None = None,
    primer_dia_del_servicio=None,
) -> tuple[str, list[str]]:
    """Genera las secciones HTML de todos los códigos adicionales.

    `correcciones` (12-11-2026): si se da, ahí se anota lo que el motor corrigió
    en cada sección (las palabras mal escritas), para que el auditor lo vea.

    03-11-2026: la sección de un código cuyos renglones echan TODOS de menos la
    factura de compra la escribe el motor con el texto del 17-09
    (`factura_de_compra.respuesta_para_el_codigo`), no la IA. `fecha_del_anexo`
    y `fecha_limite` son las mismas que usa el dictamen principal para ese texto.

    Returns:
        (html_concatenado_de_secciones, codigos_fallidos). Un fallo en un
        código NO aborta los demás ni propaga al caller — el contrato con
        analizar() es que el dictamen principal jamás se pierde por culpa
        de un bloque adicional.
    """
    secciones: list[str] = []
    fallidos: list[str] = []
    for codigo in codigos:
        fija = _seccion_de_factura_de_compra(
            codigo, texto_glosa, fecha_del_anexo, numero_factura, fecha_limite, eps
        )
        if fija:
            secciones.append(fija)
            continue
        # 17-11-2026 (MG-21): la causal del cobro doble o de la diferencia de
        # cantidades la arma el motor, en una defensa sin «Valor aceptado»
        # (`con_regla_del_auditor`), sin texto fijo del auditor y sin soportes leídos.
        if (
            con_regla_del_auditor
            and not es_extemporanea
            and not es_ratificacion
            and not (contexto_pdf or "").strip()
        ):
            fija = _seccion_del_cobro_doble_o_las_cantidades(
                codigo,
                texto_glosa,
                todos_los_codigos,
                eps=eps,
                valor_objetado=valor_objetado,
                numero_factura=numero_factura,
            )
            if fija:
                secciones.append(fija)
                continue
        try:
            seccion = await _generar_seccion_codigo(
                servicio=servicio,
                codigo=codigo,
                codigo_principal=codigo_principal,
                todos_los_codigos=todos_los_codigos,
                texto_glosa=texto_glosa,
                eps=eps,
                valor_objetado=valor_objetado,
                contexto_pdf=contexto_pdf,
                numero_factura=numero_factura,
                numero_radicado=numero_radicado,
                dias_habiles=dias_habiles,
                es_extemporanea=es_extemporanea,
                es_ratificacion=es_ratificacion,
                tono=tono,
                proveedores_disponibles=proveedores_disponibles or set(),
                con_regla_del_auditor=con_regla_del_auditor,
                fecha_hecho=fecha_hecho,
                correcciones=correcciones,
                primer_dia_del_servicio=primer_dia_del_servicio,
            )
        except Exception as e:
            logger.warning(f"[MULTI-CODIGO] {codigo}: falló la sección adicional: {e}")
            seccion = None
        if seccion:
            secciones.append(seccion)
        else:
            fallidos.append(codigo)
    return "".join(secciones), fallidos
