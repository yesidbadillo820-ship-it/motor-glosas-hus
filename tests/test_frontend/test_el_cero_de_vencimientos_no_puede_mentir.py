"""«0 próximas a vencer» cuando en realidad no se pudo preguntar.

31-08-2026, tercera idea del repaso de diseño — y la que más cuesta de todas.

La pantalla de inicio pide las alertas con `.catch(()=>null)`, así que si la
consulta falla llega `null`. Y el código igual escribía **0** en la tarjeta
«Próximas a vencer» y pintaba el pill **verde** de «✓ sin glosas próximas a
vencer».

Eso no es cierto. No es que no haya ninguna: es que **no se pudo preguntar**.

Y aquí la diferencia cuesta plata. Una glosa que no se contesta dentro del
plazo **se da por aceptada** (Art. 57 de la Ley 1438 de 2011). El auditor abre
el motor por la mañana, ve un cero tranquilizador en verde, y se dedica a otra
cosa mientras el plazo corre.

El propio archivo ya lo tenía escrito desde agosto: *«El caso que lo decidió es
la tarjeta de vencimientos: si falla, no aparece, y el auditor no se entera de
que había glosas por vencerse»*. Se puso un aviso flotante — pero ese aviso se
va en cinco segundos y **el número falso se queda en pantalla**.

Ahora: cuando no se sabe, se dice que no se sabe.

Lo mismo con el pill de contratos: sin respuesta, «0 contratos cargados» es
igual de falso.

Comprobado corriendo en node los tres casos, no solo leyendo el código:

    consulta falla   → «—» + «no se pudo consultar» + pill ámbar
    responde vacía   → «0» + «en 5 días» + pill verde
    responde con 3   → «3» + «1 ya vencida» + pill rojo

19-10-2026. Las cuatro tarjetas de la derecha de Analizar ya no existen (lo
mismo está en Tablero, Mi día y Vencimientos). Queda una sola línea debajo
del saludo, que pregunta a `/alertas/vencimientos`, la misma fuente de la
pantalla Vencimientos. La regla sigue igual y ahora se prueba CORRIENDO la
función con Node: la tarjeta vieja preguntaba `Array.isArray(alertas.alertas)`
y `/glosas/alertas` devuelve una lista suelta, así que decía «no se pudo
consultar» aunque el servidor contestara bien, y la prueba, que solo leía el
texto, no lo vio.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = (Path(__file__).resolve().parents[2] / "static" / "index.html").read_text(encoding="utf-8")


def _linea(datos, tmp_path: Path) -> dict:
    """Corre `paVencimientosHTML` en Node con lo que contestó el servidor."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    i = HTML.index("function paVencimientosHTML(d){")
    funcion = HTML[i : HTML.index("\n}\n", i) + 3]
    guion = tmp_path / "vence.js"
    guion.write_text(
        funcion
        + "\nprocess.stdout.write(JSON.stringify(paVencimientosHTML("
        + json.dumps(datos)
        + ")));\n",
        encoding="utf-8",
    )
    r = subprocess.run(["node", str(guion)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _conteos(**k) -> dict:
    base = {"VENCIDA": 0, "CRITICA": 0, "ALTA": 0, "PREVENTIVO": 0}
    base.update(k)
    return {"conteos": base, "umbrales": {"preventivo": 10, "alta": 5, "critica": 2}}


class TestCuandoNoSeSabeSeDiceQueNoSeSabe:
    def test_sin_respuesta_no_dice_ninguna(self, tmp_path):
        v = _linea(None, tmp_path)
        assert "No se pudo revisar" in v["html"]
        assert "Ninguna" not in v["html"]

    def test_sin_respuesta_avisa_en_ambar_y_deja_reintentar(self, tmp_path):
        v = _linea(None, tmp_path)
        assert v["clase"] == "pa-vence-ambar"
        # Desde el #1534 (CSP) el botón va por data-pa-accion; csp-analizar.js
        # llama a paVencimientos().
        assert 'data-pa-accion="venc-reintentar"' in v["html"]
        csp = (Path(__file__).resolve().parents[2] / "static" / "csp-analizar.js").read_text(
            encoding="utf-8"
        )
        assert "'venc-reintentar': function () {\n      paVencimientos();" in csp

    def test_la_falla_de_red_llega_como_sin_respuesta(self):
        cuerpo = HTML.split("async function paVencimientos(){", 1)[1].split("\n}\n", 1)[0]
        assert "catch(e){ datos = null; }" in cuerpo


class TestElVerdeEsUnaAfirmacion:
    def test_solo_dice_ninguna_cuando_de_verdad_pregunto(self, tmp_path):
        v = _linea(_conteos(), tmp_path)
        assert v["clase"] == "pa-vence-bien"
        assert "Ninguna glosa por vencer" in v["html"]


class TestNoSeRompioLoQueYaFuncionaba:
    def test_las_ya_vencidas_se_cuentan_aparte_y_en_rojo(self, tmp_path):
        """No es lo mismo «vence pronto» que «ya se venció»: decirle al gestor
        que algo vence pronto cuando el plazo ya pasó es tranquilizarlo al
        revés."""
        v = _linea(_conteos(VENCIDA=1, CRITICA=2), tmp_path)
        assert v["clase"] == "pa-vence-rojo"
        assert "<b>1</b> glosa con el plazo ya vencido" in v["html"]
        assert "<b>2</b> vencen en 2 días o menos" in v["html"]

    def test_las_criticas_van_en_rojo_antes_de_vencerse(self, tmp_path):
        v = _linea(_conteos(CRITICA=1), tmp_path)
        assert v["clase"] == "pa-vence-rojo"
        assert "<b>1</b> glosa vence en 2 días o menos" in v["html"]

    def test_lo_que_vence_pronto_va_en_ambar(self, tmp_path):
        v = _linea(_conteos(ALTA=2, PREVENTIVO=1), tmp_path)
        assert v["clase"] == "pa-vence-ambar"
        assert "<b>3</b> glosas vencen en los próximos 10 días" in v["html"]

    def test_quien_no_puede_ver_vencimientos_no_ve_la_linea(self):
        """El lector (VIEWER) no tiene /alertas/vencimientos: se le esconde la
        línea en vez de decirle que falló."""
        cuerpo = HTML.split("async function paVencimientos(){", 1)[1].split("\n}\n", 1)[0]
        assert "r.status === 401 || r.status === 403" in cuerpo
