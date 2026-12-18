"""organizar_objeciones_secretaria.py — Glosa de la SECRETARÍA DE SALUD → OBJECIONES (DGH).

Toma el Excel de glosas de la **SECRETARÍA DE SALUD** (el «SECRETRIA_CARGAR.xlsx»
que mandó Yesid el 17-12-2026, 68 facturas) y lo convierte al formato de 16
columnas (hoja `OBJECIONES`) que se importa en Dinámica Gerencial, el mismo de
POSITIVA, AXA, la POLICÍA y las demás entidades.

CÓMO VIENE EL ARCHIVO:
  - Un renglón por factura: FACTURA, y después **bloques de tres columnas
    hacia la derecha**: OBJ. GENERAL, OBJ. ESPECIFICA y VALOR. El lote del
    17-12-2026 trae dos bloques; el bot lee los que vengan.
  - Al final, VALOR TOTAL GLOSA (la suma de los bloques) y VALOR INICIAL A
    RECONOCER.
  - OBJ. GENERAL trae los códigos de glosa, uno detrás del otro y con espacios
    por dentro («CL08      01 - LOS CARGOS POR APOYO DIAGNÓSTICO… FA06      03 -
    SE COBRAN DISPOSITIVOS…»). Algunas facturas traen el código viejo de la
    Res. 3047 («5         06 - Materiales - COBERTURA»).
  - OBJ. ESPECIFICA es el texto del auditor de la Secretaría: cada «SE GLOSA…»
    nombra el servicio y casi siempre su valor («SE GLOSA EQUIPO EXTENSION DE
    ANESTESIA INCLUIDO DOTACIÓN ESTANCIA $8.000»).

LO QUE PIDIÓ YESID (17-12-2026): «en las observaciones viene la codificación de
la glosa y el servicio glosado para que homologues el servicio que le
corresponde a cada valor / la glosa va hacia la derecha se tiene que ingresar
todos los códigos y al final la glosa me debe sumar el valor que indica el
valor total glosado».

LO QUE HACE CON CADA BLOQUE (lo propuso Claude el 17-12-2026):

1. **Parte el texto en piezas, una por valor.** Cada «$…» del texto es una
   pieza, con el servicio que nombra el «SE GLOSA» de donde sale. No son
   piezas:
   - los subtotales: «TOTAL GLOSA $463.600», cuando es la suma de los valores
     de antes (si no es la suma de nada, es la glosa de lo que nombró antes:
     «LA GLOSA TOTAL ES POR VALOR DE $1.741.690»);
   - lo que se reconoce: «SE RECONOCE A 3.776.000», «VALOR A RECONOCER
     $4.687.650», «PRECIO PROMEDIO MERCADO $268.000».
2. **Las piezas tienen que sumar al peso la columna VALOR del bloque.** Si no
   suman, se busca por qué, en este orden, y se dice en REVISAR:
   - una cifra con dos dígitos cambiados de puesto ($3.128.028 por $3.028.128);
   - un valor leído como reconocido o como subtotal que no lo era, o al revés
     (el cambio más pequeño que haga cuadrar);
   - un «SE GLOSA» sin valor escrito («SE GLOSA UN DÍA DE ESTANCIA FACTURADO DE
     MÁS»): se le pone lo que falta para cuadrar, y queda marcado DEDUCIDO;
   - si nada de eso cuadra, la diferencia va al renglón mayor y se dice.
   Siempre manda la columna VALOR: así el archivo suma la columna VALOR TOTAL
   GLOSA de cada factura. Los centavos no van: DGH solo recibe pesos enteros,
   como en el ADRES, y se avisan («La Secretaría glosó con centavos en…»).
3. **El código de glosa de cada pieza** sale del orden: la Secretaría escribe
   los códigos en el mismo orden que el texto. Las piezas se reparten entre
   los códigos sin saltarse ninguno («se tiene que ingresar todos los
   códigos»), y el concepto del código (01 estancia, 06 dispositivos, 07
   medicamentos, 08 apoyo diagnóstico…) se empareja con lo que nombra la pieza.
   Los subtotales del texto agrupan: lo que suma un «TOTAL» va con un solo
   código.
4. **El servicio (SLNSERPRO)** es el de la factura en el export del DGH que
   nombra la pieza: por las palabras del nombre y por el valor (el total del
   servicio, o el unitario por la cantidad que dice el texto: «6 AMPOLLAS…
   $436.140» = 6 × $72.690). Un servicio de otro concepto no cuenta, así su
   nombre salga en la explicación («SE GLOSA ESTANCIA… POR FALTA DE
   OPORTUNIDAD EN REPORTE DE COLANGIORESONANCIA» es estancia). Cuando el valor
   es de varios servicios, se reparte por la cuenta que da el valor exacto:
   - varios servicios nombrados, completos o con las unidades del texto: «5
     DÍAS DE ESTANCIA CON MANEJO DIARIO $2.660.000» son 5 días de habitación
     y 5 de manejo;
   - todo lo de su concepto, o un porcentaje de cada uno: «MATERIAL DE OTS»
     es todo el material de osteosíntesis de la factura, y «EL 30% DEL MOTS»
     el 30 % de cada uno;
   - una diferencia de tarifa por día: «12 DÍAS DE ESTANCIA $11.726.400» son
     12 × (cuidado intermedio − habitación);
   - «SE AJUSTA MVC EN LAS DOS»: la diferencia va en los dos servicios.
   Si nada de eso da el valor y la pieza nombra varios servicios («GASES
   ARTERIALES, UROANÁLISIS, UROCULTIVO $226.800»), se reparte entre ellos,
   cada uno hasta lo que vale. Lo que no cruza por el nombre se completa con
   el servicio de esa factura que más se le parece, en BAJA y a REVISAR
   (DGH-06): nunca un código que la factura no tenga, y ningún SLNSERPRO
   vacío.
5. **El tope del DGH** (DGH-09): lo objetado de un servicio no pasa lo que
   tiene facturado. Lo que sobra se completa en otros servicios de la misma
   factura: primero los del concepto de la pieza que comparten una palabra de
   su comienzo (la venda en otra venda, la transfusión en otra transfusión),
   y entre ellos el de más cupo. Van en BAJA y a REVISAR, para que la factura
   siga sumando lo que glosó la Secretaría.
6. **Lo demás, como en todas las entidades:** `CTNCENCOS` vacía, `CROTIPOBJ`
   por factura, un consecutivo por factura y el código de glosa limpio. El
   lote se suma contra la columna VALOR TOTAL GLOSA y se dice «cuadra» o «NO
   CUADRA por $X», factura por factura.

ENTREGA (DGH-11): `OBJECIONES_SECRETARIA_<DDMMAAAA>.xlsx`, el que se sube, y
`CRUCE_SECRETARIA_<DDMMAAAA>.xlsx`, con la hoja REVISAR. El archivo de la
Secretaría no trae fecha, así que el nombre lleva la del cargue (`--fecha`),
la misma que va adentro en CDFECDOC y CROFECOBJ (G-01).

USO:
    cd C:\\motor-glosas\\repo
    py tools\\organizar_objeciones_secretaria.py ^
        --entrada "D:\\USUARIO CARTERA\\Downloads\\SECRETRIA_CARGAR.xlsx" ^
        --servicios-dgh "D:\\USUARIO CARTERA\\Downloads\\SERVICIOS_FACTURADOS_DGH_2.xlsx" ^
        --fecha 2026-12-17

    Con la sesión normal de Windows, sin administrador. También se arma desde la
    pantalla «Objeciones DGH» del motor, con los mismos dos archivos.

    Sin `--salida`, los dos archivos quedan en la carpeta del archivo de la
    Secretaría.

INSTALACIÓN (una vez):  py -m pip install openpyxl
"""

from __future__ import annotations

import argparse
import datetime as _dt
import itertools
import logging
import math
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

# Motor del cruce y lector de pesos, comunes a todos los bots.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cruce_dgh import (  # noqa: E402
    AVISO_SOLO_VALOR,
    Cruce,
    LineaDgh,
    _casi_igual,
    _emparejar,
    aviso_del_total,
    avisos_de_valor,
    escribir_reporte_cruce,
    factura_larga,
    es_renglon_de_total,
    leer_servicios_dgh,
    norm_desc,
    norm_header,
    palabras_del_nombre,
    traza,
    verificar_reglas,
)
from _dinero import a_numero, a_texto  # noqa: E402
from _topes_dgh import clase_del_servicio  # noqa: E402
from organizar_objeciones_axa import (  # noqa: E402
    CROCLAOBJ_CONST,
    GENUSUARIO4_CONST,
    construir_crdobserv,
    crotipobj_factura,
    escribir_objeciones,
)

# El Manual Único (Res. 2284), el mismo que usa la IA. `_dinero` ya dejó la raíz
# del repositorio en el camino de Python.
try:
    from app.services.catalogo_glosas import CATALOGO_COMPLETO as MANUAL  # noqa: E402
except ImportError:  # pragma: no cover - el bot corre suelto, sin el paquete `app`
    MANUAL: dict[str, str] = {}

logger = logging.getLogger("organizar_secretaria")

ENTIDAD = "SECRETARIA"
PREFIJO_OBJECIONES = "OBJECIONES_SECRETARIA"
PREFIJO_CRUCE = "CRUCE_SECRETARIA"

# ─── Las cabeceras del archivo de la Secretaría ────────────────────────────

CABECERA_FACTURA = {"FACTURA", "NO FACTURA", "NRO FACTURA", "NUMERO FACTURA"}
CABECERA_GENERAL = {"OBJ GENERAL", "OBJECION GENERAL", "OBJ. GENERAL"}
CABECERA_ESPECIFICA = {"OBJ ESPECIFICA", "OBJECION ESPECIFICA", "OBJ. ESPECIFICA"}
CABECERA_VALOR = {"VALOR", "VALOR GLOSA", "VALOR OBJECION"}
CABECERA_TOTAL = {"VALOR TOTAL GLOSA", "TOTAL GLOSA", "VALOR TOTAL GLOSADO"}
FILAS_CABECERA = 15

GRUPOS_DE_GLOSA = ("FA", "TA", "SO", "AU", "CO", "CL", "SA")
# «CL08      01 - …», «CL0801», «CL 08 01»
_RE_CODIGO = re.compile(r"\b(FA|TA|SO|AU|CO|CL|SA)\s?(\d{2})\s*(\d{2})\b")
# El código viejo de la Res. 3047: «5         06 - Materiales - COBERTURA»
GRUPO_DEL_CODIGO_VIEJO = {"1": "FA", "2": "TA", "3": "SO", "4": "AU", "5": "CO", "6": "CL"}
_GRUPO_POR_NOMBRE = {
    "FACTURACION": "FA",
    "TARIFAS": "TA",
    "SOPORTES": "SO",
    "AUTORIZACION": "AU",
    "AUTORIZACIONES": "AU",
    "COBERTURA": "CO",
    "PERTINENCIA": "CL",
    "CALIDAD": "CL",
}
_RE_CODIGO_VIEJO = re.compile(
    r"(?<!\d)([1-6])\s+(\d{2})\s*-\s*[^-]*?-\s*(FACTURACION|TARIFAS|SOPORTES|"
    r"AUTORIZACION(?:ES)?|COBERTURA|PERTINENCIA|CALIDAD)\b"
)

# ─── La plata del texto ─────────────────────────────────────────────────────

