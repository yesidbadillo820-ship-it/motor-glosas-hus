"""«LO DECIDE EL AUDITOR» no sale del hospital (13-11-2026).

Prueba y error de «Analizar glosa» a fondo, la segunda. Por primera vez se pasaron por la
pantalla escritos que escribió la IA de verdad: los 16 de la quinta corrida de la batería
«al límite» (`escritos_de_la_bateria_al_limite_5.py`), con una IA de mentira que los
devolvía tal cual, sin gastar nada.

El caso L011 (COOSALUD, TA0801, $ 3.842.000) salió «LISTO — ANTES DE RADICAR, COMPLETE».
En pantalla, debajo del escrito, venían dos recuadros para el auditor:

    ⚠ DIFERENCIA DE CANTIDADES SEÑALADA: LO DECIDE EL AUDITOR
    ⚠ LO OBJETADO SUPERA LA TARIFA DE REFERENCIA: LO DECIDE EL AUDITOR
      «…esa cifra le da la razón a la entidad en parte. Decida cuánto se defiende;
       si acepta una parte, escríbala en «Valor aceptado» y vuelva a analizar. El motor
       no recomienda defender el 100 %.»

Los dos llegaban **al PDF radicable**, debajo de la firma del hospital, y a «Copiar texto»,
que dice «Quedó copiado solo el escrito». También al Excel radicable y al texto del
Formato DGH, que pasan por el mismo limpiador.

La causa: el limpiador (`app/utils/html_a_texto.py`) quita los recuadros por su título,
uno por uno. La lista se puso al día por última vez el 08-10, con «COBRO DOBLE SEÑALADO»
y «LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD». Después se agregaron cuatro de la misma
familia sin anotarlos: «DIFERENCIA DE CANTIDADES SEÑALADA» y «LO OBJETADO SUPERA LA
TARIFA DE REFERENCIA» (09-10), el de la ARL «… NO SE RELACIONA CON …» (14-10) y «LA TARIFA
DEPENDE DE LA FECHA DEL SERVICIO» (11-11). Ahora sale la familia entera, por el apellido
que todos comparten. Un recuadro nuevo de esa familia sale solo, sin acordarse de nada.

Se cuidan las dos orillas: en pantalla el recuadro sigue saliendo, porque es justo lo que
el auditor tiene que decidir antes de radicar.
"""

from __future__ import annotations

import ast
import io
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pdfplumber
import pytest

from app.services.dictamen_pdf import generar_pdf_dictamen
from app.services.excel_radicable import _texto_para_la_entidad
from app.services.exportar_dgh import limpiar_dictamen_para_dgh
from app.services.hecho_sin_historia_clinica import aviso_lo_decide_el_auditor
from app.utils.html_a_texto import (
    dictamen_a_texto_plano,
    escrito_para_la_entidad,
    quitar_cuadros_de_trabajo,
)

RAIZ = Path(__file__).resolve().parents[2]

ESCRITO = (
    '<div style="white-space:pre-wrap;font-size:13px;">ESE HUS NO ACEPTA LA GLOSA TA0801 '
    "POR CONCEPTO DE DIFERENCIA DE VALORES, INTERPUESTA POR COOSALUD. LA ENTIDAD NO "
    "IDENTIFICA LA CLÁUSULA NI EL ANEXO DONDE CONSTARÍA EL TOPE QUE ALEGA. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA.</div>"
)

# Lo que nunca debe leer la entidad: el apellido de la familia, la frase con que el
# motor le dice al auditor que no defienda todo, y las instrucciones de la pantalla.
LO_QUE_NO_SALE = (
    "LO DECIDE EL AUDITOR",
    "NO RECOMIENDA DEFENDER",
    "VUELVA A ANALIZAR",
)


def _recuadro(titulo: str) -> str:
    """Un recuadro como los que arma el motor (glosa_service, 23400-24140)."""
    return (
        '<div style="background:#fef3c7;border-left:4px solid #d97706;'
        'padding:16px;margin:15px 0;border-radius:8px;">'
        f'<h4 style="color:#92400e;margin:0 0 8px 0;">{titulo}</h4>'
        '<p style="font-size:13px;line-height:1.7;color:#78350f;margin:0;">'
        "Si la glosa es de una sola unidad, esa cifra le da la razón a la entidad en parte. "
        "Decida cuánto se defiende; si acepta una parte, escríbala en «Valor aceptado» y "
        "vuelva a analizar. El motor no recomienda defender el 100 %.</p></div>"
    )


