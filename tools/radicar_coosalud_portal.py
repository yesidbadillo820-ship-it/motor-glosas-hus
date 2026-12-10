#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
RADICAR COOSALUD - robot de radicacion en el portal nuevo de COOSALUD
=====================================================================

Portal: https://ctamedicas.coosalud.com (radicacion de facturas electronicas
de venta en salud). NO es el portal de glosas VCO (vco.ctamedicas.com).
Lo pidio Yesid el 10-12-2026: "un script que me ayude a radicar unos soportes
factura por factura y me saque el pdf de que si se envio". Los acuses se bajan
todos a COOSALUD\DESCARGAS DE ACUSE ("Y LUEGO LAS ORGANIZAMOS", 10-12-2026), y
la opcion ORGANIZAR ACUSES los copia a la carpeta de cada ENV, "ASI COMO EN EL
PANTALLAZASO".

Que hace, factura por factura
-----------------------------
1. Busca las carpetas de factura (HUSnnnnnn) dentro de la carpeta que se le
   da: un ENV, un gestor (KARIN, LILIANA, SOFIA, FACTURAS DEVUELTAS) o
   COOSALUD completo.
2. Arma el paquete de cada factura, igual que la prueba manual de Yesid:
     - el XML (HUSnnn.xml), el JSON de RIPS (HUSnnn.json) y el CUV
       (CUV_HUSnnn.json), de la carpeta de la factura o de la carpeta RIPS
       del ENV;
     - los PDF tipificados de la carpeta de la factura, con el nombre que
       pide el portal: PREFIJO_900006037_HUSnnn.pdf (FEV, CRC, PDE, PDX, HEV,
       EPI, DQX, RAN, TAP, TNA, FAT, FMO, OPF, LDP, HAU, HAO, HAM).
3. Revisa en "Mis facturas" que la factura no este ya radicada ni en
   validacion (asi no se radica dos veces lo que alguien subio a mano).
4. La carga en "Cargar paquete", comprueba que el portal la vea completa
   (facturas completas = 1, pendientes = 0, archivos sin asociar = 0) y
   oprime "Enviar paquete".
5. Espera el resultado y baja el acuse (Acuse_HUSnnn.pdf) a
   COOSALUD\DESCARGAS DE ACUSE.
6. Anota todo en REGISTRO_RADICACION*.csv, en la carpeta de salida.
7. Despues, ORGANIZAR ACUSES copia cada acuse a la carpeta de su ENV, al lado
   de IMG y RIPS (no borra ni pisa nada; deja la lista en ORGANIZAR_ACUSES_*.csv).

Cuando NO envia una factura (queda en el registro como REVISAR)
---------------------------------------------------------------
- Ya tiene su Acuse_HUSnnn.pdf en DESCARGAS DE ACUSE o en la carpeta del ENV
  (esa ni se anota).
- El portal ya la tiene radicada (entonces solo baja el acuse) o en
  validacion.
- Le falta el XML, el JSON de RIPS o el CUV.
- Tiene un PDF que no sigue la norma de nombres (por ejemplo
  "RESUMEN DE ATENCION.pdf"). El portal lo guardaria, pero "no cuenta como
  soporte exigido". Se renombra y se vuelve a correr el robot.
