"""Radicar facturas, paso 2: armar el paquete (04-11-2026, RF-10 y RF-09).

Yesid, 04-11-2026 (RF-10): «Carpeta por factura con el nombre del Anexo
Técnico 2», en `D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\<ENTIDAD>\\<fecha>`,
y «El radicador a mano por ahora, que el motor arme la lista».

Qué lleva la carpeta de cada factura LISTA (RF-09, el listado de Yesid del
04-11; desde el 17-11-2026 el ZIP se busca primero en Y:, ver más abajo):
- lo del ZIP de la factura: el que está en su carpeta de Y: o, si ahí no está,
  el de net22 (`pdf\\AAAA\\MM\\DD\\HUS…\\HUS….zip`). Trae el documento de la
  DIAN (`ad….xml`), la factura en PDF, el RIPS y el CUV (`RIPS_…`,
  `RIPS_CUV_…`) y, si lo trae, el PDX. Con los nombres que les pone
  Facturación: no se renombra nada;
- los soportes de la factura en Y: (HEV, EPI…). Solo se arman las LISTAS, y una
  factura con un nombre que no cumple el Anexo Técnico 2 no está LISTA (paso 1).
  Las copias del XML, el RIPS y el CUV que haya en Y: no se copian si el ZIP ya
  los trae: manda la del sistema de Facturación, y la lista lo dice.

Si un archivo de Y: se llama igual que uno del ZIP y no es idéntico, se guardan
los dos (el de Y: con «__de_Y» al final del nombre) y la factura sale con
«REVISAR» en la lista: nunca un archivo tapa a otro. Pasa, por ejemplo, con
`HUS571114.pdf`, que en el ZIP es la factura y en Y: puede ser la historia
clínica (MG-18).

Reglas duras:
- Solo se LEE de Y: y de net22; solo se ESCRIBE debajo de la carpeta de los
  paquetes. Si esa carpeta queda dentro de Y:, de net22 o de Z:, no se arma nada.
- Los nombres que vienen dentro de un ZIP se toman sin su ruta: un nombre como
  `..\\..\\x` no se sale de la carpeta de la factura.
- Se puede retomar: una factura que ya tiene su paquete armado no se vuelve a
  armar.
- Nada se envía: el radicador radica a mano (RF-10).

Lo que salió en la prueba y error del 10-11-2026 (Yesid, 11-11: «Sigue con
todos los arreglos»):
- Una factura con paquete armado, de hoy o de otro día, no se arma otra vez; la
  que el radicador ya marcó radicada, tampoco. Antes el paso 2 solo miraba la
  carpeta de hoy y al otro día armaba las mismas facturas en otra carpeta: el
  que trabajara con la carpeta del día radicaba dos veces. Para cuando
  Facturación corrigió algo está «volver a armar» (`de_nuevo`).
- Solo se arma la que está LISTA HOY: los 22 días hábiles se cuentan al día del
  armado, no al del informe (`rf.al_dia`).
- Lo que el motor anota de cada paquete ya no queda dentro de la carpeta de la
  factura (`_ARMADO.json`), que es la que el radicador sube: va en
  `<fecha>\\_MOTOR_NO_SUBIR\\<factura>.json`. Los paquetes armados antes se
  siguen leyendo donde están.
- La lista del día trae TODOS los paquetes de esa carpeta, no solo los del
  último armado: armar dos meses el mismo día ya no deja la lista con uno solo.
  «Qué mirar» lleva solo lo que hay que mirar.
- Hay un solo armado a la vez para todo el motor. Al que llega segundo se le
  dice quién está armando y para qué entidad (`Ocupado`); antes veía el avance
  y el resultado del otro como si fueran suyos.

17-11-2026, el primer recorrido con las carpetas de verdad. Yesid reescribió
la tarjeta del paso 2: «Una carpeta por factura LISTA, con lo del ZIP de:
("\\\\Prime\\radicacion_2026\\10. OCTUBRE 2026 - SOPORTES RADICACION" …) y los
soportes de: (las mismas carpetas de mes) en D:\\USUARIO
CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\<ENTIDAD>\\<fecha>. Primero, los
pilotos con la facturas falsas de todas las entidades». Con eso:
- **El ZIP de la factura sale primero de su carpeta de Y:** (el envío del
  ejemplo, ENV-237885, trae `HUS576677.zip` al lado de los soportes). Solo si
  ahí no está se busca el de net22 (RF-09), y lo anotado dice de dónde salió.
  Un ZIP de Y: cifrado o dañado no se abre: queda tal cual, con «REVISAR».
- **La carpeta de los paquetes** es la que él escribió (`RUTA_DEFECTO`). La de
  RF-10 (`…\\SIIFA\\RADICACION`) no tenía ningún paquete de verdad.
- **Los pilotos son de todas las entidades** de la ficha (RADICAR FACTURAS
  ENTIDADES): una factura falsa por entidad, `HUS99…`, cada una en
  `<ENTIDAD>\\<fecha>`, armada con el mismo código. Lo anotado de cada una
  dice `piloto`, y así sale en la lista y en el paso 3. Ninguna va a una
  entidad (RF-04).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Iterable, Optional

from app.core import carpetas_del_servidor
from app.services import net22_facturas as n22
from app.services import radicar_facturas as rf
from app.services.informe_radicacion_y import _es, clave_factura

logger = logging.getLogger("motor_glosas.armar_paquete")

#: La que escribió Yesid el 17-11-2026 en la tarjeta del paso 2.
RUTA_DEFECTO = r"D:\USUARIO CARTERA\Documents\PRUEBAS PILOTOS\RADICACION"
#: La de RF-10 (04-11-2026), hasta el 17-11. Nunca tuvo un paquete de verdad.
RUTA_RF10 = r"D:\USUARIO CARTERA\Documents\SIIFA\RADICACION"
#: El manifiesto viejo, dentro de la carpeta de la factura (hasta el 10-11-2026).
MANIFIESTO = "_ARMADO.json"
#: Donde van desde el 11-11-2026: al lado de las carpetas de las facturas.
CARPETA_DEL_MOTOR = "_MOTOR_NO_SUBIR"
PREFIJO_LISTA = "LISTA_PARA_RADICAR_"
#: Cuántas letras del nombre de la entidad van en el nombre de la lista.
TOPE_NOMBRE_EN_LA_LISTA = 45
_RE_DIA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TOPE_BYTES_FACTURA = 500 * 1024 * 1024
#: Las facturas falsas de los pilotos: «HUS99» y cinco números, uno por entidad.
#: Las de verdad van por las 570.000: ninguna empieza así.
PREFIJO_PILOTO = "HUS99"
NIT_HUS = "900006037"
ARMADA = "ARMADA"
YA_ESTABA = "YA ESTABA ARMADA"
REVISAR = "REVISAR"
#: Así empieza lo que deja anotado la validación de «Preparar paquete de
#: radicación» (`anotar`): en cada validación se cambia por lo nuevo.
NOTA_DE_VALIDACION = f"{REVISAR}: en la validación del paquete: "
#: Como sale en la lista la fila de una factura falsa.
PILOTO = "PILOTO"
_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_ADICIONALES = "archivosadicionales.zip"
ZIP_DE_Y = "ZIP de Y:"
ZIP_DE_NET22 = "ZIP de net22"
SUELTO_DE_Y = "Y:"
_ARCHIVOS_DEL_SISTEMA = {"thumbs.db", "desktop.ini", ".ds_store"}
# Lo electrónico: si el ZIP de net22 ya lo trae, la copia de Y: no se copia.
_ELECTRONICOS = {".xml", ".json"}


def carpeta_paquetes() -> Path:
    """Dónde se arman los paquetes: `RADICACION_PAQUETES_ROOT`, si no
    `config/radicacion_paquetes_root.txt`, si no la del 17-11-2026."""
    otra = (os.getenv("RADICACION_PAQUETES_ROOT") or "").strip()
    if otra:
        return Path(otra)
    ruta = Path(__file__).resolve().parents[2] / "config" / "radicacion_paquetes_root.txt"
    try:
        if ruta.is_file():
            for linea in ruta.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                valor = linea.strip().strip('"')
                if valor and not valor.startswith("#"):
                    return Path(valor)
    except OSError as e:
        # Antes se callaba (28-11-2026): los paquetes se armaban en la carpeta de siempre
        # sin decir que la configurada no se pudo leer.
        logger.warning(f"[PAQUETE] no se pudo leer {ruta.name} ({e}): se usa {RUTA_DEFECTO}")
    return Path(RUTA_DEFECTO)


def carpeta_de_soportes() -> str:
    """La carpeta de los soportes radicados (Y:), como la tiene este equipo: la
    del índice de soportes (`config/soportes_root.txt`). De sus carpetas de mes
    salen el ZIP y los soportes de cada factura. «» si no se sabe."""
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        # `.raiz`, no `.stats()`: esto se pide cada vez que se abre la pantalla, y
        # `stats()` le pregunta a la red si la carpeta existe.
        return str(get_indexer().raiz or "")
    except Exception:  # noqa: BLE001 — sin índice, la pantalla lo dice en palabras
        return ""


def sanitizar(nombre: str, defecto: str = "SIN_ENTIDAD") -> str:
    """Un nombre que Windows acepta como carpeta o archivo."""
    s = _INVALIDOS.sub("_", str(nombre or "")).strip().strip(".")
    s = re.sub(r"\s+", " ", s)[:80].strip()
    return s or defecto


def _norm(ruta: object) -> str:
    return str(ruta).replace("\\", "/").rstrip("/").lower()


def _raices_de_origen(raiz_net22: str) -> list[str]:
    """Las carpetas de donde solo se lee: Y:, net22 y Z:."""
    raices = [raiz_net22, r"\\Prime", "Y:", "Z:"]
    try:
        from app.services.soportes_autodiscovery_service import get_indexer

        raices.append(str(get_indexer().stats().get("raiz") or ""))
    except Exception as e:  # noqa: BLE001 — sin índice, quedan las de siempre
        # Se dice (28-11-2026): sin esa raíz, la guarda de «solo se lee» no la cuida.
        logger.warning(f"[PAQUETE] no se supo la raíz del índice de soportes: {e}")
    try:
        from app.services.informe_radicacion_y import carpeta_notificaciones

        raices.append(str(carpeta_notificaciones() or ""))
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[PAQUETE] no se supo la carpeta de notificaciones (Y:): {e}")
    return [r for r in raices if r]


def destino_seguro(destino: Path, raices: Iterable[str]) -> None:
    """Falla si la carpeta de los paquetes queda dentro de una de origen."""
    d = _norm(destino)
    for r in raices:
        rr = _norm(r)
        if rr and (d == rr or d.startswith(rr + "/")):
            raise ValueError(
                f"La carpeta de los paquetes ({destino}) queda dentro de una carpeta de "
                f"origen ({r}). Ahí no se escribe nada: cámbiela en "
                "config/radicacion_paquetes_root.txt."
            )


def _a_fecha(v) -> Optional[date]:
    return rf._a_fecha(v)


def _indice_mes(raiz: str, anio: int, mes: int, cache: dict) -> dict[str, Path]:
    """Las carpetas de factura de `pdf\\AAAA\\MM\\DD`: {clave: carpeta}. Se lee
    una sola vez por mes en cada armado."""
    k = (anio, mes)
    if k in cache:
        return cache[k]
    salida: dict[str, Path] = {}
    base = os.path.join(raiz, "pdf", f"{anio:04d}", f"{mes:02d}")
    try:
        with os.scandir(base) as dias:
            for d in sorted(dias, key=lambda e: e.name):
                if not (re.fullmatch(r"\d{1,2}", d.name) and d.is_dir(follow_symlinks=False)):
                    continue
                try:
                    with os.scandir(d.path) as it:
                        for e in it:
                            m = n22._RE_CARPETA_FACTURA.match(e.name)
                            if m and e.is_dir(follow_symlinks=False):
                                salida.setdefault(m.group(1), Path(e.path))
                except OSError as err:
                    # Antes se callaba (28-11-2026) y sus facturas salían «sin carpeta».
                    logger.warning(f"[PAQUETE] no se pudo leer {d.path}: {err}")
                    continue
    except FileNotFoundError:
        pass  # adorno: el mes sin carpeta no tiene facturas
    except OSError as err:
        logger.warning(f"[PAQUETE] no se pudo leer {base}: {err}")
    cache[k] = salida
    return salida


def _zip_de_la_carpeta(carpeta: Path) -> Optional[Path]:
    propio = carpeta / f"{carpeta.name}.zip"
    if propio.is_file():
        return propio
    try:
        for z in sorted(carpeta.glob("*.zip")):
            if z.name.lower() != _ADICIONALES:
                return z
    except OSError:
        return None
    return None


def buscar_zip_net22(
    raiz_net22: str, factura: str, fechas: Iterable, cache: Optional[dict] = None
) -> Optional[Path]:
    """El ZIP de la factura en `net22\\pdf`: en el mes de su fecha y, si no, en
    el siguiente (la carpeta del día puede ser la de expedición)."""
    if not raiz_net22:
        return None
    cache = {} if cache is None else cache
    clave = n22.clave(factura)
    if not clave:
        return None
    for f in (x for x in (_a_fecha(v) for v in fechas) if x):
        siguiente = (f.year + (f.month == 12), f.month % 12 + 1)
        for anio, mes in ((f.year, f.month), siguiente):
            carpeta = _indice_mes(raiz_net22, anio, mes, cache).get(clave)
            if carpeta:
                z = _zip_de_la_carpeta(carpeta)
                if z:
                    return z
    return None


def _huella(ruta: Path) -> str:
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def _nombre_libre(carpeta: Path, nombre: str) -> Path:
    base = Path(nombre)
    candidato = carpeta / f"{base.stem}__de_Y{base.suffix}"
    n = 2
    while candidato.exists():
        candidato = carpeta / f"{base.stem}__de_Y_{n}{base.suffix}"
        n += 1
    return candidato


# ── Lo que el motor anota de cada paquete (su manifiesto) ─────────────────


def _ruta_manifiesto(dia: Path, nombre: str) -> Path:
    return dia / CARPETA_DEL_MOTOR / f"{nombre}.json"


def _leer_json(ruta: Path) -> Optional[dict]:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return datos if isinstance(datos, dict) else None


def leer_manifiesto(dia: Path, nombre: str) -> Optional[dict]:
    """Lo anotado del paquete `nombre` de esa carpeta de día, o None si no está
    armado. Un paquete está armado si tiene su carpeta y su manifiesto: el de
    `_MOTOR_NO_SUBIR` o, en los armados hasta el 10-11-2026, el `_ARMADO.json`
    de adentro de la carpeta."""
    if not (dia / nombre).is_dir():
        return None
    return _leer_json(_ruta_manifiesto(dia, nombre)) or _leer_json(dia / nombre / MANIFIESTO)


#: Lo ya leído de cada carpeta de día: {ruta: (firma, nombres, claves)}. Una
#: carpeta de un día que ya pasó casi nunca cambia, y con meses de trabajo son
#: miles: sin esto, cada vez que se abre el paso 1 habría que listarlas todas.
_DIAS_LEIDOS: dict[str, tuple[tuple[int, int], list[str], frozenset[str]]] = {}
_DIAS_LOCK = threading.Lock()
#: Una carpeta tocada hace menos de esto no se guarda: el reloj de Windows
#: avanza de a 15 ms y dos cambios seguidos pueden quedar con la misma hora.
_RECIEN = 3.0


def _firma_del_dia(dia: Path) -> Optional[tuple[int, int]]:
    try:
        suya = dia.stat().st_mtime_ns
    except OSError:
        return None
    try:
        del_motor = (dia / CARPETA_DEL_MOTOR).stat().st_mtime_ns
    except OSError:
        del_motor = 0
    return suya, del_motor


def _listar_armados(dia: Path) -> list[str]:
    carpetas: set[str] = set()
    try:
        with os.scandir(dia) as it:
            for e in it:
                if (
                    e.is_dir(follow_symlinks=False)
                    and e.name != CARPETA_DEL_MOTOR
                    and not e.name.endswith(".armando")
                ):
                    carpetas.add(e.name)
    except OSError:
        return []
    nuevos: set[str] = set()
    try:
        with os.scandir(dia / CARPETA_DEL_MOTOR) as it:
            nuevos = {e.name[:-5] for e in it if e.name.endswith(".json")}
    except OSError:
        pass  # adorno: si la carpeta del motor de ese día no existe, no hay armados nuevos
    viejos = {n for n in carpetas - nuevos if (dia / n / MANIFIESTO).is_file()}
    return sorted((carpetas & nuevos) | viejos)


def _armados_del_dia(dia: Path) -> tuple[list[str], frozenset[str]]:
    """Las carpetas de factura armadas de ese día y las claves de sus facturas,
    sin abrir ningún archivo (solo los nombres): así el paso 1 puede preguntar
    por miles de facturas. Si la carpeta no cambió desde la última vez, no se
    vuelve a listar."""
    firma = _firma_del_dia(dia)
    if firma is None:
        return [], frozenset()
    llave = str(dia)
    with _DIAS_LOCK:
        guardado = _DIAS_LEIDOS.get(llave)
    if guardado and guardado[0] == firma:
        return guardado[1], guardado[2]
    nombres = _listar_armados(dia)
    claves = frozenset(c for c in (clave_factura(n) for n in nombres) if c)
    if time.time() - max(firma) / 1e9 > _RECIEN and _firma_del_dia(dia) == firma:
        with _DIAS_LOCK:
            _DIAS_LEIDOS[llave] = (firma, nombres, claves)
    return nombres, claves


def _nombres_armados(dia: Path) -> list[str]:
    return _armados_del_dia(dia)[0]


def clave_carpeta(nombre: str) -> str:
    """Para comparar el nombre de una entidad con el de su carpeta de paquetes."""
    return rf._clave(sanitizar(nombre))


class Paquetes:
    """Las carpetas de los paquetes armados, leídas una sola vez por consulta.

    `alias`: los nombres viejos de cada entidad (el de la carpeta de Y: o el del
    DGH, con los que se armó antes del 11-11-2026): `{nombre viejo: nombre de
    hoy}`. Con ellos se encuentra lo que quedó armado en la carpeta del nombre
    viejo. Nunca se mira la carpeta PILOTO, la del piloto único de antes del
    17-11-2026. Los pilotos de ahora están en la carpeta de cada entidad, y
    lo anotado de cada uno dice `piloto`: así salen marcados en el paso 3."""

    def __init__(self, base: Optional[Path] = None, alias: Optional[dict] = None):
        self.base = base or carpeta_paquetes()
        self._viejos: dict[str, set[str]] = {}
        for viejo, unico in (alias or {}).items():
            self._viejos.setdefault(rf._clave(unico), set()).add(clave_carpeta(viejo))
        self._indice: Optional[dict[str, list[Path]]] = None

    def _carpetas(self) -> dict[str, list[Path]]:
        if self._indice is None:
            self._indice = {}
            try:
                with os.scandir(self.base) as it:
                    nombres = sorted(e.name for e in it if e.is_dir())
            except OSError:
                nombres = []
            for nombre in nombres:
                if nombre.upper() != "PILOTO":
                    self._indice.setdefault(clave_carpeta(nombre), []).append(self.base / nombre)
        return self._indice

    def carpetas_de(self, entidad: str) -> list[Path]:
        """Las carpetas de esa entidad: primero la de su nombre de hoy."""
        if not (entidad or "").strip() or sanitizar(entidad).upper() == "PILOTO":
            return []
        propia = self.base / sanitizar(entidad)
        buscadas = [clave_carpeta(entidad), *sorted(self._viejos.get(rf._clave(entidad), ()))]
        salida: list[Path] = []
        for clave in dict.fromkeys(buscadas):
            for carpeta in self._carpetas().get(clave, []):
                if carpeta not in salida:
                    salida.append(carpeta)
        return sorted(salida, key=lambda c: (c != propia, c.name))

    def dias_de(self, entidad: str) -> list[Path]:
        """Las carpetas de fecha de esa entidad, de la más vieja a la más nueva."""
        dias: list[Path] = []
        for carpeta in self.carpetas_de(entidad):
            try:
                with os.scandir(carpeta) as it:
                    dias += [carpeta / e.name for e in it if _RE_DIA.match(e.name) and e.is_dir()]
            except FileNotFoundError:
                continue  # adorno: la carpeta de la entidad todavía no existe
            except OSError as err:
                # Antes se callaba (28-11-2026) y sus días no salían.
                logger.warning(f"[PAQUETE] no se pudo leer {carpeta}: {err}")
                continue
        return sorted(dias, key=lambda d: (d.name, str(d)))

    def armadas(self, entidad: str) -> dict[str, str]:
        """{clave de la factura: fecha de su último armado}, mirando solo los
        nombres de las carpetas. Para el paso 1 y para no armar dos veces."""
        salida: dict[str, str] = {}
        for dia in self.dias_de(entidad):
            salida.update(dict.fromkeys(_armados_del_dia(dia)[1], dia.name))
        return salida

    def paquetes_armados(self, entidad: str) -> list[dict]:
        """Los paquetes armados de esa entidad, uno por factura: si una factura
        se armó dos veces (en dos días), el más nuevo."""
        por_clave: dict[str, dict] = {}
        for dia in self.dias_de(entidad):
            for m in paquetes_del_dia(dia):
                clave = clave_factura(m["factura"])
                if not clave:
                    continue
                por_clave[clave] = {
                    "factura": m["factura"],
                    "clave": clave,
                    "valor": m.get("valor"),
                    "f_factura": str(m.get("f_factura") or "")[:10] or None,
                    "armado": dia.name,
                    "paquete": f"{dia.name}\\{m['_nombre']}",
                    # La carpeta de la entidad donde está (puede ser la del nombre viejo).
                    "carpeta_entidad": dia.parent.name,
                    "estado_paquete": str(m.get("estado") or ARMADA),
                    "n_archivos": len(m.get("archivos") or []),
                    "revisar": para_revisar(m),
                    # La factura falsa de un piloto (17-11-2026): no se sube a nadie.
                    "piloto": es_piloto(m),
                }
        return list(por_clave.values())

    def lista_de(self, entidad: str) -> Optional[Path]:
        """La lista para el radicador más nueva de esa entidad, leída de su
        carpeta (10-11-2026): antes se bajaba «la del último armado» de todo el
        motor, que podía ser la de otra entidad, y se perdía al reiniciar."""
        for dia in reversed(self.dias_de(entidad)):
            try:
                listas = sorted(
                    p
                    for p in dia.glob(f"{PREFIJO_LISTA}*.xlsx")
                    if p.is_file() and not p.name.endswith(".tmp.xlsx")
                )
            except OSError as err:
                # Se dice (28-11-2026): si no, salía callada la lista de un día anterior.
                logger.warning(
                    f"[PAQUETE] no se pudo leer {dia}: {err}; se busca en el día anterior"
                )
                continue
            if listas:
                return listas[-1]
        return None


def carpetas_de(
    entidad: str, base: Optional[Path] = None, alias: Optional[dict] = None
) -> list[Path]:
    return Paquetes(base, alias).carpetas_de(entidad)


def armadas(
    entidad: str, base: Optional[Path] = None, alias: Optional[dict] = None
) -> dict[str, str]:
    return Paquetes(base, alias).armadas(entidad)


def paquetes_del_dia(dia: Path) -> list[dict]:
    """Lo anotado de cada paquete de esa carpeta de día, por orden de factura."""
    salida = []
    for nombre in _nombres_armados(dia):
        m = leer_manifiesto(dia, nombre)
        if m is None:
            continue
        salida.append(
            m
            | {
                "factura": str(m.get("factura") or nombre),
                "carpeta": str(dia / nombre),
                "_dia": dia.name,
                "_nombre": nombre,
            }
        )
    return salida


def para_revisar(manifiesto: dict) -> list[str]:
    """Lo que hay que mirar de un paquete antes de radicarlo: lo que faltó y
    las notas que dicen «REVISAR». Lo demás (lo que no se copió de Y: porque el
    ZIP ya lo trae) es lo normal y no va aquí."""
    return [str(x) for x in manifiesto.get("faltantes") or []] + [
        str(x) for x in manifiesto.get("notas") or [] if str(x).startswith(REVISAR)
    ]


def _guardar_manifiesto(dia: Path, nombre: str, manifiesto: dict) -> None:
    """Escribe lo anotado de un paquete, de un solo golpe."""
    anotado = _ruta_manifiesto(dia, nombre)
    anotado.parent.mkdir(parents=True, exist_ok=True)
    provisional = anotado.with_suffix(".tmp")
    provisional.write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    provisional.replace(anotado)


def anotar(
    dia: Path,
    nombre: str,
    renombres: Iterable[dict] = (),
    quitados: Iterable[tuple[str, str]] = (),
    dejados_fuera: Iterable[dict] = (),
    validacion: Optional[dict] = None,
    pendiente_de_la_validacion: Iterable[str] = (),
) -> Optional[dict]:
    """Deja en lo anotado de un paquete lo que le cambió «Preparar paquete de
    radicación» (17-11-2026, `paquete_radicacion`), para que lo anotado siga
    diciendo lo que hay en la carpeta y el paso 3 muestre lo que quedó pendiente:

    - `renombres` (antes, despues, por_que): archivos de la copia a los que se
      les corrigió el nombre. Queda el nombre con que se copió (`antes`);
    - `quitados` (nombre, motivo): archivos que se sacaron de la copia;
    - `dejados_fuera`: archivos de Y: que no se copiaron, con su motivo;
    - `validacion`: cómo salió, y `pendiente_de_la_validacion`, lo que hay que
      mirar. Lo de la validación anterior se cambia por lo de esta.

    Devuelve lo anotado, o None si el paquete no está armado."""
    m = leer_manifiesto(dia, nombre)
    if m is None:
        return None
    archivos = [dict(a) for a in m.get("archivos") or []]
    por_nombre = {str(a.get("nombre")): a for a in archivos}
    for c in renombres:
        a = por_nombre.pop(c["antes"], None)
        if a is None:
            continue  # lo agregó alguien a mano: no está anotado
        a.setdefault("antes", c["antes"])
        a["nombre"] = c["despues"]
        a["cambio"] = " ".join(x for x in (a.get("cambio"), c.get("por_que")) if x)
        por_nombre[c["despues"]] = a
    omitidos = [dict(o) for o in m.get("omitidos") or []]
    for nombre_archivo, motivo in quitados:
        a = por_nombre.pop(nombre_archivo, None)
        if a is None:
            continue
        archivos = [x for x in archivos if x is not a]
        omitidos.append(
            {
                "nombre": a.get("antes") or nombre_archivo,
                "origen": a.get("origen", ""),
                "motivo": motivo,
                "de": a.get("de", ""),
            }
        )
    omitidos += [dict(o) for o in dejados_fuera]
    notas = [str(n) for n in m.get("notas") or []]
    if validacion is not None:
        notas = [n for n in notas if not n.startswith(NOTA_DE_VALIDACION)]
        notas += [NOTA_DE_VALIDACION + str(p) for p in pendiente_de_la_validacion]
        m["validacion"] = validacion
    m.update(archivos=archivos, omitidos=omitidos, notas=notas)
    if m.get("estado") in (ARMADA, REVISAR):
        m["estado"] = REVISAR if para_revisar(m) else ARMADA
    _guardar_manifiesto(dia, nombre, m)
    return m


def paquetes_armados(
    entidad: str, base: Optional[Path] = None, alias: Optional[dict] = None
) -> list[dict]:
    """Los paquetes que el paso 2 dejó armados para esa entidad, uno por factura.
    El de la factura falsa trae `piloto`: se puede marcar para medir el paso,
    pero nunca se sube a una entidad (RF-04)."""
    return Paquetes(base, alias).paquetes_armados(entidad)


def lista_de(
    entidad: str, base: Optional[Path] = None, alias: Optional[dict] = None
) -> Optional[Path]:
    return Paquetes(base, alias).lista_de(entidad)


def _quitar_paquete(dia: Path, nombre: str) -> None:
    """Borra un paquete de la carpeta de los paquetes, para armarlo otra vez."""
    carpeta = dia / nombre
    if carpeta.exists():
        shutil.rmtree(carpeta)
    _ruta_manifiesto(dia, nombre).unlink(missing_ok=True)


def _zips_de_y(fila: dict) -> list[Path]:
    """Los comprimidos de la factura que están en su carpeta de Y: (17-11-2026).
    El `ArchivosAdicionales.zip` de net22 no es uno de ellos."""
    salida = [
        Path(r)
        for r in fila.get("archivos") or []
        if str(r).lower().endswith(".zip") and Path(r).name.lower() != _ADICIONALES
    ]
    return sorted(salida, key=lambda z: z.name.lower())


def _que_y_deje_mirar(fila: dict) -> None:
    """Lanza `SinServidor` si el sistema no deja mirar alguna de las carpetas
    de Y: de donde salen los archivos de la factura.

    18-11-2026: con el servidor sin contestar, el paquete se armaba vacío, se
    ponía encima del que ya había y quedaba anotado como «ya armado». Una
    carpeta que sencillamente no existe no cuenta: eso lo dice cada archivo."""
    carpetas = sorted({os.path.dirname(str(r)) for r in fila.get("archivos") or [] if r})
    dicho = carpetas_del_servidor.lo_que_impide_mirar(carpetas)
    if dicho:
        raise carpetas_del_servidor.SinServidor(
            "El motor no alcanza la carpeta de esta factura en el servidor de soportes. "
            f"{dicho} No se armó su paquete: si ya tenía uno, quedó como estaba.",
            dicho,
        )


def armar_factura(
    fila: dict, destino_dia: Path, raiz_net22: str, cache: dict, de_nuevo: bool = False
) -> dict:
    """Arma la carpeta de una factura. Devuelve qué se copió, de dónde y qué
    faltó. No toca nada fuera de `destino_dia`. Con `de_nuevo`, la que ya
    estaba armada en esa carpeta se arma otra vez.

    El ZIP de la factura se toma de su carpeta de Y: y, si ahí no está, de
    net22 (17-11-2026).

    Si el sistema no deja mirar la carpeta de la factura en Y: (el servidor no
    contesta), no se arma nada y lanza `carpetas_del_servidor.SinServidor`: el
    paquete que hubiera queda como estaba (18-11-2026)."""
    factura = str(fila.get("factura") or "")
    nombre = sanitizar(factura, "SIN_NUMERO")
    final = destino_dia / nombre
    base = {
        "factura": factura,
        "entidad": fila.get("entidad", ""),
        "mes": fila.get("mes", ""),
        "valor": fila.get("valor"),
        "f_factura": fila.get("f_factura"),
        # P-184: de qué envío es (en Y: y en el DGH el trabajo va por envío).
        "envio": fila.get("envio", ""),
        "carpeta": str(final),
    }
    if fila.get("piloto"):
        base["piloto"] = True
    previo = None if de_nuevo else leer_manifiesto(destino_dia, nombre)
    if previo is not None:
        return base | {
            "estado": YA_ESTABA,
            "estado_paquete": str(previo.get("estado") or ARMADA),
            "archivos": previo.get("archivos", []),
            "faltantes": previo.get("faltantes", []),
            "notas": previo.get("notas", []),
            "omitidos": previo.get("omitidos", []),
        }
    _que_y_deje_mirar(fila)
    temporal = destino_dia / f"{nombre}.armando"
    if temporal.exists():
        shutil.rmtree(temporal)
    temporal.mkdir(parents=True)
    #: Lo de Y: que no se pudo leer. Si lo hay, antes de dejar el paquete se
    #: vuelve a preguntar si el servidor sigue contestando.
    fallo_de_y = False
    archivos: list[dict] = []
    faltantes: list[str] = []
    notas: list[str] = []
    omitidos: list[dict] = []
    total = 0
    tipos_del_zip: set[str] = set()

    def sacar(zip_ruta: Path, origen: str) -> str:
        """Saca lo de un ZIP a la carpeta de la factura. Devuelve «» si se pudo,
        o por qué no se abrió. Nunca un archivo tapa a otro."""
        nonlocal total
        try:
            with zipfile.ZipFile(zip_ruta) as z:
                miembros = [i for i in z.infolist() if not i.is_dir()]
                if any(i.flag_bits & 0x1 for i in miembros):
                    return "está cifrado"
                vistos: set[str] = set()
                for info in miembros:
                    nombre_zip = os.path.basename(info.filename.replace("\\", "/"))
                    if not nombre_zip or nombre_zip.lower() in _ARCHIVOS_DEL_SISTEMA:
                        continue
                    if total + info.file_size > TOPE_BYTES_FACTURA:
                        faltantes.append(f"{nombre_zip}: pasa el tope de 500 MB por factura")
                        continue
                    destino = temporal / sanitizar(nombre_zip, "archivo")
                    if destino.name.lower() in vistos:
                        motivo = "el ZIP lo trae dos veces; quedó uno"
                        notas.append(f"{nombre_zip}: {motivo}")
                        omitidos.append({"nombre": nombre_zip, "origen": origen, "motivo": motivo})
                        continue
                    vistos.add(destino.name.lower())
                    if destino.exists():
                        # Lo dejó otro ZIP de la misma factura: se comparan.
                        provisional = temporal / f"{destino.name}.sacando"
                        with z.open(info) as entrada, open(provisional, "wb") as salida:
                            shutil.copyfileobj(entrada, salida)
                        if provisional.stat().st_size == destino.stat().st_size and _huella(
                            provisional
                        ) == _huella(destino):
                            provisional.unlink()
                            motivo = "igual al de otro ZIP de la factura; quedó uno"
                            notas.append(f"{nombre_zip} ({zip_ruta.name}): {motivo}")
                            omitidos.append(
                                {"nombre": nombre_zip, "origen": origen, "motivo": motivo}
                            )
                            continue
                        libre = _nombre_libre(temporal, destino.name)
                        provisional.rename(libre)
                        notas.append(
                            f"{REVISAR}: {nombre_zip} viene en dos ZIP de la factura con "
                            f"distinto contenido; el de {zip_ruta.name} quedó como {libre.name}"
                        )
                        destino = libre
                    else:
                        with z.open(info) as entrada, open(destino, "wb") as salida:
                            shutil.copyfileobj(entrada, salida)
                    total += info.file_size
                    tipos_del_zip.add(Path(nombre_zip).suffix.lower())
                    archivos.append(
                        {
                            "nombre": destino.name,
                            "origen": origen,
                            "bytes": info.file_size,
                            # De dónde salió, para el índice del paquete (17-11-2026).
                            "de": f"{zip_ruta} » {info.filename}",
                        }
                    )
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, ValueError) as e:
            return f"no se pudo leer ({e})"
        return ""

    # 1. El ZIP que está en la carpeta de la factura en Y:.
    abiertos: set[str] = set()
    sin_abrir: dict[str, str] = {}
    for z_y in _zips_de_y(fila):
        problema = sacar(z_y, ZIP_DE_Y)
        if problema:
            sin_abrir[str(z_y)] = problema
            fallo_de_y = True
        else:
            abiertos.add(str(z_y))
    # 2. Si en Y: no estaba (o no se pudo abrir), el de net22.
    zip_ruta = None
    if not abiertos:
        zip_ruta = buscar_zip_net22(raiz_net22, factura, [fila.get("f_factura")], cache)
        if zip_ruta is None:
            faltantes.append(
                "no se encontró el ZIP de la factura, ni en su carpeta de Y: ni en net22\\pdf: "
                "la factura, el RIPS y el CUV salen solo de lo que haya suelto en Y:"
            )
        else:
            problema = sacar(zip_ruta, ZIP_DE_NET22)
            if problema:
                faltantes.append(f"el ZIP de net22 {problema}")
    zip_origen = "Y:" if abiertos else ("net22" if zip_ruta else None)
    del_zip = "ZIP de Y:" if abiertos else "ZIP de net22"

    # 3. Lo suelto de la carpeta de la factura en Y:.
    for ruta in fila.get("archivos") or []:
        p = Path(ruta)
        if str(ruta) in abiertos:
            continue  # ya se sacó lo de adentro
        if p.name.lower() in _ARCHIVOS_DEL_SISTEMA or p.name.startswith("~$"):
            continue
        sufijo = p.suffix.lower()
        # Solo con el ZIP de net22 (04-11-2026): manda la copia del sistema de
        # Facturación. Con el ZIP de Y:, lo suelto se compara por su nombre.
        if zip_origen == "net22" and sufijo in _ELECTRONICOS and sufijo in tipos_del_zip:
            motivo = "no se copió; el ZIP de net22 ya trae lo de la DIAN, el RIPS y el CUV"
            notas.append(f"{p.name} (Y:): {motivo}")
            omitidos.append({"nombre": p.name, "origen": SUELTO_DE_Y, "motivo": motivo})
            continue
        destino = temporal / sanitizar(p.name, "archivo")
        try:
            if destino.exists():
                if p.stat().st_size == destino.stat().st_size and _huella(p) == _huella(destino):
                    motivo = f"igual al del {del_zip}; quedó uno"
                    notas.append(f"{p.name} (Y:): {motivo}")
                    omitidos.append({"nombre": p.name, "origen": SUELTO_DE_Y, "motivo": motivo})
                    continue
                destino = _nombre_libre(temporal, destino.name)
                notas.append(
                    f"{REVISAR}: {p.name} viene en el {del_zip} y "
                    + ("suelto " if abiertos else "")
                    + f"en Y: con distinto contenido; el de Y: quedó como {destino.name}"
                )
            tamano = p.stat().st_size
            if total + tamano > TOPE_BYTES_FACTURA:
                faltantes.append(f"{p.name}: pasa el tope de 500 MB por factura")
                continue
            shutil.copy2(p, destino)
            total += tamano
            archivos.append(
                {"nombre": destino.name, "origen": SUELTO_DE_Y, "bytes": tamano, "de": str(p)}
            )
            if str(ruta) in sin_abrir:
                notas.append(
                    f"{REVISAR}: {p.name} (Y:) {sin_abrir[str(ruta)]}: quedó tal cual, "
                    "sin sacar lo de adentro"
                )
        except OSError as e:
            faltantes.append(f"{p.name}: no se pudo copiar de Y: ({e.strerror or e})")
            fallo_de_y = True

    if fallo_de_y:
        # ¿Fue un archivo, o el servidor dejó de contestar a la mitad? Si fue el
        # servidor, lo copiado a medias no reemplaza al paquete que había.
        try:
            _que_y_deje_mirar(fila)
        except carpetas_del_servidor.SinServidor:
            shutil.rmtree(temporal, ignore_errors=True)
            raise

    estado = REVISAR if (faltantes or any(n.startswith(REVISAR) for n in notas)) else ARMADA
    manifiesto = base | {
        "estado": estado,
        "armado_en": datetime.now().isoformat(timespec="seconds"),
        # De dónde salió el ZIP: «Y:», «net22» o None (no se encontró).
        "zip_origen": zip_origen,
        "zip_net22": zip_ruta.name if zip_ruta else None,
        "zips_de_y": sorted(Path(z).name for z in abiertos),
        "archivos": archivos,
        "faltantes": faltantes,
        "notas": notas,
        "omitidos": omitidos,
    }
    # Primero la carpeta completa y después lo anotado: si se corta en la mitad,
    # la carpeta queda sin su anotación y la próxima vez se arma de nuevo.
    _quitar_paquete(destino_dia, nombre)
    temporal.rename(final)
    _guardar_manifiesto(destino_dia, nombre, manifiesto)
    return manifiesto


def _de_donde_el_zip(manifiesto: dict) -> str:
    """«Y:», «net22» o «» (no se encontró). En los paquetes armados antes del
    17-11-2026 no quedó anotado: se saca de sus archivos."""
    origen = manifiesto.get("zip_origen")
    if origen:
        return str(origen)
    origenes = {a.get("origen") for a in manifiesto.get("archivos") or []}
    if ZIP_DE_Y in origenes:
        return "Y:"
    return "net22" if ZIP_DE_NET22 in origenes else ""


def escribir_lista(
    destino_dia: Path,
    entidad: str,
    mes: str,
    resultados: list[dict],
    generado_en: Optional[str] = None,
    piloto: bool = False,
) -> Path:
    """La lista para el radicador (RF-10: «que el motor arme la lista»).

    `resultados` son los paquetes de esa carpeta de día (lo anotado de cada
    uno). Con `mes` vacío el título no nombra un mes: la carpeta puede tener
    paquetes de varios, y cada fila dice el suyo.

    10-11-2026: «Qué mirar» lleva solo lo que hay que mirar. Antes traía, en
    TODAS las facturas, tres renglones de «no se copió; el ZIP de net22 ya trae
    lo de la DIAN…», que es lo normal, y el aviso de verdad quedaba en la mitad.
    Eso ahora va en la hoja ARCHIVOS, archivo por archivo."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    # El nombre de la entidad, recortado: con los más largos de la ficha (79
    # letras) y la carpeta del 17-11-2026, la ruta completa pasaba de las 260
    # letras que Windows acepta y la lista no se podía guardar.
    corto = sanitizar(sanitizar(entidad)[:TOPE_NOMBRE_EN_LA_LISTA])
    nombre = f"{PREFIJO_LISTA}{corto}_{destino_dia.name}.xlsx".replace(" ", "_")
    ruta = destino_dia / nombre
    libro = Workbook()
    hoja = libro.active
    hoja.title = "LISTA"
    titulo = (
        f"Lista para radicar · {entidad}"
        + (f" · {rf.mes_texto(mes)}" if mes else "")
        + f" · armada el {destino_dia.name}"
    )
    if piloto:
        titulo = "PILOTO — FACTURA FALSA, NO SE RADICA · " + titulo
    hoja.append([titulo])
    hoja["A1"].font = Font(bold=True, size=13, color="B91C1C" if piloto else "1F2937")
    hoja.append(
        [
            "Cada carpeta lleva lo del ZIP de la factura (la factura, el documento de la DIAN, el "
            "RIPS y el CUV) y sus soportes de Y:. El ZIP se toma de la carpeta de la factura en Y: "
            "y, si ahí no está, de net22: «El ZIP salió de» dice de dónde. Las filas con REVISAR "
            "tienen algo que mirar antes de radicar: «Qué mirar» dice qué. El radicador sube cada "
            "carpeta a la entidad, a mano (RF-10). Las filas PILOTO son facturas falsas: no se "
            "suben a ninguna entidad."
        ]
    )
    cab = [
        "N°",
        "Factura",
        "Envío",
        "Estado",
        "Valor",
        "Fecha de la factura",
        "Archivos",
        "Del ZIP",
        "Sueltos de Y:",
        "Qué mirar",
        "Carpeta",
        "Mes",
        "El ZIP salió de",
    ]
    hoja.append(cab)
    for c in hoja[3]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E79")
    for i, r in enumerate(resultados, 1):
        arch = r.get("archivos", [])
        mirar = [x.removeprefix(f"{REVISAR}:").strip() for x in para_revisar(r)]
        # El estado es el del paquete, no el de este armado: el que ya estaba
        # armado y tenía algo que mirar sigue diciendo REVISAR.
        estado = r.get("estado_paquete") or r.get("estado") or ARMADA
        if mirar or estado == YA_ESTABA:
            estado = REVISAR if mirar else ARMADA
        falsa = es_piloto(r)
        if falsa:
            estado = PILOTO
            mirar = ["FACTURA FALSA DEL PILOTO: no se sube a ninguna entidad (RF-04)", *mirar]
        hoja.append(
            [
                i,
                r.get("factura"),
                r.get("envio") or None,
                estado,
                r.get("valor"),
                r.get("f_factura"),
                len(arch),
                sum(1 for a in arch if a.get("origen") in (ZIP_DE_Y, ZIP_DE_NET22)),
                sum(1 for a in arch if a.get("origen") == SUELTO_DE_Y),
                "; ".join(mirar),
                Path(r.get("carpeta", "")).name,
                rf.mes_texto(r["mes"]) if r.get("mes") else "",
                _de_donde_el_zip(r),
            ]
        )
        if estado == REVISAR:
            hoja.cell(row=hoja.max_row, column=4).fill = PatternFill("solid", fgColor="FDE9D9")
        elif falsa:
            hoja.cell(row=hoja.max_row, column=4).fill = PatternFill("solid", fgColor="FEE2E2")
    for col, ancho in zip("ABCDEFGHIJKLM", (5, 16, 12, 12, 14, 14, 9, 10, 13, 70, 18, 18, 16)):
        hoja.column_dimensions[col].width = ancho
    for fila in hoja.iter_rows(min_row=4):
        fila[9].alignment = Alignment(wrap_text=True, vertical="top")
    detalle = libro.create_sheet("ARCHIVOS")
    detalle.append(["Factura", "Archivo", "De dónde salió", "Tamaño (bytes)", "Qué pasó"])
    for r in resultados:
        for a in r.get("archivos", []):
            detalle.append(
                [r.get("factura"), a.get("nombre"), a.get("origen"), a.get("bytes"), "Copiado"]
            )
        omitidos = r.get("omitidos")
        if omitidos is None:
            # Un paquete armado antes del 11-11-2026: sus notas, tal como quedaron.
            omitidos = [
                {"nombre": "", "origen": "", "motivo": str(n)}
                for n in r.get("notas") or []
                if not str(n).startswith(REVISAR)
            ]
        for o in omitidos:
            detalle.append(
                [
                    r.get("factura"),
                    o.get("nombre") or None,
                    o.get("origen") or None,
                    None,
                    "No va en la carpeta: " + str(o.get("motivo") or ""),
                ]
            )
    for col, ancho in zip("ABCDE", (16, 46, 16, 14, 80)):
        detalle.column_dimensions[col].width = ancho
    leame = libro.create_sheet("LEAME")
    for linea in (
        "Qué es: la lista de los paquetes que armó el Motor de Glosas para radicar facturas (paso 2 de «Radicar facturas nuevas»).",
        f"De dónde sale: las facturas LISTAS del informe de Y: del {generado_en or '—'}; de cada una, lo del ZIP que "
        "está en su carpeta de Y: (o, si ahí no está, el de net22: pdf\\AAAA\\MM\\DD\\HUS…) y sus soportes de Y:. "
        "El paso 2 no renombra nada. En un paquete preparado desde «Radicación y plazos» puede "
        f"haber nombres corregidos: su validación (carpeta «{CARPETA_DEL_MOTOR}») dice cuáles.",
        f"Qué trae: todos los paquetes de la carpeta del {destino_dia.name}, así se hayan armado en varias tandas.",
        "Cómo se usa: el radicador sube cada carpeta a la entidad, a mano (RF-10). Lo que diga REVISAR se mira antes: "
        "la columna «Qué mirar» dice qué.",
        "La hoja ARCHIVOS dice, archivo por archivo, qué quedó en cada carpeta y de dónde salió, y qué no se copió y por qué.",
        f"La carpeta «{CARPETA_DEL_MOTOR}» es del Motor de Glosas (ahí anota qué armó): no se sube a ninguna entidad.",
        "Nada de esto se envió a ninguna entidad.",
        "Las filas que dicen PILOTO son facturas falsas que el motor inventó para medir el paso (RF-04): "
        "no se suben a ninguna entidad.",
    ) + (("ESTO ES UN PILOTO CON UNA FACTURA FALSA (RF-04): NO SE RADICA.",) if piloto else ()):
        leame.append([linea])
    leame.column_dimensions["A"].width = 140
    destino_dia.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp.xlsx")
    libro.save(temporal)
    temporal.replace(ruta)
    return ruta


