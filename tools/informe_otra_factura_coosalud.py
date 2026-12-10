"""Informe de las facturas COOSALUD con archivos de OTRA factura (Word con el membrete de SINAC).

Lo pidio Yesid el 10-12-2026, con el robot de radicacion v5 corriendo en 4 ventanas:
«sacame un informe de las que estan mal que dentro de sus archivos tienen otra factura».

Mira TODAS las carpetas de factura (HUSnnn) de COOSALUD, tambien las que ya se
radicaron: hasta el v4 el robot no miraba los archivos por dentro.

1. DENTRO DEL XML, EL RIPS O EL CUV: el numero de factura que traen escrito por
   dentro. Es la misma revision que hace el robot antes de mandar
   (revisar_contenido, sin los PDF).
2. NOMBRE DEL PDF: los PDF con el numero de otra factura en el nombre. A esos se
   les lee el texto, para decir si por dentro son de la factura de su carpeta
   (solo el nombre esta mal) o de la otra (es un soporte de otra factura).
3. DENTRO DEL PDF: los PDF que, segun el registro del robot, hablan de otra
   factura. El robot los lee justo antes de mandar cada factura; aqui se vuelven
   a leer, para no listar los que el equipo ya corrigio.

Con --pdfs tambien lee el texto de TODOS los PDF de las facturas que ya se
mandaron al portal (las demas las lee el robot antes de mandarlas). Tarda: son
miles de PDF en el servidor.

Solo lee: no cambia, no mueve y no borra nada en \\\\prime ni en el registro.
Deja en la carpeta de salida del robot:
- OTRA_FACTURA_COOSALUD_<ddmmaaaa_hhmm>.csv (se abre en Excel), con todo el detalle;
- INFORME_OTRA_FACTURA_COOSALUD_<ddmmaaaa_hhmm>.docx, el informe en Word con el
  membrete de SINAC. Lo arma la habilidad oficios-sinac del repositorio (en el PC,
  C:\\motor-glosas\\repo). Si no la encuentra, deja solo el CSV y lo dice.

Se corre con la sesion normal, sin administrador, desde la carpeta del robot
(tiene que estar al lado de radicar_coosalud_portal.py):
    py -3 informe_otra_factura_coosalud.py [carpeta] [--salida CARPETA] [--pdfs] [--no-abrir]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import radicar_coosalud_portal as rc  # noqa: E402

DENTRO = "DENTRO DEL XML, EL RIPS O EL CUV"
NOMBRE = "EN EL NOMBRE DEL PDF"
PDF = "DENTRO DEL PDF"
DONDES = (DENTRO, NOMBRE, PDF)
ETIQUETA = {
    DENTRO: "Dentro del XML, el RIPS o el CUV",
    NOMBRE: "En el nombre del PDF",
    PDF: "Dentro del PDF",
}

#: La habilidad oficios-sinac en el PC de cartera (G-09: la copia del motor) y en el repositorio.
OFICIOS = (
    Path(r"C:\motor-glosas\repo\.claude\skills\oficios-sinac\scripts\armar_oficio.py"),
    Path(__file__).resolve().parents[1]
    / ".claude"
    / "skills"
    / "oficios-sinac"
    / "scripts"
    / "armar_oficio.py",
)

#: Lo que dice revisar_contenido() del robot cuando un archivo trae otra factura.
RE_OTRA = re.compile(
    r"^(?:el (?:XML|PDF) )?(?P<archivo>.+?) (?:trae por dentro la factura (?P<dentro>[^,\s]+),"
    r" no la|habla de la factura (?P<habla>.+?) y no de la) "
)
#: Lo que dice armar_factura() del robot de un PDF con el numero de otra factura en el nombre.
RE_NOMBRE = re.compile(r"^(?P<archivo>.+): " + re.escape(rc.MOTIVOS["OTRA_FACTURA"]) + "$")

ENVIADAS = {
    rc.R_RADICADA,
    rc.R_YA_RADICADA,
    rc.R_RADICADA_SIN_ACUSE,
    rc.R_PENDIENTE,
    rc.R_EN_VALIDACION,
}
ESTADOS = {
    rc.R_RADICADA: "Radicada",
    rc.R_YA_RADICADA: "Radicada",
    rc.R_RADICADA_SIN_ACUSE: "Radicada (sin acuse)",
    rc.R_PENDIENTE: "Enviada (acuse pendiente)",
    rc.R_EN_VALIDACION: "Enviada (en validación)",
    rc.R_RECHAZADA: "Rechazada por el portal",
    rc.R_REVISAR: "No se envió (REVISAR)",
    rc.R_ENVIANDO: "Envío sin confirmar",
    rc.R_ERROR: "Error al enviar",
}
MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
CAMPOS = [
    "Gestor",
    "Carpeta ENV",
    "Factura",
    "Estado",
    "Radicado",
    "Ya se mandó al portal",
    "Dónde",
    "Archivo",
    "Otra factura",
    "Qué trae por dentro",
    "Qué hacer",
    "Carpeta",
]


@dataclass
class Hallazgo:
    f: rc.Factura
    estado: str
    radicado: str
    enviada: bool
    donde: str
    archivo: str
    otra: str
    trae: str
    hacer: str

    def fila(self) -> dict:
        return {
            "Gestor": self.f.gestor,
            "Carpeta ENV": self.f.env.name,
            "Factura": self.f.numero,
            "Estado": self.estado,
            "Radicado": self.radicado,
            "Ya se mandó al portal": "SI" if self.enviada else "NO",
            "Dónde": self.donde,
            "Archivo": self.archivo,
            "Otra factura": self.otra,
            "Qué trae por dentro": self.trae,
            "Qué hacer": self.hacer,
            "Carpeta": str(self.f.carpeta),
        }


# ---------------------------------------------------------------------------
# Leer
# ---------------------------------------------------------------------------


def estado_de(f: rc.Factura, ultimos: dict[str, dict]) -> tuple[str, str, bool]:
    """(estado en palabras, numero de radicado, ya se mando al portal) segun el registro."""
    fila = ultimos.get(f.numero, {})
    res = (fila.get("Resultado") or "").strip()
    rad = (fila.get("Numero_radicacion") or "").strip()
    if f.tiene_acuse():
        return "Radicada (tiene el acuse)", rad, True
    return ESTADOS.get(res, "Sin enviar"), rad, res in ENVIADAS


def numeros_en(texto: str) -> set[str]:
    return {"HUS" + m.group(1) for m in rc.RE_NUM_HUS.finditer(texto)}


def nombra(texto: str, fac: str) -> bool:
    """¿El texto nombra esa factura? Igual que el robot: HUSnnn o solo sus cifras."""
    n = rc.norm(fac)
    if n in numeros_en(texto):
        return True
    cifras = re.sub(r"^[A-Za-z]+0*", "", n)
    return bool(cifras) and bool(re.search(rf"(?<!\d)0*{cifras}(?!\d)", texto))


def que_es(archivo: str) -> str:
    low = archivo.lower()
    if low.endswith(".xml"):
        return "el XML"
    if low.startswith("cuv"):
        return "el CUV"
    if low.endswith(".json"):
        return "el RIPS (JSON)"
    return "el archivo"


def hacer_pdf(f: rc.Factura, otra: str) -> str:
    """Que hacer con un PDF que por dentro habla de otra factura y no de la suya.

    Tiene dos salidas, y el informe real del 10-12 (16:45) mostro que hacen falta las dos:
    el PDE de la HUS593881 habla de la HUS5993881, que parece el mismo numero mal escrito
    por dentro. Eso no se arregla con el nombre, y el robot no lo manda (CO-38)."""
    return (
        f"Abrirlo: si es de {otra}, cambiarlo por el de {f.numero}; si es de {f.numero}, lo"
        " decide el auditor (el robot no lo manda así)."
    )


def por_el_nombre(f: rc.Factura, archivo: str) -> tuple[str, str, str]:
    """(otra factura, que trae por dentro, que hacer) de un PDF con otro numero en el nombre.

    El «que hacer» no repite el nombre completo del archivo: en la tabla del Word un
    nombre largo no se puede partir, y con dos por renglon las columnas no caben."""
    m = rc.RE_TIPIFICADO.match(rc.nombre_portal(archivo))
    otra = rc.norm(m.group("fac")) if m else "?"
    corregir = f"cambiar {otra} por {f.numero}" if m else f"que diga {f.numero}"
    # Sin el numero por dentro, el PDF puede ser de cualquiera de las dos: en el informe
    # real del 10-12, el HAU de la HUS602989 se llama HUS602988, la factura de al lado.
    abrirlo = f"Abrirlo: si es de {f.numero}, corregir el nombre ({corregir})" + (
        f"; si es de {otra}, cambiarlo por el de {f.numero}." if m else "."
    )
    texto = rc.texto_pdf(f.carpeta / archivo)
    if not texto or not texto.strip():
        return otra, "No se pudo leer el texto (¿escaneado?)", abrirlo
    propia, ajena = nombra(texto, f.numero), otra != "?" and nombra(texto, otra)
    if propia and not ajena:
        return (
            otra,
            f"Es de {f.numero}: solo el nombre está mal",
            f"Corregir el nombre: {corregir}.",
        )
    if ajena and not propia:
        return otra, f"Es de {otra}", f"Sacarlo de la carpeta y poner el de {f.numero}."
    if propia and ajena:
        return otra, f"Nombra las dos ({f.numero} y {otra})", "Abrirlo y decidir de cuál es."
    otros = sorted(numeros_en(texto))[:3]
    if otros:
        return otra, "Habla de " + ", ".join(otros), f"Cambiarlo por el de {f.numero}."
    return otra, "No trae número de factura", abrirlo


def pdf_sigue_mal(f: rc.Factura, archivo: str) -> tuple[bool, str, str]:
    """Vuelve a leer un PDF que el robot encontro hablando de otra factura.

    (sigue mal, archivo como esta hoy, de que facturas habla). Si ya no esta en la
    carpeta o ya nombra su factura, el equipo ya lo corrigio y no sale."""
    ruta = f.carpeta / archivo
    if not ruta.exists():
        parecidos = [
            p
            for p in (f.carpeta.iterdir() if f.carpeta.is_dir() else [])
            if p.name.lower() == archivo.lower()
        ]
        if not parecidos:
            return False, archivo, ""
        ruta = parecidos[0]
    texto = rc.texto_pdf(ruta)
    if not texto or not texto.strip():
        return False, ruta.name, ""
    otros = sorted(numeros_en(texto) - {rc.norm(f.numero)})
    return (not nombra(texto, f.numero) and bool(otros)), ruta.name, ", ".join(otros[:3])


def hallazgos(raiz: Path, salida: Path, pdfs: bool = False) -> tuple[list[Hallazgo], int]:
    """Las facturas con archivos de otra factura, y cuantas carpetas de factura se miraron."""
    rc.olvidar_listados()
    descargas = rc.carpeta_descargas(raiz)
    ultimos = rc.leer_registros(salida)
    rc.log("  Buscando las carpetas de factura (HUSnnn)...")
    carpetas = rc.buscar_facturas(raiz)
    rc.log(f"  {len(carpetas)} carpetas. Miro por dentro el XML, el RIPS y el CUV de cada una...")
    salen: list[Hallazgo] = []
    vistos: set[tuple[str, str]] = set()
    por_numero: dict[str, list[rc.Factura]] = {}
    aviso = time.time()

    def sale(f, estado, rad, enviada, donde, archivo, otra, trae, hacer) -> None:
        clave = (str(f.carpeta), archivo.lower())
        if clave in vistos:
            return
        vistos.add(clave)
        if enviada:
            hacer = (
                "Ya se mandó al portal con este archivo: lo decide el auditor (el portal no deja"
                " retirar un envío). En la carpeta: " + hacer
            )
        salen.append(Hallazgo(f, estado, rad, enviada, donde, archivo, otra, trae, hacer))

    for i, c in enumerate(carpetas, 1):
        if time.time() - aviso > 10:
            rc.log(f"      ... {i} de {len(carpetas)} facturas; van {len(salen)} archivos con otra")
            aviso = time.time()
        f = rc.armar_factura(c, False)
        f.descargas = descargas
        por_numero.setdefault(rc.norm(f.numero), []).append(f)
        estado, rad, enviada = estado_de(f, ultimos)
        for r in f.revisar:
            m = RE_NOMBRE.match(r)
            if m:
                otra, trae, hacer = por_el_nombre(f, m.group("archivo"))
                sale(f, estado, rad, enviada, NOMBRE, m.group("archivo"), otra, trae, hacer)
        problemas, _ = rc.revisar_contenido(f, pdfs=pdfs and enviada)
        for p in problemas:
            m = RE_OTRA.match(p)
            if not m:
                continue
            archivo = m.group("archivo")
            if m.group("dentro"):
                otra = rc.norm(m.group("dentro"))
                trae = f"Por dentro es la factura {otra}"
                hacer = f"Poner {que_es(archivo)} de {f.numero} (el que está es de {otra})."
                sale(f, estado, rad, enviada, DENTRO, archivo, otra, trae, hacer)
            else:
                otra = m.group("habla")
                hacer = hacer_pdf(f, otra)
                sale(f, estado, rad, enviada, PDF, archivo, otra, f"Habla de {otra}", hacer)

    # Los PDF que el robot encontro al mandar: se vuelven a leer hoy.
    for fac, fila in ultimos.items():
        det = fila.get("Detalle") or ""
        if fila.get("Resultado") != rc.R_REVISAR or not det.startswith("NO se envio"):
            continue
        for p in det[len("NO se envio") :].lstrip(": ").split("; "):
            m = RE_OTRA.match(p.strip())
            if not m or not m.group("habla"):
                continue  # el XML, el RIPS y el CUV ya se miraron arriba, en la carpeta de hoy
            for f in por_numero.get(rc.norm(fac), []):
                mal, archivo, otra = pdf_sigue_mal(f, m.group("archivo"))
                if not mal:
                    continue
                estado, rad, enviada = estado_de(f, ultimos)
                sale(
                    f,
                    estado,
                    rad,
                    enviada,
                    PDF,
                    archivo,
                    otra,
                    f"Habla de {otra}",
                    hacer_pdf(f, otra),
                )

    salen.sort(
        key=lambda h: (h.f.gestor, rc.clave_natural(h.f.env.name), h.f.numero, h.archivo.lower())
    )
    return salen, len(carpetas)


# ---------------------------------------------------------------------------
# Escribir
# ---------------------------------------------------------------------------


def escribir_csv(salen: list[Hallazgo], ruta: Path) -> None:
    with open(ruta, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS, delimiter=";")
        w.writeheader()
        w.writerows(h.fila() for h in salen)


def _celda(texto: str) -> str:
    return " ".join(str(texto).replace("|", "/").split())


def _radicado_corto(rad: str) -> str:
    return rad.split("_")[0] if rad else ""


def contenido_informe(
    salen: list[Hallazgo], total: int, raiz: Path, cuando: dt.datetime, csv_nombre: str, pdfs: bool
) -> str:
    """El texto del informe, en el formato de la habilidad oficios-sinac."""
    fecha = f"{cuando.day} de {MESES[cuando.month - 1]} de {cuando.year}"
    facturas = {(str(h.f.carpeta)) for h in salen}
    enviadas = {str(h.f.carpeta) for h in salen if h.enviada}
    partes = [
        f"Bucaramanga, {fecha}",
        "# INFORME DE FACTURAS COOSALUD CON ARCHIVOS DE OTRA FACTURA",
        "**Para:** [Destinatario]\n**Asunto:** Radicación COOSALUD: carpetas de factura con"
        " archivos de otra factura",
        "Cordial saludo.",
        f"El {fecha}, a las {cuando:%H:%M}, se revisaron las {f'{total:,}'.replace(',', '.')}"
        " carpetas de factura de COOSALUD que hay en el servidor, también las que ya se"
        f" radicaron en el portal. La carpeta revisada es {raiz}.",
        "Se buscó el número de otra factura en tres partes:",
        "- **Dentro del XML, el RIPS y el CUV:** el número de factura que traen escrito por"
        " dentro.\n- **En el nombre de los PDF:** el número de factura del nombre. A esos PDF"
        " se les leyó el texto, para saber si por dentro son de la factura de su carpeta o de"
        " la otra.\n- **Dentro de los PDF:** lo que encontró el robot de radicación al mandar"
        " cada factura, vuelto a leer hoy"
        + (
            ". Además se leyeron todos los PDF de las facturas que ya se mandaron." if pdfs else "."
        ),
        "## Resultado",
    ]
    if not salen:
        partes.append("No se encontró ninguna factura con archivos de otra factura.")
    else:
        partes.append(
            f"Se encontraron **{len(facturas)} facturas** con **{len(salen)} archivos** de otra"
            " factura:"
        )
        tabla = [
            "| Dónde está | Sin mandar al portal | Ya mandadas al portal | Total |",
            "|---|---|---|---|",
        ]
        for donde in DONDES:
            n_no = sum(1 for h in salen if h.donde == donde and not h.enviada)
            n_si = sum(1 for h in salen if h.donde == donde and h.enviada)
            tabla.append(f"| {ETIQUETA[donde]} | {n_no} | {n_si} | {n_no + n_si} |")
        n_si = sum(1 for h in salen if h.enviada)
        tabla.append(
            f"| **Total de archivos** | **{len(salen) - n_si}** | **{n_si}** | **{len(salen)}** |"
        )
        partes.append("\n".join(tabla))
        if enviadas:
            partes.append(
                f"**Ojo:** {len(enviadas)} de estas facturas ya se mandaron al portal con el"
                " archivo de otra factura. Según la guía del portal, un envío no se puede"
                " retirar: qué se hace con ellas lo decide el auditor. En la tabla dicen «Ya"
                " se mandó»."
            )
        partes.append(
            "Las que no se han mandado no salen mientras tengan el archivo de otra factura: el"
            " robot no las manda. Cuando el equipo las corrija, el robot las manda en su"
            " siguiente corrida."
        )
        for gestor in sorted({h.f.gestor for h in salen}):
            suyas = [h for h in salen if h.f.gestor == gestor]
            n = len({str(h.f.carpeta) for h in suyas})
            partes.append(f"## {gestor or 'Sin gestor'}: {n} factura{'s' if n != 1 else ''}")
            # Cuatro columnas: con cinco, el nombre del archivo (que no se puede partir)
            # dejaba sin espacio a las demas y salian «Estad o» y «HUS595 401».
            filas = [
                "| Factura y carpeta | Estado | Archivo y lo que trae | Qué hacer |",
                "|---|---|---|---|",
            ]
            for h in suyas:
                estado = h.estado + (f" {_radicado_corto(h.radicado)}" if h.radicado else "")
                if h.enviada:
                    estado = "Ya se mandó: " + estado
                hacer = h.hacer.split("En la carpeta: ")[-1]
                filas.append(
                    "| "
                    + " | ".join(
                        _celda(x)
                        for x in (
                            f"{h.f.numero} ({h.f.env.name})",
                            estado,
                            f"{h.archivo}: {h.trae}",
                            hacer,
                        )
                    )
                    + " |"
                )
            partes.append("\n".join(filas))
    partes.append("## Lo que no se revisó")
    no_visto = []
    if not pdfs:
        no_visto.append(
            "- Los PDF de las facturas que ya se mandaron al portal no se leyeron por dentro,"
            " salvo los que tienen otro número en el nombre o los que el robot ya había"
            " señalado. Leerlos todos tarda (son miles en el servidor); se puede pedir aparte."
        )
    no_visto.append(
        "- Los PDF de las facturas que faltan por mandar: el robot los lee justo antes de"
        " mandar cada una, y no manda las que hablan de otra factura."
    )
    no_visto.append("- Un PDF escaneado no tiene texto: de esos solo se miró el nombre.")
    partes.append("\n".join(no_visto))
    partes.append(
        f"El detalle completo, con la ruta de cada carpeta, está en el archivo {csv_nombre}, en"
        " la carpeta de salida del robot de radicación. Este informe lo armó el programa"
        " informe_otra_factura_coosalud.py; se puede volver a sacar en cualquier momento, y"
        " sale solo lo que falte por corregir."
    )
    partes.append(
        "Atentamente,\n\n<espacio>\n<espacio>\n\n[Nombre de quien firma]\n[Cargo]\nSINAC SC SAS"
    )
    return "\n\n".join(partes) + "\n"


def armar_word(contenido: str, destino: Path, script: Path | None = None) -> str:
    """Arma el Word con oficios-sinac. Devuelve "" si salio, o por que no."""
    script = script or next((p for p in OFICIOS if p.exists()), None)
    if script is None:
        return "no encontre la habilidad oficios-sinac (armar_oficio.py)"
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "contenido.md"
        md.write_text(contenido, encoding="utf-8")
        r = subprocess.run(
            [sys.executable, str(script), str(md), str(destino)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    if r.returncode != 0 or not destino.exists():
        return (r.stderr or r.stdout or f"armar_oficio.py salio con {r.returncode}").strip()[-400:]
    return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("carpeta", nargs="?", default=rc.CARPETA_DEF)
    ap.add_argument("--salida", default=rc.SALIDA_DEF)
    ap.add_argument(
        "--pdfs", action="store_true", help="lee tambien todos los PDF de las ya mandadas (tarda)"
    )
    ap.add_argument("--no-abrir", action="store_true", help="no abre el informe al terminar")
    ap.add_argument("--oficios", default="", help="ruta de armar_oficio.py (oficios-sinac)")
    args = ap.parse_args(argv)
    raiz = Path(args.carpeta.strip().strip('"'))
    salida = Path(args.salida)
    if not raiz.exists():
        rc.log(f"[ERROR] No encuentro la carpeta: {raiz}")
        return 1
    salida.mkdir(parents=True, exist_ok=True)
    cuando = dt.datetime.now()
    rc.log("  INFORME: facturas COOSALUD con archivos de otra factura (solo lee, no cambia nada)")
    salen, total = hallazgos(raiz, salida, pdfs=args.pdfs)
    sello = f"{cuando:%d%m%Y_%H%M}"
    ruta_csv = salida / f"OTRA_FACTURA_COOSALUD_{sello}.csv"
    escribir_csv(salen, ruta_csv)
    rc.log("")
    rc.log(f"  [OK] Carpetas de factura revisadas: {total}")
    rc.log(
        f"  Con archivos de otra factura: {len({str(h.f.carpeta) for h in salen})} facturas,"
        f" {len(salen)} archivos"
    )
    for donde in DONDES:
        n = sum(1 for h in salen if h.donde == donde)
        n_si = sum(1 for h in salen if h.donde == donde and h.enviada)
        rc.log(f"    - {ETIQUETA[donde]:34} {n:4}  (ya mandadas al portal: {n_si})")
    rc.log(f"  Detalle (Excel): {ruta_csv}")
    ruta_doc = salida / f"INFORME_OTRA_FACTURA_COOSALUD_{sello}.docx"
    contenido = contenido_informe(salen, total, raiz, cuando, ruta_csv.name, args.pdfs)
    error = armar_word(contenido, ruta_doc, Path(args.oficios) if args.oficios else None)
    abrir = ruta_csv
    if error:
        rc.log(f"  [!] No arme el Word ({error}). Mande el CSV al chat y se lo armo alla.")
    else:
        rc.log(f"  Informe (Word con el membrete de SINAC): {ruta_doc}")
        abrir = ruta_doc
    if not args.no_abrir and hasattr(os, "startfile"):
        try:
            os.startfile(str(abrir))  # noqa: S606 - abre el informe en el PC del auditor
        except OSError as e:
            rc.log(f"  [!] No se abrio solo ({e}): abralo desde la ruta de arriba.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