- Su carpeta tiene una nota en el nombre ("ENV-239690-VENCE 7-12-dev. la
  factura-sacar del envio", "ENV-239778-V"), o hay una carpeta con nombre entre
  la ENV y la de la factura. Las notas que dicen que no va (SACAR, NO ENVIAR,
  NO RADICAR, RETIRAR, ANULAR...) no se mandan nunca: para mandarla, el equipo
  le quita la nota al nombre. Las demas se mandan solo si usted dice que esa
  nota va: el robot lo pregunta una vez al arrancar la opcion 3 o 4 y lo deja
  en NOTAS_AUTORIZADAS.txt, en la carpeta de salida (10-12-2026: el robot
  radico facturas de la carpeta que decia "sacar del envio").
- Su carpeta cambio de nombre, se movio o perdio un archivo mientras corria el
  robot (se revisa justo antes de mandarla).
El PDF que solo lleva el numero (HUSnnn.pdf) no se sube cuando la factura ya
tiene su FEV_: es la copia sin tipificar que se esta quitando del servidor.

Seguridad
---------
- La clave no la maneja el robot: usted entra a mano en la ventana (correo,
  contrasena y el codigo de 6 numeros que llega al correo). El robot espera.
- Primero un PILOTO de 1 factura (G-31). Despues el robot pregunta si sigue.
- Si se corta, se vuelve a correr: lo que tiene acuse se salta, y lo enviado
  sin acuse se busca en el portal antes de volver a enviar nada.

Se corre con RADICAR_COOSALUD.cmd (sesion normal, sin administrador).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import os
import re
import shutil
import sys
import time
import traceback
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin

PORTAL = "https://ctamedicas.coosalud.com"
NIT = "900006037"
SEDE = "680010079201"
FACTURA_PRUEBA = "HUS587764"  # la prueba manual de Yesid del 10-12-2026
CARPETA_DEF = r"\\prime\RADICACION_2026\12. DICIEMBRE  2026 - SOPORTES RADICACION\COOSALUD"
SALIDA_DEF = r"D:\USUARIO CARTERA\Documents\RADICACION COOSALUD 10-12-2026"
# Los acuses se bajan todos a esta carpeta, dentro de COOSALUD, y despues se
# organizan en la carpeta de cada ENV (opcion ORGANIZAR ACUSES). Lo pidio Yesid
# el 10-12-2026: "podemos dejar las descargas en una carpeta ... COOSALUD\DESCARGAS
# DE ACUSE Y LUEGO LAS ORGANIZAMOS".
NOMBRE_DESCARGAS = "DESCARGAS DE ACUSE"
SALIR = 10  # codigo de salida de la opcion Salir: RADICAR_COOSALUD.cmd cierra la ventana

# Prefijos de la guia del portal (Paso 2, "Nombra los soportes").
PREFIJOS = (
    "HEV",
    "EPI",
    "PDX",
    "DQX",
    "RAN",
    "CRC",
    "TAP",
    "TNA",
    "FAT",
    "FMO",
    "OPF",
    "LDP",
    "HAU",
    "HAO",
    "HAM",
    "PDE",
    "FEV",
)
RE_CARPETA_FACTURA = re.compile(r"^HUS\d+$", re.I)
RE_TIPIFICADO = re.compile(
    r"^(?P<pre>[A-Za-z]{3})_(?P<nit>\d+)_(?P<fac>[A-Za-z]+\d+)"
    r"(?P<multi>_[A-Za-z]{1,3}_[0-9A-Za-z]+)?\.pdf$"
)
RE_RAD = re.compile(r"RAD-\d+_\d{8}_\d{6}")
RE_ENVIO = re.compile(r"\bENV-\d+\b")
IGNORAR_EXT = {".tmp", ".db", ".ini", ".lnk"}

# Estados del portal (guia, paso 7). El orden importa: lo mas largo primero.
ESTADOS = (
    ("RADICADA_PENDIENTE", re.compile(r"Radicada\s*\W\s*pendiente de auditor\w+a")),
    ("RADICADA_VALIDACION", re.compile(r"Radicada\s*\W\s*en validaci\w+n")),
    ("RADICADA_DEVUELTA", re.compile(r"Radicada\s*\W\s*devuelta")),
    ("RECHAZADA", re.compile(r"Rechazada\s*\W\s*no radicada")),
    ("PENDIENTE_COMPLETAR", re.compile(r"[Pp]endiente de completar")),
    ("EN_VALIDACION", re.compile(r"En validaci\w+n")),
)
NOMBRE_ESTADO = {
    "RADICADA_PENDIENTE": "Radicada - pendiente de auditoria",
    "RADICADA_VALIDACION": "Radicada - en validacion",
    "RADICADA_DEVUELTA": "Radicada - devuelta",
    "RECHAZADA": "Rechazada - no radicada",
    "PENDIENTE_COMPLETAR": "Pendiente de completar",
    "EN_VALIDACION": "En validacion",
}
# Tarjetas del resumen del envio: sirven cuando el envio es de 1 factura.
TARJETAS = (
    ("RECHAZADA", re.compile(r"(\d+)\s*No radicadas")),
    ("RADICADA_DEVUELTA", re.compile(r"(\d+)\s*Devueltas")),
    ("RADICADA_PENDIENTE", re.compile(r"(\d+)\s*Pendientes de auditor\w+a")),
    ("PENDIENTE_COMPLETAR", re.compile(r"(\d+)\s*Pendientes de completar")),
    ("EN_VALIDACION", re.compile(r"(\d+)\s*En validaci\w+n")),
)

# Resultados que se anotan en el registro.
R_RADICADA = "RADICADA"
R_RADICADA_SIN_ACUSE = "RADICADA SIN ACUSE"
R_YA_RADICADA = "YA ESTABA RADICADA"
R_PENDIENTE = "ENVIADA - ACUSE PENDIENTE"
R_EN_VALIDACION = "EN VALIDACION (YA ESTABA EN EL PORTAL)"
R_RECHAZADA = "RECHAZADA - NO RADICADA"
R_REVISAR = "REVISAR - NO SE ENVIO"
R_SIMULACRO = "SIMULACRO - LISTA PARA ENVIAR"
R_ENVIANDO = "ENVIANDO"
R_ERROR = "ERROR"
CON_ACUSE = {R_RADICADA, R_YA_RADICADA}
BUSCAR_ACUSE = {R_PENDIENTE, R_EN_VALIDACION, R_ENVIANDO, R_RADICADA_SIN_ACUSE}

CAMPOS = [
    "Fecha_hora",
    "Ventana",
    "Modo",
    "Gestor",
    "Carpeta_ENV",
    "Factura",
    "Resultado",
    "Estado_portal",
    "Numero_radicacion",
    "Envio_portal",
    "Archivos_subidos",
    "Acuse",
    "Detalle",
]


class CambioPortal(Exception):
    """El portal no se ve como se esperaba: se para esa factura y se toma foto."""


class PaqueteNoSalio(CambioPortal):
    """El portal dijo que no pudo preparar el paquete: no salio nada, se puede repetir."""


# El aviso rojo de Cargar paquete cuando el envio no alcanza a salir. El 10-12-2026
# salio "No se pudo preparar el paquete: un archivo elegido ya no se puede leer.
# Quitalo, vuelve a cargarlo y envia de nuevo." (HUS587651): las ventanas usaban la
# misma carpeta tmp y otra ventana habia borrado la copia .pdf ya escogida. El robot
# no leia el aviso y se quedaba 20 minutos esperando en Enviar paquete.
RE_NO_SALIO = re.compile(
    r"No se pudo (?:preparar|enviar|subir|cargar|crear) el paquete[^\n]*", re.I
)


def log(msg: str = "") -> None:
    print(msg, flush=True)


def ahora() -> str:
    return dt.datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def hoy() -> str:
    return dt.datetime.now().strftime("%d-%m-%Y")


def norm(numero: str) -> str:
    """HUS0000580254 -> HUS580254 (sin ceros a la izquierda, en mayuscula)."""
    m = re.match(r"^([A-Za-z]+)0*(\d+)$", numero.strip())
    return (m.group(1) + m.group(2)).upper() if m else numero.strip().upper()


def patron(fac: str) -> re.Pattern:
    return re.compile(r"(?<![0-9A-Za-z])" + re.escape(fac) + r"(?![0-9])", re.I)


def estado_de(texto: str) -> str | None:
    for clave, pat in ESTADOS:
        if pat.search(texto or ""):
            return clave
    return None


def rad_de(texto: str) -> str:
    m = RE_RAD.search(texto or "")
    return m.group(0) if m else ""


def compacto(texto: str, n: int = 300) -> str:
    t = re.sub(r"\s+", " ", texto or "").strip()
    return t[:n]


def clave_natural(texto: str):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", texto)]


# ---------------------------------------------------------------------------
# 1. Las carpetas: que facturas hay y que se sube de cada una
# ---------------------------------------------------------------------------

_LISTADOS: dict[str, list[tuple[str, str, bool]]] = {}


def listar(carpeta: Path) -> list[tuple[str, str, bool]]:
    """(nombre, ruta, es_archivo) de una carpeta, una sola vez por corrida."""
    k = str(carpeta)
    if k not in _LISTADOS:
        filas = []
        try:
            with os.scandir(carpeta) as it:
                for e in it:
                    try:
                        es_archivo = e.is_file()
                    except OSError:
                        es_archivo = False
                    filas.append((e.name, e.path, es_archivo))
        except OSError:
            filas = []
        filas.sort(key=lambda x: x[0].lower())
        _LISTADOS[k] = filas
    return _LISTADOS[k]


def olvidar_listados() -> None:
    _LISTADOS.clear()


def hay_archivo(carpeta: Path | None, nombre: str) -> bool:
    """Si la carpeta tiene ese archivo (sin mirar mayusculas), con un solo listado por carpeta."""
    if carpeta is None:
        return False
    n = nombre.lower()
    return any(es and nom.lower() == n for nom, _, es in listar(carpeta))


@dataclass
class Factura:
    numero: str
    carpeta: Path
    env: Path
    gestor: str
    subir: list = field(default_factory=list)
    revisar: list = field(default_factory=list)
    notas: list = field(default_factory=list)
    descargas: Path | None = None  # COOSALUD\DESCARGAS DE ACUSE
    nota: str = ""  # lo que el equipo escribio en el nombre de la carpeta (ver nota_de_carpeta)

    @property
    def nombre_acuse(self) -> str:
        return f"Acuse_{self.numero}.pdf"

    @property
    def acuse(self) -> Path:
        """Donde se baja el acuse: DESCARGAS DE ACUSE (Yesid, 10-12-2026)."""
        return (self.descargas or self.env) / self.nombre_acuse

    @property
    def acuse_env(self) -> Path:
        """Donde queda el acuse ya organizado: la carpeta del ENV, al lado de IMG y RIPS."""
        return self.env / self.nombre_acuse

    def tiene_acuse(self) -> bool:
        return hay_archivo(self.descargas, self.nombre_acuse) or hay_archivo(
            self.env, self.nombre_acuse
        )

    @property
    def lista(self) -> bool:
        return not self.revisar

    @property
    def donde(self) -> str:
        return f"{self.gestor}\\{self.env.name}"


def carpeta_env(carpeta: Path) -> Path:
    """La carpeta del ENV: ahi van IMG, RIPS y los acuses."""
    for anc in carpeta.parents:
        nombre = anc.name.upper()
        if not nombre or nombre == "COOSALUD":
            break
        if nombre.startswith("ENV"):
            return anc
    if carpeta.parent.name.upper() == "IMG":
        return carpeta.parent.parent
    return carpeta.parent


def carpeta_descargas(raiz: Path) -> Path:
    """COOSALUD\\DESCARGAS DE ACUSE, aunque se corra sobre un gestor o un ENV."""
    for anc in (raiz, *raiz.parents):
        if anc.name.upper() == "COOSALUD":
            return anc / NOMBRE_DESCARGAS
    if RE_CARPETA_FACTURA.match(raiz.name):
        return carpeta_env(raiz) / NOMBRE_DESCARGAS
    return raiz / NOMBRE_DESCARGAS


def gestor_de(carpeta: Path) -> str:
    partes = carpeta.parts
    for i, p in enumerate(partes):
        if p.upper() == "COOSALUD" and i + 1 < len(partes):
            return partes[i + 1]
    return carpeta_env(carpeta).parent.name


# ---------------------------------------------------------------------------
# Las notas que el equipo escribe en el nombre de las carpetas
# ---------------------------------------------------------------------------
# El 10-12-2026 el robot radico facturas de la carpeta
# KARIN\ENV-239690-VENCE 7-12-dev. la factura-sacar del envio: el nombre decia
# que habia que sacarlas del envio, y el robot no leia esas notas. Desde ese
# dia, la factura de una carpeta con nota no se manda hasta que Yesid diga que
# esa nota va (se pregunta una vez y queda en NOTAS_AUTORIZADAS.txt), y la que
# dice que no va (SACAR, NO ENVIAR, ANULAR...) no se manda nunca: si de verdad
# va, el equipo le quita la nota al nombre de la carpeta.

ARCHIVO_NOTAS = "NOTAS_AUTORIZADAS.txt"
RE_ENV_NUMERO = re.compile(r"^ENV[\s_.-]*\d+", re.I)
CARPETAS_DE_ORDEN = {"IMG"}  # carpetas de la estructura, que no son notas
RE_NO_VA = re.compile(
    r"\b(?:SACA|QUITA|RETIRA|ANULA)\w*"
    r"|\bNO[\s_-]+(?:SE[\s_-]+)?(?:ENVIA|RADICA|SUBE|SUBI|MANDA|CARGA|PASA|VA\b)\w*"
)


def _sin_tildes(texto: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in t if not unicodedata.combining(c))


def clave_nota(nota: str) -> str:
    """La nota para compararla: en mayuscula, sin tildes y sin espacios de mas."""
    return re.sub(r"\s+", " ", _sin_tildes(nota)).strip(" -_.").upper()


def nota_no_va(nota: str) -> bool:
    """Si la nota dice que la carpeta no se manda (SACAR, NO ENVIAR, RETIRAR, ANULAR...)."""
    return bool(RE_NO_VA.search(clave_nota(nota)))


def nota_de_carpeta(carpeta: Path, env: Path) -> str:
    """Lo que el equipo escribio en los nombres de las carpetas de una factura.

    Es lo que sigue al numero en el nombre de la carpeta ENV
    ("ENV-239690-VENCE 7-12-dev. la factura-sacar del envio" da
    "VENCE 7-12-dev. la factura-sacar del envio"; "ENV-239689-" no tiene nota),
    mas el nombre de cada carpeta que haya entre el gestor y la de la factura,
    menos IMG ("KARIN\\ENV-1\\NO ENVIAR\\HUS1" da "NO ENVIAR").
    """
    partes = carpeta.parts
    desde = None
    for i, p in enumerate(partes):
        if p.upper() == "COOSALUD":
            # Lo que va despues del gestor (o la ENV misma, si esta suelta en COOSALUD).
            suelta = i + 1 < len(partes) and RE_ENV_NUMERO.match(partes[i + 1])
            desde = i + 1 if suelta else i + 2
    if desde is None:
        if not env.name.upper().startswith("ENV"):
            return ""
        try:
            desde = len(partes) - len(carpeta.relative_to(env).parts) - 1
        except ValueError:
            return ""
    notas = []
    for p in partes[desde:-1]:
        nombre = p.strip()
        if nombre.upper() in CARPETAS_DE_ORDEN:
            continue
        m = RE_ENV_NUMERO.match(nombre)
        if m:
            nombre = nombre[m.end() :]
        nombre = nombre.strip(" -_.")
        if nombre:
            notas.append(nombre)
    return " / ".join(notas)


def retencion(nota: str) -> str:
    """Por que no se manda la factura de una carpeta con nota (va al registro y al Excel)."""
    if nota_no_va(nota):
        return (
            f'la carpeta dice que no se manda: "{nota}". Si de verdad va, el equipo le'
            " quita esa nota al nombre de la carpeta"
        )
    return (
        f'la carpeta tiene la nota "{nota}": se manda solo si usted dice que esa nota va'
        " (se pregunta al arrancar la opcion 3 o 4)"
    )


def leer_notas(salida: Path) -> dict[str, bool]:
    """Lo que Yesid ya contesto de cada nota, de NOTAS_AUTORIZADAS.txt: {nota: si va}.

    Vale el ultimo renglon de cada nota, asi que se puede corregir a mano."""
    decididas: dict[str, bool] = {}
    try:
        texto = (salida / ARCHIVO_NOTAS).read_text(encoding="utf-8-sig")
    except OSError:
        return decididas
    for linea in texto.splitlines():
        partes = linea.split("\t")
        if linea.lstrip().startswith("#") or len(partes) < 2:
            continue
        decision = clave_nota(partes[0])
        if decision in ("SI", "NO") and clave_nota(partes[1]):
            decididas[clave_nota(partes[1])] = decision == "SI"
    return decididas


def guardar_notas(salida: Path, respuestas: list[tuple[str, bool]], ventana: str) -> bool:
    ruta = salida / ARCHIVO_NOTAS
    nuevo = not ruta.exists()
    try:
        with open(ruta, "a", encoding="utf-8-sig", newline="\r\n") as fh:
            if nuevo:
                fh.write("# Notas en el nombre de las carpetas (robot de radicacion COOSALUD).\n")
                fh.write("# SI = las facturas de esas carpetas se mandan; NO = no se mandan.\n")
                fh.write("# Lo escribe el robot con lo que usted contesta. Vale el ultimo\n")
                fh.write("# renglon de cada nota, asi que se puede corregir a mano. Las que\n")
                fh.write("# dicen que no van (SACAR, NO ENVIAR, ANULAR...) no se mandan nunca.\n")
            for nota, si in respuestas:
                fh.write(f"{'SI' if si else 'NO'}\t{nota}\t{ahora()}\tventana {ventana}\n")
        return True
    except OSError as e:
        log(f"  [aviso] No pude guardar {ruta.name} ({e}); vale solo para esta ventana.")
        return False


def soltar_notas(facturas: list[Factura], decididas: dict[str, bool]) -> int:
    """Las facturas de las notas que usted dijo que van dejan de estar retenidas.

    La nota que dice que no va (SACAR, NO ENVIAR...) no se suelta nunca, aunque
    NOTAS_AUTORIZADAS.txt diga SI."""
    sueltas = 0
    for f in facturas:
        if f.nota and not nota_no_va(f.nota) and decididas.get(clave_nota(f.nota)):
            texto = retencion(f.nota)
            if texto in f.revisar:
                f.revisar.remove(texto)
                sueltas += 1
    return sueltas


def contar_notas(facturas: list[Factura], reg: Registro | None = None) -> dict[str, dict]:
    """Las notas de las carpetas: cuantas carpetas y facturas tiene cada una, y cuantas
    se mandarian si la nota va (sin otro problema y sin haberse mandado antes)."""
    grupos: dict[str, dict] = {}
    hechas = CON_ACUSE | BUSCAR_ACUSE | {R_RECHAZADA}
    for f in facturas:
        if not f.nota:
            continue
        g = grupos.setdefault(
            clave_nota(f.nota),
            {"nota": f.nota, "carpetas": set(), "facturas": 0, "por_mandar": 0, "ejemplo": ""},
        )
        g["carpetas"].add(str(f.env))
        g["facturas"] += 1
        g["ejemplo"] = g["ejemplo"] or f.donde
        solo_la_nota = [x for x in f.revisar if x != retencion(f.nota)] == []
        previo = reg.ultimos.get(f.numero, {}).get("Resultado", "") if reg else ""
        if solo_la_nota and previo not in hechas and not f.tiene_acuse():
            g["por_mandar"] += 1
    return grupos


def _renglon_nota(g: dict) -> str:
    n = len(g["carpetas"])
    return (
        f'"{g["nota"]}": {n} carpeta{"s" if n != 1 else ""}, {g["facturas"]} factura(s),'
        f" {g['por_mandar']} por mandar (por ejemplo {g['ejemplo']})"
    )


def mostrar_notas(facturas: list[Factura], decididas: dict[str, bool], reg=None) -> None:
    """Resumen de las carpetas con nota, sin preguntar nada (opciones 1, 2 y 5)."""
    grupos = contar_notas(facturas, reg)
    if not grupos:
        return
    log("")
    log("  Carpetas con una nota en el nombre:")
    for clave, g in sorted(grupos.items()):
        if nota_no_va(g["nota"]):
            estado = "NO VA NUNCA (la nota dice que no)"
        elif clave in decididas:
            estado = "VA (usted dijo que si)" if decididas[clave] else "NO VA (usted dijo que no)"
        else:
            estado = "NO VA hasta que usted diga (se pregunta en la opcion 3 o 4)"
        log(f"    - {_renglon_nota(g)}: {estado}")


def preguntar_notas(
    facturas: list[Factura], decididas: dict[str, bool], reg, salida: Path, args
) -> dict[str, bool]:
    """Pregunta una sola vez por las notas que nadie ha contestado, y lo guarda.

    Las que dicen que no van no se preguntan. Si no se puede preguntar (sin
    teclado, o con --si de las pruebas), no va ninguna nota nueva y no se anota
    nada, para que la proxima vez si se pregunte."""
    grupos = contar_notas(facturas, reg)
    no_van = [g for g in grupos.values() if nota_no_va(g["nota"])]
    nuevas = [
        (clave, g)
        for clave, g in sorted(grupos.items())
        if not nota_no_va(g["nota"]) and clave not in decididas
    ]
    ya = [
        (clave, g)
        for clave, g in sorted(grupos.items())
        if clave in decididas and not nota_no_va(g["nota"])
    ]
    if not grupos:
        return decididas
    log("")
    log("  CARPETAS CON UNA NOTA EN EL NOMBRE")
    if no_van:
        log("  Estas no se mandan nunca, porque la nota dice que no (si de verdad van, el")
        log("  equipo le quita la nota al nombre de la carpeta):")
        for g in no_van:
            log(f"    - {_renglon_nota(g)}")
    if ya:
        log(f"  Ya contestadas ({ARCHIVO_NOTAS}):")
        for clave, g in ya:
            log(f"    - {_renglon_nota(g)}: {'VA' if decididas[clave] else 'NO VA'}")
    if not nuevas:
        return decididas
    log("  Estas no se mandan si usted no dice que van:")
    for i, (_, g) in enumerate(nuevas, 1):
        log(f"    {i}. {_renglon_nota(g)}")
    if args.si:
        log("  (pregunta automatica de las pruebas: no va ninguna de estas)")
        return decididas
    elegidas: set[int] | None = None
    for _ in range(5):
        try:
            r = input(
                "  Escriba los numeros de las que SI van, separados por coma (por ejemplo 1,3),\n"
                "  T para todas, o solo Enter para que no vaya ninguna: "
            )
        except (EOFError, OSError):
            log("  (no pude preguntar: no va ninguna de estas)")
            return decididas
        r = r.strip().upper()
        if r in ("T", "TODAS", "TODOS"):
            elegidas = set(range(1, len(nuevas) + 1))
            break
        trozos = [x for x in re.split(r"[\s,;y]+", r.lower()) if x]
        if all(x.isdigit() and 1 <= int(x) <= len(nuevas) for x in trozos):
            elegidas = {int(x) for x in trozos}
            break
        log(f"  No entendi '{r}'. Escriba numeros de la lista (1 a {len(nuevas)}), T o Enter.")
    if elegidas is None:
        log("  No entendi la respuesta: no va ninguna de estas.")
        return decididas
    respuestas = [(g["nota"], i in elegidas) for i, (_, g) in enumerate(nuevas, 1)]
    nuevas_decididas = dict(decididas)
    for (clave, _), (_, si) in zip(nuevas, respuestas):
        nuevas_decididas[clave] = si
    van = [n for n, si in respuestas if si]
    no = [n for n, si in respuestas if not si]
    log(f"  Van: {', '.join(van) if van else 'ninguna'}.")
    log(f"  No van: {', '.join(no) if no else 'ninguna'}.")
    if guardar_notas(salida, respuestas, f"{args.parte}/{args.partes}"):
        log(
            f"  Quedo anotado en {salida / ARCHIVO_NOTAS}: las otras ventanas no vuelven a preguntar."
        )
    return nuevas_decididas


def carpeta_cambio(f: Factura) -> str:
    """ "" si la carpeta y sus archivos siguen como cuando se revisaron; si no, que cambio.

    Se mira justo antes de mandar: si el equipo le cambio el nombre a la carpeta
    (por ejemplo, para ponerle una nota), la movio o le quito un archivo mientras
    corria el robot, esa factura no se manda."""
    if not f.carpeta.is_dir():
        return (
            "la carpeta ya no esta: la movieron o le cambiaron el nombre mientras corria el"
            " robot. Vuelva a correrlo"
        )
    faltan = [p.name for p in f.subir if not p.is_file()]
    if faltan:
        return (
            "la carpeta cambio mientras corria el robot: ya no esta "
            + ", ".join(faltan)
            + ". Vuelva a correrlo"
        )
    return ""


def nombre_portal(nombre: str) -> str:
    """El nombre con que el archivo se sube al portal: la extension en minuscula.

    En el servidor hay soportes con la extension en mayuscula
    (CRC_900006037_HUS590704.PDF). En la primera corrida del 10-12-2026 muchas
    facturas salieron a REVISAR solo por eso. El portal pide
    PREFIJO_900006037_FACTURA.pdf, asi que se sube una copia con .pdf; en la
    carpeta del servidor no se cambia nada.
    """
    tronco, ext = os.path.splitext(nombre)
    return tronco + ext.lower()


def clasificar_pdf(nombre: str, fac: str) -> str:
    """TIPIFICADO, ACUSE, COPIA (solo el numero), u otro motivo para revisar."""
    if nombre.lower().startswith("acuse_"):
        return "ACUSE"
    tronco = nombre[:-4] if nombre.lower().endswith(".pdf") else nombre
    if re.match(r"^[A-Za-z]+0*\d+$", tronco) and norm(tronco) == norm(fac):
        return "COPIA"
    m = RE_TIPIFICADO.match(nombre_portal(nombre))
    if not m:
        return "SIN_TIPIFICAR"
    if norm(m.group("fac")) != norm(fac):
        return "OTRA_FACTURA"
    if m.group("nit") != NIT:
        return "NIT_DISTINTO"
    if m.group("pre").upper() not in PREFIJOS:
        return "PREFIJO_DESCONOCIDO"
    return "TIPIFICADO"


MOTIVOS = {
    "SIN_TIPIFICAR": "PDF sin tipificar (el portal pide PREFIJO_900006037_FACTURA.pdf)",
    "OTRA_FACTURA": "el nombre es de otra factura",
    "NIT_DISTINTO": "el NIT del nombre no es 900006037 (va sin digito de verificacion)",
    "PREFIJO_DESCONOCIDO": "prefijo que no esta en la lista del portal",
    "TIPO": "tipo de archivo que el portal no recibe (solo XML, JSON y PDF)",
}


def buscar_rips(fac: str, carpeta: Path, env: Path):
    """XML, JSON de RIPS y CUV de la factura: carpeta de la factura, RIPS del ENV, ENV."""
    lugares: list[Path] = []
    for lugar in (carpeta, env / "RIPS", env, env / "IMG"):
        if lugar not in lugares:
            lugares.append(lugar)
    xml = rips = cuv = None
    nf = norm(fac)
    for lugar in lugares:
        for nombre, ruta, es_archivo in listar(lugar):
            if not es_archivo:
                continue
            tronco, ext = os.path.splitext(nombre)
            ext = ext.lower()
            if ext == ".xml" and xml is None and norm(tronco) == nf:
                xml = Path(ruta)
            elif ext == ".json":
                sin_cuv = re.sub(r"(?i)cuv[\s_\-]*|[\s_\-]*cuv", "", tronco)
                if "cuv" in tronco.lower():
                    if cuv is None and norm(sin_cuv) == nf:
                        cuv = Path(ruta)
                elif rips is None:
                    t = re.sub(r"(?i)^rips[\s_\-]*", "", tronco)
                    if norm(t) == nf:
                        rips = Path(ruta)
    return xml, rips, cuv


def armar_factura(carpeta: Path, enviar_sin_tipificar: bool = False) -> Factura:
    fac = carpeta.name.upper()
    env = carpeta_env(carpeta)
    f = Factura(numero=fac, carpeta=carpeta, env=env, gestor=gestor_de(carpeta))
    f.nota = nota_de_carpeta(carpeta, env)
    if f.nota:
        f.revisar.append(retencion(f.nota))  # se suelta solo si usted dice que esa nota va
    pdfs: list[Path] = []
    hay_fev = False
    copias: list[str] = []
    raros: list[tuple[str, str, str]] = []
    for nombre, ruta, es_archivo in listar(carpeta):
        if not es_archivo:
            f.notas.append(f"la subcarpeta {nombre} no se revisa")
            continue
        low = nombre.lower()
        ext = os.path.splitext(low)[1]
        if low in ("thumbs.db", "desktop.ini") or low.startswith(("~$", ".")) or ext in IGNORAR_EXT:
            continue
        if ext == ".pdf":
            c = clasificar_pdf(nombre, fac)
            if c == "TIPIFICADO":
                pdfs.append(Path(ruta))
                hay_fev = hay_fev or low.startswith("fev_")
            elif c == "ACUSE":
                continue
            elif c == "COPIA":
                copias.append(nombre)
            else:
                raros.append((nombre, ruta, c))
        elif ext in (".xml", ".json"):
            continue  # el XML, el RIPS y el CUV se buscan abajo
        else:
            raros.append((nombre, ruta, "TIPO"))
    xml, rips, cuv = buscar_rips(fac, carpeta, env)
    if xml is None:
        f.revisar.append(f"falta el XML ({fac}.xml)")
    if rips is None:
        f.revisar.append(f"falta el JSON de RIPS ({fac}.json)")
    if cuv is None:
        f.revisar.append(f"falta el CUV (CUV_{fac}.json)")
    for nombre in copias:
        if hay_fev:
            f.notas.append(f"no se sube {nombre}: es la copia sin tipificar de la FEV")
        elif enviar_sin_tipificar:
            pdfs.append(carpeta / nombre)
            f.notas.append(f"se sube sin tipificar: {nombre}")
        else:
            f.revisar.append(f"{nombre}: solo lleva el numero y la factura no tiene FEV_")
    for nombre, ruta, motivo in raros:
        if enviar_sin_tipificar and motivo != "TIPO":
            pdfs.append(Path(ruta))
            f.notas.append(f"se sube sin tipificar: {nombre}")
        else:
            f.revisar.append(f"{nombre}: {MOTIVOS.get(motivo, motivo)}")
    if not pdfs:
        f.revisar.append("no tiene ningun PDF de soporte tipificado")
    f.subir = [x for x in (xml, rips, cuv) if x is not None] + sorted(
        pdfs, key=lambda p: p.name.lower()
    )
    cambian = [p.name for p in f.subir if nombre_portal(p.name) != p.name]
    if cambian:
        f.notas.append(
            "se sube con la extension en minuscula (en la carpeta no se cambia nada): "
            + ", ".join(cambian)
        )
    return f


def buscar_facturas(raiz: Path) -> list[Path]:
    """Las carpetas HUSnnn debajo de la raiz (sin entrar a ellas ni a RIPS)."""
    if RE_CARPETA_FACTURA.match(raiz.name):
        return [raiz]
    encontradas: list[Path] = []
    aviso = time.time()
    for dirpath, dirnames, _ in os.walk(raiz):
        seguir = []
        for d in dirnames:
            if RE_CARPETA_FACTURA.match(d):
                encontradas.append(Path(dirpath) / d)
            elif d.upper() not in ("RIPS", NOMBRE_DESCARGAS):
                seguir.append(d)
        dirnames[:] = seguir
        if time.time() - aviso > 10:
            log(f"      ... sigo buscando carpetas: van {len(encontradas)} facturas")
            aviso = time.time()
    encontradas.sort(key=lambda p: clave_natural(str(p)))
    return encontradas


def ventana_de(env, partes: int) -> int:
    """La ventana (1 a partes) que trabaja una carpeta ENV.

    Sale de la huella (crc32) del nombre de la carpeta, no de su puesto en la
    lista. Asi, si alguien crea una carpeta ENV mientras se abren las ventanas,
    las demas no cambian de ventana. Con el puesto en la lista (hasta el
    10-12-2026) una carpeta nueva corria el reparto, y dos ventanas abiertas con
    minutos de diferencia podian tomar la misma ENV y radicar dos veces la misma
    factura. Con el nombre, da igual si la ruta se escribio con \\\\prime o con
    una letra de unidad.
    """
    nombre = re.split(r"[\\/]+", str(env).rstrip("\\/"))[-1].upper()
    return zlib.crc32(nombre.encode("utf-8")) % partes + 1


def repartir(facturas: list[Factura], parte: int, partes: int) -> list[Factura]:
    """La parte k de n, por carpetas ENV enteras (cada ENV en una sola ventana)."""
    if partes <= 1:
        return facturas
    return [f for f in facturas if ventana_de(f.env, partes) == parte]


# Candado de cada ventana mientras corre (ver tomar_ventana).
_VENTANAS_TOMADAS: list = []


def _bloquear(ruta: Path):
    """Abre `ruta` y la bloquea sin esperar; None si otra ventana la tiene.

    Si ni siquiera se puede abrir (carpeta sin permiso), sale el OSError: eso no
    es otra ventana, y el aviso tiene que decirlo."""
    fh = open(ruta, "a+b")
    try:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def tomar_ventana(salida: Path, parte: int, partes: int) -> str:
    """Toma el candado de la ventana mientras corre: "" si lo tomo, o por que no.

    No deja correr dos ventanas con el mismo numero, ni ventanas repartidas de
    distinta manera a la vez (una "1 de 1", que hace todo, junto a una "2 de 4"):
    las dos tomarian las mismas carpetas ENV. El candado se suelta solo cuando la
    ventana termina, se cierra o se cae.
    """
    carpeta = salida / "VENTANAS"
    carpeta.mkdir(parents=True, exist_ok=True)
    propio = carpeta / f"ventana_{parte}de{partes}.candado"
    try:
        fh = _bloquear(propio)
    except OSError as e:
        return f"no puedo crear el candado de la ventana en {carpeta} ({e})"
    if fh is None:
        return f"ya hay otra ventana {parte} de {partes} corriendo"
    for otro in sorted(carpeta.glob("ventana_*de*.candado")):
        m = re.fullmatch(r"ventana_(\d+)de(\d+)\.candado", otro.name)
        if otro == propio or not m or int(m.group(2)) == partes:
            continue
        try:
            prueba = _bloquear(otro)
        except OSError:
            continue  # no se puede abrir: no es de una ventana viva
        if prueba is None:
            fh.close()
            return (
                f"hay una ventana {m.group(1)} de {m.group(2)} corriendo, repartida de otra manera"
            )
        prueba.close()
    _VENTANAS_TOMADAS.append(fh)
    return ""


def soltar_ventanas() -> None:
    while _VENTANAS_TOMADAS:
        try:
            _VENTANAS_TOMADAS.pop().close()
        except OSError:
            pass


def paquetes(facturas: list[Factura], por_env: bool, tope: int = 30) -> list[list[Factura]]:
    if not por_env:
        return [[f] for f in facturas]
    grupos: dict[str, list[Factura]] = {}
    for f in facturas:
        grupos.setdefault(str(f.env), []).append(f)
    salida: list[list[Factura]] = []
    for grupo in grupos.values():
        for i in range(0, len(grupo), tope):
            salida.append(grupo[i : i + tope])
    return salida


# ---------------------------------------------------------------------------
# 2. El registro (CSV con ; para que Excel lo abra en columnas)
# ---------------------------------------------------------------------------


class Registro:
    def __init__(self, salida: Path, ventana: str, modo: str):
        sufijo = f"_ventana{ventana.replace('/', 'de')}" if ventana != "1/1" else ""
        self.ruta = salida / f"REGISTRO_RADICACION{sufijo}.csv"
        self.ventana = ventana
        self.modo = modo
        self.ultimos = leer_registros(salida)
        self.enviadas = leer_enviadas(salida)
        self._vistos: dict[Path, tuple[int, int]] = {}

    def refrescar(self) -> int:
        """Vuelve a leer los registros que cambiaron (los de las otras ventanas y el propio).

        Se llama antes de cada envio: una factura que otra ventana ya mando queda en
        `enviadas`, y entonces se busca en el portal antes de mandarla. Devuelve
        cuantos archivos leyo. Un renglon a medio escribir se salta: queda completo
        en la siguiente lectura.
        """
        leidos = 0
        for ruta in sorted(self.ruta.parent.glob("REGISTRO_RADICACION*.csv")):
            try:
                st = ruta.stat()
                marca = (st.st_mtime_ns, st.st_size)
                if self._vistos.get(ruta) == marca:
                    continue
                with open(ruta, encoding="utf-8-sig", newline="") as fh:
                    filas = list(csv.DictReader(fh, delimiter=";"))
            except OSError:
                continue
            self._vistos[ruta] = marca
            leidos += 1
            for fila in filas:
                fac = (fila.get("Factura") or "").strip().upper()
                if not fac or any(v is None for v in fila.values()):
                    continue
                if (fila.get("Resultado") or "").strip() == R_ENVIANDO:
                    self.enviadas.add(fac)
                previo = self.ultimos.get(fac)
                if previo is None or _fecha(fila) >= _fecha(previo):
                    self.ultimos[fac] = fila
        return leidos

    def anotar(
        self,
        f: Factura,
        resultado: str,
        estado: str = "",
        rad: str = "",
        envio: str = "",
        acuse: str = "",
        detalle: str = "",
        subidos=None,
    ) -> None:
        nuevo = not self.ruta.exists()
        fila = {
            "Fecha_hora": ahora(),
            "Ventana": self.ventana,
            "Modo": self.modo,
            "Gestor": f.gestor,
            "Carpeta_ENV": str(f.env),
            "Factura": f.numero,
            "Resultado": resultado,
            "Estado_portal": NOMBRE_ESTADO.get(estado, estado or ""),
            "Numero_radicacion": rad,
            "Envio_portal": envio,
            "Archivos_subidos": ""
            if subidos is None
            else f"{len(subidos)}: " + " | ".join(nombre_portal(p.name) for p in subidos),
            "Acuse": acuse,
            "Detalle": compacto(detalle, 900),
        }
        for intento in range(5):
            try:
                with open(self.ruta, "a", encoding="utf-8-sig", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=CAMPOS, delimiter=";")
                    if nuevo:
                        w.writeheader()
                    w.writerow(fila)
                break
            except PermissionError:
                # Excel tiene el archivo abierto: se espera y se reintenta.
                log(
                    "  [!] No puedo escribir el registro: cierre el CSV si lo tiene abierto en Excel."
                )
                time.sleep(5)
        self.ultimos[f.numero] = fila
        if resultado == R_ENVIANDO:
            self.enviadas.add(f.numero)


def leer_registros(salida: Path) -> dict[str, dict]:
    """Ultimo resultado de cada factura, de todos los registros de la carpeta."""
    ultimos: dict[str, dict] = {}
    for ruta in sorted(salida.glob("REGISTRO_RADICACION*.csv")):
        try:
            with open(ruta, encoding="utf-8-sig", newline="") as fh:
                for fila in csv.DictReader(fh, delimiter=";"):
                    fac = (fila.get("Factura") or "").strip().upper()
                    if not fac:
                        continue
                    previo = ultimos.get(fac)
                    if previo is None or _fecha(fila) >= _fecha(previo):
                        ultimos[fac] = fila
        except OSError:
            continue
    return ultimos


def leer_enviadas(salida: Path) -> set[str]:
    """Facturas que el robot alguna vez mando al portal (renglon ENVIANDO)."""
    enviadas: set[str] = set()
    for ruta in sorted(salida.glob("REGISTRO_RADICACION*.csv")):
        try:
            with open(ruta, encoding="utf-8-sig", newline="") as fh:
                for fila in csv.DictReader(fh, delimiter=";"):
                    if (fila.get("Resultado") or "").strip() == R_ENVIANDO:
                        enviadas.add((fila.get("Factura") or "").strip().upper())
        except OSError:
            continue
    enviadas.discard("")
    return enviadas


def limpiar_descargas_del_perfil(perfil: Path) -> None:
    """Borra del perfil del navegador la lista de descargas de corridas anteriores.

    Comprobado el 10-12-2026: si el perfil guarda una descarga de una corrida
    anterior, el navegador se cierra solo en la primera descarga de la corrida
    nueva (el acuse no se baja y sale "Target page, context or browser has been
    closed"). Las cookies, que guardan la sesion del portal, no se tocan.
    """
    historia = perfil / "Default" / "History"
    if not historia.exists():
        return
    import sqlite3

    try:
        con = sqlite3.connect(str(historia), timeout=10)
        try:
            for tabla in ("downloads", "downloads_url_chains", "downloads_slices"):
                try:
                    con.execute(f"DELETE FROM {tabla}")
                except sqlite3.Error:
                    pass
            con.commit()
        finally:
            con.close()
    except sqlite3.Error as e:
        log(f"  [aviso] No pude limpiar la lista de descargas del navegador ({e}).")


def _fecha(fila: dict) -> dt.datetime:
    try:
        return dt.datetime.strptime(fila.get("Fecha_hora", ""), "%d-%m-%Y %H:%M:%S")
    except ValueError:
        return dt.datetime.min


def hubo_piloto_hoy(registro: Registro) -> bool:
    for fila in registro.ultimos.values():
        if fila.get("Resultado") == R_RADICADA and fila.get("Fecha_hora", "").startswith(hoy()):
            return True
    return False


def copiar_entero(origen: Path, destino: Path) -> None:
    """Copia por un archivo .parcial y lo renombra al final: nunca deja un PDF a medias."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".parcial")
    try:
        shutil.copyfile(origen, tmp)
        if tmp.stat().st_size != origen.stat().st_size:
            raise OSError("la copia quedo de otro tamano")
        os.replace(tmp, destino)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def guardar_sin_pisar(origen: Path, destino: Path, respaldo: Path) -> tuple[str, str]:
    """Guarda el acuse bajado; nunca pisa uno que ya este."""
    if destino.exists():
        return str(destino), "ya habia un acuse con ese nombre; no se piso"
    try:
        copiar_entero(origen, destino)
        return str(destino), ""
    except OSError as e:
        respaldo.mkdir(parents=True, exist_ok=True)
        otro = respaldo / destino.name
        shutil.copyfile(origen, otro)
        return str(otro), f"no se pudo guardar en {destino.parent} ({e}); quedo en {respaldo}"


# ---------------------------------------------------------------------------
# Huellas del acuse (SHA-256)
# ---------------------------------------------------------------------------
# El acuse trae, en "ARCHIVOS RECIBIDOS", el nombre, el tipo y la huella SHA-256
# de cada archivo que recibio el portal (Acuse_HUS587764.pdf, 10-12-2026). Si
# cada huella del acuse es igual a la de un archivo de la carpeta, lo radicado es
# exactamente lo que esta en la carpeta. Lo pidio Yesid el 10-12-2026 ("listo
# implementa las tres mejoras ya"). En el PDF la huella sale partida en dos
# renglones (50 + 14 letras); antes de la tabla vienen el CUV y el CUFE, que
# tambien son letras y numeros, por eso se lee solo desde "ARCHIVOS RECIBIDOS".
HUELLAS_IGUALES = "HUELLAS IGUALES"
HUELLAS_DISTINTAS = "HUELLAS DISTINTAS"
HUELLAS_SIN = "HUELLAS SIN COMPROBAR"
RE_NOMBRE_EN_ACUSE = re.compile(r"^\S+\.(?:pdf|json|xml)$", re.I)
RE_HEXA = re.compile(r"^[0-9a-fA-F]+$")
RE_PIE_ACUSE = re.compile(
    r"(?im)^.*(?:Documento generado|verificaci\S*n:|P\S*gina\s+\d+\s+de\s+\d+|Nombre\s+Tipo\s+SHA).*$"
)


def leer_texto_acuse(texto: str) -> dict:
    """{"rad", "codigo", "archivos": {nombre: huella}, "error"} a partir del texto del acuse."""
    info: dict = {"rad": rad_de(texto), "codigo": "", "archivos": {}, "error": ""}
    m = re.search(r"verificaci\S*n:?\s*([0-9A-Fa-f]{6,})", texto)
    if m:
        info["codigo"] = m.group(1)
    i = texto.upper().find("ARCHIVOS RECIBIDOS")
    if i < 0:
        info["error"] = "el acuse no trae la lista ARCHIVOS RECIBIDOS"
        return info
    tabla = RE_PIE_ACUSE.sub(" ", texto[i + len("ARCHIVOS RECIBIDOS") :])
    actual = None
    for tok in tabla.split():
        if RE_NOMBRE_EN_ACUSE.match(tok):
            actual = tok
            info["archivos"][actual] = ""
            continue
        if actual is None or not RE_HEXA.match(tok):
            continue
        h = info["archivos"][actual]
        if len(h) >= 64 or (not h and len(tok) < 16):
            continue  # la huella ya esta completa, o es un numero suelto
        info["archivos"][actual] = h + tok.lower()
    return info


def leer_acuse(ruta: Path) -> dict:
    """Lee el PDF del acuse (con pypdf, que instala RADICAR_COOSALUD.cmd)."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return {"archivos": {}, "error": "falta pypdf: abra el robot con RADICAR_COOSALUD.cmd"}
    try:
        texto = "\n".join((p.extract_text() or "") for p in PdfReader(str(ruta)).pages)
    except Exception as e:  # noqa: BLE001 - un PDF raro no para el robot
        return {"archivos": {}, "error": f"no pude leer el PDF del acuse ({type(e).__name__})"}
    return leer_texto_acuse(texto)


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def comparar_huellas(info: dict, subidos: list[Path], otros: list[Path] = ()) -> tuple[str, str]:
    """Compara las huellas del acuse con las de los archivos de la carpeta.

    `subidos` son los que el robot sube (si uno no esta en el acuse, NO LLEGO);
    `otros` son los demas archivos de la carpeta de la factura, por si el portal
    recibio alguno de ellos (subido a mano). Se compara por la huella; el nombre
    solo sirve para decir que archivo cambio.
    """
    if info.get("error"):
        return HUELLAS_SIN, info["error"]
    en_acuse = {n.lower(): h for n, h in info.get("archivos", {}).items()}
    if not en_acuse:
        return HUELLAS_SIN, "el acuse no trae archivos en ARCHIVOS RECIBIDOS"
    locales: dict[str, str] = {}
    for p in [*subidos, *otros]:
        try:
            locales.setdefault(nombre_portal(p.name).lower(), huella(p))
        except OSError as e:
            return HUELLAS_SIN, f"no pude leer {p.name} ({e})"
    deben = {nombre_portal(p.name).lower() for p in subidos}
    huellas_locales = set(locales.values())
    iguales, problemas, ilegibles = 0, [], 0
    for n, h in en_acuse.items():
        if len(h) != 64:
            ilegibles += 1
            problemas.append(f"{n}: no pude leer su huella en el acuse")
        elif h in huellas_locales:
            iguales += 1
        elif n in locales:
            problemas.append(f"{n}: CAMBIO (el de la carpeta no es el que se radico)")
        else:
            problemas.append(f"{n}: NO ESTA EN LA CARPETA")
    huellas_acuse = set(en_acuse.values())
    for n in sorted(deben):
        if locales[n] not in huellas_acuse and n not in en_acuse:
            problemas.append(f"{n}: NO LLEGO (esta en la carpeta y no en el acuse)")
    total = len(en_acuse)
    if not problemas:
        return HUELLAS_IGUALES, f"{iguales} de {total} archivos con la misma huella SHA-256"
    veredicto = HUELLAS_SIN if ilegibles == len(problemas) else HUELLAS_DISTINTAS
    return veredicto, f"{iguales} de {total} iguales; " + "; ".join(problemas)


def otros_de_la_carpeta(f: Factura) -> list[Path]:
    """Los archivos de la carpeta de la factura que el robot no sube."""
    suben = {str(p).lower() for p in f.subir}
    return [
        Path(ruta)
        for nombre, ruta, es in listar(f.carpeta)
        if es
        and str(ruta).lower() not in suben
        and not nombre.lower().startswith("acuse_")
        and os.path.splitext(nombre)[1].lower() in (".pdf", ".xml", ".json")
    ]


def huellas_texto(veredicto: str, detalle: str) -> str:
    return f"{veredicto}: {detalle}" if veredicto else ""


# ---------------------------------------------------------------------------
# Revision previa con el Excel de "Mis facturas"
# ---------------------------------------------------------------------------
# Buscar cada factura en el portal antes de mandarla tarda unos segundos por
# factura. "Mis facturas" tiene el boton "Descargar Excel" ("Descarga las
# facturas segun los filtros que aplicaste"): con ese Excel, la factura que no
# aparece en el portal se manda sin buscarla. Lo pidio Yesid el 10-12-2026. El
# Excel solo se usa si trae todas las facturas que el registro ya sabe que estan
# en el portal (y la de prueba); si no, se sigue buscando una por una. Lo que el
# robot ya mando alguna vez se busca siempre. Se vuelve a bajar cada 20 minutos.
RE_NUMERO_FACTURA = re.compile(r"\b[A-Za-z]{2,6}\d+\b")
REFRESCAR_EXCEL_MIN = 20
EN_EL_PORTAL = CON_ACUSE | {R_PENDIENTE, R_EN_VALIDACION, R_RADICADA_SIN_ACUSE, R_RECHAZADA}


@dataclass
class MisFacturas:
    presentes: set = field(default_factory=set)  # numeros normalizados (norm)
    filas: int = 0
    confiable: bool = False
    motivo: str = ""
    ruta: str = ""
    cuando: float = 0.0

    def no_esta(self, numero: str) -> bool:
        """True solo si el Excel es confiable y la factura no aparece en el."""
        return self.confiable and norm(numero) not in self.presentes


def filas_de(ruta: Path):
    """Las filas del Excel (.xlsx con openpyxl) o de un CSV, como listas de celdas."""
    with open(ruta, "rb") as fh:
        cabeza = fh.read(8)
    if cabeza.startswith(b"\xd0\xcf\x11\xe0"):
        raise ValueError("el Excel viene en el formato viejo .xls")
    if cabeza.startswith(b"PK"):
        from openpyxl import load_workbook

        libro = load_workbook(str(ruta), read_only=True, data_only=True)
        try:
            for hoja in libro.worksheets:
                yield from hoja.iter_rows(values_only=True)
        finally:
            libro.close()
        return
    datos = ruta.read_bytes()
    try:
        texto = datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = datos.decode("latin-1")
    for renglon in texto.splitlines():
        yield re.split(r"[;,\t]", renglon)


def leer_excel_facturas(ruta: Path) -> tuple[set[str], int]:
    """Las facturas que trae el Excel de Mis facturas y cuantas filas las nombran."""
    presentes: set[str] = set()
    con_factura = 0
    for celdas in filas_de(ruta):
        nums = {
            norm(m.group(0))
            for c in celdas
            if c is not None
            for m in RE_NUMERO_FACTURA.finditer(str(c))
        }
        if nums:
            con_factura += 1
            presentes |= nums
    return presentes, con_factura


def evaluar_excel(mis: MisFacturas, conocidas: set[str]) -> MisFacturas:
    """Decide si el Excel sirve: debe traer todas las facturas que se sabe que estan."""
    faltan = sorted(conocidas - mis.presentes)
    if faltan:
        mis.motivo = (
            f"no trae {len(faltan)} factura(s) que si estan en el portal (por ejemplo {faltan[0]})"
        )
    elif len(mis.presentes) < 2:
        mis.motivo = "trae menos de 2 facturas"
    elif mis.filas == 100:
        mis.motivo = "trae justo 100 filas: parece una sola pagina de la lista"
    else:
        mis.confiable = True
        mis.motivo = ""
    return mis


def actualizar_mis_facturas(portal, reg: Registro, args, salida: Path) -> MisFacturas:
    """Baja el Excel de Mis facturas y dice si sirve para la revision previa."""
    mis = MisFacturas(cuando=time.time())
    destino = salida / f"MIS_FACTURAS_{dt.datetime.now():%d%m%Y_%H%M%S}.xlsx"
    try:
        ruta = portal.bajar_excel_facturas(destino)
        mis.ruta = str(ruta)
        mis.presentes, mis.filas = leer_excel_facturas(ruta)
    except ImportError:
        mis.motivo = "falta openpyxl para leer el Excel (abra el robot con RADICAR_COOSALUD.cmd)"
        return mis
    except Exception as e:  # noqa: BLE001 - sin Excel se busca una por una
        if portal.cerrado():
            raise
        mis.motivo = f"no pude bajarlo o leerlo ({type(e).__name__}: {compacto(str(e), 150)})"
        return mis
    conocidas = {
        norm(fac) for fac, fila in reg.ultimos.items() if fila.get("Resultado") in EN_EL_PORTAL
    }
    conocidas.add(norm(args.factura_prueba))
    return evaluar_excel(mis, conocidas)


def contar_excel(mis: MisFacturas) -> None:
    if mis.confiable:
        log(
            f"  [OK] Excel de Mis facturas: {len(mis.presentes)} facturas ({mis.ruta})."
            " Las que no aparecen ahi se mandan sin buscarlas una por una."
        )
    else:
        log(f"  [aviso] El Excel de Mis facturas no sirve para la revision previa: {mis.motivo}.")
        log("          Sigo buscando cada factura en el portal (mas lento, igual de seguro).")


# ---------------------------------------------------------------------------
# 3. El portal
# ---------------------------------------------------------------------------


def primero(*localizadores):
    for loc in localizadores:
        try:
            if loc.count() > 0:
                return loc.first
        except Exception:
            continue
    return None


class Portal:
    def __init__(self, page, base: str, salida: Path, ventana: str = ""):
        self.page = page
        self.base = base.rstrip("/")
        self.salida = salida
        self.capturas = salida / "CAPTURAS"
        # Cada ventana con su carpeta: con una sola salida\tmp, una ventana borraba las
        # copias .pdf que otra ya habia escogido (10-12-2026, HUS587651).
        self.tmp = salida / "tmp" / ventana if ventana else salida / "tmp"
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.ultimo_acuse: Path | None = None  # el PDF recien bajado, para leer sus huellas

    # -- utilidades ---------------------------------------------------------
    def _pausa(self, segundos: float) -> None:
        """Espera sin dormir a Playwright (con time.sleep el navegador se frena)."""
        try:
            self.page.wait_for_timeout(int(segundos * 1000))
        except Exception:
            time.sleep(segundos)

    def texto(self) -> str:
        try:
            return self.page.inner_text("body", timeout=15000)
        except Exception:
            return ""

    def cerrado(self) -> bool:
        """El navegador se cayo o lo cerraron."""
        try:
            return self.page.is_closed()
        except Exception:
            return True

    def captura(self, nombre: str) -> str:
        try:
            self.capturas.mkdir(parents=True, exist_ok=True)
            ruta = self.capturas / f"{dt.datetime.now():%Y%m%d_%H%M%S}_{nombre}.png"
            self.page.screenshot(path=str(ruta), full_page=True)
            return str(ruta)
        except Exception:
            return ""

    def en_login(self) -> bool:
        u = self.page.url.lower()
        if "/login" in u or "verific" in u:
            return True
        try:
            return self.page.locator("input[type=password]").count() > 0
        except Exception:
            return False

    def adentro(self) -> bool:
        return not self.en_login() and "Mis facturas" in self.texto()

    def esperar_login(self, minutos: int = 20) -> None:
        if self.adentro():
            return
        log("")
        log("  >>> ENTRE AL PORTAL EN LA VENTANA DEL NAVEGADOR QUE SE ABRIO:")
        log("      correo, contrasena, Ingresar, y el codigo de 6 numeros que le")
        log("      llega al correo. El robot lo espera hasta 20 minutos y sigue")
        log("      solo cuando vea el Tablero. Despues no toque esa ventana.")
        t0 = time.time()
        aviso = t0
        while time.time() - t0 < minutos * 60:
            self._pausa(2)
            try:
                if self.adentro():
                    log("  [OK] Ya esta adentro del portal.")
                    return
            except Exception:
                pass
            if time.time() - aviso > 60:
                log("      ... sigo esperando que entre al portal")
                aviso = time.time()
        raise SystemExit("No se entro al portal en 20 minutos. Vuelva a correr el robot.")

    def ir(self, ruta: str, esperar=None) -> None:
        for intento in range(4):
            try:
                self.page.goto(self.base + ruta, wait_until="domcontentloaded", timeout=90000)
            except Exception:
                if intento == 3:
                    raise
                self._pausa(3)
                continue
            if self.en_login():
                self.esperar_login()
                continue
            if esperar is not None:
                try:
                    self.page.get_by_text(esperar).first.wait_for(timeout=30000)
                except Exception:
                    pass
            return
        raise CambioPortal(f"no pude abrir {ruta}")

    # -- Mis facturas -------------------------------------------------------
    def _caja_busqueda(self):
        for loc in (
            self.page.get_by_label(re.compile(r"factura", re.I)),
            self.page.get_by_placeholder(re.compile(r"factura|radicaci|RAD-|devoluci", re.I)),
            self.page.locator("input[type=search]"),
        ):
            try:
                for i in range(loc.count()):
                    el = loc.nth(i)
                    if el.is_visible() and el.is_editable():
                        return el
            except Exception:
                continue
        # ultimo recurso: la ultima caja de texto visible (las fechas van antes)
        try:
            cajas = self.page.locator("input[type=text], input:not([type])")
            for i in range(cajas.count() - 1, -1, -1):
                el = cajas.nth(i)
                if el.is_visible() and el.is_editable():
                    return el
        except Exception:
            pass
        return None

    def _filas(self) -> list[str]:
        try:
            return [t for t in self.page.locator("tr:has(td)").all_inner_texts() if t.strip()]
        except Exception:
            return []

    def buscar(self, fac: str) -> list[dict]:
        """Filas de Mis facturas con esa factura: [{estado, rad, texto}]."""
        self.ir("/facturas", esperar=re.compile(r"Mis facturas"))
        caja = self._caja_busqueda()
        if caja is None:
            cap = self.captura("mis_facturas_sin_buscador")
            raise CambioPortal(f"no encontre la caja de busqueda de Mis facturas (foto: {cap})")
        caja.fill(fac)
        boton = primero(self.page.get_by_role("button", name=re.compile(r"^\s*Buscar\s*$", re.I)))
        if boton is not None:
            boton.click()
        else:
            caja.press("Enter")
        pat = patron(fac)
        filas: list[str] = []
        vacias = 0
        limite = time.time() + 20
        while time.time() < limite:
            self._pausa(1)
            todas = self._filas()
            con = [t for t in todas if pat.search(t)]
            if todas and len(con) == len(todas):
                filas = con
                break
            if not todas or all(
                re.search(r"(?i)no (se )?encontr|sin resultados|no hay", t) for t in todas
            ):
                vacias += 1
                if vacias >= 3:
                    filas = []
                    break
            else:
                vacias = 0
                filas = con
        if not filas:
            # Tarjetas en vez de tabla: se mira el texto alrededor del numero.
            t = self.texto()
            for m in pat.finditer(t):
                trozo = t[m.start() : m.start() + 250]
                if estado_de(trozo):
                    filas.append(trozo)
        return [{"estado": estado_de(t), "rad": rad_de(t), "texto": compacto(t)} for t in filas]

    def _clic(self, loc) -> None:
        """Clic normal; si otra capa lo tapa, el clic se le manda directo al elemento."""
        try:
            loc.click(timeout=10000)
        except Exception:
            loc.dispatch_event("click")

    def _enlace_detalle(self, zona):
        """El enlace al detalle de la factura (/facturas/<id>) dentro de una fila."""
        try:
            enlaces = zona.locator("a[href]")
            for i in range(enlaces.count()):
                a = enlaces.nth(i)
                href = a.get_attribute("href") or ""
                if re.search(r"/facturas/(?!envios(?:/|$))[^/?#]+", href):
                    return a
        except Exception:
            pass
        return None

    def _abrir_enlace(self, enlace) -> None:
        """Abre el detalle yendo a la direccion del enlace, no con un clic.

        En el portal real (simulacro de Yesid, 10-12-2026) el numero de la
        factura es un enlace que se estira sobre toda la fila con una capa
        invisible: el "Ver" queda debajo y el clic nunca le llega
        ("... subtree intercepts pointer events"). La direccion no depende de eso.
        """
        href = ""
        try:
            href = enlace.get_attribute("href") or ""
        except Exception:
            pass
        if not href or href.startswith(("#", "javascript:")):
            self._clic(enlace)
            return
        destino = urljoin(self.page.url, href)
        if destino.startswith(self.base + "/"):
            self.ir(destino[len(self.base) :])
        else:
            self.page.goto(destino, wait_until="domcontentloaded", timeout=90000)

    def bajar_excel_facturas(self, destino: Path) -> Path:
        """En Mis facturas, con el buscador vacio, baja el Excel ("Descargar Excel")."""
        self.ir("/facturas", esperar=re.compile(r"Mis facturas"))
        caja = self._caja_busqueda()
        if caja is not None and (caja.input_value() or "").strip():
            caja.fill("")
            caja.press("Enter")
            self._pausa(2)
        nombre = re.compile(r"Descargar Excel", re.I)
        boton = primero(
            self.page.get_by_role("button", name=nombre),
            self.page.get_by_role("link", name=nombre),
            self.page.locator("button, a", has_text=nombre),
        )
        if boton is None:
            raise CambioPortal("no encontre el boton Descargar Excel en Mis facturas")
        with self.page.expect_download(timeout=300000) as info:
            self._clic(boton)
        descarga = info.value
        ext = os.path.splitext(descarga.suggested_filename or "")[1].lower() or ".xlsx"
        destino = destino.with_suffix(ext)
        descarga.save_as(str(destino))
        return destino

    def abrir_ver(self, fac: str) -> bool:
        """En Mis facturas (ya buscada), abre el detalle de la fila radicada."""
        pat = patron(fac)
        filas = self.page.locator("tr:has(td)", has_text=pat)
        n = filas.count()
        orden = list(range(n))
        orden.sort(key=lambda i: 0 if rad_de(filas.nth(i).inner_text()) else 1)
        for i in orden:
            fila = filas.nth(i)
            enlace = self._enlace_detalle(fila)
            if enlace is None:
                enlace = primero(
                    fila.get_by_role("link", name=re.compile(r"^\s*Ver\s*$", re.I)),
                    fila.get_by_role("button", name=re.compile(r"^\s*Ver\s*$", re.I)),
                    fila.get_by_text(re.compile(r"^\s*Ver\s*$")),
                )
            if enlace is not None:
                self._abrir_enlace(enlace)
                return self._esperar_detalle()
        return False

    def _boton_acuse(self):
        # "Descargar acuse", aunque lleve un icono delante; no el de JSON ni el de TXT.
        exacto = re.compile(r"Descargar acuse(?!\s*en\b)", re.I)
        return primero(
            self.page.get_by_role("button", name=exacto),
            self.page.get_by_role("link", name=exacto),
            self.page.locator("button, a", has_text=exacto),
        )

    def _esperar_detalle(self) -> bool:
        limite = time.time() + 40
        while time.time() < limite:
            b = self._boton_acuse()
            try:
                if b is not None and b.is_visible():
                    return True
            except Exception:
                pass
            self._pausa(0.5)
        return False

    def bajar_acuse(self, f: Factura) -> tuple[str, str, str]:
        """En el detalle de la factura: baja el acuse y lo deja en DESCARGAS DE ACUSE."""
        b = self._boton_acuse()
        if b is None:
            raise CambioPortal("no encontre el boton Descargar acuse")
        rad = rad_de(self.texto())
        with self.page.expect_download(timeout=120000) as info:
            self._clic(b)
        descarga = info.value
        tmp = self.tmp / f"Acuse_{f.numero}.pdf"
        if tmp.exists():
            tmp.unlink()
        descarga.save_as(str(tmp))
        with open(tmp, "rb") as fh:
            cabeza = fh.read(5)
        if not cabeza.startswith(b"%PDF"):
            raise CambioPortal("lo que bajo el boton Descargar acuse no es un PDF")
        self.ultimo_acuse = tmp
        avisos = []
        sugerido = descarga.suggested_filename or ""
        if f.numero.upper() not in sugerido.upper():
            avisos.append(f"el portal llamo al acuse {sugerido}")
        ruta, aviso = guardar_sin_pisar(tmp, f.acuse, self.salida / "ACUSES_SIN_GUARDAR")
        if aviso:
            avisos.append(aviso)
        return rad, ruta, "; ".join(avisos)

    # -- Cargar paquete -----------------------------------------------------
    def _boton_enviar(self):
        return primero(self.page.get_by_role("button", name=re.compile(r"Enviar paquete", re.I)))

    def _limpiar_cargue(self) -> None:
        for _ in range(500):
            q = primero(
                self.page.get_by_role("button", name=re.compile(r"^\s*Quitar\s*$", re.I)),
                self.page.get_by_text("Quitar", exact=True),
            )
            if q is None:
                return
            try:
                q.click()
                self._pausa(0.2)
            except Exception:
                return

    def _asegurar_sede(self) -> None:
        listas = self.page.locator("select")
        for i in range(listas.count()):
            s = listas.nth(i)
            try:
                opciones = s.locator("option").all_inner_texts()
            except Exception:
                continue
            for o in opciones:
                if SEDE in o:
                    actual = s.evaluate(
                        "e => e.selectedIndex >= 0 ? e.options[e.selectedIndex].text : ''"
                    )
                    if SEDE not in (actual or ""):
                        s.select_option(label=o)
                        self._pausa(1)
                    return
        if SEDE in self.texto():
            return
        cap = self.captura("sin_sede")
        raise CambioPortal(f"no veo la sede {SEDE} en Cargar paquete (foto: {cap})")

    def _contadores(self, t: str) -> dict:
        def num(etiqueta: str):
            m = re.search(etiqueta + r"\s*:?\s*(\d+)", t)
            return int(m.group(1)) if m else None

        return {
            "completas": num(r"Facturas completas"),
            "pendientes": num(r"Facturas pendientes"),
            "sin_asociar": num(r"Archivos sin asociar"),
        }

    def cargar(self, facturas: list[Factura]) -> tuple[list[str], list[str]]:
        """Escoge los archivos y espera a que el portal los lea. Devuelve (problemas, avisos)."""
        archivos = [p for f in facturas for p in f.subir]
        self.ir("/cargar-paquete", esperar="Seleccionar archivos")
        self._limpiar_cargue()
        self._asegurar_sede()
        rutas = self.rutas_para_subir(archivos)
        try:
            self._escoger(rutas)
        except Exception:
            # Si el navegador no lee del servidor, se copian a una carpeta local.
            rutas = self.rutas_para_subir(archivos, todo_local=True)
            self.ir("/cargar-paquete", esperar="Seleccionar archivos")
            self._limpiar_cargue()
            self._asegurar_sede()
            self._escoger(rutas)
        return self._esperar_lectura(facturas, len(archivos))

    def rutas_para_subir(self, archivos: list[Path], todo_local: bool = False) -> list[str]:
        """Las rutas que se le dan al navegador, con el nombre que pide el portal.

        El que tiene la extension en mayuscula (.PDF, .XML, .JSON) se copia con la
        extension en minuscula a tmp\\renombrados; con todo_local se copia todo a
        tmp\\subir. En la carpeta del servidor no se toca nada.
        """
        carpeta = self.tmp / ("subir" if todo_local else "renombrados")
        if carpeta.exists():
            shutil.rmtree(carpeta, ignore_errors=True)
        rutas = []
        for p in archivos:
            nombre = nombre_portal(p.name)
            if todo_local or nombre != p.name:
                destino = carpeta / nombre
                copiar_entero(p, destino)
                rutas.append(str(destino))
            else:
                rutas.append(str(p))
        return rutas

    def _escoger(self, rutas: list[str]) -> None:
        boton = primero(
            self.page.get_by_role("button", name=re.compile(r"Seleccionar archivos", re.I)),
            self.page.get_by_text("Seleccionar archivos"),
        )
        try:
            if boton is None:
                raise CambioPortal("sin boton")
            with self.page.expect_file_chooser(timeout=15000) as fc:
                boton.click()
            fc.value.set_files(rutas)
        except CambioPortal:
            raise
        except Exception:
            entrada = primero(self.page.locator("input[type=file]:not([webkitdirectory])"))
            if entrada is None:
                raise CambioPortal("no encontre como escoger los archivos en Cargar paquete")
            entrada.set_input_files(rutas)

    def _esperar_lectura(self, facturas: list[Factura], n: int) -> tuple[list[str], list[str]]:
        limite = time.time() + max(120, 4 * n)
        aviso = time.time()
        t = ""
        habil = False
        while True:
            t = self.texto()
            c = self._contadores(t)
            try:
                leidos = self.page.get_by_text("Le\u00eddo", exact=True).count()
            except Exception:
                leidos = 0
            b = self._boton_enviar()
            try:
                habil = b is not None and b.is_enabled()
            except Exception:
                habil = False
            vistas = all(
                re.search(r"Factura\s+" + re.escape(f.numero) + r"(?![0-9])", t) for f in facturas
            )
            if habil and vistas and c["completas"] is not None and (leidos >= n or leidos == 0):
                self._pausa(1.5)
                t = self.texto()
                break
            if time.time() > limite:
                break
            if time.time() - aviso > 15:
                log("      ... el portal sigue leyendo los archivos")
                aviso = time.time()
            self._pausa(1)
        c = self._contadores(t)
        problemas = []
        if c["completas"] != len(facturas):
            problemas.append(
                f"el portal dice {c['completas']} factura(s) completa(s) y deberian ser {len(facturas)}"
            )
        if c["pendientes"]:
            problemas.append(f"facturas pendientes: {c['pendientes']}")
        if c["sin_asociar"]:
            problemas.append(f"archivos sin asociar: {c['sin_asociar']}")
        for f in facturas:
            if not re.search(r"Factura\s+" + re.escape(f.numero) + r"(?![0-9])", t):
                problemas.append(f"el portal no muestra la factura {f.numero}")
        if not habil:
            problemas.append("el boton Enviar paquete no se habilito")
        avisos = []
        if re.search(r"(?i)sin identificar", t):
            avisos.append("el portal marco un soporte sin identificar")
        if re.search(r"(?i)falta un soporte", t):
            avisos.append("el portal avisa que falta un soporte exigido")
        return problemas, avisos

    def _confirmar_si_pregunta(self) -> bool:
        try:
            dialogo = self.page.locator("[role=dialog], [role=alertdialog], .modal")
            for i in range(dialogo.count()):
                d = dialogo.nth(i)
                if not d.is_visible():
                    continue
                b = primero(
                    d.get_by_role(
                        "button",
                        name=re.compile(
                            r"^\s*(Enviar|Confirmar|Aceptar|S\w,? enviar|Enviar as\w)\s*$", re.I
                        ),
                    )
                )
                if b is not None:
                    b.click()
                    return True
        except Exception:
            pass
        return False

    def aviso_no_salio(self) -> str:
        """El aviso rojo de "No se pudo preparar el paquete...", o "" si no esta."""
        m = RE_NO_SALIO.search(self.texto())
        return compacto(m.group(0), 240) if m else ""

    def enviar(self) -> str:
        b = self._boton_enviar()
        if b is None:
            raise CambioPortal("no encontre el boton Enviar paquete")
        antes = self.aviso_no_salio()
        if antes:
            cap = self.captura("paquete_no_salio")
            raise PaqueteNoSalio(f"antes de enviar, el portal ya decia: {antes} (foto: {cap})")
        b.click()
        t0 = time.time()
        aviso = t0
        confirmado = False
        while "/facturas/envios/" not in self.page.url:
            if time.time() - t0 > 1200:
                raise CambioPortal("en 20 minutos el portal no mostro el resumen del envio")
            no_salio = self.aviso_no_salio()
            if no_salio:
                cap = self.captura("paquete_no_salio")
                raise PaqueteNoSalio(f"el portal dijo: {no_salio} (foto: {cap})")
            if not confirmado and time.time() - t0 > 4:
                confirmado = self._confirmar_si_pregunta()
            if time.time() - aviso > 15:
                log("      ... subiendo el paquete; no cierre la ventana")
                aviso = time.time()
            self._pausa(1)
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=60000)
        except Exception:
            pass
        return self.page.url

    # -- Resumen del envio --------------------------------------------------
    def _expandir_lotes(self) -> None:
        for _ in range(5):
            b = primero(
                self.page.get_by_role("button", name=re.compile(r"^\s*Ver facturas", re.I)),
                self.page.get_by_role("link", name=re.compile(r"^\s*Ver facturas", re.I)),
                self.page.get_by_text(re.compile(r"^\s*Ver facturas\s*$")),
            )
            if b is None:
                return
            try:
                if not b.is_visible():
                    return
                b.click()
                self._pausa(0.5)
            except Exception:
                return

    def _estado_en_envio(self, fac: str, t: str, n: int) -> tuple[str | None, str, str]:
        filas = self.page.locator("tr", has_text=patron(fac))
        try:
            for i in range(filas.count()):
                tx = filas.nth(i).inner_text()
                e = estado_de(tx)
                if e:
                    return e, rad_de(tx), compacto(tx)
        except Exception:
            pass
        if n == 1:
            for clave, pat in TARJETAS:
                m = pat.search(t)
                if m and int(m.group(1)) > 0:
                    return clave, rad_de(t), ""
        return None, "", ""

    def resultado(self, envio_url: str, facturas: list[Factura], espera: int):
        t0 = time.time()
        aviso = t0
        envio = ""
        while True:
            t = self.texto()
            m = RE_ENVIO.search(t)
            if m:
                envio = m.group(0)
            self._expandir_lotes()
            estados = {
                f.numero: self._estado_en_envio(f.numero, t, len(facturas)) for f in facturas
            }
            if not any(e[0] in (None, "EN_VALIDACION") for e in estados.values()):
                return envio, estados
            if time.time() - t0 > espera:
                return envio, estados
            if time.time() - aviso > 15:
                log("      ... esperando que el portal valide la factura")
                aviso = time.time()
            self._pausa(4)
            try:
                self.page.reload(wait_until="domcontentloaded", timeout=60000)
            except Exception:
                pass
            if self.en_login():
                self.esperar_login()
                self.page.goto(envio_url, wait_until="domcontentloaded")

    def abrir_desde_envio(self, envio_url: str, fac: str) -> bool:
        if self.page.url != envio_url:
            self.page.goto(envio_url, wait_until="domcontentloaded", timeout=90000)
        self._expandir_lotes()
        exacto = re.compile(r"^\s*" + re.escape(fac) + r"\s*$", re.I)
        enlace = self._enlace_detalle(self.page.locator("tr", has_text=patron(fac)))
        if enlace is None:
            enlace = primero(
                self.page.get_by_role("link", name=exacto),
                self.page.locator("a", has_text=patron(fac)),
            )
        if enlace is None:
            return False
        try:
            self._abrir_enlace(enlace)
        except Exception:
            return False
        return self._esperar_detalle()


