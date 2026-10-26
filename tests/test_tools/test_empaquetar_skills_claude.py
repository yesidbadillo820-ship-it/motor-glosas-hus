"""Los zip de las habilidades de claude.ai salen completos y sin lo personal.

Lo pidió Yesid el 26-10-2026: «que cada vez que yo abra un chat no relea lo que
ya se ha subido si no al contrario ya tenga clara esa información».
"""

from __future__ import annotations

import importlib.util
import zipfile
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _modulo():
    spec = importlib.util.spec_from_file_location(
        "empaquetar_skills_claude", RAIZ / "tools" / "empaquetar_skills_claude.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


emp = _modulo()


def _frontmatter(texto: str) -> dict[str, str]:
    assert texto.startswith("---\n"), "claude.ai pide el encabezado con name y description"
    cabeza = texto.split("---\n", 2)[1]
    return dict(linea.split(": ", 1) for linea in cabeza.strip().splitlines())


@pytest.mark.parametrize(
    "skill",
    [
        RAIZ / ".claude" / "skills" / "oficios-sinac" / "SKILL.md",
        RAIZ / "docs" / "skills_claude_ai" / "contexto-cartera-hus" / "SKILL.md",
    ],
)
def test_cada_skill_tiene_el_encabezado_que_pide_claude_ai(skill):
    datos = _frontmatter(skill.read_text(encoding="utf-8"))
    assert datos["name"] == skill.parent.name
    assert 0 < len(datos["description"]) <= 1024


def test_la_memoria_lleva_las_decisiones_las_guias_y_la_bitacora(tmp_path):
    ruta, notas = emp.zip_contexto(RAIZ, tmp_path, dias=30)
    with zipfile.ZipFile(ruta) as z:
        nombres = z.namelist()
        fecha = z.read("contexto-cartera-hus/referencias/FECHA_DEL_PAQUETE.txt").decode("utf-8")
    assert "contexto-cartera-hus/SKILL.md" in nombres
    assert "contexto-cartera-hus/referencias/DECISIONES_DEL_AUDITOR.md" in nombres
    assert "contexto-cartera-hus/referencias/CONTEXTO_COOSALUD.md" in nombres
    assert sum("/bitacora_reciente/" in n for n in nombres) == notas
    assert "Paquete armado el" in fecha
    assert all(n.startswith("contexto-cartera-hus/") for n in nombres)


def test_los_frentes_personales_no_viajan(tmp_path):
    carpeta = tmp_path / "bitacora"
    carpeta.mkdir()
    for nombre in (
        "2026-10-20_0900_icfes-en-modo-juego.md",
        "2026-10-20_0901_academia-de-datos-estudio-personal.md",
        "2026-10-20_0902_manga-arte-real.md",
        "2026-10-20_0903_claude-no-conecta-desde-la-red-del-hospital.md",
        "2026-10-20_0904_familiar-entra-a-la-pantalla.md",
        "2026-10-20_0905_dispensario-rta-cargue-en-el-simed.md",
        "README.md",
    ):
        (carpeta / nombre).write_text("x", encoding="utf-8")
    elegidas = [n.name for n in emp.notas_recientes(carpeta, 30, hoy=date(2026, 10, 26))]
    # FAMILIAR es una entidad de trabajo: esa sí viaja.
    assert elegidas == [
        "2026-10-20_0904_familiar-entra-a-la-pantalla.md",
        "2026-10-20_0905_dispensario-rta-cargue-en-el-simed.md",
    ]


def test_solo_viajan_las_notas_de_los_dias_pedidos(tmp_path):
    carpeta = tmp_path / "bitacora"
    carpeta.mkdir()
    (carpeta / "2026-08-01_0900_vieja.md").write_text("x", encoding="utf-8")
    (carpeta / "2026-10-25_0900_nueva.md").write_text("x", encoding="utf-8")
    elegidas = emp.notas_recientes(carpeta, 30, hoy=date(2026, 10, 26))
    assert [n.name for n in elegidas] == ["2026-10-25_0900_nueva.md"]


def test_el_zip_del_membrete_es_la_carpeta_de_la_skill(tmp_path):
    ruta = emp.zip_oficios(RAIZ, tmp_path)
    with zipfile.ZipFile(ruta) as z:
        nombres = z.namelist()
    assert "oficios-sinac/SKILL.md" in nombres
    assert "oficios-sinac/plantilla/FORMATO_OFICIOS_SINAC.docx" in nombres
    assert "oficios-sinac/scripts/armar_oficio.py" in nombres
    assert not any("__pycache__" in n for n in nombres)


def test_la_consola_deja_los_dos_zip(tmp_path, capsys):
    assert emp.main(["--salida", str(tmp_path)]) == 0
    assert (tmp_path / "oficios-sinac.zip").is_file()
    assert (tmp_path / "contexto-cartera-hus.zip").is_file()
    assert "Listo" in capsys.readouterr().out
