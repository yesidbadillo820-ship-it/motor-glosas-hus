"""Informe en Excel de TODOS los errores del robot de radicacion COOSALUD, desde el inicio.

Lo pidio Yesid el 14-12-2026: «sacame el informe de todos los errores que se tuvieron desde
un inicio todo esos errores de tipificacion, todo desde que empezamos con eso». Va en Excel
(CO-40: «no en word saca el informe de todos estos errores en excel»).

Solo lee los archivos que deja el robot (tools/radicar_coosalud_portal.py) en su carpeta de
salida, o en el ZIP que se arma con ellos:
  - REGISTRO_RADICACION*.csv: cada paso de cada factura (REVISAR, ERROR, RADICADA, ...);
  - CORRECCIONES_EN_PRIME*.csv: los nombres que el robot corrigio o quito en \\\\prime;
  - DESHACER_CORRECCIONES_*.csv: las correcciones que se deshicieron (si hay);
  - el MIS_FACTURAS_*.xlsx mas nuevo: el estado en el portal y las devueltas;
  - el ORGANIZAR_ACUSES_*.csv y el MOVER_ACUSES_*.csv mas nuevos (si hay): los acuses.
No abre el portal ni mira las carpetas de \\\\prime, y no cambia nada: lo que el equipo
corrigio despues del ultimo registro del robot no se ve aqui.

Hojas: RESUMEN (grupo y tipo de error, por gestora, resueltas y sin resolver), ERRORES (un
renglon por error de cada factura, con «Qué hacer» y su fuente), TIPIFICACIÓN (cada nombre
que el robot corrigio), DEVUELTAS y SIN RADICAR AL CORTE.

Se corre con la sesion normal, sin administrador:
    cd C:\\motor-glosas\\repo
    py -3 tools\\informe_errores_coosalud.py
Sin nada mas, lee la carpeta de salida del robot y deja ahi mismo
INFORME_ERRORES_COOSALUD_<ddmmaaaa>.xlsx. Se le puede dar otra carpeta (por ejemplo, la del
ZIP descomprimido) y otro nombre: py -3 tools\\informe_errores_coosalud.py CARPETA EXCEL.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parent))

import radicar_coosalud_portal as rc  # noqa: E402

NIT = rc.NIT
G_TIPIF = "1. Tipificación (nombre del archivo)"
G_FALTA = "2. Falta un archivo (XML, RIPS o CUV)"
G_OTRA = "3. Archivo de otra factura (por dentro)"
G_DANADO = "4. Archivo dañado o RIPS rechazado"
G_AVISO = "5. Soporte que pide el portal (aviso)"
G_NOTA = "6. Carpeta con nota en el nombre"
G_PORTAL = "7. Portal o robot (no es de la carpeta)"
G_ACUSE = "8. Acuse"
G_DEVUELTA = "9. Devuelta por COOSALUD"
G_OTRO = "10. Otro mensaje del robot"
GRUPOS = [
    G_TIPIF,
    G_FALTA,
    G_OTRA,
    G_DANADO,
    G_AVISO,
    G_NOTA,
    G_PORTAL,
    G_ACUSE,
    G_DEVUELTA,
    G_OTRO,
]

ROBOT = "El robot, solo"
EQUIPO = "El equipo (quedó en REVISAR)"
PORTAL_Q = "Lo vuelve a intentar el robot"
AUDITOR = "Auditoría (respuesta a COOSALUD)"
ORDEN_GESTORAS = {"KARIN": 0, "LILIANA": 1, "SOFIA": 2}

# Los prefijos de PDF que el portal recibe (guia del portal, paso 2).
TIPOS_PDF = {
    "FEV",
    "HEV",
    "EPI",
    "PDX",
    "DQX",
    "RAN",
    "CRC",
    "OPF",
    "HAU",
    "HAM",
    "PDE",
    "TAP",
}
# Los codigos de devolucion que trae «Mis facturas» (los dos que han salido hasta el 14-12).
CODIGOS_DEVOLUCION = {
    "DE1601": "Paciente no afiliado a COOSALUD en la fecha de atención",
    "DE5601": "Presentada fuera del plazo",
}

ARCH = r"(?P<arch>[^:;()]+?\.(?:pdf|xml|json|txt|zip|jpg|png|docx?))"
RE_AVISO = re.compile(
    r"No encontramos el soporte (?P<cod>[A-Z]{3}) · (?P<nombre>[^,]+), exigido para (?P<para>[^.]+)\."
)
RE_FOTO = re.compile(r"\s*\(foto: [^)]*\)")

# (expresion, grupo, tipo, quien lo corrige). El primer patron que encaja decide. Los textos
# son los que escribe el robot en la columna Detalle del registro (v1 a v8).
REGLAS: list[tuple[re.Pattern[str], str, str, str]] = [
    (
        re.compile(r"el PDF " + ARCH + r" habla de la factura (?P<otra>.+?) y no de la", re.I),
        G_OTRA,
        "PDF que nombra otra factura",
        EQUIPO,
    ),
    (
        re.compile(r"el XML " + ARCH + r" trae por dentro la factura (?P<otra>\S+), no la", re.I),
        G_OTRA,
        "XML de otra factura",
        EQUIPO,
    ),
    (
        re.compile(r"el XML \(o el RIPS\) de la carpeta es de otra factura", re.I),
        G_OTRA,
        "XML o RIPS de otra factura",
        EQUIPO,
    ),
    (
        re.compile(r"el portal leyo en el paquete la factura", re.I),
        G_OTRA,
        "El portal leyó otra factura en el paquete",
        EQUIPO,
    ),
    (
        re.compile(ARCH + r" trae por dentro la factura (?P<otra>\S+), no la", re.I),
        G_OTRA,
        "RIPS o CUV de otra factura",
        EQUIPO,
    ),
    (
        re.compile(r"el RIPS " + ARCH + r" es del NIT (?P<otra>\S+), no del", re.I),
        G_OTRA,
        "RIPS de otro NIT",
        EQUIPO,
    ),
    # v9 (15-12-2026): la sede de la factura sale del codPrestador de su RIPS.
    (
        re.compile(r"el RIPS " + ARCH + r" trae servicios de \d+ sedes", re.I),
        G_OTRO,
        "RIPS con servicios de dos sedes (el portal pide una)",
        EQUIPO,
    ),
    (
        re.compile(r"el RIPS " + ARCH + r" es de la sede (?P<otra>\d+), y el portal solo", re.I),
        G_OTRO,
        "RIPS de una sede que el portal no ofrece",
        EQUIPO,
    ),
    (
        re.compile(ARCH + r" dice que el Ministerio no valido el RIPS", re.I),
        G_DANADO,
        "CUV rechazado por el Ministerio (ResultState false)",
        EQUIPO,
    ),
    (re.compile(ARCH + r" no es un PDF", re.I), G_DANADO, "PDF dañado o vacío", EQUIPO),
    (
        re.compile(ARCH + r" no se puede leer como JSON", re.I),
        G_DANADO,
        "JSON dañado o vacío",
        EQUIPO,
    ),
    (
        re.compile(r"no pude leer " + ARCH + r" \(", re.I),
        G_DANADO,
        "Archivo que no se pudo leer",
        EQUIPO,
    ),
    (re.compile(r"falta el XML \((?P<arch>[^)]+)\)", re.I), G_FALTA, "Falta el XML", EQUIPO),
    (
        re.compile(r"falta el JSON de RIPS \((?P<arch>[^)]+)\)", re.I),
        G_FALTA,
        "Falta el RIPS (JSON)",
        EQUIPO,
    ),
    (re.compile(r"falta el CUV \((?P<arch>[^)]+)\)", re.I), G_FALTA, "Falta el CUV", EQUIPO),
    (
        re.compile(ARCH + r": el CUV se sube en JSON, no en PDF", re.I),
        G_FALTA,
        "CUV en PDF y falta el CUV en JSON",
        EQUIPO,
    ),
    (
        re.compile(ARCH + r": solo lleva el numero y la factura no tiene FEV", re.I),
        G_TIPIF,
        "PDF con solo el número y la factura sin FEV",
        EQUIPO,
    ),
    (re.compile(ARCH + r": PDF sin tipificar", re.I), G_TIPIF, "PDF sin tipificar", EQUIPO),
    (
        re.compile(ARCH + r": el nombre es de otra factura", re.I),
        G_TIPIF,
        "El nombre del archivo es de otra factura",
        EQUIPO,
    ),
    (
        re.compile(ARCH + r": el NIT del nombre no es", re.I),
        G_TIPIF,
        "NIT equivocado en el nombre",
        EQUIPO,
    ),
    (
        re.compile(ARCH + r": prefijo que no esta en la lista", re.I),
        G_TIPIF,
        "Prefijo que no está en la lista del portal",
        EQUIPO,
    ),
    (
        re.compile(ARCH + r": tipo de archivo que el portal no recibe", re.I),
        G_TIPIF,
        "Tipo de archivo que el portal no recibe",
        EQUIPO,
    ),
    (
        re.compile(
            r"(?P<arch>\S+) y (?P<otra>\S+): son dos archivos distintos para el mismo", re.I
        ),
        G_TIPIF,
        "Dos archivos distintos para el mismo soporte",
        EQUIPO,
    ),
    (
        re.compile(r"no tiene ningun PDF de soporte tipificado", re.I),
        G_TIPIF,
        "Ningún PDF de soporte tipificado",
        EQUIPO,
    ),
    (
        re.compile(r"la carpeta dice que no se manda", re.I),
        G_NOTA,
        "La carpeta dice que no se manda",
        EQUIPO,
    ),
    (
        re.compile(r"la carpeta tiene la nota", re.I),
        G_NOTA,
        "Nota en la carpeta (va solo si Yesid la autoriza)",
        EQUIPO,
    ),
    (
        re.compile(r"la carpeta (ya no esta|cambio mientras corria)", re.I),
        G_PORTAL,
        "La carpeta cambió mientras corría el robot",
        PORTAL_Q,
    ),
    (
        re.compile(
            r"el portal no la vio lista|el portal dice \S+ factura|archivos sin asociar"
            r"|facturas pendientes",
            re.I,
        ),
        G_PORTAL,
        "El portal no vio completo el paquete",
        PORTAL_Q,
    ),
    (
        re.compile(r"boton Enviar paquete", re.I),
        G_PORTAL,
        "Botón «Enviar paquete» que no apareció o no se habilitó",
        PORTAL_Q,
    ),
    (
        re.compile(r"ENVIO DUDOSO", re.I),
        G_PORTAL,
        "Envío dudoso (el portal no mostró el resumen)",
        PORTAL_Q,
    ),
    (
        re.compile(r"no veo la sede", re.I),
        G_PORTAL,
        "La sede no apareció en «Cargar paquete»",
        PORTAL_Q,
    ),
    (
        re.compile(r"la sede escogida era la", re.I),
        G_PORTAL,
        "Otra sede escogida al momento de enviar (no se envió)",
        PORTAL_Q,
    ),
    (
        re.compile(
            r"se habia enviado pero el portal no la muestra|el portal no muestra la factura", re.I
        ),
        G_PORTAL,
        "El portal no muestra la factura",
        PORTAL_Q,
    ),
    (
        re.compile(r"no pude abrir el detalle", re.I),
        G_ACUSE,
        "Radicada, pero no se pudo abrir el detalle para bajar el acuse",
        PORTAL_Q,
    ),
    (
        re.compile(r"ya habia un acuse con ese nombre", re.I),
        G_ACUSE,
        "Ya había un acuse con ese nombre (no se pisó)",
        ROBOT,
    ),
]
# Pedazos del detalle que no son un error (notas del robot o partes de otro mensaje).
NO_ES_ERROR = re.compile(
    r"^(la auditor[ií]a lo revisar[aá]|texto de la pagina|\(foto:|el acuse se baja despues"
    r"|no se piso|HUELLAS IGUALES|no pude leer el texto de .* \(escaneado\?\)|se sube como "
    r"|https?://|quitado del servidor|corregido en el servidor|se sube con "
    r"|el (XML|RIPS|CUV) tenia otro nombre|no se sube |la mando alguien a mano"
    r"|\S+: CAMBIO \(|\S+: NO (ESTA|LLEGO)|\S+: no pude leer su huella)",
    re.I,
)
RADICADAS = ("RADICADA", "YA ESTABA RADICADA", "RADICADA SIN ACUSE")

Evento = dict[str, Any]


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def fecha(texto: str | None, formato: str = "%d-%m-%Y %H:%M:%S") -> dt.datetime | None:
    """La fecha de un renglon; None si no trae una que se entienda."""
    try:
        return dt.datetime.strptime((texto or "").strip(), formato)
    except ValueError:
        return None


def env_corto(carpeta_env: str | None) -> str:
    return re.split(r"[\\/]+", (carpeta_env or "").rstrip("\\/"))[-1]


def gestor_de(carpeta_env: str | None) -> str:
    """La carpeta que sigue a COOSALUD: KARIN, LILIANA, SOFIA o FACTURAS DEVUELTAS."""
    partes = re.split(r"[\\/]+", carpeta_env or "")
    altas = [p.upper() for p in partes]
    if "COOSALUD" in altas:
        i = len(altas) - 1 - altas[::-1].index("COOSALUD")
        if i + 1 < len(partes):
            return partes[i + 1].upper()
    return ""


def clave_env(e: str) -> int:
    m = re.search(r"\d+", e or "")
    return int(m.group()) if m else 0


def pedazos(det: str) -> list[str]:
    """Los mensajes que el robot junta con «; » en la columna Detalle."""
    det = (det or "").strip()
    if det.startswith("NO se envio:"):
        det = det[len("NO se envio:") :].strip()
    return [p.strip() for p in det.split("; ") if p.strip()]


def fecha_de(mis: Path) -> str:
    """La fecha y la hora del Excel de Mis facturas, por su nombre (MIS_FACTURAS_ddmmaaaa_hhmmss)."""
    m = re.search(r"(\d{2})(\d{2})(\d{4})_(\d{2})(\d{2})", mis.name)
    return f"{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}" if m else mis.name


def orden_de_mis(mis: Path) -> str:
    """Para ordenar los MIS_FACTURAS por la fecha de su nombre (aaaammdd_hhmmss)."""
    m = re.search(r"(\d{2})(\d{2})(\d{4})_(\d{6})", mis.name)
    return f"{m[3]}{m[2]}{m[1]}_{m[4]}" if m else mis.name


def tipo_correccion(motivo: str) -> str:
    """El tipo de error de una correccion, por el motivo que escribe el robot."""
    m = motivo.lower()
    partes = []
    if "copia sin tipificar de la fev" in m:
        partes.append("Copia sin tipificar de la FEV (solo el número)")
    if "extension en minuscula" in m:
        partes.append("Extensión .PDF en mayúscula")
    if "por dentro es el xml" in m:
        partes.append("XML con otro nombre")
    if "por dentro es el cuv" in m or "por dentro es el rips" in m:
        partes.append("RIPS o CUV con otro nombre")
    if "nit " in m:
        partes.append("NIT mal escrito en el nombre")
    if "separadores" in m:
        partes.append("Espacios, puntos o guiones de más en el nombre")
    if "prefijo" in m:
        partes.append("Prefijo con las letras en otro orden")
    if "se tipifica fev" in m:
        partes.append("Factura sin tipificar (se tipificó FEV)")
    if "cuv en pdf" in m:
        partes.append("CUV en PDF (el portal lo recibe en JSON)")
    if "repetido" in m:
        partes.append("Archivo repetido")
    return " + ".join(partes) or f"Otra corrección: {motivo}"


def resueltas_y_no(xs: list[Evento]) -> tuple[int, int]:
    """(facturas con todo resuelto, facturas con algo sin resolver)."""
    todas = {x["Factura"] for x in xs}
    pendientes = {x["Factura"] for x in xs if not x["¿Se resolvió?"].startswith("Sí")}
    return len(todas - pendientes), len(pendientes)


def que_hacer(x: Evento) -> str:
    """Lo que hay que hacer con un error que no se ha resuelto (lo mismo del Excel del 11-12)."""
    f, t, g = x["Factura"], x["Tipo de error"], x["Grupo"]
    m = re.match(r"El portal pide el soporte (\w+)", t)
    if m:
        return (
            f"Poner {m.group(1)}_{NIT}_{f}.pdf en la carpeta de la factura. Si esa atención no"
            " tiene ese soporte, avisar a Yesid: él decide si se manda con el aviso."
        )
    fijos = {
        "Falta el XML": f"Poner el XML de la DIAN de esta factura como {f}.xml.",
        "Falta el RIPS (JSON)": f"Poner el RIPS de esta factura como {f}.json.",
        "Falta el CUV": f"Validar el RIPS en el Ministerio y poner el CUV como CUV_{f}.json.",
        "CUV en PDF y falta el CUV en JSON": f"Poner el CUV en JSON como CUV_{f}.json"
        " (el portal no lo recibe en PDF).",
        "CUV rechazado por el Ministerio (ResultState false)": "Corregir el RIPS con lo que dice"
        f" el CUV, validarlo otra vez y poner el CUV nuevo (el que dice ResultState true) como"
        f" CUV_{f}.json.",
        "PDF sin tipificar": f"Renombrarlo con su tipo: PREFIJO_{NIT}_{f}.pdf.",
        "El nombre del archivo es de otra factura": f"Abrirlo: si es de la {f}, renombrarlo con"
        f" {f}; si es de la otra factura, pasarlo a la carpeta de esa factura y poner el de esta.",
        "NIT equivocado en el nombre": f"Renombrarlo con el NIT {NIT} (sin dígito de verificación).",
        "Prefijo que no está en la lista del portal": "Renombrarlo con el prefijo correcto:"
        f" PREFIJO_{NIT}_{f}.pdf.",
        "Dos archivos distintos para el mismo soporte": "Dejar solo el bueno.",
        "Ningún PDF de soporte tipificado": f"Tipificar los soportes: PREFIJO_{NIT}_{f}.pdf.",
        "PDF con solo el número y la factura sin FEV": "Si es la factura, renombrarla"
        f" FEV_{NIT}_{f}.pdf.",
        "Lo radicado no es igual a lo que está en la carpeta (huellas SHA-256)": "Ver qué archivo"
        " se cambió después de radicar: lo radicado es lo que dice el acuse.",
    }
    if t in fijos:
        return fijos[t]
    if g == G_OTRA:
        return (
            f"Abrirlo y ver de qué factura es. Si es de otra, cambiarlo por el de la {f} con el"
            " mismo nombre. Si sí sirve para esta factura, avisar a Yesid: él decide si se manda así."
        )
    if g == G_NOTA:
        return "Si la factura sí va, quitar la nota del nombre de la carpeta, o que Yesid autorice esa nota."
    if g == G_PORTAL:
        return "Nada en la carpeta: el robot la vuelve a intentar en la próxima vuelta."
    if g == G_DEVUELTA:
        return "La auditoría decide la respuesta a COOSALUD, antes del plazo."
    if g == G_ACUSE:
        return "Revisar el acuse de esta factura."
    return "Leer el detalle y avisar a Claude si no se entiende."


class Informe:
    """Junta los errores de los archivos del robot, uno por factura, tipo y archivo."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self.registros = sorted(carpeta.glob("REGISTRO_RADICACION*.csv"))
        self.filas: list[dict[str, Any]] = []
        self.ult: dict[str, dict[str, Any]] = {}
        self.primera_rad: dict[str, dt.datetime] = {}
        self.info: dict[str, tuple[str, str]] = {}
        self.portal: dict[str, dict[str, Any]] = {}
        self.mis: Path | None = None
        self.eventos: dict[tuple, Evento] = {}
        self.tipif: list[Evento] = []
        self.devueltas: list[Evento] = []
        self.desconocidos: collections.Counter[str] = collections.Counter()

    # ---- lectura ----
    def leer(self) -> None:
        for ruta in self.registros:
            for i, r in enumerate(leer_csv(ruta)):
                r["_t"] = fecha(r.get("Fecha_hora"))
                r["_archivo"], r["_renglon"] = ruta.name, i + 2
                r["Factura"] = (r.get("Factura") or "").strip().upper()
                if r["_t"] and r["Factura"]:
                    self.filas.append(r)
        self.filas.sort(key=lambda r: (r["_t"], r["_archivo"], r["_renglon"]))
        for r in self.filas:
            f = r["Factura"]
            self.ult[f] = r
            if r["Resultado"] in RADICADAS and f not in self.primera_rad:
                self.primera_rad[f] = r["_t"]
            if r.get("Carpeta_ENV"):
                self.info[f] = (r.get("Gestor") or gestor_de(r["Carpeta_ENV"]), r["Carpeta_ENV"])
        mises = sorted(self.carpeta.glob("MIS_FACTURAS_*.xlsx"), key=orden_de_mis)
        if mises:
            self.mis = mises[-1]
            libro = load_workbook(self.mis, read_only=True, data_only=True)
            filas = libro[libro.sheetnames[0]].iter_rows(values_only=True)
            cab = [str(c) for c in next(filas)]
            for v in filas:
                d = dict(zip(cab, v))
                if d.get("Factura"):
                    self.portal[str(d["Factura"]).strip().upper()] = d
            libro.close()
        self._registros()
        self._correcciones()
        self._devueltas()
        self._acuses()

    def anotar(
        self,
        fac: str,
        grupo: str,
        tipo: str,
        quien: str,
        detalle: str,
        archivo: str,
        cuando: dt.datetime | None,
        fuente: str,
        env: str | None = None,
        gestor: str | None = None,
    ) -> None:
        g, e = self.info.get(fac, ("", ""))
        if env:
            e = env
            g = gestor or gestor_de(env) or g
        por = archivo or ("" if grupo in (G_PORTAL, G_NOTA, G_ACUSE, G_DEVUELTA) else detalle)
        k = (fac, grupo, tipo, por.lower())
        x = self.eventos.get(k)
        if x is None:
            self.eventos[k] = x = {
                "Gestor": g,
                "Carpeta ENV": env_corto(e),
                "Factura": fac,
                "Grupo": grupo,
                "Tipo de error": tipo,
                "Detalle": detalle,
                "Archivo": archivo,
                "Primera vez": cuando,
                "Última vez": cuando,
                "Veces": 0,
                "Quién lo corrigió": quien,
                "Fuente": set(),
                "Carpeta del ENV": e,
            }
        x["Veces"] += 1
        if cuando and (x["Primera vez"] is None or cuando < x["Primera vez"]):
            x["Primera vez"] = cuando
        if cuando and (x["Última vez"] is None or cuando > x["Última vez"]):
            x["Última vez"], x["Detalle"] = cuando, detalle
        x["Fuente"].add(fuente)

    def _registros(self) -> None:
        for r in self.filas:
            f, res, det, t = r["Factura"], r["Resultado"], r.get("Detalle") or "", r["_t"]
            fuente = f"{r['_archivo']} renglón {r['_renglon']}"
            if res == "RECHAZADA - NO RADICADA":
                self.anotar(
                    f,
                    G_PORTAL,
                    "Rechazada por el portal",
                    PORTAL_Q,
                    RE_FOTO.sub("", det)[:400],
                    "",
                    t,
                    fuente,
                )
                continue
            if res.startswith("HUELLAS") or "HUELLAS DISTINTAS" in det:
                m = re.search(r"HUELLAS DISTINTAS: (.*)", det)
                if m:
                    cambios = [
                        p.split(":")[0]
                        for p in pedazos(m.group(1))
                        if ": CAMBIO" in p or ": NO " in p
                    ]
                    self.anotar(
                        f,
                        G_ACUSE,
                        "Lo radicado no es igual a lo que está en la carpeta (huellas SHA-256)",
                        EQUIPO,
                        RE_FOTO.sub("", m.group(1))[:500],
                        ", ".join(cambios),
                        t,
                        fuente,
                    )
            if "Avisos de soportes" in det:
                for a in RE_AVISO.finditer(det):
                    cod = a.group("cod")
                    self.anotar(
                        f,
                        G_AVISO,
                        f"El portal pide el soporte {cod}",
                        EQUIPO,
                        f"{cod} · {a.group('nombre').strip()} (lo exige para"
                        f" {a.group('para').strip()})",
                        f"{cod}_{NIT}_{f}.pdf",
                        t,
                        fuente,
                    )
                continue
            enviada = res.startswith(
                ("ENVIANDO", "RADICADA", "ENVIADA", "YA ESTABA", "EN VALIDACION", "SIMULACRO")
            )
            if res in ("REVISAR - NO SE ENVIO", "ERROR", "RADICADA SIN ACUSE") or not enviada:
                self._mensajes(f, res, det, t, fuente)
            # Notas de los renglones que si se mandaron: lo que el robot arreglo al subir.
            for p in pedazos(det):
                m = re.match(
                    r"se sube con la extension en minuscula \(en la carpeta no se cambia nada\): (.*)",
                    p,
                )
                if m:
                    for a in [x.strip() for x in m.group(1).split(",") if x.strip()]:
                        self.anotar(
                            f,
                            G_TIPIF,
                            "Extensión .PDF en mayúscula",
                            ROBOT + " (al subir; en la carpeta no se cambió)",
                            f"{a}: se subió como .pdf",
                            a,
                            t,
                            fuente,
                        )
                m = re.match(r"se sube con el nombre corregido: (.+?) -> (.+?) \((.+)\)$", p)
                if m:
                    self.anotar(
                        f,
                        G_TIPIF,
                        tipo_correccion(m.group(3)),
                        ROBOT + " (al subir; en la carpeta no se cambió)",
                        f"{m.group(1)} -> {m.group(2)} ({m.group(3)})",
                        m.group(1),
                        t,
                        fuente,
                    )

    def _mensajes(self, f: str, res: str, det: str, t: dt.datetime, fuente: str) -> None:
        for p in pedazos(det):
            if NO_ES_ERROR.search(p):
                continue
            for rx, grupo, tipo, quien in REGLAS:
                m = rx.search(p)
                if m:
                    arch = (m.groupdict().get("arch") or "").strip()
                    pdf = arch[:3].upper()
                    if tipo == "PDF que nombra otra factura" and pdf in TIPOS_PDF:
                        tipo = f"{pdf} que nombra otra factura"
                    self.anotar(f, grupo, tipo, quien, RE_FOTO.sub("", p)[:400], arch, t, fuente)
                    break
            else:
                if res == "ERROR":
                    self.anotar(
                        f,
                        G_PORTAL,
                        "Error del robot o del portal (se intenta otra vez)",
                        PORTAL_Q,
                        RE_FOTO.sub("", p)[:400],
                        "",
                        t,
                        fuente,
                    )
                elif res != "ENVIANDO":
                    self.desconocidos[re.sub(r"\d+", "N", p)[:120]] += 1
                    self.anotar(
                        f,
                        G_OTRO,
                        "Otro mensaje del robot",
                        EQUIPO,
                        RE_FOTO.sub("", p)[:400],
                        "",
                        t,
                        fuente,
                    )

    def _correcciones(self) -> None:
        deshechas = set()
        for ruta in sorted(self.carpeta.glob("DESHACER_CORRECCIONES_*.csv")):
            for d in leer_csv(ruta):
                deshechas.add((d.get("Antes") or d.get("Despues") or "").lower())
        for ruta in sorted(self.carpeta.glob("CORRECCIONES_EN_PRIME*.csv")):
            if "_DESHECHO_" in ruta.name:
                continue
            for i, c in enumerate(leer_csv(ruta)):
                f = (c.get("Factura") or "").strip().upper()
                t = fecha(c.get("Fecha_hora"))
                antes, despues = c.get("Antes") or "", c.get("Despues") or ""
                a_nom = re.split(r"[\\/]", antes)[-1]
                d_nom = re.split(r"[\\/]", despues)[-1] if despues else ""
                motivo = c.get("Motivo") or ""
                tipo = tipo_correccion(motivo)
                quitado = c.get("Accion") == "QUITADO"
                if quitado:
                    hizo = "Lo quitó del servidor (guardado en QUITADOS_DE_PRIME)"
                else:
                    hizo = "Le cambió el nombre en el servidor"
                deshecha = antes.lower() in deshechas or despues.lower() in deshechas
                fuente = f"{ruta.name} renglón {i + 2}"
                self.tipif.append(
                    {
                        "Fecha": t,
                        "Gestor": c.get("Gestor") or gestor_de(c.get("Carpeta_ENV")),
                        "Carpeta ENV": env_corto(c.get("Carpeta_ENV")),
                        "Factura": f,
                        "Tipo de error": tipo,
                        "Qué hizo el robot": hizo + (" — DESHECHO después" if deshecha else ""),
                        "Archivo antes": a_nom,
                        "Archivo después": "(quitado; guardado en QUITADOS_DE_PRIME)"
                        if quitado
                        else d_nom,
                        "Motivo (lo dice el robot)": motivo,
                        "Carpeta del ENV": c.get("Carpeta_ENV") or "",
                        "Fuente": fuente,
                    }
                )
                if quitado or not d_nom:
                    det = f"{a_nom}: {hizo[0].lower()}{hizo[1:]}"
                else:
                    det = f"{a_nom} -> {d_nom}"
                self.anotar(
                    f,
                    G_TIPIF,
                    tipo,
                    ROBOT + " (en \\\\prime)",
                    det,
                    a_nom,
                    t,
                    fuente,
                    env=c.get("Carpeta_ENV"),
                    gestor=c.get("Gestor"),
                )

    def _devueltas(self) -> None:
        for f, d in self.portal.items():
            if "devuelta" not in str(d.get("Estado", "")).lower():
                continue
            codigos = list(dict.fromkeys(str(d.get("Código de devolución") or "").split()))
            motivos = list(dict.fromkeys(str(d.get("Motivo") or "").splitlines()))
            cuando = fecha(str(d.get("Fecha de devolución") or ""), "%d/%m/%Y %H:%M")
            for cod in codigos or ["[sin código]"]:
                nombre = CODIGOS_DEVOLUCION.get(cod, "[código sin nombre en la lista]")
                self.anotar(
                    f,
                    G_DEVUELTA,
                    f"{cod} · {nombre}",
                    AUDITOR,
                    " | ".join(motivos)[:500],
                    "",
                    cuando,
                    self.mis.name if self.mis else "",
                )
            g, e = self.info.get(f, ("", ""))
            self.devueltas.append(
                {
                    "Gestor": g,
                    "Carpeta ENV": env_corto(e),
                    "Factura": f,
                    "Valor": d.get("Valor"),
                    "Número de radicación": d.get("Número de radicación"),
                    "Fecha de radicación": d.get("Fecha de radicación"),
                    "Código de devolución": ", ".join(codigos),
                    "Motivo (lo dice el portal)": "\n".join(motivos),
                    "Fecha de devolución": d.get("Fecha de devolución"),
                    "Plazo para responder": d.get("Plazo para responder"),
                    "Carpeta del ENV": e,
                }
            )

    def _acuses(self) -> None:
        for patron in ("ORGANIZAR_ACUSES_*.csv", "MOVER_ACUSES_[0-9]*.csv"):
            ultimas = sorted(self.carpeta.glob(patron))
            if not ultimas:
                continue
            ruta = ultimas[-1]
            for i, a in enumerate(leer_csv(ruta)):
                res = a.get("Resultado") or a.get("Accion") or ""
                f = (a.get("Factura") or "").strip().upper()
                if not f:
                    continue
                fuente = f"{ruta.name} renglón {i + 2}"
                malos = ("REVISAR", "SE QUEDA", "SIN CARPETA", "NO SE PUDO", "COPIADO AL ENV, PERO")
                if res.startswith(malos) or res.startswith("YA ESTABA IGUAL EN EL ENV, PERO"):
                    corto = res.replace("REVISAR - ", "").replace("SE QUEDA - ", "").lower()
                    self.anotar(
                        f,
                        G_ACUSE,
                        "Acuse que no se pudo dejar en su ENV: " + corto,
                        EQUIPO,
                        a.get("Detalle") or "",
                        f"Acuse_{f}.pdf",
                        None,
                        fuente,
                    )
                if (a.get("Huellas") or "") == "HUELLAS DISTINTAS":
                    self.anotar(
                        f,
                        G_ACUSE,
                        "Lo radicado no es igual a lo que está en la carpeta (huellas SHA-256)",
                        EQUIPO,
                        a.get("Detalle") or "",
                        f"Acuse_{f}.pdf",
                        None,
                        fuente,
                    )

    # ---- lo que se entrega ----
    def estado(self, f: str) -> str:
        d = self.portal.get(f)
        r = self.ult.get(f)
        if d is not None:
            txt = f"En el portal: {d.get('Estado')}"
            if d.get("Número de radicación"):
                txt += f" ({d.get('Número de radicación')}, {d.get('Fecha de radicación')})"
            return txt
        if r is None:
            return "No está en los registros del robot"
        return f"Robot: {r['Resultado']} ({r['_t']:%d-%m-%Y %H:%M})"

    def resuelto(self, x: Evento) -> str:
        f = x["Factura"]
        r = self.ult.get(f)
        rad = self.primera_rad.get(f)
        en_portal = f in self.portal
        devuelta = en_portal and "devuelta" in str(self.portal[f].get("Estado", "")).lower()
        if x["Grupo"] == G_DEVUELTA:
            plazo = self.portal.get(f, {}).get("Plazo para responder") or "[sin plazo en el portal]"
            return f"Pendiente: responder a COOSALUD (plazo {plazo})"
        if x["Quién lo corrigió"].startswith(ROBOT):
            return "Sí (lo arregló el robot)"
        if rad and x["Última vez"] and rad >= x["Última vez"]:
            return f"Sí: se corrigió y se radicó el {rad:%d-%m-%Y %H:%M}"
        if en_portal and not devuelta and x["Grupo"] != G_ACUSE:
            return "Sí: la factura ya está radicada en el portal"
        if r is not None and r["Resultado"].startswith("REVISAR"):
            return "No: sigue en REVISAR"
        if r is not None and r["Resultado"] in (
            "ERROR",
            "ENVIADA - ACUSE PENDIENTE",
            "RADICADA SIN ACUSE",
        ):
            return f"No todavía: {r['Resultado']}"
        if x["Grupo"] == G_ACUSE:
            return "Revisar el acuse"
        return "Sin dato"

    def lista(self) -> list[Evento]:
        salen = []
        for x in self.eventos.values():
            res = self.resuelto(x)
            x["¿Se resolvió?"] = res
            x["Estado de la factura al corte"] = self.estado(x["Factura"])
            x["Qué hacer"] = "" if res.startswith("Sí") else que_hacer(x)
            if isinstance(x["Fuente"], set):
                x["Fuente"] = "; ".join(sorted(x["Fuente"]))[:300]
            salen.append(x)
        salen.sort(
            key=lambda x: (
                GRUPOS.index(x["Grupo"]),
                x["Tipo de error"],
                ORDEN_GESTORAS.get(x["Gestor"], 9),
                clave_env(x["Carpeta ENV"]),
                x["Factura"],
            )
        )
        return salen

    def pendientes(self, lista: list[Evento]) -> list[Evento]:
        """Las facturas que al corte no estaban radicadas, con sus errores sin resolver."""
        por_factura: dict[str, list[Evento]] = collections.defaultdict(list)
        for x in lista:
            por_factura[x["Factura"]].append(x)
        salen = []
        for f, r in self.ult.items():
            en_portal = f in self.portal
            devuelta = en_portal and "devuelta" in str(self.portal[f].get("Estado", "")).lower()
            if r["Resultado"] in ("RADICADA", "YA ESTABA RADICADA", "ENVIANDO") and en_portal:
                continue
            if en_portal and not devuelta:
                continue
            if r["Resultado"] in ("RADICADA", "YA ESTABA RADICADA"):
                continue
            errs = [x for x in por_factura[f] if not x["¿Se resolvió?"].startswith("Sí")]
            g, e = self.info.get(f, ("", ""))
            texto = "\n".join(f"{x['Tipo de error']}: {x['Detalle']}" for x in errs[:8])
            if len(errs) > 8:
                texto += f"\n... y {len(errs) - 8} más"
            salen.append(
                {
                    "Gestor": g,
                    "Carpeta ENV": env_corto(e),
                    "Factura": f,
                    "Estado (robot)": r["Resultado"],
                    "Desde": r["_t"],
                    "Errores sin resolver": texto,
                    "Carpeta del ENV": e,
                }
            )
        salen.sort(
            key=lambda x: (
                ORDEN_GESTORAS.get(x["Gestor"], 9),
                clave_env(x["Carpeta ENV"]),
                x["Factura"],
            )
        )
        return salen


