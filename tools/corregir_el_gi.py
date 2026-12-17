"""corregir_el_gi.py — Pasa una factura ya radicada de un GI a otro, en el motor y en su carpeta.

17-12-2026, HUS0000585876 (FOMAG). La ventana de «Marcar radicada» tenía escrito el
GI-33-5881-2026, que es el de la HUS0000583503 del Dispensario, y el robot de Horus la
radicó con ese. El GI que le dio Yesid a esta factura es el GI-33-5883-2026. El motor
la dejó con el 5881 y armó la carpeta `D:\\USUARIO CARTERA\\Documents\\GI-33-5881-2026`
con sus archivos.

Esta herramienta lo corrige sin borrar nada:

1. En el motor, la glosa de la factura que está con el GI equivocado queda con el bueno,
   en el número de la radicación y en la observación. El cambio queda en «Auditoría».
2. En la carpeta de los GI, los archivos de esa factura pasan de `<GI equivocado>\\SOPORTES`
   a `<GI bueno>\\SOPORTES`. Si allá ya hay uno con el mismo nombre, el nuevo lleva « (2)».
3. Se vuelve a armar `<GI bueno>.pdf`, con la carátula y el pie del GI bueno. En la carpeta
   del GI equivocado: si quedan archivos de otras facturas, se vuelve a armar su PDF sin
   esta; si no queda ninguno, su PDF se aparta como «<GI> (anterior …).pdf».

Sin `--aplicar` solo muestra lo que haría. Con `--nota "…"` agrega ese texto a la
observación de la radicación (por ejemplo, para dejar dicho por qué se corrigió).

Se puede correr otra vez sin daño (17-12-2026). Ese día se corrió dos veces con la misma
nota, y la nota decía el GI equivocado («la ventana tenía el GI-33-5881-2026»). La
segunda corrida tomó la glosa por esa nota, le cambió el GI equivocado por el bueno
dentro de la nota de la primera («…tenía el GI-33-5883-2026», que no es cierto) y la
volvió a agregar. Ahora:
- solo corrige la glosa que sigue con el GI equivocado (o sin número de radicación);
- si ya está con el bueno, no la vuelve a tocar, ni los archivos ni los PDF;
- con la misma nota, quita la copia dañada por la corrida repetida, y deja la nota una
  sola vez.

En el PC de cartera, en PowerShell con la sesión normal (sin administrador):

    cd C:\\motor-glosas\\repo
    venv\\Scripts\\python.exe tools\\corregir_el_gi.py --factura HUS0000585876 --de GI-33-5881-2026 --a GI-33-5883-2026
    venv\\Scripts\\python.exe tools\\corregir_el_gi.py --factura HUS0000585876 --de GI-33-5881-2026 --a GI-33-5883-2026 --aplicar
"""

from __future__ import annotations

import argparse
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(1, str(Path(__file__).resolve().parent))

#: Quién queda en «Auditoría» si no se dice otra cosa.
USUARIO = "herramienta corregir_el_gi"


@dataclass
class Correccion:
    """Lo que la herramienta hizo, o haría sin `--aplicar`."""

    factura: str
    de: str
    a: str
    glosas: list[str] = field(default_factory=list)  # «#10125 (FOMAG)»
    archivos: list[str] = field(default_factory=list)  # los que pasan de carpeta
    quedan_en_la_vieja: list[str] = field(default_factory=list)
    pdf_nuevo: str = ""
    pdf_viejo: str = ""
    aplicada: bool = False
    # Las que ya estaban con el GI bueno (una corrida anterior), y a cuáles se les quita
    # la nota dañada por una corrida repetida.
    ya_estaban: list[str] = field(default_factory=list)
    nota_reparada: list[str] = field(default_factory=list)

    @property
    def nada_que_hacer(self) -> bool:
        return not (self.glosas or self.archivos or self.nota_reparada)


def sin_la_nota_danada(observacion: str, nota: str, de: str, a: str) -> str:
    """La observación sin la copia de la nota que dañó una corrida repetida, y con la nota
    una sola vez. Si no hay nada que quitar, la misma observación.

    Una segunda corrida cambiaba `de` por `a` también dentro de la nota de la primera:
    «…la ventana tenía el GI-33-5881-2026» quedaba «…tenía el GI-33-5883-2026»."""
    original = observacion or ""
    nota = (nota or "").strip()
    if not nota:
        return original
    texto = original
    danada = nota.replace(de, a)
    if danada != nota:
        while danada in texto:
            texto = texto.replace(danada, "", 1)
    while texto.count(nota) > 1:
        i = texto.find(nota)
        texto = texto[:i] + texto[i + len(nota) :]
    return original if texto == original else " ".join(texto.split())


