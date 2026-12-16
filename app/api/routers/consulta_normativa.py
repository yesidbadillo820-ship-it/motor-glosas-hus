"""La biblioteca de normas de la pantalla «Tarifas y normas».

  POST /consulta-normativa                    busca en las normas del motor.
  GET  /consulta-normativa/normas             la lista de todas.
  GET  /consulta-normativa/normas/export.json el archivo completo, para descargar.

11-11-2026 (P-119). Aquí vivía una lista de 132 entradas sin verificar contra
la fuente oficial. Se retiró: la biblioteca busca ahora en las mismas normas
que usa el escrito de una glosa (`app/services/normativa_completa.py`), y la
lógica está en `app/services/biblioteca_normas.py`. Esta ruta solo recibe,
valida y responde.

Es de solo lectura: la usa cualquier usuario que haya entrado, también el de
solo consulta (antes «Consultar» le contestaba «Error 403»).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.deps import get_usuario_actual
from app.models.db import UsuarioRecord
from app.services import biblioteca_normas
from app.core.rate_limit import tope_por_minuto

router = APIRouter(prefix="/consulta-normativa", tags=["consulta-normativa"])


class ConsultaNormativaInput(BaseModel):
    pregunta: str = Field("", max_length=600)
    limite: Optional[int] = Field(8, ge=1, le=25)


class ResultadoDeLaBiblioteca(BaseModel):
    clave: str
    norma: str
    grupo: str = ""
    articulo: Optional[str] = None
    articulo_rotulo: str = ""
    titulo: str = ""
    de_que_trata: str = ""
    texto: str = ""
    texto_es_literal: bool = False
    aplicacion: str = ""
    notas: str = ""
    verificada: str = ""
    num_articulos: int = 0
    # True, False, o None cuando no aplica (una sentencia, un artículo de un
    # código) o el motor no lo tiene confirmado.
    vigente: Optional[bool] = None
    estado: str = ""
    derogada: str = ""
    score: int = 0


class RespuestaDeLaBiblioteca(BaseModel):
    resultados: list[ResultadoDeLaBiblioteca]
    total_encontrados: int
    pregunta: str
    nota: str = ""
    aviso: str = ""


class NormaDelIndice(BaseModel):
    clave: str
    nombre: str
    titulo: str = ""
    grupo: str = ""
    vigente: Optional[bool] = None
    estado: str = ""
    derogada: str = ""
    num_articulos: int = 0


class IndiceDeNormas(BaseModel):
    total: int
    con_articulos: int
    articulos: int
    no_vigentes: int
    normas: list[NormaDelIndice]
    aviso: str = ""


def _aviso() -> str:
    """Qué es esta biblioteca y qué no, con la cuenta de lo que tiene."""
    r = biblioteca_normas.resumen()
    return (
        f"Son las normas que usa el motor al contestar una glosa: {r['normas']} normas y "
        f"{r['articulos']} artículos con su texto. Lo que el motor no tiene cargado no "
        "sale aquí: si falta una norma, pídala para que se verifique y se cargue."
    )


@router.post("", response_model=RespuestaDeLaBiblioteca)
def consultar_biblioteca(
    data: ConsultaNormativaInput,
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Lo que el motor tiene para contestar una pregunta sobre normas."""
    pregunta = (data.pregunta or "").strip()
    hallado = biblioteca_normas.buscar(pregunta, data.limite or 8)
    return {
        "resultados": hallado["resultados"],
        "total_encontrados": len(hallado["resultados"]),
        "pregunta": pregunta,
        "nota": hallado["nota"],
        "aviso": _aviso(),
    }


@router.get("/normas", response_model=IndiceDeNormas)
def listar_normas(
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """Todas las normas que tiene el motor, por nombre."""
    normas = biblioteca_normas.listar()
    r = biblioteca_normas.resumen()
    return {
        "total": len(normas),
        "con_articulos": sum(1 for n in normas if n["num_articulos"]),
        "articulos": r["articulos"],
        "no_vigentes": r["no_vigentes"],
        "normas": normas,
        "aviso": _aviso(),
    }


@router.get("/normas/export.json", dependencies=[Depends(tope_por_minuto("10/minute"))])
def exportar_normas(
    current_user: UsuarioRecord = Depends(get_usuario_actual),
):
    """El contenido completo de la biblioteca, en un archivo para descargar."""
    normas = biblioteca_normas.para_exportar()
    payload = {
        "metadata": {
            "exportado_en": datetime.now(timezone.utc).isoformat(),
            "exportado_por": current_user.email,
            "total_normas": len(normas),
            "sistema": "Motor Glosas HUS",
            "fuente": "Las normas que usa el motor al contestar una glosa "
            "(app/services/normativa_completa.py).",
        },
        "normas": normas,
    }
    return Response(
        content=json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=normas-hus.json"},
    )