# ---------------------------------------------------------------------------
# 4. El trabajo
# ---------------------------------------------------------------------------


def revisar_huellas(portal: Portal, f: Factura, con_otros: bool = False) -> str:
    """Huellas del acuse recien bajado contra la carpeta; lo dice en pantalla y lo devuelve."""
    if portal.ultimo_acuse is None or not f.subir:
        return ""
    otros = otros_de_la_carpeta(f) if con_otros else []
    veredicto, detalle = comparar_huellas(leer_acuse(portal.ultimo_acuse), f.subir, otros)
    marca = "OK" if veredicto == HUELLAS_IGUALES else "!"
    log(f"      [{marca}] {f.numero}: {veredicto} ({compacto(detalle, 160)})")
    return huellas_texto(veredicto, detalle)


def bajar_acuse_por_busqueda(
    portal: Portal, reg: Registro, f: Factura, filas: list[dict], resultado: str
) -> str:
    """La factura ya esta radicada en el portal: abre el detalle y baja el acuse."""
    radicadas = [x for x in filas if x["estado"] and x["estado"].startswith("RADICADA")]
    estado = radicadas[0]["estado"] if radicadas else ""
    rad0 = radicadas[0]["rad"] if radicadas else ""
    if not portal.abrir_ver(f.numero):
        cap = portal.captura(f"{f.numero}_sin_detalle")
        reg.anotar(
            f,
            R_RADICADA_SIN_ACUSE,
            estado,
            rad0,
            detalle=f"no pude abrir el detalle para bajar el acuse (foto: {cap})",
        )
        return R_RADICADA_SIN_ACUSE
    rad, ruta, aviso = portal.bajar_acuse(f)
    huellas = revisar_huellas(portal, f, con_otros=True)
    detalle = "; ".join(x for x in (huellas, aviso) if x)
    reg.anotar(f, resultado, estado, rad or rad0, acuse=ruta, detalle=detalle)
    return resultado