def _sin_ceros(factura: str) -> str:
    from tools.evidencias_a_pdf import normalizar_factura

    return normalizar_factura(factura or "")


def _de_la_factura(archivo: Path, corta: str) -> bool:
    from tools.evidencias_a_pdf import factura_de

    return _sin_ceros(factura_de(archivo)) == corta


def corregir(
    db: Any,
    factura: str,
    de: str,
    a: str,
    *,
    aplicar: bool = False,
    raiz: Optional[Path] = None,
    nota: str = "",
    usuario: str = USUARIO,
    ahora: Optional[datetime] = None,
) -> Correccion:
    """Pasa la factura del GI `de` al GI `a`. Levanta `ValueError` con el motivo si no se
    puede (GI mal escrito, los dos iguales, o el motor no tiene la factura con ese GI)."""
    from sqlalchemy import or_

    from app.models.db import GlosaRecord
    from app.repositories.audit_repository import AuditRepository
    from app.services import carpeta_del_gi as cg

    try:
        de = cg.consecutivo_valido(de)
        a = cg.consecutivo_valido(a)
    except cg.DatoMalo as e:
        raise ValueError(str(e)) from e
    if de == a:
        raise ValueError(f"El GI equivocado y el bueno son el mismo ({de}).")
    corta = _sin_ceros(factura)
    if not corta.startswith("HUS") or corta == "HUS":
        raise ValueError(f"«{factura}» no es una factura del hospital (HUS…).")

    candidatas = [
        g
        for g in db.query(GlosaRecord).filter(
            or_(
                GlosaRecord.numero_radicado.in_([de, a]),
                GlosaRecord.radicado_observacion.contains(de),
            )
        )
        if _sin_ceros(g.factura or "") == corta
    ]
    # Se corrige la que sigue con el GI equivocado, o la que no tiene número y lo nombra en
    # su observación. La que ya está con el bueno (una corrida anterior) no se vuelve a
    # corregir: a lo sumo se le quita la nota dañada (17-12-2026).
    glosas = [g for g in candidatas if (g.numero_radicado or "").strip() in ("", de)]
    ya = [g for g in candidatas if (g.numero_radicado or "").strip() == a]
    if not glosas and not ya:
        raise ValueError(
            f"En el motor no hay una glosa de la factura {factura} radicada con el {de}."
        )
    reparar = [
        g
        for g in ya
        if sin_la_nota_danada(g.radicado_observacion or "", nota, de, a)
        != (g.radicado_observacion or "")
    ]

    raiz = raiz or cg.raiz_de_las_carpetas()
    vieja = raiz / de
    nueva = raiz / a
    soportes_viejos = vieja / "SOPORTES"
    todos = (
        sorted(p for p in soportes_viejos.glob("*") if p.is_file())
        if soportes_viejos.is_dir()
        else []
    )
    mover = [p for p in todos if _de_la_factura(p, corta)]
    hecho = Correccion(
        factura=factura,
        de=de,
        a=a,
        glosas=[f"#{g.id} ({g.eps or 'sin entidad'})" for g in glosas],
        archivos=[p.name for p in mover],
        quedan_en_la_vieja=[p.name for p in todos if p not in mover],
        ya_estaban=[f"#{g.id} ({g.eps or 'sin entidad'})" for g in ya],
        nota_reparada=[f"#{g.id}" for g in reparar],
    )
    if not aplicar or hecho.nada_que_hacer:
        return hecho

    # 1. El motor.
    auditoria = AuditRepository(db)
    for g in reparar:
        antes_obs = g.radicado_observacion or ""
        g.radicado_observacion = sin_la_nota_danada(antes_obs, nota, de, a)[:2000] or None
        auditoria.registrar(
            usuario_email=usuario,
            usuario_rol="HERRAMIENTA",
            accion="CORREGIR_GI",
            tabla="historial",
            registro_id=g.id,
            campo="radicado_observacion",
            valor_anterior=antes_obs[:2000],
            valor_nuevo=g.radicado_observacion,
            detalle=(
                f"Se quitó de la observación de la factura {g.factura} la nota que dañó una "
                f"corrida repetida de tools/corregir_el_gi.py (decía el {a} donde iba el {de})."
            ),
        )
    for g in glosas:
        antes = g.numero_radicado
        if (g.numero_radicado or "") == de:
            g.numero_radicado = a
        observacion = (g.radicado_observacion or "").replace(de, a)
        if nota and nota not in observacion:
            observacion = f"{observacion} {nota}".strip()
        g.radicado_observacion = observacion[:2000] or None
        auditoria.registrar(
            usuario_email=usuario,
            usuario_rol="HERRAMIENTA",
            accion="CORREGIR_GI",
            tabla="historial",
            registro_id=g.id,
            campo="numero_radicado",
            valor_anterior=antes,
            valor_nuevo=g.numero_radicado,
            detalle=(
                f"La factura {g.factura} pasó del {de} al {a} (tools/corregir_el_gi.py). "
                f"Archivos que pasaron de carpeta: {len(mover)}."
                + (f" Nota: {nota}" if nota else "")
            )[:4000],
        )
    db.commit()

    # 2. Los archivos, sin pisar ninguno.
    movidos: list[str] = []
    if mover:
        destino = nueva / "SOPORTES"
        destino.mkdir(parents=True, exist_ok=True)
        for p in mover:
            lugar = cg._libre(destino / p.name)
            shutil.move(str(p), str(lugar))
            movidos.append(lugar.name)
    hecho.archivos = movidos
    hecho.aplicada = True
    if not glosas and not movidos:
        # Solo se quitó la nota dañada: los archivos y los PDF ya estaban bien.
        return hecho

    # 3. Los dos PDF del GI.
    resumen_nuevo = cg.filas_del_gi(db, a, (glosas or ya)[0])
    carpeta = cg.armar_la_carpeta(a, raiz=raiz, resumen=resumen_nuevo, guardados=movidos)
    hecho.pdf_nuevo = str(carpeta.pdf or "")
    if hecho.quedan_en_la_vieja:
        otra = db.query(GlosaRecord).filter(GlosaRecord.numero_radicado == de).first()
        resumen_viejo = cg.filas_del_gi(db, de, otra) if otra is not None else None
        rehecha = cg.armar_la_carpeta(de, raiz=raiz, resumen=resumen_viejo)
        hecho.pdf_viejo = str(rehecha.pdf or "")
    else:
        pdf_viejo = vieja / f"{de}.pdf"
        if pdf_viejo.is_file():
            sello = (ahora or datetime.now()).strftime("%Y%m%d %H%M%S")
            apartado = cg._libre(vieja / f"{de} (anterior {sello}).pdf")
            pdf_viejo.rename(apartado)
            hecho.pdf_viejo = str(apartado)
    hecho.aplicada = True
    return hecho


