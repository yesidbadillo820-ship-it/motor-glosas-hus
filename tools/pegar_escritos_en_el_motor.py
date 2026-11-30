"""pegar_escritos_en_el_motor.py — Los escritos de una factura, guardados de una vez.

30-11-2026 (HUS0000566818, SALUD TOTAL). Yesid: «EN LUGAR DE YO COLOCARLE ESE ESCRITO A
MANO LO PUEDES COLOCAR DIRECTAMENTE EN EL MOTOR CON UN CODIGO DE UNA VEZ». Hasta ese día,
cada escrito que Claude armaba con los soportes se pegaba con «✍ Corregir a mano», un
grupo de renglones a la vez.

Esta herramienta lee un archivo con los escritos de una factura y guarda cada uno en
sus grupos de renglones con el mismo código del botón (`app/services/escrito_a_mano.py`):
- pasa por los mismos frenos y queda LISTO o NO LISTO, con el motivo;
- pasa a los renglones gemelos del grupo (MG-24);
- deja su renglón en «Auditoría» y su versión.
Si el grupo ya tiene ese mismo escrito, solo lo vuelve a pasar por los frenos de hoy. Así
se quitó en la HUS0000566818 el aviso viejo de una ubicación que no se halló.

No toca, y dice por qué:
- el renglón que ya tiene la decisión de la entidad o la nota crédito;
- el que aceptó plata, porque el escrito del archivo es de defensa;
- el que ya se radicó;
- el que no tiene un escrito todavía («Analizar» primero).

EL ARCHIVO (texto UTF-8, fuera del repositorio; lo arma Claude):
    {
      "factura": "HUS0000566818",
      "glosa": 9455,
      "escritos": [
        {"codigo": "SO3601", "texto": "ESE HUS NO ACEPTA LA GLOSA SO3601 ..."},
        {"codigo": "FA0601", "observacion": "INSUMOS", "texto": "..."}
      ]
    }
- «glosa» es el número de la glosa del libro («Quedó en la glosa #9455 de la factura»).
  Si falta y la factura tiene más de una, la herramienta no adivina: las nombra y para.
- «observacion» es opcional: solo los renglones cuya observación de la entidad la trae.

USO  (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador, sin bots)

    :: 1) Ver qué haría, grupo por grupo (no cambia nada)
    venv\\Scripts\\python.exe tools\\pegar_escritos_en_el_motor.py "D:\\...\\escritos.json"

    :: 2) Guardarlos
    venv\\Scripts\\python.exe tools\\pegar_escritos_en_el_motor.py "D:\\...\\escritos.json" --aplicar

Sin IA y sin costo. Permisos: sesión normal del auditor. No necesita ser administrador.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUIEN = "herramienta:pegar_escritos_en_el_motor"
ROL = "HERRAMIENTA"
ANCHO = 74


@dataclass
class Grupo:
    """Los renglones de la factura que hoy tienen el mismo escrito (un grupo de MG-24)."""

    codigo: str
    observacion: str
    glosas: list = field(default_factory=list)  # las glosas que contestan los renglones

    @property
    def representante(self) -> Any:
        return self.glosas[0]


@dataclass
class Resultado:
    """Lo que pasó (o pasaría) con un grupo."""

    grupo: Grupo
    que_hace: str  # "pega", "revisa", "nada" o "no se toca"
    antes: str = ""  # LISTO / NO LISTO / SIN CALIFICAR
    despues: str = ""
    motivos: list = field(default_factory=list)
    nota: str = ""


def leer_el_archivo(ruta: Path) -> dict:
    """El archivo de escritos, revisado. `ValueError` con lo que está mal."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise ValueError(f"No se pudo leer el archivo {ruta}: {e}") from e
    if not isinstance(datos, dict):
        raise ValueError("El archivo debe traer un objeto con «factura» y «escritos».")
    factura = str(datos.get("factura") or "").strip().upper()
    if not factura:
        raise ValueError("Falta «factura» en el archivo.")
    escritos = datos.get("escritos")
    if not isinstance(escritos, list) or not escritos:
        raise ValueError("Falta la lista «escritos» en el archivo.")
    limpios = []
    for i, e in enumerate(escritos, 1):
        if not isinstance(e, dict):
            raise ValueError(f"El escrito {i} no es un objeto con «codigo» y «texto».")
        codigo = str(e.get("codigo") or "").strip().upper()
        texto = str(e.get("texto") or "").strip()
        if not codigo or len(texto) < 20:
            raise ValueError(f"El escrito {i} necesita «codigo» y un «texto» de 20 letras o más.")
        limpios.append(
            {
                "codigo": codigo,
                "texto": texto,
                "observacion": str(e.get("observacion") or "").strip(),
            }
        )
    glosa = datos.get("glosa")
    try:
        glosa = int(glosa) if glosa not in (None, "") else None
    except (TypeError, ValueError) as e:
        raise ValueError(f"«glosa» debe ser un número: {glosa!r}") from e
    return {"factura": factura, "glosa": glosa, "escritos": limpios}