def _raiz_net22() -> str:
    try:
        from app.services.rips_localizador import raiz_facturacion_electronica

        return raiz_facturacion_electronica() or ""
    except Exception:  # noqa: BLE001
        return ""


def nombre_de(quien: str) -> str:
    """«Fulano» o «fulano@…»: como se le nombra a otro en la pantalla."""
    return (quien or "").strip() or "otra persona"


def _no_armada(fila: dict, por_que: str) -> dict:
    """La fila de una factura que no se pudo armar: no dejó carpeta, pero tiene
    que salir en la lista del radicador con su porqué."""
    return {
        "factura": fila.get("factura"),
        "estado": REVISAR,
        "archivos": [],
        "faltantes": [por_que],
        "notas": [],
        "carpeta": "",
    }


def armar(
    entidad: str,
    mes: str,
    avance: Callable[[str], None] = lambda _t: None,
    hoy: Optional[date] = None,
    destino: Optional[Path] = None,
    raiz_net22: Optional[str] = None,
    contenido: Optional[dict] = None,
    marcadas: Iterable[str] = (),
    de_nuevo: bool = False,
) -> dict:
    """Arma los paquetes de las facturas LISTAS de una entidad y un mes que
    todavía no tienen paquete.

    `marcadas`: las claves de las facturas que el radicador ya marcó radicadas;
    esas no se arman nunca (primero se quita la marca). `de_nuevo`: arma otra
    vez las que ya tienen paquete, en la carpeta de hoy; es para cuando
    Facturación corrigió algo."""
    if not (entidad or "").strip() or not (mes or "").strip():
        raise ValueError("Escoja una entidad y un mes en el paso 1 para armar su paquete.")
    contenido = contenido if contenido is not None else rf.leer()
    if not contenido:
        raise RuntimeError(
            "Todavía no hay un informe de Y:. Actualícelo en «Radicación y plazos» y vuelva."
        )
    hoy = hoy or rf.hoy()
    alias = contenido.get("alias") or {}
    entidad = rf.nombre_unico(entidad, contenido)
    clave = rf._clave(entidad)
    memo: dict = {}
    listas = [
        f
        for f in (
            rf.al_dia(x, hoy, memo)
            for x in contenido.get("filas", [])
            if rf._clave(x.get("entidad", "")) == clave and x.get("mes") == mes
        )
        if f.get("estado") == rf.LISTA
    ]
    raiz_net22 = _raiz_net22() if raiz_net22 is None else raiz_net22
    base = destino or carpeta_paquetes()
    destino_seguro(base, _raices_de_origen(raiz_net22))
    destino_dia = base / sanitizar(entidad) / hoy.isoformat()
    marcadas = set(marcadas)
    con_paquete = armadas(entidad, base, alias)
    por_armar: list[dict] = []
    ya_tenian = radicadas = 0
    for f in listas:
        c = clave_factura(f.get("factura"))
        if c and c in marcadas:
            radicadas += 1
        elif c and c in con_paquete and not de_nuevo:
            ya_tenian += 1
        else:
            por_armar.append(f)
    resultado = {
        "entidad": entidad,
        "mes": mes,
        "facturas": len(listas),
        "armadas": 0,
        "ya_estaban": ya_tenian,
        "marcadas": radicadas,
        "revisar": 0,
        "sin_zip": 0,
        "carpeta": str(destino_dia),
        "lista": None,
        "mensaje": "",
    }
    if not por_armar:
        if not listas:
            resultado["mensaje"] = (
                "No hay facturas LISTAS de esa entidad en ese mes: no se armó nada."
            )
        else:
            partes = []
            if ya_tenian:
                partes.append(
                    f"{_es(ya_tenian)} ya {'tiene' if ya_tenian == 1 else 'tienen'} "
                    "su paquete armado"
                )
            if radicadas:
                partes.append(
                    f"{_es(radicadas)} ya "
                    + (
                        "está marcada como radicada"
                        if radicadas == 1
                        else "están marcadas como radicadas"
                    )
                )
            cuantas = "la LISTA" if len(listas) == 1 else f"las {_es(len(listas))} LISTAS"
            resultado["mensaje"] = (
                f"No se armó nada nuevo: de {cuantas}, " + " y ".join(partes) + "."
            )
        return resultado
    # La carpeta del día la crea el primer paquete que se arma: si el servidor
    # no contesta desde el principio, no queda ni ella ni la de la entidad.
    cache: dict = {}
    hechos = []
    sin_servidor: Optional[carpetas_del_servidor.SinServidor] = None
    for i, f in enumerate(por_armar, 1):
        avance(f"Armando {i} de {len(por_armar)}: {f.get('factura')}…")
        try:
            hechos.append(armar_factura(f, destino_dia, raiz_net22, cache, de_nuevo))
        except carpetas_del_servidor.SinServidor as e:
            logger.warning("[ARMAR] %s: %s", f.get("factura"), e)
            if not carpetas_del_servidor.mirar(carpeta_de_soportes()).existe:
                # No es esta factura: el servidor entero no contesta. Las que
                # faltan fallarían igual, una por una; se para aquí y se dice.
                sin_servidor = e
                break
            hechos.append(_no_armada(f, str(e)))
        except OSError as e:
            logger.exception("[ARMAR] %s", f.get("factura"))
            hechos.append(_no_armada(f, f"no se pudo armar ({e.strerror or e})"))
    faltaron = len(por_armar) - len(hechos)
    if sin_servidor and not any(h.get("carpeta") for h in hechos):
        # No se armó ninguna: no se escribe una lista sin paquetes. Lo que
        # hubiera de antes sigue como estaba.
        raise carpetas_del_servidor.SinServidor(
            "El motor no alcanza el servidor de soportes en este momento. "
            f"{sin_servidor.dicho} No se armó ningún paquete: los que ya había quedaron como "
            "estaban. Vuelva a oprimir «Armar paquete» cuando el servidor conteste.",
            sin_servidor.dicho,
        )
    avance("Escribiendo la lista para el radicador…")
    destino_dia.mkdir(parents=True, exist_ok=True)
    del_dia = paquetes_del_dia(destino_dia)
    # La que no se pudo armar no quedó en la carpeta, pero tiene que salir en la lista.
    del_dia += [h for h in hechos if not h.get("carpeta")]
    lista = escribir_lista(destino_dia, entidad, "", del_dia, contenido.get("generado_en"))
    if sin_servidor:
        resultado["mensaje"] = (
            f"El servidor de soportes dejó de contestar: {_es(faltaron)} de las "
            f"{_es(len(por_armar))} no se "
            + ("armó" if faltaron == 1 else "armaron")
            + f". {sin_servidor.dicho} Vuelva a oprimir «Armar paquete» cuando conteste: se "
            "arman solo las que faltan."
        )
    resultado.update(
        # La que no se pudo armar no dejó carpeta: no cuenta como armada.
        armadas=sum(1 for h in hechos if h["estado"] in (ARMADA, REVISAR) and h.get("carpeta")),
        # Ya armada hoy en esta carpeta por otra tanda que corría a la vez.
        ya_estaban=ya_tenian + sum(1 for h in hechos if h["estado"] == YA_ESTABA),
        revisar=sum(1 for p in del_dia if para_revisar(p)),
        sin_zip=sum(
            1
            for h in hechos
            if any(str(x).startswith("no se encontró el ZIP") for x in h.get("faltantes", []))
        ),
        lista=str(lista),
    )
    return resultado


