"""La bitácora ya no choca en GitHub: cada chat anota en su propio archivo.

CASO REAL (05-10-2026). El PR #867 salió en GitHub con «Esta rama tiene
conflictos», como casi todos los PR de los días con varios chats a la vez.
El choque era siempre en `BITACORA.md`: dos ramas que escriben su entrada en
el mismo renglón. La regla `merge=union` del 10-09 lo arregla cuando junta
git, pero GitHub no la aplica.

Lo que se cuida acá:

  · con git de verdad: escribir los dos en el mismo renglón CHOCA, y dos
    archivos nuevos en `bitacora/` NO chocan;
  · que la herramienta pase cada parte a su sección, sin perder nada;
  · que cada archivo real de la carpeta tenga la forma correcta (si uno
    queda mal escrito, el gate local se pone en ROJO);
  · que BITACORA.md y CHANGELOG.md sigan teniendo los renglones donde se
    pega lo juntado.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from tools import juntar_bitacora as jb

RAIZ = Path(__file__).resolve().parents[2]

BITACORA_DE_PRUEBA = """# BITÁCORA

> Qué es este archivo.

**Última actualización:** 01-10-2026

---

### Lo viejo (01-10)

Texto viejo.

## 3) PENDIENTE

### Pendiente viejo

Algo viejo.

## 4) LO QUE SIGUE

> Se llamaba «PARA MAÑANA».

**Motor, 01-10 — ya mismo:**
- lo viejo
"""

CHANGELOG_DE_PRUEBA = """# Registro de cambios

## Sesión 01-oct-2026 — lo viejo

Detalle viejo.
"""


def _frag(carpeta: Path, nombre: str, texto: str) -> Path:
    carpeta.mkdir(exist_ok=True)
    archivo = carpeta / nombre
    archivo.write_text(texto, encoding="utf-8")
    return archivo


COMPLETO = """### La mesa de S.O.S. (05-10, noche)

Se armó el acta.

#### PENDIENTE

- Decidir lo de OBSERVACION.

#### LO QUE SIGUE

- Fusionar el PR.

#### CHANGELOG

## Sesión 05-oct-2026 — Conciliación