# «$ 1.234.567 00», «$2183.500», «$2.183..000», «%677.070», «2.121.600 00»
_RE_NUMERO = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:\.{1,2}\d{3})+|\d{4,6}(?:\.\d{3})+|\d{4,9})(?![\d]|[.,]\d)"
)
_RE_SIGNO_ANTES = re.compile(r"[$%][\s$%]*$")
_RE_CENTAVOS_CERO = re.compile(r"^\s?[.,]?\s?00(?![\d])")
# Lo que dice que la cifra es un subtotal: «TOTAL GLOSA ESTE CONCEPTO $71.100»,
# «LA GLOSA TOTAL ES POR VALOR DE $1.741.690».
_RE_TOTAL_ANTES = re.compile(
    r"\bTOTAL\b(?:\s+(?:GLOSA|GLOSADO|ES|POR|VALOR|DE|LA|ESTE|CONCEPTO|AYUDAS|DX|"
    r"MEDICAMENTOS|MATERIALES))*[\s:$%.]*$"
)
# Lo que dice que la cifra es lo que se RECONOCE, no lo que se glosa: «SE
# RECONOCE A 3.776.000», «VALOR A RECONOCER $4.687.650», «SE RECONOCE UN VALOR
# DE $5.000.000», «SE RECONOCE CÓDIGO 18400… POR VALOR DE $3.824.460». No lo
# son «SE RECONOCE TARIFA SOAT… MENOS EL 10% $23.320» (la cifra es la
# diferencia que se glosa), «SE RECONOCE COMO HABITACIÓN… 4.366.600» (dice qué
# servicio se reconoce, no cuánto), «NO SE RECONOCIÓ» ni «SE RECONOCIÓ UNA». Tampoco
# «SE RECONOCE A DECRETO 2423 MENOS EL 10% 2.633.050»: en la HUS0000499658 esa
# cifra es el 10 % de los 35 días facturados ($26.330.500), lo que se glosa.
_RE_RECONOCE = re.compile(
    r"\bSE\s+RECONOCEN?\s+A\s*$|VALOR\s+A\s*RECONOC|"
    r"\bA\s*RECONOCE?R\b|RECONOCEN?\s+UN\s+VALOR|RECONOCEN?\s+UNICAMENTE|RELIQUIDA|"
    r"PRECIO\s+PROMEDIO|\bTORAL\b|"
    r"(?<!NO\s)\bSE\s+RECONOCEN?\b(?!\s+(?:COMO|TARIFA|A\s+TARIFA|MANUAL|VALOR\s+TARIFARIO))"
    r"[^$]*\bPOR\s+VALOR\s+DE\s*[>\s]*$"
)
_RE_PALABRA_GLOSA = re.compile(r"\bGLOS[A-Z]*\b|\bOBJETA\b")
# Donde empieza una glosa: «SE GLOSA», «SE GLOSAN», «SE REALIZA GLOSA», y las
# que trae el texto con letras cambiadas («SE GLOA», «E GLOSAN», «SEGLOSA»).
_RE_DISPARO = re.compile(
    r"\b(?:SE\s+(?:REALIZA\s+)?GLOSA[N]?|SE\s+GLOA|E\s+GLOSAN|SEGLOSA|S\s?EGLOSA|"
    r"SE\s+OBJETA|(?<!TOTAL\s)(?<!TOTAL\s\s)\bGLOSA[N]?"
    r"(?=\s+(?!\$|\d|POR\s+VALOR|POR\s+ESTE|TOTAL|ES\b|:)))\b"
)
_RE_CANTIDAD = re.compile(
    r"\b(\d{1,3}|UN|UNA|DOS|TRES|CUATRO|CINCO|SEIS|SIETE|OCHO|NUEVE|DIEZ)\s+"
    r"(?:DIAS?|AMPOLLAS?|TERAPIAS?|UNIDADES?|EQUIPOS?|PRUEBAS?|SESIONES?|HORAS?|"
    r"HEMOCULTIVOS?|ECOGRAFIAS?|TOMOGRAFIAS?|EXSANGUINO)\b"
)
_NUMEROS_EN_LETRAS = {
    "UN": 1,
    "UNA": 1,
    "DOS": 2,
    "TRES": 3,
    "CUATRO": 4,
    "CINCO": 5,
    "SEIS": 6,
    "SIETE": 7,
    "OCHO": 8,
    "NUEVE": 9,
    "DIEZ": 10,
}
# El texto habla de una diferencia de tarifa: el valor es parte del servicio.
# «SE AJUSTA MVC EN LAS DOS», «EN AMBOS»
_RE_LAS_DOS = re.compile(r"\b(?:L[AO]S\s+DOS|AMB[AO]S)\b")
_RE_DIFERENCIA = re.compile(
    r"MAYOR\s+VALOR|\bMVC\b|DIFERENCIA|MENOS\s+EL|TARIFA|SE\s+AJUSTA|SE\s+RECONOCE\s+(?:COMO|A)\b"
)

# Palabras que no nombran un servicio: la Secretaría las usa para explicar.
PALABRAS_DE_RELLENO = frozenset(
    """
    SE GLOSA GLOSAN GLOSO GLOSADO GLOSADA GLOA EGLOSA SEGLOSA REALIZA REALIZO REALIZAN
    OBJETA OBJETAN DEMAS AJUSTE AJUSTA CORRESPONDIENTE CONCPETO ESTE ESTOS ESTAS
    MAYOR VALOR COBRADO MVC DIFERENCIA TOTAL POR CONCEPTO NO ES SON ESTA ESTAN
    INCLUIDO INCLUIDA INCLUIDOS INCLUIDAS PERTINENTE PERTINENTES FACTURA FACTURAN
    FACTURADO FACTURADOS FACTURABLE SOPORTE SOPORTADO SOPORTADA SOPORTADAS SOPORTADOS
    HACE PARTE QUE LO LE LES YA NI SI COMO CADA OTRO OTRA OTROS
    TAMBIEN ADEMAS SOLO UNICAMENTE MISMO MISMA DEBE DEBEN PACIENTE
    RECONOCE RECONOCEN TARIFA SOAT MENOS VIGENTE MANUAL TARIFARIO
    CODIGO CUPS GQ IPS ENTIDAD SECRETARIA SALUD TODO TODOS TODA TODAS
    MAYORES VALORES PROCEDIMIENTO PROCEDIMIENTOS SOLA SOLAS SOLOS
    """.split()
)

# ─── El concepto de la glosa (las dos cifras del medio del código) ──────────
#
# 01 estancia, 02 consulta, 03 honorarios, 04 otros profesionales, 06
# dispositivos, 07 medicamentos, 08 apoyo diagnóstico, 23 otros procedimientos
# no quirúrgicos, 38 traslado, 57 apoyo terapéutico, 58 procedimientos
# quirúrgicos. Las palabras dicen de qué concepto habla una pieza.
PALABRAS_DEL_CONCEPTO: dict[str, tuple[str, ...]] = {
    "01": (
        "ESTANCIA", "DIAS", "DIA", "UCI", "CUIDADO", "INTENSIVO", "INTERMEDIO",
        "INTERMEDIA", "HABITACION", "OBSERVACION", "INTERNACION", "UNIPERSONAL",
    ),
    "02": ("CONSULTA", "INTERCONSULTA", "VALORACION"),
    "03": ("HONORARIOS", "SEDACION", "ANESTESIA"),
    "04": ("ASISTENCIA", "INTERDISCIPLINARIO"),
    "06": (
        "MATERIAL", "MATERIALES", "DISPOSITIVO", "DISPOSITIVOS", "EQUIPO", "SUTURA",
        "POLIPROPILENO", "POLIGLATINA", "APOSITO", "VENDA", "VENDAS", "VENDAJES",
        "CATETER", "CIRCUITO", "EXTENSION", "TROCAR", "PINZA", "MOT", "MOTS", "OTS",
        "OSTEOSINTESIS", "PLACA", "TORNILLO", "TORNILLOS", "PIN", "ORTESIS", "FERULA",
        "CANULA", "JERINGA", "AGUJA", "GUIA", "CONECTOR", "MASCARILLA", "ELECTRODO",
        "LAPICERO", "RESUCITADOR", "KIT", "COTONOIDES", "COMPRESAS", "SENSOR",
        "PERFORADOR", "CUCHILLA", "PROTECTOR", "INSUMOS",
    ),
    "07": ("AMPOLLA", "AMPOLLAS", "MEDICAMENTO", "MEDICAMENTOS", "ALBUMINA", "VIAL"),
    "08": (
        "ECOGRAFIA", "TOMOGRAFIA", "TOMOGRAFIAS", "RESONANCIA", "RADIOGRAFIA",
        "HEMOCULTIVO", "UROCULTIVO", "CULTIVO", "UROANALISIS", "GASES", "GLUCOMETRIA",
        "PRUEBA", "PRUEBAS", "ANTICUERPOS", "ANTIGENO", "FENOTIPO", "HEMOCLASIFICACION",
        "VIH", "TSH", "HORMONA", "TOXOPLASMA", "HEPATITIS", "TRYPANOSOMA", "AYUDAS",
        "CITOMETRIA", "COLORACION", "ELECTROFORESIS", "CRIPTOCOCO", "BIOFISICO",
        "DOPPLER", "MONITORIA", "MONITOREO", "LABORATORIO", "COLANGIORESONANCIA",
        "VISCOELASTICIDAD", "TREPONEMICA", "MYCOBACTERIUM",
    ),
    "23": (
        "TRANSFUSION", "HEMODERIVADOS", "CURACION", "CURACIONES", "ENFERMERIA",
        "INSERCION", "TORACENTESIS", "EXSANGUINO", "PLASMAFERESIS",
    ),
    "38": ("TRASLADO",),
    "57": ("TERAPIA", "TERAPIAS", "HEMODIALISIS", "TERAPEUTICO"),
    "58": (
        "CIRUGIA", "QUIRURGICO", "QUIRURGICOS", "CRANEOTOMIA", "CRANEOTOMIAS", "PLASTIA",
        "DECORTICACION", "PLEURECTOMIA", "TORACOSCOPIA", "TORACOSTOMIA", "TORACOTOMIA",
        "REDUCCION", "OSTEOTOMIA", "ARTROPLASTIA", "LIGAMENTORRAFIA", "DRENAJE",
        "PANANGIOGRAFIA", "TROMBECTOMIA", "STROKE", "GASTROSTOMIA", "COLGAJO",
        "DESBRIDAMIENTO", "SECUESTRECTOMIA", "FISTULA", "PANCREATOGRAFIA", "APENDICECTOMIA",
        "PAQUETE", "PROCEDIMIENTO",
    ),
}  # fmt: skip

# Lo que dice que una pieza habla del material de osteosíntesis (el MOTS): la
# Secretaría lo glosa cuando no anexan la FACTURA DE COMPRA.
PALABRAS_DE_OSTEOSINTESIS = frozenset({"MOTS", "MOT", "OTS", "MAOS", "OSTEOSINTESIS", "COMPRA"})


# Palabras del comienzo de la pieza que dicen de qué concepto habla: lo que
# sigue es la explicación de la Secretaría («SE GLOSAN 27 DÍAS DE ESTANCIA…
# PARA QUE AUTORIZARAN MATERIALES DE OSTEOSÍNTESIS» es estancia, no material).
PALABRAS_DEL_COMIENZO = 20


def conceptos_en_orden(texto: str) -> list[str]:
    """Los conceptos (01, 06, 08…) de los que habla el texto, en el orden en
    que aparecen sus palabras. «OS» marca el material de osteosíntesis (va con
    el 06)."""
    salida: list[str] = []
    for w in _plano(texto).replace("/", " ").split():
        w = re.sub(r"[^A-Z0-9]", "", w)
        if not w:
            continue
        nuevos = [c for c, claves in PALABRAS_DEL_CONCEPTO.items() if w in claves]
        if w in PALABRAS_DE_OSTEOSINTESIS:
            nuevos = ["06", "OS"]
        for c in nuevos:
            if c not in salida:
                salida.append(c)
    return salida


# ─── Avisos ──────────────────────────────────────────────────────────────────

AVISO_DEDUCIDO = (
    "DEDUCIDO: la Secretaría no escribió el valor de «{nombre}»; es lo que falta para que el "
    "bloque sume la columna VALOR ({valor}). Confirmar"
)
AVISO_DIFERENCIA = (
    "el texto suma {suman} y la columna VALOR del bloque {valor}: la diferencia ({diferencia}) "
    "se cargó a este renglón, el mayor. Confirmar"
)
AVISO_TRANSPUESTA = (
    "la Secretaría escribió {escrito} y con {corregido} el bloque suma la columna VALOR: "
    "va {corregido}. Confirmar"
)
AVISO_CAMBIO_LECTURA = "{como}: así el bloque suma la columna VALOR. Confirmar"
AVISO_SIN_VALORES = (
    "el texto no trae valores: el bloque va completo ({valor}) a este servicio. Confirmar"
)
AVISO_REPARTIDO = "la pieza nombra varios servicios: va repartida, cada uno hasta lo que vale"
AVISO_NO_NOMBRA = (
    "el texto no nombra un servicio de la factura: se completó con el que más se parece "
    "({porque}). Confirmar"
)
AVISO_TOPE = (
    "COMPLETADO POR EL TOPE DEL SERVICIO: {servicio} tiene facturado {tope} y la Secretaría "
    "le glosó más; aquí van {valor} de esa glosa (DGH-09). Confirmar"
)
AVISO_SIN_CODIGO_PROPIO = (
    "el código {codigo} no tiene un valor propio en el texto: se le dio la pieza de su concepto"
)
AVISO_CODIGO_VIEJO = "la Secretaría escribió el código viejo {viejo} (Res. 3047): va {codigo}"
AVISO_FUERA_DEL_MANUAL = "el código de glosa {codigo} no está en el Manual Único: confirmar"
AVISO_SIN_CODIGOS = "OBJ. GENERAL no trae ningún código de glosa: DGH lo rechaza así"
AVISO_SIN_FACTURA = "la factura no está en el export del DGH: SLNSERPRO vacío, DGH lo rechaza"


