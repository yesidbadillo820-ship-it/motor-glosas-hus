"""Excel con las facturas COOSALUD que el robot de radicacion NO envia, para el equipo.

Lo pidio Yesid el 10-12-2026: «mientras corren las que estan bien podriamos mirar
esas que tienen inconsistencias en un excel para mandarla al equipo y que las
vayan corrigiendo».

Usa la misma revision del robot (radicar_coosalud_portal.py, que tiene que estar
en la misma carpeta que este archivo): mira las carpetas como estan AHORA, no el
registro. El registro no sirve para esto: una factura que ya se corrigio sigue
ahi con su renglon REVISAR viejo, porque el robot no anota cuando una factura
pasa a estar lista.

Desde el v4 del robot salen tambien las facturas de las carpetas con una nota en
el nombre (por ejemplo «ENV-239690-VENCE 7-12-dev. la factura-sacar del envio»),
menos las de las notas que Yesid ya autorizo en NOTAS_AUTORIZADAS.txt.

Desde el v5 (10-12-2026) ya no salen los nombres que el robot corrige solo (.PDF,
NIT con digito, espacios, copias HUSnnn.pdf), y salen las que el robot no mando
por lo que traen por dentro: el XML o el RIPS de otra factura (como la HUS589652
con el XML de la HUS589650), un PDF de otra factura, o los avisos de soportes del
portal. El XML, el RIPS y el CUV se miran aqui mismo; los PDF y los avisos salen
del registro del robot, porque se miran al mandar.

Solo lee la carpeta de \\\\prime: no cambia, no mueve y no borra nada. Deja
REVISAR_COOSALUD_<ddmmaaaa_hhmm>.xlsx en la carpeta de salida del robot y lo abre:
- RESUMEN: cuantas por gestor y por tipo de problema;
- TODAS y una hoja por gestor (KARIN, LILIANA, SOFIA, ...): factura, ENV, el
  problema, que hay que hacer y el enlace a la carpeta de la factura.

Se corre con la sesion normal, sin administrador:
    py lista_revisar_coosalud.py [carpeta] [--salida CARPETA] [--no-abrir]
Despues de corregir, se vuelve a correr y salen solo las que faltan.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import radicar_coosalud_portal as rc  # noqa: E402

# (texto del problema que da el robot, que hay que hacer). Se usa el primero que coincida.
QUE_HACER: list[tuple[str, str]] = [
    (
        "la carpeta dice que no se manda",
        "No se manda: el nombre de la carpeta dice que esta factura no va. Si de verdad va,"
        " quitarle esa nota al nombre de la carpeta (que quede ENV-número) y avisar.",
    ),
    (
        "la carpeta tiene la nota",
        "Se manda solo cuando Yesid diga que esa nota va (el robot se lo pregunta al arrancar)."
        " Si la nota ya no aplica, quitarla del nombre de la carpeta.",
    ),
    (
        "falta el XML",
        "Poner el XML de la factura (el AttachedDocument validado por la DIAN), con el nombre {fac}.xml.",
    ),
    (
        "falta el JSON de RIPS",
        "Poner el RIPS en JSON validado por el Ministerio, con el nombre {fac}.json.",
    ),
    ("falta el CUV", "Poner el CUV que entrega el Ministerio, con el nombre CUV_{fac}.json."),
    (
        "NIT del nombre",
        "Renombrar: el NIT va 900006037, sin dígito de verificación (PREFIJO_900006037_{fac}.pdf).",
    ),
    (
        "sin tipificar",
        "Renombrar como PREFIJO_900006037_{fac}.pdf, sin espacios ni nada de más al final. Si"
        " hay dos del mismo tipo, unirlos en un solo PDF.",
    ),
    (
        "de otra factura",
        "Revisar: el nombre trae otro número de factura. Confirmar de qué factura es el soporte"
        " y corregir el nombre, o poner el soporte correcto.",
    ),
    (
        "prefijo que no esta",
        "Renombrar con un prefijo de la lista del portal (FEV, HEV, EPI, PDX, DQX, RAN, CRC, OPF, PDE…).",
    ),
    ("tipo de archivo", "Quitarlo o pasarlo a PDF: el portal solo recibe XML, JSON y PDF."),
    (
        "ningun PDF de soporte",
        "Poner los soportes en PDF con el nombre PREFIJO_900006037_{fac}.pdf.",
    ),
    (
        "solo lleva el numero",
        "Si es la factura (la representación gráfica), renombrarla FEV_900006037_{fac}.pdf.",
    ),
    # v5: lo que el robot ve por dentro de los archivos o en los avisos del portal.
    (
        "trae por dentro la factura",
        "Poner el archivo de esta factura: el que está en la carpeta es de otra factura"
        " (se ve por dentro, aunque el nombre diga {fac}).",
    ),
    (
        "habla de la factura",
        "Revisar el PDF: por dentro es de otra factura. Poner el soporte de {fac}.",
    ),
    (
        "dos archivos distintos para el mismo",
        "Dejar uno solo: hay dos archivos distintos para el mismo soporte. Quitar el que no va,"
        " o unirlos en un solo PDF si los dos sirven.",
    ),
    ("no es un PDF", "El archivo está dañado o vacío: ponerlo otra vez desde el original."),
    ("no se puede leer como JSON", "El JSON está dañado o vacío: ponerlo otra vez."),
    (
        "no valido el RIPS",
        "El CUV dice que el Ministerio no validó el RIPS: validarlo otra vez y poner el CUV nuevo.",
    ),
    ("es del NIT", "El RIPS es de otro prestador: poner el RIPS del HUS (NIT 900006037)."),
    (
        "el portal pide una sola por envio",
        "El RIPS trae servicios de dos sedes del HUS (codPrestador) y el portal pide escoger"
        " una sola. Decidir en cuál se radica y avisar: el robot no adivina la sede.",
    ),
    (
        "y el portal solo ofrece",
        "El RIPS es de una sede (codPrestador) que el portal no tiene en su lista: revisar el"
        " RIPS. El portal solo ofrece la 680010079201 (HUS) y la 680010079203 (Unidad"
        " Ambulatoria de Rehabilitación).",
    ),
    (
        "Avisos",
        "Corregir lo que dice el aviso del portal (por ejemplo, un soporte exigido que falta)."
        " El robot no manda facturas con avisos (Yesid, 10-12-2026).",
    ),
]
RECHAZADA = "Corregir lo que dice el portal y avisar: el robot no vuelve a enviar las rechazadas."
SIGUE_IGUAL = (
    "La carpeta sigue igual que el {fecha}, cuando no se mandó: el robot la vuelve a mandar"
    " sola en cuanto se corrija algo en ella."
)
COLUMNAS = ["Gestor", "Carpeta ENV", "Factura", "Estado", "Problema", "Qué hacer", "Carpeta"]
ANCHOS = [14, 22, 13, 16, 70, 70, 60]


def que_hacer(fac: str, problemas: list[str]) -> str:
    acciones: list[str] = []
    for p in problemas:
        accion = next((a for clave, a in QUE_HACER if clave in p), "Revisar: " + p)
        accion = accion.format(fac=fac)
        if accion not in acciones:
            acciones.append(accion)
    return "\n".join(acciones)


def filas_revisar(raiz: Path, salida: Path, facturas=None, reg=None) -> list[dict]:
    """Las facturas que el robot hoy dejaria en REVISAR, y las rechazadas por el portal.

    El modo TODO del robot (v7) le pasa las facturas que ya leyo y su registro, para no
    volver a leer las carpetas."""
    if facturas is None:
        rc.olvidar_listados()
        descargas = rc.carpeta_descargas(raiz)
        rc.log("  Buscando las carpetas de factura (HUSnnn)...")
        facturas = []
        aviso = time.time()
        carpetas = rc.buscar_facturas(raiz)
        for i, c in enumerate(carpetas, 1):
            f = rc.armar_factura(c, False)
            f.descargas = descargas
            facturas.append(f)
            if time.time() - aviso > 10:
                rc.log(f"      ... revisando archivos: {i} de {len(carpetas)} facturas")
                aviso = time.time()
        # Las notas que Yesid ya autorizo (NOTAS_AUTORIZADAS.txt del robot) no se listan.
        rc.soltar_notas(facturas, rc.leer_notas(salida))
    if reg is None:
        reg = rc.Registro(salida, "1/1", "revisar")  # solo lee los registros: no escribe nada
    grupos = rc.resumen_local(facturas, reg, argparse.Namespace(reintentar_rechazadas=False))
    filas = []
    for f in grupos["revisar"]:
        filas.append(_fila(f, "REVISAR", f.revisar, que_hacer(f.numero, f.revisar)))
    for f in grupos["rechazadas"]:
        motivo = reg.ultimos.get(f.numero, {}).get("Detalle", "") or "sin motivo en el registro"
        filas.append(_fila(f, "RECHAZADA POR EL PORTAL", [motivo], RECHAZADA))
    # v7: las que no se mandaron por un problema y su carpeta sigue igual desde ese dia.
    for f in grupos.get("sin_cambio", []):
        previo = reg.ultimos.get(f.numero, {})
        problemas = [previo.get("Detalle", "")[len("NO se envio") :].lstrip(": ")]
        hacer = (
            que_hacer(f.numero, problemas)
            + "\n"
            + SIGUE_IGUAL.format(fecha=previo.get("Fecha_hora", ""))
        )
        filas.append(_fila(f, "REVISAR (AL MANDAR)", problemas, hacer))
    # v5: las que parecen listas pero el robot no las mandaria por lo que traen por dentro.
    for f in grupos["enviar"]:
        problemas, _ = rc.revisar_contenido(f, pdfs=False)
        if problemas:
            filas.append(_fila(f, "REVISAR", problemas, que_hacer(f.numero, problemas)))
            continue
        previo = reg.ultimos.get(f.numero, {})
        detalle = previo.get("Detalle", "")
        if previo.get("Resultado") == rc.R_REVISAR and detalle.startswith("NO se envio"):
            # Un PDF de otra factura o los avisos del portal: se ve al mandar, no aqui.
            problemas = [detalle[len("NO se envio") :].lstrip(": ")]
            filas.append(_fila(f, "REVISAR (AL MANDAR)", problemas, que_hacer(f.numero, problemas)))
    filas.sort(key=lambda x: (x["Gestor"], rc.clave_natural(x["Carpeta ENV"]), x["Factura"]))
    return filas


def _fila(f, estado: str, problemas: list[str], hacer: str) -> dict:
    return {
        "Gestor": f.gestor,
        "Carpeta ENV": f.env.name,
        "Factura": f.numero,
        "Estado": estado,
        "Problema": "\n".join(problemas),
        "Qué hacer": hacer,
        "Carpeta": str(f.carpeta),
    }


def tipo_de(problema: str) -> str:
    for clave, _ in QUE_HACER:
        if clave in problema:
            return clave
    return "otro"


def escribir_excel(filas: list[dict], ruta: Path, raiz: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    libro = Workbook()
    res = libro.active
    res.title = "RESUMEN"
    res.append(["Facturas COOSALUD que el robot no envía hasta que se corrijan"])
    res["A1"].font = Font(bold=True, size=13)
    res.append([f"Revisado el {dt.datetime.now():%d-%m-%Y %H:%M}, en {raiz}"])
    res.append(
        ["Sale de lista_revisar_coosalud.py, con la misma revisión del robot de radicación."]
    )
    res.append(["Al corregir, se vuelve a correr y quedan solo las que faltan."])
    res.append([])
    res.append(["Gestor", "Facturas"])
    por_gestor: dict[str, int] = {}
    for x in filas:
        por_gestor[x["Gestor"]] = por_gestor.get(x["Gestor"], 0) + 1
    for g, n in sorted(por_gestor.items()):
        res.append([g, n])
    res.append(["TOTAL", len(filas)])
    res.append([])
    res.append(["Tipo de problema (una factura puede tener varios)", "Facturas"])
    por_tipo: dict[str, set] = {}
    for x in filas:
        for p in x["Problema"].split("\n"):
            por_tipo.setdefault(tipo_de(p), set()).add(x["Factura"])
    for t, facs in sorted(por_tipo.items(), key=lambda kv: -len(kv[1])):
        res.append([t, len(facs)])
    res.column_dimensions["A"].width = 60
    res.column_dimensions["B"].width = 12
    for fila in res.iter_rows():
        if fila[0].value in ("Gestor", "Tipo de problema (una factura puede tener varios)"):
            for c in fila:
                c.font = Font(bold=True)

    gestores = sorted({x["Gestor"] for x in filas})
    for nombre, lista in [("TODAS", filas)] + [
        (g, [x for x in filas if x["Gestor"] == g]) for g in gestores
    ]:
        hoja = libro.create_sheet(str(nombre)[:31] or "SIN GESTOR")
        hoja.append(COLUMNAS)
        for x in lista:
            hoja.append([x[c] for c in COLUMNAS])
            celda = hoja.cell(row=hoja.max_row, column=len(COLUMNAS))
            celda.hyperlink = x["Carpeta"]
            celda.font = Font(color="0563C1", underline="single")
        for i, ancho in enumerate(ANCHOS, 1):
            hoja.column_dimensions[hoja.cell(row=1, column=i).column_letter].width = ancho
        for c in hoja[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E78")
        for fila in hoja.iter_rows(min_row=2):
            for c in fila:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        hoja.freeze_panes = "A2"
        hoja.auto_filter.ref = hoja.dimensions
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro.save(ruta)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("carpeta", nargs="?", default=rc.CARPETA_DEF)
    ap.add_argument("--salida", default=rc.SALIDA_DEF)
    ap.add_argument("--no-abrir", action="store_true", help="no abre el Excel al terminar")
    args = ap.parse_args(argv)
    raiz = Path(args.carpeta.strip().strip('"'))
    salida = Path(args.salida)
    if args.salida == rc.SALIDA_DEF and not Path(rc.SALIDA_DEF).parent.exists():
        salida = Path.home() / "Documents" / Path(rc.SALIDA_DEF).name
    if not raiz.exists():
        rc.log(f"[ERROR] No encuentro la carpeta: {raiz}")
        return 1
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        rc.log("[ERROR] Falta openpyxl: abra una vez RADICAR_COOSALUD.cmd, que lo instala.")
        return 1
    filas = filas_revisar(raiz, salida)
    ruta = salida / f"REVISAR_COOSALUD_{dt.datetime.now():%d%m%Y_%H%M}.xlsx"
    escribir_excel(filas, ruta, raiz)
    rc.log("")
    rc.log(f"  [OK] {len(filas)} facturas para corregir: {ruta}")
    if not args.no_abrir and hasattr(os, "startfile"):
        try:
            os.startfile(str(ruta))  # noqa: S606 - abre el Excel en el PC del auditor
        except OSError as e:
            rc.log(f"  [!] El Excel no se abrio solo ({e}): abralo desde la ruta de arriba.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