Detalle técnico.
"""


# ══════════════════════════════════════════════════════════════════════════
@pytest.mark.skipif(shutil.which("git") is None, reason="sin git en este equipo")
class TestConGitDeVerdad:
    """El porqué de todo, demostrado: lo mismo que le pasaba a GitHub."""

    def _git(self, repo: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-c", "user.name=prueba", "-c", "user.email=prueba@hus", *args],
            cwd=repo,
            capture_output=True,
            text=True,
        )

    def _repo(self, tmp_path: Path) -> Path:
        repo = tmp_path / "repo"
        repo.mkdir()
        self._git(repo, "init", "-q", "-b", "base")
        (repo / "BITACORA.md").write_text(BITACORA_DE_PRUEBA, encoding="utf-8")
        (repo / "bitacora").mkdir()
        (repo / "bitacora" / "README.md").write_text("carpeta\n", encoding="utf-8")
        self._git(repo, "add", ".")
        self._git(repo, "commit", "-q", "-m", "base")
        return repo

    def _dos_ramas(self, repo: Path, cambio_a, cambio_b) -> subprocess.CompletedProcess:
        for rama, cambio in (("a", cambio_a), ("b", cambio_b)):
            self._git(repo, "checkout", "-q", "-b", rama, "base")
            cambio(repo)
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-q", "-m", rama)
        self._git(repo, "checkout", "-q", "a")
        return self._git(repo, "merge", "--no-edit", "b")

    @staticmethod
    def _entrada_arriba(titulo: str):
        def cambio(repo: Path) -> None:
            archivo = repo / "BITACORA.md"
            texto = archivo.read_text(encoding="utf-8")
            archivo.write_text(
                texto.replace("---\n\n", f"---\n\n### {titulo}\n\nLo de {titulo}.\n\n", 1),
                encoding="utf-8",
            )

        return cambio

    @staticmethod
    def _archivo_nuevo(nombre: str):
        def cambio(repo: Path) -> None:
            _frag(repo / "bitacora", nombre, f"### {nombre}\n\nLo de {nombre}.\n")

        return cambio

    def test_dos_chats_en_el_mismo_renglon_chocan(self, tmp_path):
        """Así se trabajaba hasta el 05-10 (sin la regla, como la ve GitHub)."""
        repo = self._repo(tmp_path)
        r = self._dos_ramas(
            repo, self._entrada_arriba("Chat A (05-10)"), self._entrada_arriba("Chat B (05-10)")
        )
        assert r.returncode != 0
        assert "CONFLICT" in r.stdout + r.stderr

    def test_dos_chats_con_su_propio_archivo_no_chocan(self, tmp_path):
        repo = self._repo(tmp_path)
        r = self._dos_ramas(
            repo,
            self._archivo_nuevo("2026-10-05_1700_chat-a.md"),
            self._archivo_nuevo("2026-10-05_1701_chat-b.md"),
        )
        assert r.returncode == 0, r.stdout + r.stderr
        assert {p.name for p in (repo / "bitacora").glob("2026-*.md")} == {
            "2026-10-05_1700_chat-a.md",
            "2026-10-05_1701_chat-b.md",
        }


# ══════════════════════════════════════════════════════════════════════════
class TestLeerUnArchivo:
    def test_lee_las_cuatro_partes(self, tmp_path):
        f = jb.leer_fragmento(_frag(tmp_path, "2026-10-05_1738_sos.md", COMPLETO))
        assert f.titulo == "La mesa de S.O.S. (05-10, noche)"
        assert f.hecho == "Se armó el acta."
        assert f.pendiente == "- Decidir lo de OBSERVACION."
        assert f.sigue == "- Fusionar el PR."
        assert f.changelog.startswith("## Sesión 05-oct-2026")
        assert f.fecha == "05-10-2026"

    def test_las_secciones_son_opcionales(self, tmp_path):
        f = jb.leer_fragmento(_frag(tmp_path, "2026-10-05_1738_x.md", "### T\n\nHecho.\n"))
        assert (f.pendiente, f.sigue, f.changelog) == ("", "", "")

    def test_las_secciones_vacias_del_esqueleto_no_estorban(self, tmp_path):
        archivo = jb.nueva("Prueba", tmp_path, datetime(2026, 10, 5, 17, 38))
        f = jb.leer_fragmento(archivo)
        assert f.pendiente == f.sigue == f.changelog == ""

    @pytest.mark.parametrize(
        "nombre",
        ["sos.md", "2026-10-05_sos.md", "2026-10-05_1738_SOS.md", "2026-10-05_1738_la mesa.md"],
    )
    def test_un_nombre_mal_puesto_se_dice(self, tmp_path, nombre):
        with pytest.raises(jb.BitacoraError, match="AAAA-MM-DD_HHMM_tema"):
            jb.leer_fragmento(_frag(tmp_path, nombre, COMPLETO))

    def test_sin_titulo(self, tmp_path):
        with pytest.raises(jb.BitacoraError, match="título"):
            jb.leer_fragmento(_frag(tmp_path, "2026-10-05_1738_x.md", "Hecho.\n"))

    def test_sin_lo_hecho(self, tmp_path):
        with pytest.raises(jb.BitacoraError, match="falta lo que se hizo"):
            jb.leer_fragmento(
                _frag(tmp_path, "2026-10-05_1738_x.md", "### T\n\n#### PENDIENTE\nx\n")
            )

    def test_una_seccion_repetida(self, tmp_path):
        texto = "### T\n\nHecho.\n\n#### PENDIENTE\na\n\n#### PENDIENTE\nb\n"
        with pytest.raises(jb.BitacoraError, match="dos veces"):
            jb.leer_fragmento(_frag(tmp_path, "2026-10-05_1738_x.md", texto))


class TestCrearElArchivo:
    def test_el_nombre_lleva_fecha_hora_y_tema_sin_tildes(self, tmp_path):
        archivo = jb.nueva("Conciliación S.O.S.", tmp_path, datetime(2026, 10, 5, 17, 38))
        assert archivo.name == "2026-10-05_1738_conciliacion-s-o-s.md"
        assert archivo.read_text(encoding="utf-8").startswith("### Conciliación S.O.S. (05-10)")

    def test_no_pisa_el_de_otro_chat(self, tmp_path):
        jb.nueva("Tema", tmp_path, datetime(2026, 10, 5, 17, 38))
        with pytest.raises(jb.BitacoraError, match="Ya existe"):
            jb.nueva("Tema", tmp_path, datetime(2026, 10, 5, 17, 38))


class TestJuntar:
    def _dos(self, tmp_path):
        _frag(tmp_path, "2026-10-04_0900_viejo.md", "### El de ayer (04-10)\n\nAyer.\n")
        _frag(tmp_path, "2026-10-05_1738_sos.md", COMPLETO)
        _frag(tmp_path, "README.md", "no se junta")
        return jb.fragmentos(tmp_path)

    def test_el_mas_nuevo_va_primero_y_el_readme_no_se_junta(self, tmp_path):
        frags = self._dos(tmp_path)
        assert [f.archivo.name for f in frags] == [
            "2026-10-05_1738_sos.md",
            "2026-10-04_0900_viejo.md",
        ]

    def test_lo_hecho_va_arriba_de_todo(self, tmp_path):
        texto = jb.juntar_en_bitacora(BITACORA_DE_PRUEBA, self._dos(tmp_path))
        hoy = texto.index("### La mesa de S.O.S.")
        ayer = texto.index("### El de ayer")
        viejo = texto.index("### Lo viejo")
        assert texto.index("---") < hoy < ayer < viejo
        assert "Se armó el acta." in texto[hoy:ayer]

    def test_la_fecha_queda_la_del_mas_nuevo(self, tmp_path):
        texto = jb.juntar_en_bitacora(BITACORA_DE_PRUEBA, self._dos(tmp_path))
        assert "**Última actualización:** 05-10-2026" in texto
        assert "01-10-2026" not in texto

    def test_lo_pendiente_va_a_su_seccion(self, tmp_path):
        texto = jb.juntar_en_bitacora(BITACORA_DE_PRUEBA, self._dos(tmp_path))
        sec = texto.index("## 3) PENDIENTE")
        nuevo = texto.index("### La mesa de S.O.S. (05-10, noche) — lo pendiente")
        assert sec < nuevo < texto.index("### Pendiente viejo") < texto.index("## 4)")
        assert "- Decidir lo de OBSERVACION." in texto[nuevo:]

    def test_lo_que_sigue_va_debajo_de_la_nota_y_arriba_de_lo_viejo(self, tmp_path):
        texto = jb.juntar_en_bitacora(BITACORA_DE_PRUEBA, self._dos(tmp_path))
        nota = texto.index("> Se llamaba «PARA MAÑANA».")
        nuevo = texto.index("**La mesa de S.O.S. (05-10, noche) — ya mismo:**\n- Fusionar el PR.")
        assert nota < nuevo < texto.index("**Motor, 01-10 — ya mismo:**")

    def test_un_archivo_sin_pendiente_no_deja_secciones_vacias(self, tmp_path):
        _frag(tmp_path, "2026-10-04_0900_viejo.md", "### El de ayer (04-10)\n\nAyer.\n")
        texto = jb.juntar_en_bitacora(BITACORA_DE_PRUEBA, jb.fragmentos(tmp_path))
        assert "lo pendiente" not in texto and "El de ayer (04-10) — ya mismo" not in texto

    def test_no_se_pierde_ni_un_renglon_de_lo_que_habia(self, tmp_path):
        texto = jb.juntar_en_bitacora(BITACORA_DE_PRUEBA, self._dos(tmp_path))
        for linea in BITACORA_DE_PRUEBA.splitlines():
            if linea.strip() and not linea.startswith("**Última actualización:**"):
                assert linea in texto, f"se perdió: {linea}"

    def test_el_detalle_tecnico_va_al_changelog_con_su_titulo(self, tmp_path):
        texto = jb.juntar_en_changelog(CHANGELOG_DE_PRUEBA, self._dos(tmp_path))
        nuevo = texto.index("## Sesión 05-oct-2026 — Conciliación")
        assert texto.index("# Registro de cambios") < nuevo < texto.index("## Sesión 01-oct")
        assert texto.count("## Sesión 05-oct-2026") == 1

    def test_si_falta_una_seccion_no_se_toca_nada(self, tmp_path):
        roto = BITACORA_DE_PRUEBA.replace("## 3) PENDIENTE", "## 3) LO PENDIENTE")
        with pytest.raises(jb.BitacoraError, match="no se toca nada"):
            jb.juntar_en_bitacora(roto, self._dos(tmp_path))


class TestElProgramaCompleto:
    @pytest.fixture
    def repo(self, tmp_path, monkeypatch):
        carpeta = tmp_path / "bitacora"
        _frag(carpeta, "2026-10-05_1738_sos.md", COMPLETO)
        (tmp_path / "BITACORA.md").write_text(BITACORA_DE_PRUEBA, encoding="utf-8")
        (tmp_path / "CHANGELOG.md").write_text(CHANGELOG_DE_PRUEBA, encoding="utf-8")
        monkeypatch.setattr(jb, "RAIZ", tmp_path)
        monkeypatch.setattr(jb, "CARPETA", carpeta)
        monkeypatch.setattr(jb, "BITACORA", tmp_path / "BITACORA.md")
        monkeypatch.setattr(jb, "CHANGELOG", tmp_path / "CHANGELOG.md")
        return tmp_path

    def test_la_carpeta_se_toma_al_usarla_no_al_cargar(self, repo):
        """Caso real (05-10): con la carpeta fija desde que se cargaba el
        programa, esta misma prueba juntó y BORRÓ un archivo real de
        `bitacora/` en vez del de la carpeta de prueba."""
        assert [f.archivo.parent for f in jb.fragmentos()] == [repo / "bitacora"]
        creado = jb.nueva("Otro tema", ahora=datetime(2026, 10, 5, 18, 0))
        assert creado.parent == repo / "bitacora"

    def test_sin_juntar_solo_muestra_y_no_escribe(self, repo, capsys):
        assert jb.main([]) == 0
        assert "1 archivo(s) por juntar" in capsys.readouterr().out
        assert (repo / "BITACORA.md").read_text(encoding="utf-8") == BITACORA_DE_PRUEBA
        assert (repo / "bitacora" / "2026-10-05_1738_sos.md").exists()

    def test_al_juntar_escribe_y_vacia_la_carpeta(self, repo):
        assert jb.main(["--juntar"]) == 0
        assert "### La mesa de S.O.S." in (repo / "BITACORA.md").read_text(encoding="utf-8")
        assert "Detalle técnico." in (repo / "CHANGELOG.md").read_text(encoding="utf-8")
        assert not (repo / "bitacora" / "2026-10-05_1738_sos.md").exists()

    def test_un_archivo_mal_escrito_no_deja_nada_a_medias(self, repo, capsys):
        _frag(repo / "bitacora", "2026-10-05_1800_roto.md", "sin título\n")
        assert jb.main(["--juntar"]) == 1
        assert "NO SE JUNTÓ NADA" in capsys.readouterr().out
        assert (repo / "BITACORA.md").read_text(encoding="utf-8") == BITACORA_DE_PRUEBA
        assert (repo / "bitacora" / "2026-10-05_1738_sos.md").exists()


# ══════════════════════════════════════════════════════════════════════════
class TestLosArchivosDeVerdad:
    """Sobre el repositorio real: esto es lo que pone el gate en ROJO."""

    def test_cada_archivo_de_la_carpeta_esta_bien_escrito(self):
        for f in jb.fragmentos(RAIZ / "bitacora"):
            assert f.titulo and f.hecho, f.archivo.name

    def test_la_bitacora_real_tiene_donde_pegar(self):
        jb.juntar_en_bitacora((RAIZ / "BITACORA.md").read_text(encoding="utf-8"), _uno())

    def test_el_changelog_real_tiene_donde_pegar(self):
        jb.juntar_en_changelog((RAIZ / "CHANGELOG.md").read_text(encoding="utf-8"), _uno())

    def test_la_bitacora_avisa_que_lo_nuevo_esta_en_la_carpeta(self):
        cabeza = (RAIZ / "BITACORA.md").read_text(encoding="utf-8")[:1500]
        assert "bitacora/" in cabeza and "juntar_bitacora.py" in cabeza

    def test_las_instrucciones_del_proyecto_lo_piden(self):
        claude = (RAIZ / "CLAUDE.md").read_text(encoding="utf-8")
        protocolo = claude[: claude.index("## ⭐ LOS 12 MANDAMIENTOS")]
        assert "bitacora/" in protocolo and "--nueva" in protocolo


def _uno() -> list[jb.Fragmento]:
    return [
        jb.Fragmento(
            archivo=Path("2026-10-05_1738_x.md"),
            titulo="T",
            hecho="h",
            pendiente="p",
            sigue="s",
            changelog="c",
        )
    ]