AZUL = PatternFill("solid", fgColor="1F4E78")
GRIS = PatternFill("solid", fgColor="D9E1F2")


def hoja_tabla(
    libro: Workbook,
    nombre: str,
    filas: list[Evento],
    columnas: list[str],
    anchos: list[int],
    enlaces: tuple[str, ...] = ("Carpeta del ENV",),
    dinero: tuple[str, ...] = (),
    fechas: tuple[str, ...] = (),
) -> None:
    h = libro.create_sheet(nombre[:31])
    h.append(columnas)
    for x in filas:
        h.append([x.get(c, "") for c in columnas])
        n = h.max_row
        for c in enlaces:
            if c in columnas and x.get(c):
                celda = h.cell(row=n, column=columnas.index(c) + 1)
                celda.hyperlink = x[c]
                celda.font = Font(color="0563C1", underline="single")
        for c in dinero:
            h.cell(row=n, column=columnas.index(c) + 1).number_format = '"$" #,##0'
        for c in fechas:
            h.cell(row=n, column=columnas.index(c) + 1).number_format = "dd-mm-yyyy hh:mm"
    for i, a in enumerate(anchos, 1):
        h.column_dimensions[h.cell(row=1, column=i).column_letter].width = a
    for c in h[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = AZUL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for fila in h.iter_rows(min_row=2):
        for c in fila:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    h.freeze_panes = "D2"
    h.auto_filter.ref = h.dimensions


def escribir(inf: Informe, salida: Path, nota: str = "") -> dict[str, int]:
    """Escribe el Excel y devuelve cuantos renglones lleva cada hoja."""
    lista = inf.lista()
    pendientes = inf.pendientes(lista)
    tipif = sorted(inf.tipif, key=lambda x: (x["Fecha"] or dt.datetime.min, x["Factura"]))
    devueltas = sorted(
        inf.devueltas,
        key=lambda x: (
            ORDEN_GESTORAS.get(x["Gestor"], 9),
            clave_env(x["Carpeta ENV"]),
            x["Factura"],
        ),
    )
    desde, hasta = inf.filas[0]["_t"], inf.filas[-1]["_t"]
    libro = Workbook()
    res = libro.active
    res.title = "RESUMEN"
    gestoras = sorted(
        {x["Gestor"] for x in lista if x["Gestor"]}, key=lambda g: ORDEN_GESTORAS.get(g, 9)
    )
    mis = inf.mis
    periodo = (
        f"Periodo de los registros del robot: del {desde:%d-%m-%Y %H:%M} al {hasta:%d-%m-%Y %H:%M}."
        f" {len(inf.filas):,} renglones de {len(inf.ult):,} facturas."
    ).replace(",", ".")
    fuentes = (
        "Fuentes: "
        + ", ".join(p.name for p in inf.registros)
        + "; CORRECCIONES_EN_PRIME*.csv"
        + (f"; {mis.name} (estado en el portal y devueltas)" if mis else "")
        + "."
    )
    corte = (
        f"Corte: el último renglón del registro del robot ({hasta:%d-%m-%Y %H:%M}"
        + (f") y el Excel de «Mis facturas» del {fecha_de(mis)}" if mis else ")")
        + ". Lo que se haya corregido o radicado después no se ve aquí."
    )
    filas_res = [
        [
            "Errores del robot de radicación COOSALUD (portal nuevo, ctamedicas.coosalud.com),"
            " desde el inicio"
        ],
        *([[nota]] if nota else []),
        [periodo],
        [fuentes],
        [
            "Cada renglón de la hoja ERRORES es un error de una factura (si se repitió en varias"
            " vueltas, cuenta en «Veces»). La hoja TIPIFICACIÓN trae, archivo por archivo, los"
            " nombres que el robot corrigió solo."
        ],
        [corte],
        [
            "«Veces»: cuántas veces lo anotó el robot (cada archivo corregido cuenta una vez; un"
            " REVISAR que se repitió en varias vueltas cuenta en cada vuelta). «Resueltas»:"
            " facturas sin ningún error pendiente de ese tipo."
        ],
        [],
    ]
    for f in filas_res:
        res.append(f)
    cab = res.max_row + 1
    res.append(
        [
            "Grupo",
            "Tipo de error",
            "Facturas",
            "Veces",
            *[f"Facturas {g}" for g in gestoras],
            "Quién lo corrige",
            "Resueltas",
            "Sin resolver",
        ]
    )

    def renglon(primera: str, segunda: str, xs: list[Evento], quien: str) -> list[Any]:
        return [
            primera,
            segunda,
            len({x["Factura"] for x in xs}),
            sum(x["Veces"] for x in xs),
            *[len({x["Factura"] for x in xs if x["Gestor"] == g}) for g in gestoras],
            quien,
            *resueltas_y_no(xs),
        ]

    for grupo in GRUPOS:
        xs = [x for x in lista if x["Grupo"] == grupo]
        if not xs:
            continue
        por_tipo: dict[str, list[Evento]] = collections.defaultdict(list)
        for x in xs:
            por_tipo[x["Tipo de error"]].append(x)
        tipos = sorted(por_tipo, key=lambda t: -len({x["Factura"] for x in por_tipo[t]}))
        res.append(renglon(grupo, "TOTAL DEL GRUPO", xs, ""))
        for c in res[res.max_row]:
            c.font = Font(bold=True)
            c.fill = GRIS
        for t in tipos:
            ys = por_tipo[t]
            quien = ", ".join(sorted({y["Quién lo corrigió"] for y in ys}))
            res.append(renglon("", t, ys, quien))
    res.append([])
    res.append(renglon("TOTAL", "", lista, ""))
    for c in res[res.max_row]:
        c.font = Font(bold=True)
    res.append(
        [
            "Una factura puede tener errores de varios tipos: por eso el total de facturas es"
            " menor que la suma de los grupos."
        ]
    )
    res.append([])
    res.append(["Errores por día (primera vez que se vieron)", "", "Errores", "Facturas"])
    for c in res[res.max_row]:
        c.font = Font(bold=True)
    por_dia: dict[dt.date, list[Evento]] = collections.defaultdict(list)
    for x in lista:
        if x["Primera vez"]:
            por_dia[x["Primera vez"].date()].append(x)
    for d in sorted(por_dia):
        res.append([f"{d:%d-%m-%Y}", "", len(por_dia[d]), len({x["Factura"] for x in por_dia[d]})])
    sin_fecha = [x for x in lista if not x["Primera vez"]]
    if sin_fecha:
        res.append(
            [
                "Sin fecha (listas de acuses)",
                "",
                len(sin_fecha),
                len({x["Factura"] for x in sin_fecha}),
            ]
        )
    res["A1"].font = Font(bold=True, size=13)
    if nota:
        res["A2"].font = Font(bold=True, color="C00000", size=12)
    res.column_dimensions["A"].width = 42
    res.column_dimensions["B"].width = 62
    for i in range(3, 3 + 2 + len(gestoras) + 3):
        res.column_dimensions[res.cell(row=1, column=i).column_letter].width = 13
    res.column_dimensions[res.cell(row=1, column=4 + len(gestoras) + 1).column_letter].width = 34
    for c in res[cab]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = AZUL
        c.alignment = Alignment(wrap_text=True, vertical="center")

    hoja_tabla(
        libro,
        "ERRORES",
        lista,
        [
            "Gestor",
            "Carpeta ENV",
            "Factura",
            "Grupo",
            "Tipo de error",
            "Detalle",
            "Archivo",
            "Primera vez",
            "Última vez",
            "Veces",
            "Quién lo corrigió",
            "¿Se resolvió?",
            "Qué hacer",
            "Estado de la factura al corte",
            "Fuente",
            "Carpeta del ENV",
        ],
        [10, 16, 12, 30, 38, 60, 34, 16, 16, 7, 26, 34, 50, 46, 40, 50],
        fechas=("Primera vez", "Última vez"),
    )
    hoja_tabla(
        libro,
        "TIPIFICACIÓN",
        tipif,
        [
            "Gestor",
            "Carpeta ENV",
            "Factura",
            "Fecha",
            "Tipo de error",
            "Qué hizo el robot",
            "Archivo antes",
            "Archivo después",
            "Motivo (lo dice el robot)",
            "Fuente",
            "Carpeta del ENV",
        ],
        [10, 16, 12, 16, 38, 34, 40, 40, 40, 36, 50],
        fechas=("Fecha",),
    )
    hoja_tabla(
        libro,
        "DEVUELTAS",
        devueltas,
        [
            "Gestor",
            "Carpeta ENV",
            "Factura",
            "Valor",
            "Número de radicación",
            "Fecha de radicación",
            "Código de devolución",
            "Motivo (lo dice el portal)",
            "Fecha de devolución",
            "Plazo para responder",
            "Carpeta del ENV",
        ],
        [10, 16, 12, 14, 30, 18, 14, 70, 18, 18, 50],
        dinero=("Valor",),
    )
    hoja_tabla(
        libro,
        "SIN RADICAR AL CORTE",
        pendientes,
        [
            "Gestor",
            "Carpeta ENV",
            "Factura",
            "Estado (robot)",
            "Desde",
            "Errores sin resolver",
            "Carpeta del ENV",
        ],
        [10, 16, 12, 26, 16, 90, 50],
        fechas=("Desde",),
    )
    salida.parent.mkdir(parents=True, exist_ok=True)
    libro.save(salida)
    return {
        "errores": len(lista),
        "tipificacion": len(tipif),
        "devueltas": len(devueltas),
        "sin_radicar": len(pendientes),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # la consola de Windows no tiene todas las letras
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "carpeta", nargs="?", default=rc.SALIDA_DEF, help="la carpeta de salida del robot"
    )
    ap.add_argument("excel", nargs="?", default="", help="el Excel que se arma")
    ap.add_argument("--nota", default="", help="un renglon en rojo debajo del titulo")
    args = ap.parse_args(argv)
    carpeta = Path(args.carpeta.strip().strip('"'))
    if not any(carpeta.glob("REGISTRO_RADICACION*.csv")):
        print(f"[ERROR] No hay REGISTRO_RADICACION*.csv en {carpeta}")
        return 1
    excel = (
        Path(args.excel)
        if args.excel
        else carpeta / (f"INFORME_ERRORES_COOSALUD_{dt.date.today():%d%m%Y}.xlsx")
    )
    inf = Informe(carpeta)
    inf.leer()
    if not inf.filas:
        print(f"[ERROR] Los registros de {carpeta} no traen renglones con fecha y factura.")
        return 1
    n = escribir(inf, excel, args.nota)
    print(f"[OK] {excel}")
    print(
        f"  Errores: {n['errores']} - Tipificacion: {n['tipificacion']}"
        f" - Devueltas: {n['devueltas']} - Sin radicar al corte: {n['sin_radicar']}"
    )
    for grupo, cuantos in collections.Counter(x["Grupo"] for x in inf.eventos.values()).items():
        print(f"    {grupo}: {cuantos}")
    if inf.desconocidos:
        print("  MENSAJES SIN CLASIFICAR (van al grupo 10; avisar a Claude):")
        for k, cuantos in inf.desconocidos.most_common(30):
            print(f"    {cuantos:>5} {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
