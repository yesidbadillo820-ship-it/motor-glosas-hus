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

USO (en el equipo del auditor, sesión normal, sin permisos de administrador):

    python tools/grabar_caso_real.py "C:\\ruta\\Respuesta consolidada.pdf"
    python tools/grabar_caso_real.py papel.pdf --factura HUS0000549506

Después se corre VERIFICAR.cmd y los casos nuevos ya entran en la batería.

QUÉ SE GUARDA Y QUÉ NO. Se guarda el texto del escrito tal como salió impreso
—que es lo que la entidad lee— y los datos de identificación que el mismo papel
trae. NO se guarda nada del paciente: el nombre se reemplaza por una marca antes
de escribir el archivo, porque el juego dorado se versiona en el repositorio.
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
_ARRANQUE = re.compile(r"ESE\s+HUS\s+NO\s+ACEPTA", re.IGNORECASE)
_CABECERA_PAGINA = re.compile(r"(?=EMPRESA SOCIAL DEL ESTADO)")
_CONCEPTO = re.compile(r"CONCEPTO:\s*(\d+)\s*/\s*(\d+)\s*·\s*CUPS:\s*(\S+)")
_FACTURA = re.compile(r"FACTURA:\s*(HUS\d+)")
_EPS = re.compile(r"EPS\s*/\s*PAGADOR:\s*(.+?)\s*$", re.MULTILINE)
_FILA_TABLA = re.compile(
    r"^\s*([A-Z]{2}\d{4}|N/A)\s+(.*?)\s+(\$\s*[\d.,]+)\s+(RE\d{4})\s*$", re.MULTILINE
)
# Lo que nunca se versiona: el nombre del paciente.
_PACIENTE = re.compile(r"DEFENSA\s+T[ÉE]CNICA:\s*(.+?)\s*(?=\$|\n|$)", re.IGNORECASE)


def _texto_del_pdf(ruta: Path) -> str:
    try:
        import pdfplumber
    except ImportError:  # pragma: no cover
        sys.exit("Falta pdfplumber. Corra:  pip install pdfplumber")
    with pdfplumber.open(ruta) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


def _sin_paciente(texto: str) -> str:
    """El juego dorado se versiona: el nombre del paciente no entra."""
    return _PACIENTE.sub("DEFENSA TÉCNICA: <PACIENTE>", texto)


def partir_en_escritos(texto_pdf: str) -> list[dict]:
    """Un PDF (consolidado o individual) → la lista de escritos que trae."""
    escritos: list[dict] = []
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
                "texto": _sin_paciente(bloque.strip()),
            }
        )
    return escritos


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
    if "LEVANTAMIENTO" not in texto.upper() and "SE SOLICITA" not in texto.upper():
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


def grabar(pdf: Path, factura: str = "", nota: str = "") -> int:
    juego = json.loads(JUEGO.read_text(encoding="utf-8"))
    juego.setdefault("papeles_reales", [])
    ya = {c["id"] for c in juego["papeles_reales"]}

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

    JUEGO.write_text(json.dumps(juego, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return nuevos


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("pdf", type=Path, help="El PDF que produjo el motor")
    p.add_argument("--factura", default="", help="Número de factura, si el PDF no lo trae")
    p.add_argument("--nota", default="", help="Qué tiene de particular este caso")
    a = p.parse_args()
    if not a.pdf.exists():
        sys.exit(f"No existe: {a.pdf}")
    print(f"Leyendo {a.pdf.name}…")
    n = grabar(a.pdf, a.factura, a.nota)
    print(f"\n{n} escrito(s) nuevo(s) en el juego dorado. Corra VERIFICAR para probarlos.")


if __name__ == "__main__":
    main()
