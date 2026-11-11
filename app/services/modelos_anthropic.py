"""Qué modelo de Anthropic usa el motor, y qué acepta ese modelo.

**El defecto que esto corrige (10-09-2026).** El respaldo de IA estaba fijado
en `claude-sonnet-4-5`, un modelo de la generación anterior que además cuesta
MÁS que el actual: 3,00 / 15,00 dólares por millón de palabras contra 2,00 /
10,00 del Sonnet 5. Más viejo y más caro a la vez.

Hoy eso no se nota en la factura porque el motor principal es Groq y Anthropic
solo entra cuando Groq falla. Pero justamente por eso importa que el respaldo
funcione: es el que atiende el día malo.

**La trampa, y por qué esto no era cambiar un nombre.** La generación actual de
modelos (Sonnet 5, Opus 5, Opus 4.7 y 4.8, Fable) **rechaza el parámetro
`temperature` con error 400**. El motor se lo manda en las diez llamadas que
le hace a Anthropic. Cambiar solo el nombre del modelo habría convertido
«si Groq falla, responde Anthropic» en «si Groq falla, no responde nadie» —y
no se habría notado hasta el día que Groq fallara, que es el peor día para
enterarse.

Por eso el envío de `temperature` pasa a ser condicional en lugar de
desaparecer: con un modelo de la generación anterior (si alguien fija
`ANTHROPIC_MODEL` a mano) se sigue mandando exactamente como antes, y con uno
de la generación actual se omite. Ningún camino queda peor que hoy.
"""

from __future__ import annotations

# El respaldo por defecto. Más nuevo y más barato que el que había.
MODELO_POR_DEFECTO = "claude-sonnet-5"

# Familias que RECHAZAN `temperature` (y `top_p` / `top_k`) con error 400.
# Se comparan por comienzo del nombre para cubrir las variantes con fecha.
# Lista deliberadamente corta y explícita: lo que no esté acá se comporta
# como hasta hoy, que es lo seguro para un modelo que no conozcamos.
_FAMILIAS_QUE_RECHAZAN_MUESTREO: tuple[str, ...] = (
    "claude-sonnet-5",
    "claude-opus-5",
    "claude-opus-4-7",
    "claude-opus-4-8",
    "claude-fable-5",
    "claude-mythos-5",
)


def acepta_temperature(modelo: str) -> bool:
    """¿Este modelo admite que le fijemos la `temperature`?

    Ojo con el parecido de los nombres: «claude-sonnet-4-5» (la generación
    anterior) SÍ la admite y «claude-sonnet-5» NO. Un `in` en vez de un
    `startswith` los confundiría.
    """
    m = (modelo or "").strip().lower()
    if not m:
        return True
    return not m.startswith(_FAMILIAS_QUE_RECHAZAN_MUESTREO)


def temperatura_si_aplica(modelo: str, valor: float) -> dict[str, float]:
    """El pedacito de cuerpo JSON con la `temperature`, o vacío.

    Se usa desplegándolo dentro del cuerpo de la petición:

        json={
            "model": modelo,
            "max_tokens": 3000,
            **temperatura_si_aplica(modelo, 0.10),
            ...
        }

    Así el sitio que llama no tiene que saberse qué modelo acepta qué, y
    agregar un modelo nuevo se hace en un solo lugar.
    """
    if valor is None or not acepta_temperature(modelo):
        return {}
    return {"temperature": valor}


def texto_de_la_respuesta(data: dict) -> str:
    """Lo que escribió Claude: el texto de todos los bloques `text`, en orden.

    **El defecto que esto corrige (10-11-2026).** En la batería masiva de la IA
    (`tools/bateria_ia_casos_4.json`, tanda 1, código 67d2315d) se perdieron 7 de
    100 análisis, todos con «La IA no devolvió argumentación jurídica»: 4 de las
    6 glosas de varias causales, una tabla pegada, un artículo que no existe y
    una tarifa de $ 15.179.100. Eran los casos que el motor le pasa a Claude por
    complejos. En los 14 segundos intentos de esos 7 casos Claude contestó, en
    unos 30 segundos cada vez, y el motor leyó la respuesta vacía.

    La causa: el motor leía solo `content[0]["text"]`. Claude Sonnet 5 piensa
    antes de escribir cuando el caso lo pide (pensamiento adaptativo, que viene
    prendido si la petición no trae `thinking`), y entonces el primer bloque de
    la respuesta es el del pensamiento: `{"type": "thinking", "thinking": ""}`,
    que no trae «text». El escrito venía en el segundo bloque y se botaba. En los
    casos sencillos Claude no piensa, por eso esos sí salían. Las llamadas que
    ya leían todos los bloques (el dictamen con PDF, el forense, los agentes)
    nunca tuvieron el problema.

    Un bloque que no dice su tipo pero trae «text» cuenta como texto: la API
    siempre lo dice, pero un intermediario o una prueba pueden no decirlo, y
    botar un escrito por eso sería el mismo defecto otra vez.

    Lo ilegible, o una respuesta sin bloques de texto, da "".
    """
    bloques = (data or {}).get("content") or []
    return "".join(
        str(b.get("text") or "")
        for b in bloques
        if isinstance(b, dict) and b.get("type", "text") == "text"
    )