# ── Los pilotos con las facturas falsas (RF-04; 17-11-2026: de todas) ─────
# Yesid, 04-11-2026: «Hagamos el piloto de radicación con una falsa […] nos
# servirá para medir bien el flujo». Y el 17-11-2026, al reescribir la tarjeta
# del paso 2: «Primero, los pilotos con la facturas falsas de todas las
# entidades». Hasta ese día había un solo piloto, el de COOSALUD, en una carpeta
# aparte (`PILOTO`) que el paso 3 no miraba: no servía para medir el paso 3.


def _pdf_falso(texto: str) -> bytes:
    return f"%PDF-1.4\n% {texto}\n% PILOTO: factura falsa, no se radica (RF-04)\n%%EOF\n".encode()


def entidades_de_la_ficha() -> list[str]:
    """Todas las entidades de la ficha (RADICAR FACTURAS ENTIDADES), una vez
    cada una: dos filas que darían la misma carpeta son una sola."""
    from app.services.radicacion_entidades import _ficha

    vistas: dict[str, str] = {}
    for fila in _ficha():
        nombre = re.sub(r"\s+", " ", str(fila.get("nombre") or "")).strip()
        if nombre:
            vistas.setdefault(clave_carpeta(nombre), nombre)
    return sorted(vistas.values(), key=lambda n: n.upper())