def solo_acuse(portal: Portal, reg: Registro, f: Factura) -> str:
    """Busca la factura en el portal y, si esta radicada, baja el acuse. No envia."""
    filas = portal.buscar(f.numero)
    estados = [x["estado"] for x in filas]
    if any(e and e.startswith("RADICADA") for e in estados):
        previo = reg.ultimos.get(f.numero, {}).get("Resultado", "")
        mia = previo in BUSCAR_ACUSE or f.numero in reg.enviadas
        resultado = R_RADICADA if mia else R_YA_RADICADA
        return bajar_acuse_por_busqueda(portal, reg, f, filas, resultado)
    if any(e in ("EN_VALIDACION", "PENDIENTE_COMPLETAR") for e in estados):
        e = next(e for e in estados if e in ("EN_VALIDACION", "PENDIENTE_COMPLETAR"))
        previo = reg.ultimos.get(f.numero, {}).get("Resultado", "")
        reg.anotar(
            f,
            R_PENDIENTE if previo in BUSCAR_ACUSE else R_EN_VALIDACION,
            e,
            detalle="el portal todavia la esta validando; el acuse se baja en la proxima corrida",
        )
        return R_PENDIENTE
    if any(e == "RECHAZADA" for e in estados):
        motivo = next(x["texto"] for x in filas if x["estado"] == "RECHAZADA")
        reg.anotar(f, R_RECHAZADA, "RECHAZADA", detalle=motivo)
        return R_RECHAZADA
    return "NO_ESTA"


