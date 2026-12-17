@echo off
REM ====================================================================
REM  AUDITAR_DEV_EPS.cmd  -  Bot de doble clic para el Motor Glosas HUS.
REM  Audita las devoluciones de Nueva EPS factura por factura.
REM
REM  FORMATO 2026 (06-10-2026): si el Excel trae los bloques SOPORTES FEV,
REM  SOPORTES PDE, RIPS - JSON y la columna AFILIACION POR SAT, los llena
REM  desde la carpeta de radicacion (\\Prime\radicacion_2026): FEV_*.pdf,
REM  PDE_*.pdf y Rips_*.json del mismo envio. Varios valores van con ||.
REM  FORMATO VIEJO: cruza el RIPS (JSON) con los soportes OPF/PDE y llena
REM  RIPS-JSON, SOPORTES y la OBSERVACION, como siempre.
REM
REM  Pon el Excel de devoluciones (NUEVA_EPS_DEV.xlsx) junto a este .cmd.
REM  El Excel llenado queda como *_AUDITADO.xlsx (el original no se toca).
REM
REM  PERMISOS: sesion normal. NO hace falta "Ejecutar como administrador".
REM  Se instala solo Python, openpyxl y el lector de PDF si faltan.
REM  USO: doble clic.
REM ====================================================================
chcp 65001 >nul 2>&1
setlocal EnableExtensions DisableDelayedExpansion
title AUDITAR DEVOLUCIONES EPS - Motor Glosas HUS

echo.
echo ============================================================
echo   AUDITAR DEVOLUCIONES EPS  -  DGH vs RIPS(JSON) vs soportes
echo ============================================================
echo.

REM --- 1) Buscar Python (validando por ejecucion) ---------------------
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if not defined PYEXE ( python -c "import sys" >nul 2>&1 && set "PYEXE=python" )
if not defined PYEXE ( python3 -c "import sys" >nul 2>&1 && set "PYEXE=python3" )
if not defined PYEXE goto instalarpython

:deps
REM --- 2) Asegurar openpyxl (Excel), pymupdf (PDF) y OCR --------------
%PYEXE% -c "import openpyxl, fitz, pytesseract, PIL" >nul 2>&1 && goto ocrbin
echo [i] Instalando componentes (Excel, lector de PDF y OCR) por unica vez, espera...
%PYEXE% -m pip install --quiet --user openpyxl pymupdf pytesseract pillow >nul 2>&1
%PYEXE% -c "import openpyxl" >nul 2>&1 || ( echo [ATENCION] No quedo openpyxl: el Excel puede fallar. )
%PYEXE% -c "import fitz" >nul 2>&1 || ( echo [ATENCION] No quedo el lector de PDF: los soportes saldran vacios. )

:ocrbin
REM --- 2b) Motor de OCR (Tesseract) para los PDF que son imagen -------
where tesseract >nul 2>&1 && goto motor
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" goto motor
if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" goto motor
echo [i] Instalando el motor de OCR (Tesseract) por unica vez, espera...
where winget >nul 2>&1 && winget install -e --id UB-Mannheim.TesseractOCR --silent --disable-interactivity --accept-package-agreements --accept-source-agreements >nul 2>&1
if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" goto motor
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" goto motor
where tesseract >nul 2>&1 && goto motor
REM winget no sirvio: descargar el instalador oficial (por usuario, sin admin)
set "TESS=%TEMP%\tesseract_hus.exe"
set "TESSURL=https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.3.3.20231005.exe"
del "%TESS%" >nul 2>&1
echo [i] Descargando el motor de OCR (50 MB aprox.), espera...
curl.exe -L -s -o "%TESS%" "%TESSURL%" 2>nul
if not exist "%TESS%" powershell -NoProfile -Command "Invoke-WebRequest -Uri $env:TESSURL -OutFile $env:TESS" >nul 2>&1
if exist "%TESS%" "%TESS%" /S /D=%LOCALAPPDATA%\Programs\Tesseract-OCR
del "%TESS%" >nul 2>&1
if exist "%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe" goto motor
echo [ATENCION] No se pudo instalar Tesseract (OCR). Tranquilo: los PDF que
echo            tienen texto se leen y auditan igual; solo los soportes que son
echo            SOLO imagen quedaran pendientes de OCR. Se puede instalar a mano
echo            desde https://github.com/UB-Mannheim/tesseract/wiki

:motor
REM --- 3) Localizar el motor Python -----------------------------------
set "MOTOR=%~dp0auditar_devoluciones_eps.py"
if exist "%MOTOR%" goto pedir
set "MOTOR=%~dp0tools\auditar_devoluciones_eps.py"
if exist "%MOTOR%" goto pedir
set "MOTOR=%TEMP%\auditar_dev_eps_hus.py"
set "ORIGENCMD=%~f0"
del "%MOTOR%" >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -Command "$l=Get-Content -LiteralPath $env:ORIGENCMD -Encoding UTF8; $h=$l|Select-String -SimpleMatch ('#PY'+'START#'); if(-not $h){exit 3}; $k=$h[0].LineNumber; ($l[$k..($l.Count-1)]) -join [Environment]::NewLine | Set-Content -LiteralPath $env:MOTOR -Encoding UTF8"
if errorlevel 1 goto sinmotor
if not exist "%MOTOR%" goto sinmotor

:pedir
REM --- 4) Excel de devoluciones (propone el mas reciente junto al cmd) -
REM  Primero el de NUEVA EPS, despues cualquiera con DEV en el nombre, y si no
REM  el Excel mas reciente. Nunca el _AUDITADO ni el ~$ que deja Excel abierto.
REM  (06-10-2026: proponia "DEV SALUD TOTAL.xlsx" por ir primero en el abecedario.)
set "EXCEL="
for /f "delims=" %%F in ('dir /b /a-d /o-d "%~dp0*.xlsx" 2^>nul ^| findstr /i "NUEVA" ^| findstr /i "DEV" ^| findstr /v /i "_AUDITADO" ^| findstr /v /b /l /c:"~$"') do if not defined EXCEL set "EXCEL=%~dp0%%F"
if not defined EXCEL for /f "delims=" %%F in ('dir /b /a-d /o-d "%~dp0*.xlsx" 2^>nul ^| findstr /i "DEV" ^| findstr /v /i "_AUDITADO" ^| findstr /v /b /l /c:"~$"') do if not defined EXCEL set "EXCEL=%~dp0%%F"
if not defined EXCEL for /f "delims=" %%F in ('dir /b /a-d /o-d "%~dp0*.xlsx" 2^>nul ^| findstr /v /i "_AUDITADO" ^| findstr /v /b /l /c:"~$"') do if not defined EXCEL set "EXCEL=%~dp0%%F"
echo   Excel de devoluciones (Enter para usar el detectado):
setlocal EnableDelayedExpansion
echo   [!EXCEL!]
endlocal
set /p "EXCEL=  Ruta: "
set "EXCEL=%EXCEL:"=%"
if not defined EXCEL (
  echo [ERROR] No hay Excel de devoluciones junto a este .cmd.
  echo.
  pause
  exit /b 2
)
echo.
REM --- 5) Base de facturas/JSON: solo la usa el formato viejo ---------
set "FBASE=\\172.16.32.83\factura_electronica_net22"
REM --- 6) Carpeta de radicacion (FEV, PDE, JSON y soportes) ----------
set "SBASE=\\Prime\radicacion_2026"
echo   Carpeta de radicacion (Enter para \\Prime\radicacion_2026; el bot busca
echo   primero en el mes de radicacion y en el de la factura):
setlocal EnableDelayedExpansion
echo   [!SBASE!]
endlocal
set /p "SBASE=  Ruta: "
set "SBASE=%SBASE:"=%"
if not defined SBASE set "SBASE=\\Prime\radicacion_2026"
:sbs
if "%SBASE:~-1%"=="\" ( set "SBASE=%SBASE:~0,-1%" & goto sbs )
if "%SBASE:~-1%"==":" set "SBASE=%SBASE%\."
echo.
REM --- 7) Prueba con pocas facturas (piloto) ---------------------------
set "LIMITE=0"
echo   Cuantas facturas? Enter = TODAS. Para una prueba rapida escriba un
echo   numero, p. ej. 10, y revise ese Excel antes de correr todas.
set /p "LIMITE=  Facturas: "
echo %LIMITE%| findstr /r "^[0-9][0-9]*$" >nul || set "LIMITE=0"
set "OPCLIM="
if not "%LIMITE%"=="0" set "OPCLIM=--limite %LIMITE%"
echo.

REM --- 8) Ejecutar ---------------------------------------------------
%PYEXE% "%MOTOR%" "%EXCEL%" --facturas-base "%FBASE%" --soportes-base "%SBASE%" %OPCLIM%
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" ( echo [OK] Listo. Revisa el Excel *_AUDITADO.xlsx junto al original. ) else ( echo [ATENCION] Termino con codigo %RC% - revisa los mensajes de arriba. )
echo.
pause
exit /b %RC%

REM ==== Instalacion automatica de Python ==============================
:instalarpython
echo [i] No se encontro Python. Instalandolo automaticamente (sin admin),
echo     puede tardar unos minutos, NO cierres la ventana...
echo.
where winget >nul 2>&1 || goto py_descarga
winget install -e --id Python.Python.3.12 --silent --disable-interactivity --accept-package-agreements --accept-source-agreements >nul 2>&1
call :redetectar
if defined PYEXE goto pyok
:py_descarga
set "PYINST=%TEMP%\python_instalador_hus.exe"
set "PYURL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
del "%PYINST%" >nul 2>&1
echo [i] Descargando Python desde python.org - 25 MB aprox., espera...
curl.exe -L -s -o "%PYINST%" "%PYURL%" 2>nul
if not exist "%PYINST%" powershell -NoProfile -Command "Invoke-WebRequest -Uri $env:PYURL -OutFile $env:PYINST" >nul 2>&1
if not exist "%PYINST%" goto sinpython
"%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
del "%PYINST%" >nul 2>&1
call :redetectar
if defined PYEXE goto pyok
goto sinpython
:pyok
echo [OK] Python quedo instalado. Continuando...
echo.
goto deps
:redetectar
set "PYEXE="
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py -3"
if defined PYEXE goto :eof
python -c "import sys" >nul 2>&1 && set "PYEXE=python"
if defined PYEXE goto :eof
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PYEXE="%%D\python.exe"
if defined PYEXE %PYEXE% -c "import sys" >nul 2>&1 || set "PYEXE="
goto :eof

:sinpython
echo [ERROR] No se pudo instalar Python. Instalalo de https://www.python.org/downloads/
echo         (marca "Add python.exe to PATH") y vuelve a intentar.
echo.
pause
exit /b 1

:sinmotor
echo [ERROR] No se pudo preparar el motor. Copia tambien "auditar_devoluciones_eps.py"
echo         junto a este .cmd.
echo.
pause
exit /b 3