def numeros_de_piloto(entidades: Iterable[str]) -> dict[str, str]:
    """La factura falsa de cada entidad: «HUS99» y cinco números que salen de
    su nombre, así que no cambian de un día a otro ni al agregar entidades.
    Cada entidad tiene la suya: una marca de radicada es por factura."""
    usados: set[int] = set()
    salida: dict[str, str] = {}
    for entidad in sorted(set(entidades), key=lambda e: (clave_carpeta(e), e)):
        n = int(hashlib.sha1(clave_carpeta(entidad).encode("utf-8")).hexdigest(), 16) % 100000
        while n in usados:
            n = (n + 1) % 100000
        usados.add(n)
        salida[entidad] = f"{PREFIJO_PILOTO}{n:05d}"
    return salida


def es_piloto(manifiesto: Optional[dict]) -> bool:
    """¿Lo anotado es de una factura falsa?"""
    return bool((manifiesto or {}).get("piloto"))


def _fuentes_falsas(tmp: Path, factura: str, entidad: str) -> list[str]:
    """La carpeta de Y: de una factura falsa, con la forma de un envío de verdad
    (el de ENV-237885): sus soportes sueltos y su ZIP al lado."""
    y = tmp / "Y" / "1. COMPARTIDA" / sanitizar(entidad) / "ENV-000000" / factura
    y.mkdir(parents=True)
    rutas = []
    for codigo, texto in (("HEV", "Resumen de atención"), ("EPI", "Epicrisis")):
        p = y / f"{codigo}_{NIT_HUS}_{factura}.pdf"
        p.write_bytes(_pdf_falso(f"{texto} (PILOTO)"))
        rutas.append(str(p))
    numero = clave_factura(factura) or "0"
    comprimido = y / f"{factura}.zip"
    with zipfile.ZipFile(comprimido, "w") as z:
        z.writestr(
            f"ad0{NIT_HUS}00026{int(numero):08d}.xml",
            "<AttachedDocument><!-- PILOTO: factura falsa, no se radica --></AttachedDocument>",
        )
        z.writestr(f"{factura}.pdf", _pdf_falso("Factura PILOTO"))
        z.writestr(f"PDX_{NIT_HUS}_{factura}.pdf", _pdf_falso("PDX (PILOTO)"))
        z.writestr(
            f"RIPS_{NIT_HUS}_{factura}.json", json.dumps({"numFactura": factura, "piloto": True})
        )
        z.writestr(
            f"RIPS_CUV_{NIT_HUS}_{factura}.json",
            json.dumps({"ResultState": True, "piloto": True}),
        )
    rutas.append(str(comprimido))
    return rutas