def procesar_paquete(
    portal: Portal,
    reg: Registro,
    paquete: list[Factura],
    args,
    mis: MisFacturas | None = None,
    reintento: bool = False,
) -> dict[str, str]:
    """Revisa en el portal, carga, comprueba, envia y baja los acuses."""
    salida: dict[str, str] = {}
    a_enviar: list[Factura] = []
    reg.refrescar()  # lo que las otras ventanas mandaron desde la ultima vez
    for f in paquete:
        cambio = carpeta_cambio(f)  # le cambiaron el nombre, la movieron o le quitaron algo
        if cambio:
            reg.anotar(f, R_REVISAR, detalle=cambio)
            salida[f.numero] = R_REVISAR
            continue
        # Lo que el robot ya mando una vez se busca siempre antes, para no mandarlo dos veces.
        # Lo que no aparece en un Excel de Mis facturas confiable se manda sin buscarlo.
        no_esta = args.sin_revisar_portal or (mis is not None and mis.no_esta(f.numero))
        if no_esta and f.numero not in reg.enviadas:
            a_enviar.append(f)
            continue
        r = solo_acuse(portal, reg, f)
        if r == "NO_ESTA":
            a_enviar.append(f)
        else:
            salida[f.numero] = r
    if not a_enviar:
        return salida

    problemas, avisos = portal.cargar(a_enviar)
    if problemas:
        cap = portal.captura(f"{a_enviar[0].numero}_no_completa")
        for f in a_enviar:
            reg.anotar(
                f,
                R_REVISAR,
                detalle="el portal no la vio lista: " + "; ".join(problemas) + f" (foto: {cap})",
                subidos=f.subir,
            )
            salida[f.numero] = R_REVISAR
        return salida

    if args.modo == "simulacro":
        cap = portal.captura(f"{a_enviar[0].numero}_simulacro")
        for f in a_enviar:
            reg.anotar(
                f,
                R_SIMULACRO,
                detalle="; ".join(avisos + f.notas) + f" (foto: {cap}). NO se envio.",
                subidos=f.subir,
            )
            salida[f.numero] = R_SIMULACRO
        return salida

    for f in a_enviar:
        reg.anotar(f, R_ENVIANDO, subidos=f.subir, detalle="; ".join(avisos + f.notas))
    try:
        envio_url = portal.enviar()
    except PaqueteNoSalio as e:
        # El portal lo dice: no salio nada. Se repite una vez, con los archivos escogidos
        # de nuevo; como ya quedo ENVIANDO, antes se busca en el portal (no va dos veces).
        for f in a_enviar:
            reg.anotar(f, R_ERROR, detalle=f"NO se envio: {e}", subidos=f.subir)
            salida[f.numero] = R_ERROR
        log(f"      [!] {compacto(str(e), 200)}")
        if reintento:
            log("      Fallo otra vez: queda en ERROR, sin enviar. Al volver a correr se intenta.")
            return salida
        log("      No salio nada. Escojo los archivos otra vez y lo intento una vez mas.")
        salida.update(procesar_paquete(portal, reg, a_enviar, args, mis, reintento=True))
        return salida
    envio, estados = portal.resultado(envio_url, a_enviar, args.espera)
    for f in a_enviar:
        e, rad, tx = estados.get(f.numero, (None, "", ""))
        notas = "; ".join(avisos + f.notas)
        if e and e.startswith("RADICADA"):
            abierto = portal.abrir_desde_envio(envio_url, f.numero)
            if not abierto:
                filas = portal.buscar(f.numero)
                abierto = portal.abrir_ver(f.numero) if filas else False
            if abierto:
                rad2, ruta, aviso = portal.bajar_acuse(f)
                huellas = revisar_huellas(portal, f)
                reg.anotar(
                    f,
                    R_RADICADA,
                    e,
                    rad2 or rad,
                    envio,
                    ruta,
                    "; ".join(x for x in (huellas, aviso, notas) if x),
                    f.subir,
                )
                salida[f.numero] = R_RADICADA
            else:
                cap = portal.captura(f"{f.numero}_sin_detalle")
                reg.anotar(
                    f,
                    R_RADICADA_SIN_ACUSE,
                    e,
                    rad,
                    envio,
                    detalle=f"no pude abrir el detalle (foto: {cap})",
                    subidos=f.subir,
                )
                salida[f.numero] = R_RADICADA_SIN_ACUSE
        elif e == "RECHAZADA":
            reg.anotar(
                f, R_RECHAZADA, e, "", envio, detalle=tx or "el portal la rechazo", subidos=f.subir
            )
            salida[f.numero] = R_RECHAZADA
        else:
            reg.anotar(
                f,
                R_PENDIENTE,
                e or "",
                rad,
                envio,
                detalle=f"{envio_url} - el portal no habia terminado de validar; el acuse se baja despues",
                subidos=f.subir,
            )
            salida[f.numero] = R_PENDIENTE
    return salida


