"""Qué pagadores se pueden encolar, y con qué bot — declarado como dato.

EL PROBLEMA. `lotes_service.PAGADORES_SOPORTADOS` era el conjunto literal
`{"COOSALUD"}`, el parser del Excel estaba llamado por su nombre en el
servicio, y `agente_lotes.BOTS_POR_TIPO` mapeaba a mano un solo tipo de
tarea. Los bots de SIMED, SAVIA, EMSSANAR, VCO, FOMAG y MUTUAL SER ya viven
en `tools/`: funcionan, y ninguno se podía encolar. Habilitar uno exigía
tocar tres archivos distintos y desplegar.

LA FORMA. Cada pagador es una ficha: cómo se llama en la pantalla, qué bot lo
atiende, qué hoja trae su Excel por defecto y cómo se lee ese Excel. Habilitar
el pagador número ocho es agregar una ficha — no tocar el servicio, ni el
agente, ni la pantalla.

LO QUE HAY QUE NORMALIZAR. Cada bot lee su Excel a su manera y devuelve una
forma distinta: COOSALUD entrega `{factura: {grupos, calidad}}` y SIMED
`{factura: [objeciones]}`. La ficha declara cómo pasar de esa forma a la que
el lote necesita — cuántas facturas, cuántas glosas, cuántas de calidad y si
alguna exige soporte—, y el servicio de lotes deja de saber de pagadores.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"


@dataclass(frozen=True)
class FacturaLote:
    """Una factura del lote, ya en la forma que el lote necesita."""

    grupos: int
    glosas: int
    calidad: int
    requiere_soporte: bool


@dataclass(frozen=True)
class PerfilLote:
    """Un pagador que se puede encolar."""

    pagador: str
    nombre: str  # cómo se lee en la pantalla
    bot: str  # archivo de `tools/` que lo atiende
    modulo: str  # módulo que sabe leer su Excel
    hoja_por_defecto: str = ""
    # Cuando el lector no usa la hoja que manda la pantalla, cuál abre él, dicho
    # para el aviso de «hoja en blanco» (revisión en contra del 24-10-2026).
    hoja_que_lee: str = ""
    soporta_calidad: bool = False
    # Qué dice la pantalla sobre este pagador, para que el auditor sepa qué
    # archivo tiene que subir sin preguntarle a nadie.
    ayuda: str = ""
    # Cómo se lee su Excel y cómo se normaliza. Recibe (ruta, hoja,
    # incluir_calidad) y devuelve {factura: FacturaLote}.
    leer: Callable[[Path, str, bool], dict[str, FacturaLote]] = None

    @property
    def tarea(self) -> str:
        """El tipo de tarea que consume el agente: `RESPONDER_<PAGADOR>`."""
        return f"RESPONDER_{self.pagador}"

    def como_dict(self) -> dict[str, Any]:
        return {
            "pagador": self.pagador,
            "nombre": self.nombre,
            "hoja_por_defecto": self.hoja_por_defecto,
            "soporta_calidad": self.soporta_calidad,
            "ayuda": self.ayuda,
            "tarea": self.tarea,
        }


def _importar(modulo: str):
    """Importa la herramienta de `tools/` sin dejar `sys.path` sucio."""
    import importlib

    ruta = str(_TOOLS)
    agregado = ruta not in sys.path
    if agregado:
        sys.path.insert(0, ruta)
    try:
        return importlib.import_module(modulo)
    finally:
        if agregado and ruta in sys.path:
            sys.path.remove(ruta)


def _leer_coosalud(ruta: Path, hoja: str, incluir_calidad: bool) -> dict[str, FacturaLote]:
    """`{factura: {"grupos": [...], "calidad": N}}` → forma del lote."""
    mod = _importar("responder_glosas_coosalud")
    crudo = mod.leer_excel(ruta, hoja, incluir_calidad=incluir_calidad)
    return {
        factura: FacturaLote(
            grupos=len(info["grupos"]),
            glosas=sum(len(g["ids"]) for g in info["grupos"]),
            calidad=info.get("calidad", 0),
            requiere_soporte=any(g.get("es_soporte") for g in info["grupos"]),
        )
        for factura, info in crudo.items()
    }


def _leer_simed(ruta: Path, hoja: str, incluir_calidad: bool) -> dict[str, FacturaLote]:
    """`{factura: [objeción, …]}` → forma del lote.

    SIMED no separa glosas de calidad: su Excel es la respuesta ya redactada,
    una fila por objeción. Cada objeción es su propio grupo.
    """
    mod = _importar("responder_glosas_simed")
    crudo = mod.leer_excel_respuestas(ruta)
    # La factura va como la escribe el robot en su reporte —la del Excel,
    # `objeciones[0]["factura"]`— y no la corta con la que agrupa (HUS0000452150
    # → 452150). Con la corta, el reporte no casaba con ninguna factura del
    # lote: el lote quedaba con la corta en PENDIENTE y una fila nueva con la
    # larga (07-10-2026).
    return {
        objeciones[0]["factura"]: FacturaLote(
            grupos=len(objeciones),
            glosas=len(objeciones),
            calidad=0,
            # Por el lote solo viaja el Excel: el robot va con
            # `--sin-soportes` y no adjunta los PDF de trámite (ver
            # `agente_lotes._comando_simed`). La pantalla lo dice en la ayuda.
            # (Hasta el 07-10-2026 este comentario decía que los soportes se
            # cargaban aparte con `cargar_soportes_simed`, pero ese robot es el
            # de las notas crédito, no el de las glosas.)
            requiere_soporte=False,
        )
        for objeciones in crudo.values()
    }


# ─── El registro ──────────────────────────────────────────────────────────
# Habilitar un pagador es agregar una ficha acá.

PERFILES: tuple[PerfilLote, ...] = (
    PerfilLote(
        pagador="COOSALUD",
        nombre="COOSALUD",
        bot="responder_glosas_coosalud.py",
        modulo="responder_glosas_coosalud",
        # La pantalla pide la hoja solo si el perfil trae una: el robot de
        # COOSALUD la necesita; el de SIMED lee la suya solo.
        hoja_por_defecto="BASE",
        soporta_calidad=True,
        ayuda=(
            "Suba el Excel consolidado de COOSALUD. Las glosas de CALIDAD "
            "(pertinencia) quedan fuera, salvo que marque la casilla."
        ),
        leer=_leer_coosalud,
    ),
    PerfilLote(
        pagador="SIMED",
        nombre="SIMED · Dispensario Médico",
        bot="responder_glosas_simed.py",
        modulo="responder_glosas_simed",
        hoja_por_defecto="",
        hoja_que_lee="«Respuestas Glosa» (o, si no la hay, la que quedó abierta al guardar el Excel)",
        soporta_calidad=False,
        ayuda=(
            "Suba el Excel de respuestas del Dispensario: una fila por objeción, "
            "con la factura, el número y el texto de la respuesta ya redactado. "
            "Por aquí el robot carga solo el texto y la fecha: NO adjunta los PDF "
            "de trámite. Si la respuesta debe llevarlos, cárguela como siempre, "
            "con la carpeta de soportes."
        ),
        leer=_leer_simed,
    ),
)

_POR_PAGADOR = {p.pagador: p for p in PERFILES}


def pagadores() -> list[str]:
    return sorted(_POR_PAGADOR)


def obtener(pagador: str) -> PerfilLote | None:
    return _POR_PAGADOR.get((pagador or "").strip().upper())


def catalogo() -> list[dict[str, Any]]:
    """Lo que la pantalla necesita para ofrecer los pagadores encolables."""
    return [p.como_dict() for p in PERFILES]


def bots_por_tarea() -> dict[str, str]:
    """`{RESPONDER_SIMED: responder_glosas_simed.py}` — lo que usa el agente.

    Sale del mismo registro que la pantalla, así que un pagador nuevo no puede
    quedar ofrecido en la aplicación y sin bot en el agente.
    """
    return {p.tarea: p.bot for p in PERFILES}
