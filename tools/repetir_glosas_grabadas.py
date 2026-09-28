"""repetir_glosas_grabadas.py — Pasa las glosas grabadas por el código de hoy, sin IA.

QUÉ HACE
--------
Desde el 28-09-2026 el motor graba cada glosa que analiza
(`app/services/grabadora_glosas.py`): lo que recibió, lo que le preguntó a la
IA, lo que la IA contestó y el escrito que salió. Este programa vuelve a pasar
esas glosas por el código que hay hoy en el PC, dándole a cada llamada la
respuesta que la IA dio la primera vez. No gasta un peso de IA y no hay que
correr lotes.

Sirve para saber, antes de dar un arreglo por bueno, qué escritos cambia y si
alguno sale PEOR: un bloqueo para radicar o un hallazgo del verificador de
citas que antes no tenía. Lo que no dice es qué contestaría la IA hoy si el
arreglo le cambió lo que se le pregunta: eso solo lo dice una corrida real.

USO (en el PC del motor, sesión normal, sin «Ejecutar como administrador»):
    tools\\REPETIR_GLOSAS_GRABADAS.cmd                     (doble clic: todas)
    venv\\Scripts\\python.exe tools\\repetir_glosas_grabadas.py
    venv\\Scripts\\python.exe tools\\repetir_glosas_grabadas.py --factura HUS0000538275
    venv\\Scripts\\python.exe tools\\repetir_glosas_grabadas.py --codigo CL0101 --desde 2026-09-01
    venv\\Scripts\\python.exe tools\\repetir_glosas_grabadas.py --ultimas 50
    venv\\Scripts\\python.exe tools\\repetir_glosas_grabadas.py --contar

QUÉ ENTREGA
-----------
En pantalla, una línea por glosa mientras avanza y al final el resumen:
cuántas salieron iguales, cuántas cambiaron, cuáles salieron peores y por qué.
El resumen queda también en `data\\repeticiones\\repeticion_AAAAMMDD_HHMMSS.txt`.
Se le quita el nombre del paciente que reconoció el motor y los números de
documento; aun así, conviene leerlo antes de pegarlo en el chat.

Si se corta a la mitad, se vuelve a correr: no gasta nada y no cambia nada.
Termina con código 1 si alguna salió PEOR o no se pudo repetir; 0 si no.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


def _servicio_del_motor() -> Any:
    """El mismo servicio que arma el motor para /analizar."""
    from app.api.routers.analizar import get_glosa_service

    return get_glosa_service()


async def _repetir_todas(
    servicio: Any, ids: list[int], ruta: Path, avisar: Callable[[str], None]
) -> list:
    from app.services import grabadora_glosas as grab
    from app.services import repeticion_glosas as rep

    resultados = []
    for n, glosa_id in enumerate(ids, 1):
        # Una glosa que no se deja leer (archivo ocupado, renglón dañado) queda
        # en el informe como NO SE PUDO; las demás siguen.
        try:
            grabada = grab.cargar(glosa_id, ruta)
        except Exception as e:  # noqa: BLE001
            grabada = None
            r = rep.Repeticion(
                glosa_id=glosa_id,
                factura="",
                codigo="",
                eps="",
                grabada_el="",
                version_grabada="",
                estado=rep.NO_SE_PUDO,
                detalle=f"No se pudo leer la grabación: {type(e).__name__}: {e}"[:300],
            )
        else:
            if grabada is None:
                continue
            r = await rep.repetir_una(servicio, grabada, ruta=ruta)
        resultados.append(r)
        avisar(
            f"[{n}/{len(ids)}] #{r.glosa_id} · {r.factura or 's/n'} · {r.codigo or 's/código'} "
            f"→ {r.estado} ({r.segundos:.1f} s)"
        )
    return resultados


def main(argv: Optional[list[str]] = None, servicio: Any = None) -> int:
    ap = argparse.ArgumentParser(
        description="Repite las glosas grabadas con el código de hoy, sin llamar a la IA."
    )
    ap.add_argument("--factura", default="", help="solo esa factura (HUS0000538275 o 538275)")
    ap.add_argument("--codigo", default="", help="solo ese código de glosa (CL0101)")
    ap.add_argument("--desde", default="", help="solo las grabadas desde esa fecha (AAAA-MM-DD)")
    ap.add_argument("--ultimas", type=int, default=0, help="solo las N más recientes")
    ap.add_argument("--contar", action="store_true", help="solo decir cuántas hay grabadas")
    ap.add_argument("--archivo", default="", help="otro archivo de grabaciones")
    ap.add_argument("--salida", default="", help="otra carpeta para el resumen")
    a = ap.parse_args(argv)

    # Antes de cargar el motor: en la repetición nada sale del PC y nada se graba.
    os.environ["GLOSA_GRABAR_GLOSAS"] = "0"
    os.environ["MULTI_AGENT_HABILITADO"] = "0"
    os.environ["POSTHOG_API_KEY"] = ""

    from app.services import grabadora_glosas as grab
    from app.services import repeticion_glosas as rep

    ruta = Path(a.archivo) if a.archivo else grab.ruta_grabaciones()
    if a.contar:
        c = grab.contar(ruta)
        print(
            f"Glosas grabadas: {c['glosas']} · desde {c['desde'][:10] or '—'} "
            f"hasta {c['hasta'][:10] or '—'} · {c['megas']} MB en {ruta}"
        )
        return 0

    ids = grab.buscar(ruta, factura=a.factura, codigo=a.codigo, desde=a.desde, ultimas=a.ultimas)
    if not ids:
        print(
            f"No hay glosas grabadas con ese filtro en {ruta}. El motor graba cada glosa "
            "que analiza desde que se actualizó con la grabadora (28-09-2026)."
        )
        return 0

    print(f"Voy a repetir {len(ids)} glosa(s) con el código de hoy. No se llama a la IA.")
    servicio = servicio if servicio is not None else _servicio_del_motor()
    bloqueadas: list[str] = []
    rep.bloquear_la_ia(servicio, bloqueadas)
    resultados = asyncio.run(_repetir_todas(servicio, ids, ruta, print))

    from app.core.version import commit_del_repo

    texto = rep.resumen(resultados, commit_del_repo()[:12])
    if bloqueadas:
        texto += (
            f"\n\nOJO: {len(bloqueadas)} llamada(s) intentaron ir a la IA de verdad y se "
            f"bloquearon ({', '.join(sorted(set(bloqueadas)))}). Hay un camino del motor que "
            "llama a la IA por fuera de las tres funciones que se graban: hay que revisarlo."
        )
    print()
    print(texto)
    carpeta = Path(a.salida) if a.salida else RAIZ / "data" / "repeticiones"
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo = carpeta / f"repeticion_{datetime.now():%Y%m%d_%H%M%S}.txt"
        archivo.write_text(texto + "\n", encoding="utf-8")
        print(f"\nEl resumen quedó en {archivo}")
    except OSError as e:
        print(f"\nNo se pudo guardar el resumen en {carpeta}: {e}")
    malas = [r for r in resultados if r.estado in (rep.PEOR, rep.NO_SE_PUDO)]
    return 1 if malas or bloqueadas else 0


if __name__ == "__main__":
    sys.exit(main())
