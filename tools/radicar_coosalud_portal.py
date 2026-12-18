#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
RADICAR COOSALUD - robot de radicacion en el portal nuevo de COOSALUD
=====================================================================

Portal: https://ctamedicas.coosalud.com (radicacion de facturas electronicas
de venta en salud). NO es el portal de glosas VCO (vco.ctamedicas.com).

v7 (11-12-2026): todo en un solo comando (opcion 0, o RADICAR_COOSALUD_TODO.cmd).
Yesid: "que hago todos esos paso en un solo comando" y "que no se detenga [...]
apenas termina vuelva otra vez a leer todo hasta que ya todo salga okay". Corrige,
hace el piloto (G-31), abre las otras ventanas de a una, y vuelve a leer todo
hasta que no queda nada. Lo que no se mando por un problema de su carpeta
(avisos, archivos de otra factura) no se repite mientras la carpeta siga igual
(HUELLAS_DE_REVISAR.csv; --reintentar-revisar para intentarlas igual).
v8 (14-12-2026): ORGANIZAR ACUSES (opcion 6, y al final de cada vuelta del
modo TODO) ya no copia el acuse a su ENV: lo pasa, y en DESCARGAS DE ACUSE solo
quedan los que hay que revisar. Yesid: "organizar los [...] DESCARGAS DE ACUSE en
sus respectivas carpetas como se habia acordado, dejandolos solo asi".
v10 (18-12-2026): el portal cambio otra vez Cargar paquete. El boton "Enviar
paquete" ahora se llama "Radicar facturas" ("tus facturas se cargan y se envian en
un solo paso: los avisos de soportes no lo detienen"), y al abrir cada pagina sale
la ventana "Recibe los avisos por mensaje de texto" (el celular y una casilla para
autorizar los mensajes), que tapa la pagina: con ella el robot no veia la sede. El
robot le da "Mas tarde" (nunca "Guardar": registrar el celular o autorizar es de
Yesid) y reconoce los dos nombres del boton. Como el portal ya no para por los
avisos de soportes, el robot no oprime "Radicar facturas" si "Revisa las facturas"
muestra avisos (CO-38). Tambien: --reintentar-rechazadas vuelve a mandar la que el
portal rechazo, solo si su carpeta cambio desde ese rechazo y pasa la revision por
dentro (Yesid: "Adaptar el robot"); y el RIPS y el CUV se buscan tambien en
RIPS\RIPS (asi estaban en LILIANA\ENV-237345-OKDGH). Yesid: "ahora al inicio me sale
algo asi para que tambien adates el bot para que lo quite".
v9 (15-12-2026): el portal puso en "Sede (codigo de habilitacion)" una lista con
las dos sedes del HUS, sin ninguna escogida. Yesid: "COLOCARON AHORA UNA NUEVA
OPCION ENTONCES MODIFICAR EL BOT PARA QUE SELECCIONE LA QUE DEBE Y RADIQUE". El
robot abre la lista, escoge la sede del RIPS de la factura (su codPrestador) y lo
comprueba en el panel Envio antes de mandar.
Lo pidio Yesid el 10-12-2026: "un script que me ayude a radicar unos soportes
factura por factura y me saque el pdf de que si se envio". Los acuses se bajan
todos a COOSALUD\DESCARGAS DE ACUSE ("Y LUEGO LAS ORGANIZAMOS", 10-12-2026), y
la opcion ORGANIZAR ACUSES los pasa a la carpeta de cada ENV, "ASI COMO EN EL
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
   Desde la v5 (10-12-2026) corrige en el servidor el nombre de los soportes
   que se puede corregir sin adivinar (.PDF, el NIT, mayusculas, espacios,
   ceros, doble .pdf, la copia "(1)" de Windows) y quita las copias HUSnnn.pdf
   de las facturas que ya tienen FEV_ (se guardan en la carpeta de salida,
   QUITADOS_DE_PRIME). Cada cambio queda en CORRECCIONES_EN_PRIME*.csv y se
   puede deshacer (opcion 8). Lo pidio Yesid el 10-12-2026: "si que los
   corrija tan en //prime y de paso buscar todas las inconsistencias ejemplo
   si salen HUSxxxx.pdf quitarlas".
   Desde la v6 (11-12-2026) tambien arregla, sin adivinar: el prefijo con las
   letras en otro orden (OFP -> OPF, PED -> PDE); el PDF que por dentro es la
   factura y no se llama FEV_ (HUSnnn.pdf, fv0900006037...pdf de la DIAN, o
   con el numero mal escrito), si trae el numero de la factura y el CUFE; el
   XML, el RIPS y el CUV con otro nombre (ad0900...xml, ResultadosMSPS_...json),
   si por dentro son de esa factura; y el CUV en PDF, que sobra si esta el JSON.
   Lo pidio Yesid el 11-12-2026: "me las renombre me las deje listas para
   enviar".
