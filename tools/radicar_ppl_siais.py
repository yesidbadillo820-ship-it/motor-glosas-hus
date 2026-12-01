"""radicar_ppl_siais.py — Contesta en SIAIS (Fiduprevisora, PPL) las glosas de una factura.

30-11-2026. Yesid: «vamos a cuadrar el motor para que radique de PPL». La respuesta de
cada glosa es la que ya tiene el motor. En las CL es el texto de la médica de su trámite
de DGH (MG-26), que se pega con `tools/pegar_escritos_en_el_motor.py`. Las reglas las
escogió Yesid el 30-11 (`docs/DECISIONES_DEL_AUDITOR.md`, OT-13):
- se contesta renglón por renglón en «Respuesta Glosa → Individual»: el usuario del HUS
  no tiene permiso para la masiva;
- una respuesta que pase de 2.000 caracteres (lo que admite SIAIS) no se sube: queda
  para revisar, y nunca se corta;
- el adjunto de cada renglón es el PDF radicable del motor de la factura (MG-27);
- el valor sustentado es la glosa menos lo aceptado. SIAIS lo pone solo al escoger el
  código de respuesta.

QUÉ HACE, POR CADA RENGLÓN DE LA FACTURA EN SIAIS
1. Lo empareja con su renglón del motor por el código de glosa y el valor. Si dos
   renglones del motor tienen el mismo código y el mismo valor y respuestas distintas, no
   adivina: los deja para revisar.
2. Abre «Responder glosa» y comprueba que la ventana sea de esa factura y ese valor.
3. Escoge el código de respuesta, comprueba lo aceptado y lo sustentado, escribe la
   observación y sube el PDF.
4. Le da «Responder» y lee la respuesta de SIAIS. Si el renglón sigue en la tabla después
   de contestarlo, se detiene: así nunca contesta dos veces.

No contesta, y lo dice con el motivo: lo que el motor tiene NO LISTO, sin escrito, con el
escrito de más de 2.000 caracteres, sin código de respuesta, con lo aceptado que no cuadra
con el código, ya radicado o cerrado (decisión de la entidad o nota crédito).

EL LOGIN LO HACE UNA PERSONA. El robot se engancha al Chrome que abre
`tools\\ABRIR_CHROME_SIAIS.cmd`, donde el auditor ya entró a SIAIS (el mismo arreglo del
robot del SIA de la ADRES, `radicador_comun.conectar_cdp`). En ese Chrome se abre
«Respuesta Glosa → Individual» y se escogen la IPS, el radicado y la factura.

USO (PowerShell, desde C:\\motor-glosas\\repo, sesión normal, sin administrador):

    :: 1) Ensayo: lee SIAIS y el motor y dice qué haría en cada renglón (no toca nada)
    venv\\Scripts\\python.exe tools\\radicar_ppl_siais.py HUS0000577048

    :: 2) Piloto: contesta UN renglón y para. Se revisa en SIAIS antes de seguir.
    venv\\Scripts\\python.exe tools\\radicar_ppl_siais.py HUS0000577048 --aplicar --max-renglones 1

    :: 3) El resto
    venv\\Scripts\\python.exe tools\\radicar_ppl_siais.py HUS0000577048 --aplicar

Deja el PDF y un informe (CSV) en la carpeta de --salida, fuera del repositorio. Sin IA y
sin costo. Un robot que sube a un portal solo corre con su piloto y la orden de Yesid.

LA EVIDENCIA DEL CARGUE (G-30; Yesid, 01-12-2026: «pero no me esta sacando pantallazos de
evidencia del cargue me saco fue un cvs»). En cada renglón que contesta, el robot toma
dos pantallazos en la carpeta de --salida:
    HUS0000577048_CL0801_1034000_antes.png    la ventana llena, antes de «Responder»
    HUS0000577048_CL0801_1034000_cierre.png   lo que dijo SIAIS al recibirla
El informe trae la ruta de cada uno. Un renglón sin pantallazo de cierre queda SIN
EVIDENCIA, y el final del robot lo cuenta.

    :: Lo que ya se contestó, como lo muestra SIAIS en el Chrome del robot: «Respuesta
    :: Glosa → Individual» con la factura escogida, o «Reporte Glosas IPS». El robot filtra
    :: la tabla por la factura (solo la vista) y dice si el pantallazo no la muestra.
    venv\\Scripts\\python.exe tools\\radicar_ppl_siais.py HUS0000577048 --pantallazo reporte
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

RAIZ = Path(__file__).resolve().parent.parent
TOOLS = RAIZ / "tools"
for _p in (str(RAIZ), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

CDP_POR_DEFECTO = "http://127.0.0.1:9222"
MAXIMO_SIAIS = 2000  # caracteres de la observación (maxlength del portal)
MINIMO_SIAIS = 10  # la validación del portal pide al menos 10
ANCHO = 74

# Lo que hace SIAIS con lo aceptado al escoger cada código (su JavaScript, 30-11-2026).
CODIGOS_EN_CERO = {"RE9501", "RE9502", "RE9601", "RE9602", "RE9901"}  # aceptado 0
CODIGOS_TOTALES = {"RE9701", "RE9702"}  # aceptado = glosa
CODIGOS_PARCIALES = {"RE9801"}  # aceptado a mano, sustentado = glosa - aceptado


# ── Lo que se puede probar sin motor ni navegador ──────────────────────────────


def factura_corta(texto: str) -> str:
    """«HUS0000577048», «-HUS577048» o «HUS577048-13243320» → «HUS577048»."""
    m = re.search(r"([A-Z]{2,4})\s*0*(\d+)", str(texto or "").upper())
    return f"{m.group(1)}{m.group(2)}" if m else ""


def pesos(texto: Any) -> Optional[int]:
    """«$ 1.315.200,00» → 1315200, con el lector único de `tools/_dinero.py`. None si
    viene vacío."""
    if isinstance(texto, (int, float)) and not isinstance(texto, bool):
        return int(round(texto))
    if texto is None or not str(texto).strip():
        return None
    from _dinero import a_entero

    return a_entero(texto)


def _plata(valor: int) -> str:
    """Para mostrar: 1315200 → «$1.315.200» (`_dinero.a_texto`)."""
    from _dinero import a_texto

    return a_texto(valor)


def _miles(n: int) -> str:
    """Para mostrar una cantidad: 2001 → «2.001» (sin el signo de pesos)."""
    return _plata(n).lstrip("$")


@dataclass
class Respuesta:
    """Lo que el motor tiene para un renglón de la factura."""

    concepto_id: Optional[int]
    codigo_glosa: str
    valor_glosa: int
    servicio: str = ""
    texto: str = ""
    codigo_respuesta: str = ""
    valor_aceptado: int = 0
    motivo_motor: str = ""  # por qué el motor no la deja ir (NO LISTO, cerrada, …)

    @property
    def llave(self) -> tuple[str, int]:
        return (self.codigo_glosa, self.valor_glosa)

    @property
    def caracteres(self) -> int:
        return len(self.texto or "")

    def por_que_no(self) -> str:
        """Por qué no se sube. Vacío si se puede."""
        if self.motivo_motor:
            return self.motivo_motor
        if not self.texto:
            return "el motor no tiene escrito: «Analizar» primero"
        if self.caracteres > MAXIMO_SIAIS:
            return (
                f"el escrito tiene {_miles(self.caracteres)} caracteres y SIAIS admite "
                f"{_miles(MAXIMO_SIAIS)}: acórtelo en el motor"
            )
        if self.caracteres < MINIMO_SIAIS:
            return "el escrito es demasiado corto para SIAIS"
        codigo = self.codigo_respuesta
        if not codigo:
            return "el motor no tiene el código de respuesta"
        if codigo in CODIGOS_EN_CERO:
            return "" if self.valor_aceptado == 0 else f"{codigo} pide $0 aceptado"
        if codigo in CODIGOS_TOTALES:
            return "" if self.valor_aceptado == self.valor_glosa else f"{codigo} pide aceptar todo"
        if codigo in CODIGOS_PARCIALES:
            if 0 < self.valor_aceptado < self.valor_glosa:
                return ""
            return f"{codigo} pide un aceptado entre $0 y el valor de la glosa"
        return f"el robot no sabe llenar {codigo} en SIAIS"

    @property
    def mismo_contenido(self) -> tuple:
        return (self.texto, self.codigo_respuesta, self.valor_aceptado)


@dataclass
class FilaSiais:
    """Un renglón de la tabla de «Gestión de respuestas de glosas»."""

    indice: int  # posición en la tabla (0 = el primero)
    factura: str
    codigo_glosa: str
    valor_glosa: Optional[int]
    concepto: str = ""

    @property
    def llave(self) -> tuple[str, int]:
        return (self.codigo_glosa, self.valor_glosa or 0)


def fila_de_siais(indice: int, celdas: list[str]) -> Optional[FilaSiais]:
    """Las celdas de un renglón (factura, valor factura, radicado, concepto glosa, valor
    glosa, …) → FilaSiais. None si no es un renglón de glosa («Ningún dato…»)."""
    if len(celdas) < 5:
        return None
    m = re.match(r"\s*([A-Z]{2}\d{4})", celdas[3] or "")
    if not m:
        return None
    return FilaSiais(
        indice=indice,
        factura=factura_corta(celdas[0]),
        codigo_glosa=m.group(1),
        valor_glosa=pesos(celdas[4]),
        concepto=" ".join(str(celdas[3]).split()),
    )


@dataclass
class Paso:
    """Lo que se hace (o se haría) con un renglón de SIAIS."""

    fila: FilaSiais
    respuesta: Optional[Respuesta] = None
    motivo: str = ""  # vacío: se contesta

    @property
    def se_contesta(self) -> bool:
        return self.respuesta is not None and not self.motivo


@dataclass
class Plan:
    pasos: list[Paso] = field(default_factory=list)
    sin_renglon_en_siais: list[Respuesta] = field(default_factory=list)


def emparejar(filas: list[FilaSiais], respuestas: list[Respuesta], factura: str) -> Plan:
    """Cada renglón de SIAIS con su respuesta del motor, por código y valor.

    Con varios renglones de la misma llave (código y valor) en los dos lados, solo se
    contestan si el motor tiene la misma respuesta para todos y la cuenta cuadra. Si no,
    se dejan para revisar: no se adivina cuál es cuál."""
    plan = Plan()
    por_llave_motor: dict[tuple, list[Respuesta]] = {}
    for r in respuestas:
        por_llave_motor.setdefault(r.llave, []).append(r)
    por_llave_siais: dict[tuple, list[FilaSiais]] = {}
    for f in filas:
        por_llave_siais.setdefault(f.llave, []).append(f)
    corta = factura_corta(factura)
    for f in filas:
        if f.factura and f.factura != corta:
            plan.pasos.append(Paso(f, None, f"es de la factura {f.factura}, no de la {corta}"))
            continue
        motor = por_llave_motor.get(f.llave, [])
        siais = por_llave_siais[f.llave]
        if not motor:
            plan.pasos.append(Paso(f, None, "el motor no tiene un renglón con ese código y valor"))
            continue
        if len({r.mismo_contenido for r in motor}) > 1:
            plan.pasos.append(
                Paso(f, None, "el motor tiene respuestas distintas para ese código y valor")
            )
            continue
        if len(motor) != len(siais):
            plan.pasos.append(
                Paso(
                    f,
                    motor[0],
                    f"SIAIS trae {len(siais)} renglón(es) con ese código y valor, y el motor "
                    f"{len(motor)}",
                )
            )
            continue
        r = motor[0]
        plan.pasos.append(Paso(f, r, r.por_que_no()))
    vistas = set(por_llave_siais)
    plan.sin_renglon_en_siais = [r for r in respuestas if r.llave not in vistas]
    return plan


def pendientes(respuestas: list[Respuesta], hechas: dict[tuple, int]) -> list[Respuesta]:
    """Las respuestas del motor sin las que ya se contestaron en esta corrida (`hechas`
    cuenta cuántas por código y valor). Así un grupo de renglones iguales sigue
    cuadrando mientras se van contestando uno por uno."""
    quitar = dict(hechas)
    salida = []
    for r in respuestas:
        if quitar.get(r.llave, 0) > 0:
            quitar[r.llave] -= 1
            continue
        salida.append(r)
    return salida


def id_del_codigo(opciones: dict[str, str], codigo: str) -> Optional[str]:
    """El value de la opción de SIAIS para un código («RE9901» → «8»). `opciones` es
    {value: texto} como sale de la lista del portal («RE9901 - GLOSA NO ACEPTADA…»)."""
    for valor, texto in opciones.items():
        if str(texto).strip().upper().startswith(codigo.upper()):
            return str(valor)
    return None


# ── El motor ──────────────────────────────────────────────────────────────────


def _codigo_del_dictamen(g: Any, texto: str) -> str:
    """El código de respuesta: el guardado con la glosa, el del recuadro del dictamen o,
    si no, el que dice el escrito (solo un código del manual)."""
    codigo = (getattr(g, "codigo_respuesta", None) or "").strip().upper()
    if codigo:
        return codigo
    from app.utils.html_a_texto import extraer_tabla_cabecera

    filas, _ = extraer_tabla_cabecera(getattr(g, "dictamen", "") or "")
    if filas and len(filas) >= 2:
        encab = [c.upper() for c in filas[0]]
        for i, nombre in enumerate(encab):
            if "RESPUESTA" in nombre and i < len(filas[1]):
                m = re.search(r"\bRE\d{4}\b", filas[1][i].upper())
                if m:
                    return m.group(0)
    from app.services.bandeja_glosas import codigo_de_respuesta

    return (codigo_de_respuesta(g, texto).get("codigo") or "").upper()


def respuestas_del_motor(db: Any, factura: str, glosa_id: Optional[int] = None):
    """(la glosa del libro, las respuestas de sus renglones, en su orden)."""
    from app.models.db import ConceptoGlosaRecord, GlosaRecord
    from app.services import respuesta_del_concepto as rdc
    from app.services import veredicto_guardado as vg
    from app.services.detector_requiere_soportes import sin_dictamen_real
    from app.services.escrito_del_dictamen import cuantos_escritos, escrito_del_dictamen
    from pegar_escritos_en_el_motor import la_glosa_del_libro

    libro_id = la_glosa_del_libro(db, factura, glosa_id)
    libro = db.get(GlosaRecord, libro_id)
    conceptos = (
        db.query(ConceptoGlosaRecord)
        .filter(ConceptoGlosaRecord.glosa_id == libro_id)
        .order_by(ConceptoGlosaRecord.id)
        .all()
    )
    copias = rdc.copias_de(db, conceptos)
    salida: list[Respuesta] = []
    for c in conceptos:
        r = Respuesta(
            concepto_id=c.id,
            codigo_glosa=str(c.codigo_glosa or "").strip().upper(),
            valor_glosa=pesos(c.valor_objetado) or 0,
            servicio=str(c.cups_descripcion or "").strip(),
        )
        g = copias.get(c.id)
        if g is None or sin_dictamen_real(getattr(g, "dictamen", None)):
            salida.append(r)
            continue
        r.texto = escrito_del_dictamen(g.dictamen) or ""
        r.codigo_respuesta = _codigo_del_dictamen(g, r.texto)
        r.valor_aceptado = pesos(getattr(g, "valor_aceptado", 0) or 0) or 0
        motivos = []
        if cuantos_escritos(g.dictamen) > 1:
            motivos.append("el dictamen trae más de un escrito")
        if str(getattr(g, "veredicto_radicar", "") or "") == vg.NO_LISTO:
            motivos.append("el motor lo tiene NO LISTO")
        cerrado = rdc._lo_cerrado(g)
        if cerrado:
            motivos.append(cerrado)
        if getattr(g, "radicado_en", None):
            motivos.append("el motor ya lo tiene radicado")
        r.motivo_motor = "; ".join(motivos)
        salida.append(r)
    return libro, salida


def guardar_el_pdf(db: Any, libro: Any, carpeta: Path) -> Path:
    """El PDF radicable de la factura (el mismo del botón de la Bandeja), en `carpeta`."""
    from app.services.pdf_radicable import pdf_radicable

    hecho = pdf_radicable(db, libro, elaborado="Área de Cartera · Glosas y Devoluciones")
    if not hecho:
        raise ValueError(f"La factura {libro.factura} no tiene PDF radicable en el motor.")
    datos, nombre = hecho
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / nombre
    ruta.write_bytes(datos)
    return ruta


# ── SIAIS (el Chrome del auditor) ─────────────────────────────────────────────


class SinSiais(RuntimeError):
    """No se puede seguir en SIAIS (no está abierto, otra factura, ventana rara…)."""


def decir(texto: str) -> None:
    print(texto, flush=True)


def _como_esta_siais(browser: Any, factura: str) -> tuple[Any, str]:
    """(la pestaña lista, "") o (None, lo que se ve en el Chrome del robot)."""
    pestanas = [pg for ctx in browser.contexts for pg in ctx.pages]
    de_siais = [pg for pg in pestanas if "siais.fiduprevisora" in (pg.url or "")]
    if not de_siais:
        return None, (
            f"el Chrome del robot tiene {len(pestanas)} pestaña(s) y ninguna es de SIAIS: "
            "entre a SIAIS en la ventana que abrió ABRIR_CHROME_SIAIS.cmd, no en su Chrome "
            "de siempre"
        )
    for pg in de_siais:
        try:
            if not pg.locator("#tableIndexRespuesta").count():
                continue
            escogida = factura_escogida(pg)
        except Exception:  # noqa: BLE001
            continue  # adorno: la pestaña está cargando; se mira en la vuelta siguiente
        if escogida == factura_corta(factura):
            return pg, ""
        return None, (
            f"SIAIS está en «Respuesta Glosa → Individual», con la factura "
            f"«{escogida or 'ninguna'}»: escoja la IPS, el radicado y la "
            f"{factura_corta(factura)}"
        )
    if any("login" in (pg.url or "") for pg in de_siais):
        return None, "SIAIS está en la pantalla de entrada: inicie sesión"
    return None, "SIAIS está abierto, pero no en «Respuesta Glosa → Individual»"


def pagina_de_siais(
    browser: Any, factura: str, espera_min: float = 5, *, dormir=time.sleep, reloj=time.time
) -> Any:
    """La pestaña de SIAIS con «Respuesta Glosa → Individual» y la factura escogida.

    Espera hasta `espera_min` minutos a que el auditor entre y la escoja, y dice cada
    medio minuto qué ve (mandamiento 6: nunca una pantalla muda)."""
    fin = reloj() + espera_min * 60
    ultimo = ""
    while True:
        pg, falta = _como_esta_siais(browser, factura)
        if pg is not None:
            return pg
        if reloj() >= fin:
            raise SinSiais(f"Pasaron {espera_min:g} minutos y {falta}. Vuelva a correr.")
        if falta != ultimo:
            decir(f"  Esperando: {falta}…")
            ultimo = falta
        dormir(30 if espera_min * 60 >= 30 else 1)


def factura_escogida(page: Any) -> str:
    texto = page.evaluate(
        "() => { const o = document.querySelector('#filtro_factura_select option:checked');"
        " return o ? o.textContent : ''; }"
    )
    return factura_corta(texto)


def leer_la_tabla(page: Any) -> list[FilaSiais]:
    """Los renglones de la tabla, con 100 por página para que no quede ninguno escondido."""
    page.evaluate(
        "() => { try { const t = $('#tableIndexRespuesta').DataTable();"
        " if (t.page.len() < 100) { t.page.len(100).draw(false); } } catch (e) {} }"
    )
    _esperar_la_tabla(page)
    celdas = page.evaluate(
        "() => Array.from(document.querySelectorAll('#tableIndexRespuesta tbody tr'))"
        ".map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim()))"
    )
    filas = []
    for i, c in enumerate(celdas):
        f = fila_de_siais(i, c)
        if f:
            filas.append(f)
    return filas


def _esperar_la_tabla(page: Any, segundos: int = 60) -> None:
    fin = time.time() + segundos
    while time.time() < fin:
        ocupada = page.evaluate(
            "() => { const p = document.querySelector('#tableIndexRespuesta_processing');"
            " return !!(p && p.offsetParent !== null); }"
        )
        if not ocupada:
            return
        time.sleep(0.5)
    raise SinSiais("La tabla de SIAIS no terminó de cargar.")


def opciones_de_codigo(page: Any) -> dict[str, str]:
    return page.evaluate(
        "() => Object.fromEntries(Array.from(document.querySelectorAll("
        "'#codigoRespuesta option')).filter(o => o.value).map(o => [o.value, o.textContent.trim()]))"
    )


def _cancelar_la_ventana(page: Any) -> None:
    """Cierra «Responder glosa» con su botón (Cancelar, o CERRAR si ya respondió)."""
    try:
        page.locator("#modalGeneral button[data-dismiss='modal']:visible").last.click(timeout=5000)
    except Exception:  # noqa: BLE001
        pass  # adorno: si ya estaba cerrada, no hay nada que cancelar
    try:
        page.locator("#modalGeneral").wait_for(state="hidden", timeout=15000)
    except Exception:  # noqa: BLE001
        pass  # adorno: lo comprueba el renglón siguiente


#: El botón del libro (📖), el primero de los de arriba a la derecha de la tabla. SIAIS
#: lo habilita cuando hay un renglón seleccionado y con él abre «Responder glosa»: el
#: clic en el renglón solo lo selecciona (01-12-2026, el piloto paró ahí).
BOTON_RESPONDER = "a.buttons-prestador-create[aria-controls='tableIndexRespuesta']"


def abrir_la_ventana(page: Any, indice: int) -> None:
    """Selecciona el renglón y abre «Responder glosa» con el botón del libro."""
    renglon = page.locator("#tableIndexRespuesta tbody tr").nth(indice)
    # El clic alterna la selección: si ya estaba seleccionado, no se vuelve a tocar.
    if "selected" not in (renglon.get_attribute("class") or ""):
        renglon.click()
    fin = time.time() + 15
    while "selected" not in (renglon.get_attribute("class") or ""):
        if time.time() > fin:
            raise SinSiais("El renglón no quedó seleccionado en la tabla de SIAIS.")
        time.sleep(0.3)
    boton = page.locator(BOTON_RESPONDER)
    if not boton.count():
        raise SinSiais("No encontré el botón del libro (📖) arriba de la tabla de SIAIS.")
    fin = time.time() + 15
    while "disabled" in (boton.first.get_attribute("class") or ""):
        if time.time() > fin:
            raise SinSiais("El botón del libro (📖) de SIAIS no se habilitó.")
        time.sleep(0.3)
    boton.first.click()
    try:
        page.locator("#modalGeneral #botonInsert").wait_for(state="visible", timeout=45000)
    except Exception as e:  # noqa: BLE001
        raise SinSiais("No se abrió «Responder glosa» con el botón del libro (📖).") from e


def contestar(
    page: Any, paso: Paso, factura: str, pdf: Path, avisos: list, evidencias: Path
) -> tuple[str, Optional[Path]]:
    """Contesta un renglón. Devuelve lo que dijo SIAIS y el pantallazo de cierre (None si
    no se pudo tomar). `SinSiais` si algo no cuadra antes de «Responder» (la ventana se
    cancela) o si SIAIS no lo recibe. En `evidencias` quedan los pantallazos (G-30)."""
    r = paso.respuesta
    assert r is not None
    nombre = nombre_de_la_evidencia(factura, r.codigo_glosa, r.valor_glosa, "{}")
    avisos.clear()  # lo de un renglón anterior no frena este
    abrir_la_ventana(page, paso.fila.indice)
    ventana = page.locator("#modalGeneral")

    if avisos:
        _cancelar_la_ventana(page)
        raise SinSiais(f"SIAIS mostró un aviso al abrir la ventana: {avisos[-1]}")
    # Que la ventana sea de esta factura y de este valor.
    texto = " ".join(ventana.inner_text().split()).upper()
    if not re.search(rf"{factura_corta(factura)}(?!\d)", texto.replace(" ", "")):
        _cancelar_la_ventana(page)
        raise SinSiais("La ventana abierta no es de esta factura.")
    m = re.search(r"VALOR GLOSA:?\s*\$?\s*([\d.,]+)", texto)
    if not m or pesos(m.group(1)) != r.valor_glosa:
        _cancelar_la_ventana(page)
        raise SinSiais(
            f"La ventana dice otro valor de glosa ({m.group(1) if m else 'sin valor'}) "
            f"y el renglón es de {_plata(r.valor_glosa)}"
        )

    opciones = opciones_de_codigo(page)
    valor_opcion = id_del_codigo(opciones, r.codigo_respuesta)
    if not valor_opcion:
        _cancelar_la_ventana(page)
        raise SinSiais(f"SIAIS no tiene el código {r.codigo_respuesta}.")
    page.evaluate("(v) => { $('#codigoRespuesta').val(v).trigger('change'); }", valor_opcion)
    if r.codigo_respuesta in CODIGOS_PARCIALES:
        page.evaluate(
            "(v) => { AutoNumeric.getAutoNumericElement('#valorAceptado').set(v);"
            " $('#valorAceptado').trigger('keyup'); }",
            r.valor_aceptado,
        )
    aceptado, sustentado = page.evaluate(
        "() => [AutoNumeric.getAutoNumericElement('#valorAceptado').getNumber(),"
        " AutoNumeric.getAutoNumericElement('#valorLevantado').getNumber()]"
    )
    if (pesos(aceptado) or 0) != r.valor_aceptado or (pesos(sustentado) or 0) != (
        r.valor_glosa - r.valor_aceptado
    ):
        _cancelar_la_ventana(page)
        raise SinSiais(
            f"SIAIS puso aceptado {aceptado} y sustentado {sustentado}; el motor dice "
            f"aceptado {r.valor_aceptado} de {r.valor_glosa}."
        )

    page.fill("#observacion_respuesta", r.texto)
    page.evaluate("() => { $('#observacion_respuesta').trigger('keyup'); }")
    escrito = page.evaluate("() => document.querySelector('#observacion_respuesta').value")
    if escrito != r.texto:
        _cancelar_la_ventana(page)
        raise SinSiais("La observación no quedó completa en SIAIS.")

    with page.expect_response(
        lambda resp: "respuesta/adjunto" in resp.url and resp.request.method == "POST",
        timeout=180000,
    ) as subida:
        ventana.locator("input[type=file]").first.set_input_files(str(pdf))
    try:
        dato = subida.value.json()
    except Exception:  # noqa: BLE001
        dato = {}
    if not (isinstance(dato, dict) and dato.get("estado")):
        _cancelar_la_ventana(page)
        raise SinSiais(
            f"SIAIS no recibió el PDF: {dato.get('message') if dato else 'sin respuesta'}"
        )

    # La ventana llena, como va: el código, los valores, la observación y el PDF.
    pantallazo(page, evidencias, nombre.format("antes"))
    with page.expect_response(
        lambda resp: "respuesta/create" in resp.url and resp.request.method == "POST",
        timeout=120000,
    ) as creada:
        page.locator("#modalGeneral #botonInsert").click()
    try:
        dato = creada.value.json()
    except Exception:  # noqa: BLE001
        dato = None
    if isinstance(dato, list) and dato and dato[0]:
        # La prueba del cargue (G-30): lo que dijo SIAIS al recibirla.
        _esperar_el_aviso_de_siais(page)
        cierre = pantallazo(page, evidencias, nombre.format("cierre"))
        # Con un segundo dato mayor que cero, SIAIS deja en la ventana «Factura
        # Respondida» con CERRAR. Ese dato no dice que la factura quedó entera: el
        # 01-12 salió con 5 renglones todavía en la tabla. Se anota tal cual.
        if ventana.is_visible():
            _cancelar_la_ventana(page)
        _esperar_la_tabla(page)
        time.sleep(1.5)
        extra = f" (SIAIS devolvió {dato[1]})" if len(dato) > 1 else ""
        return "La glosa fue respondida" + extra, cierre
    mensaje = dato.get("message") if isinstance(dato, dict) else str(dato)
    _cancelar_la_ventana(page)
    raise SinSiais(f"SIAIS no lo recibió: {mensaje}")


# ── La evidencia: los pantallazos (G-30, 01-12-2026) ─────────────────────────


def nombre_de_la_evidencia(factura: str, codigo: str, valor: int, que: str) -> str:
    """«HUS0000577048_CL0801_1034000_cierre»: la factura, el renglón y qué muestra."""
    return f"{factura}_{codigo}_{valor}_{que}"


def ruta_libre(carpeta: Path, nombre: str) -> Path:
    """`carpeta/nombre.png`, o con _2, _3… si ya existe: un pantallazo nunca pisa otro."""
    ruta = carpeta / f"{nombre}.png"
    n = 2
    while ruta.exists():
        ruta = carpeta / f"{nombre}_{n}.png"
        n += 1
    return ruta


def pantallazo(page: Any, carpeta: Path, nombre: str) -> Optional[Path]:
    """Guarda lo que muestra SIAIS y devuelve la ruta, o None si no se pudo, y lo dice:
    sin pantallazo, el renglón queda SIN EVIDENCIA (G-30)."""
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = ruta_libre(carpeta, nombre)
    try:
        page.bring_to_front()
    except Exception:  # noqa: BLE001
        pass  # adorno: la pestaña ya puede estar al frente; el pantallazo lo dice
    try:
        page.screenshot(path=str(ruta))
    except Exception as e:  # noqa: BLE001
        decir(f"   OJO: no se pudo tomar el pantallazo {ruta.name}: {e}")
        return None
    return ruta


def _esperar_el_aviso_de_siais(page: Any, segundos: float = 8) -> bool:
    """Espera el aviso «La Glosa fue Respondida Exitosamente!», que SIAIS muestra un rato
    abajo a la derecha, para que salga en el pantallazo de cierre."""
    try:
        page.get_by_text(re.compile(r"Respondida\s+Exitosamente", re.IGNORECASE)).first.wait_for(
            state="visible", timeout=segundos * 1000
        )
    except Exception:  # noqa: BLE001
        return False  # el pantallazo sale igual: lo que respondió SIAIS ya se leyó
    return True


#: Lo que el robot les cambia a las tablas de SIAIS (DataTables) para la foto, y cómo se
#: deshace. Solo la vista: en SIAIS no se toca nada. `window.__robotSiais` guarda, por
#: tabla, lo que el robot cambió (la búsqueda, cuántos renglones por página, las columnas
#: que escondió y el tamaño de la letra), para deshacer eso y nada más: la tabla de
#: «Individual», con la que contesta el robot, tiene columnas que SIAIS esconde a propósito.
_TABLAS_DE_SIAIS = r"""([accion, valor]) => {
  if (!(window.jQuery && jQuery.fn && jQuery.fn.dataTable)) return accion === 'tablas' ? [] : false;
  const g = (window.__robotSiais = window.__robotSiais || {});
  const tablas = Array.from(jQuery.fn.dataTable.tables());
  const de = t => (g[t.id] = g[t.id] || {});
  if (accion === 'tablas') {
    return tablas.map(t => {
      const i = jQuery(t).DataTable().page.info();
      return {id: t.id, pagina: i.page, paginas: i.pages, largo: i.length,
              ocupada: jQuery('#' + t.id + '_processing').is(':visible')};
    });
  }
  if (accion === 'buscar') {
    tablas.forEach(t => { de(t).busco = true; jQuery(t).DataTable().search(valor).draw(); });
    return true;
  }
  if (accion === 'deshacer') {
    tablas.forEach(t => {
      const e = g[t.id];
      if (!e) return;
      const dt = jQuery(t).DataTable();
      (e.ocultas || []).forEach(i => dt.column(i).visible(true, false));
      if (e.ocultas) dt.columns.adjust();
      if (e.zoom !== undefined) document.body.style.zoom = e.zoom;
      if (e.busco) dt.search('');
      if (e.largo !== undefined) dt.page.len(e.largo);
      if (e.busco || e.largo !== undefined) dt.draw();
    });
    window.__robotSiais = {};
    return true;
  }
  const t = document.getElementById(valor && valor.id);
  if (!t) return false;
  const dt = jQuery(t).DataTable(), e = de(t);
  if (accion === 'largo') {
    if (e.largo === undefined) e.largo = dt.page.len();
    dt.page.len(valor.n).draw();
    return true;
  }
  if (accion === 'pagina') { dt.page(valor.n).draw('page'); return true; }
  if (accion === 'columnas') {
    const titulos = [];
    dt.columns().every(function () { titulos.push((jQuery(this.header()).text() || '').trim().toUpperCase()); });
    if (titulos.filter(h => valor.quedan.indexOf(h) >= 0).length < 3) return false;
    e.ocultas = [];
    dt.columns().every(function (i) {
      if (this.visible() && valor.quedan.indexOf(titulos[i]) < 0) { this.visible(false, false); e.ocultas.push(i); }
    });
    dt.columns.adjust();
    if (e.zoom === undefined) e.zoom = document.body.style.zoom;
    document.body.style.zoom = '0.85';
    return true;
  }
  return false;
}"""

#: Lleva a la pantalla lo primero que se ve y nombra la factura («HUS577048», sin otro
#: dígito pegado). False si no se ve en ninguna parte de la página.
_LA_FACTURA_A_LA_VISTA = r"""(f) => {
  const patron = new RegExp(f + '(?![0-9])', 'i');
  const propio = n => Array.from(n.childNodes)
    .filter(c => c.nodeType === 3).map(c => c.textContent).join('').replace(/\s+/g, '');
  const visible = Array.from(document.querySelectorAll('body *')).find(n => {
    if (!patron.test(propio(n))) return false;
    const r = n.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  });
  if (!visible) return false;
  visible.scrollIntoView({block: 'center'});
  return true;
}"""

#: Las columnas de «Reporte Glosas IPS» que prueban la respuesta. Las demás (la razón
#: social, el documento del paciente, las observaciones, de varios renglones de largo) se
#: esconden para la foto y vuelven después. Con menos de 3 de estas, la tabla no es la del
#: reporte y no se le esconde nada.
COLUMNAS_DE_LA_EVIDENCIA = [
    "NÚMERO FACTURA",
    "FECHA DE FACTURA",
    "CODIGO GLOSA",
    "VALOR DE GLOSA",
    "CÓDIGO DE LA RESPUESTA GLOSA",
    "VALOR ACEPTADO",
    "VALOR SUSTENTADO",
    "ESTADO",
]
#: Hasta cuántas páginas de 100 renglones se mira el reporte buscando la factura.
TOPE_DE_PAGINAS = 120


def _tablas_de_siais(page: Any, accion: str, valor: Any = None) -> Any:
    return page.evaluate(_TABLAS_DE_SIAIS, [accion, valor])


def _esperar_la_tabla(
    page: Any, id_tabla: str, pagina: Optional[int], segundos: float = 20
) -> None:
    """Espera a que SIAIS termine de pintar la tabla (la pide a su servidor)."""
    fin = time.time() + segundos
    while time.time() < fin:
        tabla = next((x for x in _tablas_de_siais(page, "tablas") if x["id"] == id_tabla), None)
        if tabla and not tabla["ocupada"] and (pagina is None or tabla["pagina"] == pagina):
            time.sleep(0.4)
            return
        time.sleep(0.3)


def _esperar_la_factura(page: Any, corta: str, segundos: float) -> bool:
    fin = time.time() + segundos
    while True:
        if page.evaluate(_LA_FACTURA_A_LA_VISTA, corta):
            return True
        if time.time() > fin:
            return False
        time.sleep(0.5)


def _para_la_foto(page: Any, corta: str) -> bool:
    """Con la factura ya en la tabla: deja a la vista las columnas que prueban la
    respuesta (en el reporte) y vuelve a llevar la factura a la pantalla."""
    for tabla in _tablas_de_siais(page, "tablas"):
        _tablas_de_siais(page, "columnas", {"id": tabla["id"], "quedan": COLUMNAS_DE_LA_EVIDENCIA})
    time.sleep(0.3)
    return bool(page.evaluate(_LA_FACTURA_A_LA_VISTA, corta))


def _poner_la_factura_a_la_vista(page: Any, corta: str, segundos: float = 10) -> bool:
    """Deja a la vista la factura en lo que muestra SIAIS. False si no se ve: ese
    pantallazo no prueba nada.

    01-12-2026. El primer pantallazo de «Reporte Glosas IPS» salió con la HUS574847: el
    reporte trae todas las glosas de la IPS. Después, con la fecha de la factura puesta,
    tampoco: el reporte trae de a 10 renglones, pide cada página a su servidor y no
    atiende el buscador, y la HUS577048 estaba en la segunda página.
    1. Primero lo que ya está en pantalla, o el buscador de la tabla, si SIAIS lo atiende.
    2. Si no, la tabla de a 100 renglones, página por página.
    """
    if not corta:
        return False
    try:
        page.bring_to_front()
        _tablas_de_siais(page, "buscar", corta)
        if _esperar_la_factura(page, corta, min(segundos, 4)):
            return _para_la_foto(page, corta)
        _tablas_de_siais(page, "deshacer")  # el buscador no sirvió: se quita
        for tabla in _tablas_de_siais(page, "tablas"):
            _tablas_de_siais(page, "largo", {"id": tabla["id"], "n": 100})
            _esperar_la_tabla(page, tabla["id"], 0)
            ahora = next(
                (x for x in _tablas_de_siais(page, "tablas") if x["id"] == tabla["id"]), tabla
            )
            paginas = min(int(ahora["paginas"] or 1), TOPE_DE_PAGINAS)
            for n in range(paginas):
                if n:
                    _tablas_de_siais(page, "pagina", {"id": tabla["id"], "n": n})
                    _esperar_la_tabla(page, tabla["id"], n)
                    if n % 5 == 0:
                        decir(f"   Buscando la {corta}: página {n + 1} de {paginas}…")
                if page.evaluate(_LA_FACTURA_A_LA_VISTA, corta):
                    return _para_la_foto(page, corta)
            if int(ahora["paginas"] or 1) > TOPE_DE_PAGINAS:
                decir(
                    f"   OJO: el reporte tiene {ahora['paginas']} páginas y se miraron "
                    f"{TOPE_DE_PAGINAS}. Ponga la fecha de la factura y vuelva a correr."
                )
        return False
    except Exception as e:  # noqa: BLE001
        decir(f"   OJO: no se pudo buscar la factura en la pantalla: {e}")
        return False


def _quitar_el_filtro(page: Any) -> None:
    """Las tablas quedan como estaban: la búsqueda, los renglones por página, las columnas
    y el tamaño de la letra. Con el filtro puesto, otra factura escogida después no
    mostraría sus renglones al robot."""
    try:
        _tablas_de_siais(page, "deshacer")
    except Exception as e:  # noqa: BLE001
        decir(f"   OJO: no se pudo dejar la tabla de SIAIS como estaba: {e}. Recargue la página.")


def solo_el_pantallazo(
    browser: Any, carpeta: Path, factura: str, que: str, segundos: float = 10
) -> list[tuple[Path, bool]]:
    """Un pantallazo de cada pestaña de SIAIS del Chrome del robot, con la factura a la
    vista. Es la evidencia de lo que ya se contestó (por ejemplo, «Reporte Glosas IPS» o
    «Respuesta Glosa → Individual» con la factura escogida). Devuelve (ruta, si se ve la
    factura); el que no la muestra lleva _SIN_LA_FACTURA en el nombre."""
    que = re.sub(r"[^A-Za-z0-9_-]+", "_", que).strip("_") or "pantalla"
    corta = factura_corta(factura)
    pestanas = [
        pg
        for ctx in browser.contexts
        for pg in ctx.pages
        if "siais.fiduprevisora" in (pg.url or "")
    ]
    hechos = []
    for pg in pestanas:
        se_ve = _poner_la_factura_a_la_vista(pg, corta, segundos)
        nombre = f"{factura}_{que}_{datetime.now():%Y%m%d_%H%M}" + (
            "" if se_ve else "_SIN_LA_FACTURA"
        )
        ruta = pantallazo(pg, carpeta, nombre)
        _quitar_el_filtro(pg)
        if ruta:
            hechos.append((ruta, se_ve))
    return hechos


def decir_la_evidencia(hechos: list[tuple[Path, bool]], factura: str) -> int:
    """Lo que dice el robot de los pantallazos de --pantallazo. 1 si ninguno muestra la
    factura: no sirven como evidencia (G-30)."""
    if not hechos:
        decir("ERROR: el Chrome del robot no tiene SIAIS abierto: no se tomó nada.")
        return 1
    for ruta, se_ve in hechos:
        decir(f"  Pantallazo: {ruta}" + ("" if se_ve else "   ← NO MUESTRA LA FACTURA"))
    if not any(se_ve for _r, se_ve in hechos):
        decir(
            f"  NO SIRVE COMO EVIDENCIA: SIAIS no muestra la {factura_corta(factura)}. Abra "
            "«Respuesta Glosa → Individual» con la factura escogida, o filtre el reporte, y "
            "vuelva a tomarlo."
        )
        return 1
    return 0


# ── El informe ───────────────────────────────────────────────────────────────


def _imprimir_el_plan(factura: str, plan: Plan, aplicar: bool) -> None:
    decir("=" * ANCHO)
    decir(f"  SIAIS (PPL) · factura {factura}" + ("" if aplicar else " — ENSAYO, no se toca nada"))
    decir("=" * ANCHO)
    for p in plan.pasos:
        f = p.fila
        decir(f"- {f.codigo_glosa} · {_plata(f.valor_glosa or 0)} · {f.concepto[:44]}")
        if p.se_contesta:
            r = p.respuesta
            decir(f"    contesta con {r.codigo_respuesta} · {r.caracteres} caracteres")
        else:
            decir(f"    PARA REVISAR: {p.motivo}")
    for r in plan.sin_renglon_en_siais:
        decir(
            f"- {r.codigo_glosa} · {_plata(r.valor_glosa)}: está en el motor y no en SIAIS "
            "(¿ya contestado?)"
        )
    decir("-" * ANCHO)
    n = sum(1 for p in plan.pasos if p.se_contesta)
    decir(f"  Se contestan: {n} de {len(plan.pasos)} renglón(es) de SIAIS")


def _escribir_el_informe(carpeta: Path, factura: str, filas: list[dict]) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"SIAIS_{factura}_{datetime.now():%Y%m%d_%H%M}.csv"
    with ruta.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["codigo", "valor_glosa", "estado", "detalle", "caracteres", "pantallazo"],
            delimiter=";",
        )
        w.writeheader()
        w.writerows(filas)
    return ruta


def _renglon_del_informe(
    p: Paso, estado: str, detalle: str, pantallazo: Optional[Path] = None
) -> dict:
    return {
        "codigo": p.fila.codigo_glosa,
        "valor_glosa": p.fila.valor_glosa,
        "estado": estado,
        "detalle": detalle,
        "caracteres": p.respuesta.caracteres if p.respuesta else "",
        "pantallazo": str(pantallazo) if pantallazo else "",
    }


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Contesta en SIAIS (PPL) las glosas de una factura.")
    ap.add_argument("factura", help="la factura, como en el motor (HUS0000577048)")
    ap.add_argument("--glosa", type=int, default=None, help="la glosa del libro, si hay varias")
    ap.add_argument("--aplicar", action="store_true", help="contestar (sin esto, solo ensaya)")
    ap.add_argument("--max-renglones", type=int, default=0, help="piloto: 1. 0 = todos")
    ap.add_argument("--cdp", default=CDP_POR_DEFECTO, help="el Chrome de ABRIR_CHROME_SIAIS.cmd")
    ap.add_argument(
        "--espera-minutos",
        type=float,
        default=5,
        help="cuánto esperar a que el auditor entre a SIAIS y escoja la factura",
    )
    ap.add_argument(
        "--salida",
        type=Path,
        default=Path.home() / "Documents" / "PPL SIAIS",
        help="carpeta del PDF, del informe y de los pantallazos (fuera del repositorio)",
    )
    ap.add_argument(
        "--pantallazo",
        metavar="NOMBRE",
        default="",
        help="solo toma el pantallazo de lo que muestra SIAIS (por ejemplo «reporte»), sin tocar nada",
    )
    args = ap.parse_args(argv)
    factura = str(args.factura).strip().upper()
    if args.pantallazo:
        return _solo_la_evidencia(args, factura)

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        try:
            libro, respuestas = respuestas_del_motor(db, factura, args.glosa)
        except ValueError as e:
            decir(f"ERROR: {e}")
            return 2
        pdf = guardar_el_pdf(db, libro, args.salida) if args.aplicar else None
    finally:
        db.close()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        decir("ERROR: falta playwright en este PC.\n    py -m pip install playwright")
        return 2
    from radicador_comun import SesionNoDisponible, conectar_cdp

    informe: list[dict] = []
    with sync_playwright() as pw:
        try:
            browser = conectar_cdp(pw, args.cdp)
        except SesionNoDisponible as e:
            decir(
                f"ERROR: no encontré el Chrome del robot en {args.cdp}. Abra "
                "tools\\ABRIR_CHROME_SIAIS.cmd (sesión normal) y entre a SIAIS. "
                f"Detalle: {str(e).splitlines()[-1]}"
            )
            return 2
        try:
            page = pagina_de_siais(browser, factura, args.espera_minutos)
            page.set_default_timeout(30000)
            avisos: list[str] = []

            def _aviso(dialogo: Any) -> None:
                avisos.append(dialogo.message)
                dialogo.dismiss()

            page.on("dialog", _aviso)
            plan = emparejar(leer_la_tabla(page), respuestas, factura)
            _imprimir_el_plan(factura, plan, args.aplicar)
            for p in plan.pasos:
                if not p.se_contesta:
                    informe.append(_renglon_del_informe(p, "PARA REVISAR", p.motivo))
            if not args.aplicar:
                for p in plan.pasos:
                    if p.se_contesta:
                        informe.append(_renglon_del_informe(p, "ENSAYO", "se contestaría"))
                decir("  Para contestar: lo mismo con --aplicar (primero --max-renglones 1).")
                return 0

            hechos = 0
            con_evidencia = 0
            por_llave: dict[tuple, int] = {}
            tope = args.max_renglones or len(plan.pasos)
            while hechos < tope:
                filas = leer_la_tabla(page)
                plan = emparejar(filas, pendientes(respuestas, por_llave), factura)
                siguiente = next((p for p in plan.pasos if p.se_contesta), None)
                if siguiente is None:
                    break
                antes = sum(1 for f in filas if f.llave == siguiente.fila.llave)
                decir(
                    f"→ {siguiente.fila.codigo_glosa} · {_plata(siguiente.fila.valor_glosa or 0)}: contestando…"
                )
                dijo, cierre = contestar(page, siguiente, factura, pdf, avisos, args.salida)
                hechos += 1
                por_llave[siguiente.fila.llave] = por_llave.get(siguiente.fila.llave, 0) + 1
                if cierre:
                    con_evidencia += 1
                informe.append(_renglon_del_informe(siguiente, "RESPONDIDA", dijo, cierre))
                decir(f"   {dijo}")
                decir(
                    f"   Pantallazo: {cierre.name}"
                    if cierre
                    else "   SIN EVIDENCIA: no quedó el pantallazo de cierre"
                )
                despues = sum(1 for f in leer_la_tabla(page) if f.llave == siguiente.fila.llave)
                if despues >= antes:
                    raise SinSiais(
                        "SIAIS sigue mostrando el renglón que se acaba de contestar. Revise en "
                        "«Reporte Glosas IPS» cómo quedó antes de volver a correr: así no se "
                        "contesta dos veces."
                    )
            decir("=" * ANCHO)
            decir(f"  Contestados: {hechos} · con pantallazo de cierre: {con_evidencia}")
            if con_evidencia < hechos:
                decir(
                    f"  SIN EVIDENCIA: {hechos - con_evidencia}. Tome el pantallazo de "
                    "«Reporte Glosas IPS» con --pantallazo reporte (G-30)."
                )
        except SinSiais as e:
            decir(f"PARÓ: {e}")
            informe.append({"codigo": "", "valor_glosa": "", "estado": "PARÓ", "detalle": str(e)})
            return 1
        finally:
            ruta = _escribir_el_informe(args.salida, factura, informe)
            decir(f"  Informe: {ruta}")
            if pdf:
                decir(f"  PDF adjunto: {pdf}")
    return 0


def _solo_la_evidencia(args: Any, factura: str) -> int:
    """--pantallazo: un pantallazo de lo que muestra SIAIS, sin tocar nada."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        decir("ERROR: falta playwright en este PC.\n    py -m pip install playwright")
        return 2
    from radicador_comun import SesionNoDisponible, conectar_cdp

    with sync_playwright() as pw:
        try:
            browser = conectar_cdp(pw, args.cdp)
        except SesionNoDisponible as e:
            decir(
                f"ERROR: no encontré el Chrome del robot en {args.cdp}. Abra "
                "tools\\ABRIR_CHROME_SIAIS.cmd (sesión normal) y entre a SIAIS. "
                f"Detalle: {str(e).splitlines()[-1]}"
            )
            return 2
        hechos = solo_el_pantallazo(browser, args.salida, factura, args.pantallazo)
    return decir_la_evidencia(hechos, factura)


if __name__ == "__main__":
    sys.exit(main())