def _imprimir(h: Correccion) -> None:
    print(f"\nFactura {h.factura}: del {h.de} al {h.a}")
    if h.glosas:
        print(f"  En el motor: {len(h.glosas)} glosa(s): {', '.join(h.glosas)}")
    if h.ya_estaban:
        print(f"  Ya estaba(n) con el {h.a}: {', '.join(h.ya_estaban)}.")
    if h.nota_reparada:
        print(
            f"  La observación de {', '.join(h.nota_reparada)} tiene la nota que dañó una "
            f"corrida repetida (decía el {h.a} donde iba el {h.de}): se quita."
        )
    if h.archivos:
        print(f"  Archivos que pasan a la carpeta del {h.a} ({len(h.archivos)}):")
        for n in h.archivos:
            print(f"    - {n}")
    else:
        print(f"  En la carpeta del {h.de} no hay archivos de esta factura.")
    if h.quedan_en_la_vieja and (h.glosas or h.archivos):
        print(
            f"  En la carpeta del {h.de} quedan {len(h.quedan_en_la_vieja)} archivo(s) de "
            "otras facturas: su PDF se vuelve a armar sin esta."
        )
    if h.nada_que_hacer:
        print("\n  Ya estaba corregida: no hay nada que cambiar.")
        return
    if not h.aplicada:
        print("\n  No se cambió nada. Para hacerlo, corra lo mismo con --aplicar.")
        return
    print("\n  Hecho.")
    if h.pdf_nuevo:
        print(f"  PDF del {h.a}: {h.pdf_nuevo}")
    if h.pdf_viejo:
        print(f"  Carpeta del {h.de}: {h.pdf_viejo}")


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Pasa una factura radicada de un GI a otro.")
    p.add_argument("--factura", required=True, help="la factura (HUS0000585876)")
    p.add_argument("--de", required=True, help="el GI equivocado (GI-33-5881-2026)")
    p.add_argument("--a", required=True, help="el GI bueno (GI-33-5883-2026)")
    p.add_argument("--nota", default="", help="texto que se agrega a la observación")
    p.add_argument("--aplicar", action="store_true", help="hacerlo (sin esto, solo muestra)")
    args = p.parse_args(argv)
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        hecho = corregir(
            db, args.factura, args.de, args.a, aplicar=args.aplicar, nota=args.nota.strip()
        )
    except ValueError as e:
        print(f"ERROR: {e}")
        return 2
    finally:
        db.close()
    _imprimir(hecho)
    return 0


if __name__ == "__main__":
    sys.exit(main())