3. Revisa en "Mis facturas" que la factura no este ya radicada ni en
   validacion (asi no se radica dos veces lo que alguien subio a mano).
   Antes de mandarla mira por dentro el XML, el RIPS, el CUV y los PDF: que
   sean de esa factura (Yesid, 10-12-2026: "colocaron un hus56454.xml pero
   dentro de ese viene es la hus54541").
4. La carga en "Cargar paquete", comprueba que el portal la vea completa
   (facturas para enviar = 1, pendientes = 0, archivos sin asociar = 0; hasta el
   10-12-2026 el portal decia "Facturas completas") y
   oprime "Enviar paquete". Si el portal muestra "Avisos de soportes" y pide
   confirmar, NO la manda asi: queda en REVISAR con los avisos (Yesid,
   10-12-2026: "revisar los avisos y corregirlos").
5. Espera el resultado y baja el acuse (Acuse_HUSnnn.pdf) a
   COOSALUD\DESCARGAS DE ACUSE.
6. Anota todo en REGISTRO_RADICACION*.csv, en la carpeta de salida.
7. Despues, ORGANIZAR ACUSES pasa cada acuse a la carpeta de su ENV, al lado
   de IMG y RIPS, y sale de DESCARGAS DE ACUSE (v8). No pisa nada: si en el ENV
   ya hay otro distinto, o la factura esta en dos ENV, el acuse se queda en
   DESCARGAS. Si ya estaba igual en el ENV (la copia de antes de la v8), el de
   DESCARGAS se guarda en la carpeta de salida, ACUSES_QUITADOS_DE_DESCARGAS.
   Deja la lista en ORGANIZAR_ACUSES_*.csv.

Cuando NO envia una factura (queda en el registro como REVISAR)
---------------------------------------------------------------
- Ya tiene su Acuse_HUSnnn.pdf en DESCARGAS DE ACUSE o en la carpeta del ENV
  (esa ni se anota).
- El portal ya la tiene radicada (entonces solo baja el acuse) o en
  validacion.
- Le falta el XML, el JSON de RIPS o el CUV.
- Tiene un PDF que no sigue la norma de nombres y que el robot no sabe
  corregir sin adivinar (por ejemplo "RESUMEN DE ATENCION.pdf", un prefijo
  con otra letra como TAB_, un PDF escaneado, o un nombre con el numero de
  otra factura). El portal lo guardaria, pero "no cuenta como soporte
  exigido". Se renombra y se vuelve a correr el robot.
- Por dentro, el XML, el RIPS, el CUV o un PDF son de otra factura.
- El portal mostro "Avisos de soportes" al enviarla.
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
tiene su FEV_: es la copia sin tipificar, y se quita del servidor (v5).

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
import json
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
# v9 (15-12-2026): las sedes que ofrece la lista "Sede (codigo de habilitacion)" de
# Cargar paquete (fotos de Yesid de ese dia). Hasta ese dia la unica era la 680010079201
# y salia escogida sola; desde ese dia no sale ninguna escogida y hay que escogerla.
# La sede de cada factura es el codPrestador de su RIPS: el codigo de habilitacion
# de la sede (municipio + prestador + sede, 12 cifras). Si el RIPS no lo trae, va a
# la 680010079201, como todo lo que se radico hasta el 15-12-2026.
SEDES_PORTAL = {
    "680010079201": "HOSPITAL UNIVERSITARIO DE SANTANDER",
    "680010079203": "Unidad Ambulatoria de Rehabilitacion",
}
ESPERA_SEDE_S = 30  # lo que se espera a que la pagina pinte la lista de sedes
RE_COD_SEDE = re.compile(r"(?<!\d)(\d{12})(?!\d)")
# El panel Envio muestra la sede escogida: "Envio / Sede / 680010079201 - HOSPITAL...".
RE_SEDE_ELEGIDA = re.compile(r"Env[i\u00ed]o\s+Sede\s*:?\s*(\d{12})(?!\d)")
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


class EnvioDudoso(CambioPortal):
    """Despues de Enviar paquete no se sabe si salio: se busca en el portal antes de repetir."""


class ConAvisos(CambioPortal):
    """El portal mostro "Avisos de soportes" y pide confirmar: no se manda asi."""

    def __init__(self, texto: str, lineas: list[str] | None = None):
        super().__init__(texto)
        self.lineas = lineas or []


# El recuadro que sale al oprimir Enviar paquete cuando un soporte tiene avisos
# (pantallazo de Yesid del 10-12-2026, 3:07 p.m.): "Avisos de soportes. Estas
# facturas tienen avisos en sus soportes. Puedes enviarlas asi: se radican y la
# auditoria revisara los soportes. Si prefieres agregarlos o reemplazarlos, vuelve
# a las facturas." El portal espera un segundo clic y el robot se quedaba 20
# minutos. Yesid decidio ese dia: "revisar los avisos y corregirlos ... osea
# corregir todos los errores que salgan": no se manda asi, va a REVISAR.
# Ojo: Cargar paquete dice siempre "Los avisos de soportes no impiden enviar",
# asi que "avisos de soportes" solo no sirve para saber si salio el recuadro.
RE_AVISOS = re.compile(r"tienen avisos en sus soportes|Puedes enviarlas as\w", re.I)
# v10 (18-12-2026): el boton de Cargar paquete se llama "Radicar facturas" (antes "Enviar
# paquete"), y al abrir cada pagina sale la ventana del celular para los mensajes de texto.
RE_BOTON_ENVIAR = re.compile(r"Enviar paquete|Radicar facturas", re.I)
RE_AVISO_CELULAR = re.compile(r"mensajes? de texto|registra tu celular", re.I)
RE_MAS_TARDE = re.compile(r"^\s*M[a\u00e1]s tarde\s*$", re.I)
# La ventana del celular sale CADA VEZ que se entra o se sale de una pagina (Yesid,
# 18-12-2026, foto de Mis facturas: "cada vez que sale o entra sale ese boton"). Este
# guion va dentro de cada pagina del navegador del robot: apenas sale la ventana, le da
# "Mas tarde" (el boton data-dialog-cancel). Nunca "Guardar" (data-dialog-confirm) ni la
# casilla de autorizar: eso lo decide Yesid en "Mi perfil".
JS_QUITAR_CELULAR = r"""
(() => {
  if (window.__husCelular) return;
  window.__husCelular = true;
  const AVISO = /mensajes? de texto|registra tu celular/i;
  const MAS_TARDE = /^\s*m[a\u00e1]s tarde\s*$/i;
  const vistos = new WeakMap();
  const mirar = () => {
    try {
      const ventanas = document.querySelectorAll('[role="dialog"], [role="alertdialog"], dialog[open]');
      for (const d of ventanas) {
        if (!AVISO.test(d.textContent || "")) continue;
        if (Date.now() - (vistos.get(d) || 0) < 2000) continue;
        for (const b of d.querySelectorAll("button")) {
          if (b.hasAttribute("data-dialog-confirm")) continue;
          if (!MAS_TARDE.test(b.textContent || "")) continue;
          vistos.set(d, Date.now());
          b.click();
          window.__husCelularVeces = (window.__husCelularVeces || 0) + 1;
          break;
        }
      }
    } catch (e) {}
  };
  new MutationObserver(mirar).observe(document, { childList: true, subtree: true });
  setInterval(mirar, 1000);
})();
"""
RE_LINEA_AVISO = re.compile(
    r"(?i)sin identificar|no cuenta como|no corresponde|no coincide|\bfalta|exigid|duplicad"
    r"|fuera de norma|revisa el nombre|no se reconoce|no se pudo leer|ilegible|\baviso"
)
# Lo que Cargar paquete dice siempre (la ayuda de la pagina): no es un aviso.
RE_AYUDA_FIJA = re.compile(
    r"(?i)no impiden enviar|se habilita cuando|fuera de norma se guarda|exigidos en toda"
    r"|tienen avisos en sus soportes|puedes enviarlas|vuelve a las facturas|debe llevar"
    r"|nombrar los soportes|arrastra aqu|plazo de 22|avisos de soportes\s*$"
    # v10: la ventana del celular ("Recibe los avisos por mensaje de texto") no es un aviso
    r"|mensajes? de texto|avisos de pago|lo detienen"
)
RE_ERROR_ENVIO = re.compile(
    r"(?:Ocurri\w+ un error|Hubo un error|Error al (?:enviar|subir|cargar|crear)"
    r"|Algo sali\w+ mal|Int\w+ntalo de nuevo|Intente de nuevo|se perdi\w+ la conexi\w+n)[^\n]*",
    re.I,
)
# Despues de Enviar paquete: si en QUIETO_S segundos la pagina no cambia y no hay
# nada subiendo ni consultando, el portal no va a seguir solo (antes: 20 minutos).
QUIETO_S = 90
TOPE_ENVIO_S = 1200
PAUSA_DUDOSO_S = 20  # antes de buscar en el portal un envio que no se sabe si salio
ESPERA_UNA_S = 30  # validacion de un envio de 1 factura (el resto del acuse, al final)
ESPERA_PAQUETE_S = 120
TOPE_PAQUETE = 10  # facturas por envio en la opcion 4
# Para dejarlo solo de noche (Yesid, 10-12-2026: "sin necesidad que yo lo este vigilando lo
# pueda dejar trabajando toda la noche"). Lo propuso Claude: tres errores seguidos ya no
# paran el robot; espera y sigue, y solo para si siguen despues de casi una hora.
PAUSAS_ERRORES_S = (300, 900, 1800)
ESPERA_SESION_MIN = 14 * 60  # si el portal cierra la sesion de noche, espera a que usted entre
# v7 (11-12-2026): todo en un solo comando, y vueltas hasta que no quede nada. Yesid: "que
# hago todos esos paso en un solo comando" y "que no se detenga ... si salen errores pues
# sigue a la otra pero apenas termina vuelva otra vez a leer todo hasta que ya todo salga
# okay". Lo propuso Claude: una ventana por cada 30 facturas (hasta 4), y entre vueltas 2
# minutos si se mando algo o 5 si no (lo que espera al equipo).
FACTURAS_POR_VENTANA = 30
VUELTA_CON_CAMBIOS_S = 120
VUELTA_SIN_CAMBIOS_S = 300
ESPERA_VENTANA_S = 25 * 60  # si una ventana no entra al portal en 25 min, se abre la siguiente
SESION_VIVA_S = 240  # mientras espera, vuelve al tablero cada 4 minutos
TOPE_VUELTAS_CAIDAS = 3  # vueltas seguidas que se caen antes de parar
NOMBRE_HUELLAS = "HUELLAS_DE_REVISAR"
NOMBRE_ZIP = "CORRIDA_COOSALUD.zip"
CAMPOS_HUELLAS = ["Fecha_hora", "Ventana", "Factura", "Huella", "Archivos"]
# Si cambia lo que el robot revisa por dentro, se sube este numero: asi las facturas que no
# se mandaron se vuelven a revisar una vez, aunque su carpeta siga igual.
VERSION_HUELLA = 1
ESTADOS_FINALES = ("TERMINO", "SE DETUVO", "CERRADA", "NO SE ABRIO")
ESTADOS_ADENTRO = ("ADENTRO", "TRABAJANDO") + ESTADOS_FINALES
PDF_MAX_REVISAR = (
    8 * 1024 * 1024
)  # los PDF mas grandes (historias escaneadas) no se leen por dentro
XML_JSON_MAX = 50 * 1024 * 1024  # v6: el XML o el JSON mas grande que se lee por dentro
RE_RUIDO = re.compile(
    r"google-analytics|googletagmanager|doubleclick|clarity\.ms|hotjar|sentry|newrelic"
    r"|nr-data|datadog|segment\.io|facebook",
    re.I,
)
RE_FACTURA_EN_CARGUE = re.compile(r"Factura\s+([A-Z]{2,6}\d{3,})")
DIALOGOS: list[tuple[str, str]] = []  # (tipo, mensaje) de las ventanitas del navegador


def lineas_de_aviso(texto: str) -> list[str]:
    """Los renglones de la pagina que dicen que tiene un soporte (sin la ayuda fija)."""
    vistas: set[str] = set()
    salida: list[str] = []
    previo = ""
    for crudo in (texto or "").splitlines():
        linea = compacto(crudo, 200)
        if not linea:
            continue
        if RE_LINEA_AVISO.search(linea) and not RE_AYUDA_FIJA.search(linea):
            if re.search(r"(?i)\.(?:pdf|xml|json)\b", previo) and previo not in linea:
                linea = f"{previo}: {linea}"
            if linea.lower() not in vistas:
                vistas.add(linea.lower())
                salida.append(linea)
        previo = linea
    return salida[:10]


def atender_dialogo(d) -> None:
    """Las ventanitas del navegador: se acepta lo de siempre (salir de la pagina);
    la que pregunta si se manda con avisos en los soportes, no (Yesid, 10-12-2026)."""
    try:
        tipo, mensaje = d.type or "", d.message or ""
    except Exception:
        tipo, mensaje = "", ""
    DIALOGOS.append((tipo, mensaje))
    try:
        if tipo != "beforeunload" and (RE_AVISOS.search(mensaje) or RE_LINEA_AVISO.search(mensaje)):
            d.dismiss()
        else:
            d.accept()
    except Exception as e:
        log(f"      [!] No pude cerrar una ventanita del navegador: {compacto(mensaje, 120)} ({e})")


def log(msg: str = "") -> None:
    print(msg, flush=True)


_YA_AVISADO: set[str] = set()


def avisar_una_vez(clave: str, msg: str) -> None:
    """Un aviso que saldria en cada paquete, toda la noche, sale una sola vez."""
    if clave not in _YA_AVISADO:
        _YA_AVISADO.add(clave)
        log(msg)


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
    # v5: el nombre con que se sube cada archivo (str(ruta) -> nombre), los nombres que se
    # corrigen en el servidor [(ruta, nombre nuevo, por que)] y lo que se quita [(ruta, por que)].
    nombres: dict = field(default_factory=dict)
    correcciones: list = field(default_factory=list)
    quitar: list = field(default_factory=list)
    sede: str = ""  # v9: la sede de su RIPS (codPrestador); "" = la SEDE de siempre

    def nombre_de(self, p: Path) -> str:
        """El nombre con que el archivo llega al portal."""
        return self.nombres.get(str(p)) or nombre_portal(p.name)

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
    PREFIJO_900006037_FACTURA.pdf. Desde la v5 el nombre se corrige tambien en
    el servidor (corregir_nombre); si no se puede, se sube una copia con .pdf.
    """
    tronco, ext = os.path.splitext(nombre)
    return tronco + ext.lower()


# La copia que hace Windows al pegar dos veces: "X (1).pdf", "X - copia.pdf".
RE_COPIA_WINDOWS = re.compile(r"(?:\s*\(\d+\)|\s*-\s*(?:copia|copy)(?:\s*\(\d+\))?)+$", re.I)
# Tipos de documento del paciente en las facturas multiusuario (_CC_1000000).
TIPOS_DOC = "CC|TI|RC|CE|PA|PE|PT|CD|CN|SC|MS|AS|DE|SI|NV|NI"
# Un nombre de soporte escrito "casi" bien: separadores de mas o de menos,
# minusculas, el NIT con digito de verificacion u otro NIT, o sin NIT.
RE_FLEX = re.compile(
    r"^(?P<pre>[A-Za-z]{3})[\s_.\-]*"
    r"(?:(?P<nit>\d{5,12})(?:-(?P<dv>\d))?[\s_.\-]+)?"
    r"(?P<letras>[A-Za-z]{2,6})[\s_.\-]*(?P<num>\d+)"
    r"(?:[\s_.\-]+(?P<tdoc>" + TIPOS_DOC + r")[\s_.\-]*(?P<doc>(?=[0-9A-Za-z]*\d)[0-9A-Za-z]+))?$",
    re.I,
)


def _tronco_pdf(nombre: str) -> tuple[str, int]:
    """El nombre sin las extensiones .pdf del final (y cuantas tenia)."""
    tronco, veces = nombre.strip(), 0
    while re.search(r"(?i)\.pdf\s*$", tronco):
        tronco = re.sub(r"(?i)\s*\.pdf\s*$", "", tronco)
        veces += 1
    return tronco.strip(), veces


def prefijo_volteado(pre: str) -> str:
    """El prefijo de la lista con las mismas letras en otro orden (OFP -> OPF, PED -> PDE).

    En la lista del portal no hay dos prefijos con las mismas letras, asi que no se
    adivina: hay uno solo o ninguno. Una letra distinta (TAB) no se corrige. Lo pidio
    Yesid el 11-12-2026: "me las renombre me las deje listas para enviar"."""
    pre = pre.upper()
    if pre in PREFIJOS:
        return pre
    iguales = [p for p in PREFIJOS if sorted(p) == sorted(pre)]
    return iguales[0] if len(iguales) == 1 else ""


def corregir_nombre(nombre: str, fac: str) -> tuple[str, str]:
    """El nombre que pide el portal para un PDF de soporte de la factura `fac`, y por que cambia.

    Devuelve ("", "") si no se puede corregir sin adivinar: sin prefijo, con un
    prefijo que no esta en la lista del portal, con el numero de otra factura o
    con algo de mas que no se entiende. Si ya esta bien, devuelve (nombre, "").
    Lo pidio Yesid el 10-12-2026: "si tienen .PDF pasarlo a .pdf si tiene
    920000_xxxx_xxxx pasarlo a 900006037_xxxx_xxx osea corregir todos los errores".
    """
    tronco, veces = _tronco_pdf(nombre)
    if not veces or not tronco:
        return "", ""
    motivos: list[str] = []
    if veces > 1:
        motivos.append("doble extension .pdf")
    elif not nombre.endswith(".pdf"):
        motivos.append("extension en minuscula")
    sin_copia = RE_COPIA_WINDOWS.sub("", tronco).strip()
    if sin_copia != tronco:
        motivos.append('sin el "(1)" o "- copia" de Windows')
        tronco = sin_copia
    tronco = tronco.strip(" _.-")
    m = RE_FLEX.match(tronco)
    if not m:
        return "", ""
    pre = m.group("pre").upper()
    if norm(m.group("letras") + m.group("num")) != norm(fac):
        return "", ""
    if pre not in PREFIJOS:
        bueno = prefijo_volteado(pre)
        if not bueno:
            return "", ""  # otra letra (TAB): no se adivina cual es
        motivos.append(f"prefijo {pre} -> {bueno} (las mismas letras en otro orden)")
        pre = bueno
    nit = m.group("nit")
    if nit is None:
        motivos.append("le faltaba el NIT")
    elif nit != NIT:
        motivos.append(f"NIT {nit} -> {NIT}")
    elif m.group("dv"):
        motivos.append("el NIT va sin digito de verificacion")
    if m.group("letras") + m.group("num") != fac.upper():
        motivos.append("numero de la factura como el de la carpeta")
    if m.group("pre").upper() == pre and m.group("pre") != pre:
        motivos.append("prefijo en mayuscula")
    multi = ""
    if m.group("tdoc"):
        multi = f"_{m.group('tdoc').upper()}_{m.group('doc').upper()}"
    nuevo = f"{pre}_{NIT}_{fac.upper()}{multi}.pdf"
    if nuevo == nombre:
        return nombre, ""
    if not motivos:
        motivos.append("separadores (espacios, puntos o guiones)")
    return nuevo, ", ".join(motivos)


def clasificar_pdf(nombre: str, fac: str) -> str:
    """TIPIFICADO, ACUSE, COPIA (solo el numero), u otro motivo para revisar."""
    if nombre.lower().startswith("acuse_"):
        return "ACUSE"
    tronco = RE_COPIA_WINDOWS.sub("", _tronco_pdf(nombre)[0]).strip()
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


# ---------------------------------------------------------------------------
# v6: lo que el robot arregla solo (11-12-2026)
# ---------------------------------------------------------------------------
# Yesid, 11-12-2026: "necesito que el robot me mire esa por tipificacion y demas y me
# las renombre me las deje listas para enviar ya se sabe como es la tipificacion y como
# debe ir entonces que arregle los archivos". Lo que se arregla sin adivinar:
#   - el prefijo con las mismas letras en otro orden (OFP -> OPF, PED -> PDE);
#   - el PDF que es la factura y no se llama FEV_ (HUS601282.pdf, fv0900006037...pdf
#     de la DIAN, HUS599093.pdf en la carpeta HUS599053), si por dentro trae el numero
#     de esta factura y dice que es la factura electronica (CUFE);
#   - el XML, el RIPS y el CUV con otro nombre (ad0900...xml, ResultadosMSPS_...json),
#     si por dentro son de esta factura;
#   - el CUV en PDF, si la factura ya tiene su CUV en JSON (el portal no lo recibe en PDF).
# Lo que no se sabe (una letra distinta como TAB, un PDF escaneado) sigue en REVISAR.

RE_PDF_DIAN = re.compile(r"(?i)^fv0?" + NIT + r"\d{5,}$")
RE_SOLO_NUMERO = re.compile(r"^[A-Za-z]{2,6}[\s_\-]?0*\d{4,8}$")
RE_ES_FACTURA = re.compile(r"(?i)\bCUFE\b|factura\s+electr\S*\s+de\s+venta")
# Una nota credito o debito trae el numero y el CUFE de la factura, pero no es la factura.
RE_ES_NOTA = re.compile(r"(?i)nota\s+(?:cr\S*dito|d\S*bito)|\bCUDE\b")
# El CUV del Ministerio en PDF tambien trae el numero (y a veces el CUFE): no es la factura.
RE_ES_CUV = re.compile(r"(?i)c\S*digo\s+\S*nico\s+de\s+validaci|\bResultState\b")
# El XML de la factura es el AttachedDocument de la DIAN o el Invoice. Un ApplicationResponse
# o el de una nota credito tambien nombran la factura, pero no son su XML.
RE_RAIZ_XML = re.compile(r"<(?![?!])(?:[\w.\-]+:)?([\w.\-]+)")
RE_XML_DE_NOTA = re.compile(r"(?:<|&lt;)(?:[\w.\-]+:)?(?:CreditNote|DebitNote)[\s>/&]")


def parece_factura_por_nombre(nombre: str) -> bool:
    """HUSnnn.pdf (con el numero que sea) o la factura con el nombre de la DIAN
    (fv0900006037...pdf): puede ser el PDF de la factura sin tipificar."""
    tronco = RE_COPIA_WINDOWS.sub("", _tronco_pdf(nombre)[0]).strip()
    return bool(RE_SOLO_NUMERO.match(tronco) or RE_PDF_DIAN.match(tronco))


def factura_por_dentro(ruta: Path, fac: str) -> tuple[str, str]:
    """Que es por dentro un PDF que puede ser la factura.

    ("ESTA", "") si es la factura `fac`: trae su numero y el CUFE o "factura electronica
    de venta". ("OTRA", "HUS1, HUS2") si solo nombra otras facturas. ("NO_SE", por que) si
    no se puede saber: eso no se adivina, queda en REVISAR."""
    try:
        if ruta.stat().st_size > PDF_MAX_REVISAR:
            return "NO_SE", "es muy grande para leerlo por dentro"
        with open(ruta, "rb") as fh:
            if b"%PDF" not in fh.read(1024):
                return "NO_SE", "no es un PDF (esta danado o vacio)"
    except OSError as e:
        return "NO_SE", f"no se pudo abrir ({type(e).__name__})"
    texto = texto_pdf(ruta)
    if not texto or not texto.strip():
        return "NO_SE", "no se pudo leer el texto (escaneado?)"
    nums = {"HUS" + m.group(1) for m in RE_NUM_HUS.finditer(texto)}
    if norm(fac) in nums:
        if RE_ES_NOTA.search(texto):
            return "NO_SE", "parece una nota credito o debito, no la factura"
        if RE_ES_CUV.search(texto):
            return "NO_SE", "parece el CUV del Ministerio, no la factura"
        otras = sorted(nums - {norm(fac)})
        if otras:
            # Una relacion de envio trae varias facturas con su CUFE: no es la factura.
            return "NO_SE", "nombra tambien otras facturas (" + ", ".join(otras[:3]) + ")"
        if RE_ES_FACTURA.search(texto):
            return "ESTA", ""
        return "NO_SE", "trae el numero, pero no dice que sea la factura electronica"
    if nums:
        return "OTRA", ", ".join(sorted(nums)[:3])
    return "NO_SE", "no trae el numero de ninguna factura"


def es_cuv_en_pdf(nombre: str, fac: str) -> bool:
    """CUV_900006037_HUSnnn.pdf: el CUV de esta factura, pero en PDF."""
    tronco = RE_COPIA_WINDOWS.sub("", _tronco_pdf(nombre)[0]).strip(" _.-")
    m = RE_FLEX.match(tronco)
    return bool(
        m
        and m.group("pre").upper() == "CUV"
        and norm(m.group("letras") + m.group("num")) == norm(fac)
    )


def iguales(a: Path, b: Path) -> bool:
    try:
        return huella(a) == huella(b)
    except OSError:
        return False


_POR_DENTRO: dict[str, tuple[str, str, str]] = {}  # ruta -> (tipo, numero, estado del CUV)


def que_es_por_dentro(ruta: Path) -> tuple[str, str, str]:
    """("XML" | "RIPS" | "CUV" | "", numero de la factura, ResultState del CUV), leyendo el archivo."""
    k = str(ruta)
    if k not in _POR_DENTRO:
        tipo, num, estado = "", "", ""
        try:
            if ruta.stat().st_size <= XML_JSON_MAX:
                if ruta.suffix.lower() == ".xml":
                    num = numero_de_factura_xml(ruta)
                    tipo = "XML" if num else ""
                else:
                    obj = leer_json(ruta)
                    claves = {str(x).lower() for x in obj} if isinstance(obj, dict) else set()
                    if campo(obj, "tipoNota", "numNota"):
                        tipo = (
                            ""  # el RIPS o el CUV de una nota: trae la factura, pero no es el suyo
                        )
                    elif "codigounicovalidacion" in claves or "resultstate" in claves:
                        tipo, num = "CUV", campo(obj, "NumFactura")
                        estado = campo(obj, "ResultState").lower()
                    elif "numfactura" in claves and "usuarios" in claves:
                        tipo, num = "RIPS", campo(obj, "numFactura")
        except (OSError, ValueError, RecursionError):
            tipo, num, estado = "", "", ""
        _POR_DENTRO[k] = (tipo, norm(num) if num else "", estado)
    return _POR_DENTRO[k]


def buscar_rips_por_dentro(
    fac: str, carpeta: Path, env: Path, ya: dict[str, Path | None]
) -> tuple[dict[str, Path | None], list[str], list[str]]:
    """v6: el XML, el RIPS o el CUV que faltan, buscados por lo que traen por dentro.

    En la carpeta de la factura se mira todo XML y JSON que sobre; en las del ENV solo
    los que traen en el nombre el numero de esta factura o ninguno (ad0900...xml), nunca
    los de otra factura. Devuelve (lo encontrado, dudas, pistas): una duda (dos archivos
    distintos para lo mismo) no deja mandar la factura; una pista dice que XML hay en la
    carpeta cuando el de esta factura no esta."""
    nf = norm(fac)
    hallados: dict[str, list[tuple[Path, str]]] = {"XML": [], "RIPS": [], "CUV": []}
    dudas: list[str] = []
    pistas: list[str] = []
    usados = {str(p) for p in ya.values() if p is not None}
    lugares: list[Path] = []
    for lugar in (carpeta, env / "RIPS", env / "RIPS" / "RIPS", env, env / "IMG"):
        if lugar not in lugares:
            lugares.append(lugar)
    for lugar in lugares:
        for nombre, ruta, es_archivo in listar(lugar):
            ext = os.path.splitext(nombre)[1].lower()
            if not es_archivo or ext not in (".xml", ".json") or ruta in usados:
                continue
            en_nombre = {"HUS" + m.group(1) for m in RE_NUM_HUS.finditer(nombre)}
            if lugar != carpeta and en_nombre and nf not in en_nombre:
                continue  # en el ENV: es de otra factura
            tipo, num, estado = que_es_por_dentro(Path(ruta))
            if not tipo or ya.get(tipo) is not None:
                continue
            if num == nf:
                hallados[tipo].append((Path(ruta), estado))
            elif lugar == carpeta and tipo == "XML" and num:
                pistas.append(f"{nombre}: por dentro es el XML de la factura {num}, no la {fac}")
    encontrados = dict(ya)
    for tipo, lista in hallados.items():
        if not lista:
            continue
        if tipo == "CUV" and len(lista) > 1:
            lista = [x for x in lista if x[1] != "false"] or lista
        distintos = []
        for p, _ in lista:
            if not any(iguales(p, q) for q in distintos):
                distintos.append(p)
        if len(distintos) == 1:
            encontrados[tipo] = distintos[0]
        else:
            dudas.append(
                f"hay {len(distintos)} archivos distintos que por dentro son el {tipo} de esta"
                " factura (" + ", ".join(p.name for p in distintos[:3]) + "): deje solo el bueno"
            )
    return encontrados, dudas, pistas


def buscar_rips(fac: str, carpeta: Path, env: Path):
    """XML, JSON de RIPS y CUV de la factura: carpeta de la factura, RIPS del ENV, ENV.

    v10: tambien RIPS\\RIPS (asi estaban las de LILIANA\\ENV-237345-OKDGH, 18-12-2026)."""
    lugares: list[Path] = []
    for lugar in (carpeta, env / "RIPS", env / "RIPS" / "RIPS", env, env / "IMG"):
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
    # (ruta, nombre con que se sube, por que se corrige) de cada PDF que se puede subir.
    candidatos: list[tuple[Path, str, str]] = []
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
        if ext == ".pdf" or re.search(r"(?i)\.pdf\s*$", nombre):
            c = clasificar_pdf(nombre, fac)
            if c == "ACUSE":
                continue
            if c == "COPIA":
                copias.append(nombre)
                continue
            if c == "TIPIFICADO" and nombre_portal(nombre) == nombre:
                candidatos.append((Path(ruta), nombre, ""))
                continue
            nuevo, motivo = corregir_nombre(nombre, fac)
            if not nuevo and c == "TIPIFICADO":
                nuevo, motivo = nombre_portal(nombre), "extension en minuscula"
            if nuevo:
                candidatos.append((Path(ruta), nuevo, motivo))
            else:
                raros.append((nombre, ruta, c))
        elif ext in (".xml", ".json"):
            continue  # el XML, el RIPS y el CUV se buscan abajo
        else:
            raros.append((nombre, ruta, "TIPO"))
    # v6: el PDF que es la factura y no se llama FEV_ (HUS601282.pdf; HUS599093.pdf en la
    # carpeta HUS599053; fv0900006037...pdf de la DIAN). Si la factura no tiene su FEV_ y
    # por dentro es esta factura, se tipifica FEV_. Si ya la tiene y es igual, sobra.
    por_dentro: dict[str, str] = {}
    fevs = [c[0] for c in candidatos if c[1].upper().startswith("FEV_")]
    posibles = [
        Path(r) for n, r, m in raros if m == "SIN_TIPIFICAR" and parece_factura_por_nombre(n)
    ]
    if not fevs:
        posibles += [carpeta / n for n in copias]
    listos: set[str] = set()
    fev_es_esta: bool | None = None  # si la FEV_ que ya tiene es esta factura (se mira una vez)
    for ruta in posibles:
        if fevs and any(iguales(ruta, x) for x in fevs):
            f.quitar.append((ruta, "copia de la FEV con otro nombre"))
            f.notas.append(f"no se sube {ruta.name}: es igual a la FEV")
            listos.add(ruta.name)
            continue
        veredicto, detalle = factura_por_dentro(ruta, fac)
        if veredicto == "ESTA" and not fevs:
            candidatos.append(
                (ruta, f"FEV_{NIT}_{fac}.pdf", "por dentro es la factura: se tipifica FEV")
            )
            listos.add(ruta.name)
        elif veredicto == "ESTA":
            # Corrida del 11-12-2026: HUS599093.pdf en la HUS599053 y el fv0900...pdf de la
            # DIAN en la HUS601641 ya tenian su FEV_. Si las dos son por dentro esta factura,
            # la otra sobra y se quita (queda en QUITADOS_DE_PRIME; la opcion 8 la devuelve).
            if fev_es_esta is None:
                fev_es_esta = any(factura_por_dentro(x, fac)[0] == "ESTA" for x in fevs)
            if fev_es_esta:
                f.quitar.append((ruta, "otra copia de esta factura: ya tiene su FEV_"))
                f.notas.append(
                    f"no se sube {ruta.name}: por dentro es esta factura y ya esta la FEV_"
                )
                listos.add(ruta.name)
            else:
                por_dentro[ruta.name] = (
                    "por dentro es esta factura, pero no pude confirmar que la FEV_ que ya tiene"
                    " tambien lo sea: deje solo la buena"
                )
        elif veredicto == "OTRA":
            por_dentro[ruta.name] = (
                f"por dentro es la factura {detalle}, no la {fac}: revise el numero de la"
                " carpeta o del archivo"
            )
        else:
            por_dentro[ruta.name] = f"no pude confirmar por dentro que sea la factura: {detalle}"
    raros = [x for x in raros if x[0] not in listos]
    copias = [n for n in copias if n not in listos]
    pdfs: list[Path] = []
    # Dos archivos que quedan con el mismo nombre (FEV_..._HUS1.pdf y FEV_..._HUS1 (1).pdf):
    # si son iguales sobra uno; si son distintos, no se adivina cual es el bueno.
    por_nombre: dict[str, list[tuple[Path, str, str]]] = {}
    for c in candidatos:
        por_nombre.setdefault(c[1].lower(), []).append(c)
    for grupo in por_nombre.values():
        grupo.sort(key=lambda c: (c[0].name != c[1], c[0].name.lower()))
        ruta, nuevo, motivo = grupo[0]
        for otra, _, _ in grupo[1:]:
            try:
                igual = huella(otra) == huella(ruta)
            except OSError:
                igual = False
            if igual:
                f.quitar.append((otra, f"repetido: es igual a {ruta.name}"))
                f.notas.append(f"no se sube {otra.name}: es igual a {ruta.name}")
            else:
                f.revisar.append(
                    f"{otra.name} y {ruta.name}: son dos archivos distintos para el mismo"
                    f" soporte {nuevo} (deje solo el bueno)"
                )
        pdfs.append(ruta)
        if nuevo != ruta.name:
            f.nombres[str(ruta)] = nuevo
            f.correcciones.append((ruta, nuevo, motivo))
            f.notas.append(f"se sube con el nombre corregido: {ruta.name} -> {nuevo} ({motivo})")
    hay_fev = any(f.nombre_de(p).upper().startswith("FEV_") for p in pdfs)
    xml, rips, cuv = buscar_rips(fac, carpeta, env)
    if xml is None or rips is None or cuv is None:
        ya = {"XML": xml, "RIPS": rips, "CUV": cuv}
        hallados, dudas, pistas = buscar_rips_por_dentro(fac, carpeta, env, ya)
        for tipo, bueno in (
            ("XML", f"{fac}.xml"),
            ("RIPS", f"{fac}.json"),
            ("CUV", f"CUV_{fac}.json"),
        ):
            nuevo = hallados.get(tipo)
            if ya[tipo] is None and nuevo is not None:
                f.notas.append(
                    f"el {tipo} tenia otro nombre ({nuevo.name}): por dentro es de esta factura"
                )
                if nuevo.parent == carpeta and nuevo.name != bueno:
                    f.correcciones.append(
                        (nuevo, bueno, f"por dentro es el {tipo} de esta factura")
                    )
        xml, rips, cuv = hallados["XML"], hallados["RIPS"], hallados["CUV"]
        f.revisar.extend(dudas)
        if xml is None:
            f.revisar.extend(pistas)
    if xml is None:
        f.revisar.append(f"falta el XML ({fac}.xml)")
    if rips is None:
        f.revisar.append(f"falta el JSON de RIPS ({fac}.json)")
    if cuv is None:
        f.revisar.append(f"falta el CUV (CUV_{fac}.json)")
    # El XML, el RIPS y el CUV llegan al portal con el nombre de la prueba de Yesid.
    for p, bueno in ((xml, f"{fac}.xml"), (rips, f"{fac}.json"), (cuv, f"CUV_{fac}.json")):
        if p is not None and p.name != bueno:
            f.nombres[str(p)] = bueno
            f.notas.append(f"se sube como {bueno}: {p.name}")
    for nombre in copias:
        if hay_fev:
            f.quitar.append((carpeta / nombre, "copia sin tipificar de la FEV (solo el numero)"))
            f.notas.append(f"no se sube {nombre}: es la copia sin tipificar de la FEV")
        elif enviar_sin_tipificar:
            pdfs.append(carpeta / nombre)
            f.notas.append(f"se sube sin tipificar: {nombre}")
        else:
            extra = f" ({por_dentro[nombre]})" if nombre in por_dentro else ""
            f.revisar.append(f"{nombre}: solo lleva el numero y la factura no tiene FEV_{extra}")
    for nombre, ruta, motivo in raros:
        if motivo == "PREFIJO_DESCONOCIDO" and es_cuv_en_pdf(nombre, fac):
            # v6: el portal recibe el CUV en JSON. Si el JSON esta, el PDF sobra.
            if cuv is not None:
                f.quitar.append(
                    (Path(ruta), "es el CUV en PDF; el portal lo recibe en JSON, y el JSON esta")
                )
                f.notas.append(f"no se sube {nombre}: es el CUV en PDF (se sube {cuv.name})")
            else:
                f.revisar.append(
                    f"{nombre}: el CUV se sube en JSON, no en PDF, y falta CUV_{fac}.json"
                )
            continue
        if enviar_sin_tipificar and motivo != "TIPO":
            pdfs.append(Path(ruta))
            f.notas.append(f"se sube sin tipificar: {nombre}")
        else:
            extra = f" ({por_dentro[nombre]})" if nombre in por_dentro else ""
            f.revisar.append(f"{nombre}: {MOTIVOS.get(motivo, motivo)}{extra}")
    if not pdfs:
        f.revisar.append("no tiene ningun PDF de soporte tipificado")
    f.subir = [x for x in (xml, rips, cuv) if x is not None] + sorted(
        pdfs, key=lambda p: f.nombre_de(p).lower()
    )
    return f


# ---------------------------------------------------------------------------
# v5: corregir los nombres en el servidor y quitar las copias (10-12-2026)
# ---------------------------------------------------------------------------
# Yesid, 10-12-2026: "si que los corrija tan en //prime y de paso buscar todas
# las inconsistencias ejemplo si salen HUSxxxx.pdf quitarlas". Lo que se quita
# no se borra: se guarda en la carpeta de salida (QUITADOS_DE_PRIME). Cada cambio
# queda en CORRECCIONES_EN_PRIME*.csv, y la opcion 8 lo deshace.

NOMBRE_QUITADOS = "QUITADOS_DE_PRIME"
A_RENOMBRADO = "RENOMBRADO"
A_QUITADO = "QUITADO"
A_NO_RENOMBRADO = "NO SE PUDO RENOMBRAR"
A_NO_QUITADO = "NO SE PUDO QUITAR"
CAMPOS_CORRECCION = [
    "Fecha_hora",
    "Ventana",
    "Gestor",
    "Carpeta_ENV",
    "Factura",
    "Accion",
    "Antes",
    "Despues",
    "Motivo",
]


def olvidar_carpeta(carpeta: Path) -> None:
    """La carpeta cambio: la proxima vez se vuelve a listar."""
    _LISTADOS.pop(str(carpeta), None)


def ruta_correcciones(salida: Path, ventana: str) -> Path:
    return salida / f"CORRECCIONES_EN_PRIME{sufijo_ventana(ventana)}.csv"


def anotar_correccion(ruta: Path, fila: dict) -> None:
    nuevo = not ruta.exists()
    fila = {"Fecha_hora": ahora(), **fila}
    for _ in range(5):
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            with open(ruta, "a", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=CAMPOS_CORRECCION, delimiter=";")
                if nuevo:
                    w.writeheader()
                w.writerow(fila)
            return
        except PermissionError:
            log(f"  [!] No puedo escribir {ruta.name}: cierre el CSV si lo tiene abierto en Excel.")
            time.sleep(5)


def existe_exacto(p: Path) -> bool:
    """Si hay un archivo con ese nombre exacto (Windows no distingue .PDF de .pdf)."""
    try:
        return p.name in os.listdir(p.parent)
    except OSError:
        return False


def renombrar(origen: Path, destino: Path) -> None:
    """Le cambia el nombre en la misma carpeta, sin pisar nunca otro archivo."""
    if origen.name.lower() == destino.name.lower():
        # Solo cambian mayusculas: en Windows es el mismo archivo, asi que va por un nombre de paso.
        paso = origen.with_name(origen.name + ".renombrando")
        os.rename(origen, paso)
        try:
            os.rename(paso, destino)
        except OSError:
            os.rename(paso, origen)
            raise
        return
    if destino.exists():
        raise FileExistsError(f"ya hay un archivo {destino.name}")
    os.rename(origen, destino)


def guardar_quitado(salida: Path, f: Factura, origen: Path) -> Path:
    """Donde se guarda lo que se quita del servidor (nunca pisa lo que ya este)."""
    carpeta = salida / NOMBRE_QUITADOS / f.gestor / f.env.name / f.numero
    destino = carpeta / origen.name
    n = 2
    while destino.exists():
        destino = carpeta / f"{origen.stem}_{n}{origen.suffix}"
        n += 1
    return destino


def aplicar_correcciones(f: Factura, salida: Path, ventana: str) -> dict:
    """Corrige en el servidor los nombres de la factura y quita lo que sobra.

    Devuelve {"renombrados", "quitados", "fallas", "mensajes"}. Si algo no se puede
    (sin permiso, el archivo abierto), se anota y la factura se sube igual con el
    nombre corregido (una copia en tmp)."""
    cuenta = {"renombrados": 0, "quitados": 0, "fallas": 0, "mensajes": []}
    ruta_log = ruta_correcciones(salida, ventana)
    base = {"Ventana": ventana, "Gestor": f.gestor, "Carpeta_ENV": str(f.env), "Factura": f.numero}
    for origen, nuevo, motivo in f.correcciones:
        destino = origen.with_name(nuevo)
        try:
            renombrar(origen, destino)
            accion, despues = A_RENOMBRADO, str(destino)
            cuenta["renombrados"] += 1
            cuenta["mensajes"].append(f"corregido en el servidor: {origen.name} -> {nuevo}")
        except OSError as e:
            accion, despues = A_NO_RENOMBRADO, f"{nuevo} ({type(e).__name__}: {e})"
            cuenta["fallas"] += 1
            cuenta["mensajes"].append(
                f"no se pudo renombrar {origen.name} en el servidor ({type(e).__name__});"
                f" se sube como {nuevo}"
            )
        anotar_correccion(
            ruta_log,
            {**base, "Accion": accion, "Antes": str(origen), "Despues": despues, "Motivo": motivo},
        )
    for origen, motivo in f.quitar:
        guardado = guardar_quitado(salida, f, origen)
        try:
            copiar_entero(origen, guardado)
            try:
                origen.unlink()
            except OSError:
                guardado.unlink()  # no se pudo quitar: no se deja una copia que confunda
                raise
            accion, despues = A_QUITADO, str(guardado)
            cuenta["quitados"] += 1
            cuenta["mensajes"].append(f"quitado del servidor: {origen.name} ({motivo})")
        except OSError as e:
            accion, despues = A_NO_QUITADO, f"{type(e).__name__}: {e}"
            cuenta["fallas"] += 1
            cuenta["mensajes"].append(
                f"no se pudo quitar {origen.name} del servidor ({type(e).__name__})"
            )
        anotar_correccion(
            ruta_log,
            {**base, "Accion": accion, "Antes": str(origen), "Despues": despues, "Motivo": motivo},
        )
    olvidar_carpeta(f.carpeta)
    return cuenta


def deshacer_correcciones(salida: Path) -> int:
    """Devuelve los nombres y las copias como estaban (opcion 8). No pisa nada."""
    filas: list[dict] = []
    for ruta in sorted(salida.glob("CORRECCIONES_EN_PRIME*.csv")):
        try:
            with open(ruta, encoding="utf-8-sig", newline="") as fh:
                filas += list(csv.DictReader(fh, delimiter=";"))
        except OSError as e:
            log(f"  [aviso] No pude leer {ruta.name} ({e}).")
    hechas = [x for x in filas if x.get("Accion") in (A_RENOMBRADO, A_QUITADO)]
    if not hechas:
        log("  No hay correcciones anotadas en la carpeta de salida: no hay nada que deshacer.")
        return 0
    hechas = sorted(reversed(hechas), key=_fecha, reverse=True)  # lo ultimo primero
    cuenta: dict[str, int] = {}
    resultado: list[dict] = []
    for x in hechas:
        antes, despues = Path(x["Antes"]), Path(x["Despues"])
        try:
            if existe_exacto(antes):
                res = "YA ESTABA COMO ANTES"
            elif not despues.exists():
                res = "NO ENCONTRE EL ARCHIVO"
            elif x["Accion"] == A_RENOMBRADO:
                renombrar(despues, antes)
                res = "DESHECHO"
            else:
                copiar_entero(despues, antes)
                despues.unlink()
                res = "DEVUELTO AL SERVIDOR"
        except OSError as e:
            res = f"NO SE PUDO ({type(e).__name__}: {e})"
        cuenta[res.split(" (")[0]] = cuenta.get(res.split(" (")[0], 0) + 1
        resultado.append({**x, "Resultado_deshacer": res})
    ruta_csv = salida / f"DESHACER_CORRECCIONES_{dt.datetime.now():%d%m%Y_%H%M%S}.csv"
    with open(ruta_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[*CAMPOS_CORRECCION, "Resultado_deshacer"], delimiter=";")
        w.writeheader()
        w.writerows(resultado)
    for nombre in sorted(salida.glob("CORRECCIONES_EN_PRIME*.csv")):
        try:  # deshechas: no se vuelven a deshacer
            nombre.rename(
                nombre.with_name(nombre.stem + f"_DESHECHO_{dt.datetime.now():%d%m%Y_%H%M%S}.csv")
            )
        except OSError as e:
            log(
                f"  [!] No pude marcar {nombre.name} como deshecho ({e}). Si usa otra vez la"
                " opcion 8, esas salen YA ESTABA COMO ANTES y no se toca nada."
            )
    log("")
    log(f"  DESHACER LAS CORRECCIONES - {ahora()}")
    for k, v in sorted(cuenta.items()):
        log(f"    {k}: {v}")
    log(f"  Lista: {ruta_csv}")
    return 0


# ---------------------------------------------------------------------------
# v5: mirar por dentro que los archivos sean de la factura (10-12-2026)
# ---------------------------------------------------------------------------
# Yesid, 10-12-2026: "mirar que los pdf que se estan enviando si sean los de esa
# factura ... colocaron un hus56454.xml pero dentro de ese viene es la hus54541".
# Ese dia el portal rechazo la HUS589652: "El numero de factura del XML
# (HUS589650) no coincide con el del RIPS (HUS589652)". Se mira el XML (el
# AttachedDocument de la DIAN), el RIPS (numFactura y el NIT del obligado), el
# CUV (NumFactura y si el Ministerio lo valido) y las dos primeras hojas de cada
# PDF. Lo que no se puede leer (un PDF escaneado) no se adivina: se anota.

RE_NUM_HUS = re.compile(r"(?<![A-Za-z0-9])HUS[\s_\-]?0*(\d{5,7})(?!\d)", re.I)


def numero_en_xml(ruta: Path) -> str:
    """El numero de la factura que trae el XML por dentro ("" si no se encuentra)."""
    return numero_en_texto_xml(leer_xml(ruta))


def leer_xml(ruta: Path) -> str:
    with open(ruta, "rb") as fh:
        return fh.read(20_000_000).decode("utf-8", errors="ignore")


def numero_de_factura_xml(ruta: Path) -> str:
    """v6: el numero, solo si el XML es una factura (AttachedDocument o Invoice) y no una nota."""
    texto = leer_xml(ruta)
    m = RE_RAIZ_XML.search(texto)
    if not m or m.group(1) not in ("AttachedDocument", "Invoice") or RE_XML_DE_NOTA.search(texto):
        return ""
    return numero_en_texto_xml(texto)


def numero_en_texto_xml(texto: str) -> str:
    for pat in (
        r"<(?:\w+:)?ParentDocumentID\b[^>]*>\s*([^<\s]+)\s*<",
        r"<(?:\w+:)?ID\b[^>]*>\s*([A-Za-z]{2,6}\d+)\s*</",
        r"&lt;(?:\w+:)?ID\b.*?&gt;\s*([A-Za-z]{2,6}\d+)\s*&lt;/",
    ):
        m = re.search(pat, texto)
        if m:
            return m.group(1).strip()
    return ""


def leer_json(ruta: Path):
    with open(ruta, "rb") as fh:
        datos = fh.read()
    return json.loads(datos.decode("utf-8-sig", errors="replace"))


def campo(obj, *nombres: str) -> str:
    """Un campo del JSON sin mirar mayusculas ("" si no esta)."""
    if not isinstance(obj, dict):
        return ""
    low = {str(k).lower(): v for k, v in obj.items()}
    for n in nombres:
        v = low.get(n.lower())
        if v not in (None, ""):
            return str(v).strip()
    return ""


def sedes_del_rips(obj) -> set[str]:
    """v9: los codPrestador del RIPS (codigo de habilitacion de la sede, 12 cifras).

    Van en cada servicio (consultas, procedimientos, medicamentos...), no arriba."""
    vistos: set[str] = set()
    pila = [obj]
    while pila:
        x = pila.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                if str(k).lower() == "codprestador":
                    cod = re.sub(r"\D", "", str(v or ""))
                    if cod:
                        vistos.add(cod)
                elif isinstance(v, (dict, list)):
                    pila.append(v)
        elif isinstance(x, list):
            pila.extend(y for y in x if isinstance(y, (dict, list)))
    return vistos


def sede_del_rips(obj, nombre: str) -> tuple[str, str, str]:
    """v9: (sede, problema, nota) de la factura de ese RIPS.

    La sede es el codPrestador de sus servicios, si es uno solo y el portal lo ofrece.
    Sin codPrestador va a la SEDE de siempre. Con dos sedes, o con una que el portal
    no ofrece, no se adivina: queda en REVISAR para que decida el equipo."""
    codigos = sedes_del_rips(obj)
    if not codigos:
        return SEDE, "", ""
    if len(codigos) > 1:
        return (
            "",
            f"el RIPS {nombre} trae servicios de {len(codigos)} sedes"
            f" ({', '.join(sorted(codigos))}) y el portal pide una sola por envio:"
            " decida en cual se radica",
            "",
        )
    cod = next(iter(codigos))
    if cod not in SEDES_PORTAL:
        ofrece = ", ".join(f"{k} ({v})" for k, v in SEDES_PORTAL.items())
        return "", f"el RIPS {nombre} es de la sede {cod}, y el portal solo ofrece {ofrece}", ""
    if cod == SEDE:
        return cod, "", ""
    return cod, "", f"se radica en la sede {cod} ({SEDES_PORTAL[cod]}): es la de su RIPS"


def texto_pdf(ruta: Path, hojas: int = 2) -> str | None:
    """El texto de las primeras hojas del PDF; None si no se puede leer."""
    try:
        import logging

        from pypdf import PdfReader

        logging.getLogger("pypdf").setLevel(logging.ERROR)
    except ImportError:
        return None
    try:
        lector = PdfReader(str(ruta))
        return "\n".join((p.extract_text() or "") for p in lector.pages[:hojas])
    except Exception:  # noqa: BLE001 - un PDF raro no para el robot
        return None


def revisar_contenido(f: Factura, pdfs: bool = True) -> tuple[list[str], list[str]]:
    """(problemas, notas) de lo que traen por dentro los archivos que se van a subir.

    Con pdfs=False (opcion 7) solo se miran el XML, el RIPS y el CUV, que son pequenos:
    los PDF se miran justo antes de mandar cada factura."""
    problemas: list[str] = []
    notas: list[str] = []
    nuestro = norm(f.numero)
    cifras = re.sub(r"^[A-Za-z]+0*", "", nuestro)
    for p in f.subir:
        nombre = f.nombre_de(p)
        low = nombre.lower()
        try:
            if low.endswith(".xml"):
                num = numero_en_xml(p)
                if not num:
                    notas.append(f"no encontre el numero de la factura dentro de {p.name}")
                elif norm(num) != nuestro:
                    problemas.append(
                        f"el XML {p.name} trae por dentro la factura {num}, no la {f.numero}:"
                        " ponga el XML de esta factura"
                    )
                continue
            if low.endswith(".json"):
                try:
                    obj = leer_json(p)
                except ValueError:
                    problemas.append(f"{p.name} no se puede leer como JSON (esta danado o vacio)")
                    continue
                num = campo(obj, "numFactura", "NumFactura")
                if num and norm(num) != nuestro:
                    problemas.append(f"{p.name} trae por dentro la factura {num}, no la {f.numero}")
                if low.startswith("cuv_"):
                    estado = campo(obj, "ResultState")
                    if estado.lower() == "false":
                        problemas.append(
                            f"{p.name} dice que el Ministerio no valido el RIPS (ResultState false)"
                        )
                else:
                    obligado = re.sub(r"\D", "", campo(obj, "numDocumentoIdObligado"))
                    if obligado and not obligado.startswith(NIT):
                        problemas.append(f"el RIPS {p.name} es del NIT {obligado}, no del {NIT}")
                    f.sede, problema, nota = sede_del_rips(obj, p.name)  # v9
                    if problema:
                        problemas.append(problema)
                    if nota:
                        notas.append(nota)
                continue
            if low.endswith(".pdf"):
                if not pdfs:
                    continue
                with open(p, "rb") as fh:
                    cabeza = fh.read(1024)
                if b"%PDF" not in cabeza:
                    problemas.append(f"{p.name} no es un PDF (esta danado o vacio)")
                    continue
                if p.stat().st_size > PDF_MAX_REVISAR:
                    continue  # una historia clinica escaneada: leerla demora y no trae numero
                texto = texto_pdf(p)
                if not texto or not texto.strip():
                    if low.startswith("fev_"):
                        notas.append(f"no pude leer el texto de {p.name} (escaneado?)")
                    continue
                otros = {"HUS" + m.group(1) for m in RE_NUM_HUS.finditer(texto)} - {nuestro}
                propio = nuestro in {"HUS" + m.group(1) for m in RE_NUM_HUS.finditer(texto)}
                propio = propio or bool(re.search(rf"(?<!\d)0*{cifras}(?!\d)", texto))
                if not propio and otros:
                    problemas.append(
                        f"el PDF {p.name} habla de la factura {', '.join(sorted(otros)[:3])}"
                        f" y no de la {f.numero}: revise que sea de esta factura"
                    )
                elif not propio and low.startswith("fev_"):
                    notas.append(f"no encontre el numero {f.numero} dentro de {p.name}")
        except OSError as e:
            problemas.append(f"no pude leer {p.name} ({type(e).__name__})")
    return problemas, notas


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
            continue  # adorno: si no se deja abrir no es otra ventana (una viva solo lo bloquea)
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
        except OSError:  # adorno: al salir; Windows suelta el candado al cerrar el programa
            pass


def paquetes(
    facturas: list[Factura], por_env: bool, tope: int = TOPE_PAQUETE
) -> list[list[Factura]]:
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


def sufijo_ventana(ventana: str) -> str:
    """'_ventana2de4' para la ventana 2 de 4; nada para la ventana unica (1/1)."""
    return f"_ventana{ventana.replace('/', 'de')}" if ventana != "1/1" else ""


class Registro:
    def __init__(self, salida: Path, ventana: str, modo: str):
        self.salida = salida
        self.cambiar_ventana(ventana)
        self.modo = modo
        self.ultimos = leer_registros(salida)
        self.enviadas = leer_enviadas(salida)
        self.huellas = leer_huellas(salida)
        self._vistos: dict[Path, tuple[int, int]] = {}

    def cambiar_ventana(self, ventana: str) -> None:
        """v7: el modo TODO pasa la ventana 1 de "1/1" a "1/N" cuando abre las demas."""
        sufijo = sufijo_ventana(ventana)
        self.ventana = ventana
        self.ruta = self.salida / f"REGISTRO_RADICACION{sufijo}.csv"
        self.ruta_huellas = self.salida / f"{NOMBRE_HUELLAS}{sufijo}.csv"

    def anotar_huella(self, f: Factura, huella: str) -> None:
        """v7: como estaba la carpeta cuando no se mando (ver sin_cambios)."""
        if not huella:
            return
        fila = {
            "Fecha_hora": ahora(),
            "Ventana": self.ventana,
            "Factura": f.numero,
            "Huella": huella,
            "Archivos": " | ".join(f.nombre_de(p) for p in f.subir),
        }
        self.huellas[f.numero] = (fila["Fecha_hora"], huella)
        try:
            nuevo = not self.ruta_huellas.exists()
            with open(self.ruta_huellas, "a", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=CAMPOS_HUELLAS, delimiter=";")
                if nuevo:
                    w.writeheader()
                w.writerow(fila)
        except OSError as e:
            avisar_una_vez(
                f"huellas {self.ruta_huellas}",
                f"  [!] No pude anotar en {self.ruta_huellas.name} ({e}): al volver a correr el"
                " robot, las facturas que no se mandaron se intentan otra vez.",
            )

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
            except OSError as e:
                avisar_una_vez(
                    f"refrescar {ruta}",
                    f"  [!] No pude leer {ruta.name} ({e}). Lo intento otra vez antes de cada"
                    " paquete; mientras no lo lea, lo que diga no se tiene en cuenta.",
                )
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
            else f"{len(subidos)}: " + " | ".join(f.nombre_de(p) for p in subidos),
            "Acuse": acuse,
            "Detalle": compacto(detalle, 900),
        }
        ruta = self.ruta
        for intento in range(5):
            try:
                with open(ruta, "a", encoding="utf-8-sig", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=CAMPOS, delimiter=";")
                    if nuevo:
                        w.writeheader()
                    w.writerow(fila)
                break
            except PermissionError:
                # Excel tiene el archivo abierto. De noche nadie lo cierra: a la tercera vez el
                # renglon va a un CSV al lado, que el robot y las otras ventanas tambien leen.
                log(
                    "  [!] No puedo escribir el registro: cierre el CSV si lo tiene abierto en Excel."
                )
                if intento >= 2 and ruta == self.ruta:
                    ruta = self.ruta.with_name(self.ruta.stem + "_EXCEL_LO_TENIA_ABIERTO.csv")
                    nuevo = not ruta.exists()
                    continue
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
        except OSError as e:
            avisar_una_vez(
                f"registros {ruta}", f"  [!] No pude leer {ruta.name} ({e}): no se tuvo en cuenta."
            )
            continue
    return ultimos


def leer_huellas(salida: Path) -> dict[str, tuple[str, str]]:
    """v7: la ultima huella de cada factura que no se mando, de todas las ventanas."""
    huellas: dict[str, tuple[str, str]] = {}
    for ruta in sorted(salida.glob(f"{NOMBRE_HUELLAS}*.csv")):
        try:
            with open(ruta, encoding="utf-8-sig", newline="") as fh:
                for fila in csv.DictReader(fh, delimiter=";"):
                    fac = (fila.get("Factura") or "").strip().upper()
                    huella = (fila.get("Huella") or "").strip()
                    if not fac or not huella:
                        continue
                    previo = huellas.get(fac)
                    if previo is None or _fecha(fila) >= _fecha({"Fecha_hora": previo[0]}):
                        huellas[fac] = (fila.get("Fecha_hora", ""), huella)
        except OSError as e:
            avisar_una_vez(
                f"huellas {ruta}",
                f"  [!] No pude leer {ruta.name} ({e}): esas facturas se intentan otra vez.",
            )
    return huellas


def _archivos_de(f: Factura) -> list[Path] | None:
    """Lo que se sube y todo lo que hay en la carpeta de la factura (None si no se pudo mirar)."""
    archivos = [Path(p) for p in f.subir]
    try:
        with os.scandir(f.carpeta) as it:
            archivos += [Path(e.path) for e in it if e.is_file()]
    except OSError:
        return None
    return archivos


def huella_paquete(f: Factura) -> str:
    """v7: la huella de la carpeta: el nombre, el tamano y la fecha de cada archivo.

    Cambia si alguien pone, quita, renombra o reemplaza un archivo de la carpeta de la
    factura, o uno de los que se suben (el XML, el RIPS y el CUV pueden estar en la carpeta
    RIPS del ENV). "" si no se pudo mirar un archivo: esa factura se vuelve a intentar."""
    archivos = _archivos_de(f)
    if not archivos:
        return ""
    renglones = []
    for p in archivos:
        try:
            st = p.stat()
        except OSError:
            return ""
        nombre = f.nombre_de(p) if str(p) in {str(x) for x in f.subir} else p.name
        renglones.append(f"{nombre.lower()}|{st.st_size}|{st.st_mtime_ns}")
    texto = f"v{VERSION_HUELLA}\n" + "\n".join(sorted(set(renglones)))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _nombres_anotados(fila: dict) -> list[str] | None:
    """Los nombres de la columna Archivos_subidos ("3: A.pdf | B.xml | C.json")."""
    m = re.match(r"\s*(\d+):\s*(.*)$", fila.get("Archivos_subidos") or "", re.S)
    if not m:
        return None
    nombres = [x.strip().lower() for x in m.group(2).split(" | ") if x.strip()]
    return sorted(nombres) if len(nombres) == int(m.group(1)) else None


def rechazada_sin_cambios(f: Factura, reg: Registro) -> bool:
    """v10: la carpeta sigue igual que cuando el portal la rechazo (no se vuelve a mandar).

    Con --reintentar-rechazadas una rechazada se manda otra vez solo si alguien cambio su
    carpeta desde ese rechazo (Yesid, 18-12-2026: "Adaptar el robot"). Si el rechazo no lo
    vio el robot (alguien la cargo a mano) no hay huella, y se intenta una vez: si el
    portal la rechaza otra vez, queda la huella y no se repite mientras siga igual."""
    anotada = reg.huellas.get(f.numero)
    if anotada is None:
        return False
    actual = huella_paquete(f)
    return bool(actual) and actual == anotada[1]


def sin_cambios(f: Factura, reg: Registro) -> bool:
    """v7: la factura no se mando por un problema y su carpeta sigue igual que ese dia.

    Mandarla otra vez daria lo mismo: los avisos del portal gastan unos 20 segundos por
    intento (574 intentos el 11-12-2026), y la revision por dentro lee cada PDF. Se vuelve
    a mandar en cuanto cambie algo de su carpeta, o con --reintentar-revisar."""
    fila = reg.ultimos.get(f.numero, {})
    detalle = fila.get("Detalle") or ""
    if fila.get("Resultado") != R_REVISAR or not detalle.startswith("NO se envio"):
        return False
    cuando = _fecha(fila)
    if cuando == dt.datetime.min:
        return False
    anotada = reg.huellas.get(f.numero)
    if anotada is not None and _fecha({"Fecha_hora": anotada[0]}) >= cuando - dt.timedelta(
        minutes=5
    ):
        actual = huella_paquete(f)
        return bool(actual) and actual == anotada[1]
    if "Avisos de soportes" not in detalle:
        return False  # de antes de la v7, sin huella: se intenta una vez y queda la huella
    # Avisos de antes de la v7: los mismos nombres, y ningun archivo puesto o cambiado despues
    # (la fecha de creacion cuenta: Windows deja la fecha vieja al copiar un archivo).
    if _nombres_anotados(fila) != sorted(f.nombre_de(p).lower() for p in f.subir):
        return False
    archivos = _archivos_de(f)
    if not archivos:
        return False
    limite = (cuando - dt.timedelta(seconds=60)).timestamp()
    for p in archivos:
        try:
            st = p.stat()
        except OSError:
            return False
        if max(st.st_mtime, st.st_ctime) >= limite:
            return False
    return True


def leer_enviadas(salida: Path) -> set[str]:
    """Facturas que el robot alguna vez mando al portal (renglon ENVIANDO)."""
    enviadas: set[str] = set()
    for ruta in sorted(salida.glob("REGISTRO_RADICACION*.csv")):
        try:
            with open(ruta, encoding="utf-8-sig", newline="") as fh:
                for fila in csv.DictReader(fh, delimiter=";"):
                    if (fila.get("Resultado") or "").strip() == R_ENVIANDO:
                        enviadas.add((fila.get("Factura") or "").strip().upper())
        except OSError as e:
            avisar_una_vez(
                f"enviadas {ruta}",
                f"  [!] No pude leer {ruta.name} ({e}): lo que mando esa ventana no se tuvo en"
                " cuenta para buscar antes de reenviar.",
            )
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
                except (
                    sqlite3.Error
                ):  # adorno: esa tabla no esta en todas las versiones del navegador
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
        except OSError:  # adorno: limpiar la copia a medias; el error de la copia sigue (raise)
            pass
        raise


def mover_sin_pisar(origen: Path, destino: Path) -> None:
    """v8: pasa el archivo a destino sin pisar nada (FileExistsError si ya hay uno).

    En la misma carpeta compartida es un cambio de nombre: no se copia ni se borra nada.
    Si eso no se puede (otro disco, o el servidor no deja), se copia entero, se compara
    la huella SHA-256 y solo entonces se quita el de origen."""
    if destino.exists():
        raise FileExistsError(str(destino))
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            os.rename(origen, destino)  # en Windows no pisa: falla si el destino ya existe
            return
        os.link(origen, destino)  # tampoco pisa; el de origen se quita abajo
    except FileExistsError:
        raise
    except OSError:
        copiar_entero(origen, destino)  # otro disco, o el servidor no deja: se copia entero
        if huella(origen) != huella(destino):
            destino.unlink()
            raise OSError("la copia no quedo igual; no se quito nada") from None
    os.unlink(origen)


def guardado_de_descargas(respaldo: Path, nombre: str) -> Path:
    """v8: donde se guarda el acuse que sale de DESCARGAS porque ya estaba igual en su ENV."""
    destino = respaldo / nombre
    n = 2
    while destino.exists():
        destino = respaldo / f"{Path(nombre).stem}_{n}{Path(nombre).suffix}"
        n += 1
    return destino


def pasar_acuse(origen: Path, destino: Path, respaldo: Path) -> tuple[str, str, bool]:
    """v8: el acuse de DESCARGAS DE ACUSE a la carpeta de su ENV, sin pisar nada.

    Devuelve (resultado, detalle, ya_estaba_igual_en_el_env)."""
    if destino.exists():
        try:
            igual = huella(origen) == huella(destino)
        except OSError as e:
            return "NO SE PUDO MOVER", f"no pude leer los dos acuses para compararlos ({e})", False
        if not igual:
            return (
                "REVISAR - EN EL ENV HAY OTRO DISTINTO",
                "el del ENV es otro (otra huella SHA-256): no se piso, y este se queda",
                False,
            )
        guardado = guardado_de_descargas(respaldo, origen.name)
        try:
            mover_sin_pisar(origen, guardado)
        except OSError as e:
            return "YA ESTABA IGUAL EN EL ENV, PERO NO SE PUDO QUITAR DE DESCARGAS", str(e), True
        return "QUITADO DE DESCARGAS - YA ESTABA IGUAL EN EL ENV", f"guardado en {guardado}", True
    try:
        mover_sin_pisar(origen, destino)
    except FileExistsError:
        return (
            "REVISAR - EN EL ENV HAY OTRO DISTINTO",
            "aparecio otro acuse en el ENV mientras se pasaba: no se piso",
            False,
        )
    except OSError as e:
        if destino.exists() and origen.exists():
            return "COPIADO AL ENV, PERO NO SE PUDO QUITAR DE DESCARGAS", str(e), False
        return "NO SE PUDO MOVER", str(e), False
    return "MOVIDO AL ENV", "", False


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


def comparar_huellas(
    info: dict, subidos: list[Path], otros: list[Path] = (), nombres: dict | None = None
) -> tuple[str, str]:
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
    nombres = nombres or {}

    def subido_como(p: Path) -> str:
        return (nombres.get(str(p)) or nombre_portal(p.name)).lower()

    locales: dict[str, str] = {}
    for p in [*subidos, *otros]:
        try:
            locales.setdefault(subido_como(p), huella(p))
        except OSError as e:
            return HUELLAS_SIN, f"no pude leer {p.name} ({e})"
    deben = {subido_como(p) for p in subidos}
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
    inicio = dt.datetime.now()
    destino = salida / f"MIS_FACTURAS_{inicio:%d%m%Y_%H%M%S}.xlsx"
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
    # Solo lo que ya estaba en el portal 5 minutos antes de bajar el Excel. Con 4 ventanas,
    # lo que otra ventana radicaba mientras se bajaba el Excel no venia en el, y el Excel
    # quedaba "no sirve": la ventana buscaba todo una por una ("Sin resultados", 10-12-2026).
    limite = inicio - dt.timedelta(minutes=5)
    conocidas = {
        norm(fac)
        for fac, fila in reg.ultimos.items()
        if fila.get("Resultado") in EN_EL_PORTAL and _fecha(fila) <= limite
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
        except Exception:  # adorno: ese localizador no sirve en esta pagina; se prueba el siguiente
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
        self.entro = False  # ya entro una vez: si despues pide la clave, el portal cerro la sesion
        self.sede_pedida = ""  # v9: la sede escogida para el envio que se esta cargando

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
            try:  # v10: la pagina al lado de la foto, para ver que cambio en el portal
                ruta.with_suffix(".html").write_text(self.page.content(), encoding="utf-8")
            except Exception:  # adorno: la foto ya quedo; la pagina es una ayuda
                pass
            return str(ruta)
        except Exception:
            return ""

    def guardar_texto(self, nombre: str, texto: str) -> str:
        """El texto de la pagina en CAPTURAS, al lado de la foto (para leer los avisos)."""
        try:
            self.capturas.mkdir(parents=True, exist_ok=True)
            ruta = self.capturas / f"{dt.datetime.now():%Y%m%d_%H%M%S}_{nombre}.txt"
            ruta.write_text(texto or "", encoding="utf-8")
            return str(ruta)
        except OSError:
            return ""

    def en_envio(self) -> bool:
        """La ventana esta en el resumen de un envio (/facturas/envios/...)."""
        try:
            return "/facturas/envios/" in self.page.url
        except Exception:
            return False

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
            self.entro = True
            self.cerrar_aviso_celular()
            return
        log("")
        if self.entro:
            # Ya habia entrado: el portal cerro la sesion (de noche no hay quien entre). El
            # robot no puede entrar solo, porque pide el codigo que llega al correo.
            minutos = max(minutos, ESPERA_SESION_MIN)
            log(f"  >>> {ahora()} - EL PORTAL CERRO LA SESION. El robot no puede entrar solo")
            log("      (pide el codigo de 6 numeros del correo). Entre otra vez en la ventana")
            log("      del navegador: el robot sigue donde iba. Espera hasta 14 horas.")
        else:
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
                    log(f"  [OK] Ya esta adentro del portal ({ahora()}).")
                    self.entro = True
                    self.cerrar_aviso_celular()
                    return
            except Exception:  # adorno: la pagina esta cambiando; se vuelve a mirar en 2 segundos
                pass
            if time.time() - aviso > (600 if self.entro else 60):
                log(f"      ... sigo esperando que entre al portal ({ahora()})")
                aviso = time.time()
        raise SystemExit(
            f"No se entro al portal en {minutos} minutos. Vuelva a correr el robot: sigue donde quedo."
        )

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
            self.cerrar_aviso_celular()  # v10: sale al abrir cada pagina
            if esperar is not None:
                try:
                    self.page.get_by_text(esperar).first.wait_for(timeout=30000)
                except Exception:
                    que = getattr(esperar, "pattern", esperar)
                    log(f"      (en 30 s no vi '{que}' en {ruta}; sigo)")
                self.cerrar_aviso_celular()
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
            except Exception:  # adorno: ese localizador no sirve aqui; se prueba el siguiente
                continue
        # ultimo recurso: la ultima caja de texto visible (las fechas van antes)
        try:
            cajas = self.page.locator("input[type=text], input:not([type])")
            for i in range(cajas.count() - 1, -1, -1):
                el = cajas.nth(i)
                if el.is_visible() and el.is_editable():
                    return el
        except Exception:  # adorno: sin caja devuelve None, y buscar() lo dice con su foto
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
        except Exception:  # adorno: sin enlace devuelve None, y quien llama prueba con Ver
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
        except Exception:  # adorno: sin la direccion, se abre con un clic (abajo)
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
            except Exception:  # adorno: la pagina esta cargando; se vuelve a mirar en medio segundo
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
        """El boton que manda el paquete: "Radicar facturas" desde el 18-12-2026 (v10)."""
        return primero(self.page.get_by_role("button", name=RE_BOTON_ENVIAR))

    def _boton_nuevo(self) -> bool:
        """True si el boton es el de "Radicar facturas", que manda aunque haya avisos.

        Ante la duda (no lo encuentra, o no alcanza a leer su letrero) dice True: asi una
        factura con avisos de soportes queda en REVISAR y no se manda (CO-38)."""
        try:
            b = self._boton_enviar()
            if b is None:
                return True
            return bool(re.search(r"(?i)Radicar facturas", b.inner_text(timeout=3000)))
        except Exception:
            return True

    def cerrar_aviso_celular(self) -> bool:
        """v10: cierra con "Mas tarde" la ventana del celular para los mensajes de texto.

        Desde el 18-12-2026 el portal la abre en cada pagina ("Recibe los avisos por
        mensaje de texto": el celular y una casilla para autorizar). Dice "Puedes hacerlo
        mas tarde: no te impide radicar", pero tapa la pagina, y con ella el robot no veia
        la sede. Nunca se oprime "Guardar" ni se marca la casilla: eso lo decide Yesid en
        "Mi perfil". Devuelve True si la cerro."""
        try:
            dialogo = self.page.get_by_role("dialog", name=RE_AVISO_CELULAR)
            if dialogo.count() == 0 or not dialogo.first.is_visible():
                return False
            boton = dialogo.first.get_by_role("button", name=RE_MAS_TARDE)
            if boton.count() == 0:
                avisar_una_vez(
                    "celular sin mas tarde",
                    "  [!] El portal pide el celular para los mensajes de texto y no veo"
                    ' "Mas tarde". No guardo nada: cierrela usted en la ventana.',
                )
                return False
            boton.first.click(timeout=10000)
            try:
                dialogo.first.wait_for(state="hidden", timeout=5000)
            except Exception:  # adorno: si sigue, la proxima mirada la cierra otra vez
                pass
            avisar_una_vez(
                "celular",
                '  El portal pidio el celular para avisos por mensaje de texto: le di "Mas'
                ' tarde" (no se guardo nada; autorizarlo lo decide usted en Mi perfil).',
            )
            return True
        except Exception:  # adorno: la pagina esta cambiando; la proxima mirada la cierra
            return False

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

    def sede_elegida(self, t: str | None = None) -> str:
        """v9: el codigo de la sede que muestra el panel Envio ("" si no hay ninguna)."""
        m = RE_SEDE_ELEGIDA.search(self.texto() if t is None else t)
        return m.group(1) if m else ""

    def _asegurar_sede(self, sede: str = SEDE) -> None:
        """Deja escogida la sede en Cargar paquete y lo comprueba en el panel Envio.

        v9 (15-12-2026): desde ese dia la sede se escoge en una lista, y la pagina la
        pinta un momento despues de "Seleccionar archivos". Antes el robot miraba una sola
        vez; ahora lo intenta hasta ESPERA_SEDE_S segundos antes de dar el error. Lo que
        vale es el panel Envio: la lista abierta tambien muestra los codigos."""
        self.sede_pedida = sede
        limite = time.time() + ESPERA_SEDE_S
        vistas: set[str] = set()
        while True:
            self.cerrar_aviso_celular()  # v10: tapa la lista de sedes
            if self.sede_elegida() == sede:
                return
            vistas |= self._elegir_sede(sede)
            self._pausa(0.5)
            if self.sede_elegida() == sede:
                return
            if time.time() > limite:
                break
            self._pausa(1)
        self._cerrar_lista()
        actual = self.sede_elegida()
        cap = self.captura("sin_sede")
        if actual:
            detalle = f"quedo escogida la {actual}"
        elif vistas:
            detalle = "la lista solo trae " + ", ".join(sorted(vistas))
        else:
            detalle = "no salio la lista de sedes"
        raise CambioPortal(
            f"no veo la sede {sede} en Cargar paquete: no la pude escoger, {detalle} (foto: {cap})"
        )

    def _elegir_sede(self, sede: str) -> set[str]:
        """Escoge la sede en la lista. Devuelve los codigos de sede que vio en ella."""
        vistas: set[str] = set()
        # 1) Una lista <select> de las de siempre.
        try:
            listas = self.page.locator("select")
            for i in range(listas.count()):
                s = listas.nth(i)
                opciones = s.locator("option").all_inner_texts()
                for j, o in enumerate(opciones):
                    codigos = RE_COD_SEDE.findall(o)
                    vistas.update(codigos)
                    if sede in codigos:
                        s.select_option(index=j)
                        return vistas
        except Exception:  # adorno: esa lista no se deja leer; se prueba la lista del portal nuevo
            pass
        # 2) La lista del portal nuevo ("Elige la sede"): un clic la abre y otro escoge.
        for abridor in self._abridores_sede():
            try:
                abridor.click(timeout=5000)
            except Exception:  # adorno: ese control no se dejo abrir; se prueba el siguiente
                continue
            fin = time.time() + 2.5
            while time.time() < fin:
                for el, txt in self._renglones_visibles():
                    codigos = RE_COD_SEDE.findall(txt)
                    vistas.update(codigos)
                    if sede in codigos:
                        try:
                            el.click(timeout=5000)
                            return vistas
                        except Exception:  # adorno: el renglon se movio; se vuelve a mirar
                            pass
                self._pausa(0.3)
            self._cerrar_lista()
        return vistas

    def _abridores_sede(self) -> list:
        """Los controles que pueden abrir la lista de sedes, sin repetir, en orden."""
        # El de la etiqueta va de ultimo: al lado de "Sede" hay un boton (i) de ayuda.
        candidatos = (
            self.page.get_by_role("combobox", name=re.compile(r"sede", re.I)),
            self.page.get_by_text(re.compile(r"^\s*Elige la sede\s*$", re.I)),
            self.page.locator("[aria-haspopup=listbox]"),
            self.page.get_by_role("combobox"),
            self.page.get_by_label(re.compile(r"Sede", re.I)),
        )
        vistos: list = []
        for loc in candidatos:
            try:
                for i in range(min(loc.count(), 5)):
                    el = loc.nth(i)
                    if el.is_visible():
                        vistos.append(el)
            except (
                Exception
            ):  # adorno: ese localizador no sirve en esta pagina; se prueba el siguiente
                continue
        return vistos[:6]

    def _renglones_visibles(self) -> list:
        """Los renglones de la lista abierta: role=option, los li, o lo que diga "<codigo> -"."""
        for loc in (
            self.page.get_by_role("option"),
            self.page.locator("li"),
            self.page.get_by_text(re.compile(r"(?<!\d)\d{12}\s*\u00b7")),
        ):
            vistos = []
            try:
                for i in range(min(loc.count(), 60)):
                    el = loc.nth(i)
                    if el.is_visible():
                        vistos.append((el, el.inner_text(timeout=2000)))
            except Exception:  # adorno: la lista se esta pintando; se vuelve a mirar
                continue
            if any(RE_COD_SEDE.search(txt) for _, txt in vistos):
                return vistos
        return []

    def _cerrar_lista(self) -> None:
        try:
            self.page.keyboard.press("Escape")
        except Exception:  # adorno: no habia nada abierto
            pass

    def _contadores(self, t: str) -> dict:
        def num(etiqueta: str):
            m = re.search(etiqueta + r"\s*:?\s*(\d+)", t)
            return int(m.group(1)) if m else None

        return {
            # El 11-12-2026 el portal cambio "Facturas completas" por "Facturas para enviar"
            # (pantallazo de Yesid, HUS591699). Con el letrero viejo el robot no veia el
            # numero y dejaba todas en REVISAR ("el portal dice None..."). Se leen los dos.
            "completas": num(r"Facturas\s+(?:completas|para\s+enviar)"),
            "pendientes": num(r"Facturas pendientes"),
            "sin_asociar": num(r"Archivos sin asociar"),
        }

    def cargar(self, facturas: list[Factura]) -> tuple[list[str], list[str]]:
        """Escoge los archivos y espera a que el portal los lea. Devuelve (problemas, avisos)."""
        archivos = [p for f in facturas for p in f.subir]
        nombres = {k: v for f in facturas for k, v in f.nombres.items()}
        sede = facturas[0].sede or SEDE  # v9: un envio lleva facturas de una sola sede
        self.ir("/cargar-paquete", esperar="Seleccionar archivos")
        self._limpiar_cargue()
        self._asegurar_sede(sede)
        rutas = self.rutas_para_subir(archivos, nombres=nombres)
        try:
            self._escoger(rutas)
        except Exception:
            # Si el navegador no lee del servidor, se copian a una carpeta local.
            rutas = self.rutas_para_subir(archivos, todo_local=True, nombres=nombres)
            self.ir("/cargar-paquete", esperar="Seleccionar archivos")
            self._limpiar_cargue()
            self._asegurar_sede(sede)
            self._escoger(rutas)
        return self._esperar_lectura(facturas, len(archivos))

    def rutas_para_subir(
        self, archivos: list[Path], todo_local: bool = False, nombres: dict | None = None
    ) -> list[str]:
        """Las rutas que se le dan al navegador, con el nombre que pide el portal.

        El que no tiene el nombre que pide el portal (la extension en mayuscula, o un
        nombre que no se pudo corregir en el servidor) se copia con el nombre bueno a
        tmp\\renombrados; con todo_local se copia todo a tmp\\subir. Aqui no se
        cambia nada en la carpeta del servidor.
        """
        nombres = nombres or {}
        carpeta = self.tmp / ("subir" if todo_local else "renombrados")
        if carpeta.exists():
            shutil.rmtree(carpeta, ignore_errors=True)
        rutas = []
        for p in archivos:
            nombre = nombres.get(str(p)) or nombre_portal(p.name)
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
        esperadas = {norm(f.numero) for f in facturas}
        otras_antes: set[str] | None = None
        otras_desde = 0.0
        leidos = 0
        while True:
            if "/cargar-paquete" not in self.page.url:
                break  # alguien oprimio Enviar paquete, o la ventana se fue a otra pagina
            self.cerrar_aviso_celular()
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
            # El portal lee el numero de la factura dentro del XML: si muestra otra factura
            # (HUS589650 en la carpeta de la HUS589652, 10-12-2026), no se espera 2 minutos.
            otras = {norm(x) for x in RE_FACTURA_EN_CARGUE.findall(t)} - esperadas
            if otras and c["completas"] is not None and (leidos >= n or leidos == 0):
                if otras != otras_antes:
                    otras_antes, otras_desde = otras, time.time()
                elif time.time() - otras_desde >= 8:
                    break
            else:
                otras_antes = None
            if time.time() > limite:
                break
            if time.time() - aviso > 15:
                log(
                    f"      ... el portal sigue leyendo los archivos ({leidos} de {n} leidos);"
                    " no toque esta ventana"
                )
                aviso = time.time()
            self._pausa(1)
        if "/cargar-paquete" not in self.page.url:
            if self.en_envio():
                return [], []  # alguien la mando a mano: procesar_paquete sigue con el resumen
            cap = self.captura("cargue_otra_pagina")
            return [
                f"la ventana se fue de Cargar paquete a {self.page.url} mientras el portal leia"
                f" los archivos (alguien la toco?) (foto: {cap})"
            ], []
        c = self._contadores(t)
        problemas = []
        if c["completas"] is None:
            problemas.append(
                'no veo en Cargar paquete el numero de "Facturas para enviar": el portal pudo'
                " cambiar otra vez ese letrero. Mande la foto a Claude"
            )
        elif c["completas"] != len(facturas):
            problemas.append(
                f"el portal dice {c['completas']} factura(s) para enviar y deberian ser {len(facturas)}"
            )
        if c["pendientes"]:
            problemas.append(f"facturas pendientes: {c['pendientes']}")
        if c["sin_asociar"]:
            problemas.append(f"archivos sin asociar: {c['sin_asociar']}")
        for f in facturas:
            if not re.search(r"Factura\s+" + re.escape(f.numero) + r"(?![0-9])", t):
                problemas.append(f"el portal no muestra la factura {f.numero}")
        if not habil:
            problemas.append("el boton Radicar facturas (antes Enviar paquete) no se habilito")
        otras = {norm(x) for x in RE_FACTURA_EN_CARGUE.findall(t)} - esperadas
        if otras:
            problemas.append(
                "el portal leyo en el paquete la factura " + ", ".join(sorted(otras)) + ": el XML"
                " (o el RIPS) de la carpeta es de otra factura. Ponga el de esta factura"
            )
        avisos = []
        if re.search(r"(?i)sin identificar", t):
            avisos.append("el portal marco un soporte sin identificar")
        if re.search(r"(?i)falta (?:un|el) soporte", t):
            avisos.append("el portal avisa que falta un soporte exigido")
        if avisos and self._boton_nuevo():
            # v10: desde el 18-12-2026 "Radicar facturas" manda aunque haya avisos ("los
            # avisos de soportes no lo detienen"). Yesid, 10-12-2026: la factura con avisos
            # no se manda asi, se corrige (CO-38). Por eso no se oprime el boton.
            detalle = "; ".join(lineas_de_aviso(t)[:6]) or "; ".join(avisos)
            problemas.append(
                "Revisa las facturas muestra avisos de soportes, y Radicar facturas la mandaria"
                f" asi: NO se mando (CO-38). Avisos: {detalle}"
            )
        return problemas, avisos

    def _confirmar_si_pregunta(self) -> bool:
        """Confirma una pregunta simple ("Enviar el paquete?"); una de avisos, nunca."""
        try:
            dialogo = self.page.locator("[role=dialog], [role=alertdialog], .modal, dialog[open]")
            for i in range(dialogo.count()):
                d = dialogo.nth(i)
                if not d.is_visible():
                    continue
                texto = d.inner_text()
                if RE_AVISOS.search(texto) or RE_LINEA_AVISO.search(texto):
                    raise self._con_avisos(self.texto())
                b = primero(
                    d.get_by_role(
                        "button",
                        name=re.compile(r"^\s*(Enviar|Confirmar|Aceptar|S\w,? enviar)\s*$", re.I),
                    )
                )
                if b is not None:
                    log(
                        f"      El portal pregunto: {compacto(texto, 160)} -> {b.inner_text().strip()}"
                    )
                    b.click()
                    return True
        except ConAvisos:
            raise
        except (
            Exception
        ):  # adorno: si ahora no se puede mirar, la vuelta siguiente del envio mira otra vez
            pass
        return False

    def _con_avisos(self, t: str) -> ConAvisos:
        cap = self.captura("avisos_de_soportes")
        txt = self.guardar_texto("avisos_de_soportes", t)
        lineas = lineas_de_aviso(t) + [m for tipo, m in DIALOGOS if m and tipo != "beforeunload"]
        detalle = "; ".join(lineas[:8]) if lineas else "la pagina no dice cual soporte"
        return ConAvisos(
            "el portal mostro Avisos de soportes y pedia confirmar para mandarla asi. NO se mando"
            f" (Yesid, 10-12-2026: los avisos se corrigen). Avisos: {detalle} (foto: {cap};"
            f" texto de la pagina: {txt})",
            lineas,
        )

    def aviso_no_salio(self) -> str:
        """El aviso rojo de "No se pudo preparar el paquete...", o "" si no esta."""
        m = RE_NO_SALIO.search(self.texto())
        return compacto(m.group(0), 240) if m else ""

    def enviar(self) -> str:
        self.cerrar_aviso_celular()
        b = self._boton_enviar()
        if b is None:
            raise CambioPortal("no encontre el boton Radicar facturas (antes Enviar paquete)")
        # v9: nunca se manda con otra sede. Si el panel Envio muestra otra, no se envia.
        pedida = getattr(self, "sede_pedida", "")
        elegida = self.sede_elegida()
        if pedida and elegida and elegida != pedida:
            cap = self.captura("otra_sede")
            raise CambioPortal(
                f"antes de enviar, la sede escogida era la {elegida} y no la {pedida}:"
                f" no se envio (foto: {cap})"
            )
        antes = self.aviso_no_salio()
        if antes:
            cap = self.captura("paquete_no_salio")
            raise PaqueteNoSalio(f"antes de enviar, el portal ya decia: {antes} (foto: {cap})")
        del DIALOGOS[:]
        red = self._vigilar_red()
        try:
            b.click()
            self._esperar_envio(red)
        finally:
            self._soltar_red(red)
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=60000)
        except Exception:  # adorno: la pagina puede seguir cargando; leer_resultado() espera y mira
            pass
        return self.page.url

    def _vigilar_red(self) -> dict:
        """Cuenta lo que la pagina manda y consulta despues de Enviar paquete."""
        red: dict = {"vuelo": set(), "posts": 0, "ultimo": time.time(), "cbs": []}

        def sale(req) -> None:
            try:
                if RE_RUIDO.search(req.url):
                    return
                if req.method in ("POST", "PUT", "PATCH"):
                    red["vuelo"].add(id(req))
                    red["posts"] += 1
                    red["ultimo"] = time.time()
                elif req.resource_type in ("xhr", "fetch", "document"):
                    red["ultimo"] = time.time()
            except Exception:  # adorno: un evento de red que no se deja leer no cambia la espera
                pass

        def llega(req) -> None:
            try:
                if id(req) in red["vuelo"]:
                    red["vuelo"].discard(id(req))
                    red["ultimo"] = time.time()
                elif req.resource_type in ("xhr", "fetch", "document"):
                    red["ultimo"] = time.time()
            except Exception:  # adorno: un evento de red que no se deja leer no cambia la espera
                pass

        for evento, cb in (("request", sale), ("requestfinished", llega), ("requestfailed", llega)):
            try:
                self.page.on(evento, cb)
                red["cbs"].append((evento, cb))
            except Exception:  # adorno: sin ese oyente, la espera se guia por la pagina y el tope
                pass
        return red

    def _soltar_red(self, red: dict) -> None:
        for evento, cb in red["cbs"]:
            try:
                self.page.remove_listener(evento, cb)
            except Exception:  # adorno: quitar el oyente; si ya no estaba, no pasa nada
                pass

    def _esperar_envio(self, red: dict) -> None:
        """Despues del clic: hasta el resumen del envio, o hasta saber que no va a llegar.

        Antes se esperaba 20 minutos a ciegas; el 10-12-2026 las ventanas se quedaban
        pegadas en el recuadro de "Avisos de soportes", que espera un segundo clic."""
        t0 = time.time()
        aviso = t0
        confirmado = False
        quieto_desde, huella_t = t0, None
        while True:
            url = self.page.url
            if "/facturas/envios/" in url:
                return
            ya = time.time()
            if self.en_login():
                cap = self.captura("envio_login")
                raise EnvioDudoso(
                    f"el portal pidio entrar de nuevo justo despues de Enviar paquete (foto: {cap})"
                )
            if "/cargar-paquete" not in url:
                self._pausa(3)
                if "/facturas/envios/" in self.page.url:
                    return
                cap = self.captura("envio_otra_pagina")
                raise EnvioDudoso(
                    f"la ventana se fue de Cargar paquete a {self.page.url} sin mostrar el resumen"
                    f" del envio (alguien la toco?) (foto: {cap})"
                )
            t = self.texto()
            if RE_AVISOS.search(t) or any(
                RE_AVISOS.search(m) for tipo, m in DIALOGOS if tipo != "beforeunload"
            ):
                raise self._con_avisos(t)
            m = RE_NO_SALIO.search(t)
            if m:
                cap = self.captura("paquete_no_salio")
                raise PaqueteNoSalio(f"el portal dijo: {compacto(m.group(0), 240)} (foto: {cap})")
            m = RE_ERROR_ENVIO.search(t)
            if m:
                cap = self.captura("envio_error")
                raise EnvioDudoso(f"el portal dijo: {compacto(m.group(0), 240)} (foto: {cap})")
            if not confirmado and ya - t0 > 4:
                confirmado = self._confirmar_si_pregunta()
            h = hash(re.sub(r"\d+", "", t))
            if h != huella_t:
                huella_t, quieto_desde = h, ya
            if not red["vuelo"] and ya - max(quieto_desde, red["ultimo"]) > QUIETO_S:
                cap = self.captura("envio_quieto")
                txt = self.guardar_texto("envio_quieto", t)
                if red["posts"] == 0:
                    raise PaqueteNoSalio(
                        f"el clic en Enviar paquete no hizo nada en {QUIETO_S} s: no salio nada"
                        f" (foto: {cap})"
                    )
                raise EnvioDudoso(
                    f"el portal se quedo quieto {QUIETO_S} s despues de Enviar paquete, sin el"
                    f" resumen del envio (foto: {cap}; texto de la pagina: {txt})"
                )
            if ya - t0 > TOPE_ENVIO_S:
                cap = self.captura("envio_tope")
                raise EnvioDudoso(
                    f"en {TOPE_ENVIO_S // 60} minutos el portal no mostro el resumen del envio"
                    f" (foto: {cap})"
                )
            if ya - aviso > 15:
                sub = f", {len(red['vuelo'])} subiendo" if red["vuelo"] else ""
                log(
                    f"      ... esperando el resumen del envio ({ya - t0:.0f} s{sub});"
                    " no toque esta ventana"
                )
                aviso = ya
            self._pausa(1)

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
        except (
            Exception
        ):  # adorno: la tabla cambio mientras se leia; se mira la tarjeta y la otra vuelta relee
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
            except Exception:  # adorno: si no recarga, la vuelta siguiente lo intenta otra vez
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
    veredicto, detalle = comparar_huellas(
        leer_acuse(portal.ultimo_acuse), f.subir, otros, f.nombres
    )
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


def _uno_por_uno(portal, reg, facturas, args, mis, reintento, por_que: str) -> dict[str, str]:
    """Un paquete de varias facturas que no salio bien: se manda cada una sola (opcion 4)."""
    log(f"      {por_que}: las mando una por una para ver cual es.")
    salida: dict[str, str] = {}
    for f in facturas:
        salida.update(procesar_paquete(portal, reg, [f], args, mis, reintento))
    return salida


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
        if not (no_esta and f.numero not in reg.enviadas):
            r = solo_acuse(portal, reg, f)
            if (
                r == R_RECHAZADA
                and getattr(args, "reintentar_rechazadas", False)
                and not rechazada_sin_cambios(f, reg)
            ):
                # v10: el portal solo la tiene rechazada, y su carpeta cambio desde ese
                # rechazo: se vuelve a mandar (pasa antes por la revision por dentro).
                log(f"      {f.numero}: el portal la rechazo antes; la mando otra vez corregida.")
            elif r != "NO_ESTA":
                salida[f.numero] = r
                continue
        # Por dentro: que el XML, el RIPS, el CUV y los PDF sean de esta factura (v5).
        problemas, notas = revisar_contenido(f)
        for n in notas:
            if n not in f.notas:
                f.notas.append(n)
        if problemas:
            reg.anotar(
                f, R_REVISAR, detalle="NO se envio: " + "; ".join(problemas), subidos=f.subir
            )
            reg.anotar_huella(f, huella_paquete(f))  # v7: no se repite mientras siga igual
            log(f"      [!] {f.numero}: {compacto('; '.join(problemas), 220)}")
            salida[f.numero] = R_REVISAR
            continue
        a_enviar.append(f)
    if not a_enviar:
        return salida
    if len({f.sede or SEDE for f in a_enviar}) > 1:
        # v9: el portal pide una sola sede por envio.
        salida.update(
            _uno_por_uno(
                portal, reg, a_enviar, args, mis, reintento, "Son facturas de sedes distintas"
            )
        )
        return salida

    huellas = {f.numero: huella_paquete(f) for f in a_enviar}  # v7: lo que vio el portal
    problemas, avisos = portal.cargar(a_enviar)
    if portal.en_envio():
        # Alguien oprimio Enviar paquete en la ventana del robot mientras el portal leia.
        log("      [!] Alguien oprimio Enviar paquete en esta ventana: sigo con ese envio.")
        for f in a_enviar:
            reg.anotar(
                f,
                R_ENVIANDO,
                subidos=f.subir,
                detalle="la mando alguien a mano en la ventana del robot",
            )
        salida.update(leer_resultado(portal, reg, a_enviar, args, portal.page.url, avisos))
        return salida
    if problemas:
        if len(a_enviar) > 1:
            salida.update(
                _uno_por_uno(
                    portal,
                    reg,
                    a_enviar,
                    args,
                    mis,
                    reintento,
                    "El portal no vio completo el paquete",
                )
            )
            return salida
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
    except ConAvisos as e:
        # Yesid, 10-12-2026: "revisar los avisos y corregirlos". No se manda asi.
        if len(a_enviar) > 1:
            salida.update(
                _uno_por_uno(
                    portal,
                    reg,
                    a_enviar,
                    args,
                    mis,
                    reintento,
                    "El portal mostro avisos en el paquete",
                )
            )
            return salida
        for f in a_enviar:
            reg.anotar(f, R_REVISAR, detalle=f"NO se envio: {e}", subidos=f.subir)
            reg.anotar_huella(f, huellas.get(f.numero, ""))
            salida[f.numero] = R_REVISAR
        log(f"      [!] {compacto(str(e), 260)}")
        return salida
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
    except EnvioDudoso as e:
        # No se sabe si salio: se espera, se busca en el portal y solo si no esta se repite.
        for f in a_enviar:
            reg.anotar(f, R_ERROR, detalle=f"ENVIO DUDOSO: {e}", subidos=f.subir)
            salida[f.numero] = R_ERROR
        log(f"      [!] {compacto(str(e), 220)}")
        if reintento:
            log(
                "      Paso otra vez: queda en ERROR. Al volver a correr, primero la busca en el portal."
            )
            return salida
        log(f"      No se si salio: espero {PAUSA_DUDOSO_S} s, la busco en el portal y solo si no")
        log("      esta la mando otra vez.")
        portal._pausa(PAUSA_DUDOSO_S)
        salida.update(procesar_paquete(portal, reg, a_enviar, args, mis, reintento=True))
        return salida
    salida.update(leer_resultado(portal, reg, a_enviar, args, envio_url, avisos))
    return salida


def leer_resultado(
    portal: Portal, reg: Registro, a_enviar: list[Factura], args, envio_url: str, avisos: list[str]
) -> dict[str, str]:
    """El resumen del envio: lo radicado baja su acuse; lo que sigue validando, al final."""
    salida: dict[str, str] = {}
    espera = getattr(args, "espera", None) or (
        ESPERA_UNA_S if len(a_enviar) == 1 else ESPERA_PAQUETE_S
    )
    envio, estados = portal.resultado(envio_url, a_enviar, espera)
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
            reg.anotar_huella(f, huella_paquete(f))  # v10: no se repite mientras siga igual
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
            ctx = p.chromium.launch_persistent_context(str(perfil), **kw)
        except Exception as e:  # el siguiente navegador
            error = e
            continue
        quitar_aviso_celular_siempre(ctx)
        return ctx
    raise SystemExit(f"No pude abrir el navegador: {error}")


def quitar_aviso_celular_siempre(ctx) -> bool:
    """v10: pone en el navegador el guion que le da "Mas tarde" a la ventana del celular
    cada vez que sale, en cualquier pagina (JS_QUITAR_CELULAR). Si no se puede, el robot
    la sigue cerrando al abrir cada pagina (cerrar_aviso_celular)."""
    try:
        ctx.add_init_script(script=JS_QUITAR_CELULAR)
    except Exception as e:  # adorno: queda cerrar_aviso_celular en cada pagina
        log(f"  (no pude poner el vigilante de la ventana del celular: {compacto(str(e), 120)})")
        return False
    log(
        '  La ventana del celular ("Recibe los avisos por mensaje de texto") sale en cada'
        ' pagina: el robot le da "Mas tarde" cada vez, solo. No guarda el celular.'
    )
    return True


def resumen_local(facturas: list[Factura], reg: Registro, args) -> dict[str, list[Factura]]:
    grupos: dict[str, list[Factura]] = {
        "con_acuse": [],
        "revisar": [],
        "buscar_acuse": [],
        "rechazadas": [],
        "sin_cambio": [],
        "enviar": [],
    }
    reintentar = getattr(args, "reintentar_revisar", False)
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
        elif previo == R_RECHAZADA and rechazada_sin_cambios(f, reg):
            grupos["rechazadas"].append(f)  # v10: su carpeta sigue igual que en el rechazo
        elif not reintentar and sin_cambios(f, reg):
            grupos["sin_cambio"].append(f)  # v7: no se mando y su carpeta sigue igual
        else:
            grupos["enviar"].append(f)
    return grupos


def retenida_por_nota(f: Factura) -> bool:
    """La carpeta tiene una nota que dice que no va, o que usted no autorizo."""
    return bool(f.nota) and retencion(f.nota) in f.revisar


def lo_que_falta(grupos: dict[str, list[Factura]]) -> dict[str, int]:
    """v7: lo que todavia tiene que pasar para que todo quede listo."""
    return {
        "enviar": len(grupos["enviar"]),
        "acuse": len(grupos["buscar_acuse"]),
        "equipo": sum(1 for f in grupos["revisar"] if not retenida_por_nota(f)),
        "sin_cambio": len(grupos["sin_cambio"]),
    }


def organizar_acuses(
    raiz: Path, descargas: Path, salida: Path, reg: Registro, solo_nuevos: bool = False
) -> int:
    """Pasa cada acuse de DESCARGAS DE ACUSE a la carpeta de su ENV. Nunca pisa nada.

    v8 (Yesid, 14-12-2026: "en sus respectivas carpetas como se habia acordado, dejandolos
    solo asi"): el acuse se mueve, no se copia, y en DESCARGAS DE ACUSE solo quedan los que
    hay que revisar: en el ENV hay otro distinto, la factura esta en varios ENV o no se
    encontro su carpeta. Si en el ENV ya estaba igual (la copia de antes de la v8), el de
    DESCARGAS se guarda en la carpeta de salida, ACUSES_QUITADOS_DE_DESCARGAS.

    Con solo_nuevos (v7, al final de cada vuelta del modo TODO) no vuelve a comparar las
    huellas de los acuses que ya estaban en su ENV: con miles de acuses eso tarda mucho."""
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
    log("  Cada uno pasa a la carpeta de su ENV, y se comparan sus huellas SHA-256")
    log("  con los archivos de su carpeta.")
    respaldo = salida / "ACUSES_QUITADOS_DE_DESCARGAS"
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
        ya_estaba = False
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
            res, det, ya_estaba = pasar_acuse(origen, destino, respaldo)
        ver, det_h = "", ""
        carpeta = de_la_factura.get((fac, str(destinos[0]))) if len(destinos) == 1 else None
        if carpeta is not None and not (solo_nuevos and ya_estaba):
            f = armar_factura(carpeta)
            donde = origen if origen.exists() else Path(hacia)  # el acuse, donde haya quedado
            ver, det_h = comparar_huellas(
                leer_acuse(donde), f.subir, otros_de_la_carpeta(f), f.nombres
            )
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
    quedan = sum(1 for _, origen in acuses if origen.exists())
    olvidar_listados()  # lo que sigue en esta vuelta ve las carpetas como quedaron
    log("")
    log("=" * 72)
    log(f"  ORGANIZAR ACUSES - {ahora()}  (cada acuse pasa a su ENV; v8)")
    for k, v in sorted(cuenta.items()):
        log(f"    {k}: {v}")
    log(f"  Quedan en {descargas.name} (para revisar): {quedan}")
    if any(k.startswith("QUITADO DE DESCARGAS") for k in cuenta):
        log(f"  Los que ya estaban iguales en su ENV quedaron guardados en {respaldo}")
    log("  Huellas SHA-256 del acuse contra la carpeta de la factura:")
    for k, v in sorted(cuenta_huellas.items()):
        log(f"    {k}: {v}")
    log(f"    Facturas de la carpeta que todavia no tienen acuse: {sin_acuse}")
    log(f"  Lista: {ruta_csv}")
    log("=" * 72)
    return 0


def no_dormir() -> None:
    """Mientras el robot trabaja, Windows no suspende el PC (para dejarlo solo de noche).

    Vale mientras el robot este abierto; al cerrarlo, Windows vuelve a lo de siempre.
    No cambia ninguna configuracion del PC."""
    if os.name != "nt":
        return
    try:
        import ctypes

        es_continuo, es_sistema = 0x80000000, 0x00000001
        if not ctypes.windll.kernel32.SetThreadExecutionState(es_continuo | es_sistema):
            raise OSError("Windows contesto 0")
    except Exception as e:
        log(
            f"  [!] Windows no me dejo pedir que el PC no se suspenda ({e}). Si lo deja solo"
            " de noche, revise que el PC no entre en suspension."
        )


def corregir_en_servidor(
    facturas: list[Factura], salida: Path, ventana: str, args, decididas: dict[str, bool]
) -> tuple[list[Factura], dict[str, int]]:
    """v5: corrige en \\prime los nombres y quita las copias HUSnnn.pdf (Yesid, 10-12-2026).

    No toca lo que ya tiene acuse (esta radicado) ni las carpetas con una nota de que no
    van. Cada factura corregida se vuelve a armar con lo que quedo en su carpeta."""
    total = {"facturas": 0, "renombrados": 0, "quitados": 0, "fallas": 0}
    nuevas: list[Factura] = []
    aviso = time.time()
    for i, f in enumerate(facturas, 1):
        if not (f.correcciones or f.quitar) or f.tiene_acuse() or (f.nota and nota_no_va(f.nota)):
            nuevas.append(f)
            continue
        r = aplicar_correcciones(f, salida, ventana)
        total["facturas"] += 1
        for k in ("renombrados", "quitados", "fallas"):
            total[k] += r[k]
        nf = armar_factura(f.carpeta, args.enviar_sin_tipificar)
        nf.descargas = f.descargas
        soltar_notas([nf], decididas)
        nf.notas[:0] = [m for m in r["mensajes"] if m not in nf.notas]
        nuevas.append(nf)
        if time.time() - aviso > 10:
            log(f"      ... corrigiendo en el servidor: {i} de {len(facturas)} facturas")
            aviso = time.time()
    return nuevas, total


def mostrar_plan_correcciones(facturas: list[Factura]) -> None:
    """Opcion 1: lo que las opciones 3, 4 y 7 corregirian en el servidor (no cambia nada)."""
    plan = [f for f in facturas if (f.correcciones or f.quitar) and not f.tiene_acuse()]
    if not plan:
        return
    n_c = sum(len(f.correcciones) for f in plan)
    n_q = sum(len(f.quitar) for f in plan)
    log("")
    log(
        f"  Las opciones 3, 4 y 7 corrigen en el servidor {n_c} nombre(s) y quitan {n_q}"
        f" copia(s), en {len(plan)} factura(s). Por ejemplo:"
    )
    ejemplos = [
        f"    {f.numero}: {o.name} -> {nuevo} ({motivo})"
        for f in plan
        for o, nuevo, motivo in f.correcciones
    ] + [f"    {f.numero}: se quita {o.name} ({motivo})" for f in plan for o, motivo in f.quitar]
    for x in ejemplos[:15]:
        log(x)
    if len(ejemplos) > 15:
        log(f"    ... y {len(ejemplos) - 15} mas.")


CAMPOS_INCONSISTENCIAS = ["Gestor", "Carpeta_ENV", "Factura", "Estado", "Que_hacer", "Notas"]


def informe_inconsistencias(facturas: list[Factura], salida: Path) -> tuple[Path, int, int]:
    """Opcion 7: la lista de lo que hay que arreglar a mano en las carpetas.

    Mira los nombres y, por dentro, el XML, el RIPS y el CUV de cada factura sin acuse.
    Devuelve (ruta, facturas para revisar, facturas corregidas o con nota)."""
    filas: list[dict] = []
    revisar = notas_n = 0
    aviso = time.time()
    for i, f in enumerate(facturas, 1):
        if f.tiene_acuse():
            continue
        problemas, notas = revisar_contenido(f, pdfs=False)
        todo = list(f.revisar) + problemas
        notas = f.notas + notas
        if not todo and not notas:
            continue
        revisar += bool(todo)
        notas_n += not todo
        filas.append(
            {
                "Gestor": f.gestor,
                "Carpeta_ENV": str(f.env),
                "Factura": f.numero,
                "Estado": "REVISAR - NO SE ENVIA" if todo else "LISTA (con notas)",
                "Que_hacer": compacto("; ".join(todo), 900),
                "Notas": compacto("; ".join(notas), 900),
            }
        )
        if time.time() - aviso > 10:
            log(f"      ... mirando por dentro: {i} de {len(facturas)} facturas")
            aviso = time.time()
    filas.sort(key=lambda x: (x["Estado"] != "REVISAR - NO SE ENVIA", x["Gestor"], x["Factura"]))
    ruta = salida / f"INCONSISTENCIAS_{dt.datetime.now():%d%m%Y_%H%M%S}.csv"
    with open(ruta, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS_INCONSISTENCIAS, delimiter=";")
        w.writeheader()
        w.writerows(filas)
    return ruta, revisar, notas_n


def ronda_final(portal, reg: Registro, args, mis, vistas: list[Factura], cuenta: dict) -> None:
    """Al terminar (v5): baja los acuses que quedaron validando y repite una vez lo que fallo.

    Lo que fallo se busca primero en el portal, asi que no se manda dos veces."""

    def ultimo(f: Factura) -> str:
        return reg.ultimos.get(f.numero, {}).get("Resultado", "")

    por_acuse = [f for f in vistas if ultimo(f) in (R_PENDIENTE, R_RADICADA_SIN_ACUSE)]
    por_repetir = [f for f in vistas if ultimo(f) == R_ERROR]
    if not por_acuse and not por_repetir:
        return
    log("")
    log(
        f"  RONDA FINAL ({ahora()}): {len(por_acuse)} acuse(s) por bajar y {len(por_repetir)}"
        " factura(s) con error para intentar otra vez."
    )
    if por_acuse:
        log("  Espero 1 minuto a que el portal termine de validar los ultimos envios...")
        portal._pausa(60)
    trabajo = por_acuse + por_repetir
    for i, f in enumerate(trabajo, 1):
        previo = ultimo(f)
        log(f"  [final {i}/{len(trabajo)}] {f.numero}  ({previo})")
        try:
            if previo == R_ERROR:
                r = procesar_paquete(portal, reg, [f], args, mis, reintento=True).get(f.numero, "?")
            else:
                r = solo_acuse(portal, reg, f)
                if r == "NO_ESTA":
                    r = previo
        except Exception as e:  # noqa: BLE001 - se anota y se sigue
            log(f"      [!] {compacto(str(e), 200)}")
            if portal.cerrado():
                break
            continue
        if r != previo:
            cuenta[previo] = cuenta.get(previo, 0) - 1
            if cuenta[previo] <= 0:
                cuenta.pop(previo)
            cuenta[r] = cuenta.get(r, 0) + 1
        log(f"      -> {r}")


# ---------------------------------------------------------------------------
# 6. v7: todo en un solo comando, con vueltas hasta que no quede nada (11-12-2026)
# ---------------------------------------------------------------------------

AVANCE = CON_ACUSE | {R_PENDIENTE, R_RADICADA_SIN_ACUSE}  # la factura ya llego al portal


@dataclass
class Vuelta:
    """Lo que se leyo de las carpetas al empezar una vuelta."""

    todas: list
    facturas: list
    grupos: dict
    trabajo_acuse: list
    pendientes: list


def ventanas_para(facturas: int) -> int:
    """Cuantas ventanas abre el modo TODO: una por cada 30 facturas, de 1 a 4.

    Lo propuso Claude el 11-12-2026: cada ventana pide entrar al portal con el codigo del
    correo, y con pocas facturas no vale la pena."""
    return max(1, min(4, -(-facturas // FACTURAS_POR_VENTANA)))


def ruta_estado(salida: Path, parte: int, partes: int) -> Path:
    return salida / "VENTANAS" / f"estado_ventana_{parte}de{partes}.txt"


def escribir_estado(
    salida: Path, parte: int, partes: int, estado: str, hechas: int = 0, total: int = 0
) -> None:
    """Como va una ventana del modo TODO, para la ventana 1: ESTADO;hechas;total;hora;pid."""
    ruta = ruta_estado(salida, parte, partes)
    texto = f"{estado};{hechas};{total};{ahora()};{os.getpid()}"
    for intento in range(3):
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            tmp = ruta.with_name(ruta.name + ".parcial")
            tmp.write_text(texto, encoding="utf-8")
            os.replace(tmp, ruta)
            return
        except OSError as e:
            if intento == 2:
                avisar_una_vez(
                    f"estado {ruta}",
                    f"  [!] No pude anotar como va esta ventana en {ruta} ({e}).",
                )
            else:
                time.sleep(0.3)


def leer_estado(salida: Path, parte: int, partes: int) -> list[str]:
    try:
        return ruta_estado(salida, parte, partes).read_text(encoding="utf-8").strip().split(";")
    except OSError:
        return [""]


def estado_hija(args, estado: str, hechas: int = 0, total: int = 0) -> None:
    """Las ventanas que abre el modo TODO le cuentan a la ventana 1 como van."""
    if getattr(args, "hija", False):
        escribir_estado(Path(args.salida), args.parte, args.partes, estado, hechas, total)


def titulo_de_ventana(texto: str) -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleTitleW(texto)
    except Exception:  # adorno: el titulo solo sirve para ubicar la ventana en la barra
        pass


def esperar_para_cerrar(bien: bool) -> None:
    """Una ventana que abrio el modo TODO: si todo salio bien se cierra sola en un minuto;
    si no, espera Enter, para que se pueda leer lo que paso."""
    if os.name != "nt":
        return
    try:
        if not bien:
            input("  Lea lo de arriba y oprima Enter para cerrar esta ventana: ")
            return
        import msvcrt

        log("  Esta ventana se cierra sola en 1 minuto (o ya mismo, con cualquier tecla).")
        fin = time.time() + 60
        while time.time() < fin and not msvcrt.kbhit():
            time.sleep(0.5)
    except (EOFError, OSError, KeyboardInterrupt):  # adorno: sin teclado, se cierra y ya
        pass


def comando_hija(args, parte: int, partes: int) -> list[str]:
    """El robot de la ventana `parte`: masivo y solo con sus carpetas ENV.

    No hace otro piloto: la ventana 1 ya lo hizo y usted dijo S."""
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--modo",
        "masivo",
        "--hija",
        "--parte",
        str(parte),
        "--partes",
        str(partes),
        "--carpeta",
        str(args.carpeta),
        "--salida",
        str(args.salida),
        "--portal",
        args.portal,
        "--factura-prueba",
        args.factura_prueba,
    ]
    if args.acuses:
        cmd += ["--acuses", args.acuses]
    if args.espera is not None:
        cmd += ["--espera", str(args.espera)]
    if args.navegador:
        cmd += ["--navegador", args.navegador]
    if args.chromium_ruta:
        cmd += ["--chromium-ruta", args.chromium_ruta]
    for bandera in (
        "por_env",
        "sin_corregir",
        "sin_revisar_portal",
        "enviar_sin_tipificar",
        "reintentar_rechazadas",
        "reintentar_revisar",
        "sin_cabeza",
        "si",
    ):
        if getattr(args, bandera, False):
            cmd.append("--" + bandera.replace("_", "-"))
    return cmd


def abrir_ventana(cmd: list[str], parte: int):
    """Abre la ventana `parte` del robot: en Windows, una ventana de consola nueva.

    Fuera de Windows (las pruebas) lo que escribe queda en VENTANAS\\ventana_<k>.txt."""
    import subprocess

    carpeta = Path(__file__).resolve().parent
    if os.name == "nt":
        return subprocess.Popen(cmd, cwd=str(carpeta), creationflags=subprocess.CREATE_NEW_CONSOLE)
    destino = Path(cmd[cmd.index("--salida") + 1]) / "VENTANAS"
    destino.mkdir(parents=True, exist_ok=True)
    with open(destino / f"ventana_{parte}.txt", "ab") as fh:
        return subprocess.Popen(
            cmd, cwd=str(carpeta), stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL
        )


def sesion_viva(portal) -> None:
    """Mientras espera, vuelve al tablero: asi el portal no cierra la sesion."""
    if portal.cerrado():
        return
    try:
        portal.ir("/tablero")
    except Exception as e:  # noqa: BLE001 - la vuelta siguiente lo intenta otra vez
        log(f"      (no pude volver al tablero: {compacto(str(e), 120)})")


class Orquestador:
    """v7: abre las ventanas 2 a N del modo TODO, de a una, y espera a que terminen.

    Abre la siguiente cuando la anterior ya entro al portal (o a los 25 minutos), para que
    no lleguen al correo varios codigos de 6 numeros a la vez."""

    def __init__(self, args, salida: Path):
        self.args = args
        self.salida = salida
        self.partes = 1
        self.siguiente = 2
        self.hijas: dict[int, object] = {}
        self.abierta: dict[int, float] = {}

    def arrancar(self, partes: int) -> None:
        self.partes = partes
        self.siguiente = 2
        for k in range(2, partes + 1):
            try:
                ruta_estado(self.salida, k, partes).unlink(missing_ok=True)
            except OSError as e:
                log(f"  [!] No pude borrar como iba la ventana {k} la vez pasada ({e}).")
        log("")
        log(f"  Abro las otras {partes - 1} ventana(s), de a una. En cada una entre al portal")
        log("  (correo, clave y el codigo del correo); cuando una entra, abro la siguiente.")
        self.revisar()

    def estado(self, k: int) -> list[str]:
        est = leer_estado(self.salida, k, self.partes)
        proc = self.hijas.get(k)
        if est[0] not in ESTADOS_FINALES and proc is not None and proc.poll() is not None:
            return ["CERRADA"]
        return est

    def revisar(self) -> None:
        """Abre la ventana siguiente si la anterior ya entro al portal. No se queda esperando."""
        while self.siguiente <= self.partes:
            previa = self.siguiente - 1
            if previa in self.abierta:
                entro = self.estado(previa)[0] in ESTADOS_ADENTRO
                if not entro and time.time() - self.abierta[previa] < ESPERA_VENTANA_S:
                    return
            k = self.siguiente
            self.siguiente += 1
            escribir_estado(self.salida, k, self.partes, "ABRIENDO")
            try:
                self.hijas[k] = abrir_ventana(comando_hija(self.args, k, self.partes), k)
            except OSError as e:
                escribir_estado(self.salida, k, self.partes, "NO SE ABRIO")
                log(
                    f"  [!] No pude abrir la ventana {k} de {self.partes} ({e}). Sus facturas"
                    " las hace esta ventana en la vuelta siguiente."
                )
                continue
            self.abierta[k] = time.time()
            log("")
            log(f"  >>> {ahora()} - ABRI LA VENTANA {k} DE {self.partes}. Entre al portal en el")
            log("      navegador de esa ventana: correo, clave y el codigo del correo.")
            return

    def faltan(self) -> list[int]:
        return [
            k
            for k in range(2, self.partes + 1)
            if k >= self.siguiente or self.estado(k)[0] not in ESTADOS_FINALES
        ]

    def como_van(self) -> str:
        textos = []
        for k in range(2, self.partes + 1):
            if k >= self.siguiente:
                textos.append(f"ventana {k}: sin abrir")
                continue
            est = self.estado(k)
            texto = est[0] or "ARRANCANDO"
            if est[0] == "TRABAJANDO" and len(est) >= 3:
                texto += f" {est[1]} de {est[2]}"
            textos.append(f"ventana {k}: {texto}")
        return "; ".join(textos)

    def esperar(self, portal) -> None:
        """Espera a que terminen las otras ventanas, sin dejar que el portal cierre la sesion."""
        if self.partes <= 1:
            return
        log("")
        log(f"  Esta ventana termino lo suyo ({ahora()}). Espero a las otras:")
        aviso = 0.0
        sesion = time.time()
        while True:
            self.revisar()
            if not self.faltan():
                break
            if time.time() - aviso >= 60:
                log(f"      {ahora()}  {self.como_van()}")
                aviso = time.time()
            if time.time() - sesion >= SESION_VIVA_S:
                sesion_viva(portal)
                sesion = time.time()
            portal._pausa(5)
        log(f"  Las otras ventanas terminaron: {self.como_van()}")


def esperar_vuelta(portal, segundos: float) -> None:
    """La pausa entre vueltas, con la sesion del portal viva."""
    if segundos <= 0:
        return
    hora = (dt.datetime.now() + dt.timedelta(seconds=segundos)).strftime("%H:%M")
    log("")
    log(f"  Vuelvo a leer todas las carpetas a las {hora}. Para pararlo: Ctrl+C.")
    fin = time.time() + segundos
    sesion = time.time()
    while time.time() < fin:
        portal._pausa(min(5.0, max(0.1, fin - time.time())))
        if time.time() - sesion >= SESION_VIVA_S:
            sesion_viva(portal)
            sesion = time.time()


def contar_lo_que_falta(vuelta: int, falta: dict[str, int]) -> None:
    log("")
    log("=" * 72)
    log(f"  FIN DE LA VUELTA {vuelta} ({ahora()}). Lo que queda:")
    log(f"    - para enviar, o repetir por un error:          {falta['enviar']}")
    log(f"    - enviadas, falta bajar el acuse:               {falta['acuse']}")
    log(f"    - para que el equipo corrija (lista REVISAR):   {falta['equipo']}")
    log(f"    - no se mandaron y su carpeta sigue igual:      {falta['sin_cambio']}")
    log("=" * 72)


def _cuando(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def armar_zip(salida: Path, revisar: Path | None) -> Path | None:
    """v7: un solo ZIP con lo que Claude necesita para revisar la corrida (se sube al chat)."""
    import zipfile

    archivos: list[Path] = []
    for patron in (
        "REGISTRO_RADICACION*.csv",
        "CORRECCIONES_EN_PRIME*.csv",
        f"{NOMBRE_HUELLAS}*.csv",
    ):
        archivos += sorted(salida.glob(patron))
    for patron in ("MIS_FACTURAS_*.xlsx", "ORGANIZAR_ACUSES_*.csv", "INCONSISTENCIAS_*.csv"):
        ultimo = max(salida.glob(patron), key=_cuando, default=None)
        if ultimo is not None:
            archivos.append(ultimo)
    if (salida / ARCHIVO_NOTAS).exists():
        archivos.append(salida / ARCHIVO_NOTAS)
    if revisar is not None and Path(revisar).exists():
        archivos.append(Path(revisar))
    destino = salida / NOMBRE_ZIP
    tmp = destino.with_name(destino.name + ".parcial")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for a in archivos:
                try:
                    z.write(a, a.name)
                except OSError as e:
                    log(f"     (no pude meter {a.name} en el ZIP: {e})")
        os.replace(tmp, destino)
    except OSError as e:
        log(f"  [!] No pude armar el ZIP {destino} ({e}).")
        return None
    return destino


def fase_final(
    raiz: Path,
    descargas: Path,
    salida: Path,
    reg: Registro,
    facturas: list[Factura],
    vuelta: int,
    hubo_cambios: bool,
    memoria: dict,
) -> None:
    """v7: al terminar cada vuelta: los acuses a su ENV, la lista REVISAR y el ZIP."""
    log("")
    log(f"  CIERRE DE LA VUELTA {vuelta} ({ahora()})")
    if hubo_cambios and descargas.is_dir():
        log("  1) Paso los acuses nuevos a la carpeta de su ENV (opcion 6)...")
        try:
            organizar_acuses(raiz, descargas, salida, reg, solo_nuevos=True)
        except Exception as e:  # noqa: BLE001 - quedan en DESCARGAS: se pasan en otra vuelta
            log(
                f"  [!] No pude organizar los acuses ({type(e).__name__}: {compacto(str(e), 200)})."
            )
    log("  2) La lista REVISAR para el equipo...")
    sys.modules.setdefault("radicar_coosalud_portal", sys.modules[__name__])
    try:
        import lista_revisar_coosalud as lr

        filas = lr.filas_revisar(raiz, salida, facturas=facturas, reg=reg)
        firma = sorted((x["Factura"], x["Estado"], x["Problema"]) for x in filas)
        if firma == memoria.get("firma"):
            log(f"     Igual que en la vuelta anterior: {memoria.get('revisar')}")
        else:
            ruta = salida / f"REVISAR_COOSALUD_{dt.datetime.now():%d%m%Y_%H%M}.xlsx"
            lr.escribir_excel(filas, ruta, raiz)
            memoria["firma"], memoria["revisar"] = firma, ruta
            log(f"     {len(filas)} factura(s) para corregir: {ruta}")
            if vuelta == 1 and hasattr(os, "startfile"):
                try:
                    os.startfile(str(ruta))  # noqa: S606 - abre el Excel en el PC del auditor
                except OSError as e:
                    log(f"     (el Excel no se abrio solo: {e}; abralo desde esa ruta)")
    except Exception as e:  # noqa: BLE001 - sin la lista, el robot sigue
        log(f"  [!] No pude armar la lista REVISAR ({type(e).__name__}: {compacto(str(e), 200)}).")
    zip_ = armar_zip(salida, memoria.get("revisar"))
    if zip_ is not None:
        log(f"  3) Lo de esta corrida, en un ZIP para mandarle a Claude: {zip_}")


def resumen_del_dia(reg: Registro) -> dict[str, int]:
    """Lo que quedo de cada factura que se movio hoy (de todas las ventanas)."""
    cuenta: dict[str, int] = {}
    for fila in reg.ultimos.values():
        if (fila.get("Fecha_hora") or "").startswith(hoy()):
            r = fila.get("Resultado") or "?"
            cuenta[r] = cuenta.get(r, 0) + 1
    return cuenta


def preparar(
    args,
    raiz: Path,
    salida: Path,
    reg: Registro,
    descargas: Path,
    vuelta: int = 1,
    terminadas: set[str] | None = None,
    candado: bool = True,
):
    """Lee las carpetas, corrige en el servidor y aparta lo que hay que hacer.

    Devuelve una Vuelta, o el codigo de salida cuando no hay que seguir."""
    ventana = f"{args.parte}/{args.partes}"
    reg.huellas = leer_huellas(salida)  # tambien las de las otras ventanas
    log("  Buscando las carpetas de factura (HUSnnn)...")
    carpetas = buscar_facturas(raiz)
    if args.partes > 1 and args.parte > 1:
        # v7: las ventanas 2 a 4 solo leen sus carpetas ENV; la 1 ya pregunto las notas.
        carpetas = [c for c in carpetas if ventana_de(carpeta_env(c), args.partes) == args.parte]
    if terminadas:
        antes = len(carpetas)
        carpetas = [c for c in carpetas if str(c) not in terminadas]
        if antes > len(carpetas):
            log(f"    (no vuelvo a mirar {antes - len(carpetas)} que ya quedaron con su acuse)")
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
    if vuelta == 1:  # en las vueltas siguientes no se pregunta: puede no haber nadie
        if args.modo in ("piloto", "masivo"):
            decididas = preguntar_notas(todas, decididas, reg, salida, args)
            soltar_notas(todas, decididas)
        else:
            mostrar_notas(todas, decididas, reg)
    facturas = repartir(facturas, args.parte, args.partes)

    if args.modo != "revisar" and candado:
        por_que = tomar_ventana(salida, args.parte, args.partes)
        if por_que:
            log("")
            log(f"[ERROR] No arranco: {por_que}.")
            log("        Cada ventana lleva un numero distinto, y todas dicen el mismo numero")
            log("        de ventanas. Si esa otra ventana ya se cerro, vuelva a abrir el robot.")
            return 1
    # v5: los nombres se corrigen en \\prime antes de mandar (Yesid, 10-12-2026).
    if args.modo in ("piloto", "masivo", "corregir") and not args.sin_corregir:
        log("  Corrijo en el servidor los nombres y quito las copias HUSnnn.pdf...")
        facturas, hechas_c = corregir_en_servidor(facturas, salida, ventana, args, decididas)
        log(
            f"    facturas corregidas: {hechas_c['facturas']} - nombres corregidos:"
            f" {hechas_c['renombrados']} - copias quitadas: {hechas_c['quitados']}"
            f" - no se pudo: {hechas_c['fallas']}"
        )
        if hechas_c["facturas"]:
            log(f"    Cada cambio quedo en {ruta_correcciones(salida, ventana)}")
            log(f"    (lo quitado se guardo en {salida / NOMBRE_QUITADOS}; la opcion 8 lo deshace)")
    if args.modo == "corregir":
        log("  Miro por dentro el XML, el RIPS y el CUV de cada factura...")
        ruta, n_rev, n_notas = informe_inconsistencias(facturas, salida)
        log("")
        log(f"  CORREGIR LAS CARPETAS - {ahora()}")
        log(f"    facturas para arreglar a mano: {n_rev}")
        log(f"    facturas corregidas o con una nota: {n_notas}")
        log(f"  Lista: {ruta}")
        log("  Los PDF se miran por dentro al mandar cada factura (opcion 3 o 4).")
        return 0
    grupos = resumen_local(facturas, reg, args)
    con_nota = sum(1 for f in grupos["revisar"] if retenida_por_nota(f))
    log("")
    log(
        f"  Facturas en la carpeta{' (de esta ventana)' if args.partes > 1 else ''}: {len(facturas)}"
    )
    log(f"    - ya tienen su acuse (DESCARGAS o carpeta ENV):  {len(grupos['con_acuse'])}")
    log(f"    - enviadas antes, falta bajar el acuse:          {len(grupos['buscar_acuse'])}")
    if getattr(args, "reintentar_rechazadas", False):
        log(
            f"    - rechazadas y su carpeta sigue igual (no se repiten): {len(grupos['rechazadas'])}"
        )
    else:
        log(f"    - rechazadas antes por el portal (no se repiten): {len(grupos['rechazadas'])}")
    log(f"    - para REVISAR (no se envian):                   {len(grupos['revisar'])}")
    if con_nota:
        log(f"        de esas, por la nota de su carpeta:          {con_nota}")
    if grupos["sin_cambio"]:
        log(f"    - no se mandaron y su carpeta sigue igual:       {len(grupos['sin_cambio'])}")
        log("        (avisos del portal o archivos de otra factura: se mandan cuando cambien)")
    log(f"    - listas para enviar:                            {len(grupos['enviar'])}")

    for f in grupos["revisar"]:
        detalle = "; ".join(f.revisar)
        previo = reg.ultimos.get(f.numero, {})
        if not (
            previo.get("Resultado") == R_REVISAR and previo.get("Detalle") == compacto(detalle, 900)
        ):
            reg.anotar(f, R_REVISAR, detalle=detalle)
    if grupos["revisar"] and vuelta == 1:
        log("")
        log("  Para REVISAR (renombre o complete y vuelva a correr el robot):")
        for f in grupos["revisar"][:25]:
            log(f"    {f.numero}  {f.donde}: {'; '.join(f.revisar)}")
        if len(grupos["revisar"]) > 25:
            log(f"    ... y {len(grupos['revisar']) - 25} mas: estan todas en {reg.ruta.name}")

    if args.modo == "revisar":
        mostrar_plan_correcciones(facturas)
        log("")
        log(f"  Registro: {reg.ruta}")
        log("  Modo REVISAR CARPETAS: no se abrio el portal, no se envio ni se cambio nada.")
        return 0

    trabajo_acuse = list(grupos["buscar_acuse"])
    if args.modo == "acuses":
        trabajo_acuse += grupos["enviar"] + grupos["revisar"] + grupos["sin_cambio"]
    pendientes = [] if args.modo == "acuses" else list(grupos["enviar"])
    if args.max:
        pendientes = pendientes[: args.max]
    return Vuelta(todas, facturas, grupos, trabajo_acuse, pendientes)


def correr(args) -> int:
    olvidar_listados()  # cada corrida mira las carpetas como estan ahora
    todo = args.modo == "todo" or getattr(args, "todo", False)
    if args.modo == "todo":
        # v7: esta ventana lee todo, corrige todo y hace el piloto; despues abre las demas.
        args.todo, args.modo, args.parte, args.partes = True, "piloto", 1, 1
    raiz = Path(args.carpeta.strip().strip('"'))
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    ventana = f"{args.parte}/{args.partes}"
    reg = Registro(salida, ventana, "todo" if todo else args.modo)
    descargas = Path(args.acuses.strip().strip('"')) if args.acuses else carpeta_descargas(raiz)
    nombre_modo = "TODO EN UNO" if todo else args.modo.upper()
    log("=" * 72)
    log(f"  RADICACION COOSALUD - modo {nombre_modo} - ventana {ventana} - {ahora()}")
    log(f"  Carpeta: {raiz}")
    log(f"  Acuses:  {descargas}")
    log(f"  Salida:  {salida}")
    log("=" * 72)
    if args.modo == "deshacer":
        por_que = tomar_ventana(salida, 1, 1)
        if por_que:
            log(f"[ERROR] No deshago nada mientras corre el robot: {por_que}.")
            return 1
        return deshacer_correcciones(salida)
    if not raiz.exists():
        log(f"[ERROR] No encuentro la carpeta: {raiz}")
        return 1
    if args.modo == "organizar":
        return organizar_acuses(raiz, descargas, salida, reg)

    v = preparar(args, raiz, salida, reg, descargas)
    if isinstance(v, int):
        return v
    memoria: dict = {"mis": None}
    if args.modo != "simulacro" and not v.trabajo_acuse and not v.pendientes:
        falta = lo_que_falta(v.grupos)
        if not (todo and (falta["equipo"] or falta["sin_cambio"])):
            log("")
            log("  No hay facturas para enviar ni acuses por bajar: no abro el portal.")
            if todo:
                fase_final(raiz, descargas, salida, reg, v.facturas, 1, True, memoria)
            log(f"  Registro: {reg.ruta}")
            return 0
        log("")
        log("  No hay nada para enviar ahora, pero hay facturas esperando que el equipo las")
        log("  corrija: abro el portal y vuelvo a leer las carpetas cada 5 minutos.")
    orq = Orquestador(args, salida) if todo else None
    if todo:
        n = args.ventanas or ventanas_para(len(v.pendientes))
        if n > 1:
            soltar_ventanas()
            por_que = tomar_ventana(salida, 1, n)
            if por_que:
                log(f"  [!] No puedo repartir en {n} ventanas ({por_que}): sigo solo con esta.")
                n = 1
                por_que = tomar_ventana(salida, 1, 1)
                if por_que:
                    log(f"[ERROR] No arranco: {por_que}.")
                    return 1
            else:
                args.partes = n
                reg.cambiar_ventana(f"1/{n}")
                v.trabajo_acuse = repartir(v.trabajo_acuse, 1, n)
        log("")
        if n > 1:
            log(f"  MODO TODO: lo reparto en {n} ventanas. Esta (la 1) hace el piloto de 1")
            log("  factura. Si sale bien y usted dice S, abro las otras y cada una sigue con")
            log("  sus carpetas ENV. Al terminar, vuelvo a leer todo hasta que no quede nada.")
        else:
            log("  MODO TODO: lo hago todo en esta ventana, empezando por el piloto de 1")
            log("  factura. Al terminar, vuelvo a leer todo hasta que no quede nada.")
    if args.modo != "simulacro":
        try:
            descargas.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            log(f"[ERROR] No puedo crear la carpeta de los acuses: {descargas} ({e})")
            return 1

    from playwright.sync_api import sync_playwright

    no_dormir()  # de noche, el PC no se suspende mientras el robot trabaja

    perfil = salida / f"perfil_navegador_v{args.parte}"
    cuenta: dict[str, int] = {}
    with sync_playwright() as p:
        nav: dict = {"ctx": None, "veces": 0}

        def abrir_pagina():
            if nav["ctx"] is not None:
                try:
                    nav["ctx"].close()
                except (
                    Exception
                ):  # adorno: cerrar el navegador viejo; si ya estaba cerrado, no pasa nada
                    pass
            limpiar_descargas_del_perfil(perfil)
            nav["ctx"] = abrir_navegador(p, perfil, args)
            pg = nav["ctx"].pages[0] if nav["ctx"].pages else nav["ctx"].new_page()
            pg.on("dialog", atender_dialogo)  # los avisos de soportes no se aceptan (v5)
            return pg

        portal = Portal(abrir_pagina(), args.portal, salida, f"ventana_{args.parte}de{args.partes}")

        def entrar() -> None:
            estado_hija(args, "ENTRANDO")
            portal.ir("/tablero")
            portal.esperar_login()
            estado_hija(args, "ADENTRO")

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

        def pasada(v: Vuelta) -> str:
            """Una vuelta: los acuses que faltan, el piloto y las demas facturas.

            Dice como termino: "ok", "piloto" (el piloto no salio bien o usted dijo N),
            "cerrado" (el navegador no se pudo abrir otra vez), "errores" o "simulacro"."""
            trabajo_acuse = list(v.trabajo_acuse)
            pendientes = list(v.pendientes)
            errores_seguidos = 0
            pausas_hechas = 0
            sin_mandar = 0  # en el piloto: las que quedaron en REVISAR sin mandarse
            t_trabajo = 0.0  # solo lo que tardan los envios: sin la entrada al portal ni el piloto
            hechas = 0
            fin = "ok"
            if args.modo == "simulacro":
                prueba = args.factura_prueba.upper()
                local = next((f for f in v.todas if f.numero == prueba), None)
                autoprueba(portal, args.factura_prueba, local)

            # 0) El Excel de Mis facturas: lo que no esta en el portal no se busca una por una.
            mis = memoria["mis"]
            if mis is None or time.time() - mis.cuando > REFRESCAR_EXCEL_MIN * 60:
                log("  Bajo el Excel de Mis facturas para la revision previa...")
                mis = memoria["mis"] = actualizar_mis_facturas(portal, reg, args, salida)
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
                args.modo == "masivo"
                and not hubo_piloto_hoy(reg)
                and not getattr(args, "piloto_ok", False)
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
                log(
                    f"  A enviar en esta {'vuelta' if todo else 'corrida'}: {total} factura(s)"
                    f" en {len(lotes)} envio(s)."
                )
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
                        mis = memoria["mis"] = actualizar_mis_facturas(portal, reg, args, salida)
                        contar_excel(mis)
                    res = procesar_paquete(portal, reg, lote, args, mis)
                    # Un error, o el portal que no ve lista ninguna: si se repite, algo anda mal.
                    todo_error = bool(res) and all(
                        r == R_ERROR
                        or (
                            r == R_REVISAR
                            and reg.ultimos.get(n, {})
                            .get("Detalle", "")
                            .startswith("el portal no la vio lista")
                        )
                        for n, r in res.items()
                    )
                    errores_seguidos = errores_seguidos + 1 if todo_error else 0
                    if not todo_error:
                        pausas_hechas = 0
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
                estado_hija(args, "TRABAJANDO", hechas, total)
                if orq is not None:
                    orq.revisar()  # v7: abre la ventana siguiente si la anterior ya entro
                if portal.cerrado():
                    log("")
                    log(
                        "  [!] El navegador sigue cerrado: paro. Vuelva a correr el robot y sigue donde quedo."
                    )
                    fin = "cerrado"
                    break
                if errores_seguidos >= 3:
                    log("")
                    if pausas_hechas < len(PAUSAS_ERRORES_S):
                        # De noche no hay quien lo vuelva a arrancar: espera y sigue.
                        espera = PAUSAS_ERRORES_S[pausas_hechas]
                        pausas_hechas += 1
                        log(
                            f"  [!] Tres errores seguidos ({ahora()}): el portal puede estar fallando."
                        )
                        log(
                            f"      Espero {espera // 60} minutos y sigo (pausa {pausas_hechas} de"
                            f" {len(PAUSAS_ERRORES_S)}). Lo que fallo se repite al final."
                        )
                        portal._pausa(espera)
                        try:
                            portal.ir("/tablero")
                        except (
                            Exception
                        ):  # adorno: si no vuelve al tablero, el siguiente envio lo dice
                            pass
                        errores_seguidos = 0
                        continue
                    log("  [!] Siguen los errores despues de esperar casi una hora: paro para no")
                    if todo:
                        log("      enredar nada. En la vuelta siguiente lo intento otra vez.")
                    else:
                        log("      enredar nada. Al volver a correrlo sigue donde quedo.")
                    log(f"      Mandele a Claude las fotos de {portal.capturas} y el registro.")
                    fin = "errores"
                    break
                if args.modo == "piloto":
                    r = res.get(lote[0].numero, "")
                    log("")
                    if r == R_YA_RADICADA:
                        log(
                            "  Esa ya estaba radicada (no se envio nada): el piloto sigue con la siguiente."
                        )
                        continue
                    if r == R_REVISAR:
                        # v5: no se mando (avisos, un archivo de otra factura...): nada que
                        # comprobar todavia. Si no, una factura con avisos paraba toda la noche.
                        # 11-12-2026: sin tope. Con tope de 5, el piloto de Yesid paro en la
                        # sexta (5 con avisos de soportes y 1 con el PDE de otra factura).
                        # Nada de eso se manda: sigue hasta la primera que el portal reciba.
                        sin_mandar += 1
                        log(
                            "  Esa no se mando y quedo en REVISAR: el piloto sigue con la siguiente."
                        )
                        if sin_mandar % 10 == 0:
                            log(
                                f"  (van {sin_mandar} sin mandar en el piloto: sigo buscando la"
                                " primera que el portal reciba)"
                            )
                        continue
                    if r != R_RADICADA:
                        log(
                            f"  PILOTO: la factura quedo en '{r}'. Paro aqui: revise el registro y las fotos."
                        )
                        fin = "piloto"
                        break
                    log(f"  PILOTO BIEN: {lote[0].numero} radicada y su acuse en {lote[0].acuse}")
                    log("  Abra ese PDF y revise que este bien.")
                    otras = args.partes - 1 if orq is not None else 0
                    pregunta = (
                        f"  Sigo con las demas facturas y abro las otras {otras} ventana(s)?"
                        if otras
                        else "  Sigo con las demas facturas?"
                    )
                    if not preguntar(pregunta + " Escriba S y Enter (N para terminar):", args):
                        fin = "piloto"
                        break
                    args.modo = "masivo"
                    args.piloto_ok = True  # v7: en las vueltas siguientes no se pregunta otra vez
                    restantes = [f for lote2 in lotes[k:] for f in lote2]
                    if otras:
                        restantes = repartir(restantes, args.parte, args.partes)
                        log(
                            f"  Esta ventana sigue con sus carpetas ENV: {len(restantes)} factura(s)."
                        )
                        orq.arrancar(args.partes)
                    lotes = lotes[:k] + paquetes(restantes, args.por_env)
                    total = sum(len(x) for x in lotes)
                if args.modo == "simulacro":
                    fin = "simulacro"
                    break
            if args.modo == "masivo" and k >= len(lotes) and not portal.cerrado():
                ronda_final(portal, reg, args, mis, [f for x in lotes for f in x], cuenta)
            return fin

        try:
            entrar()
            vuelta = 1
            caidas = 0
            terminadas: set[str] = set()
            while True:
                nav["veces"] = 0
                antes = sum(cuenta.get(r, 0) for r in AVANCE)
                try:
                    fin = pasada(v)
                    caidas = 0
                except Exception as e:  # noqa: BLE001 - en el modo TODO la vuelta se repite
                    if not todo:
                        raise
                    caidas += 1
                    log(traceback.format_exc(limit=3))
                    log(
                        f"  [!] La vuelta {vuelta} se cayo: {type(e).__name__}: {compacto(str(e), 200)}"
                    )
                    if caidas >= TOPE_VUELTAS_CAIDAS:
                        log(
                            f"  [!] Se cayo {caidas} veces seguidas: paro. Mandele a Claude este texto."
                        )
                        break
                    fin = "caida"
                if not todo or fin in ("piloto", "simulacro"):
                    break
                if vuelta == 1 and orq is not None:
                    orq.esperar(portal)
                # v7: lo que quedo, con lo que anotaron todas las ventanas.
                olvidar_listados()
                reg.refrescar()
                reg.huellas = leer_huellas(salida)
                grupos = resumen_local(v.facturas, reg, args)
                falta = lo_que_falta(grupos)
                # Las que ya tienen su acuse no se vuelven a leer. Las rechazadas si: salen en
                # la lista REVISAR de cada vuelta.
                terminadas |= {str(f.carpeta) for f in grupos["con_acuse"]}
                avanzo = sum(cuenta.get(r, 0) for r in AVANCE) > antes
                contar_lo_que_falta(vuelta, falta)
                fase_final(
                    raiz, descargas, salida, reg, v.facturas, vuelta, avanzo or vuelta == 1, memoria
                )
                if not any(falta.values()):
                    log("")
                    log("  TODO LISTO: no queda nada por enviar, ni acuses por bajar, ni carpetas")
                    log("  por corregir. El robot termino.")
                    break
                if args.vueltas and vuelta >= args.vueltas:
                    log(f"  Ya hice las {args.vueltas} vuelta(s) que se pidieron: paro.")
                    break
                esperar_vuelta(portal, VUELTA_CON_CAMBIOS_S if avanzo else VUELTA_SIN_CAMBIOS_S)
                vuelta += 1
                if args.partes > 1:  # de la vuelta 2 en adelante trabaja solo esta ventana
                    soltar_ventanas()
                    por_que = tomar_ventana(salida, 1, 1)
                    if por_que:
                        log(f"  [!] No sigo con otra vuelta: {por_que}.")
                        break
                    args.parte, args.partes = 1, 1
                    reg.cambiar_ventana("1/1")
                log("")
                log("=" * 72)
                log(f"  VUELTA {vuelta} - {ahora()}: vuelvo a leer todas las carpetas")
                log("=" * 72)
                olvidar_listados()
                reg.refrescar()
                nueva = preparar(
                    args, raiz, salida, reg, descargas, vuelta, terminadas, candado=False
                )
                if isinstance(nueva, int):
                    break
                v = nueva
                if portal.cerrado():
                    log("  El navegador estaba cerrado: lo vuelvo a abrir.")
                    portal.page = abrir_pagina()
                    entrar()
        except KeyboardInterrupt:
            log("")
            log("  [!] Lo paro usted (Ctrl+C). Lo hecho quedo anotado; al volver a correr sigue.")
            if orq is not None and orq.hijas:
                log("      Las otras ventanas siguen solas: cierrelas si quiere parar todo.")
        finally:
            try:
                nav["ctx"].close()
            except (
                Exception
            ):  # adorno: cerrar el navegador al terminar; si ya se cerro, no pasa nada
                pass

    log("")
    log("=" * 72)
    if todo:
        reg.refrescar()
        log(f"  RESUMEN DEL DIA - {ahora()} (como quedo cada factura que se movio hoy)")
        for k2, n2 in sorted(resumen_del_dia(reg).items()):
            log(f"    {k2}: {n2}")
    else:
        log(f"  RESUMEN - {ahora()}")
        for k2, n2 in sorted(cuenta.items()):
            log(f"    {k2}: {n2}")
    log(f"  Registro: {reg.ruta}")
    log("=" * 72)
    return 0


MENU = """
========================================================================
  ROBOT DE RADICACION COOSALUD - portal nuevo ctamedicas.coosalud.com
========================================================================
  [0] TODO EN UNO - SI ENVIA. Hace solo los pasos 7, 3 y 6: corrige las
      carpetas, hace el piloto de 1 factura (le pregunta si sigue), abre
      las otras ventanas (usted entra al portal en cada una), pasa los
      acuses a su ENV y deja la lista REVISAR en Excel y un ZIP. Al
      terminar vuelve a leer todo cada 2 a 5 minutos, hasta que no quede
      nada por enviar ni por corregir. Se para con Ctrl+C.
  [1] REVISAR CARPETAS - NO abre el portal. Cuenta las facturas y dice
      cuales estan listas y cuales hay que revisar. Es rapido.
  [2] SIMULACRO - NO envia nada. Entra al portal, prueba la busqueda y el
      acuse con HUS587764 y arma la primera factura sin enviarla.
  [3] PILOTO Y MASIVO, FACTURA POR FACTURA - SI ENVIA. Antes corrige en el
      servidor los nombres (.PDF, NIT, copias HUSnnn.pdf) y mira por dentro
      que el XML, el RIPS y los PDF sean de la factura. Radica 1, baja su
      acuse, le pregunta y sigue solo con las demas: se puede dejar de noche.
      Si hay carpetas con una nota en el nombre, antes le pregunta cuales van.
  [4] PILOTO Y MASIVO, UN ENVIO POR CARPETA ENV - SI ENVIA. Igual, pero
      despues del piloto manda juntas hasta 10 facturas de cada ENV.
  [5] SOLO BAJAR ACUSES - NO envia nada. Baja el acuse de las que ya estan
      radicadas en el portal y todavia no lo tienen.
  [6] ORGANIZAR ACUSES - NO abre el portal. Pasa cada acuse de
      COOSALUD\\DESCARGAS DE ACUSE a la carpeta de su ENV (al lado de IMG y
      RIPS). No pisa nada: en DESCARGAS solo quedan los que hay que revisar.
  [7] CORREGIR LAS CARPETAS - NO abre el portal. Corrige los nombres en el
      servidor, quita las copias HUSnnn.pdf (quedan guardadas en
      QUITADOS_DE_PRIME) y hace la lista INCONSISTENCIAS de lo que hay que
      arreglar a mano (XML, RIPS o CUV de otra factura, soportes que faltan).
  [8] DESHACER LAS CORRECCIONES - devuelve los nombres y las copias como
      estaban antes de las opciones 3, 4 y 7.
  [9] Salir

  Los acuses se bajan a COOSALUD\\DESCARGAS DE ACUSE.
"""


def menu(args) -> bool:
    print(MENU)
    modos = {
        "0": "todo",
        "1": "revisar",
        "2": "simulacro",
        "3": "piloto",
        "4": "piloto",
        "5": "acuses",
        "6": "organizar",
        "7": "corregir",
        "8": "deshacer",
    }
    while True:
        try:
            op = input("  Numero: ").strip()
        except EOFError:
            return False
        if op in modos:
            break
        if op == "9":
            return False
        print("  Escriba un numero del 0 al 9 y Enter.")
    args.modo = modos[op]
    args.por_env = op == "4"
    if args.modo == "deshacer":
        return True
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
        "--modo",
        choices=[
            "revisar",
            "simulacro",
            "piloto",
            "masivo",
            "acuses",
            "organizar",
            "corregir",
            "deshacer",
            "todo",
        ],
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
        "--espera",
        type=int,
        default=None,
        help="segundos que espera la validacion de cada envio (sin esto: 30 s, o 120 s un paquete)",
    )
    ap.add_argument(
        "--sin-corregir",
        action="store_true",
        help="no corregir nada en el servidor (los nombres se corrigen solo en la copia que se sube)",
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
    ap.add_argument(
        "--reintentar-rechazadas",
        action="store_true",
        help="v10: volver a mandar la que el portal rechazo, si su carpeta cambio desde el rechazo",
    )
    ap.add_argument(
        "--reintentar-revisar",
        action="store_true",
        help="volver a intentar las que no se mandaron por un problema, aunque su carpeta siga igual",
    )
    ap.add_argument(
        "--ventanas",
        type=int,
        default=0,
        help="modo todo: en cuantas ventanas (sin esto: una por cada 30 facturas, de 1 a 4)",
    )
    ap.add_argument(
        "--vueltas",
        type=int,
        default=0,
        help="modo todo: cuantas vueltas como maximo (sin esto: hasta que no quede nada)",
    )
    ap.add_argument("--hija", action="store_true", help=argparse.SUPPRESS)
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
    if not 0 <= args.ventanas <= 4:
        log("[ERROR] --ventanas: de 1 a 4 (o 0, para que el robot decida).")
        return 1
    if args.hija:  # v7: una ventana que abrio el modo TODO
        titulo_de_ventana(f"ROBOT COOSALUD - ventana {args.parte} de {args.partes}")
        estado_hija(args, "ARRANCANDO")
    bien = False
    try:
        codigo = correr(args)
        bien = codigo == 0
        return codigo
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
        if args.hija:  # primero suelta el candado: asi la ventana 1 puede seguir sola
            estado_hija(args, "TERMINO" if bien else "SE DETUVO")
            esperar_para_cerrar(bien)


if __name__ == "__main__":
    sys.exit(main())
