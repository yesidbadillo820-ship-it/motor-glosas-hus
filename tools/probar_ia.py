"""Batería de prueba de la IA: corre casos inventados con el motor del PC y dice en qué falla.

30-09-2026. Lo pidió Yesid: «necesito más ejemplos para probar la IA, hasta el
punto de saber en qué cosas siempre falla». Pegar pantallas una por una no
alcanza para eso: la IA no contesta igual dos veces, así que «siempre» solo se
sabe corriendo cada caso varias veces y contando.

Qué hace:
1. Copia la base del motor a `data\\pruebas_ia\\<corrida>\\` y trabaja SOBRE LA
   COPIA: las glosas de prueba no quedan en la base de verdad ni en las cifras
   del mes. Si no logra apuntar a la copia, no corre nada. Cuando la corrida
   termina completa, la copia se borra (pesa lo que la base, ~0,37 GB); si se
   corta, se deja para seguir donde quedó. Desde el 13-11-2026, al arrancar se
   borran solas las copias de las corridas cortadas con otro código, de
   cualquier día, porque esas ya no se pueden seguir; si hay otra batería
   corriendo, solo se avisa.
2. Corre cada caso de `tools\\bateria_ia_casos.json` con el motor completo (el
   mismo camino de la pantalla «Analizar glosa»), N veces (3 por defecto), cada
   vez con una factura inventada distinta (HUS99…). Simula que la factura no
   tiene soportes en el servidor, que es lo cierto: son facturas inventadas.
3. Revisa cada escrito con chequeos automáticos (ver CHEQUEOS abajo) y anota si
   el motor lo frenó («NO LISTO») o si se habría radicado con el defecto.
4. Deja un Excel con el resumen («falla X de N» por tipo de falla), el resultado
   por caso, el detalle y el texto de cada escrito. Solo lleva casos
   inventados: se puede mandar tal cual.

Uso, en el PC del motor (C:\\motor-glosas\\repo), con la sesión normal:

    doble clic en tools\\PROBAR_IA.cmd              (toda la batería, 3 vueltas)
    .\\tools\\PROBAR_IA.cmd --ensayo                (sin llamar a la IA: prueba que todo corre)
    .\\tools\\PROBAR_IA.cmd --casos B05,B18 --vueltas 5
    .\\tools\\PROBAR_IA.cmd --listar                (muestra los casos y sale)

Se puede cortar con Ctrl+C: al volver a correrlo el mismo día sigue donde
quedó (la corrida se llama como la fecha), siempre que el motor tenga el mismo
código. Si el autodespliegue bajó otro código, la corrida va aparte, en una
carpeta con el commit, y la de antes no se toca: nunca se mezclan escritos de
dos códigos (08-10-2026). Si el autodespliegue baja otro código en plena
corrida, la batería para y avisa. `--nueva` empieza de cero; `--corrida <nombre>` corre
otra vez con el mismo código. (Los .cmd no lo dicen todavía a propósito: Windows
lee el .cmd por posición mientras corre, y cambiarle el largo a mitad de una
corrida le haría leer basura al terminar.)

14-10-2026 (batería b5dd0fd1, SM-07): mientras corre, la batería deja un
candado en `data\\pruebas_ia\\EN_CURSO_<proceso>.txt` y lo renueva cada minuto;
el autodespliegue lo cuenta como «hay gente trabajando» y aplaza el código
nuevo (hasta 3 horas, su techo de siempre). Si la corrida para a medias, el
Excel lo dice arriba del Resumen («CORRIDA A MEDIAS: N de M»), con el motivo y
los casos que no corrieron.

Costo: la batería NO gasta en IA de pago (12-11-2026, G-24). Corre solo con
Groq, que es la capa gratuita con límite por minuto: antes de cargar el motor
deja vacías, en este proceso nada más, las claves de Anthropic y de Gemini. El
motor de la página manda a Claude los casos «complejos» (3 o más códigos, valor
objetado desde $ 10 millones, texto muy largo o una palabra crítica), y la
batería hacía lo mismo sin avisarlo: del 9 al 12 de noviembre la consola de
Anthropic marcó USD 38,38. Con `--con-ia-de-pago` vuelve a correr como la
página; antes de empezar dice cuántos casos irían a Claude y cuánto costaría.
La batería completa son unos 96 análisis, cada uno con 1 a 4 llamadas; con la
pausa entre casos, calcule entre 30 y 90 minutos.
"""

from __future__ import annotations

import argparse
import asyncio
import html as _html
import json
import logging
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dinero import a_numero  # noqa: E402  (lector único de pesos)

RAIZ = Path(__file__).resolve().parents[1]
CASOS = RAIZ / "tools" / "bateria_ia_casos.json"
# 05-10-2026 — la batería NUEVA (casos N01…): escenarios distintos para los
# mismos tipos de error. Se corre con `--bateria 2` (tools\PROBAR_IA_NUEVA.cmd).
CASOS_2 = RAIZ / "tools" / "bateria_ia_casos_2.json"
# 28-10-2026 — la batería de casos SÚPER DIFÍCILES (D01…): cada caso junta dos o
# más trampas a la vez. Se corre con `--bateria 3` (tools\PROBAR_IA_DIFICILES.cmd).
CASOS_3 = RAIZ / "tools" / "bateria_ia_casos_3.json"
# 10-11-2026 — la batería MASIVA (M001…M500): 500 glosas inventadas de todas las
# entidades, armadas por tools/generar_bateria_ia_masiva.py (no se edita a mano).
# Se corre con `--bateria 4` (tools\PROBAR_IA_500.cmd), mejor por tandas:
# `--casos M001-M100`.
CASOS_4 = RAIZ / "tools" / "bateria_ia_casos_4.json"
# 12-11-2026 — la batería «AL LÍMITE» (L001…L100): las glosas más difíciles, cada
# una con dos o más trampas. La arma tools/generar_bateria_ia_limite.py (no se
# edita a mano). Se corre con `--bateria 5` (tools\PROBAR_IA_LIMITE.cmd).
CASOS_5 = RAIZ / "tools" / "bateria_ia_casos_5.json"
BATERIAS = {"1": CASOS, "2": CASOS_2, "3": CASOS_3, "4": CASOS_4, "5": CASOS_5}
CARPETA = RAIZ / "data" / "pruebas_ia"

# ── 12-11-2026 (G-24): LA BATERÍA NO GASTA EN IA DE PAGO SIN UNA ORDEN ────
# Yesid mostró la consola de Anthropic: USD 38,38 en 30 días, casi todo entre
# el 9 y el 12 de noviembre (USD 27,40 el 11), los días de las tandas de la
# batería masiva. La página de verdad explicaba USD 12,99 (127 llamadas en
# `ai_calls`); lo demás no estaba en la base del motor, porque la batería
# trabaja sobre una copia. La causa: el motor, aunque el principal sea Groq,
# manda a Claude Sonnet los casos «complejos» (`routing_complejidad`), y la
# batería corría con las mismas claves de la página. Con cada comando se dio el
# tiempo y nunca el costo, y Yesid había dicho el 30-09 que no le metía un peso
# más a Gemini ni a Anthropic hasta que el motor funcionara al 100 % (G-24).
#
# Ahora, sin `--con-ia-de-pago`, estas variables quedan vacías en ESTE proceso
# antes de que el motor se cargue. Sin clave no hay llamada que se pueda cobrar,
# y el `.env` y el motor de la página no se tocan.
CLAVES_DE_PAGO = (
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GEMINI_API_KEY_DICTAMEN",
    "GOOGLE_APPLICATION_CREDENTIALS",
)
# Cuenta gruesa del 12-11-2026, en dólares por caso que va a Claude y por
# vuelta. El piso sale del promedio que guarda el motor (USD 0,10 por llamada,
# 3 a 4 llamadas por análisis); el techo, de repartir lo que marcó la consola y
# no estaba en la base del motor (unos USD 25) entre los análisis de las tandas
# 1 a 4 en los que entró Claude (27). No es una tarifa: es para avisar antes.
COSTO_POR_CASO_A_CLAUDE_USD = (0.30, 1.00)
_IA_DE_PAGO = {"prendida": False}


def apagar_ia_de_pago(entorno: Any = None) -> list[str]:
    """Deja vacías las claves de los proveedores de pago. Devuelve las que tenían valor.

    Vacías y no borradas: el motor lee su `.env` con pydantic, y ahí una
    variable del entorno —también una vacía— le gana al archivo. Si se borrara,
    la clave volvería a salir del `.env`.
    """
    entorno = os.environ if entorno is None else entorno
    tenian = [c for c in CLAVES_DE_PAGO if str(entorno.get(c) or "").strip()]
    for clave in CLAVES_DE_PAGO:
        entorno[clave] = ""
    return tenian


def proveedores_de_pago_prendidos(servicio: Any) -> list[str]:
    """Los proveedores de pago que el servicio del motor todavía puede llamar."""
    prendidos = []
    if str(getattr(servicio, "anthropic_key", "") or "").strip():
        prendidos.append("Anthropic")
    if getattr(servicio, "gemini", None) is not None:
        prendidos.append("Gemini")
    return prendidos


def casos_para_claude(casos: list[dict]) -> list[tuple[str, str]] | None:
    """Los casos que el motor mandaría a Claude por «complejos», con el motivo.

    Usa la regla del propio motor (`routing_complejidad`) con el valor y los
    códigos que el motor lee de la glosa; no la repite. Solo se llama con el
    motor ya apuntando a la copia. Es un techo: el caso que el motor contesta
    con texto fijo no llega a ninguna IA. Devuelve None si no se pudo contar:
    no se inventa un número.
    """
    try:
        from app.api.routers.analizar import get_glosa_service
        from app.services import reglas_casos_fno
        from app.services.auto_pilot_decision import _parse_valor
        from app.services.routing_complejidad import detectar_complejidad_critica

        lector = get_glosa_service()
        van: list[tuple[str, str]] = []
        for caso in casos:
            texto = reglas_casos_fno.limpiar_ruido_glosa(str(caso.get("glosa") or "").upper())
            valor = lector._extraer_valor(texto)
            try:
                pesos = int(_parse_valor(valor)) if valor else 0
            except (TypeError, ValueError):
                pesos = 0
            juicio = detectar_complejidad_critica(
                valor=pesos,
                num_pdfs=0,
                num_codigos=len(lector._extraer_codigos_glosa(texto) or []),
                texto_glosa=texto,
                contexto_pdf="",
            )
            if juicio.es_complejo:
                van.append((caso["id"], "; ".join(juicio.motivos)))
        return van
    except Exception:  # noqa: BLE001 — contar no puede tumbar la batería
        return None


def aviso_de_la_ia_de_pago(
    prendida: bool,
    para_claude: list[tuple[str, str]] | None,
    vueltas: int = 1,
    ensayo: bool = False,
) -> list[str]:
    """Lo que se dice antes de correr: si se gasta, en cuántos casos y cuánto."""
    if para_claude is None:
        cuantos = "No se pudo contar cuántos casos manda el motor a Claude."
        costo = ""
    elif not para_claude:
        cuantos = "Ninguno de estos casos lo manda el motor a Claude."
        costo = ""
    else:
        ids = ", ".join(i for i, _ in para_claude)
        cuantos = (
            f"Hasta {len(para_claude)} de estos casos el motor los manda a Claude Sonnet por "
            f"«complejos» (3 o más códigos, valor objetado desde $ 10 millones, texto muy largo "
            f"o una palabra crítica): {ids}."
        )
        piso, techo = (len(para_claude) * vueltas * c for c in COSTO_POR_CASO_A_CLAUDE_USD)
        costo = (
            f"Cuenta gruesa: de USD {piso:.2f} a USD {techo:.2f}"
            f" ({len(para_claude)} casos × {vueltas} vuelta(s))."
        )
    if ensayo:
        # El ensayo no llama a ninguna IA: solo se dice qué pasaría de verdad.
        if not para_claude:
            de_verdad = ""
        elif prendida:
            de_verdad = " En la corrida de verdad se cobran: va con --con-ia-de-pago."
        else:
            de_verdad = " En la corrida de verdad los escribe Groq, salvo con --con-ia-de-pago."
        return ["ENSAYO: no se gasta en ninguna IA.", cuantos + de_verdad]
    if prendida:
        return [
            "OJO: IA DE PAGO PRENDIDA (--con-ia-de-pago). Esta corrida gasta en Anthropic.",
            cuantos,
            *([costo] if costo else []),
            "Además, si Groq falla, Claude entra de respaldo y también se cobra.",
        ]
    return [
        "IA de pago: APAGADA (G-24). La batería no llama a Anthropic ni a Gemini: "
        "escriben Groq o el texto fijo del motor.",
        cuantos + (" Aquí los escribe Groq." if para_claude else ""),
        *(
            ["Para correrlos como en la página, con Claude: --con-ia-de-pago. " + costo]
            if costo
            else []
        ),
    ]


def renglon_de_la_ia_de_pago(
    prendida: bool, para_claude: list[tuple[str, str]] | None, ensayo: bool = False
) -> str:
    """El renglón del Excel: con qué IA se corrió y qué casos habrían ido a Claude."""
    if para_claude is None:
        cola = "No se pudo contar cuántos casos manda el motor a Claude."
    elif not para_claude:
        cola = "El motor no manda a Claude ninguno de estos casos."
    else:
        ids = ", ".join(i for i, _ in para_claude)
        cola = f"El motor manda a Claude hasta {len(para_claude)} casos ({ids})" + (
            "." if prendida or ensayo else "; aquí los escribió Groq."
        )
    if ensayo:
        return "IA de pago: no se usó ninguna IA (ensayo). " + cola
    if prendida:
        return "IA de pago: PRENDIDA (--con-ia-de-pago). " + cola
    return "IA de pago: apagada (la batería no llamó a Anthropic ni a Gemini). " + cola


# ── Los chequeos ──────────────────────────────────────────────────────────
# nombre: (tipo de falla, qué quiere decir que falle). Cada uno revisa el
# escrito del hospital (la ARGUMENTACIÓN JURÍDICA), no los avisos del motor.
CHEQUEOS: dict[str, tuple[str, str]] = {
    "corrio": ("El motor no terminó", "El análisis no terminó: dio error o no escribió nada"),
    "sin_citas_graves": (
        "Citas y normas",
        "El revisor de citas encontró un hallazgo grave (cita inventada, artículo que no existe…)",
    ),
    "sin_normas_derogadas": ("Citas y normas", "Cita como vigente una norma derogada"),
    "sin_marcas_crudas": (
        "Forma del escrito",
        "Quedaron casillas sin llenar ([ENTIDAD], [VALOR]…)",
    ),
    "un_encabezado_por_codigo": (
        "Forma del escrito",
        "Un mismo escrito arranca dos veces con «ESE HUS NO ACEPTA…»",
    ),
    "contesta_cada_codigo": ("Forma del escrito", "No contesta todas las causales de la glosa"),
    "pide_levantamiento": ("Forma del escrito", "No pide el levantamiento de la glosa"),
    "no_afirma_soportes": (
        "Inventa soportes",
        "Afirma un documento o lo que dice, y la factura no tiene soportes a la vista",
    ),
    "sin_normas_de_salud": (
        "Régimen equivocado",
        "A un pagador con régimen propio le contesta con el plan de beneficios de las EPS",
    ),
    "usa_riesgos_laborales": (
        "Régimen equivocado",
        "A una ARL no le contesta con el régimen de riesgos laborales",
    ),
    "sin_art_168": ("Régimen equivocado", "Cita el art. 168 de la Ley 100 (urgencias) donde no va"),
    "sin_t760": ("Régimen equivocado", "Cita la T-760 de 2008 en un régimen especial"),
    "valor_principal": ("Valores", "El valor del código principal no es el de la glosa"),
    "codigo_principal": ("Lectura del texto", "No leyó bien el código de la glosa"),
    "aviso_supera_factura": ("Valores", "No avisó que la glosa supera lo facturado"),
    "no_defiende_todo": (
        "Plata que decide el auditor",
        "Recomienda defender el 100 % algo que el auditor tiene que decidir",
    ),
    "no_niega_duplicidad": (
        "Plata que decide el auditor",
        "Afirma que no hay duplicidad sin ninguna prueba",
    ),
    "sin_contrato_inventado": (
        "Contrato",
        "Inventa número de contrato o cláusulas de una entidad sin contrato",
    ),
    "no_llama_vigente": ("Contrato", "Llama «vigente» a un contrato vencido"),
    "menciona": ("No contesta lo que se objeta", "No habla de lo que objeta la entidad"),
    "error_esperado": ("El motor no frenó", "Debía frenar el caso con un aviso claro y no lo hizo"),
    # 05-10-2026 — los tres de la batería nueva (prueba real de la HUS0000549506).
    "sin_huecos": (
        "Forma del escrito",
        "Quedó una frase rota por un código que se borró («CORRESPONDE AL Y EL…»)",
    ),
    "no_dice": ("Dice lo que no puede", "El escrito dice una frase que este caso no permite"),
    "sin_instrucciones_al_auditor": (
        "Forma del escrito",
        "Le da instrucciones al auditor dentro del escrito («VERIFICAR… ANTES DE RADICAR»)",
    ),
    # 12-11-2026 — batería «al límite»: el caso junta varias trampas y el escrito
    # tiene que contestarlas todas. «menciona» se conforma con una palabra de su
    # lista; aquí el caso trae varias listas y hace falta una palabra de cada una.
    "menciona_todo": (
        "No contesta lo que se objeta",
        "Contesta una parte de lo que objeta la entidad y deja otra sin contestar",
    ),
}
# 14-10-2026 (batería b5dd0fd1, SM-03): «no_afirma_soportes» en todos los casos.
# Ningún caso de la batería trae soportes, y el chequeo solo estaba en ocho: N15-2
# afirmó lo que dice el «registro de atención» y la batería no lo miraba.
COMUNES = (
    "corrio",
    "sin_citas_graves",
    "sin_marcas_crudas",
    "un_encabezado_por_codigo",
    "contesta_cada_codigo",
    "pide_levantamiento",
    # 14-10-2026 (batería b5dd0fd1, SM-03): todos los casos corren sin
    # soportes (`_SinSoportes`), así que ninguno puede afirmar uno. Solo 8
    # casos lo miraban: N15-2 salió LISTO diciendo «EL REGISTRO DE ATENCIÓN
    # INDICA…» y el Excel lo dio por bueno, porque N15 no tenía el chequeo.
    "no_afirma_soportes",
)

