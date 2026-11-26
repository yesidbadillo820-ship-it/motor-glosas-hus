"""«IPS SIN ACUERDO DE VOLUNTADES VIGENTE»: la respuesta del hospital.

17-09-2026, texto fijado por el área de Cartera. El Dispensario Médico objeta
servicios y consultas diciendo que no existiría un acuerdo de voluntades
vigente con el hospital — se ve en las facturas HUS0000548558 y HUS0000548778—
y con esa premisa se descuenta la diferencia entre la tarifa institucional y
el manual SOAT que impone por su cuenta.

Hasta hoy el motor le daba la razón sin querer: el escrito abría diciendo «NO
EXISTE CONTRATO PACTADO ENTRE LAS PARTES», que es exactamente lo que la
entidad necesita que digamos. Concedida la premisa, el resto del argumento no
tiene de dónde agarrarse.

El texto de abajo lo redactó el área y va **literal**, sin una coma de más:
niega la ausencia de contrato por las adiciones presupuestales sucesivas, y
cierra con la pinza que la entidad no puede soltar — si de verdad no hay
tarifa convenida, tampoco hay título para fijar una unilateralmente.

No se aplica al material de osteosíntesis: ése ya se defiende con la
Resolución 100 de 2026 y su Anexo No. 9 (`app/services/maos.py`), que es una
defensa de precio y no de contrato. Dos párrafos sobre lo mismo se estorban.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger("motor_glosas")

# ─── El texto, literal como lo entregó el área ────────────────────────────
#
# NO SE EDITA sin que lo pida Cartera. Si algún día cambia, cambia acá y en
# ningún otro lado: es el mismo párrafo para todas las entidades que objeten
# con este pretexto.
TEXTO: str = (
    "La objeción se fundamenta en que no existiría un acuerdo de voluntades "
    "vigente. Frente a esta afirmación, la E.S.E. Hospital Universitario de "
    "Santander aclara que la relación contractual se ha mantenido activa y de "
    "mutuo acuerdo mediante adiciones presupuestales sucesivas destinadas a "
    "garantizar la continuidad en la prestación de los servicios. Esta "
    "inyección reiterada de recursos ampara las atenciones prestadas y "
    "convalida la aplicación de las tarifas institucionales del hospital, "
    "invalidando cualquier ajuste unilateral o imposición de manuales "
    "tarifarios externos (SOAT) no pactados. Si la pagadora afirma que no hay "
    "tarifa convenida, no existe entonces título que la habilite para fijar "
    "unilateralmente el valor del servicio ni para descontar diferencia alguna "
    "sobre lo facturado. Por lo expuesto, se solicita el levantamiento de la "
    "glosa y el reconocimiento íntegro del valor facturado."
)

# ─── Cómo escribe la entidad ese pretexto ─────────────────────────────────
#
# Las formas que de verdad aparecen en los export del DGH. Se exige la
# NEGACIÓN junto a la palabra: «acuerdo de voluntades» a secas también sale en
# textos donde la entidad reconoce que sí lo hay.
_PATRONES: tuple[re.Pattern[str], ...] = (
    re.compile(r"SIN\s+ACUERDO\s+DE\s+VOLUNTADES", re.I),
    re.compile(r"NO\s+(?:EXISTE|HAY|CUENTA\s+CON)\s+(?:UN\s+)?ACUERDO\s+DE\s+VOLUNTADES", re.I),
    re.compile(r"AUSENCIA\s+DE\s+(?:UN\s+)?ACUERDO\s+DE\s+VOLUNTADES", re.I),
    re.compile(r"SIN\s+CONTRATO", re.I),
    re.compile(r"NO\s+(?:EXISTE|HAY)\s+CONTRATO", re.I),
    re.compile(r"AUSENCIA\s+DE\s+CONTRATO", re.I),
    re.compile(r"SIN\s+CONVENIO", re.I),
    re.compile(r"(?:IPS|PRESTADOR)\s+NO\s+CONTRATAD[AO]", re.I),
)

# Lo que el propio motor escribía y le servía de regalo a la entidad. Se quita
# del escrito cuando entra el párrafo de arriba: dejar las dos cosas es
# contradecirse en el mismo documento, y eso lo tumban sin entrar al fondo.
_CONCESION = re.compile(
    r"NO\s+EXISTE\s+CONTRATO\s+PACTADO"
    r"|AUSENCIA\s+DE\s+CONTRATO"
    r"|SIN\s+CONTRATO\s+(?:BILATERAL|FORMAL|PACTADO|VIGENTE)"
    r"|NO\s+(?:EXISTE|EXISTIENDO|HAY)\s+CONTRATO",
    re.I,
)
# Una frase que además REBATE no es una concesión: es la defensa. No se toca.
_REBATE = re.compile(
    r"ADICION|ACUERDO\s+DE\s+VOLUNTADES|SE\s+HA\s+MANTENIDO|CONTINUIDAD|"
    r"NO\s+EXISTE\s+ENTONCES\s+T[ÍI]TULO",
    re.I,
)


def objeta_falta_de_contrato(texto: str) -> bool:
    """True si la entidad está objetando con el pretexto de que no hay contrato."""
    t = texto or ""
    return any(p.search(t) for p in _PATRONES)


# La entidad que no se sabe cuál es: las mismas marcas que usa el motor para el
# nombre del escrito (`glosa_service._nombre_entidad_para_texto`).
_ENTIDAD_SIN_DEFINIR = re.compile(r"OTRA|SIN\s+DEFINIR|\bN/A\b|DESCONOCID", re.I)


def la_entidad_tiene_contrato(eps: str | None) -> bool:
    """¿El motor le conoce un contrato a la entidad? Si no, el párrafo no va.

    24-11-2026 — decisión de Yesid (UISALUD, factura HUS0000550157, con la que no
    hay contrato). El párrafo dice que «la relación contractual se ha mantenido
    activa… mediante adiciones presupuestales sucesivas»: con una entidad sin
    contrato, eso es inventarlo. A la pregunta escogió «Solo si el motor conoce un
    contrato (Recomendado)»: «Sale cuando la malla o coordinación tienen un
    contrato con esa entidad. Si no tiene ninguno, no sale.»

    La malla cuenta con cualquier contrato, vencido o vigente (el Dispensario
    tiene el 440-DIGSA vencido, y el párrafo se escribió para él). Coordinación,
    con el que confirmó (MG-13, `_texto_no_leido` de la ficha). Sin entidad (el
    bot del Dispensario, la consulta de precios) el párrafo va, como antes.

    Lo propuso Claude (falta que Yesid lo confirme): con la entidad sin definir
    («OTRA / SIN DEFINIR») tampoco se sabe si no tiene contrato, y el párrafo va
    como antes. La corrida GL-4961 del 06-10 era del Dispensario con la entidad
    sin definir: el motor no la reconoció en el texto.
    """
    nombre = str(eps or "").strip()
    if not nombre or _ENTIDAD_SIN_DEFINIR.search(nombre):
        return True
    try:
        from app.services.malla_contractual import contratos_de

        if contratos_de(nombre):
            return True
    except Exception as exc:  # noqa: BLE001 — sin la malla, se mira coordinación
        logger.debug(f"[ACUERDO-VOLUNTADES] malla no leída: {exc}")
    try:
        from app.services.glosa_ia_prompts import get_contrato

        return bool(get_contrato(nombre).get("_texto_no_leido"))
    except Exception as exc:  # noqa: BLE001 — sin saberlo, no se afirma un contrato
        logger.debug(f"[ACUERDO-VOLUNTADES] ficha no leída: {exc}")
        return False


def parrafo() -> str:
    """El párrafo de Cartera, listo para pegar al final de la argumentación."""
    return TEXTO


# Lo que cierra una cita o un paréntesis: va con su oración, como en
# `glosa_service._antes_de_la_peticion`.
_CIERRES_DE_CITA = "”\"»’')]"


def con_el_parrafo(argumento: str) -> str:
    """El argumento con el párrafo del área en su lugar: cerrando la argumentación.

    06-10-2026 (GL-4961 y GL-4962). Se pegaba al final de todo, y el escrito
    quedaba con dos peticiones —la del motor o la IA y la del área— y con el
    párrafo después de «COMUNICACIONES: CARTERA@HUS.GOV.CO…». El texto del área
    termina en su propia petición («Por lo expuesto, se solicita el
    levantamiento…»), así que va en el lugar de la petición del escrito, y lo
    que venga después de ella —la mesa de conciliación, los correos— queda
    después, como cierre.

    La petición se ubica con el mismo ancla y el mismo fin de oración que usa
    `truncar_despues_de_levantamiento`, que no cortan en «$ 12.300.000», en
    «E.S.E.» ni en «ART. 57». Si el escrito no trae petición, el párrafo va al
    final, como antes.
    """
    from app.services.dictamen_postprocesor import _CIERRE_ANCLA, _RE_FIN_ORACION

    anclas = list(_CIERRE_ANCLA.finditer(argumento or ""))
    if not anclas:
        return (argumento or "").rstrip() + " " + TEXTO
    ancla = anclas[-1]
    fines_antes = list(_RE_FIN_ORACION.finditer(argumento, 0, ancla.start()))
    inicio = fines_antes[-1].end() if fines_antes else 0
    # 07-10-2026 (repetición de las glosas grabadas, #226, Dispensario). La
    # oración de antes terminaba en una cita: «…SOAT VIGENTE.” EN ESE ORDEN DE
    # IDEAS, SE SOLICITA…». El fin de oración es el punto, y la comilla que
    # cierra la cita se iba con la petición que se cambia: la cita quedaba
    # abierta y el revisor de citas dejaba de verla. La comilla es de su oración.
    while inicio < len(argumento) and argumento[inicio] in _CIERRES_DE_CITA:
        inicio += 1
    fin_peticion = _RE_FIN_ORACION.search(argumento, ancla.end())
    fin = fin_peticion.end() if fin_peticion else len(argumento)
    antes = argumento[:inicio].rstrip()
    despues = argumento[fin:].strip()
    return " ".join(p for p in (antes, TEXTO, despues) if p)


def sin_la_concesion(argumento: str) -> str:
    """Saca del escrito la frase con la que el motor concedía la premisa.

    Trabaja por FRASES completas y con dos frenos, porque una red que borra ya
    se llevó cosas por delante antes en este repositorio:

      · sólo cae la frase que niega el contrato y NO rebate nada;
      · sólo si es corta (menos de 240 letras): una frase larga lleva
        argumento adentro y llevársela entera sería peor que la contradicción.

    Si no se puede quitar con esa seguridad, se devuelve el texto igual y el
    aviso queda en el log — mejor un escrito contradictorio que un escrito
    mutilado, porque el primero se corrige leyéndolo y el segundo no se nota.
    """
    if not argumento or not _CONCESION.search(argumento):
        return argumento
    # Solo donde de verdad termina una oración: no en «ART. 1602» (GL-4966).
    from app.services.dictamen_postprocesor import partir_en_oraciones

    frases = partir_en_oraciones(argumento)
    quedan, quitadas = [], 0
    for f in frases:
        if _CONCESION.search(f) and not _REBATE.search(f) and len(f) < 240:
            quitadas += 1
            continue
        quedan.append(f)
    if not quitadas:
        logger.info(
            "[ACUERDO-VOLUNTADES] el escrito niega el contrato dentro de una frase "
            "que no se puede quitar sola; queda para revisión del gestor."
        )
        return argumento
    return re.sub(r"\s{2,}", " ", " ".join(quedan)).strip()
