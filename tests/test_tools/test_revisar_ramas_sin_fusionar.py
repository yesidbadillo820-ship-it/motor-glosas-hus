"""Pruebas de tools/revisar_ramas_sin_fusionar.py.

El 04-11-2026, al limpiar los chats, seis ramas tenían notas que nunca llegaron
a `motor-glosas` —entre ellas las de SANITAS y UISALUD— y estuvieron a un clic
de perderse. El primer barrido además dejó por fuera una rama que AMPLIABA una
nota existente, porque filtraba solo archivos nuevos.

Estas pruebas arman repositorios de git de verdad y comprueban las dos cosas:
que una rama ya fusionada se reporte como VACÍA, y que una que amplía una nota
o una guía NO se escape.

Ese mismo día, ya con el bot entregado, Yesid lo corrió en su PC y el informe
NO coincidió con el que se le había dado desde la nube: 23 ramas en el PC
contra 186 en la nube, y una sola sin historia común contra «todas». La causa
era que el clon de la nube tiene la historia RECORTADA. De ahí las pruebas del
clon recortado, de los archivos que la principal ya tiene, y de BITACORA.md.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MOTOR = RAIZ / "tools" / "revisar_ramas_sin_fusionar.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("revisar_ramas_sin_fusionar", MOTOR)
    mod = importlib.util.module_from_spec(spec)
    # Hay que registrarlo ANTES de ejecutarlo: `@dataclass` busca el módulo en
    # `sys.modules` para resolver los tipos, y sin esto revienta al cargar.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


mod = _modulo()


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    return r.stdout.strip()


def _escribir(repo: Path, ruta: str, texto: str) -> None:
    f = repo / ruta
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texto, encoding="utf-8")


def _commit(repo: Path, mensaje: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", mensaje)


@pytest.fixture
def repo(tmp_path):
    """Un repositorio con una rama principal y las ramas de cada caso.

    Se simula el remoto con ramas `origin/*` locales, que es exactamente lo que
    ve el bot: `git branch -r` no distingue de dónde salieron.
    """
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "principal")
    _git(r, "config", "user.email", "prueba@ejemplo.com")
    _git(r, "config", "user.name", "Prueba")
    _escribir(r, "bitacora/2026-10-01_0900_vieja.md", "### Una nota vieja\n")
    _escribir(r, "docs/GUIA.md", "# Guía\n\nrenglón uno\n")
    _escribir(r, "app/motor.py", "VALOR = 1\n")
    _commit(r, "base")
    _git(r, "update-ref", "refs/remotes/origin/principal", "HEAD")

    def rama(nombre: str, cambios, mensaje="cambio"):
        _git(r, "checkout", "-q", "-b", nombre, "principal")
        cambios(r)
        _commit(r, mensaje)
        _git(r, "update-ref", f"refs/remotes/origin/{nombre}", "HEAD")
        _git(r, "checkout", "-q", "principal")
        _git(r, "branch", "-q", "-D", nombre)

    # 1) trae una nota NUEVA
    rama("con-nota", lambda x: _escribir(x, "bitacora/2026-11-03_1000_nueva.md", "### Nueva\n"))
    # 2) AMPLÍA una nota que ya existe (la que se escapó en el barrido real)
    rama(
        "amplia-nota",
        lambda x: _escribir(x, "bitacora/2026-10-01_0900_vieja.md", "### Una nota vieja\n\nmás\n"),
    )
    # 3) AMPLÍA una guía de docs/
    rama("amplia-guia", lambda x: _escribir(x, "docs/GUIA.md", "# Guía\n\nrenglón uno\ndos\n"))
    # 4) trae CÓDIGO
    rama("con-codigo", lambda x: _escribir(x, "app/motor.py", "VALOR = 2\n"))

    # 5) código + bitácora a la vez
    def _mixta(x):
        _escribir(x, "app/motor.py", "VALOR = 3\n")
        _escribir(x, "bitacora/2026-11-04_0900_mixta.md", "### Mixta\n")

    rama("mixta", _mixta)
    # 6) VACÍA: hizo un cambio y lo deshizo; no le cambia nada a la principal.
    _git(r, "checkout", "-q", "-b", "deshecha", "principal")
    _escribir(r, "bitacora/2026-11-02_0900_borrador.md", "### Borrador\n")
    _commit(r, "un borrador")
    (r / "bitacora/2026-11-02_0900_borrador.md").unlink()
    _commit(r, "se deshizo")
    _git(r, "update-ref", "refs/remotes/origin/deshecha", "HEAD")
    _git(r, "checkout", "-q", "principal")
    _git(r, "branch", "-q", "-D", "deshecha")

    # 7) trae BITACORA.md, que NO se fusiona a mano (es el archivo juntado)
    rama("con-bitacora-juntada", lambda x: _escribir(x, "BITACORA.md", "# Bitácora\n\nvieja\n"))

    # 8) SIN HISTORIA COMÚN: de otra vida del repositorio (git no puede comparar).
    _git(r, "checkout", "-q", "--orphan", "otra-vida")
    _git(r, "rm", "-rqf", ".")
    _escribir(r, "VIEJO.md", "# De antes de rehacer el repositorio\n")
    _commit(r, "otra historia")
    _git(r, "update-ref", "refs/remotes/origin/otra-vida", "HEAD")
    _git(r, "checkout", "-q", "principal")
    _git(r, "branch", "-q", "-D", "otra-vida")
    return r


def _por_nombre(ramas):
    return {r.nombre: r for r in ramas}


def test_lista_las_ramas_sin_fusionar(repo):
    ramas = mod.listar_ramas("principal", repo=repo)
    assert sorted(r.removeprefix("origin/") for r in ramas) == [
        "amplia-guia",
        "amplia-nota",
        "con-bitacora-juntada",
        "con-codigo",
        "con-nota",
        "deshecha",
        "mixta",
        "otra-vida",
    ]


def test_una_rama_que_no_cambia_nada_sale_vacia(repo):
    """Comparte historia y no le cambia ni un archivo: no hay nada que rescatar."""
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    r = d["deshecha"]
    assert r.vacia and not r.sin_historia_comun
    assert r.archivos == [] and not r.hay_que_mirarla
    assert "vacía" in r.resumen()


def test_una_rama_sin_historia_comun_NO_se_reporta_como_vacia(repo):
    """El error que rompió el primer informe: `git diff A...B` falla con «no
    merge base», y tragarse ese error daba 186 ramas «vacías» que no lo eran."""
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    r = d["otra-vida"]
    assert r.sin_historia_comun
    assert not r.vacia, "sin historia común no se puede afirmar que esté vacía"
    assert r.hay_que_mirarla
    assert "no se puede comparar" in r.resumen()


def test_git_no_se_traga_los_errores(repo):
    """La causa de raíz: un git que falla tiene que gritar, no devolver vacío."""
    with pytest.raises(mod.GitFallo):
        mod.git("rev-parse", "rama-que-no-existe", repo=repo)


def test_la_nota_nueva_se_ve(repo):
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    r = d["con-nota"]
    assert not r.vacia and r.tiene_bitacora and not r.tiene_codigo
    assert r.notas_nuevas == ["bitacora/2026-11-03_1000_nueva.md"]


def test_la_nota_AMPLIADA_no_se_escapa(repo):
    """La lección del 04-11: filtrar por archivos nuevos dejaba esto por fuera."""
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    r = d["amplia-nota"]
    assert not r.vacia, "una rama que amplía una nota existente NO puede salir vacía"
    assert r.notas_ampliadas == ["bitacora/2026-10-01_0900_vieja.md"]
    assert r.notas_nuevas == []
    assert r.tiene_bitacora


def test_la_guia_ampliada_tampoco_se_escapa(repo):
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    r = d["amplia-guia"]
    assert not r.vacia
    assert r.documentos == ["docs/GUIA.md"]


def test_el_codigo_queda_marcado(repo):
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    assert d["con-codigo"].tiene_codigo
    assert d["con-codigo"].codigo == ["app/motor.py"]
    assert not d["con-codigo"].tiene_bitacora
    assert d["mixta"].tiene_codigo and d["mixta"].tiene_bitacora


def test_primero_salen_las_que_hay_que_mirar(repo):
    ramas = mod.revisar("principal", repo=repo, traer=False)
    con = [i for i, r in enumerate(ramas) if r.archivos]
    sueltas = [i for i, r in enumerate(ramas) if r.sin_historia_comun]
    vacias = [i for i, r in enumerate(ramas) if r.vacia]
    assert max(con) < min(sueltas), "las de contenido van primero"
    assert max(sueltas) < min(vacias), "las vacías van al final"


def test_filtrar_por_nombre_de_rama(repo):
    ramas = mod.revisar("principal", repo=repo, traer=False, solo="amplia")
    assert sorted(r.nombre for r in ramas) == ["amplia-guia", "amplia-nota"]


def test_el_informe_cuenta_bien_y_avisa_del_codigo(repo):
    ramas = mod.revisar("principal", repo=repo, traer=False)
    texto = "\n".join(mod.informe(ramas, "principal", solo_con_contenido=False))
    assert "Ramas que git da por no fusionadas: 8" in texto
    # Solo `con-nota` y `mixta` traen un archivo que la principal no tiene.
    assert "CON ALGO QUE LA PRINCIPAL NO TIENE (mirar primero): 2" in texto
    # amplia-nota, amplia-guia y con-codigo cambian archivos que YA existen.
    assert "SOLO VERSIONES VIEJAS de archivos que ya existen: 3" in texto
    assert "SOLO BITACORA.md / CHANGELOG.md (no se fusionan a mano): 1" in texto
    assert "VACÍAS (nada que rescatar): 1" in texto
    assert "SIN HISTORIA COMÚN (no se pueden comparar): 1" in texto
    assert "otra-vida" in texto
    # Las marcas se combinan: `mixta` trae código y una nota nueva; `con-codigo`
    # trae código, pero de un archivo que la principal ya tiene.
    assert "[CÓDIGO + BITÁCORA]" in texto
    assert "[CÓDIGO + SOLO VERSIONES VIEJAS]" in texto
    assert "su propio PR" in texto
    assert "no fusionó, no borró y no cambió nada" in texto


def test_solo_con_contenido_no_lista_las_vacias(repo):
    ramas = mod.revisar("principal", repo=repo, traer=False)
    texto = "\n".join(mod.informe(ramas, "principal", solo_con_contenido=True))
    assert "deshecha" not in texto
    assert "con-nota" in texto
    # Las que no se pueden comparar se muestran SIEMPRE: callarlas sería el
    # mismo error de antes, con otra cara.
    assert "otra-vida" in texto


def test_la_consola_corre_y_guarda_el_informe(repo, tmp_path, capsys):
    salida = tmp_path / "informe.txt"
    rc = mod.main(
        ["--repo", str(repo), "--principal", "principal", "--sin-traer", "--salida", str(salida)]
    )
    assert rc == 0
    texto = capsys.readouterr().out
    assert "RAMAS SIN FUSIONAR" in texto
    guardado = salida.read_text(encoding="utf-8")
    assert guardado.count("CON ALGO QUE LA PRINCIPAL NO TIENE") == 1


def test_una_carpeta_que_no_es_repositorio_avisa(tmp_path, capsys):
    assert mod.main(["--repo", str(tmp_path), "--sin-traer"]) == 2
    assert "no parece un repositorio" in capsys.readouterr().err


def test_sin_ramas_sin_fusionar_no_revienta(tmp_path, capsys):
    r = tmp_path / "limpio"
    r.mkdir()
    _git(r, "init", "-q", "-b", "principal")
    _git(r, "config", "user.email", "p@e.com")
    _git(r, "config", "user.name", "P")
    _escribir(r, "LEEME.md", "hola\n")
    _commit(r, "base")
    _git(r, "update-ref", "refs/remotes/origin/principal", "HEAD")
    assert mod.main(["--repo", str(r), "--principal", "principal", "--sin-traer"]) == 0
    assert "No hay ramas sin fusionar" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Las tres trampas del 04-11: el clon recortado, las versiones viejas y los
# archivos juntados. Cada una produjo un informe falso antes de existir esto.
# ---------------------------------------------------------------------------


def _recortar(repo: Path) -> Path:
    """Un clon RECORTADO (shallow) del repositorio, como el de la nube."""
    destino = repo.parent / "clon_recortado"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", "--no-local", f"file://{repo}", str(destino)],
        capture_output=True,
        text=True,
        check=True,
    )
    return destino


def test_detecta_el_clon_recortado(repo):
    assert mod.clon_recortado(repo=repo) is False
    assert mod.clon_recortado(repo=_recortar(repo)) is True


def test_el_informe_GRITA_que_el_clon_esta_recortado(repo):
    """La trampa que hizo falso el informe del 04-11. El bot no puede dar el
    dato como bueno: tiene que decir que no se puede fiar y a dónde ir."""
    texto = "\n".join(mod.informe([], "principal", False, recortado=True))
    assert "ESTE CLON TIENE LA HISTORIA RECORTADA" in texto
    assert "NO" in texto and "de fiar" in texto
    assert "git fetch --unshallow" in texto
    # Y sin recortar, el aviso NO aparece: un susto de más también estorba.
    assert "RECORTADA" not in "\n".join(mod.informe([], "principal", False))


def test_en_clon_recortado_la_rama_dice_el_motivo_verdadero(repo):
    """«Sin historia común» y «no alcanzo a ver» no son lo mismo, y el informe
    del 04-11 los confundió. La rama tiene que decir cuál de los dos es."""
    r = mod.Rama(nombre="x", sin_historia_comun=True, por_clon_recortado=True)
    assert "clon está recortado" in r.resumen()
    assert "no es que esté vacía" in r.resumen()
    assert not r.vacia
    sin_recortar = mod.Rama(nombre="y", sin_historia_comun=True)
    assert "no comparte historia" in sin_recortar.resumen()


def test_una_rama_con_solo_versiones_viejas_no_asusta(repo):
    """El PC reportó 22 ramas «hay que mirarlas» y casi todas eran versiones
    viejas de archivos que ya existen. Eso es ruido, no trabajo perdido."""
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    vieja = d["amplia-nota"]
    assert vieja.archivos, "sí cambia archivos"
    assert vieja.solo_versiones_viejas
    assert vieja.archivos_que_faltan == []
    assert "todos ya están en la principal" in vieja.resumen()
    # La que trae algo nuevo NO se marca así.
    nueva = d["con-nota"]
    assert not nueva.solo_versiones_viejas
    assert nueva.archivos_que_faltan == ["bitacora/2026-11-03_1000_nueva.md"]
    assert "la principal no tiene" in nueva.resumen().lower()


def test_el_informe_marca_archivo_por_archivo(repo):
    ramas = mod.revisar("principal", repo=repo, traer=False)
    texto = "\n".join(mod.informe(ramas, "principal", solo_con_contenido=True))
    assert "bitacora/2026-11-03_1000_nueva.md  <- LA PRINCIPAL NO LO TIENE" in texto
    assert "bitacora/2026-10-01_0900_vieja.md  (ya está en la principal)" in texto
    assert "[SOLO VERSIONES VIEJAS]" in texto


def test_BITACORA_md_no_se_fusiona_a_mano(repo):
    """Regla de CLAUDE.md: los archivos juntados no se escriben a mano. La
    copia de una rama vieja es la de ESE día y borraría todo lo posterior."""
    d = _por_nombre(mod.revisar("principal", repo=repo, traer=False))
    r = d["con-bitacora-juntada"]
    assert r.juntados == ["BITACORA.md"]
    assert r.documentos == [], "no puede salir como documento normal"
    assert r.notas_nuevas == [] and r.notas_ampliadas == []
    assert not r.vacia
    # No cuenta como algo que haya que rescatar, ni como «versión vieja».
    assert r.archivos_que_faltan == []
    assert r.solo_juntados and not r.solo_versiones_viejas
    assert "nada que rescatar" in r.resumen()
    texto = "\n".join(mod.informe([r], "principal", solo_con_contenido=True))
    assert "NO se fusiona a mano" in texto
    assert "juntar_bitacora.py" in texto


def test_el_que_hacer_avisa_de_los_juntados_y_las_viejas(repo):
    ramas = mod.revisar("principal", repo=repo, traer=False)
    texto = "\n".join(mod.informe(ramas, "principal", solo_con_contenido=False))
    assert "LA PRINCIPAL NO LO TIENE" in texto
    assert "DEVOLVERÍA el trabajo de hoy" in texto
    assert "BITACORA.md y CHANGELOG.md NO se fusionan a mano" in texto


def test_primero_lo_que_de_verdad_falta(repo):
    """Lo que puede estar perdido va arriba; las versiones viejas, después."""
    ramas = mod.revisar("principal", repo=repo, traer=False)
    faltan = [i for i, r in enumerate(ramas) if r.archivos_que_faltan]
    viejas = [i for i, r in enumerate(ramas) if r.solo_versiones_viejas]
    assert max(faltan) < min(viejas), "lo que falta de verdad va primero"