def _titulos_en_el_codigo() -> list[str]:
    """Los títulos «…: LO DECIDE EL AUDITOR» que arma el motor, leídos del código.

    Los literales pegados uno al lado del otro llegan juntos al árbol de Python, así que
    el título sale entero aunque en el archivo esté partido en dos renglones."""
    titulos: set[str] = set()
    for ruta in sorted((RAIZ / "app").rglob("*.py")):
        fuente = ruta.read_text(encoding="utf-8")
        if "LO DECIDE EL AUDITOR" not in fuente:
            continue
        for nodo in ast.walk(ast.parse(fuente)):
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
                texto = nodo.value
            elif isinstance(nodo, ast.JoinedStr):
                texto = "".join(
                    v.value if isinstance(v, ast.Constant) else "{}" for v in nodo.values
                )
            else:
                continue
            for m in re.finditer(r"<h4[^>]*>([^<]*LO DECIDE EL AUDITOR)</h4>", texto):
                titulos.add(m.group(1).strip())
    return sorted(titulos)


TITULOS_DEL_CODIGO = _titulos_en_el_codigo()


def _recuadro_de_la_arl() -> str:
    """El de la ARL se arma con una función (R-03, 14-10-2026): el de verdad."""
    return aviso_lo_decide_el_auditor(
        "LA EPS NO RECONOCE EL SERVICIO PORQUE LA FRACTURA NO SE RELACIONA CON EL ACCIDENTE",
        eps="POSITIVA",
        codigo="PE0101",
    )


TODOS = [_recuadro(t) for t in TITULOS_DEL_CODIGO] + [
    _recuadro_de_la_arl(),
    # Uno que todavía no existe: la familia sale por el apellido.
    _recuadro("⚠ CUALQUIER AVISO NUEVO DE ESTA FAMILIA: LO DECIDE EL AUDITOR"),
]


def _glosa(dictamen: str):
    return SimpleNamespace(
        id=7935,
        factura="HUS0000996011",
        eps="COOSALUD",
        tercero_nombre=None,
        eps_codigo=None,
        codigo_glosa="TA0801",
        valor_objetado=3_842_000.0,
        codigo_respuesta="RE9901",
        paciente="",
        numero_radicado=None,
        modelo_ia="groq/openai/gpt-oss-120b",
        dictamen=dictamen,
    )