REM ====================================================================
REM  Motor Python embebido (copia de tools\auditar_devoluciones_eps.py).
REM ====================================================================
#PYSTART#
"""auditar_devoluciones_eps.py — Audita las devoluciones de Nueva EPS cruzando,
por cada factura, TRES fuentes: la factura del DGH (soportes), el RIPS (JSON) y
los soportes de autorización (PDF OPF/PDE). Usado por AUDITAR_DEV_EPS.cmd.

Sigue la guía de auditoría del HUS: del Excel de devoluciones toma cada factura
y verifica en el JSON de RIPS el tipo y número de documento del usuario y el
número de autorización, comparándolos con lo que traen los soportes de
autorización. Llena en el Excel los bloques:

    FACTURA DGH          -> TIPO, NUMERO DE DOCUMENTO, NOMBRE, SERVICIO
    RIPS - JSON          -> TIPO, NUMERO DE DOCUMENTO, Nº AUTORIZACION
    SOPORTES AUTORIZACION-> Nº AUTORIZACION, TIPO, NUMERO DE DOCUMENTO
    OBSERVACION          -> hallazgo de la auditoría (diferencias)

El hallazgo típico: en recién nacidos el JSON trae un documento provisional
(RC largo) distinto al de la factura y los soportes -> se marca la diferencia.

De dónde saca los archivos (busca por número de factura, una sola pasada):
    - JSON de RIPS: en la base de facturas (por defecto la ruta de red del
      HUS) como Rips_<FAC>.json dentro de la carpeta de la factura.
    - Soportes OPF/PDE: en la base de soportes (por defecto Y:) como
      OPF_*_<FAC>.pdf y PDE_*_<FAC>.pdf.

USO:
    py tools\\auditar_devoluciones_eps.py NUEVA_EPS_DEV.xlsx
    py tools\\auditar_devoluciones_eps.py DEV.xlsx --facturas-base "\\\\172.16.32.83\\factura_electronica_net22" --soportes-base "Y:\\" --salida DEV_AUDITADO.xlsx

FORMATO 2026 (06-10-2026). Si el Excel trae los bloques SOPORTES FEV (FACTURA),
SOPORTES PDE (AUTORIZACION), RIPS - JSON y la columna AFILIACION POR SAT, las
columnas se ubican por sus títulos y todo se lee de la carpeta de radicación
(FEV_*.pdf, PDE_*.pdf y Rips_*.json del mismo envío). Ver procesar_2026().

    py tools\\auditar_devoluciones_eps.py NUEVA_EPS_DEV.xlsx --soportes-base "\\\\Prime\\radicacion_2026" --limite 10

Requiere openpyxl y pymupdf (fitz). El repo ya los fija.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

# Tipos de documento del sector salud (para reconocer "RC 12345"). Se dejan
# fuera 'DE' (choca con la preposicion) y 'SI' (choca con el "si"): darian
# falsos positivos en texto OCR en mayusculas.
TIPOS_DOC = ("RC", "TI", "CC", "CE", "PA", "MS", "AS", "PE", "CN", "NV", "SC", "PT", "CD")
# Números institucionales que NO son el documento del paciente: el NIT y el
# código del HUS, y el NIT de NUEVA EPS, que la factura (FEV) trae como cliente.
_INSTITUCIONALES = {
    "900006037",
    "9000060374",
    "680010079201",
    "6800100792",
    "900156264",
    "9001562642",
}

_RE_DOC_TIPADO = re.compile(r"\b(" + "|".join(TIPOS_DOC) + r")\b[\s:\-.]{0,3}(\d{5,20})")
_RE_NUM = re.compile(r"\d{5,20}")
# etiquetas cerca de las que un número NO es el documento del paciente
_RE_NO_DOC = re.compile(
    r"(?:TELEFONO|CELULAR|\bTEL\b|\bCEL\b|FAX|VALOR|VIGENCIA|FECHA|RADICAD|NIT)", re.I
)
# contexto que sube/baja la probabilidad de ser el documento del PACIENTE
_CTX_MAS = re.compile(r"(?:PACIENTE|AFILIADO|USUARIO|NI[NÑ]O|BENEFICIARIO|IDENTIFICAC)", re.I)
_CTX_MENOS = re.compile(
    r"(?:MEDIC|PROFESIONAL|TRATANTE|ORDENA|SOLICITAD|PRESTADOR|AUTORIZAD|LIQUIDAD|REVISOR)", re.I
)


def normalizar_factura(valor: str) -> str:
    digitos = re.sub(r"\D", "", str(valor or ""))
    return digitos.lstrip("0") or digitos


def _patron_factura(norm: str) -> re.Pattern:
    """Reconoce la factura como token 'HUS<num>' (con ceros opcionales),
    sin confundir HUS532392 con HUS5323921 ni concatenar el NIT."""
    return re.compile(rf"HUS0*{re.escape(norm)}(?![0-9])", re.I)


_OCR_LANG = None  # se resuelve la primera vez ("spa+eng", "spa", "eng" o "")


def _configurar_tesseract() -> None:
    """Si tesseract no está en el PATH, lo busca en las rutas típicas de
    Windows (instalador UB-Mannheim) y se lo indica a pytesseract."""
    try:
        import shutil

        import pytesseract
    except Exception:
        return
    if shutil.which("tesseract"):
        return
    candidatas = [
        os.path.expandvars(r"%ProgramFiles%\Tesseract-OCR\tesseract.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Tesseract-OCR\tesseract.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"),
    ]
    for c in candidatas:
        if os.path.isfile(c):
            pytesseract.pytesseract.tesseract_cmd = c
            return


def _lang_ocr() -> str:
    """Idiomas disponibles para OCR (español si está, si no inglés)."""
    global _OCR_LANG
    if _OCR_LANG is not None:
        return _OCR_LANG
    _configurar_tesseract()
    try:
        import pytesseract

        disp = set(pytesseract.get_languages(config=""))
        if "spa" in disp and "eng" in disp:
            _OCR_LANG = "spa+eng"
        elif "spa" in disp:
            _OCR_LANG = "spa"
        elif "eng" in disp:
            _OCR_LANG = "eng"
        else:
            _OCR_LANG = ""
    except Exception:
        _OCR_LANG = ""
    return _OCR_LANG


# Tope del tamaño de la imagen que se le pasa al OCR, en píxeles por lado. Hay
# escaneos que declaran la hoja varias veces más grande de lo que es: a 200 dpi,
# una sola de esas hojas gastaba 1,2 GB (medido el 06-10-2026: unos 500 MB en
# Python y 720 MB en Tesseract), y ese día, con cuatro lecturas a la vez, el PC
# del HUS se quedó sin memoria («MemoryError»). Una hoja carta a 200 dpi mide
# 2.200 px y no cambia; la gigante, con el tope, gasta lo mismo que una carta.
_MAX_LADO_OCR = 2500
# La segunda lectura, más fina (300 dpi), de los PDE donde no salió la
# autorización (`--ocr-fino`): una hoja carta mide 3.300 px y cabe.
_MAX_LADO_OCR_FINO = 3600


def _ocr_pagina(pg, dpi: int = 200, config: str = "") -> str | None:
    """OCR de una página (imagen). '' si no hay Tesseract/Pillow o la hoja no
    trae letras; None si el OCR falló (falta de memoria, Tesseract caído).

    `config`: opciones de Tesseract. El cruce de autorizaciones relee con
    «--psm 6» (la hoja como un solo bloque), que deja cada renglón de una tabla
    en un solo renglón de texto."""
    lang = _lang_ocr()
    if not lang:
        return ""
    try:
        import fitz
        import pytesseract
        from PIL import Image
    except Exception:
        return ""
    try:
        lado = max(pg.rect.width, pg.rect.height) or 1
        tope = _MAX_LADO_OCR if dpi <= 200 else _MAX_LADO_OCR_FINO
        zoom = min(dpi / 72, tope / lado)
        # En gris y sin pasar por PNG: un tercio de la memoria y el mismo texto.
        pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY, alpha=False)
        img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        opciones = {"config": config} if config else {}  # sin modo, la llamada de siempre
        return pytesseract.image_to_string(img, lang=lang, **opciones)
    except Exception:
        return None


def _texto_pdf(
    ruta: Path,
    ocr: bool = True,
    max_ocr_pag: int = 20,
    fallas: list[str] | None = None,
    dpi: int = 200,
    separador: str = "\n",
    config: str = "",
) -> str:
    """Texto del PDF. Si una página no trae capa de texto pero sí imágenes,
    se lee con OCR (hasta max_ocr_pag páginas, que es lo lento).

    Lo que no se pudo leer (el PDF no abre, el OCR de una hoja falló) se anota
    en `fallas`, para no guardar esa lectura como si el PDF no dijera nada.

    `separador` va entre una hoja y la siguiente. El cruce de autorizaciones
    (`cruzar_autorizaciones_eps.py`) usa «\f» para saber qué autoriza cada hoja.
    `config` va a Tesseract (ver `_ocr_pagina`)."""
    try:
        import fitz
    except ImportError:
        return ""
    fallas = fallas if fallas is not None else []
    try:
        doc = fitz.open(str(ruta))
    except Exception:
        fallas.append(f"{ruta.name}: no se pudo abrir")
        return ""
    partes = []
    ocr_hechas = 0
    try:
        for n, pg in enumerate(doc, 1):
            try:
                t = pg.get_text()
            except Exception:
                t = ""
                fallas.append(f"{ruta.name}: hoja {n} sin leer")
            if ocr and len(t.strip()) < 20 and ocr_hechas < max_ocr_pag:
                try:
                    tiene_img = bool(pg.get_images())
                except Exception:
                    tiene_img = False
                if tiene_img:
                    t_ocr = _ocr_pagina(pg, dpi, config)
                    if t_ocr is None:
                        fallas.append(f"{ruta.name}: falló el OCR de la hoja {n}")
                    elif t_ocr.strip():
                        t = t_ocr
                        ocr_hechas += 1
            partes.append(t)
    finally:
        doc.close()
    return separador.join(partes)


# --------------------------------------------------------------------------
#  RIPS - JSON
# --------------------------------------------------------------------------

_SERVICIOS_JSON = (
    "consultas",
    "procedimientos",
    "medicamentos",
    "urgencias",
    "hospitalizacion",
    "recienNacidos",
    "otrosServicios",
)


def _autoriz_json_bruto(s: dict) -> str:
    """Nº de autorización del servicio TAL CUAL viene en el JSON: si el campo
    existe y es null, se reporta 'null'; si no existe, ''."""
    if "numAutorizacion" not in s:
        return ""
    valor = s.get("numAutorizacion")
    if valor is None:
        return "null"
    return str(valor).strip()


def _cantidad_json(s: dict) -> float | None:
    """La cantidad del servicio en el JSON (otros servicios y medicamentos la
    traen; consultas y procedimientos no: cada renglón es uno). None si no hay.

    En el JSON de la Res. 2275 la cantidad es un número, no un texto con
    separadores: no hace falta un lector de pesos. Un texto que no sea un número
    limpio queda en None (cantidad desconocida) en vez de adivinarlo."""
    for campo in ("cantidadOS", "cantidadMedicamento"):
        valor = s.get(campo)
        if valor is None or isinstance(valor, bool) or valor == "":
            continue
        if isinstance(valor, (int, float)):
            return float(valor)
        try:
            return float(str(valor).strip())
        except ValueError:
            continue  # adorno: se prueba el campo siguiente
    return None


def leer_rips(ruta: Path) -> dict:
    """Devuelve {factura, usuarios:[{tipo,doc,servicios:[...]}], error}."""
    datos = {"factura": "", "usuarios": [], "error": ""}
    try:
        crudo = ruta.read_bytes()
    except OSError as exc:
        datos["error"] = f"no se pudo leer el JSON ({type(exc).__name__})"
        return datos
    texto = None
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texto = crudo.decode(cod)
            break
        except UnicodeDecodeError:
            continue  # adorno: se prueba la codificación siguiente; si ninguna sirve, abajo se dice «codificacion no reconocida»
    if texto is None:
        datos["error"] = "JSON con codificacion no reconocida"
        return datos
    try:
        raw = json.loads(texto)
    except Exception as exc:
        datos["error"] = f"JSON ilegible ({type(exc).__name__})"
        return datos
    try:
        if not isinstance(raw, dict):
            datos["error"] = "JSON con estructura inesperada (no es un objeto)"
            return datos
        datos["factura"] = str(raw.get("numFactura") or "")
        for u in raw.get("usuarios") or []:
            if not isinstance(u, dict):
                continue
            usuario = {
                "tipo": str(u.get("tipoDocumentoIdentificacion") or "").strip().upper(),
                "doc": str(u.get("numDocumentoIdentificacion") or "").strip(),
                "servicios": [],
            }
            servicios = u.get("servicios") or {}
            if isinstance(servicios, dict):
                for clave in _SERVICIOS_JSON:
                    for s in servicios.get(clave) or []:
                        if not isinstance(s, dict):
                            continue
                        usuario["servicios"].append(
                            {
                                "grupo": clave,
                                # si el JSON trae numAutorizacion en null, se
                                # reporta tal cual ("null"), no como vacío.
                                "autoriz": _autoriz_json_bruto(s),
                                "cod": str(
                                    s.get("codProcedimiento")
                                    or s.get("codConsulta")
                                    or s.get("codTecnologiaSalud")
                                    or ""
                                ).strip(),
                                "codServicio": str(s.get("codServicio") or "").strip(),
                                "valor": s.get("vrServicio") or s.get("vrServicios") or "",
                                "dx": str(s.get("codDiagnosticoPrincipal") or "").strip(),
                                # para el cruce de autorizaciones por servicio
                                "cantidad": _cantidad_json(s),
                                "nombre": str(s.get("nomTecnologiaSalud") or "").strip(),
                                "fecha": str(
                                    s.get("fechaInicioAtencion")
                                    or s.get("fechaDispensAdmon")
                                    or s.get("fechaSuministroTecnologia")
                                    or ""
                                ).strip(),
                                "fecha_egreso": str(s.get("fechaEgreso") or "").strip(),
                            }
                        )
            datos["usuarios"].append(usuario)
    except Exception as exc:
        datos["error"] = f"JSON con estructura inesperada ({type(exc).__name__})"
    return datos


def autorizaciones_del_json(rips: dict) -> list[str]:
    """Todas las autorizaciones del JSON tal cual (incluye 'null'), sin repetir
    y en orden. Se usa para la columna del Excel."""
    vistas, out = set(), []
    for u in rips["usuarios"]:
        for s in u["servicios"]:
            a = s["autoriz"]
            if a and a not in vistas:
                vistas.add(a)
                out.append(a)
    return out


# --------------------------------------------------------------------------
#  Soportes de autorización (PDF)
# --------------------------------------------------------------------------


# "N° Autorizacion: (POS) 5251-313608762" / "P071-314624922" / bare digits.
# La «ó» puede venir de cualquier forma: el OCR en inglés la lee «é» o «6»
# («N° Autorizacién: (POS) 0746-…», corrida real del 06-10-2026), y con
# «Autorizaci[oó]n» ese PDE salía sin autorización.
_RE_AUT = re.compile(
    r"(?:N[°ºo]?\s*)?Autorizaci\S?n\b[^0-9A-Za-z]{0,8}(?:\(?POS\)?\s*)?"
    r"([0-9A-Za-z]{2,8}-\d{5,12}|\d{6,15})",
    re.I,
)


def _ultimos9(token: str) -> str:
    """Solo los últimos 9 dígitos del número de autorización (5251-313608762
    -> 313608762). Si trae menos de 9 dígitos, los que haya; '' si ninguno."""
    d = re.sub(r"\D", "", str(token or ""))
    return d[-9:] if len(d) >= 9 else d


# La otra forma del PDE de NUEVA EPS: «No. Autorización: (POS - 11587) P016 -
# 317692754». En la corrida real del 06-10-2026, 602 PDE salían sin
# autorización por esto. Se ancla en el «(POS» y no en la palabra, que el OCR a
# veces cambia o borra («Autonzación», «NO REPORTADO & (POS - 10693) P016 - …»),
# y se toma el primer número de 8 a 12 cifras que le sigue en ese renglón. Si el
# OCR también deformó el «(POS» («¿POS - 11587)», «(PDS - 8354)», «(P05 •• 8612)»,
# «IPOS - 8973)»), se reconoce por lo que lo sigue: un número corto y el «)».
_RE_POS = re.compile(
    r"(?:\(\s*P[O0]S\b|[(\[{¿I1|]\s*P[O0DC][S5]\s*[^\w\n]{0,4}\s*\d{3,6}\s*[)\]}1I|])"
    r"([^\n]{0,40})",
    re.I,
)
_RE_NUM_AUT = re.compile(r"(?<!\d)\d{8,12}(?!\d)")
# El OCR a veces parte el número con espacios: «(POS) 52 51-321 3461 68».
_RE_CIFRAS_PARTIDAS = re.compile(r"(?<!\d)\d{1,4}(?: \d{1,4}){1,4}(?!\d)")


def _pegar_cifras(m: re.Match) -> str:
    grupos = m.group(0).split(" ")
    if [len(g) for g in grupos] == [2, 2, 4]:  # una fecha («12 06 2026»), no un número
        return m.group(0)
    return "".join(grupos)


def autorizaciones_en(texto: str) -> list[tuple[int, str]]:
    """Cada vez que el soporte nombra una autorización: (dónde, sus últimos 9
    dígitos), en orden y con las repetidas. El cruce de autorizaciones lo usa
    para saber a qué número pertenece cada renglón de la tabla."""
    hallazgos = [(m.start(), m.group(1)) for m in _RE_AUT.finditer(texto)]
    for m in _RE_POS.finditer(texto):
        numero = _RE_NUM_AUT.search(_RE_CIFRAS_PARTIDAS.sub(_pegar_cifras, m.group(1)))
        if numero:
            hallazgos.append((m.start(), numero.group(0)))
    out = []
    for pos, token in sorted(hallazgos):
        v = _ultimos9(token)
        if v and v not in _INSTITUCIONALES:
            out.append((pos, v))
    return out


def extraer_autorizaciones(texto: str) -> list[str]:
    """TODAS las autorizaciones del soporte, cada una reducida a sus últimos 9
    dígitos, sin repetir y en orden de aparición."""
    vistas, out = set(), []
    for _pos, v in autorizaciones_en(texto):
        if v not in vistas:
            vistas.add(v)
            out.append(v)
    return out


def extraer_documento(texto: str) -> tuple[str, str]:
    """(tipo, numero) del PACIENTE en el soporte. Puntúa por contexto para no
    tomar el documento del médico, teléfonos, valores ni fechas."""
    candidatos = []
    for m in _RE_DOC_TIPADO.finditer(texto):
        tipo, num = m.group(1).upper(), m.group(2)
        if num in _INSTITUCIONALES:
            continue
        # el tipo (RC/CC/...) ya distingue un documento de un telefono/valor;
        # se puntua por lo que PRECEDE al documento (ahi va la etiqueta).
        ventana_prev = texto[max(0, m.start() - 25) : m.start()]
        score = 0
        if _CTX_MAS.search(ventana_prev):
            score += 2
        if _CTX_MENOS.search(ventana_prev):
            score -= 2
        candidatos.append((score, tipo, num))
    if candidatos:
        # el documento del paciente: mejor contexto; a igualdad, el mas repetido
        frec = Counter((t, n) for _, t, n in candidatos)
        mejor = max(candidatos, key=lambda c: (c[0], frec[(c[1], c[2])]))
        return mejor[1], mejor[2]
    # sin tipo explícito: tras "IDENTIFICACION"/"Historia clinica", evitando telefonos
    for m in re.finditer(
        r"(?:IDENTIFICACION|Historia\s+clinica)\b([\s\S]{0,40}?)(\d{5,20})", texto, re.I
    ):
        entre = m.group(1)
        if _RE_NO_DOC.search(entre):
            continue
        if m.group(2) not in _INSTITUCIONALES:
            return "", m.group(2)
    return "", ""


_STOP_NOMBRE = re.compile(
    r"\b(?:NUMERO|IDENTIFIC|CODIGO|EPS|EDAD|FECHA|DIRECCION|TIPO|HISTORIA|LIQUIDADOR|"
    r"REVISOR|AUXILIAR|INSTITUCION|INGRESO|NIT|NOMBRE|No|VALOR|AFILIADO|OrIGEN|DX)\b",
    re.I,
)


def _limpiar_nombre(bruto: str) -> str:
    nombre = re.sub(r"\s+", " ", bruto).strip()
    nombre = _STOP_NOMBRE.split(nombre)[0]
    tokens = [t for t in re.split(r"[\s/]+", nombre) if t]
    while tokens and len(re.sub(r"[^A-Za-zÁÉÍÓÚÑ]", "", tokens[-1])) <= 2:
        tokens.pop()
    limpio = " ".join(tokens).strip(" .,-/")
    return limpio if len(limpio.split()) >= 2 else ""


def extraer_nombre(texto: str) -> str:
    """Nombre del paciente en el soporte (varios formatos, sin cruzar líneas)."""
    patrones = (
        r"Nombre\s+del\s+usuario[:\s]+([^\n]{6,60})",
        r"Identificaci[oó]n\s+del\s+Ni[nñ]o[:\s]+([^\n]{6,60})",
        r"NOMBRES\s*\n\s*([^\n]{4,40})\s*\n\s*APELLIDOS\s*\n\s*([^\n]{4,40})",
        r"([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ]{6,55})[^\n]{0,4}\n\s*NUMERO DE IDENTIFICACION",
    )
    for pat in patrones:
        m = re.search(pat, texto)
        if not m:
            continue
        bruto = " ".join(g for g in m.groups() if g) if m.re.groups > 1 else m.group(1)
        nombre = _limpiar_nombre(bruto)
        if nombre:
            return nombre
    return ""


def extraer_servicio(texto: str) -> str:
    """Descripción del servicio/programa autorizado."""
    for pat in (
        r"PAQUETE\s+MENSUAL[^\n]{0,60}",
        r"PROGRAMA\s+MADRE\s+CANGURO[^\n]{0,30}",
        r"Descripci[oó]n\s+Servicio\s*\n(?:[^\n]*\n){0,2}?\s*([A-ZÁÉÍÓÚÑ][^\n]{6,60})",
    ):
        m = re.search(pat, texto, re.I)
        if m:
            frag = m.group(1) if m.groups() else m.group(0)
            frag = re.sub(r"\s+", " ", frag).strip(" .:-")
            frag = re.sub(r"[^A-Za-zÁÉÍÓÚÑñáéíóú0-9 ]+.*$", "", frag).strip()
            if len(frag) >= 4:
                return frag.upper()
    return ""


# --- Validación en SAT (Mi Seguridad Social) del PDE ---
_RE_SAT = re.compile(
    r"(miseguridadsocial|mi\s+seguridad\s+social|guardarnovedad|"
    r"afiliaci[oó]n\s+al\s+r[eé]gimen|sistema\s+de\s+afiliaci[oó]n\s+transaccional)",
    re.I,
)
_RE_SAT_EXITO = re.compile(
    r"(proceso\s+exitoso|de\s+manera\s+exitosa|reportad[oa]\s+de\s+manera\s+exitosa)", re.I
)
_RE_SAT_NUM = re.compile(
    r"bajo\s+el\s+n[uú]mero\s*[:\-]?\s*([0-9A-Za-z][0-9A-Za-z\- ]{8,45})", re.I
)
_RE_SAT_NUM2 = re.compile(r"\b(\d{3}[A-Z]{2}\d{10,})\b")


def validacion_sat(texto: str) -> dict:
    """Detecta si el soporte trae una autorización/afiliación tramitada en SAT
    (Mi Seguridad Social) y si el proceso quedó EXITOSO, con su número."""
    res = {"es_sat": False, "exitoso": False, "numero": ""}
    if not _RE_SAT.search(texto):
        return res
    res["es_sat"] = True
    res["exitoso"] = bool(_RE_SAT_EXITO.search(texto))
    m = _RE_SAT_NUM.search(texto)
    if m:
        res["numero"] = re.sub(r"\s+", "", m.group(1)).strip()
    else:
        m2 = _RE_SAT_NUM2.search(texto)
        if m2:
            res["numero"] = m2.group(1)
    return res


def texto_validacion_sat(sat: dict) -> str:
    """Frase para la columna VALIDACION SAT."""
    if not sat.get("es_sat"):
        return ""
    if sat.get("exitoso"):
        base = "SAT: PROCESO EXITOSO"
        return f"{base} - N° {sat['numero']}" if sat.get("numero") else base
    return "SAT: NO se evidencia 'Proceso exitoso' (revisar)"


def _pde_primero(pdfs: list[Path]) -> list[Path]:
    # el PDE es el soporte de autorizacion que SIEMPRE se revisa: se lee primero
    return sorted(pdfs, key=lambda p: 0 if p.name.upper().startswith("PDE") else 1)


def _texto_soportes(pdfs: list[Path], fallas: list[str] | None = None, fino: bool = False) -> str:
    """Texto de los soportes (OPF/PDE), uno tras otro (lo lento: va con OCR).
    `fino`: las primeras 4 hojas a 300 dpi, para el número que no salió."""
    opciones = {"dpi": 300, "max_ocr_pag": 4} if fino else {}
    textos = (_texto_pdf(p, fallas=fallas, **opciones) for p in _pde_primero(pdfs))
    return "\n".join(t for t in textos if t.strip())


def leer_soportes(pdfs: list[Path]) -> dict:
    """Combina el texto de los soportes (OPF/PDE) y extrae los campos clave.
    'autorizaciones' trae TODAS (últimos 9 dígitos); 'autoriz' es su unión."""
    return datos_soportes(_texto_soportes(pdfs), pdfs)


def datos_soportes(texto: str, pdfs: list[Path]) -> dict:
    """Los campos clave de los soportes, sacados de su texto ya leído."""
    res = {
        "autorizaciones": [],
        "autoriz": "",
        "tipo": "",
        "doc": "",
        "nombre": "",
        "servicio": "",
        "archivos": [p.name for p in _pde_primero(pdfs)],
        "sin_texto": False,
        "sat": {"es_sat": False, "exitoso": False, "numero": ""},
    }
    if not texto.strip():
        res["sin_texto"] = bool(pdfs)  # había PDF pero sin texto (¿escaneado?)
        return res
    res["autorizaciones"] = extraer_autorizaciones(texto)
    res["autoriz"] = ", ".join(res["autorizaciones"])
    res["tipo"], res["doc"] = extraer_documento(texto)
    res["nombre"] = extraer_nombre(texto)
    res["servicio"] = extraer_servicio(texto)
    res["sat"] = validacion_sat(texto)
    return res


# --------------------------------------------------------------------------
#  Índice de archivos (una sola pasada por cada base, tolerante a fallos)
# --------------------------------------------------------------------------


_RE_HUS_DIR = re.compile(r"^HUS\d+$", re.I)


def _es_dir(p: Path) -> bool:
    try:
        return p.is_dir()
    except OSError:
        return False


def _slot_vacio() -> dict:
    # "fev" y "jsons" los usa el formato 2026 (bloques FEV / PDE / RIPS - JSON);
    # el formato viejo sigue leyendo "json", "opf", "pde" y "otros" como antes.
    return {"json": None, "fv": None, "opf": [], "pde": [], "otros": [], "fev": [], "jsons": []}


_EXT_RIPS = (".json", ".txt")


def _clasificar_archivo(slot: dict, p: Path) -> None:
    ext = p.suffix.lower()
    up = p.name.upper()
    if ext in _EXT_RIPS and "RIPS" in up:
        # El RIPS en .txt (con el JSON adentro) también vale (NE-18, 16-12-2026: así
        # venía la muestra ENV-241772). Si la carpeta trae los dos, manda el .json.
        if ext == ".json" and slot["json"] is not None and slot["json"].suffix.lower() != ".json":
            slot["json"] = p
        else:
            slot["json"] = slot["json"] or p
        slot["jsons"].append(p)
    elif ext == ".pdf" and up.startswith(("FEV", "FVS")):
        # La factura electrónica: el formato 2026 la lee aparte (bloque FEV).
        # Sigue también en "otros" para que el formato viejo lea lo mismo que
        # leía antes (allí la factura iba junto con los demás PDF).
        slot["fev"].append(p)
        slot["otros"].append(p)
    elif ext == ".pdf" and up.startswith("OPF"):
        slot["opf"].append(p)
    elif ext == ".pdf" and up.startswith("PDE"):
        slot["pde"].append(p)
    elif ext == ".pdf" and up.startswith("FV"):
        slot["fv"] = slot["fv"] or p
    elif ext == ".pdf":
        slot["otros"].append(p)


def _recolectar_carpeta(carpeta: Path, patron: re.Pattern, slot: dict) -> None:
    """Mete en `slot` los archivos de `carpeta` (y su subcarpeta RIPS) que
    correspondan a la factura (por el token del nombre; los que no traen HUS
    en el nombre, como fv, se aceptan por estar en la carpeta de la factura)."""
    for sub in (carpeta, carpeta / "RIPS", carpeta / "SOPORTES"):
        if not _es_dir(sub):
            continue
        try:
            entradas = list(os.scandir(sub))
        except OSError as err:
            # Se dice (28-11-2026): si no, la factura salía sin RIPS ni soportes con la carpeta ahí.
            print(f"  [!] No pude leer {sub}: {err}", flush=True)
            continue
        for e in entradas:
            try:
                if not e.is_file():
                    continue
            except OSError:
                continue  # adorno: una entrada que no se deja mirar se salta
            nombre = e.name
            ext = os.path.splitext(nombre)[1].lower()
            if ext not in (*_EXT_RIPS, ".pdf"):
                continue
            if patron.search(nombre) or "HUS" not in nombre.upper():
                _clasificar_archivo(slot, Path(e.path))


def indexar_directo(base: Path, facturas: list[tuple[str, str, str]]) -> dict[str, dict]:
    """Va DIRECTO a la carpeta de cada factura (sin recorrer todo el árbol).
    facturas: [(fac_original, norm, mes_yyyymm)]. Estructura esperada:
        <base>\\<AAAAMM>\\FACTURAS_SALUD\\<HUS...>\\(RIPS\\)
    Devuelve el índice y el conjunto de facturas que NO encontró así."""
    indice = {norm: _slot_vacio() for _, norm, _ in facturas}
    faltan = set()
    for fac, norm, mes in facturas:
        patron = _patron_factura(norm)
        # meses probables: el de la factura y el anterior/siguiente (por si se
        # radicó en un mes distinto al de la fecha de la factura).
        meses = [m for m in (mes, _mes_adyacente(mes, 1), _mes_adyacente(mes, -1)) if m]
        candidatas = []
        for mm in meses:
            for nombre_fac in (fac, f"HUS{norm}", f"HUS{norm.zfill(6)}"):
                candidatas.append(base / mm / "FACTURAS_SALUD" / nombre_fac)
        hallo = False
        for c in candidatas:
            if _es_dir(c):
                _recolectar_carpeta(c, patron, indice[norm])
                hallo = True
        if not (hallo and indice[norm]["json"]):
            faltan.add(norm)
    return indice, faltan


def indexar_arbol(base: Path, facturas_norm: set[str], etiqueta: str = "") -> dict[str, dict]:
    """Recorre `base` UNA vez. Para no tardar horas sobre una unidad de red se
    salta descender a las carpetas de facturas que NO son objetivo (las más
    numerosas), pero NADA más: así siempre encuentra los soportes, sin importar
    bajo qué envío/mes/gestor estén archivados. Muestra progreso."""
    indice = {n: _slot_vacio() for n in facturas_norm}
    objetivo = set(facturas_norm)
    if not _es_dir(base):
        return indice
    vistos = 0
    for root, dirs, files in os.walk(str(base), onerror=lambda _e: None):
        vistos += 1
        if vistos % 400 == 0:
            print(
                f"    ... {vistos} carpetas revisadas{(' en ' + etiqueta) if etiqueta else ''}",
                flush=True,
            )
        # ---- poda SEGURA: solo se salta descender a la carpeta de UNA factura
        #      que NO es objetivo (las mas numerosas). NO se poda por envio ni
        #      por mes: el envio de la devolucion no siempre coincide con el de
        #      la carpeta de soportes, y podar por eso hacia perder todo. ----
        dirs[:] = [d for d in dirs if not (_RE_HUS_DIR.match(d) and not _facturas_en(d, objetivo))]
        # ---- clasificar archivos de esta carpeta ----
        for fn in files:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in (*_EXT_RIPS, ".pdf"):
                continue
            hallada = next(iter(_facturas_en(fn, objetivo)), None)
            if hallada is None and "HUS" not in fn.upper():
                # sin factura en el nombre (p. ej. «fv.pdf»): la de su carpeta
                en_ruta = _facturas_en(root, objetivo)
                hallada = en_ruta[-1] if en_ruta else None
            if hallada is None:
                continue
            _clasificar_archivo(indice[hallada], Path(root) / fn)
    return indice


_RE_HUS_TOKEN = re.compile(r"HUS(\d+)", re.I)


def _facturas_en(texto: str, objetivo: set[str]) -> list[str]:
    """Las facturas de `objetivo` que aparecen en `texto` como HUS<número>.

    Mismo criterio que `_patron_factura` (HUS532392 no es HUS5323921), pero se
    lee el número una sola vez y se busca en el conjunto: con 1.569 facturas,
    probar los 1.569 patrones contra cada archivo del servidor tardaba horas.
    """
    out: list[str] = []
    for m in _RE_HUS_TOKEN.finditer(texto):
        n = m.group(1).lstrip("0") or m.group(1)
        if n in objetivo and n not in out:
            out.append(n)
    return out


def diagnostico_soportes(base: Path) -> None:
    """Cuando no se halla ningun soporte, dice qué se ve realmente bajo `base`
    (para saber si la ruta es la correcta y cómo se llaman los archivos)."""
    print("  [DIAGNOSTICO] Revisando qué hay en la carpeta de soportes...", flush=True)
    if not base or not _es_dir(base):
        print(f"  [DIAGNOSTICO] La ruta NO existe o no es accesible: {base}")
        print("               Verifica que la unidad (p. ej. Y:) este conectada.")
        return
    carpetas = pdfs = 0
    ejemplos = []
    for root, _dirs, files in os.walk(str(base), onerror=lambda _e: None):
        carpetas += 1
        for fn in files:
            if fn.lower().endswith(".pdf"):
                pdfs += 1
                if len(ejemplos) < 12:
                    ejemplos.append(str(Path(root) / fn))
        if carpetas >= 40000 or len(ejemplos) >= 12:
            break
    print(f"  [DIAGNOSTICO] Carpetas revisadas: {carpetas}   PDFs vistos: {pdfs}")
    if ejemplos:
        print("  [DIAGNOSTICO] Ejemplos de PDF encontrados (asi se llaman):")
        for e in ejemplos:
            print(f"                {e}")
        print("  [DIAGNOSTICO] Si estos NO son los soportes de estas facturas, la")
        print("               ruta de soportes esta equivocada; usa la carpeta correcta.")
    else:
        print("  [DIAGNOSTICO] No hay NINGUN PDF bajo esa ruta: es la carpeta equivocada.")


def _fundir(dst: dict, extra: dict) -> None:
    """Suma al índice `dst` lo que traiga `extra` (para completar lo que el
    modo directo no encontró usando el recorrido podado)."""
    for norm, slot in extra.items():
        if norm not in dst:
            dst[norm] = _slot_vacio()
        d = dst[norm]
        d["json"] = d["json"] or slot["json"]
        d["fv"] = d["fv"] or slot["fv"]
        for k in ("opf", "pde", "otros", "fev", "jsons"):
            d[k] = d[k] or slot.get(k, [])


# --------------------------------------------------------------------------
#  Comparación y observación
# --------------------------------------------------------------------------


def observacion(rips_doc: str, autoriz_json: list[str], sop: dict) -> str:
    """Compara documento y autorizaciones (por sus últimos 9 dígitos) del JSON
    contra el soporte. Avisa cuando el JSON trae la autorización en null."""
    partes = []
    sop_doc = sop.get("doc", "")
    set_sop = {a for a in sop.get("autorizaciones", []) if a}
    set_json = {_ultimos9(a) for a in autoriz_json if _ultimos9(a)}
    hay_null = any(str(a).strip().lower() == "null" for a in autoriz_json)

    # --- autorización ---
    if not set_json and not set_sop:
        if hay_null:
            partes.append("JSON CON AUTORIZACION EN NULL")
        elif sop.get("sin_texto"):
            partes.append("SOPORTE SIN TEXTO (revisar/OCR)")
        else:
            partes.append("SIN AUTORIZACION EN JSON NI SOPORTE")
    elif not set_sop:
        partes.append(
            "SOPORTE SIN TEXTO (revisar/OCR)"
            if sop.get("sin_texto")
            else "SIN AUTORIZACION EN EL SOPORTE"
        )
    elif not set_json:
        partes.append(
            "JSON CON AUTORIZACION EN NULL" if hay_null else "SIN AUTORIZACION EN EL JSON"
        )
    elif set_json == set_sop or set_json <= set_sop or set_sop <= set_json:
        partes.append("OK")
        if hay_null:
            partes.append("OJO: alguna autorizacion del JSON en NULL")
    else:
        solo_json = sorted(set_json - set_sop)
        solo_sop = sorted(set_sop - set_json)
        det = []
        if solo_json:
            det.append("en JSON no en soporte: " + ", ".join(solo_json[:5]))
        if solo_sop:
            det.append("en soporte no en JSON: " + ", ".join(solo_sop[:5]))
        partes.append("AUTORIZACION DIFERENTE (" + "; ".join(det) + ")")

    # --- documento del paciente: JSON (RIPS) vs soporte (= FACTURA DGH) ---
    if not rips_doc:
        partes.append("SIN USUARIO EN EL JSON")
    elif not sop_doc:
        if not sop.get("sin_texto"):
            partes.append("SIN DOCUMENTO EN EL SOPORTE (no verificado)")
    elif normalizar_factura(rips_doc) != normalizar_factura(sop_doc):
        partes.append("DIFERENCIA DEL NUMERO DE DOCUMENTO DGH VS JSON")

    return " - ".join(partes) if partes else "REVISAR"


# --------------------------------------------------------------------------
#  Excel
# --------------------------------------------------------------------------


def _detectar_cabecera(ws) -> int | None:
    for fila in range(1, 8):
        vals = [
            str(ws.cell(fila, c).value or "").strip().upper() for c in range(1, ws.max_column + 1)
        ]
        if "FACTURA" in vals and "FAC" in vals:
            return fila
    return None


def _mes_yyyymm(valor) -> str:
    """Mes 'AAAAMM' de la FECHA FACTURA (datetime de Excel o texto dd/mm/aaaa)."""
    from datetime import date, datetime

    if isinstance(valor, (datetime, date)):
        return f"{valor.year:04d}{valor.month:02d}"
    s = str(valor or "").strip()
    m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", s)
    if m:
        return f"{int(m.group(3)):04d}{int(m.group(2)):02d}"
    m = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):04d}{int(m.group(2)):02d}"
    return ""


def _mes_adyacente(yyyymm: str, delta: int) -> str:
    if not re.fullmatch(r"\d{6}", yyyymm or ""):
        return ""
    y, mth = int(yyyymm[:4]), int(yyyymm[4:])
    mth += delta
    if mth == 0:
        y, mth = y - 1, 12
    elif mth == 13:
        y, mth = y + 1, 1
    return f"{y:04d}{mth:02d}"


def _es_factura(valor) -> bool:
    """La celda FAC parece una factura (no una fila de TOTAL/subtotal)."""
    s = str(valor or "").strip()
    if not s:
        return False
    if not re.search(r"\d", s):
        return False
    if re.search(r"TOTAL|SUBTOTAL|SUMA|GENERAL", s, re.I):
        return False
    return True


def procesar(
    excel: Path,
    facturas_base: Path,
    soportes_base: Path,
    salida: Path,
    limite: int | None = None,
    trabajadores: int | None = None,
    ocr_fino: bool = False,
) -> int:
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill

    try:
        wb = load_workbook(str(excel))
    except Exception as exc:
        sys.stderr.write(
            f"ERROR: no se pudo abrir el Excel ({type(exc).__name__}). ¿Está abierto?\n"
        )
        return 2
    ws = wb.active
    fila_cab = _detectar_cabecera(ws)
    if fila_cab is None:
        formato = detectar_formato_2026(ws)
        if formato is not None:
            return procesar_2026(
                wb, ws, formato, soportes_base, salida, limite, trabajadores, ocr_fino
            )
        sys.stderr.write(
            "ERROR: no encontre la cabecera en el Excel: ni FACTURA / FAC (formato viejo)\n"
            "       ni los bloques SOPORTES FEV / SOPORTES PDE / RIPS - JSON (formato 2026).\n"
        )
        return 2
    COL = {
        "fac": 2,
        "fecha": 4,
        "dgh_tipo": 7,
        "dgh_doc": 8,
        "dgh_nombre": 9,
        "dgh_serv": 10,
        "js_tipo": 11,
        "js_doc": 12,
        "js_aut": 13,
        "sop_aut": 14,
        "sop_tipo": 15,
        "sop_doc": 16,
        "obs": 17,
        "sat": 18,
        "ruta_json": 19,
        "ruta_sop": 20,
    }
    # encabezados de las columnas nuevas
    ws.cell(fila_cab, COL["sat"]).value = "VALIDACION SAT (PDE)"
    ws.cell(fila_cab, COL["ruta_json"]).value = "RUTA DEL JSON"
    ws.cell(fila_cab, COL["ruta_sop"]).value = "RUTA DE LOS SOPORTES"

    facturas = []
    for fila in range(fila_cab + 1, ws.max_row + 1):
        fac = ws.cell(fila, COL["fac"]).value
        if _es_factura(fac):
            envio = str(ws.cell(fila, 6).value or "").strip()
            mes = _mes_yyyymm(ws.cell(fila, COL["fecha"]).value)
            facturas.append((fila, str(fac).strip(), envio, mes))

    print("=" * 66)
    print("  AUDITAR DEVOLUCIONES EPS — DGH vs RIPS(JSON) vs soportes")
    print("=" * 66)
    print(f"  Excel: {excel.name}   Facturas: {len(facturas)}")
    print(f"  Base facturas/JSON: {facturas_base}")
    print(f"  Base soportes:      {soportes_base}")

    norms = {normalizar_factura(fac) for _, fac, _, _ in facturas}

    # 1) FACTURAS/JSON: ir DIRECTO a la carpeta de cada factura (rapidísimo)
    print("  [1/2] Buscando los JSON de RIPS (directo por carpeta)...", flush=True)
    directo = [(fac, normalizar_factura(fac), mes) for _, fac, _, mes in facturas]
    idx_fact, faltan = indexar_directo(facturas_base, directo)
    if faltan:
        print(f"        {len(faltan)} sin ruta directa: buscando en el arbol...", flush=True)
        extra = indexar_arbol(facturas_base, faltan, etiqueta="facturas")
        _fundir(idx_fact, extra)

    # 2) SOPORTES: recorrido del arbol (salta solo las facturas ajenas). Los
    #    soportes tambien pueden estar en la base de facturas -> se fusiona.
    print("  [2/2] Buscando los soportes OPF/PDE (con progreso)...", flush=True)
    idx_sop = indexar_arbol(soportes_base, norms, etiqueta="soportes")
    _fundir(idx_sop, {n: idx_fact.get(n, _slot_vacio()) for n in norms})

    con_json = sum(1 for n in norms if idx_fact.get(n, {}).get("json"))
    con_sop = sum(
        1
        for n in norms
        if (
            idx_sop.get(n, {}).get("opf")
            or idx_sop.get(n, {}).get("pde")
            or idx_sop.get(n, {}).get("otros")
        )
    )
    print("-" * 66)
    print(f"  JSON de RIPS encontrados:   {con_json} de {len(norms)}")
    print(f"  Soportes OPF/PDE encontrados: {con_sop} de {len(norms)}")
    if con_sop == 0:
        print("  [OJO] No se hallo NINGUN soporte bajo la carpeta indicada.")
        diagnostico_soportes(soportes_base)
    print("-" * 66)

    verde = PatternFill("solid", fgColor="E2EFDA")
    amarillo = PatternFill("solid", fgColor="FFF2CC")
    rojo = PatternFill("solid", fgColor="F8CBAD")

    detalle = [
        [
            "Factura",
            "Usuario #",
            "Grupo servicio",
            "JSON tipo",
            "JSON documento",
            "Nº autorizacion JSON",
            "Cod servicio",
            "Cod procedimiento",
            "Valor",
            "Diagnostico",
        ]
    ]
    con_dif = con_ok = sin_datos = 0

    for fila, fac, _envio, _mes in facturas:
        norm = normalizar_factura(fac)
        arch_f = idx_fact.get(norm, {})  # el JSON viene de la base de facturas
        arch_s = idx_sop.get(norm, {})  # soportes (ya fusionados con facturas)
        pdfs, vistos_pdf = [], set()
        for k in ("opf", "pde", "otros"):  # tambien PDFs con otro nombre
            for p in arch_s.get(k) or []:
                if str(p) not in vistos_pdf:
                    vistos_pdf.add(str(p))
                    pdfs.append(p)

        rips = (
            leer_rips(arch_f["json"])
            if arch_f.get("json")
            else {"factura": "", "usuarios": [], "error": "sin JSON"}
        )
        autoriz_json = autorizaciones_del_json(rips)
        primer = (
            rips["usuarios"][0] if rips["usuarios"] else {"tipo": "", "doc": "", "servicios": []}
        )
        sop = leer_soportes(pdfs)

        ws.cell(fila, COL["dgh_tipo"]).value = sop["tipo"]
        ws.cell(fila, COL["dgh_doc"]).value = sop["doc"]
        ws.cell(fila, COL["dgh_nombre"]).value = sop["nombre"]
        ws.cell(fila, COL["dgh_serv"]).value = sop["servicio"]
        ws.cell(fila, COL["js_tipo"]).value = primer["tipo"]
        ws.cell(fila, COL["js_doc"]).value = primer["doc"]
        ws.cell(fila, COL["js_aut"]).value = ", ".join(autoriz_json)
        ws.cell(fila, COL["sop_aut"]).value = sop["autoriz"]
        ws.cell(fila, COL["sop_tipo"]).value = sop["tipo"]
        ws.cell(fila, COL["sop_doc"]).value = sop["doc"]

        # validacion en SAT (Mi Seguridad Social) del PDE
        ws.cell(fila, COL["sat"]).value = texto_validacion_sat(sop.get("sat") or {})

        # rutas de los archivos (para que sea facil ir a buscarlos)
        ws.cell(fila, COL["ruta_json"]).value = str(arch_f["json"]) if arch_f.get("json") else ""
        ws.cell(fila, COL["ruta_sop"]).value = "\n".join(str(p) for p in pdfs)

        if rips.get("error") and not pdfs:
            obs = "SIN JSON NI SOPORTES (revisar ruta)"
            sin_datos += 1
            pintura = amarillo
        else:
            obs = observacion(primer["doc"], autoriz_json, sop)
            if "DIFERENCIA" in obs or "DIFERENTE" in obs:
                con_dif += 1
                pintura = rojo
            elif obs == "OK":
                con_ok += 1
                pintura = verde
            else:
                sin_datos += 1
                pintura = amarillo
        n_serv = sum(len(u["servicios"]) for u in rips["usuarios"])
        if len(rips["usuarios"]) > 1 or n_serv > 1:
            obs += f"  (+{len(rips['usuarios'])} usuario(s)/{n_serv} servicio(s): ver hoja DETALLE)"
        ws.cell(fila, COL["obs"]).value = obs
        ws.cell(fila, COL["obs"]).fill = pintura

        for iu, u in enumerate(rips["usuarios"], 1):
            if not u["servicios"]:
                detalle.append([fac, iu, "", u["tipo"], u["doc"], "", "", "", "", ""])
            for s in u["servicios"]:
                detalle.append(
                    [
                        fac,
                        iu,
                        s["grupo"],
                        u["tipo"],
                        u["doc"],
                        s["autoriz"],
                        s["codServicio"],
                        s["cod"],
                        s["valor"],
                        s["dx"],
                    ]
                )

        marca = "!" if pintura is rojo else ("·" if pintura is amarillo else "OK")
        print(
            f"  {marca:2s} {fac:16s} JSON doc={primer['doc'] or '-':16s} sop doc={sop['doc'] or '-':12s} aut={', '.join(autoriz_json) or '-'}"
        )

    # estilo de las dos columnas de ruta (encabezado + ancho + ajuste de texto)
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter

    azul = PatternFill("solid", fgColor="1F4E79")
    anchos_nuevos = {COL["sat"]: 34, COL["ruta_json"]: 60, COL["ruta_sop"]: 60}
    for col, ancho in anchos_nuevos.items():
        cab = ws.cell(fila_cab, col)
        cab.font = Font(bold=True, color="FFFFFF")
        cab.fill = azul
        cab.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col)].width = ancho
        for fila in range(fila_cab + 1, ws.max_row + 1):
            ws.cell(fila, col).alignment = Alignment(vertical="top", wrap_text=True)

    if "DETALLE" in wb.sheetnames:
        del wb["DETALLE"]
    ws2 = wb.create_sheet("DETALLE")
    for r in detalle:
        ws2.append(r)
    for c in ws2[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = azul
    ws2.freeze_panes = "A2"

    try:
        wb.save(str(salida))
    except PermissionError:
        sys.stderr.write(
            f"\nERROR: no se pudo guardar {salida.name} (¿lo tienes abierto en Excel?).\n"
            "       Cierralo y vuelve a correr el bot.\n"
        )
        return 2
    except OSError as exc:
        sys.stderr.write(f"\nERROR: no se pudo guardar el Excel ({type(exc).__name__}).\n")
        return 2

    print("-" * 66)
    print(f"  Con diferencia: {con_dif}   OK: {con_ok}   Sin datos/revisar: {sin_datos}")
    print(f"  Informe: {salida}")
    print("=" * 66)
    return 0


# --------------------------------------------------------------------------
#  Formato 2026: bloques SOPORTES FEV / SOPORTES PDE / RIPS - JSON / SAT
# --------------------------------------------------------------------------
#
# 06-10-2026. El Excel de devoluciones de NUEVA EPS cambió de forma. Después
# del bloque FACTURA DGH trae tres bloques con su título combinado en la fila
# de arriba —SOPORTES FEV (FACTURA), SOPORTES PDE (AUTORIZACION) y
# RIPS - JSON— y la columna AFILIACION POR SAT. El formato viejo escribía por
# posición fija: en este Excel habría puesto el RIPS donde va el FEV, y la
# observación y las rutas encima del bloque RIPS y de la columna SAT. Aquí cada
# columna se ubica por su título, nunca por su posición.
#
# Lo pidió Yesid así:
#   - FEV: todos los tipos y números de documento del paciente que traiga la
#     factura, y su nombre completo;
#   - PDE: tipo, número y TODAS las autorizaciones de cada servicio;
#   - RIPS - JSON: lo que se envió en el JSON;
#   - en las autorizaciones tramitadas por SAT, la columna AFILIACION POR SAT;
#   - varios valores en una celda, separados por «||».
# Todo sale de las carpetas de radicación (\\Prime\radicacion_2026): es lo que
# se le envió a la EPS. El bloque FACTURA DGH no se toca.

SEP_2026 = "||"

_MESES_CARPETA = (
    "ENERO",
    "FEBRERO",
    "MARZO",
    "ABRIL",
    "MAYO",
    "JUNIO",
    "JULIO",
    "AGOSTO",
    "SEPTIEMBRE",
    "OCTUBRE",
    "NOVIEMBRE",
    "DICIEMBRE",
)
_RE_ENV = re.compile(r"^ENV[-_ ]?0*(\d+)", re.I)

# Contexto que aleja un documento del PACIENTE en la factura: quien la elaboró,
# el responsable de la cuenta o el acompañante también pueden traer cédula.
_CTX_MENOS_FEV = re.compile(
    r"(?:MEDIC|PROFESIONAL|TRATANTE|ORDENA|SOLICITAD|PRESTADOR|AUTORIZAD|LIQUIDAD|REVISOR|"
    r"ELABOR|FACTURAD|CAJER|RESPONSABLE|ACOMPA|ACUDIENTE|FIRMA)",
    re.I,
)
_RE_NOMBRE_FEV = re.compile(
    r"(?:NOMBRE\s+(?:DEL\s+)?(?:PACIENTE|USUARIO|AFILIADO)|PACIENTE|USUARIO|AFILIADO)"
    r"\s*[:\-]?\s*([A-Za-zÁÉÍÓÚÑáéíóúñ][A-Za-zÁÉÍÓÚÑáéíóúñ ]{5,70})",
    re.I,
)
# Donde termina el nombre en el renglón de la factura: la etiqueta que sigue.
_CORTE_NOMBRE_FEV = re.compile(
    r"\b(?:IDENTIFICACI\w*|DOCUMENTO|TIPO|NUMERO|EDAD|FECHA|HISTORIA|SEXO|GENERO|"
    r"CC|TI|RC|CE|PA|PT|MS|AS|CN)\b",
    re.I,
)
# Lo que nunca es el nombre de un paciente: la EPS, el hospital, una empresa,
# y el pie de la factura del DGH («FIRMA Y HUELLA PACIENTE / AUDITOR»).
_NO_ES_PACIENTE = re.compile(
    r"\b(?:EPS|S\s?A\s?S?|NIT|HOSPITAL|UNIVERSITARIO|SANTANDER|ENTIDAD|ADMINISTRADORA|IPS|"
    r"E\s?S\s?E|REGIMEN|CONTRIBUTIVO|SUBSIDIADO|AUDITOR|LIQUIDACI\w*|FIRMA|HUELLA)\b",
    re.I,
)

# La factura del DGH (reporte «FCRPFacturaEntidad»), como salió en la corrida
# real del 06-10-2026. Con capa de texto, cada dato va en su renglón:
#     Paciente 63000222
#     NOMBRE COMPLETO DEL PACIENTE
#     Tipo Subsidiado
#     Tipo Doc
#     Fecha Nac ...  /  Edad ...  /  Sexo ...
#     CédulaCiudadanía
# Escaneada y leída con OCR, el paciente queda en un solo renglón:
#     Paciente 1098000111 | NOMBRE COMPLETO DEL PACIENTE Tipo Subsidiado
#     Tipo Doc CédulaCiudadania Fecha Nac ...
# Ninguno de los dos trae «CC 123…», que era lo único que buscaba el lector
# anterior: por eso el bloque FEV salía vacío en las 1.569 facturas.
_RE_PACIENTE_FEV = re.compile(r"\bPaciente\s*[:;.]?\s*(\d{5,20})\b(?![.,]\d)", re.I)
# Los datos del paciente terminan donde empieza la tabla de servicios.
_RE_FIN_PACIENTE_FEV = re.compile(r"\bC\S?DIGO\s+NOMBRE\b", re.I)
# Lo que el OCR deja entre el número y el nombre: «|», a veces leído «l» o «1».
_RE_SEPARADOR_FEV = re.compile(r"^\s*(?:[|¦!:;\-]+|[lI1](?=\s))\s*")
# El tipo de documento, escrito por el DGH en palabras. Se busca sin tildes y
# en mayúscula. Visto en las 1.569 facturas de la corrida real (06-10-2026):
# «CédulaCiudadanía», «Cédula_Ciudadanía», «Tarjeta_de_Identidad»,
# «Certificado_Nacido_vivo», «Permiso_proteccion_temporal», y lo que hace el
# OCR en inglés: «Tarjetaldentidad» (la I leída l), «CéqulaCiudadania» (la d
# leída q), «Saivoconducto». Una que no esté aquí queda con «?» y se avisa.
_SEP_TIPO = r"[\s_]*"
_TIPOS_DOC_FEV = tuple(
    (codigo, re.compile(patron.replace("~", _SEP_TIPO)))
    for codigo, patron in (
        ("CC", r"C\S{0,3}ULA~(?:DE~)?CIUDADAN"),
        ("CE", r"C\S{0,3}ULA~(?:DE~)?EXTRANJER"),
        ("TI", r"TARJETA~(?:DE~)?[IL1]DENTIDAD"),
        ("RC", r"REGISTRO~(?:DE~)?CIVIL"),
        ("CN", r"NACIDO~VIVO"),
        ("PA", r"PASAPORTE"),
        ("PE", r"PERMISO~ESPECIAL"),
        ("PT", r"PERMISO~(?:POR~|DE~)?PROTECCI"),
        ("SC", r"SA[IL1]VO~CONDUCTO"),
        ("CD", r"CARN\S?~DIPLOM"),
        ("MS", r"MENOR~SIN~[IL1]DENTIFIC"),
        ("AS", r"ADULTO~SIN~[IL1]DENTIFIC"),
        ("DE", r"DOCUMENTO~EXTRANJER"),
    )
)


def _norm_cab(valor) -> str:
    """Encabezado en mayúscula, sin tildes y con un solo espacio."""
    import unicodedata

    t = unicodedata.normalize("NFKD", str(valor or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    return re.sub(r"\s+", " ", t).strip()


def _rango_combinado(ws, fila: int, col: int) -> tuple[int, int]:
    """Columnas que ocupa la celda (fila, col), si está combinada con otras."""
    for rango in ws.merged_cells.ranges:
        if rango.min_row <= fila <= rango.max_row and rango.min_col <= col <= rango.max_col:
            return rango.min_col, rango.max_col
    return col, col


def detectar_formato_2026(ws) -> dict | None:
    """Ubica por sus títulos las columnas del Excel de devoluciones de 2026.

    Devuelve {"fila_cab": n, "col": {...}} o None si el Excel no es de esta
    forma. Claves de "col": factura, envio, fecha_fac, fecha_rad,
    fev_tipo/fev_doc/fev_nombre, pde_tipo/pde_doc/pde_aut,
    js_tipo/js_doc/js_aut y sat.
    """
    ancho = ws.max_column
    for fila in range(2, 9):
        cab = {c: _norm_cab(ws.cell(fila, c).value) for c in range(1, ancho + 1)}
        col_fac = next((c for c, v in cab.items() if v == "FACTURA"), None)
        if col_fac is None:
            continue
        titulos = {c: _norm_cab(ws.cell(fila - 1, c).value) for c in range(1, ancho + 1)}
        bloques: dict[str, tuple[int, int]] = {}
        for c, t in titulos.items():
            clave = (
                "fev"
                if "FEV" in t
                else "pde"
                if "PDE" in t
                else "js"
                if ("RIPS" in t or "JSON" in t)
                else None
            )
            if clave is None or clave in bloques:
                continue
            ini, fin = _rango_combinado(ws, fila - 1, c)
            bloques[clave] = (ini, fin if fin > ini else ini + 2)
        if not bloques:
            continue
        col: dict[str, int] = {"factura": col_fac}
        for c, v in cab.items():
            if v == "ENVIO":
                col.setdefault("envio", c)
            elif v == "FECHA FACTURA":
                col.setdefault("fecha_fac", c)
            elif v == "FECHA RADICACION":
                col.setdefault("fecha_rad", c)
        for clave, (ini, fin) in bloques.items():
            for c in range(ini, fin + 1):
                v = cab.get(c, "")
                if "AUTORIZ" in v:
                    col.setdefault(f"{clave}_aut", c)
                elif "NOMBRE" in v:
                    col.setdefault(f"{clave}_nombre", c)
                elif "DOCUMENTO" in v:
                    col.setdefault(f"{clave}_doc", c)
                elif v.startswith("TIPO"):
                    col.setdefault(f"{clave}_tipo", c)
        for c in range(1, ancho + 1):
            v = cab.get(c) or titulos.get(c) or ""
            if "SAT" in re.findall(r"[A-Z]+", v):
                col.setdefault("sat", c)
        return {"fila_cab": fila, "col": col}
    return None


# --- FEV: el paciente de la factura -------------------------------------


def _pacientes_dgh(texto: str) -> list[tuple[str, str]]:
    """(número, lo que le sigue) por cada «Paciente <número>» de la factura del
    DGH. Lo que le sigue llega hasta la tabla de servicios o hasta el próximo
    «Paciente <número>» (una factura de dos páginas lo repite)."""
    marcas = [m for m in _RE_PACIENTE_FEV.finditer(texto) if m.group(1) not in _INSTITUCIONALES]
    out = []
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        bloque = texto[m.end() : min(fin, m.end() + 600)]
        corte = _RE_FIN_PACIENTE_FEV.search(bloque)
        out.append((m.group(1), bloque[: corte.start()] if corte else bloque))
    return out


def _tipo_doc_dgh(bloque: str) -> str:
    """El tipo de documento (CC, TI, RC…) escrito en palabras en el bloque del
    paciente; '' si no se reconoce. Si hubiera dos, el primero."""
    plano = _norm_cab(bloque)
    hallados = [(m.start(), codigo) for codigo, pat in _TIPOS_DOC_FEV if (m := pat.search(plano))]
    return min(hallados)[1] if hallados else ""


def _nombre_dgh(bloque: str) -> str:
    """El nombre que sigue al número del paciente: en el mismo renglón (OCR) o
    en el siguiente (capa de texto). Nunca más abajo, que ahí ya va «Tipo»."""
    renglones = bloque.split("\n")
    siguiente = next((r for r in renglones[1:] if r.strip()), "")
    for bruto in (renglones[0], siguiente):
        bruto = _CORTE_NOMBRE_FEV.split(_RE_SEPARADOR_FEV.sub("", bruto))[0]
        letras = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", bruto)
        if not letras:
            continue
        # En la factura el nombre va en mayúscula; se tolera algún error del OCR.
        if sum(ch.isupper() for ch in letras) < 0.6 * len(letras):
            return ""
        nombre = _limpiar_nombre(bruto)
        return "" if not nombre or _NO_ES_PACIENTE.search(nombre) else nombre.upper()
    return ""


def extraer_documentos_fev(texto: str) -> list[tuple[str, str]]:
    """TODOS los documentos (tipo, número) del paciente que trae la factura.

    En la factura del DGH, el número que sigue a «Paciente», con el tipo que
    trae escrito en palabras («CédulaCiudadanía» → CC); el tipo queda en ''
    si no se reconoce. En otra forma de factura, los documentos con su tipo
    («CC 123…»): se descartan los que llevan delante una etiqueta de médico,
    prestador, quien elaboró o acompañante, y los números institucionales
    (HUS, NUEVA EPS). Sin repetir y en el orden en que aparecen, primero los
    que tienen delante «PACIENTE», «USUARIO» o «AFILIADO».
    """
    dgh: dict[str, str] = {}
    for num, bloque in _pacientes_dgh(texto):
        tipo = _tipo_doc_dgh(bloque)
        if not dgh.get(num):
            dgh[num] = tipo
    if dgh:
        # sin el tipo en palabras, el que lleve ese mismo número escrito «CC 123…»
        for m in _RE_DOC_TIPADO.finditer(texto):
            if dgh.get(m.group(2)) == "":
                dgh[m.group(2)] = m.group(1).upper()
        return [(tipo, num) for num, tipo in dgh.items()]
    candidatos = []
    for i, m in enumerate(_RE_DOC_TIPADO.finditer(texto)):
        tipo, num = m.group(1).upper(), m.group(2)
        if num in _INSTITUCIONALES:
            continue
        previo = texto[max(0, m.start() - 30) : m.start()]
        if _CTX_MENOS_FEV.search(previo):
            continue
        candidatos.append((0 if _CTX_MAS.search(previo) else 1, i, tipo, num))
    vistos: set[tuple[str, str]] = set()
    out: list[tuple[str, str]] = []
    for _rango, _i, tipo, num in sorted(candidatos):
        if (tipo, num) not in vistos:
            vistos.add((tipo, num))
            out.append((tipo, num))
    if not out:
        tipo, num = extraer_documento(texto)  # el respaldo de siempre (sin tipo)
        if num:
            out.append((tipo, num))
    return out


def extraer_nombre_fev(texto: str) -> str:
    """Nombre completo del paciente en la factura (nunca la EPS ni el hospital)."""
    for _num, bloque in _pacientes_dgh(texto):
        nombre = _nombre_dgh(bloque)
        if nombre:
            return nombre
    for m in _RE_NOMBRE_FEV.finditer(texto):
        bruto = _CORTE_NOMBRE_FEV.split(m.group(1).split("\n")[0])[0]
        letras = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", bruto)
        if not letras or sum(ch.isupper() for ch in letras) < 0.8 * len(letras):
            continue  # en la factura el nombre va en mayúscula; lo demás es texto
        nombre = _limpiar_nombre(bruto)
        if nombre and not _NO_ES_PACIENTE.search(nombre):
            return nombre.upper()
    nombre = extraer_nombre(texto)
    return "" if _NO_ES_PACIENTE.search(nombre) else nombre


def _texto_fev(pdfs: list[Path], fallas: list[str] | None = None) -> str:
    """Texto de la factura (lo lento: puede ir con OCR). Basta la primera hoja."""
    textos = (_texto_pdf(p, max_ocr_pag=2, fallas=fallas) for p in pdfs)
    return "\n".join(t for t in textos if t.strip())


def datos_fev(texto: str, pdfs: list[Path]) -> dict:
    """Tipo(s), número(s) y nombre del paciente, sacados del texto de la factura."""
    res = {"docs": [], "nombre": "", "archivos": [p.name for p in pdfs], "sin_texto": False}
    if not texto.strip():
        res["sin_texto"] = bool(pdfs)
        return res
    res["docs"] = extraer_documentos_fev(texto)
    res["nombre"] = extraer_nombre_fev(texto)
    return res


def leer_fev(pdfs: list[Path]) -> dict:
    """Tipo(s), número(s) y nombre del paciente en la factura (FEV)."""
    return datos_fev(_texto_fev(pdfs), pdfs)


# --- Dónde está el paquete de cada factura en el servidor ---------------


def _numero_mes(nombre: str) -> int:
    for i, mes in enumerate(_MESES_CARPETA, 1):
        if mes in nombre:
            return i
    return 0


def _mes_de_fecha(valor) -> str:
    """Nombre del mes (OCTUBRE…) de una fecha del Excel; '' si no hay fecha."""
    yyyymm = _mes_yyyymm(valor)
    return _MESES_CARPETA[int(yyyymm[4:]) - 1] if yyyymm else ""


def _raices_en_orden(base: Path, prioridad: list[str]) -> list[Path]:
    """Las carpetas de primer nivel de `base`, primero las de los meses de
    prioridad (el de radicación y el de la factura), después los demás meses,
    del más nuevo al más viejo, y al final las otras carpetas. Si `base` ya es
    la carpeta de un mes (o no tiene carpetas de meses), se recorre entera."""
    try:
        hijos = sorted((Path(e.path) for e in os.scandir(base) if e.is_dir()), key=lambda p: p.name)
    except OSError:
        return [base]
    if not any(_numero_mes(_norm_cab(h.name)) for h in hijos):
        return [base]

    def orden(p: Path) -> tuple:
        nombre = _norm_cab(p.name)
        for i, mes in enumerate(prioridad):
            if mes and mes in nombre:
                return (0, i, "")
        mes = _numero_mes(nombre)
        return (1, -mes, nombre) if mes else (2, 0, nombre)

    return sorted(hijos, key=orden)


def _tiene_archivos(slot: dict) -> bool:
    return any(slot.get(k) for k in ("fev", "pde", "jsons", "opf", "otros"))


def indexar_radicacion(
    base: Path, facturas_norm: set[str], prioridad: list[str]
) -> tuple[dict[str, dict], set[str]]:
    """Busca el paquete de radicación de cada factura, carpeta del mes por
    carpeta del mes: primero el mes de radicación y el de la factura. Apenas
    una factura aparece, deja de buscarse; las que no aparecen en esos meses se
    siguen buscando en los demás. Devuelve el índice y las que no aparecieron."""
    indice = {n: _slot_vacio() for n in facturas_norm}
    pendientes = set(facturas_norm)
    for raiz in _raices_en_orden(base, prioridad):
        if not pendientes:
            break
        print(
            f"  Buscando en «{raiz.name or raiz}»: faltan {len(pendientes)} factura(s)...",
            flush=True,
        )
        parcial = indexar_arbol(raiz, pendientes, etiqueta=raiz.name)
        for n, slot in parcial.items():
            if _tiene_archivos(slot):
                indice[n] = slot
                pendientes.discard(n)
    return indice, pendientes


def _paquete(p: Path) -> Path:
    """La carpeta del envío (ENV-…) que contiene el archivo; si no hay, su carpeta."""
    for carpeta in p.parents:
        if _RE_ENV.match(carpeta.name):
            return carpeta
    return p.parent


def elegir_paquete(slot: dict, envio: str, mes_rad: str) -> dict:
    """De todos los archivos hallados de una factura, los de UN solo envío.

    Una factura puede estar en dos paquetes (una radicación vieja y la nueva).
    Gana el del envío que dice el Excel; si ninguno es ese, el del mes de
    radicación; si no, el que tenga más archivos de la factura. Lo que falte en
    ese paquete se toma de otro y se avisa en la hoja FUENTES.
    """
    archivos = list(
        dict.fromkeys(slot["fev"] + slot["pde"] + slot["jsons"] + slot["opf"] + slot["otros"])
    )
    if not archivos:
        return {"paquete": None, "fev": [], "pde": [], "json": None, "notas": []}
    cuenta = Counter(_paquete(p) for p in archivos)
    envio = re.sub(r"\D", "", str(envio or "")).lstrip("0")

    def puntaje(paq: Path) -> tuple:
        m = _RE_ENV.match(paq.name)
        mismo_envio = bool(envio and m and m.group(1).lstrip("0") == envio)
        en_mes = bool(mes_rad and mes_rad in _norm_cab(str(paq)))
        return (mismo_envio, en_mes, cuenta[paq])

    paq = max(cuenta, key=puntaje)
    notas = []
    if len(cuenta) > 1:
        notas.append(f"la factura está en {len(cuenta)} carpetas; se usó {paq.name}")
    if envio and not puntaje(paq)[0]:
        notas.append(f"no está en un ENV-{envio}")

    def del_paquete(lista: list[Path], etiqueta: str) -> list[Path]:
        propios = [p for p in lista if _paquete(p) == paq]
        if propios or not lista:
            return propios
        notas.append(f"{etiqueta} tomado de otra carpeta ({_paquete(lista[0]).name})")
        return [lista[0]]

    # El .json antes que el .txt (NE-18): el orden de los demás no cambia.
    jsons = del_paquete(sorted(slot["jsons"], key=lambda p: p.suffix.lower() != ".json"), "JSON")
    return {
        "paquete": paq,
        "fev": del_paquete(slot["fev"], "FEV"),
        "pde": del_paquete(slot["pde"], "PDE"),
        "json": jsons[0] if jsons else None,
        "notas": notas,
    }


# --- Lo ya leído no se vuelve a leer (sobre todo el OCR) -----------------
#
# El caché guarda lo que DICE cada PDF —su texto, que es lo lento de sacar—, no
# lo que el bot concluye de él: el paciente, las autorizaciones y el SAT se
# vuelven a sacar del texto en cada corrida, en segundos y con el lector del
# día. Así, corregir un lector no obliga a pasar otra vez el OCR.
#
# Lo enseñó la primera corrida real (06-10-2026): el FEV salía vacío y el PDE
# escaneado sin autorización. El caché de entonces guardaba las conclusiones,
# y cada arreglo de un lector costaba repetir la hora de OCR.
#
# La llave lleva el idioma del OCR: si se le instala el español a Tesseract, lo
# que se leyó en inglés se vuelve a leer.


def _clase_lectura(tipo: str) -> str:
    """'TEXTO-FEV@spa+eng', 'TEXTO-PDE@eng'…: qué PDF es y con qué OCR se lee."""
    return f"TEXTO-{tipo}@{_lang_ocr() or 'sin-ocr'}"


class _Cache:
    """Lo que ya se leyó de cada PDF, para que volver a correr el bot sea rápido
    y un corte a la mitad no haga perder lo ya leído. La llave es la ruta con su
    tamaño y su fecha: si el archivo cambia, se vuelve a leer."""

    def __init__(self, ruta: Path | None):
        self.ruta = ruta
        self.datos: dict = {}
        if ruta and ruta.is_file():
            try:
                self.datos = json.loads(ruta.read_text(encoding="utf-8"))
            except Exception:
                self.datos = {}
        if not isinstance(self.datos, dict):
            self.datos = {}
        # el FEV del caché de antes del 06-10 salía vacío: no sirve de nada
        self.datos = {k: v for k, v in self.datos.items() if not k.startswith("FEV")}

    @staticmethod
    def _llave(tipo: str, pdfs: list[Path]) -> str:
        partes = [tipo]
        for p in pdfs:
            try:
                st = p.stat()
                partes.append(f"{p}|{st.st_size}|{int(st.st_mtime)}")
            except OSError:
                partes.append(f"{p}|?")
        return "\n".join(partes)

    def obtener(self, tipo: str, pdfs: list[Path], leer):
        if not pdfs:
            return leer([])
        llave = self._llave(tipo, pdfs)
        if llave not in self.datos:
            self.datos[llave] = leer(pdfs)
        return self.datos[llave]

    def pde_anterior(self, pdfs: list[Path]) -> dict | None:
        """El PDE del caché de antes del 06-10 (que guardaba conclusiones y no
        el texto), si encontró autorizaciones. El lector de hoy solo le agrega
        las que el OCR escribió «Autorizacién», y el documento y el SAT se sacan
        igual. Si no encontró ninguna, None: ese PDE se vuelve a leer."""
        if not pdfs:
            return None
        viejo = self.datos.get(self._llave("PDE", pdfs))
        if isinstance(viejo, dict) and viejo.get("autorizaciones"):
            return viejo
        return None

    def guardar(self) -> None:
        """Escribe aparte y después cambia el archivo: si el PC se apaga a la
        mitad, el caché anterior queda entero."""
        if not self.ruta:
            return
        temporal = self.ruta.with_name(self.ruta.name + ".tmp")
        try:
            temporal.write_text(json.dumps(self.datos, ensure_ascii=False), encoding="utf-8")
            os.replace(temporal, self.ruta)
        except OSError as e:
            # Antes se callaba (28-11-2026): lo leído no quedaba, y la próxima corrida
            # volvía a leer todo sin que nadie supiera por qué tardaba.
            print(
                f"  [CACHE] No pude guardar lo ya leído en {self.ruta} ({e}). La próxima"
                " corrida vuelve a leer esos PDF.",
                flush=True,
            )


# --- Varias facturas a la vez --------------------------------------------
#
# 06-10-2026, primera corrida real (1.569 facturas): los soportes de la
# radicación están en carpetas «ESCANEO» y casi todas las páginas se leen con
# OCR, de 3 a 5 segundos cada una. Una por una, el bot calculaba 2½ horas.
# Leyendo varias a la vez (una por núcleo del PC, sin pasar de 4), baja a una
# fracción. Cada lectura queda en el caché apenas termina: si se corta, la
# siguiente corrida sigue donde iba.


def _silenciar_mupdf() -> None:
    """Apaga los avisos de MuPDF en la ventana.

    El que salía en la corrida real, «cmsOpenProfileFromMem failed», es un
    perfil de color dañado dentro del PDF: MuPDF usa uno por defecto y el texto
    se lee igual, pero el auditor no tiene cómo saberlo. Un PDF que de verdad no
    se pueda abrir no depende de estos avisos: queda como «sin texto» en FUENTES.
    """
    try:
        import fitz

        fitz.TOOLS.mupdf_display_errors(False)
        fitz.TOOLS.mupdf_display_warnings(False)
    except Exception:
        pass  # adorno: en las versiones viejas de PyMuPDF no existe: se lee igual


# Memoria que se cuenta por cada lectura a la vez. En el PC del HUS
# (06-10-2026), con cuatro a la vez, cada una usaba unos 470 MB en Python y
# 200 MB en Tesseract; ese día el PC, con 2,9 GB libres, se quedó sin memoria
# («MemoryError»).
_MB_POR_LECTOR = 700


def _memoria_libre_mb() -> int | None:
    """La memoria que el bot puede usar sin que el PC se quede sin ella, en MB:
    la física disponible y, en Windows, también lo que queda por comprometer
    (lo que se acaba cuando sale «MemoryError»). None si no se puede saber."""
    try:
        if os.name == "nt":
            import ctypes

            class _Memoria(ctypes.Structure):  # MEMORYSTATUSEX
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
                    (nombre, ctypes.c_ulonglong)
                    for nombre in (
                        "fisica_total",
                        "fisica_libre",
                        "compromiso_total",
                        "compromiso_libre",
                        "virtual_total",
                        "virtual_libre",
                        "virtual_ext",
                    )
                ]

            m = _Memoria()
            m.dwLength = ctypes.sizeof(_Memoria)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return None
            return int(min(m.fisica_libre, m.compromiso_libre) // 2**20)
        with open("/proc/meminfo", encoding="ascii") as f:
            for renglon in f:
                if renglon.startswith("MemAvailable:"):
                    return int(renglon.split()[1]) // 1024
    except Exception:
        return None
    return None


def _cuantos_trabajadores() -> int:
    """Uno por núcleo, dejando uno libre para el PC, como mucho 4, y solo los
    que quepan en la memoria libre."""
    por_nucleos = max(1, min(4, (os.cpu_count() or 2) - 1))
    libre = _memoria_libre_mb()
    if libre is None:
        return por_nucleos
    return max(1, min(por_nucleos, libre // _MB_POR_LECTOR))


def _aviso_de_hilo(args) -> None:
    """Un «MemoryError» dentro del lector del OCR se dice en una línea, no con
    15 renglones de error. Si esa hoja quedó sin leer, se reintenta sola."""
    import threading

    if args.exc_type is not None and issubclass(args.exc_type, MemoryError):
        print(
            "  [OJO] Al PC le faltó memoria leyendo un PDF con OCR. Si esa hoja no se"
            " leyó, se vuelve a intentar en la próxima corrida.",
            flush=True,
        )
        return
    threading.__excepthook__(args)


def _iniciar_trabajador() -> None:
    import threading

    # Cada OCR en paralelo con un solo hilo: si no, se estorban entre ellos.
    os.environ["OMP_THREAD_LIMIT"] = "1"
    threading.excepthook = _aviso_de_hilo
    _silenciar_mupdf()


def _leer_trabajo(trabajo: tuple) -> tuple[str, str, list[str]]:
    """(llave, clase, rutas) -> (llave, texto, lo que falló). Va en un proceso
    aparte. Un PDF dañado o el PC sin memoria no tumban la corrida: esa lectura
    sale con lo que falló, para no guardarla y volver a intentarla."""
    llave, clase, rutas = trabajo
    pdfs = [Path(r) for r in rutas]
    fallas: list[str] = []
    try:
        if "FEV" in clase:
            texto = _texto_fev(pdfs, fallas)
        else:
            texto = _texto_soportes(pdfs, fallas, fino="FINO" in clase)
    except Exception as exc:
        return llave, "", [f"{type(exc).__name__} al leer {', '.join(p.name for p in pdfs)}"]
    return llave, texto, fallas


def _leer_en_paralelo(trabajos: list[tuple], trabajadores: int, lector=None):
    """Entrega (llave, texto, lo que falló) de cada trabajo, a medida que van
    terminando.

    Si el PC no deja abrir procesos aparte, o uno se cae, lo que falte se lee
    uno por uno: nunca se pierde una lectura por intentar ir más rápido.

    `lector`: la función que lee un trabajo (por defecto `_leer_trabajo`). El
    cruce de autorizaciones pasa la suya, que guarda el texto hoja por hoja.
    """
    lector = lector or _leer_trabajo
    hechos: set[str] = set()
    caidos = 0
    if trabajadores > 1 and len(trabajos) > 1:
        try:
            import multiprocessing
            from concurrent.futures import ProcessPoolExecutor, as_completed

            contexto = multiprocessing.get_context("spawn")  # igual que en Windows
            with ProcessPoolExecutor(
                max_workers=trabajadores, mp_context=contexto, initializer=_iniciar_trabajador
            ) as grupo:
                futuros = {grupo.submit(lector, tr): tr[0] for tr in trabajos}
                for futuro in as_completed(futuros):
                    try:
                        llave, texto, fallas = futuro.result()
                    except Exception:
                        caidos += 1
                        continue  # se vuelve a leer abajo, uno por uno
                    hechos.add(llave)
                    yield llave, texto, fallas
        except Exception as exc:
            print(f"  [i] No se pudo leer en paralelo ({type(exc).__name__}): sigo una por una.")
    if caidos:
        print(f"  [i] {caidos} lectura(s) en paralelo se cayeron: las leo una por una.", flush=True)
    for tr in trabajos:
        if tr[0] not in hechos:
            yield lector(tr)


# --- El Excel ------------------------------------------------------------


def _unir(valores) -> str:
    vistos, out = set(), []
    for v in valores:
        v = str(v or "").strip()
        if v and v not in vistos:
            vistos.add(v)
            out.append(v)
    return SEP_2026.join(out)


def _numeros(valores) -> set[str]:
    return {normalizar_factura(v) for v in valores if normalizar_factura(v)}


def _tipos_por_numero(pares) -> dict[str, str]:
    """{número: tipo} de los pares (tipo, número) que traen tipo."""
    return {
        normalizar_factura(n): str(t).strip().upper()
        for t, n in pares
        if str(t or "").strip() and normalizar_factura(n)
    }


def procesar_2026(
    wb,
    ws,
    formato: dict,
    soportes_base: Path,
    salida: Path,
    limite: int | None = None,
    trabajadores: int | None = None,
    ocr_fino: bool = False,
) -> int:
    """Llena los bloques FEV / PDE / RIPS - JSON y la columna AFILIACION POR SAT.

    `ocr_fino`: los PDE donde no salió ninguna autorización se vuelven a leer
    a 300 dpi (solo esos), y ese texto se suma al que ya había."""
    import time
    from datetime import datetime

    from openpyxl.styles import Alignment, Font, PatternFill

    col = formato["col"]
    fila_cab = formato["fila_cab"]
    faltan_cols = [
        c
        for c in ("fev_tipo", "fev_doc", "fev_nombre", "pde_tipo", "pde_doc", "pde_aut")
        + ("js_tipo", "js_doc", "js_aut", "sat")
        if c not in col
    ]
    facturas = []
    for fila in range(fila_cab + 1, ws.max_row + 1):
        fac = ws.cell(fila, col["factura"]).value
        if _es_factura(fac):
            envio = str(ws.cell(fila, col["envio"]).value or "").strip() if "envio" in col else ""
            fecha_rad = ws.cell(fila, col["fecha_rad"]).value if "fecha_rad" in col else None
            fecha_fac = ws.cell(fila, col["fecha_fac"]).value if "fecha_fac" in col else None
            facturas.append((fila, str(fac).strip(), envio, fecha_rad, fecha_fac))
    total_excel = len(facturas)
    if limite:
        facturas = facturas[:limite]

    print("=" * 66)
    print("  AUDITAR DEVOLUCIONES EPS — formato 2026 (FEV / PDE / RIPS - JSON / SAT)")
    print("=" * 66)
    print(
        f"  Facturas en el Excel: {total_excel}"
        + (f"   (PRUEBA con {len(facturas)})" if limite else "")
    )
    print(f"  Carpeta de radicación: {soportes_base}")
    idioma_ocr = _lang_ocr()
    if not idioma_ocr:
        print("  [OJO] No hay OCR (Tesseract): los PDF escaneados quedan sin leer.")
    elif "spa" not in idioma_ocr.split("+"):
        print("  [OJO] El OCR lee en inglés: a Tesseract le falta el español. En los PDF")
        print("        escaneados, las tildes y la Ñ de los nombres pueden salir cambiadas.")
    else:
        print(f"  OCR: con español ({idioma_ocr})")
    if faltan_cols:
        print(f"  [OJO] No encontré estas columnas y quedan sin llenar: {', '.join(faltan_cols)}")

    # meses donde buscar primero: el de radicación y el de la factura
    prioridad: list[str] = []
    for posicion in (3, 4):  # primero el mes de radicación, después el de la factura
        for mes, _n in Counter(_mes_de_fecha(f[posicion]) for f in facturas).most_common():
            if mes and mes not in prioridad:
                prioridad.append(mes)
    norms = {normalizar_factura(f[1]) for f in facturas}
    print(
        f"  [1/2] Buscando los paquetes de radicación (primero en {', '.join(prioridad) or 'todo'})...",
        flush=True,
    )
    indice, sin_hallar = indexar_radicacion(soportes_base, norms, prioridad)
    print(f"        Halladas: {len(norms) - len(sin_hallar)} de {len(norms)}", flush=True)

    cache = _Cache(salida.with_name(salida.stem + "_cache_lectura.json"))
    rojo = PatternFill("solid", fgColor="F8CBAD")
    amarillo = PatternFill("solid", fgColor="FFF2CC")
    azul = PatternFill("solid", fgColor="1F4E79")
    fuentes = [
        ["FACTURA", "ENVIO (Excel)", "CARPETA USADA", "ARCHIVO FEV", "ARCHIVO PDE",
         "ARCHIVO JSON", "LO QUE NO CUADRA / NOTAS"]
    ]  # fmt: skip
    detalle = [
        ["Factura", "Usuario #", "Grupo servicio", "JSON tipo", "JSON documento",
         "Nº autorizacion JSON", "Cod servicio", "Cod procedimiento", "Valor", "Diagnostico"]
    ]  # fmt: skip
    conteo = Counter()

    def poner(clave: str, fila: int, valor: str) -> None:
        if clave in col:
            ws.cell(fila, col[clave]).value = valor or None

    def pintar(fila: int, color, *claves: str) -> None:
        for clave in claves:
            if clave in col:
                ws.cell(fila, col[clave]).fill = color

    _silenciar_mupdf()
    clase_fev, clase_pde = _clase_lectura("FEV"), _clase_lectura("PDE")
    # Lo que se leyó en esta corrida, pero con alguna falla (el OCR de una hoja,
    # un PDF que no abre): se usa ahora, pero no se guarda, y la próxima
    # corrida lo vuelve a intentar.
    incompletas: dict[str, str] = {}

    def texto_de(clase: str, pdfs: list[Path], leer) -> str:
        if pdfs and cache._llave(clase, pdfs) in incompletas:
            return incompletas[cache._llave(clase, pdfs)]
        return cache.obtener(clase, pdfs, leer)

    clase_fina = _clase_lectura("PDE-FINO")

    def texto_fino(pdfs: list[Path]) -> str:
        if not pdfs:
            return ""
        llave = cache._llave(clase_fina, pdfs)
        fino = cache.datos.get(llave, incompletas.get(llave))
        return fino if isinstance(fino, str) else ""

    def datos_del_pde(pdfs: list[Path]) -> dict:
        # el PDE del caché de antes, si no hay un texto leído que lo reemplace
        llave = cache._llave(clase_pde, pdfs) if pdfs else ""
        previo = cache.datos.get(llave)
        if pdfs and llave not in incompletas and not (isinstance(previo, str) and previo.strip()):
            viejo = cache.pde_anterior(pdfs)
            if viejo:
                return viejo
        texto = texto_de(clase_pde, pdfs, _texto_soportes)
        fino = texto_fino(pdfs)
        return datos_soportes(f"{texto}\n{fino}" if fino.strip() else texto, pdfs)

    plan = []
    for fila, fac, envio, fecha_rad, _fecha_fac in facturas:
        norm = normalizar_factura(fac)
        paq = elegir_paquete(indice.get(norm, _slot_vacio()), envio, _mes_de_fecha(fecha_rad))
        plan.append((fila, fac, envio, paq))

    # Lo pesado (los PDF, casi todos con OCR) se lee primero y varios a la vez.
    trabajos, vistas, ya = [], set(), 0
    for _fila, _fac, _envio, paq in plan:
        for clase, pdfs in ((clase_fev, paq["fev"]), (clase_pde, paq["pde"])):
            if not pdfs:
                continue
            llave = cache._llave(clase, pdfs)
            if llave in vistas:
                continue
            vistas.add(llave)
            # Un texto guardado vacío se vuelve a leer: puede ser un OCR que
            # falló antes de que el bot supiera distinguirlo (06-10-2026).
            previo = cache.datos.get(llave)
            if (isinstance(previo, str) and previo.strip()) or (
                clase == clase_pde and cache.pde_anterior(pdfs)
            ):
                ya += 1
                continue
            trabajos.append((llave, clase, tuple(str(p) for p in pdfs)))
    n_trab = trabajadores or _cuantos_trabajadores()
    libre = _memoria_libre_mb()
    print(
        f"  [2/3] Leyendo {len(trabajos)} grupo(s) de PDF (FEV y PDE), {n_trab} a la vez"
        + (f" (memoria disponible: {libre / 1024:.1f} GB)" if libre is not None else "")
        + (f"; {ya} ya estaban leídos de antes" if ya else "")
        + "...",
        flush=True,
    )
    inicio = guardado = time.time()
    for i, (llave, texto, fallas) in enumerate(_leer_en_paralelo(trabajos, n_trab), 1):
        if fallas:
            incompletas[llave] = texto
        else:
            cache.datos[llave] = texto
        if i % 25 == 0 or i == len(trabajos):
            resto = (time.time() - inicio) / i * (len(trabajos) - i)
            print(
                f"    [{i:>5}/{len(trabajos)}] PDF leídos   (faltan ~{int(resto // 60)} min {int(resto % 60)} s)",
                flush=True,
            )
        if time.time() - guardado > 60:  # si se corta, se pierde a lo sumo un minuto
            cache.guardar()
            guardado = time.time()
    cache.guardar()

    if ocr_fino:
        # Segunda lectura, más fina, solo de los PDE donde no salió ninguna
        # autorización (y que no son una afiliación por SAT).
        finos, vistos_finos = [], set()
        for _fila, _fac, _envio, paq in plan:
            pdfs = paq["pde"]
            if not pdfs:
                continue
            llave = cache._llave(clase_pde, pdfs)
            texto = cache.datos.get(llave, incompletas.get(llave))
            if not isinstance(texto, str) or not texto.strip():
                continue
            if extraer_autorizaciones(texto) or validacion_sat(texto)["es_sat"]:
                continue
            llave_fina = cache._llave(clase_fina, pdfs)
            if llave_fina in cache.datos or llave_fina in vistos_finos:
                continue
            vistos_finos.add(llave_fina)
            finos.append((llave_fina, clase_fina, tuple(str(p) for p in pdfs)))
        print(
            f"  [2b] Volviendo a leer con más detalle (300 dpi) {len(finos)} PDE"
            " sin autorización...",
            flush=True,
        )
        for i, (llave, texto, fallas) in enumerate(_leer_en_paralelo(finos, n_trab), 1):
            if fallas:
                incompletas[llave] = texto
            else:
                cache.datos[llave] = texto
            if i % 10 == 0 or i == len(finos):
                print(f"    [{i:>5}/{len(finos)}] PDE releídos", flush=True)
        cache.guardar()

    print("  [3/3] Llenando el Excel factura por factura...", flush=True)
    inicio = time.time()
    for i, (fila, fac, envio, paq) in enumerate(plan, 1):
        notas = list(paq["notas"])

        fev = datos_fev(texto_de(clase_fev, paq["fev"], _texto_fev), paq["fev"])
        pde = datos_del_pde(paq["pde"])
        rips = (
            leer_rips(paq["json"])
            if paq["json"]
            else {"factura": "", "usuarios": [], "error": "sin JSON"}
        )

        # FEV (tipo y número van en el mismo orden: un par por documento)
        fev_docs = [tuple(d) for d in fev.get("docs", [])]
        poner("fev_tipo", fila, SEP_2026.join(t or "?" for t, _ in fev_docs))
        poner("fev_doc", fila, SEP_2026.join(n for _, n in fev_docs))
        poner("fev_nombre", fila, fev.get("nombre", ""))
        # PDE
        aut_pde = pde.get("autorizaciones", [])
        poner("pde_tipo", fila, pde.get("tipo", ""))
        poner("pde_doc", fila, pde.get("doc", ""))
        poner("pde_aut", fila, _unir(aut_pde))
        # RIPS - JSON
        aut_js = autorizaciones_del_json(rips)
        usuarios = list(dict.fromkeys((u["tipo"], u["doc"]) for u in rips["usuarios"]))
        poner("js_tipo", fila, SEP_2026.join(t or "?" for t, _ in usuarios))
        poner("js_doc", fila, SEP_2026.join(n for _, n in usuarios))
        poner("js_aut", fila, _unir(aut_js))
        # SAT
        poner("sat", fila, texto_validacion_sat(pde.get("sat") or {}))

        # --- lo que no cuadra: se pinta y se dice en FUENTES -------------
        docs_fev = _numeros(n for _, n in fev_docs)
        docs_js = _numeros(u["doc"] for u in rips["usuarios"])
        docs_pde = _numeros([pde.get("doc", "")])
        if docs_fev and docs_js and not (docs_fev & docs_js):
            pintar(fila, rojo, "fev_doc", "js_doc")
            notas.append("documento del FEV distinto al del JSON")
        if docs_pde and docs_js and not (docs_pde & docs_js):
            pintar(fila, rojo, "pde_doc", "js_doc")
            notas.append("documento del PDE distinto al del JSON")
        if docs_pde and docs_fev and not docs_js and not (docs_pde & docs_fev):
            pintar(fila, rojo, "pde_doc", "fev_doc")
            notas.append("documento del PDE distinto al del FEV")
        # el mismo número con otro tipo de documento (TI en el FEV y CC en el JSON)
        tipos_js = _tipos_por_numero(usuarios)
        for etiqueta, clave, pares in (
            ("FEV", "fev_tipo", fev_docs),
            ("PDE", "pde_tipo", [(pde.get("tipo"), pde.get("doc"))]),
        ):
            if any(tipos_js.get(n, t) != t for n, t in _tipos_por_numero(pares).items()):
                pintar(fila, rojo, clave, "js_tipo")
                notas.append(f"tipo de documento del {etiqueta} distinto al del JSON")
        set_pde = {a for a in aut_pde if a}
        set_js = {_ultimos9(a) for a in aut_js if _ultimos9(a)}
        if set_pde and set_js and not (set_pde <= set_js or set_js <= set_pde):
            pintar(fila, rojo, "pde_aut", "js_aut")
            notas.append("autorizaciones del PDE y del JSON no coinciden")
        if any(str(a).strip().lower() == "null" for a in aut_js):
            pintar(fila, amarillo, "js_aut")
            notas.append("el JSON trae alguna autorización en null")
        for etiqueta, falta in (
            ("FEV", not paq["fev"]),
            ("PDE", not paq["pde"]),
            ("JSON", not paq["json"]),
        ):
            if falta:
                notas.append(f"sin {etiqueta} en la radicación")
                conteo[f"sin_{etiqueta}"] += 1
        if fev.get("sin_texto"):
            notas.append("el FEV no tiene texto (escaneado sin OCR)")
        if pde.get("sin_texto"):
            notas.append("el PDE no tiene texto (escaneado sin OCR)")
        # lo que el bot no supo leer se dice, para mirarlo en el PDF
        if paq["fev"] and not fev.get("sin_texto") and not fev_docs:
            notas.append("en el FEV no se halló el documento del paciente")
            conteo["fev_sin_paciente"] += 1
        elif any(not t for t, _ in fev_docs):
            notas.append("el tipo de documento del FEV no se reconoció (sale «?»)")
        if paq["pde"] and not pde.get("sin_texto") and not aut_pde:
            notas.append("en el PDE no se halló ninguna autorización")
            conteo["pde_sin_autorizacion"] += 1
        for etiqueta, clase, pdfs in (
            ("FEV", clase_fev, paq["fev"]),
            ("PDE", clase_pde, paq["pde"]),
        ):
            if pdfs and cache._llave(clase, pdfs) in incompletas:
                notas.append(
                    f"la lectura del {etiqueta} falló en alguna hoja (¿memoria del PC?):"
                    " se vuelve a intentar en la próxima corrida"
                )
                conteo["lectura_fallida"] += 1
        if rips.get("error") and paq["json"]:
            notas.append(f"JSON: {rips['error']}")
        if not paq["paquete"]:
            notas = ["no se halló en la carpeta de radicación"]
            conteo["sin_paquete"] += 1
        conteo["con_diferencia"] += any("distinto" in n or "no coinciden" in n for n in notas)
        conteo["sat"] += bool((pde.get("sat") or {}).get("es_sat"))

        fuentes.append(
            [
                fac,
                envio,
                str(paq["paquete"] or ""),
                "\n".join(str(p) for p in paq["fev"]),
                "\n".join(str(p) for p in paq["pde"]),
                str(paq["json"] or ""),
                "; ".join(notas) if notas else "OK",
            ]
        )
        for iu, u in enumerate(rips["usuarios"], 1):
            if not u["servicios"]:
                detalle.append([fac, iu, "", u["tipo"], u["doc"], "", "", "", "", ""])
            for s in u["servicios"]:
                detalle.append(
                    [fac, iu, s["grupo"], u["tipo"], u["doc"], s["autoriz"], s["codServicio"],
                     s["cod"], s["valor"], s["dx"]]
                )  # fmt: skip

        if i % 200 == 0 or i == len(plan):
            print(f"    [{i:>5}/{len(plan)}] {fac}", flush=True)
    cache.guardar()

    # --- hojas de respaldo -------------------------------------------------
    for nombre in ("FUENTES", "DETALLE", "LEEME"):
        if nombre in wb.sheetnames:
            del wb[nombre]
    ws_f = wb.create_sheet("FUENTES")
    for r in fuentes:
        ws_f.append(r)
    ws_d = wb.create_sheet("DETALLE")
    for r in detalle:
        ws_d.append(r)
    for hoja, anchos in ((ws_f, (18, 12, 50, 60, 60, 60, 70)), (ws_d, (18,) * 10)):
        for c, ancho in zip(hoja[1], anchos):
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = azul
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            hoja.column_dimensions[c.column_letter].width = ancho
        hoja.freeze_panes = "A2"
        hoja.auto_filter.ref = hoja.dimensions
    ws_l = wb.create_sheet("LEEME")
    for renglon in (
        ["QUÉ ES ESTE ARCHIVO"],
        [
            f"Copia del Excel de devoluciones, llenada por AUDITAR_DEV_EPS el {datetime.now():%d-%m-%Y %H:%M}."
        ],
        ["El original no se modificó. El bloque FACTURA DGH no se tocó."],
        [""],
        ["DE DÓNDE SALE CADA BLOQUE (carpetas de radicación: lo que se le envió a la EPS)"],
        [
            "SOPORTES FEV (FACTURA): el PDF FEV_<nit>_<factura>.pdf — tipo(s), número(s) y nombre del paciente."
        ],
        [
            "SOPORTES PDE (AUTORIZACION): el PDF PDE_<nit>_<factura>.pdf — tipo, número y TODAS las autorizaciones (últimos 9 dígitos)."
        ],
        [
            "RIPS - JSON: el Rips_<factura>.json — tipo, número y la autorización de cada servicio, tal cual (incluido «null»)."
        ],
        [
            "AFILIACION POR SAT: cuando el PDE trae la afiliación tramitada en SAT (Mi Seguridad Social), con su número."
        ],
        ["Varios valores en una celda van separados por «||»."],
        [""],
        ["COLORES"],
        [
            "Rojo: no cuadra (documento del FEV o del PDE distinto al del JSON, el mismo número con otro tipo de documento, o autorizaciones distintas)."
        ],
        ["Amarillo: el JSON trae alguna autorización en null."],
        ["«?» en un TIPO: el documento está, pero el bot no reconoció su tipo. Se mira en el PDF."],
        [""],
        ["HOJAS"],
        [
            "FUENTES: de qué carpeta y de qué archivo salió cada dato, y lo que no cuadra, en palabras."
        ],
        ["DETALLE: todos los usuarios y servicios de cada JSON."],
    ):
        ws_l.append(renglon)
    ws_l.column_dimensions["A"].width = 130
    ws_l["A1"].font = Font(bold=True, size=12)

    try:
        wb.save(str(salida))
    except PermissionError:
        sys.stderr.write(
            f"\nERROR: no se pudo guardar {salida.name} (¿lo tiene abierto en Excel?).\n"
            "       Ciérrelo y vuelva a correr el bot: lo ya leído no se repite.\n"
        )
        return 2
    except OSError as exc:
        sys.stderr.write(f"\nERROR: no se pudo guardar el Excel ({type(exc).__name__}).\n")
        return 2

    print("-" * 66)
    print(f"  Facturas revisadas: {len(facturas)}")
    print(f"  No halladas en la radicación: {conteo['sin_paquete']}")
    print(
        f"  Sin FEV: {conteo['sin_FEV']}   Sin PDE: {conteo['sin_PDE']}   Sin JSON: {conteo['sin_JSON']}"
    )
    print(f"  Con algo que no cuadra (en rojo): {conteo['con_diferencia']}")
    print(
        f"  FEV sin el documento del paciente: {conteo['fev_sin_paciente']}"
        f"   PDE sin ninguna autorización: {conteo['pde_sin_autorizacion']}   (ver FUENTES)"
    )
    print(f"  Afiliación por SAT: {conteo['sat']}")
    if conteo["lectura_fallida"]:
        print(
            f"  [OJO] Lecturas que fallaron: {conteo['lectura_fallida']}. Vuelva a correr el"
            " bot: solo se reintentan esas."
        )
    print(f"  Informe: {salida}")
    print("=" * 66)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audita devoluciones EPS: DGH vs RIPS(JSON) vs soportes."
    )
    parser.add_argument("excel", help="Excel de devoluciones (NUEVA_EPS_DEV.xlsx).")
    parser.add_argument(
        "--facturas-base",
        default=r"\\172.16.32.83\factura_electronica_net22",
        help="Carpeta raíz de las facturas/JSON (red del HUS).",
    )
    parser.add_argument(
        "--soportes-base",
        default=r"\\Prime\radicacion_2026",
        help="Carpeta raíz de los soportes de radicación (Y: es la misma unidad).",
    )
    parser.add_argument("--salida", type=Path, help="Ruta del Excel auditado.")
    parser.add_argument(
        "--limite",
        type=int,
        default=None,
        help="Solo las primeras N facturas (prueba antes de correr todas).",
    )
    parser.add_argument(
        "--trabajadores",
        type=int,
        default=None,
        help="Cuántos PDF leer a la vez (por defecto, uno por núcleo, máximo 4).",
    )
    parser.add_argument(
        "--ocr-fino",
        action="store_true",
        help="Vuelve a leer a 300 dpi solo los PDE donde no salió la autorización.",
    )
    args = parser.parse_args(argv)

    excel = Path(args.excel).expanduser()
    if not excel.is_file():
        sys.stderr.write(f"ERROR: no existe el Excel: {excel}\n")
        return 2

    def _limpiar_base(v: str) -> Path:
        v = (v or "").strip().strip('"')  # quita comillas sueltas del batch
        return Path(os.path.normpath(v)) if v else Path(v)

    fbase = _limpiar_base(args.facturas_base)
    sbase = _limpiar_base(args.soportes_base)
    salida = args.salida or excel.with_name(excel.stem + "_AUDITADO.xlsx")
    return procesar(
        excel,
        fbase,
        sbase,
        salida,
        limite=args.limite or None,
        trabajadores=args.trabajadores,
        ocr_fino=args.ocr_fino,
    )


if __name__ == "__main__":
    raise SystemExit(main())