def autoprueba(portal: Portal, fac: str, local: Factura | None = None) -> bool:
    """Simulacro: busca la factura de prueba, baja su acuse a la carpeta de salida y,
    si su carpeta esta en lo revisado, compara las huellas del acuse con ella."""
    log(f"  Pruebo la busqueda de Mis facturas con {fac} (la prueba manual de Yesid)...")
    filas = portal.buscar(fac)
    if not filas:
        cap = portal.captura("autoprueba_busqueda")
        log(
            f"  [!] La busqueda no encontro {fac}. El robot no podra revisar si ya estan radicadas."
        )
        log(f"      Mandele a Claude esta foto: {cap}")
        return False
    for x in filas:
        log(
            f"      {fac}: {NOMBRE_ESTADO.get(x['estado'], x['estado'] or 'sin estado')}  {x['rad']}"
        )
    try:
        if not portal.abrir_ver(fac):
            cap = portal.captura("autoprueba_detalle")
            log(f"  [!] No pude abrir el detalle de {fac} (foto: {cap}).")
            return False
        prueba = Factura(
            numero=fac, carpeta=portal.tmp, env=portal.salida / "PRUEBA_ACUSE", gestor="PRUEBA"
        )
        prueba.env.mkdir(parents=True, exist_ok=True)
        if prueba.acuse.exists():
            prueba.acuse.unlink()
        rad, ruta, aviso = portal.bajar_acuse(prueba)
    except Exception as e:  # noqa: BLE001 - el simulacro sigue y lo cuenta
        if portal.cerrado():
            raise
        cap = portal.captura("autoprueba_error")
        log(f"  [!] El acuse de prueba fallo: {type(e).__name__}: {str(e)[:300]}")
        log(f"      Mandele a Claude este texto y la foto: {cap}")
        return False
    log(f"  [OK] Busqueda y acuse funcionan: {rad} -> {ruta} {aviso}")
    if local is not None:
        log(f"  Comparo las huellas SHA-256 del acuse con la carpeta {local.donde}\\{fac}:")
        revisar_huellas(portal, local, con_otros=True)
    return True


