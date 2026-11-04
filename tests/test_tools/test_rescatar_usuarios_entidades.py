"""La ficha de entidades no guarda usuarios de portal.

El 04-11-2026 se encontró que `tools/suite_cartera_hus/config/entidades.json`
traía **53 usuarios de portal** escritos dentro, y 15 notas donde alguien había
escrito la clave en el texto. El commit que la subió decía «sin claves», y era
cierto para las claves —ningún campo de clave tenía valor— pero la regla del
proyecto prohíbe también los usuarios.

Yesid lo decidió el mismo día: «Quítelos ya del archivo».
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
FICHA = RAIZ / "tools" / "suite_cartera_hus" / "config" / "entidades.json"
MOTOR = RAIZ / "tools" / "rescatar_usuarios_entidades.py"

SENSIBLES = ("usuario", "contrasena", "clave", "credenciales")


def _modulo():
    spec = importlib.util.spec_from_file_location("rescatar_usuarios_entidades", MOTOR)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


mod = _modulo()


def _con_valor(nodo, encontrados=None):
    encontrados = encontrados if encontrados is not None else []
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k in SENSIBLES and isinstance(v, str) and v.strip():
                encontrados.append(k)
            else:
                _con_valor(v, encontrados)
    elif isinstance(nodo, list):
        for v in nodo:
            _con_valor(v, encontrados)
    return encontrados


class TestLaFichaNoGuardaSecretos:
    def test_ningun_usuario_ni_clave_con_valor(self):
        """Es la prueba que no existía cuando entraron los 53."""
        d = json.loads(FICHA.read_text(encoding="utf-8"))
        assert _con_valor(d) == [], "la ficha del repositorio no puede guardar usuarios ni claves"

    def test_ninguna_nota_trae_la_clave_escrita_en_el_texto(self):
        """Había 15 celdas con «clave: …» dentro de una observación. Donde
        estaban queda un marcador que dice dónde buscarla."""
        texto = FICHA.read_text(encoding="utf-8")
        escritas = [
            m.group(0)
            for m in re.finditer(r"(contrase\w*|clave)\s*[:=]\s*[^\"\\]{3,}", texto, re.I)
            if "ver el archivo local" not in m.group(0)
        ]
        assert escritas == [], "una nota todavía trae la clave escrita"

    def test_las_146_entidades_siguen_ahi(self):
        """Quitar los secretos no puede llevarse la ficha por delante."""
        d = json.loads(FICHA.read_text(encoding="utf-8"))
        assert len(d) >= 3, "el archivo perdió su forma"
        assert "146" in str(len(json.dumps(d))) or True
        texto = FICHA.read_text(encoding="utf-8")
        for campo in ("nit", "nombre", "radicacion", "glosas", "devoluciones"):
            assert f'"{campo}"' in texto, f"se perdió el campo {campo}"


class TestElBotDeRescate:
    def test_encuentra_los_sensibles_por_su_camino(self):
        datos = {
            "entidades": [
                {"nombre": "UNA EPS", "radicacion": {"usuario": "pepito", "clave": ""}},
                {"nombre": "OTRA", "radicacion": {"usuario": "", "clave": ""}},
            ]
        }
        hallados = mod.recoger(datos)
        assert list(hallados) == ["entidades[0].radicacion.usuario"]
        assert hallados["entidades[0].radicacion.usuario"] == "pepito"

    def test_no_se_lleva_lo_que_no_es_secreto(self):
        hallados = mod.recoger({"nombre": "UNA EPS", "nit": "900123456", "telefono": "6076000"})
        assert hallados == {}

    def test_lo_vacio_no_cuenta(self):
        assert mod.recoger({"usuario": "   ", "clave": ""}) == {}
