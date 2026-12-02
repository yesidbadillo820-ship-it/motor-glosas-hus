"""Arma el documento para validar el mapa de defensa (Fase 2 del plan de normativa, MG-36).

Yesid, 02-12-2026: «dale, arranca la fase 2», y luego «dale, sigue con CO, CL y FA».
Los mapas viven como dato en `app/services/mapa_de_defensa.py` y no le llegan a la IA
hasta que alguien los valide: Jurídica en lo legal y la médica auditora en lo clínico
(P-284). Esta herramienta saca de esos datos el documento que ellas revisan, con el
membrete de SINAC (la plantilla y el script de `.claude/skills/oficios-sinac`). Así el
documento dice siempre lo mismo que el motor. Lleva solo las preguntas de los mapas que
trae.

Uso (en la nube o en el PC, sesión normal, sin administrador):

    python tools/mapa_de_defensa_para_validar.py --salida "D:\\…\\MAPA_DE_DEFENSA_02122026.docx"
    python tools/mapa_de_defensa_para_validar.py --salida mapa.docx --md mapa.md --familias CO CL FA

En el PC, la salida va fuera de `C:\\motor-glosas\\repo`: el autodespliegue deja la copia
igual a GitHub.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from app.services import mapa_de_defensa as M  # noqa: E402

_SCRIPT_DEL_MEMBRETE = RAIZ / ".claude" / "skills" / "oficios-sinac" / "scripts" / "armar_oficio.py"
_MESES = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()
_TIPOS = {"LEY": "Ley", "DECRETO": "Decreto", "RESOLUCION": "Res.", "CIRCULAR": "Circular"}
_DONDE = {
    "SYSTEM_BASE": "Prompt general, el de todas las familias",
    "SYSTEM_TA": "Prompt del módulo de tarifas (TA)",
    "SYSTEM_SO": "Prompt del módulo de soportes (SO)",
    "SYSTEM_AU": "Prompt del módulo de autorizaciones (AU)",
    "SYSTEM_CO": "Prompt del módulo de cobertura (CO)",
    "SYSTEM_CL": "Prompt del módulo de pertinencia clínica (CL)",
    "SYSTEM_FA": "Prompt del módulo de facturación (FA)",
}
_CUANTAS = {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis"}
_ESTADO = {
    "SOSTENIDA": "Sostenida",
    "A_MEDIAS": "A medias",
    "SIN_SUSTENTO": "Sin sustento",
    "SIN_TEXTO": "Sin texto para comprobar",
    "DEROGADA": "Norma derogada",
    "NUMERO_VIEJO": "Número viejo",
}


def nombre_de_la_norma(clave: str, articulo: str | None = None) -> str:
    """«RESOLUCION 2335 DE 2023», «9» → «Res. 2335 de 2023, art. 9»."""
    codigo = re.match(r"CODIGO (CIVIL|DE COMERCIO) - ARTICULO (\d+)", clave)
    if codigo:
        cual = "Civil" if codigo.group(1) == "CIVIL" else "de Comercio"
        return f"Código {cual}, art. {codigo.group(2)}"
    tipo, _, resto = clave.partition(" ")
    nombre = f"{_TIPOS.get(tipo, tipo.title())} {resto.lower()}"
    return f"{nombre}, art. {articulo}" if articulo else nombre


def _donde(donde: dict) -> str:
    if "prompt" in donde:
        return _DONDE.get(donde["prompt"], donde["prompt"])
    if "plantilla" in donde:
        return f"Plantilla {donde['plantilla']} del banco"
    if "texto_fijo" in donde:
        return "Texto fijo de la glosa extemporánea (RE9502)"
    return str(donde)


def _pesos(valor: int) -> str:
    return "$ " + f"{valor:,}".replace(",", ".")


def _celda(texto: str) -> str:
    return str(texto).replace("|", "/").replace("\n", " ")


def _fecha(dia: date) -> str:
    return f"{dia.day} de {_MESES[dia.month - 1]} de {dia.year}"


def _de_que(claves: list[str]) -> str:
    """«de las glosas de tarifas (TA), soportes (SO) y autorizaciones (AU), y de los plazos»."""
    familias = [f"{M.MAPAS[f]['nombre'].lower()} ({f})" for f in claves if f != "PLAZOS"]
    partes = []
    if familias:
        lista = (
            familias[0] if len(familias) == 1 else ", ".join(familias[:-1]) + " y " + familias[-1]
        )
        partes.append(f"de las glosas de {lista}")
    if "PLAZOS" in claves:
        partes.append("de los plazos")
    return ", y ".join(partes)


def _mapa(clave: str, mapa: dict) -> list[str]:
    r: list[str] = [f"# {clave} — {mapa['nombre']}", ""]
    r += ["## 1. Qué tiene que probar la entidad", ""]
    r += [f"- {x}" for x in mapa["que_prueba_la_entidad"]] + [""]
    r += ["## 2. Defensa jurídica", ""]
    for c in mapa["defensa_juridica"]:
        r += [f"**{nombre_de_la_norma(c['norma'], c['articulo'])}.** {c['sirve_para']}", ""]
        r += [f"> «{c['dice']}»", ""]
    r += ["## 3. Defensa administrativa", ""]
    r += [f"- {x}" for x in mapa["defensa_administrativa"]] + [""]
    r += ["## 4. Defensa clínica", ""]
    r += [f"- {x}" for x in mapa["defensa_clinica"]] + [""]
    r += ["## 5. Lo que alega la entidad y cómo se responde", ""]
    for a in mapa["argumentos_de_la_entidad"]:
        r += [f"**La entidad dice:** {a['la_entidad_dice']}", ""]
        r += [f"Se responde: {a['se_responde']}", ""]
        if a["con"]:
            normas = "; ".join(nombre_de_la_norma(n, art) for n, art in a["con"])
            r += [f"*Con: {normas}.*", ""]
    r += ["## 6. La ratificación", ""]
    r += [f"- {x}" for x in mapa["ratificacion"]] + [""]
    r += ["## 7. Cuándo conviene aceptar", ""]
    r += [f"- {x}" for x in mapa["cuando_conviene_aceptar"]]
    r += ["- Aceptar o no lo decide siempre el auditor.", ""]
    r += ["## 8. Lo que hoy le dice el motor a la IA, revisado", ""]
    r += ["| Dónde | Lo que dice el motor | Cómo quedó | Con qué se cotejó y qué falta |"]
    r += ["|---|---|---|---|"]
    for h in mapa["lo_que_hoy_dice_el_motor"]:
        r += [
            f"| {_celda(_donde(h['donde']))} | «{_celda(h['fragmento'])}» | "
            f"{_ESTADO[h['estado']]} | {_celda(h['se_coteja_con'])}: {_celda(h['que_falta'])} |"
        ]
    r += [""]
    if mapa["normas_por_cargar"]:
        r += ["## 9. Lo que falta cargar en el motor para comprobarlo", ""]
        r += [f"- {x}" for x in mapa["normas_por_cargar"]] + [""]
    r += ["## Validación", ""]
    r += ["☐ Validado tal como está    ☐ Validado con las correcciones de abajo    ☐ No validado"]
    r += ["", "Correcciones u observaciones:", "<espacio>", "<espacio>", "<espacio>"]
    r += ["Nombre: ____________________   Cargo: ____________________   Fecha: __________", ""]
    return r


def contenido(familias: list[str] | None = None, hoy: date | None = None) -> str:
    """El documento, en el formato del script del membrete (`.claude/skills/oficios-sinac`)."""
    claves = [f.strip().upper() for f in (familias or list(M.MAPAS))]
    claves = [f for f in claves if f in M.MAPAS]
    if not claves:
        raise ValueError(
            f"No hay mapa de {', '.join(familias or [])}: no se arma un documento vacío."
        )
    hoy = hoy or date.today()
    con_plata = [(f, M.MAPAS[f]["plata_30_09"]) for f in claves if M.MAPAS[f]["plata_30_09"]]
    r: list[str] = [
        f"Bucaramanga, {_fecha(hoy)}",
        "",
        "Señores",
        "[Quien valida en lo legal: Jurídica del HUS o el abogado de SINAC — P-284]",
        "[Médica auditora]",
        "E.S.E. Hospital Universitario de Santander",
        "Bucaramanga",
        "",
        f"**Asunto:** Validación del mapa de defensa {_de_que(claves)} (Motor de Glosas, "
        "plan de normativa, Fase 2)",
        "",
        "Respetados señores:",
        "",
        "El Motor de Glosas del HUS arma la respuesta a cada glosa con ayuda de inteligencia "
        "artificial. Para que lo haga con la norma vigente, la Fase 2 del plan de normativa le "
        "prepara a cada familia de glosa un mapa de defensa: qué tiene que probar la entidad, "
        "la defensa jurídica, la administrativa, la clínica, la respuesta a lo que alega la "
        "entidad y a su ratificación, y cuándo conviene aceptar.",
        "",
        "Cada artículo va con su texto literal, tal como está en el catálogo del motor y "
        "cotejado con su fuente: la mayoría con el normograma de la Superintendencia Nacional "
        "de Salud, y las demás con el normograma de la Cancillería, el PDF del Ministerio de "
        "Salud o el escaneo del acto firmado. Cada mapa trae, además, lo que el motor le dice "
        "hoy a la inteligencia artificial en esa familia, revisado contra ese texto.",
        "",
        "**Ningún mapa se usa en el motor hasta que ustedes lo validen**: Jurídica en lo legal "
        "y la médica auditora en lo clínico. Al final de cada mapa hay un espacio para dejar "
        "la validación o las correcciones, y al final del documento están las preguntas que "
        "los hallazgos dejan abiertas.",
        "",
    ]
    if con_plata:
        parte = sum(p["valor"] for _, p in con_plata) / M.PLATA_CON_CODIGO_30_09["valor"]
        cuantas = (
            "esta familia es"
            if len(con_plata) == 1
            else f"estas {_CUANTAS.get(len(con_plata), len(con_plata))} son"
        )
        r += ["## La plata de estas familias", ""]
        r += ["| Familia | Conceptos glosados | Valor glosado |", "|---|---|---|"]
        r += [
            f"| {f} — {M.MAPAS[f]['nombre']} | {p['conceptos']:,} | {_pesos(p['valor'])} |".replace(
                ",", "."
            )
            for f, p in con_plata
        ]
        r += [
            "",
            "Fuente: el conteo de las glosas guardadas en el motor en los últimos 90 días, "
            "corrido el 30-09-2026 (tools\\CONTAR_GLOSAS_POR_FAMILIA.cmd). Las familias van en "
            f"el orden de la plata. Entre las glosas con código de causal, {cuantas} el "
            f"{round(100 * parte)} % de la plata."
            + (" El mapa de los plazos es de todas las familias." if "PLAZOS" in claves else ""),
            "",
        ]
    r += ["## Cómo leer la revisión de lo que dice el motor", ""]
    r += ["| Cómo quedó | Qué quiere decir |", "|---|---|"]
    r += [f"| {_ESTADO[k]} | {v} |" for k, v in M.ESTADOS.items()] + [""]
    for f in claves:
        r += ["---", ""] + _mapa(f, M.MAPAS[f])
    preguntas = M.preguntas_de(claves)
    if preguntas:
        r += ["---", "", "## Lo que se les pide decidir", ""]
        r += [f"{i}. {p}" for i, p in enumerate(preguntas, 1)] + [""]
        r += ["Mientras no haya respuesta, el motor sigue como está.", ""]
    r += [
        "Atentamente,",
        "",
        "<espacio>",
        "<espacio>",
        "",
        "[Nombre de quien firma]",
        "[Cargo]",
        "SINAC SC SAS",
    ]
    return "\n".join(r) + "\n"


def _armar_docx(texto: str, salida: Path) -> Path:
    spec = importlib.util.spec_from_file_location("armar_oficio", _SCRIPT_DEL_MEMBRETE)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.armar(texto, salida)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Documento para validar el mapa de defensa.")
    p.add_argument("--salida", type=Path, required=True, help="El .docx (fuera del repositorio).")
    p.add_argument("--md", type=Path, help="Además, el texto en Markdown.")
    p.add_argument("--familias", nargs="*", help="Solo estas familias (TA SO AU CO CL FA PLAZOS).")
    args = p.parse_args(argv)
    # 02-12-2026: en el PC, con el código de antes del mapa de CO, CL y FA, «--familias CO
    # CL FA» sacó un documento vacío (sin mapas y con el asunto cortado), porque la
    # herramienta pasaba por alto las familias que no conocía. Ahora avisa y no saca nada.
    pedidas = [f.strip().upper() for f in (args.familias or []) if f.strip()]
    faltan = [f for f in pedidas if f not in M.MAPAS]
    if faltan:
        print(
            f"No hay mapa de {', '.join(faltan)}. Los que hay: {', '.join(M.MAPAS)}. "
            "Si el mapa es nuevo, espere a que el autodespliegue baje el cambio "
            "(o corra tools\\autodeploy_motor_local.cmd YA). No se sacó ningún documento.",
            file=sys.stderr,
        )
        return 2
    texto = contenido(pedidas or None)
    if args.md:
        args.md.write_text(texto, "utf-8")
    _armar_docx(texto, args.salida)
    print(f"Listo: {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