# ─── Texto ───────────────────────────────────────────────────────────────────


def _texto(v: object) -> str:
    return " ".join(str(v or "").replace("_x000D_", " ").split())


def _plano(texto: object) -> str:
    """MAYÚSCULAS, sin tildes, con la puntuación (la plata la necesita)."""
    s = unicodedata.normalize("NFKD", _texto(texto).upper())
    return "".join(c for c in s if not unicodedata.combining(c))


def _centavos(valor: object) -> int:
    """El valor de una celda en centavos: la columna puede traerlos (6.115.772,2)."""
    return int(round(a_numero(valor) * 100))


def _pesos(centavos: int) -> int | float:
    """De centavos al valor que va en CROVALOBJ: entero si no hay centavos."""
    return centavos // 100 if centavos % 100 == 0 else round(centavos / 100, 2)


def sin_centavos(centavos: int) -> int:
    """El valor sin sus centavos (truncado, como `_dinero.a_entero`)."""
    return centavos - centavos % 100


def pesos_enteros(centavos: list[int]) -> list[int]:
    """Los valores de una factura en pesos enteros, que es lo que recibe DGH.

    DGH no recibe centavos: el bot del ADRES los trunca con `_dinero.a_entero`, y
    la bitácora lo dice desde su cargue («el ADRES maneja centavos y DGH solo
    recibe pesos enteros»). Además, el formato de la celda no los muestra: el
    1.962.912,2 del lote del 17-12-2026 se veía 1.962.912 y llevaba el ,2
    escondido. Se trunca la suma de la factura, no cada renglón: si dos renglones
    traen centavos, el peso que juntan va en el de más centavos, y la factura
    pierde solo los suyos.
    """
    pesos = [c // 100 for c in centavos]
    falta = max(sum(centavos) // 100 - sum(pesos), 0)
    orden = sorted(range(len(centavos)), key=lambda i: (-(centavos[i] % 100), -centavos[i], i))
    for i in orden[:falta]:
        pesos[i] += 1
    return pesos


def lo_glosado_en_pesos(facturas: list[dict]) -> int:
    """Lo que glosó la Secretaría en el lote, en los pesos enteros que recibe DGH."""
    return sum(sin_centavos(f["total"]) for f in facturas) // 100


def _plata(centavos: int) -> str:
    """$1.234.567, o $1.234.567,20 si hay centavos."""
    signo = "-" if centavos < 0 else ""
    pesos, resto = divmod(abs(centavos), 100)
    return f"{signo}{a_texto(pesos)}" + (f",{resto:02d}" if resto else "")


def _corto(texto: str, largo: int = 70) -> str:
    texto = _texto(texto)
    return texto if len(texto) <= largo else texto[: largo - 1].rstrip() + "…"


def _palabras(texto: str) -> set[str]:
    """Las palabras del texto que pueden nombrar un servicio."""
    return {w for w in palabras_del_nombre(texto) if w not in PALABRAS_DE_RELLENO and len(w) > 1}


def conceptos_de(texto: str) -> set[str]:
    """Los conceptos (01, 06, 08…) de los que habla el texto, por sus palabras."""
    return set(conceptos_en_orden(texto))


def _raiz(w: str) -> str:
    """La palabra sin plural ni género, para que las VENDAS ELÁSTICAS de la
    Secretaría encuentren la VENDA ELÁSTICA del DGH (ELASTICOS, ELASTICA →
    ELASTIC) y las TERAPIAS RESPIRATORIAS la TERAPIA RESPIRATORIA."""
    if len(w) > 4 and not w.isdigit():
        if w.endswith("ES") and len(w) > 5:
            w = w[:-2]
        elif w.endswith("S"):
            w = w[:-1]
        if len(w) > 4 and w[-1] in "OA":
            w = w[:-1]
    return w


# Lo que la Secretaría escribe con otras palabras que el DGH.
SINONIMOS = {
    "UCI": ("UNIDAD", "CUIDADO", "INTENSIVO"),
    "UNIPERSONAL": ("INDIVIDUAL",),
    "TSH": ("HORMONA", "ESTIMULANTE", "TIROIDES"),
    "ESTANCIA": ("INTERNACION",),
    "MOTS": ("OSTEOSINTESIS",),
    "OTS": ("OSTEOSINTESIS",),
    "MAOS": ("OSTEOSINTESIS",),
    "VIH": ("VIRUS", "INMUNODEFICIENCIA", "HUMANA"),
}


# ─── Los códigos de glosa ───────────────────────────────────────────────────


def codigos_de_glosa(general: object) -> tuple[list[str], list[str]]:
    """Los códigos de OBJ. GENERAL, en su orden y repetidos como vienen, y los
    avisos (el código viejo que se pasó al de seis, el que no está en el Manual).
    """
    texto = _plano(general)
    codigos = ["".join(m.groups()) for m in _RE_CODIGO.finditer(texto)]
    avisos: list[str] = []
    if not codigos:
        for m in _RE_CODIGO_VIEJO.finditer(texto):
            grupo_n, concepto, nombre = m.groups()
            grupo = GRUPO_DEL_CODIGO_VIEJO[grupo_n]
            if _GRUPO_POR_NOMBRE.get(nombre) != grupo:
                avisos.append(
                    f"el código viejo {grupo_n}{concepto} dice el grupo {grupo} y el nombre "
                    f"«{nombre}»: no se pasó"
                )
                continue
            codigo = f"{grupo}{concepto}01"
            if MANUAL and codigo not in MANUAL:
                candidatos = sorted(c for c in MANUAL if c.startswith(grupo + concepto))
                if not candidatos:
                    avisos.append(f"el Manual no tiene ningún código {grupo}{concepto}")
                    continue
                codigo = candidatos[0]
            codigos.append(codigo)
            avisos.append(AVISO_CODIGO_VIEJO.format(viejo=f"{grupo_n}{concepto}", codigo=codigo))
    for c in dict.fromkeys(codigos):
        if MANUAL and c not in MANUAL:
            avisos.append(AVISO_FUERA_DEL_MANUAL.format(codigo=c))
    return codigos, avisos


# ─── Las menciones de plata ─────────────────────────────────────────────────


@dataclass
class Mencion:
    """Una cifra de plata del texto."""

    valor: int  # pesos
    inicio: int
    fin: int
    tipo: str  # "G" (glosa), "TOT" (subtotal) o "REC" (lo que se reconoce)
    crudo: str


def menciones(texto: str) -> list[Mencion]:
    """Las cifras de plata del texto (ya en `_plano`), en orden, con su tipo.

    Una cifra sin «$» cuenta solo si trae los puntos de mil («1.940.400»): un
    número suelto de cuatro cifras es un año, un código o una referencia."""
    salida: list[Mencion] = []
    fin_anterior = 0
    for m in _RE_NUMERO.finditer(texto):
        numero = m.group(1)
        signo = _RE_SIGNO_ANTES.search(texto[max(0, m.start() - 8) : m.start()])
        if not signo and "." not in numero:
            continue
        inicio = m.start() - len(signo.group(0)) if signo else m.start()
        fin = m.end()
        cola = _RE_CENTAVOS_CERO.match(texto[fin : fin + 5])
        if cola:
            fin += len(cola.group(0))
        valor = int(re.sub(r"\D", "", numero))
        if valor < 100:
            continue
        antes = texto[fin_anterior:inicio]
        if _RE_TOTAL_ANTES.search(antes):
            tipo = "TOT"
        else:
            partes = _RE_PALABRA_GLOSA.split(antes)
            tipo = "REC" if _RE_RECONOCE.search(partes[-1]) else "G"
        salida.append(Mencion(valor, inicio, fin, tipo, texto[inicio:fin].strip()))
        fin_anterior = fin
    return salida


# ─── Las piezas de un bloque ────────────────────────────────────────────────


@dataclass
class Pieza:
    """Lo que glosa una cifra del texto (o un «SE GLOSA» sin cifra)."""

    valor: int | None  # centavos; None = el texto no dice cuánto
    nombre: str  # el texto que nombra el servicio
    inicio: int
    cantidad: int = 0
    grupo: int = -1  # las piezas de un mismo subtotal comparten código
    deducido: bool = False
    avisos: list[str] = field(default_factory=list)
    reconoce: int = 0  # lo que la Secretaría dice que reconoce de este servicio (pesos)
    codigo: str = ""
    conceptos: set[str] = field(default_factory=set)
    texto: str = ""  # la cláusula completa de la Secretaría, para CRDOBSERV
    principal: str = ""  # el primer concepto que nombra


def _tiene_nombre(texto: str) -> bool:
    return bool(_palabras(texto))


def _cantidad(texto: str) -> int:
    m = _RE_CANTIDAD.search(texto[:80])
    if not m:
        return 0
    n = m.group(1)
    return _NUMEROS_EN_LETRAS.get(n, 0) if not n.isdigit() else int(n)


def _nombre_de(
    texto: str, inicio: int, fin: int, despues: int, todo: bool = False
) -> tuple[str, int]:
    """(el trozo del texto que nombra el servicio de la cifra que empieza en
    `fin`, dónde empieza ese trozo). Lo de antes de la cifra va desde `inicio`:

    - desde el último «SE GLOSA» con nombre antes de la cifra;
    - si la cifra va pegada al «SE GLOSA» («SE GLOSA $7.435.500 ESTUDIO DE…»),
      lo que sigue hasta el próximo;
    - si tampoco ahí hay nombre («…SE RECONOCE CÓDIGO 18400 POR VALOR DE
      $3.824.460 SE GLOSA LA DIFERENCIA $3.801.240»), el último «SE GLOSA» con
      nombre de más atrás: la diferencia es del servicio que nombró ese.

    Con `todo`, todo lo de antes (un «TOTAL» que cubre varios «SE GLOSA» sin
    valor)."""
    tramo = texto[inicio:fin]
    if todo:
        return tramo.strip(), inicio
    fin_cifra = _RE_NUMERO.search(texto, fin)
    desde = fin_cifra.end() if fin_cifra else fin
    siguiente = _RE_DISPARO.search(texto, desde, despues)
    luego = texto[desde : siguiente.start() if siguiente else despues].strip()
    antes, pos = "", inicio
    for d in reversed(list(_RE_DISPARO.finditer(texto, inicio, fin))):
        if _tiene_nombre(texto[d.start() : fin]):
            antes, pos = texto[d.start() : fin].strip(), d.start()
            break
    if not antes and _tiene_nombre(tramo):
        antes = tramo.strip()
    if antes:
        # «SE GLOSA 16 DÍAS $1.688.000 CUIDADO (MANEJO) INTRAHOSPITALARIO…»: con
        # una sola palabra antes de la cifra, el servicio lo nombra lo que sigue.
        if len(_palabras(antes)) < 2 and _tiene_nombre(luego):
            return f"{antes} {luego}", pos
        return antes, pos
    if _tiene_nombre(luego):
        return luego, desde
    for d in reversed(list(_RE_DISPARO.finditer(texto, 0, inicio))):
        cifra = _RE_NUMERO.search(texto, d.end(), inicio)
        trozo = texto[d.start() : cifra.start() if cifra else inicio]
        if _tiene_nombre(trozo):
            return trozo.strip(), d.start()
    return tramo.strip(), inicio


def _huerfanas(texto: str, a: int, b: int, hasta: int | None = None) -> list[Pieza]:
    """Los «SE GLOSA» con nombre de texto[a:b] que no traen cifra (los que
    empiezan antes de `hasta`): cada uno es una pieza sin valor, hasta el
    siguiente «SE GLOSA»."""
    disparos = list(_RE_DISPARO.finditer(texto, a, b))
    salida = []
    for k, d in enumerate(disparos):
        if hasta is not None and d.start() >= hasta:
            break
        corte = disparos[k + 1].start() if k + 1 < len(disparos) else b
        trozo = texto[d.start() : corte].strip()
        if _tiene_nombre(trozo):
            salida.append(Pieza(None, trozo, d.start(), _cantidad(trozo)))
    return salida


def _subtotal_de(valores: list[int], valor: int) -> int:
    """Cuántos de los últimos valores suman `valor` (0 si ningún tramo final de
    dos o más lo suma)."""
    acumulado = 0
    for k, v in enumerate(reversed(valores), start=1):
        acumulado += v
        if acumulado == valor and k >= 2:
            return k
        if acumulado > valor:
            return 0
    return 0


def leer_piezas(texto_crudo: object) -> tuple[list[Pieza], list[Mencion], list[str]]:
    """(las piezas del texto en orden, sus cifras, las notas para REVISAR), sin
    cuadrar todavía contra la columna.

    - Cada cifra «G» es una pieza.
    - Un «TOTAL» que es la suma de las piezas de antes es un subtotal: no es
      pieza, y esas piezas quedan en un mismo grupo (van con un solo código).
      Si no es la suma de nada y tiene un «SE GLOSA» sin valor delante, es la
      glosa de lo que nombró ese («LA GLOSA TOTAL ES POR VALOR DE
      $1.741.690»); si no, es un subtotal mal sumado y mandan los valores.
    - Una cifra «G» que es la suma de las dos o más de antes también es un
      subtotal, aunque no diga TOTAL («GLOSA $ $6.776.540»).
    - Lo que se reconoce no es pieza, pero queda anotado en la pieza que le
      sigue o en el «SE GLOSA» sin valor que lo trae.
    - Un «SE GLOSA» con nombre y sin cifra es una pieza sin valor.
    """
    texto = _plano(texto_crudo)
    ments = menciones(texto)
    piezas: list[Pieza] = []
    abiertos: list[int] = []  # valores de las piezas desde el último subtotal
    pos_abiertas: list[int] = []
    grupo = 0
    fin_anterior = 0
    notas: list[str] = []
    for k, m in enumerate(ments):
        despues = ments[k + 1].inicio if k + 1 < len(ments) else len(texto)
        if m.tipo == "TOT":
            cuantos = _subtotal_de(abiertos, m.valor) or (
                len(abiertos) if len(abiertos) == 1 and abiertos[0] == m.valor else 0
            )
            tramo = texto[fin_anterior : m.inicio]
            cubre = any(_tiene_nombre(tramo[d.start() :]) for d in _RE_DISPARO.finditer(tramo))
            if not cuantos and not cubre and abiertos:
                # Un «TOTAL» mal sumado («TOTAL GLOSA ESTE CONCEPTO $71.100» y
                # sus valores suman $71.200): agrupa lo de su «SE GLOSA» y no
                # cuenta; manda lo que dicen los valores.
                ultimo = max(
                    (d.start() for d in _RE_DISPARO.finditer(texto, 0, m.inicio)), default=0
                )
                cuantos = sum(1 for p in pos_abiertas if piezas[p].inicio >= ultimo) or len(
                    pos_abiertas
                )
                suman = sum(abiertos[-cuantos:])
                notas.append(
                    f"el texto dice «{m.crudo}» de subtotal y sus valores suman "
                    f"{a_texto(suman)}: van los valores"
                )
            if cuantos:
                grupo += 1
                for p in pos_abiertas[-cuantos:]:
                    piezas[p].grupo = grupo
                abiertos, pos_abiertas = [], []
                fin_anterior = m.fin
                continue
            m.tipo = "G"
            nombre, pos = _nombre_de(texto, fin_anterior, m.inicio, despues, todo=True)
        elif m.tipo == "G":
            cuantos = _subtotal_de(abiertos, m.valor)
            if cuantos:
                m.tipo = "TOT"
                grupo += 1
                for p in pos_abiertas[-cuantos:]:
                    piezas[p].grupo = grupo
                abiertos, pos_abiertas = [], []
                fin_anterior = m.fin
                continue
            nombre, pos = _nombre_de(texto, fin_anterior, m.inicio, despues)
        else:  # REC: los «SE GLOSA» de antes no traen cifra propia
            piezas.extend(_huerfanas(texto, fin_anterior, m.inicio))
            fin_anterior = m.fin
            continue
        if pos < fin_anterior:
            # El nombre es de un «SE GLOSA» de más atrás que quedó sin cifra
            # («…ALBÚMINA SE RECONOCE PRECIO PROMEDIO $268.000 SE OBJETA LA
            # DIFERENCIA GLOSA $2183.500»): esta cifra es la suya.
            idx = next((i for i, p in enumerate(piezas) if p.valor is None and p.inicio == pos), -1)
            if idx >= 0:
                piezas[idx].valor = m.valor * 100
        else:
            # Los «SE GLOSA» con nombre que van antes del que nombra esta
            # cifra no traen cifra propia.
            hasta = pos if pos < m.inicio else None
            piezas.extend(_huerfanas(texto, fin_anterior, m.inicio, hasta))
            idx = -1
        if idx < 0:
            inicio_pieza = pos if fin_anterior <= pos < m.inicio else m.inicio
            piezas.append(Pieza(m.valor * 100, nombre, inicio_pieza, _cantidad(nombre)))
            idx = len(piezas) - 1
        abiertos.append(m.valor)
        pos_abiertas.append(idx)
        fin_anterior = m.fin
    # Lo que queda después de la última cifra.
    piezas.extend(_huerfanas(texto, fin_anterior, len(texto)))
    if not piezas and _tiene_nombre(texto):
        piezas.append(Pieza(None, texto, 0, _cantidad(texto)))
    # Lo que se reconoce, en la pieza que lo nombra.
    for m in ments:
        if m.tipo != "REC":
            continue
        duenas = [p for p in piezas if p.inicio <= m.inicio]
        if duenas:
            duenas[-1].reconoce = duenas[-1].reconoce or m.valor
    piezas.sort(key=lambda p: p.inicio)
    for k, p in enumerate(piezas):
        comienzo = " ".join(p.nombre.split()[:PALABRAS_DEL_COMIENZO])
        orden = conceptos_en_orden(comienzo) or conceptos_en_orden(p.nombre)
        p.conceptos, p.principal = set(orden), (orden[0] if orden else "")
        hasta = piezas[k + 1].inicio if k + 1 < len(piezas) else len(texto)
        p.texto = texto[p.inicio : hasta].strip() if hasta > p.inicio else p.nombre
    return piezas, ments, notas


# ─── Los servicios de la factura en el DGH ──────────────────────────────────

CONCEPTO_DE_LA_CLASE = {"insumo": "06", "medicamento": "07"}
# El material de quirófano del HUS (QX0066 VENDA DE ALGODÓN…) también es 06,
# aunque el motor común no lo cuente como insumo para sus topes.
PREFIJOS_DE_MATERIAL = ("QX",)
# Laboratorio (90…) e imágenes (87…, 88…): apoyo diagnóstico. Las terapias
# (93…) y la sangre (91…) no lo son.
_RE_APOYO_DX = re.compile(r"(?:90|8[78])\d{4}")
# Los conceptos cuyos servicios el DGH siempre marca (el nombre, el código):
# un servicio sin concepto no es de estos, así se le parezca el nombre.
CONCEPTOS_CON_MARCA = frozenset({"01", "06", "07", "08", "OS"})
# Las primeras palabras de la pieza nombran el servicio; las que siguen son la
# explicación de la Secretaría («…INCLUIDO EN LA ESTANCIA») y pesan menos.
PALABRAS_DE_CABEZA = 14
PESO_DE_LA_EXPLICACION = 0.35
NOMBRE_FUERTE = 0.5
NOMBRE_DEBIL = 0.3
_LEJOS = 10**6
# «EL 30% DEL MOTS»
_RE_PORCENTAJE = re.compile(r"\b(\d{1,3})\s?%\s*(?:DEL?|DE\s+L[AO]S?)\b")


@dataclass
class Servicio:
    """Un servicio (SLNSERPRO) de la factura en el DGH, con todos sus renglones."""

    codigo: str
    nombre: str
    raices: list[set[str]]  # las palabras de cada descripción, sin plural ni género
    total: int  # centavos
    unidades: int
    unitario: int  # centavos: el precio con más unidades
    unitarios: set[int]
    conceptos: set[str]
    orden: int
    linea: LineaDgh | None = None


def servicios_de(lineas: list[LineaDgh]) -> list[Servicio]:
    """Los servicios de la factura, uno por SLNSERPRO, en el orden del export.

    El concepto de un material o un medicamento sale de su código (FMQ, FMO,
    el CUM); el de lo demás, de las palabras de su nombre, sin el 06 ni el 07:
    «REDUCCIÓN ABIERTA… (DISPOSITIVOS DE FIJACIÓN U OSTEOSÍNTESIS)» es un
    procedimiento, no un material."""
    por_codigo: dict[str, list[LineaDgh]] = {}
    for linea in lineas:
        if linea.codigo:
            por_codigo.setdefault(str(linea.codigo).strip(), []).append(linea)
    salida: list[Servicio] = []
    for orden, (codigo, grupo) in enumerate(por_codigo.items()):
        descripciones = sorted({d for x in grupo for d in x.descripciones if d})
        raices = []
        for d in descripciones:
            propias = {_raiz(w) for w in palabras_del_nombre(d) if w not in PALABRAS_DE_RELLENO}
            if propias:
                raices.append(propias)
        por_precio: dict[int, int] = defaultdict(int)
        unidades = 0
        for x in grupo:
            cant = x.cantidad if x.cantidad and x.cantidad > 0 else 1
            unidades += cant
            if x.valor:
                por_precio[round(x.valor * 100 / cant)] += cant
        unitario = max(por_precio, key=lambda u: (por_precio[u], u), default=0)
        clase = clase_del_servicio(grupo[0])
        if clase is None and codigo.upper().startswith(PREFIJOS_DE_MATERIAL):
            clase = "insumo"
        if clase:
            conceptos = {CONCEPTO_DE_LA_CLASE[clase]}
            if codigo.upper().startswith("FMO"):
                conceptos.add("OS")
        else:
            conceptos = conceptos_de(" ".join(descripciones)) - {"06", "07", "OS"}
            if _RE_APOYO_DX.match(codigo):
                conceptos.add("08")
        total = sum(int(x.valor or 0) for x in grupo) * 100
        salida.append(
            Servicio(
                codigo=codigo,
                nombre=grupo[0].descripcion,
                raices=raices,
                total=total,
                unidades=unidades,
                unitario=unitario,
                unitarios=set(por_precio),
                conceptos=conceptos,
                orden=orden,
                linea=grupo[0],
            )
        )
    return salida


def _clave_de_la_pieza(nombre: str) -> tuple[dict[str, float], dict[str, int]]:
    """Las palabras de la pieza (sin plural ni género, y con sus sinónimos del
    DGH): cuánto pesa cada una (las del comienzo nombran el servicio) y en qué
    puesto aparece primero."""
    pesos: dict[str, float] = {}
    donde: dict[str, int] = {}
    vistas = 0
    for token in norm_desc(nombre).split():
        for w in sorted(palabras_del_nombre(token)):
            if w in PALABRAS_DE_RELLENO or len(w) < 2:
                continue
            peso = 1.0 if vistas < PALABRAS_DE_CABEZA else PESO_DE_LA_EXPLICACION
            vistas += 1
            for x in (w, *SINONIMOS.get(w, ())):
                r = _raiz(x)
                if peso > pesos.get(r, 0.0):
                    pesos[r] = peso
                donde.setdefault(r, vistas)
    return pesos, donde


def nombra(
    clave: tuple[dict[str, float], dict[str, int]],
    s: Servicio,
    idf: dict[str, float],
    anclas: set[str],
) -> tuple[float, int]:
    """(0..1, dónde): qué tanto nombra la pieza al servicio, y en qué palabra de
    la pieza empieza a nombrarlo.

    Se mide de los dos lados y gana el mayor:
    - cuánto de lo que distingue al servicio en el DGH está en la pieza (la
      Secretaría suele copiar el nombre del DGH tal cual);
    - cuánto de lo que la pieza nombra al comienzo (`anclas`: sus primeras
      palabras que existen en el DGH de la factura) es de este servicio: «SE
      GLOSA MAYOR VALOR COBRADO EN HEMOCULTIVO» nombra al HEMOCULTIVO AEROBIO
      AUTOMATIZADO CADA MUESTRA aunque no diga las demás palabras."""
    pesos, donde = clave
    propias = set(pesos)
    masa_anclas = sum(idf.get(a, 1.0) for a in anclas)
    mejor, primera = 0.0, _LEJOS
    for tb in s.raices:
        masa = sum(idf.get(w, 1.0) for w in tb)
        if masa <= 0:
            continue
        lado_p, lado_s = _emparejar(propias, tb)
        cubierto, empieza = 0.0, _LEJOS
        for w in lado_s:
            pareja = (
                w
                if w in pesos
                else next((x for x in lado_p if x not in tb and _casi_igual(x, w)), None)
            )
            if pareja is None:
                continue
            cubierto += idf.get(w, 1.0) * pesos[pareja]
            empieza = min(empieza, donde.get(pareja, _LEJOS))
        # Redondeada: sumar las mismas palabras en otro orden cambia el último
        # decimal, y con dos servicios empatados ganaba uno u otro según la corrida.
        cobertura = round(min(cubierto / masa, 1.0), 6)
        if cobertura >= COBERTURA_MINIMA_DEL_DGH and masa_anclas > 0:
            de_la_pieza = sum(idf.get(a, 1.0) for a in anclas & lado_p) / masa_anclas
            cobertura = max(cobertura, round(0.9 * de_la_pieza, 6))
        if cobertura > mejor:
            mejor, primera = cobertura, empieza
    return mejor, primera


# Lo mínimo que tiene que nombrar del servicio una pieza para que cuente lo
# que el servicio cubre de la pieza.
COBERTURA_MINIMA_DEL_DGH = 0.15


def _conceptos_de_busqueda(pieza: Pieza) -> set[str]:
    if pieza.conceptos:
        return set(pieza.conceptos)
    return {pieza.codigo[2:4]} if len(pieza.codigo) >= 4 else set()


class Factura:
    """Lo del DGH de una factura: sus servicios, el peso de cada palabra y lo
    que ya se le objetó a cada servicio."""

    def __init__(self, lineas: list[LineaDgh]):
        self.servicios = servicios_de(lineas)
        # Cuánto identifica cada palabra dentro de la factura (como
        # `pesos_propios`, pero sobre las palabras sin plural ni género).
        cuantos: dict[str, int] = defaultdict(int)
        for s in self.servicios:
            for r in set().union(*s.raices) if s.raices else set():
                cuantos[r] += 1
        total = max(len(self.servicios), 1)
        self.idf = {r: math.log(1 + total / n) for r, n in cuantos.items()}
        self.vocabulario = set(cuantos)
        self.usado: dict[str, int] = defaultdict(int)
        self._cache: dict[str, list[tuple[float, int, Servicio]]] = {}

    def cupo(self, s: Servicio) -> int:
        return s.total - self.usado[s.codigo]

    def candidatos(self, pieza: Pieza) -> list[tuple[float, int, Servicio]]:
        """Los servicios que nombra la pieza, el más nombrado primero."""
        guardado = self._cache.get(pieza.nombre)
        if guardado is not None:
            return guardado
        clave = _clave_de_la_pieza(pieza.nombre)
        anclas = {r for r, peso in clave[0].items() if peso >= 1.0 and r in self.vocabulario}
        salida = []
        for s in self.servicios:
            if s.total <= 0:
                continue
            c, donde = nombra(clave, s, self.idf, anclas)
            if c >= NOMBRE_DEBIL:
                salida.append((c, donde, s))
        salida.sort(key=lambda x: (-x[0], x[1], x[2].orden))
        self._cache[pieza.nombre] = salida
        return salida

    def fuertes(self, pieza: Pieza) -> list[tuple[float, int, Servicio]]:
        return [x for x in self.candidatos(pieza) if x[0] >= NOMBRE_FUERTE]

    def del_concepto(self, pieza: Pieza) -> list[Servicio]:
        """Los servicios del concepto de la pieza: el que dice su texto y, si no
        dice ninguno, el de su código de glosa. Con osteosíntesis, solo esos."""
        conceptos = _conceptos_de_busqueda(pieza)
        vivos = [s for s in self.servicios if s.total > 0]
        for primero in ("OS" if "OS" in conceptos else "", pieza.principal):
            if primero:
                suyos = [s for s in vivos if primero in s.conceptos]
                if suyos:
                    return suyos
        return [s for s in vivos if s.conceptos & conceptos]


def _como_cuadra(valor: int, s: Servicio, cantidad: int = 0) -> str:
    """Cómo explica el DGH el valor: el total del servicio o unas unidades de
    su precio («6 × $72.690»). Vacío si no lo explica."""
    if valor <= 0:
        return ""
    if valor == s.total:
        return f"el total facturado de {s.codigo} ({_plata(s.total)})"
    for u in sorted(s.unitarios, reverse=True):
        if u > 0 and valor % u == 0 and 1 <= valor // u <= s.unidades:
            k = valor // u
            if not cantidad or cantidad == k:
                return f"{k} × {_plata(u)} de {s.codigo}"
    return ""


_RE_MENOS_PORCIENTO = re.compile(r"MENOS\s+EL\s+(\d{1,2})\s?%")


# Por el valor solo, sin el nombre, una pieza cruza con el total del servicio o
# con pocas unidades: «106.520 × $20» de OXÍGENO no explica un hemocultivo.
UNIDADES_SIN_NOMBRE = 3


def _cuadra_sin_nombre(valor: int, s: Servicio, cantidad: int) -> str:
    como = _como_cuadra(valor, s, cantidad)
    if not como or valor == s.total:
        return como
    k = next((valor // u for u in sorted(s.unitarios, reverse=True) if u and valor % u == 0), 0)
    if (cantidad and k == cantidad) or (not cantidad and k <= UNIDADES_SIN_NOMBRE):
        return como
    return ""


def esperado(pieza: Pieza, fac: Factura) -> tuple[int | None, str]:
    """Lo que valdría según el DGH una pieza que no trae cifra, y por qué."""
    fuertes = fac.fuertes(pieza)
    if fuertes:
        s = fuertes[0][2]
    else:
        mismos = fac.del_concepto(pieza)
        if not mismos:
            return None, ""
        s = max(mismos, key=lambda x: (x.total, -x.orden))
    m = _RE_PORCENTAJE.search(pieza.nombre[:80])
    if m and 0 < int(m.group(1)) <= 100:
        pct = int(m.group(1))
        return (
            round(s.total * pct / 100),
            f"el {pct} % de lo facturado de {s.codigo} ({_plata(s.total)})",
        )
    if pieza.reconoce and s.total > pieza.reconoce * 100:
        return (
            s.total - pieza.reconoce * 100,
            f"lo facturado de {s.codigo} ({_plata(s.total)}) menos lo que se reconoce "
            f"({a_texto(pieza.reconoce)})",
        )
    m = _RE_MENOS_PORCIENTO.search(pieza.nombre)
    if m and _RE_DIFERENCIA.search(pieza.nombre[:160]):
        pct = int(m.group(1))
        return (
            round(s.total * pct / 100),
            f"el {pct} % de lo facturado de {s.codigo} ({_plata(s.total)}): se reconoce la "
            f"tarifa menos el {pct} %",
        )
    if pieza.cantidad and s.unitario:
        return (
            min(pieza.cantidad * s.unitario, s.total),
            f"{pieza.cantidad} × {_plata(s.unitario)} de {s.codigo}",
        )
    return s.total, f"lo facturado de {s.codigo} ({_plata(s.total)})"


# ─── Que el bloque sume la columna VALOR ────────────────────────────────────

AVISO_DEDUCIDO_DGH = (
    "DEDUCIDO: la Secretaría no escribió el valor de «{nombre}»; va {valor}, {como}, y así el "
    "bloque suma la columna VALOR. Confirmar"
)
AVISO_DEDUCIDO_REPARTIDO = (
    "DEDUCIDO: la Secretaría no escribió el valor de «{nombre}»; lo que falta para la columna "
    "VALOR ({falta}) se repartió entre los «SE GLOSA» sin valor según el DGH. Confirmar"
)
AVISO_SEGUN_DGH = (
    "la Secretaría escribió {escrito} y el DGH dice {corregido} ({como}): con {corregido} el "
    "bloque suma la columna VALOR. Confirmar"
)
AVISO_REFERENCIA = (
    "«{valor}» es una cifra de referencia del texto (lo facturado), no una glosa: sin ella el "
    "bloque suma la columna VALOR"
)
AVISO_RECONOCIDO_GLOSA = (
    "«{valor}» se leyó como lo que se reconoce; como glosa, el bloque suma la columna VALOR. "
    "Confirmar"
)


def _transpuestas(centavos: int) -> list[int]:
    """Las cifras que salen de cambiar de puesto dos dígitos (en pesos enteros)."""
    if centavos % 100:
        return []
    digitos = list(str(centavos // 100))
    salida = set()
    for i, j in itertools.combinations(range(len(digitos)), 2):
        if digitos[i] != digitos[j]:
            otra = digitos[:]
            otra[i], otra[j] = otra[j], otra[i]
            if otra[0] != "0":
                salida.add(int("".join(otra)) * 100)
    return sorted(salida)


def _deducir(sin: list[Pieza], falta: int, fac: Factura) -> None:
    """Pone lo que falta para la columna VALOR en los «SE GLOSA» sin cifra."""
    if len(sin) == 1:
        p = sin[0]
        e, como = esperado(p, fac)
        p.valor, p.deducido = falta, True
        aviso = AVISO_DEDUCIDO.format(nombre=_corto(p.nombre), valor=_plata(falta))
        if e == falta:
            aviso += f"; coincide con {como}"
        p.avisos.append(aviso)
        return
    esperados = [(p, *esperado(p, fac)) for p in sin]
    con_valor = [x for x in esperados if x[1]]
    # Los que suman justo lo que falta; los demás son explicación del texto.
    if len(con_valor) <= 12:
        for r in range(len(con_valor), 0, -1):
            for combo in itertools.combinations(con_valor, r):
                if sum(x[1] for x in combo) == falta:
                    for p, e, como in combo:
                        p.valor, p.deducido = e, True
                        p.avisos.append(
                            AVISO_DEDUCIDO_DGH.format(
                                nombre=_corto(p.nombre), valor=_plata(e), como=como
                            )
                        )
                    return
    # Si no: cada uno lo que dice el DGH, los que el DGH no explica se reparten
    # lo que quede, y la diferencia va al de más valor («SE RECONOCE… AL 100 %
    # $1.003.030… SE GLOSA LA DIFERENCIA DE TODO LO FACTURADO»: lo reconocido se
    # descuenta del procedimiento mayor).
    resta = falta - sum(x[1] for x in con_valor)
    sueltos = [x for x in esperados if not x[1]]
    for p, e, _como in con_valor:
        p.valor = e
    if sueltos and resta > 0:
        parte = resta // len(sueltos) // 100 * 100
        for k, (p, _e, _como) in enumerate(sueltos):
            p.valor = resta - parte * (len(sueltos) - 1) if k == len(sueltos) - 1 else parte
        resta = 0
    if resta:
        mayor = max((x[0] for x in esperados if x[0].valor), key=lambda p: p.valor or 0)
        if (mayor.valor or 0) + resta > 0:
            mayor.valor = (mayor.valor or 0) + resta
            mayor.avisos.append(
                f"lo que dice el DGH de los «SE GLOSA» sin valor no suma lo que falta para la "
                f"columna VALOR: la diferencia ({_plata(resta)}) va en este, el de más valor"
            )
    for p, _e, _como in esperados:
        if p.valor:
            p.deducido = True
            p.avisos.insert(
                0, AVISO_DEDUCIDO_REPARTIDO.format(nombre=_corto(p.nombre), falta=_plata(falta))
            )


def cuadrar(piezas: list[Pieza], ments: list[Mencion], objetivo: int, fac: Factura) -> None:
    """Hace que las piezas del bloque sumen `objetivo` (la columna VALOR, en
    centavos), como dice el punto 2 del encabezado. Cambia `piezas` en el
    sitio: quedan solo las que llevan valor."""
    con = [p for p in piezas if p.valor is not None]
    sin = [p for p in piezas if p.valor is None]
    falta = objetivo - sum(p.valor or 0 for p in con)
    if falta > 0 and sin:
        _deducir(sin, falta, fac)
    elif falta and con:
        _corregir(piezas, con, ments, falta, fac)
    elif falta > 0:
        piezas.append(Pieza(falta, "", 0, avisos=[AVISO_SIN_VALORES.format(valor=_plata(falta))]))
    piezas[:] = [p for p in piezas if p.valor]


def _corregir(
    piezas: list[Pieza], con: list[Pieza], ments: list[Mencion], falta: int, fac: Factura
) -> None:
    """Las piezas con cifra no suman la columna: el cambio más pequeño que la
    haga cuadrar, y si no hay, la diferencia al renglón mayor."""
    # 1. Una cifra que el texto cita (lo facturado), no una glosa.
    if falta < 0:
        sobra = [p for p in con if p.valor == -falta]
        if sobra:
            p = sobra[0]
            vecino = next((x for x in con if x is not p), None)
            if vecino is not None:
                vecino.avisos.append(AVISO_REFERENCIA.format(valor=_plata(p.valor)))
            p.valor = 0
            return
    # 2. Lo que se leyó como reconocido era glosa.
    if falta > 0:
        for m in ments:
            if m.tipo == "REC" and m.valor * 100 == falta:
                duena = [p for p in piezas if p.inicio <= m.inicio] or piezas
                p = duena[-1]
                nueva = Pieza(falta, p.nombre, m.inicio, p.cantidad, texto=p.texto)
                nueva.conceptos = set(p.conceptos)
                nueva.avisos.append(AVISO_RECONOCIDO_GLOSA.format(valor=_plata(falta)))
                piezas.append(nueva)
                piezas.sort(key=lambda x: x.inicio)
                return
    # 3. Dos dígitos cambiados de puesto.
    for p in sorted(con, key=lambda x: -(x.valor or 0)):
        for otra in _transpuestas(p.valor or 0):
            if otra - (p.valor or 0) == falta:
                p.avisos.append(
                    AVISO_TRANSPUESTA.format(escrito=_plata(p.valor or 0), corregido=_plata(otra))
                )
                p.valor = otra
                return
    # 4. Una diferencia que explica el DGH.
    for p in sorted(con, key=lambda x: -(x.valor or 0)):
        nuevo = (p.valor or 0) + falta
        if nuevo <= 0:
            continue
        for _c, _d, s in fac.fuertes(p):
            como = _como_cuadra(nuevo, s, p.cantidad)
            if como and not _como_cuadra(p.valor or 0, s, p.cantidad):
                p.avisos.append(
                    AVISO_SEGUN_DGH.format(
                        escrito=_plata(p.valor or 0), corregido=_plata(nuevo), como=como
                    )
                )
                p.valor = nuevo
                return
    # 5. La diferencia al renglón mayor.
    p = max(con, key=lambda x: x.valor or 0)
    suman = sum(x.valor or 0 for x in con)
    p.avisos.append(
        AVISO_DIFERENCIA.format(
            suman=_plata(suman), valor=_plata(suman + falta), diferencia=_plata(falta)
        )
    )
    p.valor = (p.valor or 0) + falta


# ─── El servicio de cada pieza ──────────────────────────────────────────────

AVISO_EMPATE = "el texto nombra igual a {otros}: se tomó {codigo}. Confirmar"


@dataclass
class Renglon:
    """Un renglón del archivo de OBJECIONES."""

    factura: str
    bloque: int
    pieza: Pieza
    valor: int  # centavos
    servicio: Servicio | None
    confianza: str
    motivo: str
    avisos: list[str] = field(default_factory=list)
    codigo: str = ""


AVISO_FAMILIA = (
    "la pieza no nombra cada servicio: va en todos los de {nombre}, porque así da el valor "
    "exacto. Confirmar"
)
# Cuántos servicios nombrados se combinan, como mucho, para explicar un valor.
MAXIMO_NOMBRADOS = 10

Partes = list[tuple[Servicio | None, int, str, str, list[str]]]


def _varios_nombrados(
    pieza: Pieza, fac: Factura, valor: int, cands: list[tuple[float, int, Servicio]]
) -> Partes:
    """La pieza nombra varios servicios y suman su valor, cada uno completo o
    con las unidades que dice el texto: «5 DÍAS DE ESTANCIA CON MANEJO DIARIO
    POR VALOR DE $2.660.000» son los 5 días de la habitación ($2.132.500) y
    los 5 del manejo ($527.500). Entre las combinaciones que dan el valor gana
    la de los servicios más nombrados. Vacío si ninguna lo da."""
    nombrados = sorted(cands[:MAXIMO_NOMBRADOS], key=lambda x: (x[1], x[2].orden))
    if len(nombrados) < 2 or valor <= 0:
        return []
    opciones: list[list[tuple[int, str]]] = []
    for _, _, s in nombrados:
        cupo = fac.cupo(s)
        propias = []
        if 0 < s.total <= cupo:
            propias.append((s.total, f"el total facturado de {s.codigo}"))
        n = pieza.cantidad
        if n and n < s.unidades and s.unitario and n * s.unitario <= cupo:
            propias.append((n * s.unitario, f"{n} × {_plata(s.unitario)} de {s.codigo}"))
        opciones.append(propias)
    # Suma parcial (y si ya van dos servicios) → (puntaje, lo elegido).
    estados: dict[tuple[int, int], tuple[float, tuple[tuple[int, int], ...]]] = {(0, 0): (0.0, ())}
    for k, propias in enumerate(opciones):
        nuevos = dict(estados)
        for (suma, cuantos), (puntaje, elegido) in estados.items():
            for i, (v, _) in enumerate(propias):
                if suma + v > valor:
                    continue
                clave = (suma + v, min(cuantos + 1, 2))
                otro = (puntaje + nombrados[k][0], (*elegido, (k, i)))
                if clave not in nuevos or otro[0] > nuevos[clave][0]:
                    nuevos[clave] = otro
        estados = nuevos
    final = estados.get((valor, 2))
    if final is None:
        return []
    elegido = final[1]
    confianza = "ALTA" if all(nombrados[k][0] >= NOMBRE_FUERTE for k, _ in elegido) else "MEDIA"
    return [
        (
            nombrados[k][2],
            opciones[k][i][0],
            confianza,
            f"nombre ({nombrados[k][0]:.0%}) y valor: la pieza nombra {len(elegido)} servicios "
            f"y suman lo glosado ({opciones[k][i][1]})",
            [AVISO_REPARTIDO],
        )
        for k, i in elegido
    ]


def _toda_la_familia(pieza: Pieza, fac: Factura, valor: int) -> Partes:
    """La pieza glosa todo lo de su concepto, o un porcentaje de cada servicio:
    «SE GLOSA MATERIAL DE OTS POR VALOR DE $2.069.300» es todo el material de
    osteosíntesis de la factura, y «EL 30% DEL MOTS» el 30 % de cada uno.
    Vacío si la cuenta no da el valor exacto (hasta un peso por servicio, del
    redondeo del porcentaje)."""
    familia = [s for s in fac.del_concepto(pieza) if fac.cupo(s) > 0]
    if len(familia) < 2 or valor <= 0:
        return []
    if all("OS" in s.conceptos for s in familia):
        nombre = "el material de osteosíntesis de la factura"
    else:
        nombre = "su concepto en la factura"
    m = _RE_PORCENTAJE.search(pieza.nombre[:80])
    if m and 0 < int(m.group(1)) < 100:
        pct = int(m.group(1))
        partes = [round(s.total * pct / 100) for s in familia]
        resto = valor - sum(partes)
        if abs(resto) > 100 * len(familia):
            return []
        mayor = max(range(len(familia)), key=lambda k: (partes[k], -k))
        partes[mayor] += resto
        porque = f"el {pct} % de cada servicio de {nombre} ({len(familia)} servicios)"
    elif sum(fac.cupo(s) for s in familia) == valor:
        partes = [fac.cupo(s) for s in familia]
        porque = f"todo lo facturado de {nombre}: {len(familia)} servicios suman lo glosado"
    else:
        return []
    if any(p <= 0 or p > fac.cupo(s) for p, s in zip(partes, familia)):
        return []
    aviso = AVISO_FAMILIA.format(nombre=nombre)
    return [(s, p, "MEDIA", porque, [aviso]) for s, p in zip(familia, partes)]


def _cuadra_como_diferencia(valor: int, s: Servicio, fac: Factura, cantidad: int) -> str:
    """«12 DÍAS DE ESTANCIA» por $11.726.400 son 12 × ($1.403.700 − $426.500):
    la Secretaría reconoce esos días como habitación y glosa la diferencia con
    el día de cuidado intermedio. Vacío si la cuenta no da."""
    if not cantidad or cantidad > s.unidades or valor % cantidad:
        return ""
    por_dia = valor // cantidad
    for o in fac.servicios:
        if o is s or not (o.conceptos & s.conceptos):
            continue
        for u in sorted(s.unitarios, reverse=True):
            if u - por_dia > 0 and u - por_dia in o.unitarios:
                return (
                    f"{cantidad} × ({_plata(u)} − {_plata(u - por_dia)}): la diferencia con el "
                    f"día de {o.codigo}"
                )
    return ""


def homologar(pieza: Pieza, fac: Factura) -> Partes:
    """[(servicio, centavos, confianza, por qué cruzó, avisos)] de la pieza:
    casi siempre uno; varios si la pieza nombra varios servicios y su valor
    pasa lo de uno."""
    valor = pieza.valor or 0
    vivos = [s for s in fac.servicios if s.total > 0]
    if not vivos:
        return [(None, valor, "SIN CRUCE", "", [AVISO_SIN_FACTURA])]
    cands = fac.candidatos(pieza)
    principal = pieza.principal
    if principal in CONCEPTOS_CON_MARCA and any(principal in s.conceptos for s in vivos):
        # «SE GLOSA ESTANCIA POR 9 DÍAS… POR FALTA DE OPORTUNIDAD EN REPORTE DE
        # COLANGIORESONANCIA» es estancia: un servicio de otro concepto no la
        # explica, así su nombre esté en la pieza. Un servicio sin concepto
        # (un procedimiento, una órtesis del taller) sí puede ser, menos en la
        # estancia, que el DGH siempre nombra (INTERNACIÓN, CUIDADO,
        # OBSERVACIÓN): «12 DÍAS DE ESTANCIA… EN ESPERA DE AMPUTACIÓN».
        neutros = principal != "01"
        cands = [
            x for x in cands if principal in x[2].conceptos or (neutros and not x[2].conceptos)
        ]
    fuertes = [x for x in cands if x[0] >= NOMBRE_FUERTE]
    diferencia = bool(_RE_DIFERENCIA.search(pieza.nombre[:160]))
    # 1. Nombrado, y el DGH explica el valor.
    cuadran = [
        (c, d, s, como) for c, d, s in fuertes if (como := _como_cuadra(valor, s, pieza.cantidad))
    ]
    if cuadran:
        c, _, s, como = cuadran[0]
        otros = [x[2].codigo for x in cuadran[1:] if x[0] >= c - 0.01]
        avisos = [AVISO_EMPATE.format(otros=", ".join(otros), codigo=s.codigo)] if otros else []
        confianza = "MEDIA" if otros else "ALTA"
        return [(s, valor, confianza, f"nombre ({c:.0%}) y valor: {como}", avisos)]
    nombrados = sorted(fuertes[:10], key=lambda x: (x[1], x[2].orden))
    # 2. Varios servicios nombrados que suman el valor: completos, o con las
    #    unidades que dice el texto.
    if not diferencia:
        partes = _varios_nombrados(pieza, fac, valor, cands)
        if partes:
            return partes
    # 2b. Todo lo de su concepto, o un porcentaje de cada uno: «MATERIAL DE OTS»,
    #     «EL 30% DEL MOTS».
    partes = _toda_la_familia(pieza, fac, valor)
    if partes:
        return partes
    if fuertes:
        c, _, s = fuertes[0]
        # 3. Varios nombrados y el valor pasa el cupo del primero: repartido en
        #    el orden del texto, cada uno hasta lo que le queda.
        if not diferencia and len(nombrados) >= 2 and valor > fac.cupo(s):
            partes: list[list] = []
            resta = valor
            for c2, _, s2 in nombrados:
                toma = min(max(fac.cupo(s2), 0), resta)
                if toma <= 0:
                    continue
                partes.append(
                    [s2, toma, "MEDIA", f"nombre ({c2:.0%}); repartido", [AVISO_REPARTIDO]]
                )
                resta -= toma
                if not resta:
                    break
            if resta:
                if partes:
                    partes[0][1] += resta
                else:
                    partes.append([s, resta, "MEDIA", f"nombre ({c:.0%})", [AVISO_REPARTIDO]])
            return [tuple(x) for x in partes]
        # 4. El más nombrado: con mayor valor cobrado, una parte de lo facturado.
        otros = [x[2].codigo for x in fuertes[1:] if x[0] >= c - 0.01]
        # «SE AJUSTA MVC EN LAS DOS»: la diferencia va en las dos, según lo
        # facturado de cada una.
        if diferencia and len(otros) == 1 and _RE_LAS_DOS.search(pieza.nombre):
            par = [s, next(x[2] for x in fuertes[1:] if x[2].codigo == otros[0])]
            total_par = sum(x.total for x in par)
            if total_par and valor <= sum(fac.cupo(x) for x in par):
                primera = round(valor * par[0].total / total_par)
                return [
                    (x, v, "MEDIA", f"nombre ({c:.0%}); mayor valor cobrado en las dos", [])
                    for x, v in ((par[0], primera), (par[1], valor - primera))
                    if v > 0
                ]
        avisos = [AVISO_EMPATE.format(otros=", ".join(otros), codigo=s.codigo)] if otros else []
        motivo = f"nombre ({c:.0%})"
        if diferencia and valor < s.total:
            motivo += f"; mayor valor cobrado: parte de lo facturado ({_plata(s.total)})"
        return [(s, valor, "MEDIA", motivo, avisos)]
    del_concepto = fac.del_concepto(pieza)
    # 5. Del concepto de la pieza, y el DGH explica el valor («3 DÍAS DE ESTANCIA»
    #    = 3 × el día de la habitación).
    if not diferencia:
        en_orden = sorted(del_concepto, key=lambda x: (x.total != valor, x.orden))
        for s in en_orden:
            como = _cuadra_sin_nombre(valor, s, pieza.cantidad)
            if como:
                return [(s, valor, "MEDIA", f"concepto y valor: {como}", [])]
        # «12 DÍAS DE ESTANCIA» por 12 × (cuidado intermedio − habitación).
        for s in en_orden:
            como = _cuadra_como_diferencia(valor, s, fac, pieza.cantidad)
            if como:
                return [(s, valor, "MEDIA", f"concepto y valor: {como}", [])]
    # 6. Por el valor solo.
    debiles = {x[2].codigo for x in cands}
    if not diferencia:
        exactos = [s for s in vivos if _cuadra_sin_nombre(valor, s, pieza.cantidad)]
        if exactos:
            exactos.sort(key=lambda s: (s.codigo not in debiles, s.total != valor, s.orden))
            s = exactos[0]
            return [(s, valor, "BAJA", f"valor: {_como_cuadra(valor, s)}", [AVISO_SOLO_VALOR])]
    # 7. Lo que más se le parece: un nombre parecido del mismo concepto, el del
    #    concepto con más cupo, un nombre parecido, el de más cupo.
    mismos = {s.codigo for s in del_concepto}
    # Un servicio sin concepto (un procedimiento) solo se parece a una pieza que
    # no habla de estancia, material, medicamento ni ayuda diagnóstica: «12 DÍAS
    # DE ESTANCIA… EN ESPERA DE AMPUTACIÓN» no es la AMPUTACIÓN.
    marcada = bool(_conceptos_de_busqueda(pieza) & CONCEPTOS_CON_MARCA)
    parecidos = [x for x in cands if x[2].codigo in mismos or (not x[2].conceptos and not marcada)]
    if parecidos:
        c, _, s = parecidos[0]
        porque = f"nombre parecido a {s.codigo} ({c:.0%})"
    elif del_concepto:
        s = max(del_concepto, key=lambda x: (fac.cupo(x), -x.orden))
        porque = f"el servicio de ese concepto con más cupo, {s.codigo}"
    elif cands:
        c, _, s = cands[0]
        porque = f"nombre parecido a {s.codigo} ({c:.0%})"
    else:
        s = max(vivos, key=lambda x: (fac.cupo(x), -x.orden))
        porque = f"el servicio de la factura con más cupo, {s.codigo}"
    return [(s, valor, "BAJA", porque, [AVISO_NO_NOMBRA.format(porque=porque)])]


# ─── El código de glosa de cada pieza ───────────────────────────────────────


# Lo que dice el texto de la causal: con el concepto, decide entre dos códigos
# del mismo concepto (TA0601 mayor valor, FA0603 incluido en la cirugía).
SENALES_DEL_GRUPO = {
    "TA": re.compile(r"MAYOR\s+VALOR|\bMVC\b|DIFERENCIA|TARIFA|SE\s+AJUSTA|PRECIO"),
    "FA": re.compile(
        r"INCLUID|HACEN?\s+PARTE|NO\s+(?:SE\s+)?FACTURA|DOTACION|DOBLE\s+FACTURACION|"
        r"FACTURADO\s+DE\s+MAS|NO\s+FACTURABLE"
    ),
    "SO": re.compile(r"SOPORT|NO\s+ANEXA|NO\s+ADJUNT|NO\s+REGISTRAD|FACTURA\s+DE\s+COMPRA"),
    "CL": re.compile(
        r"PERTINEN|JUSTIFICAD|NO\s+APORT|OPORTUNIDAD|INOPORTUN|NO\s+REQUERID|NO\s+INDICAD|"
        r"NO\s+INTERPRETAD"
    ),
    "CO": re.compile(r"COBERTURA|NO\s+(?:LE\s+)?CORRESPONDE"),
    "AU": re.compile(r"AUTORIZ"),
}


def _unidades(piezas: list[Pieza]) -> list[list[int]]:
    """Las piezas seguidas de un mismo subtotal van juntas (un solo código)."""
    unidades: list[list[int]] = []
    for k, p in enumerate(piezas):
        if p.grupo >= 0 and unidades and piezas[unidades[-1][0]].grupo == p.grupo:
            unidades[-1].append(k)
        else:
            unidades.append([k])
    return unidades


def repartir_codigos(
    conceptos: list[set[str]], codigos: list[str], textos: list[str] | None = None
) -> tuple[list[int], list[int]]:
    """(el código de cada unidad —su puesto en `codigos`—, los códigos que
    quedaron sin unidad).

    La Secretaría escribe los códigos en el orden del texto: a cada unidad le
    toca el mismo código de la anterior o el siguiente, sin saltarse ninguno.
    Entre los repartos posibles gana el que más empareja el concepto del
    código (sus dos cifras del medio) con lo que nombra la unidad, y después
    su grupo (TA, FA, SO, CL…) con la causal que da el texto."""
    n, m = len(conceptos), len(codigos)
    if not n or not m:
        return [0] * n, list(range(m)) if not n else []
    del_codigo = [c[2:4] for c in codigos]
    textos = textos or [""] * n

    def puntos(i: int, j: int) -> int:
        senal = SENALES_DEL_GRUPO.get(codigos[j][:2])
        extra = 1 if senal is not None and senal.search(textos[i]) else 0
        if not conceptos[i]:
            return extra
        return (2 if del_codigo[j] in conceptos[i] else -1) + extra

    menos = float("-inf")
    dp = [[menos] * m for _ in range(n)]
    de = [[0] * m for _ in range(n)]
    if n >= m:
        dp[0][0] = puntos(0, 0)
        for i in range(1, n):
            for j in range(m):
                quedar = dp[i - 1][j]
                avanzar = dp[i - 1][j - 1] if j else menos
                if avanzar > menos and avanzar >= quedar:
                    dp[i][j], de[i][j] = avanzar + puntos(i, j), j - 1
                elif quedar > menos:
                    dp[i][j], de[i][j] = quedar + puntos(i, j), j
        fin = m - 1
    else:
        # Más códigos que unidades: a cada unidad un código distinto, en orden.
        for j in range(m):
            dp[0][j] = puntos(0, j)
        for i in range(1, n):
            mejor, desde = menos, -1
            for j in range(m):
                if j and dp[i - 1][j - 1] > mejor:
                    mejor, desde = dp[i - 1][j - 1], j - 1
                if mejor > menos:
                    dp[i][j], de[i][j] = mejor + puntos(i, j), desde
        fin = max(range(m), key=lambda j: (dp[n - 1][j], -j))
    asignado = [0] * n
    j = fin
    for i in range(n - 1, -1, -1):
        asignado[i] = j
        j = de[i][j]
    sobran = [j for j in range(m) if j not in set(asignado)]
    return asignado, sobran


# ─── El tope del DGH (DGH-09) ───────────────────────────────────────────────

AVISO_SIN_CUPO = (
    "la Secretaría glosó más de lo que tiene facturado la factura en el DGH: {valor} no caben "
    "en ningún servicio. Revisar antes de subir"
)
_ORDEN_CONFIANZA = {"SIN CRUCE": 0, "BAJA": 1, "MEDIA": 2, "ALTA": 3}


def topar(renglones: list[Renglon], fac: Factura) -> None:
    """Lo objetado de un servicio no pasa lo que tiene facturado (DGH-09).

    Lo que sobra se baja primero de los renglones menos seguros, del último
    hacia atrás, y se completa en otros servicios de la misma factura: primero
    los que la pieza nombra, después los de su concepto, y entre ellos el de
    más cupo, para que salgan pocos renglones. Cada renglón nuevo lleva el
    código del que se bajó y va en BAJA a REVISAR, para que la factura siga
    sumando lo que glosó la Secretaría."""
    fac.usado.clear()
    for r in renglones:
        if r.servicio is not None:
            fac.usado[r.servicio.codigo] += r.valor
    nuevos: dict[int, list[Renglon]] = defaultdict(list)
    for s in fac.servicios:
        sobra = fac.usado[s.codigo] - s.total
        if sobra <= 0:
            continue
        suyos = [(k, r) for k, r in enumerate(renglones) if r.servicio is s]
        suyos.sort(key=lambda x: (_ORDEN_CONFIANZA.get(x[1].confianza, 0), -x[0]))
        for k, r in suyos:
            if sobra <= 0:
                break
            baja = min(sobra, r.valor)
            r.valor -= baja
            sobra -= baja
            fac.usado[s.codigo] -= baja
            nombrados = {x[2].codigo for x in fac.candidatos(r.pieza)}
            conceptos = _conceptos_de_busqueda(r.pieza) | s.conceptos
            cabeza = {w for w, peso in _clave_de_la_pieza(r.pieza.nombre)[0].items() if peso >= 1}
            principal = r.pieza.principal or min(s.conceptos, default="")
            # Primero lo del concepto de la pieza que comparte una palabra de su
            # comienzo: la TRANSFUSIÓN DE HEMODERIVADOS se completa en otra
            # transfusión y no en la habitación que nombra su explicación
            # («INCLUIDO EN ESTANCIA»); las vendas en otra venda y no en una
            # placa; el MOTS en otro material de osteosíntesis.
            receptores = sorted(
                (x for x in fac.servicios if x is not s and fac.cupo(x) > 0),
                key=lambda x: (
                    bool(principal) and principal not in x.conceptos,
                    not any(cabeza & t for t in x.raices),
                    not (x.conceptos & conceptos),
                    ("OS" in x.conceptos) != ("OS" in conceptos),
                    -fac.cupo(x),
                    x.codigo not in nombrados,
                    x.orden,
                ),
            )
            for x in receptores:
                if baja <= 0:
                    break
                toma = min(baja, fac.cupo(x))
                fac.usado[x.codigo] += toma
                baja -= toma
                nuevos[k].append(
                    Renglon(
                        r.factura,
                        r.bloque,
                        r.pieza,
                        toma,
                        x,
                        "BAJA",
                        f"completado por el tope de {s.codigo}",
                        [
                            AVISO_TOPE.format(
                                servicio=s.codigo, tope=_plata(s.total), valor=_plata(toma)
                            )
                        ],
                        r.codigo,
                    )
                )
            if baja > 0:
                r.valor += baja
                fac.usado[s.codigo] += baja
                r.avisos.append(AVISO_SIN_CUPO.format(valor=_plata(baja)))
    salida: list[Renglon] = []
    for k, r in enumerate(renglones):
        if r.valor > 0:
            salida.append(r)
        salida.extend(nuevos.get(k, []))
    renglones[:] = salida


# ─── Una factura completa ───────────────────────────────────────────────────


def renglones_de_la_factura(factura: dict, lineas: list[LineaDgh]) -> list[Renglon]:
    """Los renglones de una factura: cada bloque cuadrado contra su columna
    VALOR, cada pieza con su código y su servicio, y el tope del DGH."""
    fac = Factura(lineas)
    renglones: list[Renglon] = []
    for b in factura["bloques"]:
        piezas, ments, notas = leer_piezas(b["especifica"])
        cuadrar(piezas, ments, b["valor"], fac)
        codigos = b["codigos"]
        unidades = _unidades(piezas)
        if len(unidades) < len(codigos):
            unidades = [[k] for k in range(len(piezas))]
        asignado, sobran = repartir_codigos(
            [set().union(*(piezas[k].conceptos for k in u)) for u in unidades],
            codigos,
            [" ".join(piezas[k].texto or piezas[k].nombre for k in u) for u in unidades],
        )
        for u, idx in enumerate(unidades):
            for k in idx:
                piezas[k].codigo = codigos[asignado[u]] if codigos else ""
        filas_bloque: list[Renglon] = []
        for p in piezas:
            for s, v, confianza, motivo, avisos in homologar(p, fac):
                if s is not None:
                    fac.usado[s.codigo] += v
                filas_bloque.append(
                    Renglon(
                        factura["factura"],
                        b["numero"],
                        p,
                        v,
                        s,
                        confianza,
                        motivo,
                        [*p.avisos, *avisos],
                        p.codigo,
                    )
                )
        avisos_bloque = [*b["avisos"], *notas]
        if not codigos:
            avisos_bloque.append(AVISO_SIN_CODIGOS)
        if sobran:
            avisos_bloque.append(
                "los códigos "
                + ", ".join(codigos[j] for j in sobran)
                + " no tienen un valor propio en el texto: no van en el archivo. Confirmar"
            )
        if filas_bloque and avisos_bloque:
            filas_bloque[0].avisos.extend(avisos_bloque)
        renglones.extend(filas_bloque)
    topar(renglones, fac)
    return renglones


# ─── El archivo de la Secretaría ────────────────────────────────────────────


def leer_secretaria(ruta: Path) -> tuple[list[dict], list[str]]:
    """Las facturas del archivo de la Secretaría, con sus bloques, y los avisos
    de la lectura.

    Cada factura: {"factura", "fila", "total" (centavos), "bloques": [{"numero",
    "general", "especifica", "valor" (centavos), "codigos", "avisos"}]}."""
    from openpyxl import load_workbook

    wb = load_workbook(filename=str(ruta), data_only=True, read_only=True)
    try:
        for ws in wb.worksheets:
            filas = list(ws.iter_rows(values_only=True))
            for i, fila in enumerate(filas[:FILAS_CABECERA]):
                norm = [norm_header(c) for c in fila]
                if any(h in CABECERA_FACTURA for h in norm) and any(
                    h in CABECERA_GENERAL for h in norm
                ):
                    return _leer_hoja(filas, i, norm)
    finally:
        wb.close()
    raise ValueError(
        f"{ruta.name} no parece el archivo de glosas de la Secretaría: no encontré las columnas "
        "FACTURA y OBJ. GENERAL en las primeras filas de ninguna hoja."
    )


def _leer_hoja(filas: list[tuple], cabecera: int, norm: list[str]) -> tuple[list[dict], list[str]]:
    col_factura = next(k for k, h in enumerate(norm) if h in CABECERA_FACTURA)
    col_total = next((k for k, h in enumerate(norm) if h in CABECERA_TOTAL), None)
    bloques: list[tuple[int, int, int]] = []
    for k, h in enumerate(norm):
        if h not in CABECERA_GENERAL:
            continue
        esp = next(
            (j for j in range(k + 1, min(k + 3, len(norm))) if norm[j] in CABECERA_ESPECIFICA), None
        )
        val = next(
            (j for j in range(k + 1, min(k + 4, len(norm))) if norm[j] in CABECERA_VALOR), None
        )
        if esp is not None and val is not None:
            bloques.append((k, esp, val))
    if not bloques:
        raise ValueError(
            "El archivo trae OBJ. GENERAL pero no las columnas OBJ. ESPECIFICA y VALOR a su derecha."
        )
    avisos: list[str] = []
    facturas: list[dict] = []
    for n, fila in enumerate(filas[cabecera + 1 :], start=cabecera + 2):

        def celda(k: int | None, fila=fila) -> object:
            return fila[k] if k is not None and k < len(fila) else None

        numero = _texto(celda(col_factura))
        if not numero or es_renglon_de_total(numero):
            continue
        leidos = []
        for b, (g, e, v) in enumerate(bloques, start=1):
            valor = _centavos(celda(v))
            general, especifica = _texto(celda(g)), _texto(celda(e))
            if not valor:
                if general or especifica:
                    avisos.append(
                        f"{numero}: el bloque {b} trae texto y no trae VALOR: no va en el archivo."
                    )
                continue
            codigos, avisos_codigos = codigos_de_glosa(general)
            leidos.append(
                {
                    "numero": b,
                    "general": general,
                    "especifica": especifica,
                    "valor": valor,
                    "codigos": codigos,
                    "avisos": avisos_codigos,
                }
            )
        total = _centavos(celda(col_total)) if col_total is not None else 0
        suma = sum(b["valor"] for b in leidos)
        if col_total is not None and total != suma:
            avisos.append(
                f"{numero}: los bloques suman {_plata(suma)} y VALOR TOTAL GLOSA dice "
                f"{_plata(total)}. Manda la columna VALOR de cada bloque."
            )
        if not leidos:
            if total:
                avisos.append(f"{numero}: trae VALOR TOTAL GLOSA y ningún bloque con valor.")
            continue
        facturas.append(
            {
                "factura": factura_larga(numero),
                "fila": n,
                "total": total if col_total is not None else suma,
                "bloques": leidos,
            }
        )
    return facturas, avisos


# ─── El archivo para el DGH ─────────────────────────────────────────────────


def construir_filas(
    facturas: list[dict],
    fecha: _dt.datetime,
    servicios_dgh: dict[str, list[LineaDgh]],
    trazas: list[dict] | None = None,
) -> tuple[list[dict], dict[str, int]]:
    """(los renglones del formato OBJECIONES, en pesos enteros, y lo que suma
    cada factura, en centavos)."""
    filas: list[dict] = []
    suma: dict[str, int] = defaultdict(int)
    for consec, factura in enumerate(facturas, start=1):
        lineas = servicios_dgh.get(factura["factura"], [])
        renglones = renglones_de_la_factura(factura, lineas)
        codigos = {r.codigo for r in renglones if r.codigo}
        tipo = crotipobj_factura(codigos)
        for r, valor in zip(renglones, pesos_enteros([r.valor for r in renglones])):
            suma[factura["factura"]] += valor * 100
            slnserpro = r.servicio.codigo if r.servicio is not None else None
            filas.append(
                {
                    "CDCONSEC": str(consec),
                    "CDFECDOC": fecha,
                    "CRNCXC": factura["factura"],
                    "CROFECOBJ": fecha,
                    "CROREFERE": None,
                    "CROOBSERV": None,
                    "CROCLAOBJ": CROCLAOBJ_CONST,
                    "CRNCLAOBJ": None,
                    "GENUSUARIO4": GENUSUARIO4_CONST,
                    "CRNCONOBJ": r.codigo or None,
                    "SLNSERPRO": slnserpro,
                    "IDRIPS": None,
                    "CTNCENCOS": None,  # siempre vacía (DGH-04)
                    "CROVALOBJ": valor,
                    "CRDOBSERV": construir_crdobserv(
                        r.codigo, "", r.pieza.texto or r.pieza.nombre, valor
                    ),
                    "CROTIPOBJ": tipo,
                }
            )
            if trazas is not None:
                cruce = Cruce(
                    linea=r.servicio.linea if r.servicio is not None else None,
                    confianza=r.confianza,
                    motivos=r.motivo,
                )
                tz = traza(
                    factura=factura["factura"],
                    codigo_objecion=r.codigo,
                    valor=valor,
                    cod_entidad=f"bloque {r.bloque}",
                    desc_entidad=_corto(r.pieza.nombre, 160),
                    unitario_entidad=0,
                    observacion=r.pieza.texto,
                    cruce=cruce,
                )
                if r.servicio is not None:
                    tz["servicio_dgh"] = r.servicio.nombre
                    tz["unitario_dgh"] = _pesos(r.servicio.unitario)
                tz["aviso"] = "; ".join(dict.fromkeys(a for a in r.avisos if a))
                trazas.append(tz)
    return filas, suma


def avisos_del_lote(facturas: list[dict], suma: dict[str, int]) -> list[str]:
    """Factura por factura, si el archivo suma la columna VALOR TOTAL GLOSA.

    Los centavos no son un descuadre: DGH no los recibe (`pesos_enteros`), y se
    dicen aparte."""
    avisos = []
    con_centavos = []
    for f in facturas:
        va = suma.get(f["factura"], 0)
        if va == sin_centavos(f["total"]):
            if va != f["total"]:
                con_centavos.append(f)
            continue
        avisos.append(
            f"{f['factura']} (fila {f['fila']}): la Secretaría glosó {_plata(f['total'])} y el "
            f"archivo suma {_plata(va)}: NO CUADRA por {_plata(f['total'] - va)}."
        )
    if con_centavos:
        avisos.append(
            "La Secretaría glosó con centavos en "
            + ", ".join(f["factura"] for f in con_centavos)
            + ": DGH solo recibe pesos enteros, así que el archivo va sin ellos ("
            + _plata(sum(f["total"] % 100 for f in con_centavos))
            + " en total)."
        )
    return avisos


# ─── CLI ─────────────────────────────────────────────────────────────────────


def _parse_fecha(texto: str | None) -> _dt.datetime:
    if not texto:
        hoy = _dt.date.today()
        return _dt.datetime(hoy.year, hoy.month, hoy.day)
    try:
        return _dt.datetime.strptime(texto.strip(), "%Y-%m-%d")
    except ValueError:
        logger.error("--fecha inválida: %r (use AAAA-MM-DD, p. ej. 2026-12-17)", texto)
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--entrada", type=Path, required=True, help="Glosa de la Secretaría (.xlsx)")
    ap.add_argument(
        "--servicios-dgh",
        type=Path,
        required=True,
        help="Export de servicios facturados del DGH de esas facturas",
    )
    ap.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="OBJECIONES_….xlsx que se sube (por defecto, en la carpeta del archivo de entrada)",
    )
    ap.add_argument(
        "--reporte-cruce",
        type=Path,
        default=None,
        help="CRUCE_….xlsx, con la hoja REVISAR (por defecto, junto al de OBJECIONES)",
    )
    ap.add_argument("--fecha", default=None, help="Fecha del cargue (AAAA-MM-DD); por defecto, hoy")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    for ruta in (args.entrada, args.servicios_dgh):
        if not ruta.is_file():
            logger.error("No existe el archivo: %s", ruta)
            return 1
    try:
        logger.info("Leyendo la glosa de la Secretaría: %s", args.entrada.name)
        facturas, avisos_lectura = leer_secretaria(args.entrada)
        logger.info("Leyendo el export del DGH (puede tardar un minuto): %s", args.servicios_dgh)
        servicios_dgh = leer_servicios_dgh(args.servicios_dgh, avisar=logger.warning)
    except ValueError as e:
        logger.error(str(e))
        return 1
    glosado = sum(f["total"] for f in facturas)
    logger.info("  %d factura(s) glosadas por %s.", len(facturas), _plata(glosado))
    fecha = _parse_fecha(args.fecha)
    salida = args.salida or args.entrada.parent / f"{PREFIJO_OBJECIONES}_{fecha:%d%m%Y}.xlsx"
    reporte = args.reporte_cruce or salida.with_name(
        salida.name.replace(PREFIJO_OBJECIONES, PREFIJO_CRUCE, 1)
        if PREFIJO_OBJECIONES in salida.name
        else f"CRUCE_{salida.name}"
    )

    trazas: list[dict] = []
    filas, suma = construir_filas(facturas, fecha, servicios_dgh, trazas)
    cuenta = {k: sum(1 for t in trazas if t["confianza"] == k) for k in ("ALTA", "MEDIA", "BAJA")}
    logger.info("    ALTA=%d  MEDIA=%d  BAJA=%d", cuenta["ALTA"], cuenta["MEDIA"], cuenta["BAJA"])
    vacias = sum(1 for f in filas if not f["SLNSERPRO"])
    logger.info(
        "  SLNSERPRO: %d de %d con código%s",
        len(filas) - vacias,
        len(filas),
        f"  ⚠ {vacias} EN BLANCO: DGH rechaza el archivo así" if vacias else " (ninguna vacía)",
    )
    revision = [
        {
            "factura": f["CRNCXC"],
            "slnserpro": f["SLNSERPRO"],
            "ctncencos": f["CTNCENCOS"],
            "crotipobj": f["CROTIPOBJ"],
            "codigo_glosa": f["CRNCONOBJ"],
            "valor": f["CROVALOBJ"],
        }
        for f in filas
    ]
    verificar_reglas(revision, servicios_dgh, avisar=logger.info)
    va = sum(suma.values())
    entero = lo_glosado_en_pesos(facturas) * 100
    avisos = list(avisos_lectura)
    avisos.extend(avisos_de_valor(revision, servicios_dgh))
    avisos.extend(avisos_del_lote(facturas, suma))
    if va != entero:
        avisos.extend(aviso_del_total(entero // 100, va // 100))
    for aviso in avisos:
        logger.warning("  ⚠ %s", aviso)

    escribir_objeciones(filas, salida)
    logger.info("\nOBJECIONES: %d renglones → %s", len(filas), salida)
    escribir_reporte_cruce(trazas, reporte, entidad=ENTIDAD)
    revisar = sum(1 for t in trazas if t["aviso"] or t["confianza"] in ("BAJA", "SIN CRUCE"))
    logger.info("Detalle del cruce: %s (%d en la hoja REVISAR).", reporte, revisar)
    if va == glosado:
        cuenta = "  (cuadra)"
    elif va == entero:
        cuenta = f"  (cuadra, sin los {_plata(glosado - va)} de centavos, que DGH no recibe)"
    else:
        cuenta = f"  NO CUADRA por {_plata(glosado - va)}"
    logger.info(
        "  Facturas: %d  |  Glosado por la Secretaría: %s  |  En el archivo: %s%s",
        len(facturas),
        _plata(glosado),
        _plata(va),
        cuenta,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