def _leame_del_piloto(factura: str, entidad: str) -> str:
    return (
        "PILOTO — FACTURA FALSA (RF-04).\r\n"
        f"La factura {factura} de {entidad} no existe: el motor la inventó para medir los "
        "pasos 2 y 3 de «Radicar facturas nuevas» (armar el paquete y marcarlo).\r\n"
        "No se radica ante ninguna entidad, ni por portal ni por correo.\r\n"
        "En la lista y en el paso 3 sale con la palabra PILOTO.\r\n"
    )


def armar_pilotos(
    destino: Optional[Path] = None,
    hoy: Optional[date] = None,
    entidades: Optional[Iterable[str]] = None,
    avance: Callable[[str], None] = lambda _t: None,
) -> dict:
    """Una factura falsa por entidad, armada con el mismo código del paso 2, en
    `<carpeta de los paquetes>\\<ENTIDAD>\\<fecha>`.

    `entidades`: sin darlas, todas las de la ficha. Las fuentes falsas (la
    carpeta de Y: de cada factura, con su ZIP) se crean en una carpeta temporal
    y se borran al terminar. Se vuelven a armar cada vez. Lo que ya haya en la
    carpeta de ese día (paquetes de verdad) no se toca, y la lista del día sale
    con todo: los de verdad y, con la palabra PILOTO, el falso."""
    hoy = hoy or rf.hoy()
    base = destino or carpeta_paquetes()
    destino_seguro(base, _raices_de_origen(""))
    nombres = list(entidades) if entidades is not None else entidades_de_la_ficha()
    numeros = numeros_de_piloto(nombres)
    hechos: list[dict] = []
    fallidas: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="pilotos_radicacion_") as tmp:
        for i, entidad in enumerate(sorted(numeros, key=lambda e: e.upper()), 1):
            factura = numeros[entidad]
            avance(f"Armando el piloto {i} de {len(numeros)}: {entidad}…")
            destino_dia = base / sanitizar(entidad) / hoy.isoformat()
            try:
                fila = {
                    "factura": factura,
                    "entidad": entidad,
                    "mes": hoy.strftime("%Y-%m"),
                    "estado": rf.LISTA,
                    "valor": 1000.0,
                    "f_factura": hoy.isoformat(),
                    "archivos": _fuentes_falsas(Path(tmp, str(i)), factura, entidad),
                    "piloto": True,
                }
                destino_dia.mkdir(parents=True, exist_ok=True)
                resultado = armar_factura(fila, destino_dia, "", {}, de_nuevo=True)
                (destino_dia / "LEAME_PILOTO.txt").write_text(
                    _leame_del_piloto(factura, entidad), encoding="utf-8"
                )
                del_dia = paquetes_del_dia(destino_dia)
                escribir_lista(
                    destino_dia,
                    entidad,
                    "",
                    del_dia,
                    datetime.now().isoformat(timespec="seconds"),
                    piloto=all(es_piloto(x) for x in del_dia),
                )
                hechos.append(
                    {
                        "entidad": entidad,
                        "factura": factura,
                        "estado": resultado["estado"],
                        "archivos": [a["nombre"] for a in resultado["archivos"]],
                        "carpeta": str(destino_dia),
                    }
                )
            except (OSError, ValueError) as e:
                logger.exception("[PILOTO] %s", entidad)
                fallidas.append(
                    {"entidad": entidad, "motivo": str(getattr(e, "strerror", "") or e)}
                )
    return {
        "pilotos": len(hechos),
        "entidades": len(numeros),
        "carpeta": str(base),
        "fecha": hoy.isoformat(),
        "para_revisar": sum(1 for h in hechos if h["estado"] != ARMADA),
        # Uno de muestra, para que la pantalla diga qué trae cada carpeta.
        "ejemplo": hechos[0] if hechos else None,
        "fallidas": fallidas,
    }