def _texto_pdf(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        return "\n".join(p.extract_text() or "" for p in doc.pages)


def _sin_lo_del_auditor(texto: str) -> list[str]:
    llano = " ".join(str(texto or "").upper().split())
    return [frase for frase in LO_QUE_NO_SALE if frase in llano]


class TestLaFamiliaEnElCodigo:
    def test_el_motor_arma_por_lo_menos_estos_cinco(self):
        """Si un título cambia, esta lista se pone al día; el limpiador no."""
        esperados = {
            "⚠ COBRO DOBLE SEÑALADO: LO DECIDE EL AUDITOR",
            "⚠ DIFERENCIA DE CANTIDADES SEÑALADA: LO DECIDE EL AUDITOR",
            "⚠ LA CUENTA DE LA TARIFA FAVORECE A LA ENTIDAD: LO DECIDE EL AUDITOR",
            "⚠ LO OBJETADO SUPERA LA TARIFA DE REFERENCIA: LO DECIDE EL AUDITOR",
            "⚠ LA TARIFA DEPENDE DE LA FECHA DEL SERVICIO: LO DECIDE EL AUDITOR",
        }
        assert esperados <= set(TITULOS_DEL_CODIGO), TITULOS_DEL_CODIGO

    def test_el_de_la_arl_es_de_la_familia(self):
        assert "LO DECIDE EL AUDITOR</h4>" in _recuadro_de_la_arl()


class TestNoLlegaAlPapel:
    @pytest.mark.parametrize("recuadro", TODOS, ids=lambda r: re.sub(r"<[^>]+>", "", r)[:60])
    def test_el_limpiador_se_lleva_el_recuadro_y_deja_el_escrito(self, recuadro):
        limpio = quitar_cuadros_de_trabajo(ESCRITO + recuadro)
        assert not _sin_lo_del_auditor(re.sub(r"<[^>]+>", " ", limpio))
        assert limpio.strip() == ESCRITO

    def test_tampoco_si_el_recuadro_va_antes_del_escrito(self):
        limpio = quitar_cuadros_de_trabajo(TODOS[0] + ESCRITO + TODOS[1])
        assert limpio.strip() == ESCRITO

    def test_ni_al_pdf_radicable(self):
        texto = _texto_pdf(generar_pdf_dictamen(_glosa(ESCRITO + "".join(TODOS))))
        assert not _sin_lo_del_auditor(texto), texto[-800:]
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in " ".join(texto.split())

    def test_ni_a_copiar_texto(self):
        texto = escrito_para_la_entidad(ESCRITO + "".join(TODOS))
        assert not _sin_lo_del_auditor(texto)
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in texto

    def test_ni_al_excel_radicable(self):
        texto = _texto_para_la_entidad(ESCRITO + "".join(TODOS))
        assert not _sin_lo_del_auditor(texto)
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in texto

    def test_ni_al_formato_dgh(self):
        html = ESCRITO + "".join(TODOS)
        texto = limpiar_dictamen_para_dgh(html, _glosa(html))
        assert not _sin_lo_del_auditor(texto)
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in texto


class TestEnPantallaSigueSaliendo:
    def test_el_auditor_lo_sigue_viendo(self):
        """La pantalla pinta el dictamen tal cual: ahí el recuadro es lo que decide."""
        texto = dictamen_a_texto_plano(ESCRITO + "".join(TODOS))
        assert "LO DECIDE EL AUDITOR" in texto

    def test_el_escrito_que_lo_nombra_no_se_borra(self):
        """Si la IA escribiera esas palabras dentro del escrito, el escrito se queda: un
        bloque que trae el escrito nunca se borra entero."""
        escrito = ESCRITO.replace("SE SOLICITA", "LO DECIDE EL AUDITOR DE LA ENTIDAD. SE SOLICITA")
        assert quitar_cuadros_de_trabajo(escrito).strip() == escrito


# ═══════════════════════════════════════════════════════════════════════
#  De punta a punta, con el escrito real de L011 (quinta corrida, 13-11-2026)
# ═══════════════════════════════════════════════════════════════════════


def _caso(cid: str) -> dict:
    # 30-11-2026: las respuestas de la IA de estas pruebas se grabaron con los casos de la
    # batería como era antes de la malla del 18-11-2026 (la copia fija de abajo). La de
    # `tools/` se volvió a generar con la malla nueva y sus casos cambiaron.
    casos = json.loads(
        (RAIZ / "tests" / "test_services" / "bateria_ia_casos_5_grabada.json").read_text(
            encoding="utf-8"
        )
    )
    return next(c for c in casos["casos"] if c["id"] == cid)


@pytest.fixture
def l011(monkeypatch):
    from tests.test_services.escritos_de_la_bateria_al_limite_5 import ESCRITOS
    from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _motor

    c = _caso("L011")
    r, _recibido = _motor(
        monkeypatch,
        c["glosa"],
        [ESCRITOS["L011"]],
        eps=c["eps"],
        fecha_radicacion=c["fecha_radicacion"],
    )
    return r


class TestConElEscritoRealDeL011:
    def test_en_pantalla_el_auditor_ve_la_diferencia_de_cantidades(self, l011):
        assert "DIFERENCIA DE CANTIDADES SEÑALADA: LO DECIDE EL AUDITOR" in l011.dictamen

    def test_lo_que_se_copia_y_lo_que_se_imprime_no_lo_lleva(self, l011):
        copiado = escrito_para_la_entidad(l011.dictamen)
        assert not _sin_lo_del_auditor(copiado), copiado[-600:]
        assert "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA" in copiado
        papel = _texto_pdf(generar_pdf_dictamen(_glosa(l011.dictamen)))
        assert not _sin_lo_del_auditor(papel), papel[-600:]
