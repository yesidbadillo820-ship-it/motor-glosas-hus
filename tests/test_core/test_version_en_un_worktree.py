"""La versión del motor se lee también desde un `git worktree` — 09-10-2026.

En una copia de trabajo hecha con `git worktree`, `.git` no es una carpeta sino
un archivo que dice «gitdir: <ruta>». El lector del commit solo sabía abrir la
carpeta: devolvía "", `/sistema/version` respondía «dev», la grabadora guardaba
las glosas sin versión y el gate (`scripts/verificar.sh`) salía ROJO por cuatro
pruebas que no tenían nada que ver con el cambio que se estaba probando.
"""

from __future__ import annotations

from pathlib import Path

from app.core.version import commit_del_repo

SHA_RAMA = "a" * 40
SHA_EMPAQUETADO = "b" * 40


def _repo_comun(tmp_path: Path) -> Path:
    comun = tmp_path / "repo" / ".git"
    (comun / "refs" / "heads").mkdir(parents=True)
    (comun / "refs" / "heads" / "mi-rama").write_text(SHA_RAMA + "\n", encoding="utf-8")
    (comun / "packed-refs").write_text(
        f"# pack-refs with: peeled\n{SHA_EMPAQUETADO} refs/heads/empaquetada\n", encoding="utf-8"
    )
    return comun


def _worktree(tmp_path: Path, comun: Path, rama: str) -> Path:
    gitdir = comun / "worktrees" / "copia"
    gitdir.mkdir(parents=True)
    (gitdir / "HEAD").write_text(f"ref: refs/heads/{rama}\n", encoding="utf-8")
    (gitdir / "commondir").write_text("../..\n", encoding="utf-8")
    copia = tmp_path / "copia"
    copia.mkdir()
    (copia / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
    return copia / ".git"


def test_lee_la_rama_desde_un_worktree(tmp_path):
    punto_git = _worktree(tmp_path, _repo_comun(tmp_path), "mi-rama")
    assert commit_del_repo(punto_git) == SHA_RAMA


def test_lee_la_rama_empaquetada_desde_un_worktree(tmp_path):
    punto_git = _worktree(tmp_path, _repo_comun(tmp_path), "empaquetada")
    assert commit_del_repo(punto_git) == SHA_EMPAQUETADO


def test_un_repositorio_normal_sigue_igual(tmp_path):
    comun = _repo_comun(tmp_path)
    (comun / "HEAD").write_text("ref: refs/heads/mi-rama\n", encoding="utf-8")
    assert commit_del_repo(comun) == SHA_RAMA


def test_un_archivo_git_que_no_es_worktree_no_revienta(tmp_path):
    raro = tmp_path / ".git"
    raro.write_text("cualquier cosa\n", encoding="utf-8")
    assert commit_del_repo(raro) == ""


def test_sin_repositorio_no_revienta(tmp_path):
    assert commit_del_repo(tmp_path / "no-existe" / ".git") == ""