def preguntar(texto: str, args) -> bool:
    if args.si:
        log(f"{texto} S (automatico)")
        return True
    try:
        r = input(texto + " ").strip().upper()
    except EOFError:
        return False
    return r.startswith("S")


def abrir_navegador(p, perfil: Path, args):
    opciones = dict(
        headless=args.sin_cabeza,
        accept_downloads=True,
        viewport={"width": 1366, "height": 860},
        locale="es-CO",
    )
    if args.chromium_ruta:
        opciones["executable_path"] = args.chromium_ruta
    canales = [args.navegador] if args.navegador else [None, "msedge", "chrome"]
    error = None
    for canal in canales:
        kw = dict(opciones)
        if canal:
            kw["channel"] = canal
        try:
            return p.chromium.launch_persistent_context(str(perfil), **kw)
        except Exception as e:  # el siguiente navegador
            error = e
    raise SystemExit(f"No pude abrir el navegador: {error}")


def resumen_local(facturas: list[Factura], reg: Registro, args) -> dict[str, list[Factura]]:
    grupos: dict[str, list[Factura]] = {
        "con_acuse": [],
        "revisar": [],
        "buscar_acuse": [],
        "rechazadas": [],
        "enviar": [],
    }
    for f in facturas:
        previo = reg.ultimos.get(f.numero, {}).get("Resultado", "")
        if f.tiene_acuse():
            grupos["con_acuse"].append(f)
        elif previo in BUSCAR_ACUSE:
            grupos["buscar_acuse"].append(f)
        elif previo == R_RECHAZADA and not args.reintentar_rechazadas:
            grupos["rechazadas"].append(f)
        elif not f.lista:
            grupos["revisar"].append(f)
        else:
            grupos["enviar"].append(f)
    return grupos


def organizar_acuses(raiz: Path, descargas: Path, salida: Path, reg: Registro) -> int:
    """Copia cada acuse de DESCARGAS DE ACUSE a la carpeta de su ENV. No borra ni pisa nada."""
    if not descargas.is_dir():
        log(f"[ERROR] No existe la carpeta de los acuses: {descargas}")
        log("        Todavia no se ha bajado ningun acuse.")
        return 1
    log("  Buscando las carpetas de factura (HUSnnn)...")
    envs: dict[str, list[Path]] = {}
    de_la_factura: dict[tuple[str, str], Path] = {}  # (factura, ENV) -> carpeta de la factura
    for c in buscar_facturas(raiz):
        lista = envs.setdefault(c.name.upper(), [])
        e = carpeta_env(c)
        de_la_factura[(c.name.upper(), str(e))] = c
        if e not in lista:
            lista.append(e)
    acuses = [
        (nom, Path(ruta))
        for nom, ruta, es in listar(descargas)
        if es and nom.lower().startswith("acuse_") and nom.lower().endswith(".pdf")
    ]
    log(f"  Acuses en {descargas.name}: {len(acuses)}")
    log("  De cada uno se comparan las huellas SHA-256 con los archivos de su carpeta.")
    cuenta: dict[str, int] = {}
    cuenta_huellas: dict[str, int] = {}
    filas: list[dict] = []
    aviso = time.time()
    for i, (nom, origen) in enumerate(acuses, 1):
        fac = nom[len("acuse_") : -len(".pdf")].upper()
        destinos = envs.get(fac, [])
        anotado = reg.ultimos.get(fac, {}).get("Carpeta_ENV", "")
        if len(destinos) > 1 and anotado:
            destinos = [d for d in destinos if str(d) == anotado] or destinos
        hacia = ""
        if not destinos:
            res, det = (
                "SIN CARPETA DE FACTURA",
                "no encontre la carpeta de esta factura en la carpeta revisada",
            )
        elif len(destinos) > 1:
            res, det = "REVISAR - ESTA EN VARIOS ENV", " | ".join(str(d) for d in destinos)
        else:
            destino = destinos[0] / nom
            hacia = str(destino)
            if destino.exists():
                igual = destino.stat().st_size == origen.stat().st_size
                res = "YA ESTABA EN EL ENV" if igual else "REVISAR - EN EL ENV HAY OTRO DISTINTO"
                det = "" if igual else "el del ENV es de otro tamano; no se piso"
            else:
                try:
                    copiar_entero(origen, destino)
                    res, det = "COPIADO AL ENV", ""
                except OSError as e:
                    res, det = "NO SE PUDO COPIAR", str(e)
        ver, det_h = "", ""
        carpeta = de_la_factura.get((fac, str(destinos[0]))) if len(destinos) == 1 else None
        if carpeta is not None:
            f = armar_factura(carpeta)
            ver, det_h = comparar_huellas(leer_acuse(origen), f.subir, otros_de_la_carpeta(f))
            cuenta_huellas[ver] = cuenta_huellas.get(ver, 0) + 1
        cuenta[res] = cuenta.get(res, 0) + 1
        filas.append(
            {
                "Factura": fac,
                "Resultado": res,
                "Huellas": ver,
                "Desde": str(origen),
                "Hacia": hacia,
                "Detalle": "; ".join(x for x in (det, det_h) if x),
            }
        )
        if time.time() - aviso > 10:
            log(f"      ... van {i} de {len(acuses)} acuses")
            aviso = time.time()
    sin_acuse = sum(
        1
        for fac, lista in envs.items()
        if not hay_archivo(descargas, f"Acuse_{fac}.pdf")
        and not any(hay_archivo(e, f"Acuse_{fac}.pdf") for e in lista)
    )
    ruta_csv = salida / f"ORGANIZAR_ACUSES_{dt.datetime.now():%d%m%Y_%H%M%S}.csv"
    with open(ruta_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["Factura", "Resultado", "Huellas", "Desde", "Hacia", "Detalle"],
            delimiter=";",
        )
        w.writeheader()
        w.writerows(filas)
    log("")
    log("=" * 72)
    log(f"  ORGANIZAR ACUSES - {ahora()}  (se copian; los de {descargas.name} se quedan)")
    for k, v in sorted(cuenta.items()):
        log(f"    {k}: {v}")
    log("  Huellas SHA-256 del acuse contra la carpeta de la factura:")
    for k, v in sorted(cuenta_huellas.items()):
        log(f"    {k}: {v}")
    log(f"    Facturas de la carpeta que todavia no tienen acuse: {sin_acuse}")
    log(f"  Lista: {ruta_csv}")
    log("=" * 72)
    return 0


