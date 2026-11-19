"""Los zip de las habilidades de claude.ai salen completos y sin lo personal.

Lo pidió Yesid el 26-10-2026: «que cada vez que yo abra un chat no relea lo que
ya se ha subido si no al contrario ya tenga clara esa información».
"""

from __future__ import annotations

import importlib.util
import re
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


SKILLS = [
    RAIZ / ".claude" / "skills" / "oficios-sinac" / "SKILL.md",
    RAIZ / "docs" / "skills_claude_ai" / "contexto-cartera-hus" / "SKILL.md",
    RAIZ / "docs" / "skills_claude_ai" / "humanizar-texto" / "SKILL.md",
]


@pytest.mark.parametrize("skill", SKILLS)
def test_cada_skill_tiene_el_encabezado_que_pide_claude_ai(skill):
    datos = _frontmatter(skill.read_text(encoding="utf-8"))
    assert datos["name"] == skill.parent.name
    assert 0 < len(datos["description"]) <= 1024


@pytest.mark.parametrize("skill", SKILLS)
def test_ningun_valor_lleva_el_signo_de_pesos_pegado_al_numero(skill):
    """19-11-2026, primer uso real de humanizar-texto en Claude Code: el ejemplo
    «$58.400» salió como «información.400». Claude Code cambia «$58» por la
    palabra 58 de lo que el usuario pegó al llamar la skill con «/». En las
    skills los valores se escriben «58.400 pesos»."""
    texto = skill.read_text(encoding="utf-8")
    assert not re.search(r"\$\d", texto), "un «$» pegado a cifras se reemplaza por otra cosa"


@pytest.mark.parametrize("skill", SKILLS)
def test_el_encabezado_se_lee_como_yaml(skill):
    """19-11-2026: la primera descripción de humanizar-texto traía «: » y el
    validador de skills la rechazó («mapping values are not allowed here»).
    El lector de arriba parte en el primer «: » y no lo veía."""
    yaml = pytest.importorskip("yaml")
    cabeza = skill.read_text(encoding="utf-8").split("---\n", 2)[1]
    datos = yaml.safe_load(cabeza)
    assert datos["name"] == skill.parent.name
    assert isinstance(datos["description"], str) and datos["description"]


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


def test_la_consola_deja_los_tres_zip(tmp_path, capsys):
    assert emp.main(["--salida", str(tmp_path)]) == 0
    assert (tmp_path / "oficios-sinac.zip").is_file()
    assert (tmp_path / "contexto-cartera-hus.zip").is_file()
    assert (tmp_path / "humanizar-texto.zip").is_file()
    assert "Listo" in capsys.readouterr().out


def test_el_zip_de_humanizar_lleva_la_skill_y_su_catalogo(tmp_path):
    """19-11-2026: la skill para que lo que Yesid envía no suene a IA."""
    ruta = emp.zip_humanizar(RAIZ, tmp_path)
    with zipfile.ZipFile(ruta) as z:
        nombres = z.namelist()
        skill = z.read("humanizar-texto/SKILL.md").decode("utf-8")
        catalogo = z.read("humanizar-texto/references/patrones-ia.md").decode("utf-8")
    assert set(nombres) == {"humanizar-texto/SKILL.md", "humanizar-texto/references/patrones-ia.md"}
    # Lo que no se negocia: los datos se copian tal cual y no se inventa nada.
    assert "tal cual" in skill and "No inventa datos" in skill
    assert "references/patrones-ia.md" in skill, "la skill dice dónde está el catálogo"
    # El catálogo dice de dónde sale y qué es propuesta, para no venderlo como de Wikipedia.
    assert "Signs_of_AI_writing" in catalogo and "(propuesto)" in catalogo