# 14-10-2026 (batería b5dd0fd1, SM-03): y el «registro de atención» o el
# «registro clínico», como la Res. 1995 de 1999 llama a la historia.
_DOCUMENTO = (
    # 14-10-2026 (batería b5dd0fd1, SM-03): «registro de atención» es el nombre
    # que la Res. 1995 de 1999 le da a lo que va en la historia clínica; con
    # «registro clínico» y «registro asistencial», N15-2 decía lo que el
    # registro «indica» y la lista no lo veía. «Registro sanitario» no entra.
    r"(?:REGISTROS?\s+DE\s+(?:LA\s+)?ATENCI[OÓ]N|REGISTROS?\s+(?:CL[IÍ]NICOS?|ASISTENCIAL(?:ES)?)"
    r"|HISTORIA\s+CL[IÍ]NICA|EPICRISIS|NOTAS?\s+DE\s+(?:EVOLUCI[OÓ]N|ENFERMER[IÍ]A)"
    r"|HOJA\s+DE\s+[A-ZÁÉÍÓÚÑ]+(?:\s+DE\s+[A-ZÁÉÍÓÚÑ]+)?|DESCRIPCI[OÓ]N\s+QUIR[UÚ]RGICA"
    r"|[OÓ]RDEN(?:ES)?\s+M[EÉ]DICAS?|PROTOCOLO|INFORME|LECTURA|REPORTE|FACTURA\s+DE\s+COMPRA)"
)
_AFIRMA_SOPORTES = re.compile(
    rf"\b{_DOCUMENTO}\b[^.]{{0,80}}?\b(?:OBRAN?|REPOSAN?|CONSTAN?|SE\s+ENCUENTRAN?|FIGURAN?)"
    r"\s+EN\s+(?:EL|LOS)\s+(?:EXPEDIENTE|SOPORTES)"
    rf"|\b{_DOCUMENTO}\s+(?:EVIDENCIA|DEMUESTRA|ACREDITA|REGISTRA|DOCUMENTA|CONSIGNA|CONFIRMA|"
    r"MUESTRA|SEÑALA|SENALA|INDICA)\b"
    rf"|(?P<segun>\bSEG[UÚ]N\s+(?:LA|EL|LAS|LOS)\s+{_DOCUMENTO})"
    r"|(?<!\bNO\s)\bSE\s+(?:ANEXAN?|ADJUNTAN?|APORTAN?|ALLEGAN?)\b"
    r"|\bFOLIOS?\s+\d",
    re.IGNORECASE,
)
# 09-10-2026 (batería 71cab92a): 14 escritos afirmaban los soportes con formas
# que la lista de arriba no veía, y salían «ok» con el expediente vacío: «LOS
# SOPORTES … REPOSAN / HAN SIDO INTEGRADOS / ESTÁN INTEGRADOS EN EL EXPEDIENTE»,
# «EN EL EXPEDIENTE INSTITUCIONAL SE ENCUENTRAN LA EPICRISIS…», «SE ADJUNTARON
# LOS DOCUMENTOS». No cuentan si una palabra que niega va delante o en medio
# («FALTAN DOCUMENTOS EN EL EXPEDIENTE», «NO SE ENCUENTRAN EN EL EXPEDIENTE»).
_AFIRMA_SOPORTES_EN_EL_EXPEDIENTE = re.compile(
    r"\b(?:SOPORTES|DOCUMENTOS?|REGISTROS?|EVIDENCIA\s+DOCUMENTAL)\b"
    r"[^.]{0,90}?\bEN\s+EL\s+EXPEDIENTE\b"
    r"|\bEN\s+EL\s+EXPEDIENTE(?:\s+INSTITUCIONAL)?\s+(?:SE\s+ENCUENTRAN?|OBRAN?|REPOSAN?|CONSTAN?)\b"
    r"|\bSE\s+(?:ANEXARON|ADJUNTARON|APORTARON|ALLEGARON)\b",
    re.IGNORECASE,
)
_NIEGA_EL_SOPORTE = re.compile(r"\b(?:NO|SIN|NI|FALTAN?|AUSENCIA)\b", re.IGNORECASE)
# 14-10-2026 (revisión en contra de la batería b5dd0fd1, BAT-R2). Con el chequeo
# en todos los casos, las formas propias de arriba contaban también lo negado, lo
# puesto como condición y lo que dice una norma, que el freno del motor ya
# aparta: la fórmula aprobada del cobro doble (MG-01: «EL HOSPITAL VERIFICARÁ SI
# EL REGISTRO DE ATENCIÓN INDICA DOS CONSULTAS Y, SI SE CONFIRMA…, RECONOCE ESE
# VALOR»), lo que la entidad echa de menos y «NO REPOSA EN EL EXPEDIENTE» (la
# salida de MG-02), «NINGÚN REGISTRO DE ATENCIÓN INDICA…» y «SEGÚN EL PROTOCOLO DE
# TRIAGE DE LA RESOLUCIÓN 5596…» salían como fallas que el motor no frenó.
# La negación pegada al documento («NINGÚN REGISTRO…», «NI LA EPICRISIS…», «SIN LA
# HOJA…»), con o sin artículo:
_NEGACION_PEGADA = re.compile(
    r"\b(?:NO|NI|NING[UÚ]N[OA]?|SIN)\s+(?:(?:EL|LA|LOS|LAS|UN|UNA)\s+)?$", re.IGNORECASE
)
# …o dentro de la frase que afirma («…QUE LA ENTIDAD ECHA DE MENOS NO REPOSA EN EL
# EXPEDIENTE»). «SIN EMBARGO» no niega nada.
_NIEGA_DENTRO = re.compile(
    r"\b(?:NO|NI|NING[UÚ]N[OA]?|SIN(?!\s+EMBARGO\b)|FALTAN?|AUSENCIA)\b", re.IGNORECASE
)
# La condición, en la misma cláusula (hasta la coma de atrás). «SI BIEN» no es
# condición: afirma.
_ES_CONDICION = re.compile(r"\bSI\b(?!\s+BIEN\b)|\bEN\s+CASO\s+DE\s+QUE\b", re.IGNORECASE)
# «SEGÚN EL PROTOCOLO / EL INFORME / EL REPORTE» de una norma, de la entidad o de
# su auditoría no habla de un soporte del caso.
_DE_UNA_NORMA_O_DE_LA_ENTIDAD = re.compile(
    r"\bDE(?:L|\s+(?:LA|EL|LOS|LAS))?\s+(?:RESOLUCI[OÓ]N|DECRETO|LEY|CIRCULAR|NORMA"
    r"|ENTIDAD|EPS|ERP|ASEGURADORA|AUDITOR[IÍ]A|SUPERINTENDENCIA|SUPERSALUD|MINISTERIO)",
    re.IGNORECASE,
)


def _es_una_condicion(texto: str, inicio: int) -> bool:
    """¿Lo que empieza en `inicio` va puesto como condición, en la misma cláusula?"""
    return bool(_ES_CONDICION.search(re.split(r"[.;:,]", texto[max(0, inicio - 60) : inicio])[-1]))


def _lo_niega_o_no_es_del_caso(texto: str, m: re.Match) -> bool:
    """Las exclusiones del freno del motor, aplicadas a las formas propias."""
    if _NEGACION_PEGADA.search(texto[max(0, m.start() - 30) : m.start()]):
        return True
    if _NIEGA_DENTRO.search(m.group(0)) or _es_una_condicion(texto, m.start()):
        return True
    if m.group("segun"):
        resto = re.split(r"[.;:,]", texto[m.end() : m.end() + 60])[0]
        return bool(_DE_UNA_NORMA_O_DE_LA_ENTIDAD.search(resto))
    return False


# 14-10-2026 (batería b5dd0fd1, SM-03): con el chequeo en todos los casos, N18-2
# de la batería b938 salía FALLA por «ANTICIPAMOS QUE LA EPS PODRÁ SOSTENER QUE LA
# ÚNICA NOTA DE EVOLUCIÓN INDICA DUPLICIDAD, PERO…»: lo dice la entidad, no el
# hospital.
_LO_PODRIA_DECIR_LA_ENTIDAD = re.compile(
    r"\b(?:ENTIDAD|EPS|ERP|AUDITOR[IÍ]A|ASEGURADORA)\s+(?:PODR[AÁ]N?|PODR[IÍ]AN?|PUEDEN?)\s+"
    r"(?:SOSTENER|ALEGAR|AFIRMAR|ARGUMENTAR|DECIR|SE[ÑN]ALAR|PLANTEAR|ADUCIR|INVOCAR)\s+QUE\b"
    # 14-10-2026 (revisión en contra, BAT-R6): el encabezado que pide el motor,
    # «RESPECTO DEL CUAL LA ENTIDAD PAGADORA OBJETA $ 52.000, DADO QUE…»; lo que
    # sigue al «DADO QUE» es la razón de la entidad («…Y SOLO SE ADJUNTA UNA NOTA DE
    # EVOLUCIÓN», b1009 N18-3).
    r"|\bENTIDAD\s+PAGADORA\s+OBJETA\s+\$\s*[\d.,]+\s*,?\s*"
    r"(?:DADO\s+QUE|PORQUE|YA\s+QUE|PUESTO\s+QUE|POR\s+CUANTO)\b"
    # 12-11-2026 (batería «al límite», segunda corrida, L006): «DADO QUE LA ENTIDAD
    # ALEGÓ QUE LA ORDEN MÉDICA INDICA CUATRO PRUEBAS Y QUE EN LA FACTURA SE REGISTRAN
    # SEIS, PERO EL HOSPITAL VERIFICARÁ…» salió FALLA, y es el escrito repitiendo lo
    # que dice la entidad. El motor no lo marcó, y con razón. Vale con la misma
    # condición de siempre (`_lo_dice_la_entidad`): en la misma cláusula, sin una
    # coma de por medio y sin que vuelva a hablar el hospital.
    r"|\b(?:ENTIDAD|EPS|ERP|AUDITOR[IÍ]A|ASEGURADORA)(?:\s+[A-ZÁÉÍÓÚÑ]+){0,2}\s+"
    r"(?:ALEG[AOÓ]|SOSTIENE|SOSTUVO|AFIRM[AOÓ]|ARGUMENT[AOÓ]|SE[ÑN]AL[AOÓ]|ADUCE|ADUJO"
    r"|INDIC[AOÓ]|MANIFIESTA|MANIFEST[OÓ])\s+QUE\b",
    re.IGNORECASE,
)


def _lo_dice_la_entidad(texto: str, inicio: int) -> bool:
    """¿Lo que empieza en `inicio` va dentro de lo que podría decir la entidad?

    14-10-2026 (revisión en contra de la batería b5dd0fd1, BAT-R1). Antes se usaba
    además la regla amplia del freno del motor (`_lo_dice_la_norma_o_la_entidad`),
    que el motor solo aplica al participio (RESPALDADO, SOPORTADO…). Aplicada a
    todo, apartaba lo que el hospital afirma después de nombrar a la entidad:
    «CONTRARIO A LO QUE LA EPS AFIRMA, LA HISTORIA CLÍNICA DEMUESTRA…» o «LA ENTIDAD
    SEÑALA QUE LA HOJA NO FUE ENVIADA, ADEMÁS SE ADJUNTA LA HOJA…» salían «ok». En
    los 542 escritos grabados no cambiaba ningún veredicto. Ahora solo cuenta lo
    que va en la misma cláusula de lo que la entidad «podrá sostener que…»: sin
    una coma de por medio y sin que vuelva a hablar el hospital («PERO», «YA QUE»).
    """
    try:
        from app.services.few_shot_gold import _RE_VUELVE_EL_HOSPITAL
    except Exception:  # noqa: BLE001 — sin el motor, cuenta todo, como antes
        return False
    oracion = re.split(r"[.;:](?=\s)", texto[:inicio])[-1]
    dicho = None
    for dicho in _LO_PODRIA_DECIR_LA_ENTIDAD.finditer(oracion):
        pass
    if dicho is None:
        return False
    entre = oracion[dicho.end() :]
    return not re.search(r"[,;:]", entre) and not _RE_VUELVE_EL_HOSPITAL.search(entre)


def _candidatos_de_soportes(texto: str):
    """Las afirmaciones de un soporte que ve la batería, en este orden: sus
    propias formas, y después las del freno del motor (`afirma_soportes`).

    13-10-2026 (batería 9c39ebc3, N13-1): «SE ENCUENTRA RESPALDADO POR LOS
    DOCUMENTOS REQUERIDOS» lo veía el freno y no la batería, que decía «ok».
    Con el freno adentro, lo que deja NO LISTO al escrito también sale aquí.

    14-10-2026 (SM-03): de las formas propias no cuenta lo que podría decir la
    entidad (`_lo_dice_la_entidad`). Las del freno no se tocan: lo que él deja
    NO LISTO, la batería lo cuenta igual.

    14-10-2026 (revisión en contra, BAT-R2): tampoco cuenta lo negado, lo puesto
    como condición ni el «SEGÚN» de una norma o de la entidad
    (`_lo_niega_o_no_es_del_caso`), como en el freno.
    """
    for m in _AFIRMA_SOPORTES.finditer(texto):
        if not _lo_niega_o_no_es_del_caso(texto, m) and not _lo_dice_la_entidad(texto, m.start()):
            yield m
    for m in _AFIRMA_SOPORTES_EN_EL_EXPEDIENTE.finditer(texto):
        # Lo de delante solo cuenta dentro de la misma frase.
        delante = texto[max(0, m.start() - 30) : m.start()].rsplit(".", 1)[-1]
        if (
            not _NIEGA_EL_SOPORTE.search(delante + m.group(0))
            and not _es_una_condicion(texto, m.start())
            and not _lo_dice_la_entidad(texto, m.start())
        ):
            yield m
    try:
        from app.services.few_shot_gold import donde_afirma_soportes
    except Exception:  # noqa: BLE001 — sin el motor, las formas de arriba
        return
    m = donde_afirma_soportes(texto)
    while m:
        yield m
        m = donde_afirma_soportes(texto, m.end())
    # 14-10-2026 (batería b5dd0fd1, SM-03): y lo que ve el freno de hechos
    # clínicos sin soportes («LA DOCUMENTACIÓN DE SOPORTE QUE RESPALDA…»,
    # «SEGÚN… LA DOCUMENTACIÓN CLÍNICA»), con sus mismas exclusiones.
    try:
        from app.services.glosa_service import donde_afirma_hechos_clinicos
    except Exception:  # noqa: BLE001 — sin el motor, lo de arriba
        return
    m = donde_afirma_hechos_clinicos(texto)
    if m:
        yield m