# ── El armado en segundo plano, con su avance (mandamiento 6) ────────────
# Hay un solo armado a la vez para todo el motor: dos copiando de la red al
# tiempo se estorban. 10-11-2026: al que llegaba segundo, pidiendo otra entidad,
# el motor le contestaba con el armado del primero, sin decirle que el suyo no
# había arrancado. Ahora se le dice (`Ocupado`), y cada armado lleva de quién es
# y para qué entidad y mes.

_LOCK = threading.Lock()
_ESTADO: dict = {
    "estado": "LIBRE",
    "avance": "",
    "resultado": None,
    "error": None,
    "inicio": None,
    "fin": None,
    "quien": None,
    "entidad": None,
    "mes": None,
}


#: Un solo trabajo a la vez escribe en la carpeta de los paquetes: el «Armar
#: paquete» de aquí o el «Preparar paquete» de «Radicación y plazos»
#: (`paquete_radicacion`, 17-11-2026). El que va a arrancar toma este turno
#: mientras mira si el otro está corriendo y anota que arrancó él.
TURNO = threading.Lock()


class Ocupado(RuntimeError):
    """Ya hay un armado corriendo, de otra entidad o de otro mes."""


def ocupado() -> str:
    """Si el «Armar paquete» del paso 2 está corriendo, de quién es; si no, «»."""
    with _LOCK:
        if _ESTADO["estado"] != "ARMANDO":
            return ""
        desde = str(_ESTADO.get("inicio") or "")[11:16]
        return (
            f"Ahora mismo se está armando el paquete de {_ESTADO.get('entidad')} "
            f"({rf.mes_texto(_ESTADO.get('mes') or '')}) en «Radicar facturas nuevas», que pidió "
            f"{nombre_de(_ESTADO.get('quien'))}" + (f" a las {desde}" if desde else "")
        )


