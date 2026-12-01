"""Guarda un dictamen REAL en el juego dorado, para probarlo gratis por siempre.

EL PROBLEMA QUE RESUELVE (21-09-2026, Fase 0)
---------------------------------------------
Hasta hoy, la única forma de saber si el motor sacaba un escrito defectuoso era
correrlo contra la IA de verdad y leer el PDF con los ojos. Eso cuesta plata en
cada corrida, no es repetible, y el defecto encontrado se pierde en cuanto se
cierra la pantalla: la siguiente versión lo puede volver a sacar y nadie se
entera. Se quemaron US$30 en tokens descubriendo defectos que no quedaron
guardados en ninguna parte.

Este programa cambia eso. Se le pasa el PDF que el motor produjo —el consolidado
del lote o el de un solo dictamen— y guarda cada escrito, con su factura, su
causal y su valor, dentro de `tests/golden/casos_glosas.json`.

A partir de ahí ese caso se prueba **sin llamar a la IA y sin costo**, en cada
corrida de la batería, para siempre. Un defecto encontrado una vez no vuelve.

Lee los dos papeles del motor: el consolidado de septiembre («EMPRESA SOCIAL DEL
ESTADO», «CONCEPTO: n / m · CUPS:») y el radicable de hoy, con una hoja por concepto
(«RESPUESTA A GLOSA / OBJECIÓN», desde el 23-11-2026). El de hoy lo aprendió el
01-12-2026 con la HUS0000577180: antes salía un solo escrito sin factura ni código.

USO (en el equipo del auditor, sesión normal, sin permisos de administrador):

    python tools/grabar_caso_real.py "C:\\ruta\\Respuesta consolidada.pdf"
    python tools/grabar_caso_real.py papel.pdf --factura HUS0000549506

EN EL PC DE CARTERA, CON --salida (26-10-2026). `C:\\motor-glosas\\repo` es la copia
del motor: el autodespliegue la deja igual a GitHub y ahí no se edita nada, así
que el caso grabado allá se pierde. Con `--salida` queda en un archivo aparte, ya
sin el paciente; ese archivo se sube al chat y `--juntar` lo pasa al juego:
    python tools\\grabar_caso_real.py "D:\\...\\GL-6763.pdf" --salida "D:\\...\\caso_GL-6763.json"
    python tools/grabar_caso_real.py --juntar caso_GL-6763.json

Después se corre VERIFICAR.cmd y los casos nuevos ya entran en la batería.

QUÉ SE GUARDA Y QUÉ NO. Se guarda el texto del escrito tal como salió impreso
—que es lo que la entidad lee— y los datos de identificación que el mismo papel
trae. NO se guarda nada del paciente: el nombre (venga en el rótulo o dentro de
una frase del escrito) y el número de su documento se reemplazan por una marca
antes de escribir el archivo, porque el juego dorado se versiona en el
repositorio.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
JUEGO = RAIZ / "tests" / "golden" / "casos_glosas.json"

# El escrito siempre abre así — lo exige el formato de la casa.
# 01-12-2026 (HUS0000577180, CL0701): también «ESE HUS ACEPTA». En una glosa de
# pertinencia va la respuesta de la médica tal cual, también cuando acepta (MG-26), y
# esa hoja se saltaba sin decir nada: el caso se grababa sin ella.
_ARRANQUE = re.compile(r"ESE\s+HUS\s+(?:NO\s+)?ACEPTA", re.IGNORECASE)
_CABECERA_PAGINA = re.compile(r"(?=EMPRESA SOCIAL DEL ESTADO)")
_CONCEPTO = re.compile(r"CONCEPTO:\s*(\d+)\s*/\s*(\d+)\s*·\s*CUPS:\s*(\S+)")
_FACTURA = re.compile(r"FACTURA:\s*(HUS\d+)")
_EPS = re.compile(r"EPS\s*/\s*PAGADOR:\s*(.+?)\s*$", re.MULTILINE)
_FILA_TABLA = re.compile(
    r"^\s*([A-Z]{2}\d{4}|N/A)\s+(.*?)\s+(\$\s*[\d.,]+)\s+(RE\d{4})\s*$", re.MULTILINE
)
# 01-12-2026 (HUS0000577180). El papel radicable de hoy (una hoja por concepto, MG-27 y
# PN-82, desde el 23-11) no trae las cabeceras del consolidado de septiembre: cada hoja
# arranca con «RESPUESTA A GLOSA / OBJECIÓN», los datos van en renglones con rótulo, la
# tabla de la hoja sale con las columnas revueltas y la portada trae una tabla limpia con
# una fila por concepto. Con los moldes viejos, todo el PDF salía como un solo escrito sin
# factura, sin código y sin CUPS: desde el 23-11 ningún papel real se podía grabar bien.
_HOJA_POR_CONCEPTO = re.compile(
    r"(?=^ESE HOSPITAL UNIVERSITARIO DE SANTANDER[^\n]*\n[^\n]*\n\s*RESPUESTA A GLOSA\s*/\s*OBJECI)",
    re.MULTILINE,
)
_ROTULO_ENTIDAD = re.compile(r"^Entidad\s+(.+?)\s*$", re.MULTILINE)
_ROTULO_FACTURA = re.compile(r"^Factura\s+(HUS\d+)\s*$", re.MULTILINE)
_ROTULO_CONSECUTIVO = re.compile(r"^Consecutivo\s+(GL-\d+)\s*$", re.MULTILINE)
# «1 FA0101 $ 438.400 $ 0 $ 438.400 RE9901 GL-11530»: #, código, objetado, aceptado,
# no aceptado, respuesta y consecutivo.
_FILA_PORTADA = re.compile(
    r"^\s*(\d+)\s+([A-Z]{2}\d{4})\s+(\$\s*[\d.,]+)\s+(\$\s*[\d.,]+)\s+(\$\s*[\d.,]+)"
    r"\s+(RE\d{4})\s+(GL-\d+)\s*$",
    re.MULTILINE,
)
# Sin portada (el PDF de un solo concepto), de la tabla revuelta de la hoja: el código
# de la glosa va seguido de «—», como el de la respuesta, que no se cuenta.
_CODIGO_EN_LA_HOJA = re.compile(r"\b(?!RE\d)([A-Z]{2}\d{4})\s+—")
_RESPUESTA_EN_LA_HOJA = re.compile(r"\b(RE\d{4})\s+—")
_VALORES_EN_LA_HOJA = re.compile(r"(\$\s*[\d.,]+)\s+\$\s*[\d.,]+\s*$", re.MULTILINE)
# En el mismo renglón y con algún número: en la tabla revuelta, lo que sigue a «(CUPS»
# en el renglón de abajo puede ser de otra columna («ACEPTADA», SO0801 de la 577180).
_CUPS_EN_LA_HOJA = re.compile(r"\bCUPS[ \t]+([0-9A-Z-]*\d[0-9A-Z-]*)")
# Lo que nunca se versiona: el nombre del paciente. Llega por dos lados:
#  · el rótulo de la pantalla, «DEFENSA TÉCNICA: <nombre>», que en los PDF de
#    septiembre caía dentro de la tabla;
#  · la frase del propio escrito: «…PRESTADO A LA PACIENTE <nombre>, …».
# El 05-10-2026 tres papeles de la HUS0000549506 entraron al repositorio con el
# nombre completo en esa frase, porque solo se miraba el rótulo. Ahora, con lo
# que se saca de los dos lados, el nombre se borra de TODO el texto, en el orden
# y con los saltos de renglón que traiga.
_PACIENTE = re.compile(r"DEFENSA\s+T[ÉE]CNICA:\s*(.+?)\s*(?=\$|\n|$)", re.IGNORECASE)
# El papel de hoy lo trae en su propio renglón, «Paciente <nombre>», con mayúscula
# inicial: así no se confunde con el escrito, que va todo en mayúsculas («PACIENTE CON…»).
_PACIENTE_ROTULO = re.compile(r"^Paciente\s+(.+?)\s*$", re.MULTILINE)
_MARCA = "<PACIENTE>"
# Las de los apellidos compuestos («DE LA HOZ»): van dentro del nombre, pero
# solas no lo delatan.
_ENLACES = ("DE", "DEL", "LA", "LAS", "LOS", "Y")
# Las que no caben en un nombre: después de «PACIENTE» anuncian una frase
# («PACIENTE CON…», «PACIENTE EN…»), no un nombre.
_NO_SON_NOMBRE = (
    "A", "AL", "CON", "EL", "EN", "ES", "FUE", "HA", "LE", "LO", "NO", "O",
    "POR", "PARA", "QUE", "QUIEN", "SE", "SIN", "SU", "SUS", "U",
)  # fmt: skip
_UNA_PALABRA = (
    r"(?!(?:" + "|".join(_NO_SON_NOMBRE + _ENLACES) + r")\b)"
    r"(?![A-ZÁÉÍÓÚÜÑ]+MENTE\b)"  # «CRÍTICAMENTE»: ningún apellido termina así
    r"[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑa-záéíóúüñ]+"
)
_NOMBRE_EN_LA_FRASE = re.compile(
    r"(?i:\b(?:PACIENTE|USUARI[OA]|AFILIAD[OA]|BENEFICIARI[OA]|SE[ÑN]OR(?:A|ITA)?|SRA?\.)"
    r"|NOMBRE(?:\s+DEL?\s+(?:PACIENTE|USUARI[OA]))?\s*:)\s+"
    r"("
    + _UNA_PALABRA
    + r"(?:\s+(?:(?:"
    + "|".join(_ENLACES)
    + r")\s+)*"
    + _UNA_PALABRA
    + r"){1,6})"
    # Donde termina: la coma, el punto, el paréntesis, el documento de identidad.
    r"(?=\s*(?:[,.;:()]|$|(?i:IDENTIFICAD|QUIEN\b|CON\s+(?:C\.?\s?C\b|C[ÉE]DULA|DOCUMENTO"
    r"|T\.?\s?I\b|R\.?\s?C\b|N[ÚU]MERO|IDENTIFICACI|NUIP))))"
)
# Y el número del documento de identidad, si el escrito lo trae («IDENTIFICADA
# CON C.C. 1.098…»). El NIT del hospital y los nombres de archivo («FEV_…») no
# llevan este rótulo delante, así que no se tocan.
_DOCUMENTO = re.compile(
    r"(?i:\b(?:C\.?\s?C\.?|C[ÉE]DULA(?:\s+DE\s+CIUDADAN[ÍI]A)?|T\.?\s?I\.?"
    r"|TARJETA\s+DE\s+IDENTIDAD|R\.?\s?C\.?|REGISTRO\s+CIVIL|NUIP"
    r"|DOCUMENTO\s+DE\s+IDENTIDAD|IDENTIFICACI[ÓO]N))"
    r"(?:\s*(?i:N[°ºO]\.?|NO\.|N[ÚU]MERO))?\s*[:.]?\s*"
    r"(\d[\d.\s]{4,14}\d)"
)
# Lo que pone el motor cuando no sabe quién es el paciente («PACIENTE NO
# IDENTIFICADO EN LOS SOPORTES», «N/A»): no es un nombre. Tomarlo por uno borraba
# «EN LOS SOPORTES» y «NO IDENTIFICADO» de todo el escrito (GL-6763, 26-10-2026).
_SIN_NOMBRE = re.compile(r"NO\s+IDENTIFICAD|^\W*N\W?A\W*$|^\W*$", re.IGNORECASE)
_SIN_TILDE = str.maketrans("ÁÉÍÓÚÜÑ", "AEIOUUN")
_CON_TILDE = {"A": "AÁ", "E": "EÉ", "I": "IÍ", "O": "OÓ", "U": "UÚÜ", "N": "NÑ"}


def _texto_del_pdf(ruta: Path) -> str:
    try:
        import pdfplumber
    except ImportError:  # pragma: no cover
        sys.exit("Falta pdfplumber. Corra:  pip install pdfplumber")
    with pdfplumber.open(ruta) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


def _palabras_del_nombre(texto: str) -> set[str]:
    """Las palabras del nombre del paciente que el texto deja ver (sin tildes)."""
    nombres = [m.group(1) for m in _PACIENTE.finditer(texto)]
    nombres += [m.group(1) for m in _PACIENTE_ROTULO.finditer(texto)]
    nombres += [m.group(1) for m in _NOMBRE_EN_LA_FRASE.finditer(texto)]
    palabras: set[str] = set()
    for nombre in nombres:
        if _SIN_NOMBRE.search(nombre):
            continue
        for p in re.findall(r"[^\W\d_]+", nombre.upper().translate(_SIN_TILDE)):
            if p != "PACIENTE" and p not in _ENLACES:
                palabras.add(p)
    return palabras


def _sin_paciente(texto: str, palabras: set[str] | None = None) -> str:
    """El juego dorado se versiona: el nombre del paciente no entra.

    `palabras` permite borrar en una página el nombre que se vio en otra (el
    rótulo y la frase no siempre caen en la misma). Se borra toda seguidilla de
    dos o más palabras del nombre, en cualquier orden y con tildes o sin ellas;
    una sola palabra suelta no se toca, porque un apellido también es una
    palabra común («ROSA», «CRUZ», «LEÓN»)."""
    palabras = set(palabras or ()) | _palabras_del_nombre(texto)
    texto = _DOCUMENTO.sub(lambda m: m.group(0)[: m.start(1) - m.start()] + "<DOCUMENTO>", texto)
    texto = _PACIENTE.sub(f"DEFENSA TÉCNICA: {_MARCA}", texto)
    texto = _PACIENTE_ROTULO.sub(
        lambda m: m.group(0) if _SIN_NOMBRE.search(m.group(1)) else f"Paciente {_MARCA}", texto
    )
    texto = _NOMBRE_EN_LA_FRASE.sub(lambda m: m.group(0).replace(m.group(1), _MARCA), texto)
    if not palabras:
        return texto
    una = "|".join(
        "".join(f"[{_CON_TILDE[c]}]" if c in _CON_TILDE else re.escape(c) for c in p)
        for p in sorted(palabras, key=len, reverse=True)
    )
    enlace = r"(?:\s+(?:" + "|".join(_ENLACES) + r"))*\s+"
    seguidilla = re.compile(rf"\b(?:{una})(?:{enlace}(?:{una}))+\b", re.IGNORECASE)
    return seguidilla.sub(_MARCA, texto)


def _partir_hoja_por_concepto(texto_pdf: str, del_paciente: set[str]) -> list[dict]:
    """El papel radicable de hoy (una hoja por concepto) → sus escritos. Lo de cada
    concepto sale de la fila de la portada que lleva su consecutivo; sin portada, de la
    tabla de la hoja."""
    hojas = _HOJA_POR_CONCEPTO.split(texto_pdf)
    portada = {m.group(7): m for m in _FILA_PORTADA.finditer(hojas[0])}
    escritos: list[dict] = []
    for hoja in hojas[1:]:
        if not _ARRANQUE.search(hoja):
            continue  # una hoja sin escrito
        m_cons = _ROTULO_CONSECUTIVO.search(hoja)
        consecutivo = m_cons.group(1) if m_cons else ""
        fila = portada.get(consecutivo)
        if fila:
            concepto, codigo, objetado = int(fila.group(1)), fila.group(2), fila.group(3)
            respuesta = fila.group(6)
        else:
            m_cod = _CODIGO_EN_LA_HOJA.search(hoja)
            m_res = _RESPUESTA_EN_LA_HOJA.search(hoja)
            m_val = _VALORES_EN_LA_HOJA.search(hoja)
            concepto = None
            codigo = m_cod.group(1) if m_cod else ""
            respuesta = m_res.group(1) if m_res else ""
            objetado = m_val.group(1) if m_val else ""
        m_fac = _ROTULO_FACTURA.search(hoja)
        m_eps = _ROTULO_ENTIDAD.search(hoja)
        m_cups = _CUPS_EN_LA_HOJA.search(hoja)
        escritos.append(
            {
                "concepto": concepto,
                "de_cuantos": len(portada) or None,
                "cups": m_cups.group(1) if m_cups else "",
                "factura": m_fac.group(1) if m_fac else "",
                "eps": m_eps.group(1).strip() if m_eps else "",
                "consecutivo": consecutivo,
                "codigo_glosa": codigo,
                "valor_objetado": objetado.strip(),
                "codigo_respuesta": respuesta,
                "texto": _sin_paciente(hoja.strip(), del_paciente),
            }
        )
    return escritos


def partir_en_escritos(texto_pdf: str) -> list[dict]:
    """Un PDF (consolidado o individual) → la lista de escritos que trae."""
    escritos: list[dict] = []
    # El nombre se busca en el PDF entero: el rótulo puede estar en la portada
    # y la frase en otra página.
    del_paciente = _palabras_del_nombre(texto_pdf)
    if _HOJA_POR_CONCEPTO.search(texto_pdf):
        return _partir_hoja_por_concepto(texto_pdf, del_paciente)
    for bloque in _CABECERA_PAGINA.split(texto_pdf):
        if not _ARRANQUE.search(bloque):
            continue  # portada, o una página sin escrito
        m_con = _CONCEPTO.search(bloque)
        m_fac = _FACTURA.search(bloque)
        m_eps = _EPS.search(bloque)
        m_fil = _FILA_TABLA.search(bloque)
        escritos.append(
            {
                "concepto": int(m_con.group(1)) if m_con else None,
                "de_cuantos": int(m_con.group(2)) if m_con else None,
                "cups": m_con.group(3) if m_con else "",
                "factura": m_fac.group(1) if m_fac else "",
                "eps": (m_eps.group(1).strip() if m_eps else ""),
                "codigo_glosa": m_fil.group(1) if m_fil else "",
                "valor_objetado": m_fil.group(3).strip() if m_fil else "",
                "codigo_respuesta": m_fil.group(4) if m_fil else "",
                "texto": _sin_paciente(bloque.strip(), del_paciente),
            }
        )
    return escritos


#: Los códigos de respuesta de un papel que acepta plata. Es el mismo par de
#: `tests/golden/evaluador.py` (una prueba cuida que no se separen).
_CODIGOS_QUE_ACEPTAN = {"RE9701", "RE9801"}


def defectos_del_papel(e: dict) -> list[str]:
    """Qué tiene de malo ESTE papel, anotado al momento de guardarlo.

    Un papel se guarda con sus defectos declarados, no escondidos. Así el juego
    dorado queda verde —es un gate usable— y al mismo tiempo el defecto queda
    escrito en 21 sitios del repositorio, imposible de olvidar. El día que se
    arregle, se vuelve a grabar el caso y la marca desaparece sola.
    """
    malos: list[str] = []
    texto = e.get("texto") or ""
    if "about:blank" in texto.lower():
        # Lo pone el navegador al imprimir. Se va con la Fase 1: un solo
        # generador, del servidor, sin navegador de por medio.
        malos.append("sin_encabezados_del_navegador")
    cod = (e.get("codigo_glosa") or "").strip().upper()
    if not cod or cod in {"N/A", "NA", "\u2014"}:
        malos.append("nombra_la_causal")
    val = re.sub(r"[^0-9]", "", e.get("valor_objetado") or "")
    if not val or int(val) == 0:
        malos.append("reclama_una_plata")
    # Un papel que acepta (la respuesta de la médica en una CL, MG-26) no pide el
    # levantamiento, y solo puede ser de una CL (MG-25): lo mismo que revisa el juego
    # dorado (`tests/golden/evaluador.py`, `_evaluar_papel_real`).
    acepta = (e.get("codigo_respuesta") or "").strip().upper() in _CODIGOS_QUE_ACEPTAN
    if ("ESE HUS ACEPTA" if acepta else "ESE HUS NO ACEPTA") not in texto.upper():
        malos.append("trae_la_argumentacion")
    if acepta and not cod.startswith("CL"):
        malos.append("acepta_solo_en_pertinencia")
    if not acepta and "LEVANTAMIENTO" not in texto.upper() and "SE SOLICITA" not in texto.upper():
        malos.append("pide_el_levantamiento")
    eps = (e.get("eps") or "").strip().upper()
    if not eps or "SIN IDENTIFICAR" in eps:
        malos.append("identifica_a_la_entidad")
    return malos


def _identificador(e: dict, factura: str) -> str:
    fac = (e.get("factura") or factura or "SIN_FACTURA").replace("HUS", "").lstrip("0") or "0"
    cod = re.sub(r"[^A-Za-z0-9]", "", e.get("codigo_glosa") or "") or "SINCOD"
    cups = re.sub(r"[^A-Za-z0-9]", "", e.get("cups") or "SINCUPS")
    num = e.get("concepto")
    return f"real_{fac}_c{num:02d}_{cod}_{cups}" if num else f"real_{fac}_{cod}_{cups}"


def _leer_juego(ruta: Path) -> dict:
    juego = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    juego.setdefault("papeles_reales", [])
    return juego


def _escribir_juego(ruta: Path, juego: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(juego, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def grabar(pdf: Path, factura: str = "", nota: str = "", salida: Path | None = None) -> int:
    """Graba los escritos del PDF en el juego dorado, o en `salida` si se da
    (un archivo fuera del repositorio, para pasarlo después con `juntar`)."""
    destino = salida or JUEGO
    juego = _leer_juego(destino)
    ya = {c["id"] for c in juego["papeles_reales"]}
    if salida is not None and JUEGO.exists():
        # Lo que ya está en el juego del repositorio no se vuelve a sacar.
        ya |= {c["id"] for c in _leer_juego(JUEGO)["papeles_reales"]}

    nuevos = 0
    for e in partir_en_escritos(_texto_del_pdf(pdf)):
        ident = _identificador(e, factura)
        if ident in ya:
            print(f"  ya estaba: {ident}")
            continue
        juego["papeles_reales"].append(
            {
                "id": ident,
                "descripcion": nota
                or (
                    f"Papel real de la factura {e['factura'] or factura}, concepto "
                    f"{e['concepto']} · {e['codigo_glosa']} · {e['cups']} · "
                    f"{e['valor_objetado']}"
                ),
                "fuente": pdf.name,
                **{k: v for k, v in e.items() if k != "de_cuantos"},
                "defectos_conocidos": defectos_del_papel(e),
            }
        )
        ya.add(ident)
        nuevos += 1
        print(f"  GRABADO:   {ident}")

    _escribir_juego(destino, juego)
    return nuevos


def juntar(origen: Path) -> int:
    """Pasa al juego dorado del repositorio los casos de un archivo hecho con
    `--salida`, sin repetir los que ya estaban."""
    juego = _leer_juego(JUEGO)
    ya = {c["id"] for c in juego["papeles_reales"]}
    nuevos = 0
    for caso in _leer_juego(origen)["papeles_reales"]:
        if caso.get("id") in ya:
            print(f"  ya estaba: {caso.get('id')}")
            continue
        juego["papeles_reales"].append(caso)
        ya.add(caso["id"])
        nuevos += 1
        print(f"  GRABADO:   {caso['id']}")
    _escribir_juego(JUEGO, juego)
    return nuevos


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("pdf", type=Path, nargs="?", help="El PDF que produjo el motor")
    p.add_argument("--factura", default="", help="Número de factura, si el PDF no lo trae")
    p.add_argument("--nota", default="", help="Qué tiene de particular este caso")
    p.add_argument(
        "--salida", type=Path, help="Guardar en este archivo, fuera del repositorio (PC de cartera)"
    )
    p.add_argument("--juntar", type=Path, help="Pasar al juego un archivo hecho con --salida")
    a = p.parse_args()
    if a.juntar is not None:
        if not a.juntar.exists():
            sys.exit(f"No existe: {a.juntar}")
        n = juntar(a.juntar)
        print(f"\n{n} escrito(s) nuevo(s) en el juego dorado. Corra VERIFICAR para probarlos.")
        return
    if a.pdf is None:
        p.error("falta el PDF (o --juntar ARCHIVO)")
    if not a.pdf.exists():
        sys.exit(f"No existe: {a.pdf}")
    print(f"Leyendo {a.pdf.name}…")
    n = grabar(a.pdf, a.factura, a.nota, a.salida)
    donde = a.salida or "el juego dorado"
    print(f"\n{n} escrito(s) nuevo(s) en {donde}.")
    print("Súbalo al chat." if a.salida else "Corra VERIFICAR para probarlos.")


if __name__ == "__main__":
    main()