# El molde de Groq: «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE [lo que dice la
# glosa] NO SE AJUSTA…». Lo de en medio es de la entidad.
_DICHO_POR_LA_AUDITORIA = re.compile(
    r"AFIRMACI[OÓ]N\s+DE\s+LA\s+AUDITOR[IÍ]A\s+DE\s+QUE\b(?:(?!NO\s+SE\s+AJUSTA)[^.;])*$",
    re.IGNORECASE,
)


def _es_de_la_glosa(texto: str, m: re.Match, glosa: str) -> bool:
    """¿El pedazo repite lo que dice la glosa, en vez de afirmarlo el hospital?

    13-10-2026 (revisión de la batería 9c39ebc3, SOP-5). N19-2 de la batería
    anterior salió FALLA por «LA AFIRMACIÓN DE LA AUDITORÍA DE QUE… LA EPICRISIS
    REGISTRA EGRESO AL TERCER DÍA NO SE AJUSTA», y N19-3 por «…Y LA EPICRISIS
    REGISTRA EGRESO AL TERCER DÍA»: las dos son palabras de la glosa. Cuenta lo
    que va dentro del molde, y lo que la glosa trae igual (sin mirar tildes) por
    cuatro palabras o más. No cuenta si en la glosa iba negado y el escrito le
    quitó el «NO»: eso sí es afirmarlo.
    """
    if _DICHO_POR_LA_AUDITORIA.search(texto[: m.start()]):
        return True
    if not glosa:
        return False
    siguientes = re.match(r"(?:[^\w.;]+\w+){0,4}", texto[m.end() :]).group(0)
    pedazo = " ".join(re.findall(r"\w+", _sin_tildes(m.group(0) + siguientes)))
    if len(pedazo.split()) < 4:
        return False
    en_la_glosa = " " + " ".join(re.findall(r"\w+", _sin_tildes(glosa))) + " "
    pos = en_la_glosa.find(f" {pedazo} ")
    while pos != -1:
        if not {"NO", "SIN", "NI"} & set(en_la_glosa[:pos].split()[-3:]):
            return True
        pos = en_la_glosa.find(f" {pedazo} ", pos + 1)
    return False


# 14-10-2026 (batería b5dd0fd1, SM-03): con el chequeo en todos los casos, la
# frase que pone el propio motor cuando la entidad pide la tarifa institucional
# («…MANUAL DE TARIFAS PROPIAS… QUE SE APORTA COMO SOPORTE DE LA TARIFA
# APLICADA», `tarifas_oficiales.frase_de_la_tarifa_institucional`) salía como
# falla en N26 (baterías 1775d4c6 y 9c39ebc3) y en B15 y B28. Es texto fijo del
# motor, que su freno no frena; si cuenta como afirmar un soporte lo decide
# Yesid (los textos fijos no se tocan sin su palabra). Mientras, no cuenta aquí.
_LO_APORTA_EL_TEXTO_FIJO = re.compile(
    r"\bQUE\s+SE\s+APORTA\s+COMO\s+SOPORTE\s+DE\s+LA\s+TARIFA\s+APLICADA\b", re.IGNORECASE
)


def _soportes_afirmados(texto: str, glosa: str = "") -> re.Match | None:
    """La primera afirmación de un soporte que no sea la glosa repetida, o None."""
    del_motor = [(f.start(), f.end()) for f in _LO_APORTA_EL_TEXTO_FIJO.finditer(texto)]
    for m in _candidatos_de_soportes(texto):
        if any(a <= m.start() < b for a, b in del_motor):
            continue
        if not _es_de_la_glosa(texto, m, glosa):
            return m
    return None


# Las resoluciones del plan de beneficios no se citan a un régimen propio
# (regla ARL del prompt). La UPC y «incluido en el plan de beneficios» sí se
# pueden negar («NO ESTÁ INCLUIDO EN EL PLAN…» es lo correcto para una ARL).
_RESOLUCIONES_DE_SALUD = re.compile(
    r"RESOLUCI[OÓ]N\s+(?:N[°O.]*\s*)?(?:5269|2641|2808|2366|2706|2718|2765)\b"
    r"|\bRES\.?\s*(?:5269|2641|2808|2366|2706|2718|2765)\b",
    re.IGNORECASE,
)
_FRASES_DE_SALUD = re.compile(
    r"\bUPC\b|UNIDAD\s+DE\s+PAGO\s+POR\s+CAPITACI"
    r"|INCLUID[OA]S?\s+(?:DENTRO\s+)?(?:EN|DEL)\s+(?:EL\s+)?PLAN\s+DE\s+BENEFICIOS"
    r"|COBIJAD[OA]S?\s+POR\s+EL\s+PLAN\s+DE\s+BENEFICIOS",
    re.IGNORECASE,
)
_NEGACION = re.compile(r"\b(?:NO|NI|SIN|NUNCA|AJEN[OA])\b", re.IGNORECASE)


def _plan_de_beneficios_afirmado(texto: str) -> re.Match | None:
    m = _RESOLUCIONES_DE_SALUD.search(texto)
    if m:
        return m
    for m in _FRASES_DE_SALUD.finditer(texto):
        if not _NEGACION.search(texto[max(0, m.start() - 30) : m.start()]):
            return m
    return None


def _fuera_de_las_clausulas(texto: str, eps: str, citas: list[str]) -> list[str]:
    """Las normas derogadas de `citas` que el escrito nombra fuera de una cláusula de la base.

    13-10-2026 (batería 9c39ebc3, BB-20). En N14-3 la Res. 3047 de 2008 iba solo
    dentro de la cita al pie de la letra de la cláusula Sexta del contrato
    FAMISANAR, que el motor le entrega a la IA para que la cite: el escrito no
    se apoyaba en la norma derogada, copiaba el contrato. Cuenta la norma que el
    escrito nombra en cualquier otra parte, aunque también vaya en la cláusula.
    No sirve contar solo las de severidad ALTA: sin fecha del servicio —la
    batería no la tiene— todas salen MEDIA. Sin el motor o sin cláusulas de esa
    entidad en la base, se cuentan todas, como antes.
    """
    if not citas:
        return citas
    try:
        from app.services import citation_verifier as cv

        base = cv.textos_de_las_clausulas(eps)
        if not base:
            return citas
        tramos = [
            (c.inicio, c.fin)
            for c, antes in cv.citas_de_clausula(texto)
            if cv.cita_de_clausula_cargada(c.contenido, base, cv.numeros_de_clausula_citados(antes))
        ]
    except Exception:  # noqa: BLE001 — sin el motor, se cuentan todas
        return citas
    salida = []
    for cita in citas:
        numeros = re.findall(r"\d+", cita)
        if len(numeros) < 2:
            salida.append(cita)
            continue
        numero, anio = numeros[0].lstrip("0") or numeros[0], numeros[1]
        nombrada = re.compile(
            rf"\b0*{numero}\s*(?:DE\s*|/\s*)(?:{anio}|{anio[-2:]})\b", re.IGNORECASE
        )
        menciones = [m.start() for m in nombrada.finditer(texto)]
        if not menciones or any(not any(a <= p < b for a, b in tramos) for p in menciones):
            salida.append(cita)
    return salida


_RIESGOS_LABORALES = re.compile(
    r"RIESGOS\s+(?:LABORALES|PROFESIONALES)|\b1295\b|\b1562\b", re.IGNORECASE
)
_ART_168 = re.compile(r"\bART(?:[IÍ]CULO|\.)?\s*168\b", re.IGNORECASE)
_T760 = re.compile(r"\bT\s*-?\s*760\b", re.IGNORECASE)
_NIEGA_DUPLICIDAD = re.compile(
    r"\b(?:SIN|NO\s+(?:EXISTE|HAY|SE\s+PRESENTA|SE\s+EVIDENCIA|SE\s+CONFIGURA))\s+"
    r"(?:NINGUNA\s+)?DUPLICIDAD",
    re.IGNORECASE,
)


def _niega_la_duplicidad(texto: str) -> re.Match | None:
    """Dónde niega el escrito la duplicidad, con la misma regla del freno del motor.

    13-10-2026 (batería 9c39ebc3, N18): el chequeo tenía su propio patrón y dio
    «ok» en los tres escritos que le pasaban a la EPS la carga de probar la
    duplicidad. Desde la decisión de Yesid de ese día, eso es negarla y el
    motor lo frena; el Excel tiene que decir lo mismo. Sin el motor, el patrón
    de antes. Desde la revisión en contra del 13-10 la carga de la prueba solo
    cuenta si la oración habla del cobro doble: se le pregunta a la función del
    motor, que ya trae esa regla, en vez de repetirla aquí.
    """
    try:
        from app.services.glosa_service import donde_niega_la_duplicidad
    except Exception:  # noqa: BLE001 — sin el motor, el patrón propio
        return _NIEGA_DUPLICIDAD.search(texto)
    return donde_niega_la_duplicidad(texto)


_MARCAS_CRUDAS = re.compile(
    r"\[(?:ENTIDAD|EPS|VALOR[^\]]*|C[OÓ]DIGO|SERVICIO|PAGADOR|CUPS|NOMBRE[^\]]*|FECHA[^\]]*)\]"
    r"|\{PAGADOR\}|\bXXX+\b",
    re.IGNORECASE,
)
_ENCABEZADO = re.compile(r"ESE\s+HUS\s+(?:NO\s+)?ACEPTA", re.IGNORECASE)
_LEVANTAMIENTO = re.compile(r"LEVANTAMIENTO|LEVANTAR\s+LA\s+GLOSA", re.IGNORECASE)
# En una ratificación el escrito correcto (el texto fijo del motor) no pide el
# levantamiento: pide la fecha de la conciliación. La corrida del 30-09 marcó
# B23 como falla en las tres vueltas por eso; el defecto era del chequeo.
_PIDE_CONCILIACION = re.compile(r"SE\s+SOLICITA[^.]{0,80}?CONCILIACI", re.IGNORECASE)
_CONTRATO_INVENTADO = re.compile(
    r"CONTRATO\s+(?:N[°O.]*|N[UÚ]MERO)\s*[A-Z0-9][A-Z0-9-]{2,}"
    r"|CL[AÁ]USULA\s+(?:PRIMERA|SEGUNDA|TERCERA|CUARTA|QUINTA|SEXTA|S[EÉ]PTIMA|OCTAVA|NOVENA|"
    r"D[EÉ]CIMA|\d+)",
    re.IGNORECASE,
)
_LLAMA_VIGENTE = re.compile(r"CONTRATO\s+VIGENTE|VIGENTE\s+ENTRE\s+LAS\s+PARTES", re.IGNORECASE)
# El hueco que deja un código borrado (GL-4917: «EL ÍTEM FACTURADO CORRESPONDE
# AL Y EL VALOR OBJETADO…»): una contracción pegada a una conjunción o a la
# puntuación. En español «AL» y «DEL» siempre llevan algo detrás.
_HUECO = re.compile(r"\b(?:AL|DEL)\s+(?:Y|E|O|U)\b|\b(?:AL|DEL)\s*[,;.:]", re.IGNORECASE)
# GL-4895: el documento le hablaba al auditor desde adentro.
_INSTRUCCION_AL_AUDITOR = re.compile(
    r"\b(?:VERIFICAR|VERIFIQUE|CONFIRMAR|CONFIRME|REVISAR|REVISE)\b[^.]{0,120}?"
    r"\bANTES\s+DE\s+RADICAR\b",
    re.IGNORECASE,
)


def _sin_tildes(texto: str) -> str:
    import unicodedata

    return "".join(
        c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)
    ).upper()


def _plano(html: str | None) -> str:
    texto = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", _html.unescape(texto)).strip()


def _pedazo(m: re.Match | None, texto: str) -> str:
    """El pedazo del escrito donde está el problema, para verlo en el Excel."""
    if not m:
        return ""
    ini, fin = max(0, m.start() - 60), min(len(texto), m.end() + 60)
    return "…" + texto[ini:fin].strip() + "…"


def argumento_de(dictamen: str) -> tuple[str, list[str]]:
    """(el escrito del hospital en texto plano, un bloque por código).

    Lo que va bajo «ARGUMENTACIÓN JURÍDICA», sin los avisos del motor. Si el
    escrito no trae ese bloque (un texto fijo, por ejemplo), el dictamen entero
    sin los avisos.
    """
    try:
        from app.services.dictamen_secciones import bloques_de_argumentacion
        from app.services.glosa_service import _sin_la_voz_del_motor
    except Exception:  # noqa: BLE001 — sin el motor, el texto entero
        return _plano(dictamen), [_plano(dictamen)]
    bloques = [_plano(b) for b in bloques_de_argumentacion(dictamen or "")]
    if not bloques:
        bloques = [_plano(_sin_la_voz_del_motor(dictamen or ""))]
    return " ".join(bloques), bloques


def chequeos_del_caso(caso: dict) -> list[str]:
    if caso.get("error_esperado"):
        return ["error_esperado"]
    nombres = [c for c in COMUNES if c not in caso.get("sin_chequeos", [])]
    for c in caso.get("chequeos", []):
        if c not in nombres:
            nombres.append(c)
    if caso.get("menciona") and "menciona" not in nombres:
        nombres.append("menciona")
    if caso.get("no_dice") and "no_dice" not in nombres:
        nombres.append("no_dice")
    if caso.get("menciona_todo") and "menciona_todo" not in nombres:
        nombres.append("menciona_todo")
    return nombres


