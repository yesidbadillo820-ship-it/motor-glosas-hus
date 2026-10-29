"""La vista previa del envío dice bien qué va a pasar al cargarlo de nuevo.

29-10-2026. Revisión del cambio «el envío del ADRES no tiene tope de cargas»
(Yesid, con 60 envíos del ADRES: «no me deja cargarlas mas de 3 veces y
necesito cargalas nuevamente»). Dos avisos de `previewEnvio` decían otra cosa
de lo que hace la carga:

· una recarga que trae una factura que facturación agregó al envío decía
  «cargarlo aquí no moverá ninguna factura», y la carga sí la escribe;
· un envío que trae facturas del ADRES y de otra entidad decía «máximo 3» sin
  decir por qué, si el del ADRES ya no tiene tope.

Se corre la función REAL de la página con node, con la respuesta del servidor
inventada.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
TEXTO = (RAIZ / "static" / "preauditoria.html").read_text(encoding="utf-8")


def _fuente_de(nombre: str) -> str:
    m = re.search(r"(?:async )?function " + nombre + r"\([^)]*\)\s*\{", TEXTO)
    assert m, f"no existe la función {nombre}"
    fin = re.search(r"\n\}\n", TEXTO[m.end() :])
    assert fin, f"no se encontró el cierre de {nombre}"
    return TEXTO[m.start() : m.end() + fin.end()]


def _esc() -> str:
    m = re.search(r"^function esc\(t\)\{.*\}$", TEXTO, re.M)
    assert m, "no existe la función esc"
    return m.group(0)


def _aviso(respuesta: dict) -> str:
    """Lo que la vista previa le muestra al auditor con esa respuesta."""
    if not shutil.which("node"):  # pragma: no cover
        pytest.skip("node no está instalado en este entorno")
    base = {
        "existe_en_fuente": True,
        "ya_cargado": False,
        "oficios_donde_cargado": ["FHUS-1"],
        "max_cargas_envio": 3,
        "sin_tope_de_cargas": False,
        "facturas_de_otra_entidad": [],
        "total_en_fuente": 1,
        "nuevas": 0,
        "reingresos": 0,
        "reingresos_adres": 0,
        "ya_radicadas": 0,
        "facturas": [],
    }
    base.update(respuesta)
    guion = "\n".join(
        [
            _esc(),
            "var msg={innerHTML:''};",
            "var document={getElementById:function(i){"
            " return i==='env-num'?{value:'229304'}:msg; }};",
            "async function api(){ return %s; }" % json.dumps(base, ensure_ascii=False),
            _fuente_de("previewEnvio"),
            "previewEnvio(1).then(function(){ console.log(JSON.stringify(msg.innerHTML)); });",
        ]
    )
    r = subprocess.run(
        ["node", "-e", guion], capture_output=True, text=True, timeout=30, encoding="utf-8"
    )
    assert r.returncode == 0, f"la función falló:\n{r.stderr[:600]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_una_recarga_con_una_factura_nueva_no_dice_que_no_mueve_nada():
    aviso = _aviso({"veces_cargado": 1, "nuevas": 1, "sin_tope_de_cargas": True})
    assert "no moverá ninguna factura" not in aviso
    assert "entrarán <b>1</b> factura(s)" in aviso


def test_el_paquete_del_adres_que_vuelve_cuenta_sus_facturas():
    aviso = _aviso({"veces_cargado": 3, "reingresos_adres": 1, "sin_tope_de_cargas": True})
    assert "entrarán <b>1</b> factura(s)" in aviso
    assert "el ADRES no tiene tope de cargas por envío" in aviso
    assert "máximo" not in aviso


def test_si_de_verdad_no_entra_nada_lo_sigue_diciendo():
    aviso = _aviso({"veces_cargado": 1, "ya_radicadas": 1})
    assert "no moverá ninguna factura" in aviso


def test_el_envio_mezclado_dice_por_que_tiene_tope():
    aviso = _aviso({"veces_cargado": 3, "facturas_de_otra_entidad": ["HUS0000521070"], "nuevas": 0})
    assert "acepta máximo 3" in aviso
    assert "otra entidad: HUS0000521070" in aviso


def test_un_envio_de_otra_entidad_con_tope_no_nombra_al_adres():
    aviso = _aviso({"veces_cargado": 3})
    assert "acepta máximo 3" in aviso and "ADRES" not in aviso
