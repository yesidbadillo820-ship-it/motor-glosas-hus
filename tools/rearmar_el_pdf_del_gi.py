"""rearmar_el_pdf_del_gi.py — Vuelve a armar el PDF de un GI con lo que ya tiene su carpeta.

17-12-2026, GI-33-5881-2026 (Dispensario). Al radicar la HUS0000582761 con el robot del
SIMED, el motor armó otra vez `GI-33-5881-2026.pdf`. La carátula decía «2 facturas, 77
folios», pero su resumen traía 3. La tercera era la HUS0000585876 de FOMAG ($ 89.900),
que esa mañana había pasado al GI-33-5883-2026 con `corregir_el_gi.py`. Se coló porque su
observación dice «la ventana tenía el GI-33-5881-2026». El motor ya no la cuenta
(`carpeta_del_gi.es_de_otro_gi`), y esta herramienta vuelve a armar el PDF que quedó en el
PC con la carátula de antes.

Qué hace:
1. Busca en el motor las facturas radicadas con ese GI, como la carátula
   (`carpeta_del_gi.filas_del_gi`).
2. Muestra lo que diría la carátula y los archivos de SOPORTES.
3. Con `--aplicar`, vuelve a armar `<GI>.pdf` con lo que ya está en SOPORTES. No agrega,
   no mueve ni borra ningún archivo: el PDF anterior se aparta como «<GI> (anterior …).pdf».

En el PC de cartera, en PowerShell con la sesión normal (sin administrador):

    cd C:\\motor-glosas\\repo
    venv\\Scripts\\python.exe tools\\rearmar_el_pdf_del_gi.py --gi GI-33-5881-2026
    venv\\Scripts\\python.exe tools\\rearmar_el_pdf_del_gi.py --gi GI-33-5881-2026 --aplicar
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@dataclass
class Rearmado:
    """Lo que la herramienta hizo, o haría sin `--aplicar`."""

    gi: str
    facturas: list[str] = field(default_factory=list)
    soportes: list[str] = field(default_factory=list)
    aplicado: bool = False
    pdf: str = ""
    hojas: int = 0
    apartado: str = ""


def rearmar(db: Any, gi: str, *, aplicar: bool = False, raiz: Optional[Path] = None) -> Rearmado:
    """Levanta `ValueError` con el motivo si no se puede (GI mal escrito, ninguna factura
    radicada con él en el motor, o su carpeta no existe)."""
    from app.models.db import GlosaRecord
    from app.services import carpeta_del_gi as cg

    try:
        gi = cg.consecutivo_valido(gi)
    except cg.DatoMalo as e:
        raise ValueError(str(e)) from e
    glosa = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.numero_radicado == gi)
        .order_by(GlosaRecord.id)
        .first()
    )
    if glosa is None:
        raise ValueError(f"En el motor no hay ninguna factura radicada con el {gi}.")
    raiz = raiz or cg.raiz_de_las_carpetas()
    carpeta = raiz / gi
    if not (carpeta / "SOPORTES").is_dir():
        raise ValueError(f"No está la carpeta {carpeta / 'SOPORTES'}.")
    filas = cg.filas_del_gi(db, gi, glosa)
    hecho = Rearmado(
        gi=gi,
        facturas=[f.factura for f in filas],
        soportes=sorted(p.name for p in (carpeta / "SOPORTES").iterdir() if p.is_file()),
    )
    if not aplicar:
        return hecho
    armada = cg.armar_la_carpeta(gi, raiz=raiz, resumen=filas)
    hecho.aplicado = True
    hecho.pdf = str(armada.pdf or "")
    hecho.hojas = armada.hojas
    hecho.apartado = armada.apartado or ""
    return hecho


def _imprimir(h: Rearmado) -> None:
    print(f"\n{h.gi}")
    print(f"  Facturas que dirá la carátula ({len(h.facturas)}): {', '.join(h.facturas)}")
    print(f"  Archivos de SOPORTES ({len(h.soportes)}):")
    for n in h.soportes:
        print(f"    - {n}")
    if not h.aplicado:
        print("\n  No se cambió nada. Para volver a armar el PDF, corra lo mismo con --aplicar.")
        return
    print(f"\n  Hecho: {h.pdf} ({h.hojas} hoja(s)).")
    if h.apartado:
        print(f"  El PDF anterior quedó como: {h.apartado}")


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Vuelve a armar el PDF de un GI.")
    p.add_argument("--gi", required=True, help="el GI (GI-33-5881-2026)")
    p.add_argument("--aplicar", action="store_true", help="hacerlo (sin esto, solo muestra)")
    args = p.parse_args(argv)
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        hecho = rearmar(db, args.gi, aplicar=args.aplicar)
    except ValueError as e:
        print(f"ERROR: {e}")
        return 2
    finally:
        db.close()
    _imprimir(hecho)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
