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


def parrafo() -> str:
    """El párrafo de Cartera, listo para pegar al final de la argumentación."""
    return TEXTO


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
    frases = re.split(r"(?<=[.!?])\s+", argumento)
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