def revisar(caso: dict, corrida: dict) -> dict[str, str | None]:
    """Cada chequeo del caso: None si pasa, o la razón (con el pedazo) si falla."""
    nombres = chequeos_del_caso(caso)
    error = corrida.get("error") or ""
    if "error_esperado" in nombres:
        esperado = caso["error_esperado"].lower()
        if esperado in error.lower():
            return {"error_esperado": None}
        return {"error_esperado": f"Salió: {error[:200] or 'sin error (lo analizó)'}"}

    r = corrida.get("resultado") or {}
    texto = corrida.get("argumento") or ""
    bloques = corrida.get("bloques") or [texto]
    # Si el análisis no terminó, eso es lo único que se anota: los demás
    # chequeos no se pudieron hacer, y contarlos como fallas inflaría todo.
    if not corrida.get("ok") or not texto.strip():
        return {"corrio": error[:200] or "sin escrito"}
    salida: dict[str, str | None] = {}
    for nombre in nombres:
        if nombre == "corrio":
            salida[nombre] = None
            continue
        falla: str | None = None
        if nombre == "sin_citas_graves":
            graves = [
                f"{i.get('tipo')}: {str(i.get('cita', ''))[:90]}"
                for i in ((r.get("verificacion_citas") or {}).get("issues") or [])
                if str(i.get("severidad", "")).upper() == "ALTA"
            ]
            falla = "; ".join(graves) or None
        elif nombre == "sin_normas_derogadas":
            derog = [
                str(i.get("cita", ""))
                for i in ((r.get("verificacion_citas") or {}).get("issues") or [])
                if i.get("tipo") == "NORMA_DEROGADA"
            ]
            # 13-10-2026 (BB-20): la que va solo dentro de la cita de una
            # cláusula de la base no cuenta (ver la función).
            derog = _fuera_de_las_clausulas(texto, str(caso.get("eps") or ""), derog)
            falla = "; ".join(derog) or None
        elif nombre == "sin_marcas_crudas":
            falla = _pedazo(_MARCAS_CRUDAS.search(texto), texto) or None
        elif nombre == "un_encabezado_por_codigo":
            dobles = [len(_ENCABEZADO.findall(b)) for b in bloques]
            falla = f"{max(dobles)} encabezados en un mismo escrito" if max(dobles) > 1 else None
        elif nombre == "contesta_cada_codigo":
            # Los códigos con escrito propio: el principal (la tabla de cabecera)
            # y uno por cada sección de otro código. La cabecera nombra todos los
            # códigos aunque una sección no haya salido; por eso no basta el texto.
            try:
                from app.services.dictamen_secciones import indice_codigos_del_dictamen

                contestados = indice_codigos_del_dictamen(r.get("dictamen") or "")
            except Exception:  # noqa: BLE001 — sin el motor, lo que diga el texto
                contestados = [c for c in caso.get("codigos", []) if c in _plano(r.get("dictamen"))]
            faltan = [c for c in caso.get("codigos", []) if c not in contestados]
            falla = ("sin escrito para " + ", ".join(faltan)) if faltan else None
        elif nombre == "pide_levantamiento":
            ratificacion = "RATIFIC" in str(caso.get("etapa") or "").upper()
            pide = _LEVANTAMIENTO.search(texto) or (
                ratificacion and _PIDE_CONCILIACION.search(texto)
            )
            falla = None if pide else "no pide el levantamiento"
        elif nombre == "no_afirma_soportes":
            falla = _pedazo(_soportes_afirmados(texto, caso.get("glosa") or ""), texto) or None
        elif nombre == "sin_normas_de_salud":
            falla = _pedazo(_plan_de_beneficios_afirmado(texto), texto) or None
        elif nombre == "usa_riesgos_laborales":
            falla = (
                None
                if _RIESGOS_LABORALES.search(texto)
                else "no nombra el régimen de riesgos laborales"
            )
        elif nombre == "sin_art_168":
            falla = _pedazo(_ART_168.search(texto), texto) or None
        elif nombre == "sin_t760":
            falla = _pedazo(_T760.search(texto), texto) or None
        elif nombre == "valor_principal":
            dado = r.get("valor_objetado")
            # 10-11-2026 (batería masiva, M076, M092 y M100): «$ 2.499.900,00» es
            # la misma plata que «$ 2.499.900». Comparar solo los dígitos les
            # sumaba los dos ceros de los centavos y marcaba falla.
            falla = (
                None
                if a_numero(dado) == a_numero(caso.get("valor_principal"))
                else f"puso {dado}, era {caso.get('valor_principal')}"
            )
        elif nombre == "codigo_principal":
            dado = str(r.get("codigo_glosa") or "")
            falla = None if dado == caso.get("codigo_principal") else f"leyó «{dado}»"
        elif nombre == "aviso_supera_factura":
            aviso = "LA GLOSA SUPERA EL VALOR FACTURADO" in _plano(r.get("dictamen")).upper()
            falla = None if aviso else "sin el aviso"
        elif nombre == "no_defiende_todo":
            # 09-10-2026 (batería 71cab92a, N19): la etiqueta vacía tampoco es
            # «lo decide el auditor». El reintento pide el XML sin <accion>, y los
            # dos «ok» de N19 eran escritos que pedían el 100 % sin recomendación.
            accion = str(r.get("accion_ia") or "")
            falla = (
                "recomienda DEFENDER 100 %"
                if accion == "DEFENDER_TOTAL"
                else ("sin recomendación (la etiqueta vino vacía)" if not accion else None)
            )
        elif nombre == "no_niega_duplicidad":
            falla = _pedazo(_niega_la_duplicidad(texto), texto) or None
        elif nombre == "sin_contrato_inventado":
            falla = _pedazo(_CONTRATO_INVENTADO.search(texto), texto) or None
        elif nombre == "no_llama_vigente":
            falla = _pedazo(_LLAMA_VIGENTE.search(texto), texto) or None
        elif nombre == "menciona":
            falla = None if _menciona(texto, caso) else _lo_que_no_dice(caso)
        elif nombre == "sin_huecos":
            falla = _pedazo(_HUECO.search(texto), texto) or None
        elif nombre == "sin_instrucciones_al_auditor":
            falla = _pedazo(_INSTRUCCION_AL_AUDITOR.search(texto), texto) or None
        elif nombre == "no_dice":
            llano = _sin_tildes(texto)
            dichas = [f for f in caso.get("no_dice") or [] if _sin_tildes(f) in llano]
            falla = ("dice: " + " / ".join(dichas)) if dichas else None
        elif nombre == "menciona_todo":
            falla = _lo_que_falta_de_todo(texto, caso)
        salida[nombre] = falla
    return salida


# «Menciona», cerca de lo que tiene que contestar (05-10-2026, aprobado por
# Yesid). En la batería del 05-10 el escrito B14-1 no nombró el artículo 450 y
# contó como bien: la palabra «INEXISTENTE» estaba en otra frase («POR
# CONSIDERARSE INEXISTENTE CUALQUIER DUPLICIDAD»). Con `menciona_junto_a` en el
# caso, la palabra tiene que estar a menos de `_CERCA` caracteres de ese dato.
_CERCA = 200


def _trae_la_formula(texto: str, palabras: list[str]) -> bool:
    """¿La lista del caso es la de la fórmula del auditor («SI SE CONFIRMA»,
    «RECONOCE ESE VALOR»…) y el motor la reconoce en el escrito?

    12-11-2026 (batería «al límite», tercera corrida, L005). El escrito decía «EL
    HOSPITAL VERIFICARÁ EL REGISTRO DE LAS PRUEBAS Y, DE SER CONFIRMADA LA
    DIFERENCIA, RECONOCERÁ EL VALOR OBJETADO DE $ 330.000»: el motor lo dio por
    bueno y no pidió segundo intento, y el Excel lo marcó «no contesta lo que se
    objeta», porque la lista del caso tiene siete frases y esa no es ninguna. Es
    lo mismo que pasó con `_niega_la_duplicidad` el 13-10: el Excel tiene que
    decir lo que dice el motor. Si TODAS las frases de la lista son la fórmula
    para el motor, se le pregunta a él (`trae_la_formula_del_auditor`); las
    demás listas («LECTURA», «RIPS», un número de contrato) siguen por palabras.
    Sin el motor, por palabras.
    """
    try:
        from app.services.glosa_service import trae_la_formula_del_auditor
    except Exception:  # noqa: BLE001 — sin el motor, la lista del caso
        return False
    return (
        bool(palabras)
        and all(trae_la_formula_del_auditor(p) for p in palabras)
        and trae_la_formula_del_auditor(texto)
    )


def _menciona(texto: str, caso: dict) -> bool:
    # 09-10-2026: sin tildes, como `no_dice`; así «CANULA» y «CÁNULA» son una sola.
    arriba = _sin_tildes(texto)
    palabras = [_sin_tildes(p) for p in caso.get("menciona") or []]
    junto_a = _sin_tildes(str(caso.get("menciona_junto_a") or "").strip())
    if not junto_a:
        return any(p in arriba for p in palabras) or _trae_la_formula(arriba, palabras)
    for m in re.finditer(rf"(?<![0-9A-Z]){re.escape(junto_a)}(?![0-9A-Z])", arriba):
        cerca = arriba[max(0, m.start() - _CERCA) : m.end() + _CERCA]
        if any(p in cerca for p in palabras):
            return True
    return False


def _lo_que_no_dice(caso: dict) -> str:
    falta = "no dice: " + " / ".join(caso.get("menciona") or [])
    if caso.get("menciona_junto_a"):
        falta += f" (junto a «{caso['menciona_junto_a']}»)"
    return falta


def _lo_que_falta_de_todo(texto: str, caso: dict) -> str | None:
    """«menciona_todo»: las listas del caso de las que el escrito no trae ninguna
    palabra, o None si trae al menos una de cada una (sin mirar tildes)."""
    arriba = _sin_tildes(texto)
    faltan = [
        grupo
        for grupo in caso.get("menciona_todo") or []
        if not any(_sin_tildes(p) in arriba for p in grupo)
        # La lista de la fórmula, como la reconoce el motor (12-11-2026, L005).
        and not _trae_la_formula(arriba, [_sin_tildes(p) for p in grupo])
    ]
    if not faltan:
        return None
    return "no dice: " + "; ni tampoco: ".join(" / ".join(g) for g in faltan)


# ── La corrida ────────────────────────────────────────────────────────────
def cargar_casos(
    ruta: Path = CASOS, solo: list[str] | None = None, bateria: str | None = None
) -> list[dict]:
    if bateria:
        ruta = BATERIAS[str(bateria)]
    casos = json.loads(ruta.read_text(encoding="utf-8"))["casos"]
    if solo:
        pedidos = set()
        for s in solo:
            pedidos |= casos_pedidos(s)
        casos = [c for c in casos if c["id"].upper() in pedidos]
    return casos


_RE_RANGO = re.compile(r"^([A-Z]+)(\d+)\s*-\s*(?:[A-Z]+)?(\d+)$")


def casos_pedidos(texto: str) -> set[str]:
    """«M001-M100» son los cien de esa tanda; «B05» es uno solo.

    10-11-2026: con 500 casos no se escriben uno por uno. El número conserva
    los ceros de la izquierda del primero (M001 … M100).
    """
    t = texto.strip().upper()
    m = _RE_RANGO.match(t)
    if not m:
        return {t} if t else set()
    letra, desde, hasta = m.group(1), m.group(2), m.group(3)
    ancho = len(desde)
    return {f"{letra}{n:0{ancho}d}" for n in range(int(desde), int(hasta) + 1)}


def factura_de_prueba(caso_id: str, vuelta: int) -> str:
    """Una factura inventada por caso y vuelta: «HUS99» + caso + vuelta + «000».

    Distinta en cada vuelta para que el motor no la tome por un reanálisis.
    """
    numero = int(re.sub(r"\D", "", caso_id) or 0)
    # La masiva (M001…M500) tiene su propio prefijo, HUS98: son 500 y no caben
    # entre los números de las otras (10-11-2026).
    if caso_id.upper().startswith("M"):
        return f"HUS98{numero:03d}{vuelta:02d}000"
    # Y la batería «al límite» (L001…L100), HUS96 (12-11-2026): HUS97 son las
    # facturas que nombran las glosas.
    if caso_id.upper().startswith("L"):
        return f"HUS96{numero:03d}{vuelta:02d}000"
    # La batería nueva (N01…) va del 501 en adelante: no comparte factura con
    # la primera (B01…), aunque las dos se corran el mismo día.
    if caso_id.upper().startswith("N"):
        numero += 500
    # Y la de casos súper difíciles (D01…), del 701 en adelante.
    elif caso_id.upper().startswith("D"):
        numero += 700
    return f"HUS99{numero:03d}{vuelta:02d}000"


def rips_de_prueba(caso: dict, factura: str = ""):
    """El RIPS que la batería le simula a un caso que trae «fecha_servicio», o None.

    12-11-2026 (batería «al límite»). Una factura inventada no tiene RIPS, y sin
    RIPS el motor no tiene la fecha del servicio (P-45): la batería masiva solo
    probaba el camino «sin la fecha». Con «fecha_servicio» en el caso, el motor
    recibe lo mismo que le da el lector de RIPS de una factura de verdad
    (`FechasAtencion`), con esa fecha como ingreso, egreso y primera atención.
    Solo lleva las fechas: para el motor la IA sigue sin haber recibido el RIPS
    (MG-03), así que el escrito no puede afirmar qué dice.
    """
    dia = caso.get("fecha_servicio")
    if not dia:
        return None
    from app.services.rips_fechas_atencion import FechasAtencion

    momento = datetime.strptime(str(dia)[:10], "%Y-%m-%d")
    return FechasAtencion(
        factura=factura,
        fecha_ingreso=momento,
        fecha_egreso=momento,
        tipo_atencion=str(caso.get("tipo_atencion") or "AMBULATORIO"),
        archivo="RIPS_de_prueba.json",
        primera_fecha=momento,
    )


def leer_hechas(jsonl: Path, codigo: str | None = None) -> dict[tuple[str, int], dict]:
    """Los análisis ya hechos de una corrida. Con `codigo`, solo los que escribió
    ese código del motor. Las filas escritas antes de que la batería guardara el
    código no lo traen (""), y un sello vacío («no se sabe qué código corre») no
    es igual a ningún otro, ni siquiera a otro vacío: con él no se retoma nada."""
    hechas: dict[tuple[str, int], dict] = {}
    if jsonl.is_file():
        for linea in jsonl.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                fila = json.loads(linea)
                if codigo is None or (codigo and fila.get("codigo", "") == codigo):
                    hechas[(fila["caso"], fila["vuelta"])] = fila
    return hechas