def _el_otro_trabajo() -> str:
    """Si «Preparar paquete» de «Radicación y plazos» está corriendo, de quién es."""
    from app.services import paquete_radicacion  # aquí: ese módulo importa este

    return paquete_radicacion.ocupado()


def estado_actual() -> dict:
    with _LOCK:
        return dict(_ESTADO)


def _avance(texto: str) -> None:
    with _LOCK:
        _ESTADO["avance"] = texto


def _trabajar(entidad: str, mes: str, marcadas: frozenset, de_nuevo: bool) -> None:
    t0 = time.time()
    try:
        resultado = armar(entidad, mes, _avance, marcadas=marcadas, de_nuevo=de_nuevo)
        with _LOCK:
            _ESTADO.update(
                estado="LISTO",
                avance=f"Listo en {round(time.time() - t0)} s",
                resultado=resultado,
                fin=datetime.now().isoformat(timespec="seconds"),
            )
    except Exception as e:  # noqa: BLE001 — el error se muestra en la pantalla
        logger.exception("[ARMAR] falló")
        with _LOCK:
            _ESTADO.update(
                estado="ERROR",
                avance="",
                error=str(e),
                fin=datetime.now().isoformat(timespec="seconds"),
            )


def iniciar(
    entidad: str,
    mes: str,
    quien: str,
    marcadas: Iterable[str] = (),
    de_nuevo: bool = False,
) -> dict:
    """Arranca el armado en segundo plano. Si ya corre el de esa misma entidad
    y ese mes, devuelve cómo va (un doble clic no arranca dos). Si corre el de
    otra entidad o de otro mes, no arranca y lo dice (`Ocupado`)."""
    with TURNO, _LOCK:
        if _ESTADO["estado"] == "ARMANDO":
            mismo = (
                rf._clave(_ESTADO.get("entidad") or "") == rf._clave(entidad)
                and _ESTADO.get("mes") == mes
            )
            if mismo:
                return dict(_ESTADO)
            desde = str(_ESTADO.get("inicio") or "")[11:16]
            raise Ocupado(
                f"Ahora mismo se está armando el paquete de {_ESTADO.get('entidad')} "
                f"({rf.mes_texto(_ESTADO.get('mes') or '')}), que pidió "
                f"{nombre_de(_ESTADO.get('quien'))}"
                + (f" a las {desde}" if desde else "")
                + f". El de {entidad} no arrancó: espere a que ese termine y vuelva a "
                "oprimir el botón."
            )
        del_otro = _el_otro_trabajo()
        if del_otro:
            raise Ocupado(
                f"{del_otro}. El de {entidad} no arrancó: espere a que ese termine y vuelva "
                "a oprimir el botón."
            )
        _ESTADO.update(
            estado="ARMANDO",
            avance="Empezando…",
            resultado=None,
            error=None,
            inicio=datetime.now().isoformat(timespec="seconds"),
            fin=None,
            quien=quien,
            entidad=entidad,
            mes=mes,
        )
    threading.Thread(
        target=_trabajar, args=(entidad, mes, frozenset(marcadas), de_nuevo), daemon=True
    ).start()
    return estado_actual()