def la_glosa_del_libro(db: Any, factura: str, glosa_id: Optional[int]) -> int:
    """El número de la glosa del libro de la factura. `ValueError` si no se puede saber
    sin adivinar (ninguna, otra factura, o más de una sin decir cuál)."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord

    libros = sorted(
        {
            gid
            for (gid,) in db.query(ConceptoGlosaRecord.glosa_id).filter(
                ConceptoGlosaRecord.factura == factura
            )
        }
    )
    if glosa_id is not None:
        libro = db.get(GlosaRecord, glosa_id)
        if libro is None or glosa_id not in libros:
            raise ValueError(
                f"La glosa #{glosa_id} no es una glosa del libro de la factura {factura}"
                + (
                    f" (las de la factura: {', '.join(f'#{x}' for x in libros)})."
                    if libros
                    else "."
                )
            )
        return glosa_id
    if not libros:
        raise ValueError(f"La factura {factura} no tiene renglones cargados en el motor.")
    if len(libros) > 1:
        raise ValueError(
            f"La factura {factura} tiene {len(libros)} glosas del libro "
            f"({', '.join(f'#{x}' for x in libros)}). Ponga en el archivo cuál es: «glosa»."
        )
    return libros[0]


def _por_que_no(glosa: Any) -> str:
    """Por qué no se le cambia el escrito a la respuesta de un renglón. Vacío si se puede."""
    from app.services import respuesta_del_concepto as rdc

    cerrado = rdc._lo_cerrado(glosa)
    if cerrado:
        return cerrado
    try:
        if float(getattr(glosa, "valor_aceptado", 0) or 0) > 0.5:
            return "aceptó plata, y el escrito del archivo es de defensa"
    except (TypeError, ValueError):
        return "lo aceptado no es un número"
    if getattr(glosa, "radicado_en", None):
        return "ya se radicó"
    return ""


def los_grupos(db: Any, libro_id: int, codigo: str, observacion: str = "") -> tuple[list, list]:
    """Los grupos de la glosa del libro con ese código (y esa observación, si se da), y
    los renglones que no se tocan, con su motivo."""
    from app.models.db import ConceptoGlosaRecord
    from app.services import respuesta_del_concepto as rdc

    conceptos = [
        c
        for c in db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro_id)
        .order_by(ConceptoGlosaRecord.id)
        if str(c.codigo_glosa or "").strip().upper() == codigo
        and (not observacion or observacion.upper() in str(c.observacion_eps or "").upper())
    ]
    from app.services.detector_requiere_soportes import sin_dictamen_real

    copias = rdc.copias_de(db, conceptos)
    por_escrito: dict[str, Grupo] = {}
    saltados: list[dict] = []
    for c in conceptos:
        glosa = copias.get(c.id)
        if glosa is None or sin_dictamen_real(getattr(glosa, "dictamen", None)):
            saltados.append(
                {
                    "concepto_id": c.id,
                    "codigo": codigo,
                    "motivo": "no tiene un escrito todavía: use «Analizar» primero",
                }
            )
            continue
        grupo = por_escrito.setdefault(
            glosa.dictamen, Grupo(codigo=codigo, observacion=str(c.observacion_eps or ""))
        )
        grupo.glosas.append(glosa)
    # Un grupo con un solo renglón cerrado no se toca entero: el cambio del renglón que se
    # analizó pasa a sus gemelos (MG-24), y ese renglón no se puede cambiar.
    grupos: list[Grupo] = []
    for gr in por_escrito.values():
        motivo = next((m for m in (_por_que_no(g) for g in gr.glosas) if m), "")
        if motivo:
            saltados.extend(
                {"concepto_id": g.responde_concepto_id, "codigo": codigo, "motivo": motivo}
                for g in gr.glosas
            )
        else:
            grupos.append(gr)
    # El representante de cada grupo es el renglón que se analizó (la glosa de origen de
    # las copias de MG-24): así sus gemelos reciben el cambio como con el botón.
    es_copia = rdc._origen_de_cada_copia(db, [g.id for gr in grupos for g in gr.glosas])
    for gr in grupos:
        gr.glosas.sort(key=lambda g: (g.id in es_copia, g.id))
    return grupos, saltados


def _veredicto(glosa: Any) -> str:
    from app.services import veredicto_guardado as vg

    estado = str(getattr(glosa, "veredicto_radicar", "") or "")
    return {vg.LISTO: "LISTO", vg.NO_LISTO: "NO LISTO"}.get(estado, "SIN CALIFICAR")


def pegar_en_el_grupo(db: Any, grupo: Grupo, texto: str, *, aplicar: bool) -> Resultado:
    """El escrito en el grupo, como «Corregir a mano». Sin `aplicar`, solo dice qué
    pasaría (el veredicto que saldría) y no guarda nada."""
    from app.services import escrito_a_mano as eam
    from app.services import escrito_cambiado as ec

    rep = grupo.representante
    antes = _veredicto(rep)
    que_hace = "pega"
    try:
        nuevo_html, que_cambio = eam.dictamen_con_el_escrito(rep.dictamen, texto)
    except eam.NoSeGuardo as e:
        if e.mensaje != eam.NO_CAMBIO:
            return Resultado(grupo, "no se toca", antes, antes, nota=e.mensaje)
        # El mismo escrito: se vuelve a pasar por los frenos de hoy, sin cambiarlo.
        nuevo_html, que_hace = rep.dictamen, "revisa"
        que_cambio = "el escrito (era el mismo: se volvió a pasar por los frenos)"
    revision = ec.revisar(rep, nuevo_html, dictamen_anterior=rep.dictamen)
    despues = "NO LISTO" if revision.bloqueado else "LISTO"
    if que_hace == "revisa" and revision.dictamen == rep.dictamen and despues == antes:
        return Resultado(grupo, "nada", antes, despues, list(revision.motivos), "ya estaba así")
    if not aplicar:
        return Resultado(grupo, que_hace, antes, despues, list(revision.motivos))
    from app.services import respuesta_del_concepto as rdc

    viejo = rep.dictamen
    guardado = eam.guardar(db, rep, nuevo_html, que_cambio=que_cambio, quien=QUIEN, rol=ROL)
    # Los del grupo que no son copias registradas de este renglón no los pasó el botón.
    # Se copian de una vez, como «Analizar todos» (MG-24); el que no sea de la misma
    # glosa (otro servicio en una de tarifa) se guarda solo, con lo mismo.
    faltan = [g for g in grupo.glosas[1:] if g.dictamen == viejo]
    if faltan:
        copia = rdc.copiar_al_grupo(db, rep, [g.responde_concepto_id for g in faltan], quien=QUIEN)
        saltados = {s["concepto_id"] for s in copia["saltados"]}
        for g in faltan:
            if g.responde_concepto_id in saltados:
                eam.guardar(db, g, nuevo_html, que_cambio=que_cambio, quien=QUIEN, rol=ROL)
    return Resultado(
        grupo,
        que_hace,
        antes,
        "NO LISTO" if guardado["bloqueado_para_radicar"] else "LISTO",
        list(guardado["motivos_bloqueo"]),
    )


def pegar(db: Any, datos: dict, *, aplicar: bool) -> tuple[list, list]:
    """Todos los escritos del archivo. Devuelve los resultados por grupo y los renglones
    que no se tocan."""
    libro_id = la_glosa_del_libro(db, datos["factura"], datos["glosa"])
    resultados: list[Resultado] = []
    saltados: list[dict] = []
    for e in datos["escritos"]:
        grupos, fuera = los_grupos(db, libro_id, e["codigo"], e["observacion"])
        saltados.extend(fuera)
        if not grupos and not fuera:
            saltados.append(
                {
                    "concepto_id": None,
                    "codigo": e["codigo"],
                    "motivo": "la factura no tiene renglones con ese código",
                }
            )
        for gr in grupos:
            resultados.append(pegar_en_el_grupo(db, gr, e["texto"], aplicar=aplicar))
    return resultados, saltados


def _imprimir(datos: dict, resultados: list, saltados: list, aplicar: bool) -> None:
    print("=" * ANCHO)
    print(
        f"  Escritos para la factura {datos['factura']}"
        + (" — GUARDADOS" if aplicar else " — ENSAYO, no se guardó nada")
    )
    print("=" * ANCHO)
    verbo = {
        "pega": "pega el escrito",
        "revisa": "vuelve a revisar los frenos",
        "nada": "nada que hacer",
        "no se toca": "no se toca",
    }
    for r in resultados:
        n = len(r.grupo.glosas)
        print(f"- {r.grupo.codigo} · {n} renglón(es) · {r.grupo.observacion[:60]}")
        print(
            f"    {verbo.get(r.que_hace, r.que_hace)}: {r.antes} → {r.despues}"
            + (f" ({r.nota})" if r.nota else "")
        )
        for m in r.motivos[:3]:
            print(f"      · {m}")
    if saltados:
        print("-" * ANCHO)
        print(f"  Renglones que no se tocan: {len(saltados)}")
        vistos: dict[str, int] = {}
        for s in saltados:
            llave = f"{s['codigo']}: {s['motivo']}"
            vistos[llave] = vistos.get(llave, 0) + 1
        for llave, n in vistos.items():
            print(f"    · {llave} ({n})")
    no_listos = sum(1 for r in resultados if r.despues == "NO LISTO")
    print("=" * ANCHO)
    if no_listos:
        print(f"  {no_listos} grupo(s) quedan NO LISTO: lea el motivo y corrija ese escrito.")
    if not aplicar:
        print("  Para guardarlo, corra lo mismo con --aplicar.")


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Guarda de una vez los escritos de una factura.")
    p.add_argument("archivo", help="el archivo .json con la factura y los escritos")
    p.add_argument("--aplicar", action="store_true", help="guardarlos (sin esto, solo muestra)")
    args = p.parse_args(argv)
    try:
        datos = leer_el_archivo(Path(args.archivo))
    except ValueError as e:
        print(f"ERROR: {e}")
        return 2
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        resultados, saltados = pegar(db, datos, aplicar=args.aplicar)
    except ValueError as e:
        print(f"ERROR: {e}")
        return 2
    finally:
        db.close()
    _imprimir(datos, resultados, saltados, args.aplicar)
    return 0


if __name__ == "__main__":
    sys.exit(main())