def correr(args) -> int:
    olvidar_listados()  # cada corrida mira las carpetas como estan ahora
    raiz = Path(args.carpeta.strip().strip('"'))
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    ventana = f"{args.parte}/{args.partes}"
    reg = Registro(salida, ventana, args.modo)
    descargas = Path(args.acuses.strip().strip('"')) if args.acuses else carpeta_descargas(raiz)
    log("=" * 72)
    log(f"  RADICACION COOSALUD - modo {args.modo.upper()} - ventana {ventana} - {ahora()}")
    log(f"  Carpeta: {raiz}")
    log(f"  Acuses:  {descargas}")
    log(f"  Salida:  {salida}")
    log("=" * 72)
    if not raiz.exists():
        log(f"[ERROR] No encuentro la carpeta: {raiz}")
        return 1
    if args.modo == "organizar":
        return organizar_acuses(raiz, descargas, salida, reg)

    log("  Buscando las carpetas de factura (HUSnnn)...")
    carpetas = buscar_facturas(raiz)
    facturas = []
    aviso = time.time()
    for i, c in enumerate(carpetas, 1):
        f = armar_factura(c, args.enviar_sin_tipificar)
        f.descargas = descargas
        facturas.append(f)
        if time.time() - aviso > 10:
            log(f"      ... revisando archivos: {i} de {len(carpetas)} facturas")
            aviso = time.time()
    todas = facturas
    # Las carpetas con una nota en el nombre: solo van las notas que usted autorizo.
    decididas = leer_notas(salida)
    soltar_notas(todas, decididas)
    if args.modo in ("piloto", "masivo"):
        decididas = preguntar_notas(todas, decididas, reg, salida, args)
        soltar_notas(todas, decididas)
    else:
        mostrar_notas(todas, decididas, reg)
    facturas = repartir(facturas, args.parte, args.partes)
    grupos = resumen_local(facturas, reg, args)
    con_nota = sum(1 for f in grupos["revisar"] if f.nota and retencion(f.nota) in f.revisar)
    log("")
    log(
        f"  Facturas en la carpeta{' (de esta ventana)' if args.partes > 1 else ''}: {len(facturas)}"
    )
    log(f"    - ya tienen su acuse (DESCARGAS o carpeta ENV):  {len(grupos['con_acuse'])}")
    log(f"    - enviadas antes, falta bajar el acuse:          {len(grupos['buscar_acuse'])}")
    log(f"    - rechazadas antes por el portal (no se repiten): {len(grupos['rechazadas'])}")
    log(f"    - para REVISAR (no se envian):                   {len(grupos['revisar'])}")
    if con_nota:
        log(f"        de esas, por la nota de su carpeta:          {con_nota}")
    log(f"    - listas para enviar:                            {len(grupos['enviar'])}")

    for f in grupos["revisar"]:
        detalle = "; ".join(f.revisar)
        previo = reg.ultimos.get(f.numero, {})
        if not (
            previo.get("Resultado") == R_REVISAR and previo.get("Detalle") == compacto(detalle, 900)
        ):
            reg.anotar(f, R_REVISAR, detalle=detalle)
    if grupos["revisar"]:
        log("")
        log("  Para REVISAR (renombre o complete y vuelva a correr el robot):")
        for f in grupos["revisar"][:25]:
            log(f"    {f.numero}  {f.donde}: {'; '.join(f.revisar)}")
        if len(grupos["revisar"]) > 25:
            log(f"    ... y {len(grupos['revisar']) - 25} mas: estan todas en {reg.ruta.name}")

    if args.modo == "revisar":
        log("")
        log(f"  Registro: {reg.ruta}")
        log("  Modo REVISAR CARPETAS: no se abrio el portal ni se envio nada.")
        return 0

    trabajo_acuse = list(grupos["buscar_acuse"])
    if args.modo == "acuses":
        trabajo_acuse += grupos["enviar"] + grupos["revisar"]
    pendientes = [] if args.modo == "acuses" else list(grupos["enviar"])
    if args.max:
        pendientes = pendientes[: args.max]
    if args.modo != "simulacro" and not trabajo_acuse and not pendientes:
        log("")
        log("  No hay facturas para enviar ni acuses por bajar: no abro el portal.")
        log(f"  Registro: {reg.ruta}")
        return 0
    if args.modo != "simulacro":
        try:
            descargas.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            log(f"[ERROR] No puedo crear la carpeta de los acuses: {descargas} ({e})")
            return 1

    por_que = tomar_ventana(salida, args.parte, args.partes)
    if por_que:
        log("")
        log(f"[ERROR] No arranco: {por_que}.")
        log("        Cada ventana lleva un numero distinto, y todas dicen el mismo numero")
        log("        de ventanas. Si esa otra ventana ya se cerro, vuelva a abrir el robot.")
        return 1

    from playwright.sync_api import sync_playwright

    perfil = salida / f"perfil_navegador_v{args.parte}"
    cuenta: dict[str, int] = {}
    errores_seguidos = 0
    t_trabajo = 0.0  # solo lo que tardan los envios: sin la entrada al portal ni el piloto
    hechas = 0
    with sync_playwright() as p:
        nav: dict = {"ctx": None, "veces": 0}

        def abrir_pagina():
            if nav["ctx"] is not None:
                try:
                    nav["ctx"].close()
                except Exception:
                    pass
            limpiar_descargas_del_perfil(perfil)
            nav["ctx"] = abrir_navegador(p, perfil, args)
            pg = nav["ctx"].pages[0] if nav["ctx"].pages else nav["ctx"].new_page()
            pg.on("dialog", lambda d: d.accept())
            return pg

        portal = Portal(abrir_pagina(), args.portal, salida, f"ventana_{args.parte}de{args.partes}")

        def revivir() -> bool:
            """Si el navegador se cerro (se cayo o lo cerraron), lo abre otra vez (hasta 3 veces)."""
            if not portal.cerrado() or nav["veces"] >= 3:
                return False
            nav["veces"] += 1
            log(
                f"  [!] El navegador se cerro. Lo vuelvo a abrir (vez {nav['veces']} de 3) y repito esa factura;"
            )
            log("      antes de mandarla la busco en el portal, para no mandarla dos veces.")
            portal.page = abrir_pagina()
            portal.ir("/tablero")
            portal.esperar_login()
            return True

        try:
            portal.ir("/tablero")
            portal.esperar_login()

            if args.modo == "simulacro":
                prueba = args.factura_prueba.upper()
                local = next((f for f in todas if f.numero == prueba), None)
                autoprueba(portal, args.factura_prueba, local)

            # 0) El Excel de Mis facturas: lo que no esta en el portal no se busca una por una.
            log("  Bajo el Excel de Mis facturas para la revision previa...")
            mis = actualizar_mis_facturas(portal, reg, args, salida)
            contar_excel(mis)

            # 1) Lo enviado antes sin acuse: se busca en el portal, no se reenvia.
            if args.modo == "simulacro":
                trabajo_acuse = []
            if args.modo == "acuses" and mis.confiable:
                antes = len(trabajo_acuse)
                trabajo_acuse = [
                    f
                    for f in trabajo_acuse
                    if f.numero in reg.enviadas or not mis.no_esta(f.numero)
                ]
                if antes > len(trabajo_acuse):
                    cuenta["NO ESTA EN EL PORTAL (segun el Excel)"] = antes - len(trabajo_acuse)
                    log(
                        f"  {antes - len(trabajo_acuse)} factura(s) no estan en el portal segun el"
                        " Excel: no se buscan."
                    )
            i = 0
            while i < len(trabajo_acuse):
                f = trabajo_acuse[i]
                i += 1
                log(f"  [acuse {i}/{len(trabajo_acuse)}] {f.numero}  {f.donde}")
                try:
                    r = solo_acuse(portal, reg, f)
                    if r == "NO_ESTA":
                        previo = reg.ultimos.get(f.numero, {}).get("Resultado", "")
                        if previo == R_ENVIANDO and args.modo != "acuses" and f.lista:
                            log(
                                "      no aparece en el portal: el envio anterior no alcanzo a salir. Va a la cola."
                            )
                            pendientes.insert(0, f)
                            continue
                        r = "NO ESTA EN EL PORTAL"
                        if args.modo != "acuses" or previo in BUSCAR_ACUSE:
                            reg.anotar(
                                f,
                                R_REVISAR,
                                detalle="se habia enviado pero el portal no la muestra",
                            )
                    cuenta[r] = cuenta.get(r, 0) + 1
                    log(f"      -> {r}")
                except Exception as e:  # noqa: BLE001 - se anota y se sigue
                    if revivir():
                        i -= 1
                        continue
                    cuenta[R_ERROR] = cuenta.get(R_ERROR, 0) + 1
                    detalle = str(e) if isinstance(e, CambioPortal) else f"{type(e).__name__}: {e}"
                    previo = reg.ultimos.get(f.numero, {}).get("Resultado", "")
                    if previo not in BUSCAR_ACUSE:
                        reg.anotar(f, R_ERROR, detalle=detalle)
                    log(f"      [!] {detalle[:200]}")
                    if portal.cerrado():
                        log(
                            "  [!] El navegador sigue cerrado: paro. Vuelva a correr el robot y sigue donde quedo."
                        )
                        break

            # 2) Las nuevas: piloto de 1 y luego el resto.
            if (
                args.modo in ("piloto", "masivo")
                and not hubo_piloto_hoy(reg)
                and args.modo == "masivo"
            ):
                log(
                    "  Hoy no hay un piloto bien en el registro: arranco con un piloto de 1 factura (G-31)."
                )
                args.modo = "piloto"
            lotes = paquetes(pendientes, args.por_env and args.modo != "piloto")
            if args.modo == "simulacro":
                lotes = lotes[:1]
            total = sum(len(x) for x in lotes)
            if lotes:
                log("")
                log(f"  A enviar en esta corrida: {total} factura(s) en {len(lotes)} envio(s).")
            k = 0
            while k < len(lotes):
                lote = lotes[k]
                k += 1
                nombres = ", ".join(f.numero for f in lote)
                log("")
                log(f"  [{hechas + 1}-{hechas + len(lote)}/{total}] {nombres}  ({lote[0].donde})")
                t0 = time.time()
                try:
                    if time.time() - mis.cuando > REFRESCAR_EXCEL_MIN * 60:
                        log("  Vuelvo a bajar el Excel de Mis facturas (cada 20 minutos)...")
                        mis = actualizar_mis_facturas(portal, reg, args, salida)
                        contar_excel(mis)
                    res = procesar_paquete(portal, reg, lote, args, mis)
                    todo_error = bool(res) and all(r == R_ERROR for r in res.values())
                    errores_seguidos = errores_seguidos + 1 if todo_error else 0
                except Exception as e:  # noqa: BLE001 - se anota y se sigue
                    if revivir():
                        k -= 1  # se repite ese envio; la busqueda previa evita mandarlo dos veces
                        continue
                    cap = portal.captura(f"{lote[0].numero}_error")
                    res = {}
                    detalle = str(e) if isinstance(e, CambioPortal) else f"{type(e).__name__}: {e}"
                    for f in lote:
                        reg.anotar(f, R_ERROR, detalle=f"{detalle} (foto: {cap})")
                        res[f.numero] = R_ERROR
                    errores_seguidos += 1
                    if not isinstance(e, CambioPortal):
                        log(traceback.format_exc(limit=3))
                hechas += len(lote)
                for f in lote:
                    r = res.get(f.numero, "?")
                    cuenta[r] = cuenta.get(r, 0) + 1
                    fila = reg.ultimos.get(f.numero, {})
                    extra = fila.get("Numero_radicacion") or fila.get("Detalle", "")[:140]
                    log(f"      {f.numero} -> {r}  {extra}")
                seg = time.time() - t0
                t_trabajo += seg
                prom = t_trabajo / max(hechas, 1)
                faltan = total - hechas
                log(
                    f"      ({seg:.0f} s; promedio {prom:.0f} s por factura; faltan {faltan}, unos {faltan * prom / 60:.0f} min)"
                )
                if portal.cerrado():
                    log("")
                    log(
                        "  [!] El navegador sigue cerrado: paro. Vuelva a correr el robot y sigue donde quedo."
                    )
                    break
                if errores_seguidos >= 3:
                    log("")
                    log("  [!] Tres errores seguidos: paro para no enredar nada.")
                    log(f"      Mandele a Claude las fotos de {portal.capturas} y el registro.")
                    break
                if args.modo == "piloto":
                    r = res.get(lote[0].numero, "")
                    log("")
                    if r == R_YA_RADICADA:
                        log(
                            "  Esa ya estaba radicada (no se envio nada): el piloto sigue con la siguiente."
                        )
                        continue
                    if r != R_RADICADA:
                        log(
                            f"  PILOTO: la factura quedo en '{r}'. Paro aqui: revise el registro y las fotos."
                        )
                        break
                    log(f"  PILOTO BIEN: {lote[0].numero} radicada y su acuse en {lote[0].acuse}")
                    log("  Abra ese PDF y revise que este bien.")
                    if not preguntar(
                        "  Sigo con las demas facturas? Escriba S y Enter (N para terminar):", args
                    ):
                        break
                    args.modo = "masivo"
                    restantes = [f for lote2 in lotes[k:] for f in lote2]
                    lotes = lotes[:k] + paquetes(restantes, args.por_env)
                if args.modo == "simulacro":
                    break
        except KeyboardInterrupt:
            log("")
            log("  [!] Lo paro usted (Ctrl+C). Lo hecho quedo anotado; al volver a correr sigue.")
        finally:
            try:
                nav["ctx"].close()
            except Exception:
                pass

    log("")
    log("=" * 72)
    log(f"  RESUMEN - {ahora()}")
    for k2, v in sorted(cuenta.items()):
        log(f"    {k2}: {v}")
    log(f"  Registro: {reg.ruta}")
    log("=" * 72)
    return 0


MENU = """
========================================================================
  ROBOT DE RADICACION COOSALUD - portal nuevo ctamedicas.coosalud.com
========================================================================
  [1] REVISAR CARPETAS - NO abre el portal. Cuenta las facturas y dice
      cuales estan listas y cuales hay que revisar. Es rapido.
  [2] SIMULACRO - NO envia nada. Entra al portal, prueba la busqueda y el
      acuse con HUS587764 y arma la primera factura sin enviarla.
  [3] PILOTO Y MASIVO, FACTURA POR FACTURA - SI ENVIA. Radica 1 factura,
      baja su acuse, le pregunta y sigue con las demas. Si hay carpetas
      con una nota en el nombre, antes le pregunta cuales van.
  [4] PILOTO Y MASIVO, UN ENVIO POR CARPETA ENV - SI ENVIA. Igual, pero
      despues del piloto manda juntas las facturas de cada ENV (mas rapido).
  [5] SOLO BAJAR ACUSES - NO envia nada. Baja el acuse de las que ya estan
      radicadas en el portal y todavia no lo tienen.
  [6] ORGANIZAR ACUSES - NO abre el portal. Copia cada acuse de
      COOSALUD\\DESCARGAS DE ACUSE a la carpeta de su ENV (al lado de IMG y
      RIPS). No borra ni pisa nada.
  [7] Salir

  Los acuses se bajan a COOSALUD\\DESCARGAS DE ACUSE.
"""


def menu(args) -> bool:
    print(MENU)
    modos = {
        "1": "revisar",
        "2": "simulacro",
        "3": "piloto",
        "4": "piloto",
        "5": "acuses",
        "6": "organizar",
    }
    while True:
        try:
            op = input("  Numero: ").strip()
        except EOFError:
            return False
        if op in modos:
            break
        if op == "7":
            return False
        print("  Escriba un numero del 1 al 7 y Enter.")
    args.modo = modos[op]
    args.por_env = op == "4"
    print("")
    print("  Pegue la ruta de la carpeta: un ENV, un gestor (KARIN, LILIANA, SOFIA,")
    print("  FACTURAS DEVUELTAS) o COOSALUD completo. Enter = COOSALUD completo:")
    ruta = input("  Carpeta: ").strip().strip('"')
    args.carpeta = ruta or CARPETA_DEF
    if args.modo in ("piloto", "acuses"):
        n = input("  En cuantas ventanas lo va a correr a la vez (1 a 4)? Enter = 1: ").strip()
        args.partes = int(n) if n.isdigit() and 1 <= int(n) <= 4 else 1
        if args.partes > 1:
            k = input(f"  Que numero es ESTA ventana (1 a {args.partes})? ").strip()
            args.parte = int(k) if k.isdigit() and 1 <= int(k) <= args.partes else 1
            if args.parte > 1 and args.modo == "piloto":
                args.modo = "masivo"  # el piloto lo hace la ventana 1
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Radicacion en el portal nuevo de COOSALUD, factura por factura."
    )
    ap.add_argument(
        "--modo", choices=["revisar", "simulacro", "piloto", "masivo", "acuses", "organizar"]
    )
    ap.add_argument("--carpeta", default=CARPETA_DEF, help="ENV, gestor o COOSALUD completo")
    ap.add_argument(
        "--acuses",
        default="",
        help="carpeta de los acuses (sin esto: COOSALUD\\DESCARGAS DE ACUSE)",
    )
    ap.add_argument(
        "--salida",
        default=SALIDA_DEF,
        help="carpeta del registro, las fotos y el perfil del navegador",
    )
    ap.add_argument(
        "--por-env", action="store_true", help="un envio por carpeta ENV (despues del piloto)"
    )
    ap.add_argument("--parte", type=int, default=1)
    ap.add_argument("--partes", type=int, default=1)
    ap.add_argument(
        "--espera", type=int, default=90, help="segundos que espera la validacion de cada envio"
    )
    ap.add_argument(
        "--max", type=int, default=0, help="enviar como maximo N facturas en esta corrida"
    )
    ap.add_argument(
        "--sin-revisar-portal",
        action="store_true",
        help="no buscar en Mis facturas antes de enviar",
    )
    ap.add_argument(
        "--enviar-sin-tipificar", action="store_true", help="subir tambien los PDF sin tipificar"
    )
    ap.add_argument("--reintentar-rechazadas", action="store_true")
    ap.add_argument("--factura-prueba", default=FACTURA_PRUEBA)
    ap.add_argument("--portal", default=PORTAL)
    ap.add_argument("--navegador", choices=["msedge", "chrome"], default=None)
    ap.add_argument("--chromium-ruta", default="")
    ap.add_argument("--sin-cabeza", action="store_true", help="solo para pruebas")
    ap.add_argument(
        "--si", action="store_true", help="contesta S a las preguntas (solo para pruebas)"
    )
    args = ap.parse_args(argv)
    if args.salida == SALIDA_DEF and not Path(SALIDA_DEF).parent.exists():
        # PC sin D:\USUARIO CARTERA\Documents: va a Documentos (como el robot de NUEVA EPS).
        args.salida = str(Path.home() / "Documents" / Path(SALIDA_DEF).name)
    if args.modo is None:
        if not menu(args):
            return SALIR
    if not (1 <= args.parte <= args.partes <= 4):
        log("[ERROR] --parte y --partes: de 1 a 4.")
        return 1
    try:
        return correr(args)
    except SystemExit as e:
        log(f"[ERROR] {e}")
        return 1
    except Exception as e:  # noqa: BLE001 - mejor un aviso claro que la pantalla de Python
        log(traceback.format_exc(limit=4))
        log(f"[ERROR] El robot se detuvo: {type(e).__name__}: {str(e)[:300]}")
        log("        Lo hecho quedo anotado en el registro: vuelva a correrlo y sigue donde")
        log("        quedo. Mandele a Claude este texto.")
        return 1
    finally:
        soltar_ventanas()


if __name__ == "__main__":
    sys.exit(main())