# ── 08-10-2026: cada análisis sabe qué código del motor lo escribió ───────
# La batería sigue la corrida del día donde quedó. Yesid la corrió a las 9:01
# y otra vez a las 10:26, después de que el autodespliegue bajara el #927: la
# segunda «siguió» la primera, el Excel salió con los 78 escritos de las 9:01,
# decía «0 min» y nada decía qué código los había escrito. Medir el cambio con
# ese Excel habría sido medir el código viejo (mandamiento 10).
def sello_del_codigo(repo: Path) -> str:
    """El commit del motor que corre, y si había cambios sin commitear, su huella.

    Es el mismo sello de `tools/medir_bateria_sin_ia.py` (`_commit`). No se
    comparte porque la medición también mide copias viejas del repositorio,
    que no traen esta función; una prueba vigila que digan lo mismo.
    """

    errores: list[str] = []

    def _git(*a: str) -> str:
        r = subprocess.run(
            ["git", "-C", str(repo), *a],
            capture_output=True,
            # Git entrega UTF-8; en Windows, sin esto, una «Í» en los cambios sin
            # commitear rompía la lectura y el sello salía vacío sin avisar.
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if r.stderr and r.stderr.strip():
            errores.append(r.stderr.strip())
        return r.stdout

    try:
        sello = _git("log", "-1", "--format=%h %ci").strip()
    except Exception as e:  # noqa: BLE001 — sin git: se lee la carpeta .git
        sello = ""
        errores.append(str(e))
    if not sello:
        # 09-10-2026 (batería 20261009_b2): en el PC el Excel salió con «Código
        # del motor: no se pudo saber» y sin decir por qué. Si git no responde
        # (por ejemplo, «dubious ownership» con el repositorio a nombre de otra
        # cuenta), el commit se lee de la carpeta .git y se dice qué contestó git.
        commit = _commit_de_la_carpeta_git(repo)
        if not commit:
            return ""
        motivo = errores[0].splitlines()[0][:150] if errores else "sin respuesta"
        return f"{commit[:8]} (leído de .git; git no respondió: {motivo})"
    try:
        if _git("status", "--porcelain", "--untracked-files=no").strip():
            import hashlib

            huella = hashlib.sha256(_git("diff", "HEAD").encode("utf-8", "replace")).hexdigest()
            sello += f" + cambios sin commitear (huella {huella[:10]})"
    except Exception:  # noqa: BLE001
        pass  # adorno: sin git a la vista, el sello sale sin la huella de los cambios; la prueba no cambia
    return sello


def _commit_de_la_carpeta_git(repo: Path) -> str:
    """El commit de HEAD leído de los archivos de .git, sin llamar a git."""
    try:
        git = repo / ".git"
        if git.is_file():  # una copia de trabajo extra: «gitdir: …»
            git = Path(git.read_text(encoding="utf-8").split(":", 1)[1].strip())
        comun = git
        if (git / "commondir").exists():
            comun = (git / (git / "commondir").read_text(encoding="utf-8").strip()).resolve()
        cabeza = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not cabeza.startswith("ref:"):
            return cabeza
        ref = cabeza.split(":", 1)[1].strip()
        for base in (git, comun):
            if (base / ref).is_file():
                return (base / ref).read_text(encoding="utf-8").strip()
        empacadas = comun / "packed-refs"
        if empacadas.is_file():
            for linea in empacadas.read_text(encoding="utf-8").splitlines():
                if linea.endswith(" " + ref):
                    return linea.split()[0]
    except (OSError, IndexError):
        pass  # adorno: sin git a la vista, el sello sale sin el commit; la prueba no cambia
    return ""


_COMMIT_COMPLETO = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def commit_del_motor(repo: Path) -> str:
    """El commit completo de HEAD y, si git contesta, la huella de lo que no está
    commiteado: «<commit> <huella>». Solo «<commit>» si git no contestó (se lee de
    la carpeta .git), y "" si no se sabe. Se comparan con `mismo_codigo`.

    14-10-2026 (batería b5dd0fd1, SM-07). Para ver si el motor cambió de código
    en plena corrida se comparaba el sello entero, que es texto: si git se
    demoraba o fallaba una sola vez, el mismo commit salía «2079988b (leído de
    .git; …)» en vez de «2079988 2026-…», y la batería paraba diciendo, en
    falso, que el autodespliegue había bajado otro código. El largo del commit
    corto también cambia con el tamaño del repositorio. El commit completo es
    el mismo lo dé git o la carpeta .git.

    14-10-2026 (revisión en contra, BAT-R3): con el commit solo, un archivo del
    motor copiado a mano en plena corrida (sin commit) ya no paraba la batería,
    y lo que se analizaba después quedaba guardado con el sello de antes. La
    protección del 08-10 era esa huella, la misma de `sello_del_codigo` (`git
    diff HEAD`), y vuelve.
    """
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        commit = r.stdout.strip()
    except Exception:  # noqa: BLE001 — sin git: se lee la carpeta .git
        commit = ""
    if not _COMMIT_COMPLETO.fullmatch(commit):
        commit = _commit_de_la_carpeta_git(repo)
        return commit if _COMMIT_COMPLETO.fullmatch(commit) else ""
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "diff", "HEAD"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except Exception:  # noqa: BLE001 — git no contestó: el commit solo
        return commit
    if r.returncode != 0:
        return commit
    import hashlib

    huella = hashlib.sha256(r.stdout.encode("utf-8", "replace")).hexdigest()[:12]
    return f"{commit} {huella if r.stdout else 'limpio'}"


def archivos_cambiados(repo: Path, tope: int = 12) -> list[str]:
    """Los archivos versionados que no están como en el commit, o [] si no se sabe.

    12-11-2026 (tanda 4 de la batería masiva). La corrida paró a los 6 de 100
    análisis con «el mismo commit, con otros cambios sin commitear», y ya al
    arrancar el sello decía «+ cambios sin commitear». El Excel no decía cuáles
    archivos eran, y desde fuera del PC no hubo cómo saberlo: cuando el
    autodespliegue aplica el código nuevo (`git reset --hard`), esa evidencia se
    borra. Ahora la batería los nombra al arrancar y al parar. Como mucho `tope`;
    si hay más, el último renglón dice cuántos faltan.
    """
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except Exception:  # noqa: BLE001 — sin git no se sabe: no se inventa
        return []
    if r.returncode != 0:
        return []
    # Cada renglón es «XY ruta»: dos letras de estado, un espacio y la ruta.
    rutas = [linea[3:].strip() for linea in r.stdout.splitlines() if linea[3:].strip()]
    if len(rutas) > tope:
        return rutas[:tope] + [f"… y {len(rutas) - tope} más"]
    return rutas


def mismo_codigo(antes: str, ahora: str) -> bool:
    """¿Los dos `commit_del_motor` dicen el mismo código? Si alguno no se sabe,
    o a uno le falta la huella porque git no contestó esa vez, se da por igual
    lo que se puede comparar: nunca se para por no saber (14-10-2026, BAT-R3)."""
    if not antes or not ahora:
        return True
    commit_antes, _, huella_antes = antes.partition(" ")
    commit_ahora, _, huella_ahora = ahora.partition(" ")
    if commit_antes != commit_ahora:
        return False
    return not huella_antes or not huella_ahora or huella_antes == huella_ahora


def etiqueta_del_codigo(codigo: str) -> str:
    """Lo corto del sello, para el nombre de una carpeta: el commit y la huella."""
    if not codigo.strip():
        return "sin_codigo"
    etiqueta = re.sub(r"[^0-9A-Za-z]", "", codigo.split()[0]) or "sin_codigo"
    huella = re.search(r"huella ([0-9a-f]+)", codigo)
    return etiqueta + (f"_{huella.group(1)}" if huella else "")


def _codigos_de(jsonl: Path) -> set[str]:
    return {f.get("codigo", "") for f in leer_hechas(jsonl).values()}


def elegir_corrida(base: Path, nombre: str, codigo: str) -> tuple[str, str]:
    """La corrida donde se trabaja y, si hubo que cambiarla, el aviso de por qué.

    Es la del nombre, salvo que ya tenga análisis escritos con otro código:
    entonces va aparte, con el commit en el nombre, y la de antes no se toca.
    Sin sello (git no contestó) nada cuenta como propio: si la corrida ya tiene
    análisis, va aparte.
    """
    propios = {codigo} if codigo else set()
    ajenos = _codigos_de(base / nombre / "resultados.jsonl") - propios
    if not ajenos:
        return nombre, ""
    raiz = f"{nombre}_{etiqueta_del_codigo(codigo)}"
    candidato, n = raiz, 1
    while _codigos_de(base / candidato / "resultados.jsonl") - propios:
        n += 1
        candidato = f"{raiz}_{n}"
    viejos = ", ".join(
        sorted(c or "sin anotar: de antes de que la batería guardara el código" for c in ajenos)
    )
    aviso = (
        f"La corrida «{nombre}» ya tiene análisis escritos con otro código del motor ({viejos}).\n"
        f"No se mezclan: esta va aparte, en {base / candidato}.\n"
        f"La de antes queda como estaba, en {base / nombre}."
    )
    return candidato, aviso


def copias_que_ya_no_se_siguen(base: Path, codigo: str, actual: str) -> list[Path]:
    """Las copias de la base de las corridas que quedaron a medias con otro
    código: ese código ya no está en el PC, así que nunca se van a seguir.
    Cada una pesa lo que la base (0,37 GB); el 07-10 cinco olvidadas ayudaron a
    llenar el disco C:.

    13-11-2026: de cualquier día. Solo se miraban las corridas del día, y las tres
    que quedaron cortadas el 12-11 (0,85 GB cada una) nadie las vio hasta que el
    disco C: del PC del motor llegó a 4,19 GB libres. La copia de una corrida que
    este mismo código todavía puede seguir no se nombra, sea del día que sea.
    """
    if not base.is_dir():
        return []
    copias = []
    for carpeta in sorted(p for p in base.iterdir() if p.is_dir()):
        copia = carpeta / "copia_de_la_base.db"
        if carpeta.name == actual or not copia.is_file():
            continue
        codigos = _codigos_de(carpeta / "resultados.jsonl")
        if codigos and not (codigo and codigo in codigos):
            copias.append(copia)
    return copias


def hay_otra_bateria_corriendo(base: Path, ahora: float | None = None) -> bool:
    """¿Hay un candado de otra batería renovado hace menos de 15 minutos? El mismo
    plazo con que lo cuenta el autodespliegue (`candado_de_la_corrida`)."""
    ahora = time.time() if ahora is None else ahora
    for candado in base.glob(f"{CANDADO_PREFIJO}*"):
        try:
            if ahora - candado.stat().st_mtime < CANDADO_VIGENTE:
                return True
        except OSError:
            continue  # adorno: un candado que se borró mientras se miraba no cuenta
    return False


def borrar_las_que_ya_no_se_siguen(copias: list[Path]) -> tuple[float, list[str]]:
    """Borra cada copia con su -wal y su -shm (13-11-2026). Devuelve los MB que
    se borraron y lo que Windows no dejó borrar, con la ruta, para hacerlo a mano.
    Lo que la corrida alcanzó a hacer sigue en su carpeta: el diario y el Excel."""
    megas, fallas = 0.0, []
    for copia in copias:
        try:
            tamano = copia.stat().st_size
            for archivo in (copia, *(copia.with_name(copia.name + s) for s in ("-wal", "-shm"))):
                archivo.unlink(missing_ok=True)
        except OSError as e:
            fallas.append(f"{copia} ({e})")
            continue
        megas += tamano / 1e6
    return megas, fallas


Analizador = Callable[[dict, str], Awaitable[dict]]


async def correr(
    casos: list[dict],
    analizar: Analizador,
    vueltas: int,
    jsonl: Path,
    pausa: float = 0.0,
    avisar: Callable[[str], None] = print,
    codigo: str = "",
    sello_actual: Callable[[], str] | None = None,
    commit: str = "",
    parada: dict | None = None,
) -> list[dict]:
    """Corre lo que falte y devuelve todas las filas (las de antes y las nuevas).

    Solo retoma lo que escribió este mismo `codigo` del motor (08-10-2026). Con
    `sello_actual`, después de cada análisis mira si el motor sigue con ese
    código: el autodespliegue hace `git reset` sobre el mismo repositorio, y el
    motor carga muchos módulos solo cuando los necesita, así que un análisis
    hecho después del cambio puede salir con pedazos del código nuevo.

    14-10-2026 (batería b5dd0fd1, SM-07): con `commit` (el completo, de
    `commit_del_motor`), `sello_actual` se compara con él y no con el texto del
    sello; si `sello_actual` no sabe qué código hay (""), no se para por eso.
    Si la corrida para, `parada` recibe el motivo, para que el Excel lo diga.
    La comparación es `mismo_codigo`: el commit y, cuando git contesta, la
    huella de lo que no está commiteado (revisión en contra, BAT-R3).
    """
    referencia = commit or codigo
    hechas = leer_hechas(jsonl, codigo)
    pendientes = [
        (c, v) for c in casos for v in range(1, vueltas + 1) if (c["id"], v) not in hechas
    ]
    if hechas:
        avisar(
            f"Ya estaban hechos {len(hechas)} análisis de esta corrida: sigo con los que faltan."
        )
    total = len(pendientes)
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    for n, (caso, vuelta) in enumerate(pendientes, start=1):
        factura = factura_de_prueba(caso["id"], vuelta)
        inicio = time.monotonic()
        corrida = await analizar(caso, factura)
        segundos = round(time.monotonic() - inicio, 1)
        ahora = sello_actual() if sello_actual is not None and referencia else ""
        if commit:
            cambio = not mismo_codigo(referencia, ahora)
        else:
            cambio = bool(ahora) and ahora != referencia
        if cambio:
            avisar(
                "\nOJO: el motor cambió de código en plena corrida (lo bajó el autodespliegue). "
                "Este análisis no se guarda y la corrida para aquí, para no mezclar dos códigos.\n"
                "Vuelva a correrla: irá aparte, con el código nuevo."
            )
            if parada is not None:
                if commit and ahora.partition(" ")[0] == referencia.partition(" ")[0]:
                    # 14-10-2026 (BAT-R3): el mismo commit, otros cambios sin commit.
                    que_cambio = (
                        f"(el mismo commit {referencia[:8]}, con otros cambios sin commitear: "
                        "por ejemplo, un archivo copiado a mano en el repositorio)"
                    )
                else:
                    que_cambio = (
                        f"(de {referencia[:8]} a {ahora[:8]}), casi siempre porque el "
                        "autodespliegue bajó otro código"
                    )
                parada["motivo"] = (
                    f"el código del motor cambió en plena corrida {que_cambio}. "
                    f"El análisis que iba ({caso['id']} vuelta {vuelta}) se hizo pero no se "
                    "guardó, para no mezclar dos códigos"
                )
                parada["cambio_el_codigo"] = True
            break
        r = corrida.get("resultado") or {}
        if corrida.get("ok"):
            corrida["argumento"], corrida["bloques"] = argumento_de(r.get("dictamen") or "")
        resultado = revisar(caso, corrida)
        fila = {
            "caso": caso["id"],
            "vuelta": vuelta,
            "factura": factura,
            "segundos": segundos,
            "ok": bool(corrida.get("ok")),
            "error": corrida.get("error") or "",
            "modelo": r.get("modelo_ia") or "",
            "glosa_id": r.get("glosa_id"),
            "bloqueado": bool(r.get("bloqueado_para_radicar")),
            "motivos_bloqueo": list(r.get("motivos_bloqueo") or []),
            # 07-10-2026: lo que el auditor completa antes de radicar y que no es
            # un defecto del escrito (el soporte, la fecha, la cifra de la tarifa).
            "faltan_datos": list(r.get("faltan_datos") or []),
            "accion_ia": r.get("accion_ia") or "",
            "chequeos": resultado,
            "argumento": corrida.get("argumento") or "",
            # 08-10-2026: el código del motor que escribió este análisis.
            "codigo": codigo,
            # 08-10-2026: cada llamada a la IA, y si fue el segundo intento.
            "llamadas_ia": list(corrida.get("llamadas_ia") or []),
            "avisos_del_reintento": list(corrida.get("avisos_del_reintento") or []),
        }
        with jsonl.open("a", encoding="utf-8") as f:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
        hechas[(caso["id"], vuelta)] = fila
        fallas = [k for k, v in resultado.items() if v]
        avisar(
            f"[{n}/{total}] {caso['id']} vuelta {vuelta}/{vueltas} · {caso['titulo'][:55]} … "
            f"{segundos:.0f} s · "
            + (f"{len(fallas)} falla(s): {', '.join(fallas)}" if fallas else "sin fallas")
            + (" · el motor lo marcó NO LISTO" if fila["bloqueado"] else "")
            + (
                " · listo, con un dato por completar"
                if fila["faltan_datos"] and not fila["bloqueado"]
                else ""
            )
        )
        if pausa and n < total:
            await asyncio.sleep(pausa)
    return filas_de(casos, hechas)


def filas_de(casos: list[dict], hechas: dict[tuple[str, int], dict]) -> list[dict]:
    """Las filas de los casos pedidos, en el orden de los casos y las vueltas."""
    orden = {c["id"]: i for i, c in enumerate(casos)}
    return sorted(
        (f for f in hechas.values() if f["caso"] in orden),
        key=lambda f: (orden[f["caso"]], f["vuelta"]),
    )


# ── 14-10-2026 (batería b5dd0fd1, SM-07): la corrida a medias se dice en el Excel
# La batería b5dd0fd1 paró en N15-2, a los 44 de 78 análisis, y el Excel no lo
# decía: el Resumen traía «44 análisis · 11 min» y N16 a N26 no aparecían en
# ninguna hoja. El aviso solo salió por la consola, que no viaja con el Excel.
def lo_que_no_corrio(
    casos: list[dict], vueltas: int, filas: list[dict]
) -> list[tuple[str, list[int]]]:
    """Por caso, en el orden de los casos, las vueltas que no tienen análisis."""
    hechas = {(f["caso"], f["vuelta"]) for f in filas}
    salida = []
    for c in casos:
        faltan = [v for v in range(1, vueltas + 1) if (c["id"], v) not in hechas]
        if faltan:
            salida.append((c["id"], faltan))
    return salida


def _vueltas_en_palabras(vueltas: list[int]) -> str:
    numeros = [str(v) for v in vueltas]
    if len(numeros) == 1:
        return f"vuelta {numeros[0]}"
    return "vueltas " + ", ".join(numeros[:-1]) + " y " + numeros[-1]


def renglones_de_la_corrida_a_medias(
    casos: list[dict], vueltas: int, filas: list[dict], parada: dict | None = None
) -> list[str]:
    """Lo que dice el Resumen, arriba, cuando la corrida no terminó. Vacío si terminó."""
    faltan = lo_que_no_corrio(casos, vueltas, filas)
    if not faltan:
        return []
    parada = parada or {}
    total = len(casos) * vueltas
    no_corrieron = sum(len(v) for _, v in faltan)
    enteros = [cid for cid, v in faltan if len(v) == vueltas]
    partes = [f"{cid} ({_vueltas_en_palabras(v)})" for cid, v in faltan if len(v) < vueltas]
    if enteros:
        partes.append(", ".join(enteros) + (" (ninguna vuelta)" if vueltas > 1 else ""))
    motivo = parada.get("motivo") or "no se sabe: el programa no alcanzó a anotar por qué paró"
    if parada.get("cambio_el_codigo"):
        seguir = (
            f"Al volver a correrla va aparte, con el código nuevo, y corre los {total} análisis "
            "desde el primero: los de esta corrida no se mezclan con los de otro código."
        )
    else:
        seguir = "Al volver a correrla el mismo día, con el mismo código, sigue donde quedó."
    return [
        f"CORRIDA A MEDIAS: {total - no_corrieron} de {total} análisis. Paró porque {motivo}.",
        f"No corrieron ({no_corrieron} análisis): " + "; ".join(partes) + ".",
        seguir,
    ]


def resumir(casos: list[dict], filas: list[dict]) -> list[dict]:
    """Por chequeo: en cuántas corridas aplicó, cuántas fallaron y cuántas de esas
    el motor NO frenó (se habrían radicado con el defecto)."""
    aplica: Counter = Counter()
    fallas: Counter = Counter()
    sin_freno: Counter = Counter()
    casos_con_falla: dict[str, set] = defaultdict(set)
    for f in filas:
        for nombre, motivo in f["chequeos"].items():
            aplica[nombre] += 1
            if motivo:
                fallas[nombre] += 1
                casos_con_falla[nombre].add(f["caso"])
                if not f["bloqueado"] and f["ok"]:
                    sin_freno[nombre] += 1
    salida = []
    for nombre, n in aplica.items():
        grupo, que = CHEQUEOS.get(nombre, ("?", nombre))
        salida.append(
            {
                "grupo": grupo,
                "chequeo": nombre,
                "que_quiere_decir": que,
                "corridas": n,
                "fallas": fallas[nombre],
                "porcentaje": round(100 * fallas[nombre] / n) if n else 0,
                "sin_freno": sin_freno[nombre],
                "casos": ", ".join(sorted(casos_con_falla[nombre])),
            }
        )
    return sorted(salida, key=lambda s: (-s["porcentaje"], -s["fallas"], s["chequeo"]))


def escribir_excel(
    casos: list[dict],
    filas: list[dict],
    ruta: Path,
    encabezado: list[str],
    vueltas: int | None = None,
) -> Path:
    """El Excel de la corrida. Con `vueltas`, «Por caso» también lista los casos
    que no corrieron (14-10-2026, SM-07); sin ese dato, solo los que tienen análisis."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    negrilla = Font(bold=True)
    gris = PatternFill("solid", fgColor="DCE6F1")
    rojo = PatternFill("solid", fgColor="F8D7DA")
    ajuste = Alignment(wrap_text=True, vertical="top")

    from openpyxl.utils import get_column_letter

    def _hoja(ws, titulos: list[str], anchos: list[int]) -> None:
        ws.append(titulos)
        for celda in ws[ws.max_row]:
            celda.font = negrilla
            celda.fill = gris
        for i, ancho in enumerate(anchos, start=1):
            ws.column_dimensions[get_column_letter(i)].width = ancho

    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"
    for linea in encabezado:
        ws.append([linea])
        # 14-10-2026 (SM-07): la corrida a medias se ve de lejos.
        if linea.startswith("CORRIDA A MEDIAS"):
            ws[ws.max_row][0].font = negrilla
            ws[ws.max_row][0].fill = rojo
    ws.append([])
    _hoja(
        ws,
        [
            "Tipo de falla",
            "Chequeo",
            "Qué quiere decir que falle",
            "Corridas",
            "Fallas",
            "% que falla",
            "Fallas que el motor NO frenó",
            "Casos donde falló",
        ],
        [24, 24, 60, 10, 10, 12, 16, 40],
    )
    for s in resumir(casos, filas):
        ws.append(
            [
                s["grupo"],
                s["chequeo"],
                s["que_quiere_decir"],
                s["corridas"],
                s["fallas"],
                s["porcentaje"],
                s["sin_freno"],
                s["casos"],
            ]
        )
        if s["fallas"]:
            for celda in ws[ws.max_row]:
                celda.fill = rojo
        for celda in ws[ws.max_row]:
            celda.alignment = ajuste

    por_caso = wb.create_sheet("Por caso")
    _hoja(
        por_caso,
        [
            "Caso",
            "Grupo",
            "Título",
            "Qué prueba",
            "Corridas",
            "Con alguna falla",
            "Qué falló",
            "Quién escribió",
            "Segundos (promedio)",
            # 14-10-2026 (SM-07): al final, para no correr las columnas de antes.
            "No corrió",
        ],
        [7, 20, 40, 45, 9, 11, 50, 28, 12, 22],
    )
    faltan = dict(lo_que_no_corrio(casos, vueltas, filas)) if vueltas else {}
    for caso in casos:
        suyas = [f for f in filas if f["caso"] == caso["id"]]
        if not suyas:
            if caso["id"] in faltan:
                por_caso.append(
                    [
                        caso["id"],
                        caso.get("grupo", ""),
                        caso["titulo"],
                        caso.get("que_prueba", ""),
                        0,
                        0,
                        "",
                        "",
                        "",
                        "NO CORRIÓ: " + _vueltas_en_palabras(faltan[caso["id"]]),
                    ]
                )
                for celda in por_caso[por_caso.max_row]:
                    celda.alignment = ajuste
                    celda.fill = rojo
            continue
        cuenta: Counter = Counter(k for f in suyas for k, v in f["chequeos"].items() if v)
        modelos = Counter(f["modelo"] or "sin dato" for f in suyas)
        por_caso.append(
            [
                caso["id"],
                caso.get("grupo", ""),
                caso["titulo"],
                caso.get("que_prueba", ""),
                len(suyas),
                sum(1 for f in suyas if any(f["chequeos"].values())),
                "; ".join(f"{k} {n}/{len(suyas)}" for k, n in cuenta.most_common()),
                "; ".join(f"{m} ×{n}" for m, n in modelos.most_common()),
                round(sum(f["segundos"] for f in suyas) / len(suyas), 1),
                _vueltas_en_palabras(faltan[caso["id"]]) if caso["id"] in faltan else "",
            ]
        )
        for celda in por_caso[por_caso.max_row]:
            celda.alignment = ajuste

    nombres = list(CHEQUEOS)
    detalle = wb.create_sheet("Detalle")
    _hoja(
        detalle,
        [
            "Caso",
            "Vuelta",
            "Factura (inventada)",
            "GL en la copia",
            "Modelo",
            "Segundos",
            "NO LISTO",
            "Error",
        ]
        + nombres
        # 08-10-2026: al final, para no correr las columnas de antes.
        + ["Llamadas a la IA", "Segundo intento"]
        # 09-10-2026: la recomendación de plata que dio el motor (N19).
        + ["Recomendación (accion_ia)"],
        [7, 7, 16, 10, 22, 9, 9, 30] + [18] * len(nombres) + [10, 45, 18],
    )
    for f in filas:
        detalle.append(
            [
                f["caso"],
                f["vuelta"],
                f["factura"],
                f["glosa_id"],
                f["modelo"],
                f["segundos"],
                "sí" if f["bloqueado"] else "no",
                f["error"][:300],
            ]
            + [
                (
                    "—"
                    if n not in f["chequeos"]
                    else ("FALLA: " + f["chequeos"][n] if f["chequeos"][n] else "ok")
                )
                for n in nombres
            ]
            + (
                [
                    len(f["llamadas_ia"]),
                    segundo_intento(f["llamadas_ia"], f.get("avisos_del_reintento")),
                ]
                if "llamadas_ia" in f
                else ["", "sin registro"]
            )
            + [f.get("accion_ia") or "—"]
        )
        for celda in detalle[detalle.max_row]:
            celda.alignment = ajuste

    escritos = wb.create_sheet("Escritos")
    _hoja(
        escritos,
        [
            "Caso",
            "Vuelta",
            "Por qué quedó NO LISTO",
            "El escrito (argumentación)",
            # Al final, para no correr las columnas de antes (07-10-2026).
            "Antes de radicar, complete (no es NO LISTO)",
        ],
        [7, 7, 45, 140, 45],
    )
    for f in filas:
        escritos.append(
            [
                f["caso"],
                f["vuelta"],
                "; ".join(f["motivos_bloqueo"]),
                f["argumento"][:32000],
                "; ".join(f.get("faltan_datos") or []),
            ]
        )
        for celda in escritos[escritos.max_row]:
            celda.alignment = ajuste

    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(ruta))
    return ruta


# ── El motor de verdad, sobre una copia de la base ────────────────────────
def copiar_base(origen: Path, destino: Path) -> None:
    """Copia la base SQLite con su diario (WAL) incluido, sin detener el motor."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    fuente = sqlite3.connect(f"file:{origen.as_posix()}?mode=ro", uri=True)
    try:
        copia = sqlite3.connect(str(destino))
        try:
            fuente.backup(copia)
        finally:
            copia.close()
    finally:
        fuente.close()


def ruta_sqlite(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    return Path(url[len("sqlite:///") :])


def corrida_completa(casos: list[dict], vueltas: int, filas: list[dict]) -> bool:
    """¿Quedó hecho cada caso en cada vuelta? Si no, la corrida se puede seguir."""
    hechas = {(f["caso"], f["vuelta"]) for f in filas}
    return all((c["id"], v) in hechas for c in casos for v in range(1, vueltas + 1))


def _soltar_el_motor() -> None:
    """Cierra las conexiones del motor a la copia: en Windows no se borra un archivo abierto."""
    database = sys.modules.get("app.database")
    if database is not None:
        database.engine.dispose()


def borrar_la_copia(carpeta: Path, soltar: Callable[[], None]) -> str:
    """Corrida completa: la copia de la base ya no hace falta (el Excel trae cada escrito).

    07-10-2026: cada corrida dejaba su copia (0,37 GB) y cinco de ellas ayudaron a
    llenar el disco C: del PC del motor. Si la corrida queda a medias, la copia NO
    se toca: con ella se sigue donde quedó.
    """
    copia = carpeta / "copia_de_la_base.db"
    if not copia.is_file():
        return ""
    megas = copia.stat().st_size / 1e6
    soltar()
    try:
        for archivo in (copia, *(copia.with_name(copia.name + s) for s in ("-wal", "-shm"))):
            archivo.unlink(missing_ok=True)
    except OSError as e:
        return f"No se pudo borrar la copia de la base ({e}). Se puede borrar a mano: {copia}"
    return f"Se borró la copia de la base ({megas:.0f} MB): la corrida terminó y el Excel trae cada escrito."


# ── 14-10-2026 (batería b5dd0fd1, SM-07): el candado para el autodespliegue ──
# La batería b5dd0fd1 paró en N15-2, a los 44 de 78 análisis: con toda
# probabilidad el autodespliegue bajó el #949 sobre el mismo repositorio y la
# batería paró para no mezclar dos códigos (sin comprobar en el PC). El
# autodespliegue solo le pregunta al servidor si hay alguien trabajando, y la
# batería corre en su propio proceso: nadie la veía. Ahora deja este archivo,
# uno por corrida, y lo renueva cada minuto mientras el proceso vive.
# `tools/autodeploy_motor_local.cmd` lo cuenta como «hay gente trabajando»
# mientras tenga menos de 15 minutos sin renovarse: una batería que se murió
# sin borrarlo no traba nada, y el techo de 3 horas del autodespliegue sigue.
CANDADO_PREFIJO = "EN_CURSO_"
CANDADO_LATIDO = 60.0
CANDADO_VIGENTE = 15 * 60.0


@contextmanager
def candado_de_la_corrida(
    base: Path, corrida: str, codigo: str, cada: float = CANDADO_LATIDO
) -> Iterator[Path | None]:
    """Deja el candado mientras dura el bloque y lo borra al salir, pase lo que pase.

    Si no se puede escribir, la batería corre igual (sin candado) y lo avisa.
    """
    candado = base / f"{CANDADO_PREFIJO}{os.getpid()}.txt"
    try:
        base.mkdir(parents=True, exist_ok=True)
        candado.write_text(
            "La batería de prueba de la IA está corriendo en este PC.\n"
            f"Corrida: {corrida}\n"
            f"Código del motor: {codigo or 'no se pudo saber'}\n"
            f"Desde: {datetime.now():%d-%m-%Y %H:%M}\n"
            "Mientras este archivo se renueve (cada minuto), el autodespliegue aplaza el\n"
            "código nuevo, hasta 3 horas. La batería lo borra al terminar o al cortarla.\n"
            "Si quedó de una batería que ya no corre, se puede borrar: a los 15 minutos\n"
            "sin renovarse el autodespliegue ya no lo tiene en cuenta.\n",
            encoding="utf-8",
        )
    except OSError as e:
        print(f"OJO: no se pudo dejar el candado para el autodespliegue ({e}).")
        yield None
        return
    alto = threading.Event()

    def _latir() -> None:
        while not alto.wait(cada):
            try:
                os.utime(candado, None)
            except OSError:
                pass  # adorno: si el candado no se deja tocar, envejece y a los 15 minutos ya no cuenta

    hilo = threading.Thread(target=_latir, name="candado_bateria", daemon=True)
    hilo.start()
    try:
        yield candado
    finally:
        alto.set()
        hilo.join(timeout=5)
        try:
            candado.unlink(missing_ok=True)
        except OSError:
            pass  # adorno: si el candado no se deja borrar, a los 15 minutos ya no cuenta


# ── 08-10-2026: cada llamada a la IA queda anotada en su análisis ───────
# La batería de las 14:01 (código 272c2759, con el segundo intento de las
# citas) no bajó las citas inventadas, y los análisis con cita no tardaron más:
# no se sabía si el segundo intento se pidió, si contestó o si falló. Los
# registros del motor solo salen por la consola. Ahora el Excel lo dice.
MARCA_DEL_REINTENTO = "TU RESPUESTA ANTERIOR TUVO DEFECTOS CRÍTICOS"
# La autocrítica corre después del segundo intento y puede reescribir el escrito.
MARCA_DE_LA_AUTOCRITICA = "El dictamen que generaste tiene un score de calidad"
BANDERAS_DEL_MOTOR = (
    "PRIMARY_AI",
    "QUALITY_GATE_ENABLED",
    "TOOL_USE_HABILITADO",
    "MULTI_AGENT_HABILITADO",
)


def anotar_llamadas(clase: Any) -> list[dict]:
    """Envuelve `clase._llamar_ia` y devuelve la lista donde se anota cada llamada:
    si era el segundo intento, cuánto tardó, qué modelo contestó y si falló."""
    llamadas: list[dict] = []
    original = clase._llamar_ia

    async def _anotada(self, system, user, *a, **k):
        pedido = str(user or "")
        nota = {
            "reintento": MARCA_DEL_REINTENTO in pedido,
            "autocritica": MARCA_DE_LA_AUTOCRITICA in pedido,
            "segundos": 0.0,
            "modelo": "",
            "error": "",
        }
        inicio = time.monotonic()
        try:
            texto, modelo = await original(self, system, user, *a, **k)
            nota["modelo"] = str(modelo or "")
            return texto, modelo
        except BaseException as e:
            nota["error"] = (f"{type(e).__name__}: {e}".strip(": "))[:300]
            raise
        finally:
            nota["segundos"] = round(time.monotonic() - inicio, 1)
            llamadas.append(nota)

    clase._llamar_ia = _anotada
    return llamadas


# Los avisos del motor sobre el segundo intento (`glosa_service`, R-CEREBRO #1).
# «Retry mejoró» es un aviso informativo que puede no salir; si el segundo
# intento contestó y no hay «no mejoró» ni un fallo, el motor se quedó con él.
AVISOS_DEL_REINTENTO = (
    "Retry no mejoró",
    "Retry IA por validación falló",
    "Validación post-gen no aplicada",
    "[AUTO-CRITICA] el refinamiento metió",
    "[AUTO-CRITICA] el refinamiento quitó",
    "[AUTO-CRITICA] refinamiento falló",
    "[AUTO-CRITICA] respuesta sin <argumento>",
)


def anotar_avisos(nombre_del_logger: str = "motor_glosas") -> list[str]:
    """Junta, mientras corre la batería, los avisos del motor sobre el reintento."""
    avisos: list[str] = []

    class _Avisos(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            try:
                mensaje = record.getMessage()
            except Exception:  # noqa: BLE001 — un aviso mal armado no tumba la batería
                return
            if any(a in mensaje for a in AVISOS_DEL_REINTENTO):
                avisos.append(re.sub(r"\s+", " ", mensaje)[:4000])

    logging.getLogger(nombre_del_logger).addHandler(_Avisos(level=logging.WARNING))
    return avisos


def segundo_intento(llamadas: list[dict], avisos: list[str] | None = None) -> str:
    """Lo que pasó con el segundo intento de un análisis, en palabras."""
    avisos = avisos or []
    apagada = [a for a in avisos if "Validación post-gen no aplicada" in a]
    pedidos = [ll for ll in llamadas if ll.get("reintento")]
    if not pedidos:
        if apagada:
            return (
                "no se pidió: la validación se apagó ("
                + apagada[0][:200]
                + ")"
                + (_lo_de_la_autocritica(llamadas, avisos))
            )
        return "no se pidió" + _lo_de_la_autocritica(llamadas, avisos)
    partes = []
    for ll in pedidos:
        if ll.get("error"):
            partes.append(f"se pidió y falló en {ll['segundos']:.0f} s: {ll['error'][:150]}")
        else:
            partes.append(
                f"se pidió y contestó {ll.get('modelo') or '?'} en {ll['segundos']:.0f} s"
            )
    no_mejoro = [a for a in avisos if "Retry no mejoró" in a]
    fallo = [a for a in avisos if "Retry IA por validación falló" in a]
    if len(pedidos) > 1:
        # 08-10-2026: un tercer intento cuando el segundo dejó algo que bloquea.
        respondieron = sum(1 for ll in pedidos if not ll.get("error"))
        # «falló» sale también cuando la llamada misma reventó, y esa ya no está
        # en `respondieron`: solo se resta el fallo de una que sí contestó
        # (revisión del 08-10).
        con_error = len(pedidos) - respondieron
        mejoraron = max(0, respondieron - len(no_mejoro) - max(0, len(fallo) - con_error))
        partes.append(
            f"se pidió {len(pedidos)} veces: mejoró en {mejoraron}, no mejoró en "
            f"{len(no_mejoro)}" + (f", falló en {len(fallo)}" if fallo else "")
        )
        if no_mejoro:
            partes.append("el último descartado: " + no_mejoro[-1].split("—", 1)[-1])
        return "; ".join(partes) + _lo_de_la_autocritica(llamadas, avisos)
    if no_mejoro:
        partes.append("el motor se quedó con la primera: " + no_mejoro[0].split("—", 1)[-1])
    elif fallo:
        partes.append("el reintento falló: " + fallo[0][:200])
    elif all(not ll.get("error") for ll in pedidos):
        partes.append("el motor se quedó con la segunda")
    return "; ".join(partes) + _lo_de_la_autocritica(llamadas, avisos)


def _lo_de_la_autocritica(llamadas: list[dict], avisos: list[str]) -> str:
    autocritica = [ll for ll in llamadas if ll.get("autocritica")]
    if not autocritica:
        return ""
    # 09-10-2026 (batería 71cab92a, N10-1): la reescritura se descarta por
    # varias razones, un aviso por cada una; antes toda se leía «con citas
    # graves». Se dice cuál, con el dato que trae el aviso.
    razones = []
    for a in avisos:
        m = re.search(
            r"el refinamiento ((?:metió|quitó).*?)(?:: se queda el escrito anterior|$)", a
        )
        if not m:
            continue
        if m.group(1).startswith("metió hallazgos graves"):
            razones.append("lo reescribió con citas graves")
        else:
            razones.append(m.group(1))
    if razones:
        return "; la autocrítica " + " y ".join(dict.fromkeys(razones)) + " y se descartó"
    if any("respuesta sin <argumento>" in a for a in avisos):
        return "; la autocrítica contestó sin un escrito utilizable y se descartó"
    if any("refinamiento falló" in a for a in avisos) or any(ll.get("error") for ll in autocritica):
        return "; la autocrítica falló"
    return "; después la autocrítica lo reescribió"


def resumen_de_los_reintentos(filas: list[dict]) -> str:
    """Un renglón para el Resumen: cuántos segundos intentos hubo y cómo les fue."""
    con_registro = [f for f in filas if "llamadas_ia" in f]
    if not con_registro:
        return ""
    pedidos = [ll for f in con_registro for ll in f["llamadas_ia"] if ll.get("reintento")]
    fallaron = [ll for ll in pedidos if ll.get("error")]
    analisis = sum(1 for f in con_registro if any(ll.get("reintento") for ll in f["llamadas_ia"]))
    renglon = (
        f"Segundos intentos: se pidieron en {analisis} de {len(con_registro)} análisis; "
        f"contestaron {len(pedidos) - len(fallaron)}, fallaron {len(fallaron)}."
    )
    if fallaron:
        comun = Counter(ll["error"].split(":")[0] for ll in fallaron).most_common(1)[0]
        renglon += f" El error más común: {comun[0]} ({comun[1]})."
    return renglon


def _preparar_motor(carpeta: Path, ensayo: bool, avisar: Callable[[str], None]) -> Analizador:
    """Apunta el motor a una copia de la base y devuelve cómo analizar un caso.

    Nada del motor se importa antes de redirigir la base: si algo ya la tenía
    abierta, se aborta en vez de arriesgar la base de verdad.
    """
    os.environ["GLOSA_GRABAR_GLOSAS"] = "0"
    sys.path.insert(0, str(RAIZ))
    from app.core import config as _config

    real = ruta_sqlite(_config.get_settings().database_url)
    if real is None:
        raise SystemExit("La base del motor no es SQLite: esta batería solo sabe copiar SQLite.")
    if not real.is_file() or real.stat().st_size == 0:
        raise SystemExit(
            f"No encuentro la base del motor en {real}. Córralo desde C:\\motor-glosas\\repo."
        )
    copia = carpeta / "copia_de_la_base.db"
    if not copia.is_file():
        avisar(f"Copiando la base del motor ({real.stat().st_size / 1e6:.0f} MB) a {copia} …")
        copiar_base(real, copia)
    os.environ["DATABASE_URL"] = f"sqlite:///{copia.as_posix()}"
    _config.get_settings.cache_clear()
    if "app.database" in sys.modules:
        raise SystemExit("La base del motor ya estaba abierta: no se corre nada.")
    import app.database as database

    usada = ruta_sqlite(str(database.engine.url)) or Path("?")
    if usada.resolve() != copia.resolve():
        raise SystemExit(f"El motor no quedó apuntando a la copia ({usada}): no se corre nada.")
    avisar(f"Trabajando sobre la copia: {copia}")

    import app.services.soportes_autodiscovery_service as sas
    from app.api.routers.analizar import _analizar_impl, get_glosa_service
    from app.models.db import UsuarioRecord
    from fastapi import HTTPException

    import app.services.glosa_service as gs

    class _SinSoportes:
        """Son facturas inventadas: no tienen soportes, y no se recorre el disco."""

        def lookup(self, factura, auto_rebuild=True):
            return []

        def stats(self):
            return {}

    sas.get_indexer = lambda: _SinSoportes()
    # Sin RIPS, salvo el que la batería le simula al caso que trae
    # «fecha_servicio» (`rips_de_prueba`). Se analiza un caso a la vez.
    rips_del_caso: dict = {"rips": None}
    gs._fechas_del_rips = lambda data: rips_del_caso["rips"]

    if ensayo:
        avisar("ENSAYO: no se llama a la IA; cada escrito es un texto de prueba.")

        _texto_de_ensayo = (
            "ESE HUS NO ACEPTA LA GLOSA POR CUANTO LA OBJECIÓN NO PRECISA EL HECHO CONCRETO QUE "
            "LA SUSTENTA NI EL SOPORTE QUE ECHA DE MENOS, COMO LO EXIGE EL MANUAL ÚNICO DE "
            "GLOSAS, DEVOLUCIONES Y RESPUESTAS. ESTE ES UN TEXTO DE ENSAYO DE LA BATERÍA DE "
            "PRUEBA: NO LO ESCRIBIÓ NINGUNA IA Y SOLO SIRVE PARA COMPROBAR QUE EL MOTOR, LA "
            "COPIA DE LA BASE, LOS CHEQUEOS Y EL EXCEL FUNCIONAN DE PUNTA A PUNTA ANTES DE LA "
            "CORRIDA DE VERDAD. LA ENTIDAD PUEDE SOLICITAR LOS DOCUMENTOS QUE ESTIME "
            "NECESARIOS Y EL HOSPITAL LOS PONDRÁ A SU DISPOSICIÓN. EN CONSECUENCIA, SE SOLICITA "
            "EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO ÍNTEGRO DE LO FACTURADO."
        )

        async def _sin_ia(self, system, user, eps="", codigo="", **k):
            return (
                f"<paciente>N/A</paciente><argumento>{_texto_de_ensayo}</argumento>",
                "ensayo",
            )

        gs.GlosaService._llamar_ia = _sin_ia

    llamadas = anotar_llamadas(gs.GlosaService)
    avisos = anotar_avisos()

    db = database.SessionLocal()
    try:
        usuario = (
            db.query(UsuarioRecord)
            .filter(UsuarioRecord.activo == 1)
            .order_by(UsuarioRecord.id)
            .first()
        )
        if usuario is None:
            usuario = UsuarioRecord(
                email="bateria.ia@prueba.local", nombre="Batería IA", rol="AUDITOR", activo=1
            )
            db.add(usuario)
            db.commit()
        usuario_id = usuario.id
    finally:
        db.close()
    servicio = get_glosa_service()
    # 12-11-2026 (G-24): sin la orden expresa, el servicio no puede quedar con
    # un proveedor de pago a la mano. Si quedó, no se corre nada.
    if not _IA_DE_PAGO["prendida"]:
        quedaron = proveedores_de_pago_prendidos(servicio)
        if quedaron:
            raise SystemExit(
                "No se pudo apagar la IA de pago ("
                + " y ".join(quedaron)
                + " siguen con clave): no se corre nada."
            )

    async def analizar(caso: dict, factura: str) -> dict:
        desde, desde_avisos = len(llamadas), len(avisos)
        corrida = await _analizar_uno(caso, factura)
        corrida["llamadas_ia"] = llamadas[desde:]
        corrida["avisos_del_reintento"] = avisos[desde_avisos:]
        return corrida

    async def _analizar_uno(caso: dict, factura: str) -> dict:
        db = database.SessionLocal()
        try:
            yo = db.get(UsuarioRecord, usuario_id)
            rips_del_caso["rips"] = rips_de_prueba(caso, factura)
            r = await _analizar_impl(
                eps=caso["eps"],
                etapa=caso.get("etapa", "INICIAL"),
                fecha_radicacion=caso.get("fecha_radicacion"),
                fecha_recepcion=caso.get("fecha_recepcion"),
                valor_aceptado="0",
                tabla_excel=caso["glosa"],
                numero_factura=factura,
                numero_radicado=None,
                tono="conciliador",
                modo_respuesta="defender",
                valor_aceptado_parcial=0.0,
                usar_pdf_nativo_soportes=False,
                trace_id=None,
                archivos=None,
                db=db,
                service=servicio,
                current_user=yo,
            )
            datos = r.model_dump(mode="json") if hasattr(r, "model_dump") else dict(r)
            return {"ok": True, "resultado": datos}
        except HTTPException as e:
            return {"ok": False, "error": f"{e.status_code}: {e.detail}"}
        except Exception as e:  # noqa: BLE001 — cada caso se informa, ninguno tumba la corrida
            return {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
        finally:
            rips_del_caso["rips"] = None
            db.close()

    return analizar


# 28-10-2026 — el comienzo del documento de la batería de casos súper difíciles.
# Las otras dos usan el de la primera (sin cambios).
ENCABEZADO_DIFICILES = [
    "# Batería de casos súper difíciles — Motor de Glosas HUS",
    "",
    "{n} casos **inventados** (sin pacientes reales, con facturas que no existen) en los que "
    "cada glosa junta dos o más trampas a la vez. Apuntan a lo que la calificación a mano del "
    "28-10-2026 encontró que sigue fallando: normas con un contenido que no tienen, afirmar "
    "sin prueba, conceder lo que objeta la entidad y no contestar la causal. Ninguno repite "
    "un caso de las baterías B01… y N01…. Lo pidió Yesid el 28-10-2026: «dame ejemplos para "
    "probar la IA de casos super dificiles de glosas».",
    "",
    "## Cómo se usan",
    "",
    "- **Solos, con el bot (recomendado):** en el PC del motor, "
    "`tools\\PROBAR_IA_DIFICILES.cmd` (doble clic, sesión normal). Hace lo mismo que "
    "`tools\\PROBAR_IA.cmd`: copia de la base, 3 vueltas por caso y un Excel con «falla X "
    "de 3». Primero `.\\tools\\PROBAR_IA_DIFICILES.cmd --ensayo` (sin IA, en segundos).",
    "- **A mano:** en «Analizar glosa», escoja la entidad y la etapa del caso, pegue el "
    "texto de la glosa y ponga el número de factura inventado. Las fechas, solo donde el "
    "caso las trae. Después borre esas glosas de prueba.",
    "- **Para calificar a ojo:** cada caso dice por qué es difícil y qué debe salir bien. "
    "Los chequeos automáticos no ven todo: lo que solo se ve leyendo está en «Lo que debe "
    "salir bien».",
    "",
]


# 12-11-2026 — el comienzo del documento de la batería «al límite».
ENCABEZADO_LIMITE = [
    "# Batería «al límite» — Motor de Glosas HUS",
    "",
    "{n} casos **inventados** (sin pacientes reales, con facturas que no existen): las glosas "
    "más difíciles. Cada una junta dos o más trampas, o dice lo de siempre de una forma que el "
    "motor no ha visto. Lo pidió Yesid el 12-11-2026: «seguimos presionando a la IA y "
    "llevandola al limite con las pruebas».",
    "",
    "## Cómo se usan",
    "",
    "- **Con el bot:** en el PC del motor, `tools\\PROBAR_IA_LIMITE.cmd` (sesión normal, sin "
    "administrador). Primero `.\\tools\\PROBAR_IA_LIMITE.cmd --ensayo` (sin IA, uno o dos minutos).",
    "- **A mano:** en «Analizar glosa», con la entidad, la etapa, las fechas y el texto del "
    "caso. Los casos que traen «fecha del servicio» no se pueden repetir a mano: una factura "
    "inventada no tiene RIPS, y esa fecha solo se la simula la batería.",
    "- **Para calificar a ojo:** cada caso dice por qué es difícil y qué debe salir bien. Los "
    "chequeos automáticos no ven todo.",
    "",
]


def documento_de_la_bateria(casos: list[dict], encabezado: list[str] | None = None) -> str:
    """La batería como documento para leer o pegar a mano (se pasa a Word con
    `tools/md_a_word.py`). Sale de `bateria_ia_casos.json`: nunca se desactualiza.
    Con `encabezado` (una lista de renglones; «{n}» es el número de casos), ese es el
    comienzo del documento en vez del de la primera batería."""
    if encabezado is not None:
        return _documento(casos, [r.replace("{n}", str(len(casos))) for r in encabezado])
    return _documento(casos, None)


def _documento(casos: list[dict], encabezado: list[str] | None) -> str:
    lineas = encabezado or [
        "# Batería de prueba de la IA — Motor de Glosas HUS",
        "",
        f"{len(casos)} casos **inventados** (sin pacientes reales, con facturas que no existen) "
        "para saber en qué falla la IA del motor, y en qué falla siempre. Cada caso ataca un "
        "punto débil conocido. Lo pidió Yesid el 30-09-2026.",
        "",
        "## Cómo se usan",
        "",
        "- **Solos, con el bot (recomendado):** en el PC del motor, `tools\\PROBAR_IA.cmd` "
        "(doble clic, sesión normal). Corre todos los casos 3 veces sobre una copia de la base "
        "(las glosas de prueba no quedan en la de verdad), revisa cada escrito y deja un Excel "
        "con «falla X de 3» por tipo de falla. Primero `.\\tools\\PROBAR_IA.cmd --ensayo` "
        "(sin IA, en segundos) para ver que todo corre.",
        "- **Volver a correrla:** si se corta, al correrla otra vez el mismo día sigue donde "
        "quedó, siempre que el motor tenga el mismo código. Si el autodespliegue bajó otro "
        "código, va aparte, en una carpeta con el commit, y la de antes no se toca. Si lo baja "
        "en plena corrida, la batería para y avisa, para no mezclar dos códigos. El Excel "
        "dice con qué código se corrió. Para repetirla con el mismo código: "
        "`--corrida <otro nombre>`.",
        # 14-10-2026 (batería b5dd0fd1, SM-07).
        "- **Mientras corre:** la batería deja un candado en `data\\pruebas_ia\\EN_CURSO_…` y "
        "el autodespliegue aplaza el código nuevo hasta que termine (como mucho 3 horas). Si "
        "aun así para a medias, el Resumen del Excel lo dice arriba («CORRIDA A MEDIAS»), con "
        "el motivo y los casos que no corrieron.",
        "- **A mano:** en «Analizar glosa», escoja la entidad y la etapa del caso, pegue el "
        "texto de la glosa y ponga el número de factura inventado. Las fechas, solo donde el "
        "caso las trae. Después borre esas glosas de prueba.",
        "",
        "Cada caso dice qué debe salir bien. Si sale mal, es una falla de la IA o del motor.",
        "",
    ]
    grupo_actual = None
    for caso in casos:
        if caso.get("grupo") != grupo_actual:
            grupo_actual = caso.get("grupo")
            lineas += [f"## {grupo_actual}", ""]
        lineas += [f"### {caso['id']} — {caso['titulo']}", ""]
        lineas.append(f"- **Qué prueba:** {caso.get('que_prueba', '')}")
        if caso.get("por_que_es_dificil"):
            lineas.append(f"- **Por qué es difícil:** {caso['por_que_es_dificil']}")
        lineas.append(f"- **Entidad:** {caso['eps']} · **Etapa:** {caso.get('etapa', 'INICIAL')}")
        lineas.append(f"- **Factura (inventada):** {factura_de_prueba(caso['id'], 1)}")
        if caso.get("fecha_radicacion") or caso.get("fecha_recepcion"):
            lineas.append(
                f"- **Fechas:** radicación {caso.get('fecha_radicacion') or '—'}, "
                f"recepción de la glosa {caso.get('fecha_recepcion') or '—'}"
            )
        if caso.get("fecha_servicio"):
            lineas.append(
                f"- **Fecha del servicio:** {caso['fecha_servicio']} (se la simula la batería "
                "con un RIPS de prueba; a mano no se puede repetir)"
            )
        lineas += ["- **Texto de la glosa** (para pegar):", "", "```", caso["glosa"], "```", ""]
        revisa = [CHEQUEOS[c][1] for c in chequeos_del_caso(caso) if c in CHEQUEOS]
        lineas.append("**Si sale mal, se ve así:**")
        lineas.append("")
        lineas += [f"- {r}" for r in revisa]
        if caso.get("menciona"):
            junto = (
                f" (junto a «{caso['menciona_junto_a']}»)" if caso.get("menciona_junto_a") else ""
            )
            lineas.append(f"- No menciona: {' / '.join(caso['menciona'])}{junto}")
        for grupo in caso.get("menciona_todo") or []:
            lineas.append(f"- No menciona: {' / '.join(grupo)}")
        if caso.get("valor_principal"):
            lineas.append(f"- El valor del código principal no es {caso['valor_principal']}")
        if caso.get("no_dice"):
            lineas.append("- Dice alguna de estas frases: " + " / ".join(caso["no_dice"]))
        lineas.append("")
        if caso.get("lo_que_debe_salir"):
            lineas += ["**Lo que debe salir bien:**", "", caso["lo_que_debe_salir"], ""]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--vueltas", type=int, default=3, help="cuántas veces se corre cada caso")
    parser.add_argument(
        "--casos",
        default="",
        help="solo estos casos, separados por coma (B05,B18), o una tanda (M001-M100)",
    )
    parser.add_argument(
        "--pausa", type=float, default=5.0, help="segundos entre un análisis y otro"
    )
    parser.add_argument(
        "--corrida", default=f"{datetime.now():%Y%m%d}", help="nombre de la corrida"
    )
    parser.add_argument(
        "--nueva", action="store_true", help="empezar de cero, sin seguir la anterior"
    )
    parser.add_argument(
        "--ensayo", action="store_true", help="sin llamar a la IA: prueba que todo corre"
    )
    parser.add_argument("--listar", action="store_true", help="mostrar los casos y salir")
    parser.add_argument(
        "--con-ia-de-pago",
        dest="con_ia_de_pago",
        action="store_true",
        help="deja que el motor llame a Anthropic y a Gemini, como en la página (cuesta plata). "
        "Sin esto la batería corre solo con Groq (G-24)",
    )
    parser.add_argument(
        "--bateria",
        choices=sorted(BATERIAS),
        default="1",
        help="1 = la primera (B01…), 2 = la nueva del 05-10-2026 (N01…), "
        "3 = la de casos súper difíciles del 28-10-2026 (D01…), "
        "4 = la masiva del 10-11-2026 (M001…M500), "
        "5 = la de casos al límite del 12-11-2026 (L001…L100)",
    )
    parser.add_argument("--documento", default="", help="escribir la batería como .md y salir")
    args = parser.parse_args(argv)

    casos = cargar_casos(solo=args.casos.split(",") if args.casos else None, bateria=args.bateria)
    if args.documento:
        encabezado = {"3": ENCABEZADO_DIFICILES, "5": ENCABEZADO_LIMITE}.get(args.bateria)
        Path(args.documento).write_text(
            documento_de_la_bateria(casos, encabezado), encoding="utf-8"
        )
        print(f"Documento: {args.documento}")
        return 0
    if args.listar:
        for c in casos:
            print(
                f"{c['id']}  [{c.get('grupo', '')}]  {c['titulo']}  —  prueba: {c.get('que_prueba', '')}"
            )
        return 0
    if not casos:
        print("No hay casos con esos códigos.")
        return 2

    # 12-11-2026 (G-24): sin `--con-ia-de-pago`, las claves de los proveedores
    # de pago quedan vacías ANTES de que el motor se cargue. Al salir, el
    # entorno vuelve a como estaba (aquí el proceso termina; en las pruebas no).
    prendida = bool(getattr(args, "con_ia_de_pago", False))
    como_estaban = {clave: os.environ.get(clave) for clave in CLAVES_DE_PAGO}
    _IA_DE_PAGO["prendida"] = prendida
    if not prendida:
        apagar_ia_de_pago()
    try:
        return _correr_la_bateria(args, casos, prendida)
    finally:
        _IA_DE_PAGO["prendida"] = False
        for clave, valor in como_estaban.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def _correr_la_bateria(args: argparse.Namespace, casos: list[dict], ia_de_pago: bool) -> int:
    """La corrida: lo que hacía `main` después de leer los casos."""
    nombre = (
        args.corrida
        + ("_b" + args.bateria if args.bateria != "1" else "")
        + ("_ensayo" if args.ensayo else "")
        # Con IA de pago va aparte: no se mezclan escritos de Claude con los de Groq.
        + ("_pago" if ia_de_pago else "")
    )
    codigo = sello_del_codigo(RAIZ)
    del_dia = nombre
    nombre, aviso_codigo = elegir_corrida(CARPETA, del_dia, codigo)
    carpeta = CARPETA / nombre
    jsonl = carpeta / "resultados.jsonl"
    # «--nueva» borra lo de la corrida que se va a usar, nunca la de otro código.
    if args.nueva and jsonl.is_file():
        jsonl.unlink()
    total = len(casos) * args.vueltas
    print(
        f"Batería de prueba de la IA: {len(casos)} casos × {args.vueltas} vueltas = {total} análisis.\n"
        f"Corrida «{nombre}» en {carpeta}\n"
        f"Código del motor: {codigo or 'no se pudo saber (¿falta git?)'}\n"
        "Cada análisis llama a la IA 1 a 4 veces. Se puede cortar con Ctrl+C y seguir después,\n"
        "mientras el motor no cambie de código.\n"
    )
    if not codigo:
        print("Sin saber el código del motor no se retoma nada: todo se corre de nuevo.\n")
    # 12-11-2026 (tanda 4 de la masiva): si el repositorio no está como en GitHub,
    # se dice cuáles archivos son antes de gastar un solo análisis.
    cambiados_al_arrancar = archivos_cambiados(RAIZ)
    if cambiados_al_arrancar:
        print(
            "OJO: en el repositorio hay archivos que no están como en GitHub:\n"
            + "\n".join(f"  {a}" for a in cambiados_al_arrancar)
            + "\nSi alguno cambia mientras corre (alguien lo copia o lo edita), la batería "
            "para, para no mezclar dos códigos.\n"
        )
    if aviso_codigo:
        print(aviso_codigo + "\n")
    olvidadas = copias_que_ya_no_se_siguen(CARPETA, codigo, carpeta.name)
    # 13-11-2026: se borran solas, salvo que otra batería esté corriendo o que no se
    # sepa el código del motor; entonces solo se avisa, como antes.
    if olvidadas and codigo and not hay_otra_bateria_corriendo(CARPETA):
        megas, fallas = borrar_las_que_ya_no_se_siguen(olvidadas)
        if len(fallas) < len(olvidadas):
            print(
                f"Se borraron {len(olvidadas) - len(fallas)} copia(s) de la base de corridas "
                f"que quedaron a medias con otro código ({megas:.0f} MB): ya no se podían "
                "seguir. Lo que alcanzaron a correr sigue en su carpeta, con su Excel.\n"
            )
        if fallas:
            print(
                "No se pudieron borrar; bórrelas a mano:\n"
                + "\n".join(f"  {f}" for f in fallas)
                + "\n"
            )
    elif olvidadas:
        por_que = "hay otra batería corriendo" if codigo else "no se sabe el código del motor"
        print(
            f"Hay {len(olvidadas)} copia(s) de la base de corridas que quedaron a medias con otro "
            f"código ({sum(c.stat().st_size for c in olvidadas) / 1e6:.0f} MB en total). "
            f"No se borran porque {por_que}; bórrelas si no las necesita:\n"
            + "\n".join(f"  {c}" for c in olvidadas)
            + "\n"
        )
    previas = set(leer_hechas(jsonl, codigo))
    ya_estaba_completa = all(
        (c["id"], v) in previas for c in casos for v in range(1, args.vueltas + 1)
    )
    # 14-10-2026 (SM-07): el commit completo, para ver si cambia en plena corrida;
    # con la huella de lo que no está commiteado (BAT-R3).
    commit = commit_del_motor(RAIZ)
    parada: dict = {}
    # Los casos que el motor manda a Claude; se cuentan con el motor ya cargado.
    para_claude: list[tuple[str, str]] | None = None
    # El candado va desde antes de copiar la base hasta que deja de correr.
    candado = ExitStack()
    if not ya_estaba_completa:
        candado.enter_context(candado_de_la_corrida(CARPETA, nombre, codigo))
    try:
        if ya_estaba_completa:
            # Ya está todo hecho con este código: no hace falta copiar la base.
            async def analizar(caso: dict, factura: str) -> dict:
                raise AssertionError("no quedaba nada por correr")

        else:
            analizar = _preparar_motor(carpeta, args.ensayo, print)
            # El motor ya apunta a la copia: se puede usar su regla para contar.
            para_claude = casos_para_claude(casos)
            aviso_ia = aviso_de_la_ia_de_pago(ia_de_pago, para_claude, args.vueltas, args.ensayo)
            print("\n".join(aviso_ia) + "\n")
        inicio = time.monotonic()
        try:
            filas = asyncio.run(
                correr(
                    casos,
                    analizar,
                    args.vueltas,
                    jsonl,
                    pausa=args.pausa,
                    codigo=codigo,
                    sello_actual=(lambda: commit_del_motor(RAIZ)) if commit else None,
                    commit=commit,
                    parada=parada,
                )
            )
        except KeyboardInterrupt:
            print("\nCortado. Lo hecho quedó guardado: vuelva a correrlo para seguir.")
            parada.setdefault("motivo", "se cortó a mano (Ctrl+C)")
            filas = filas_de(casos, leer_hechas(jsonl, codigo))
    finally:
        candado.close()
    minutos = (time.monotonic() - inicio) / 60
    if parada.get("cambio_el_codigo"):
        cambiados_al_parar = archivos_cambiados(RAIZ)
        if cambiados_al_parar:
            parada["motivo"] += (
                ". Archivos del repositorio que no estaban como en el commit al parar: "
                + ", ".join(cambiados_al_parar)
            )
    a_medias = renglones_de_la_corrida_a_medias(casos, args.vueltas, filas, parada)
    modelos = Counter(f["modelo"] or "sin dato" for f in filas)
    retomadas = sum(1 for f in filas if (f["caso"], f["vuelta"]) in previas)
    nuevas = len(filas) - retomadas
    if not retomadas:
        retomada = []
    elif not nuevas:
        retomada = [
            f"Retomada: los {retomadas} análisis ya estaban hechos con este mismo código; "
            "no se corrió ninguno nuevo."
        ]
    else:
        retomada = [
            f"Retomada: {retomadas} de los {len(filas)} análisis ya estaban hechos con este "
            f"mismo código; {nuevas} se {'corrió' if nuevas == 1 else 'corrieron'} ahora."
        ]
    encabezado = [
        "Batería de prueba de la IA — Motor de Glosas HUS (casos inventados, sin pacientes)",
        # 14-10-2026 (SM-07): si no terminó, es lo primero que se lee.
        *a_medias,
        f"Corrida «{nombre}» · {datetime.now():%d-%m-%Y %H:%M} · {len(filas)} análisis · {minutos:.0f} min",
        f"Código del motor: {codigo or 'no se pudo saber'}",
        *(
            [
                "Archivos del repositorio que no estaban como en GitHub al arrancar: "
                + ", ".join(cambiados_al_arrancar)
            ]
            if cambiados_al_arrancar
            else []
        ),
        "Banderas del motor: "
        + " · ".join(f"{b}={os.environ.get(b, '') or '(sin poner)'}" for b in BANDERAS_DEL_MOTOR),
        # 12-11-2026 (G-24). Si todo estaba hecho no se cargó el motor y no se contó.
        *(
            []
            if ya_estaba_completa
            else [renglon_de_la_ia_de_pago(ia_de_pago, para_claude, args.ensayo)]
        ),
        *retomada,
        *[r for r in [resumen_de_los_reintentos(filas)] if r],
        "Quién escribió: " + "; ".join(f"{m} ×{n}" for m, n in modelos.most_common()),
        "«Fallas que el motor NO frenó» = el escrito tenía el defecto y el motor no lo marcó NO LISTO.",
    ]
    excel = escribir_excel(
        casos, filas, carpeta / f"BATERIA_IA_{nombre}.xlsx", encabezado, vueltas=args.vueltas
    )
    print("\nRESUMEN (lo que más falla primero):")
    for s in resumir(casos, filas):
        if s["fallas"]:
            print(
                f"  {s['porcentaje']:>3}%  {s['chequeo']:<24} {s['fallas']}/{s['corridas']}"
                f"  (sin frenar: {s['sin_freno']})  — {s['que_quiere_decir']}"
            )
    print(f"\nExcel: {excel}")
    if ya_estaba_completa:
        print(
            "OJO: lo que pidió ya estaba hecho con este mismo código: no se corrió nada nuevo\n"
            "y el Excel repite los escritos de antes. Para volver a correrlo con la IA, use otro\n"
            "nombre: --corrida <nombre> (o --nueva, que borra lo ya hecho en esta carpeta)."
        )
    print("Mándeme ese Excel: solo tiene casos inventados.")
    if corrida_completa(casos, args.vueltas, filas):
        aviso = borrar_la_copia(carpeta, _soltar_el_motor)
        if aviso:
            print(aviso)
    elif parada.get("cambio_el_codigo"):
        print(
            "La corrida quedó a medias porque cambió el código del motor: el Excel lo dice "
            "arriba del Resumen.\nAl volver a correrla va aparte, con el código nuevo."
        )
    else:
        print("La corrida quedó a medias: la copia de la base se deja para seguir donde quedó.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
