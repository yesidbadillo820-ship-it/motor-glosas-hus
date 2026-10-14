"""La batería de prueba de la IA, después de la corrida b5dd0fd1 (14-10-2026).

Esa corrida de la batería nueva paró en N15-2, a los 44 de 78 análisis, y el
Excel no lo decía: el Resumen traía «44 análisis · 11 min» y N16 a N26 no
aparecían en ninguna hoja. Con toda probabilidad la cortó el autodespliegue,
que bajó el #949 sobre el mismo repositorio sin saber que la batería corría
(sin comprobar en el PC). Además, varios escritos con defectos salieron «ok»
porque su caso no tenía el chequeo que los veía. Aquí se prueba, sin la IA:

- SM-07: el Excel dice «CORRIDA A MEDIAS: N de M», por qué paró y qué casos no
  corrieron; el cambio de código se mira con el commit completo y no con el
  texto del sello; y mientras corre, la batería deja un candado que el
  autodespliegue cuenta como «hay gente trabajando».
- SM-03 (parte de la batería): todos los casos miran que no se afirme un
  soporte, porque todos van sin soportes, y «registro de atención», «registro
  clínico» y «registro asistencial» cuentan como documento.
- L06 y H19: los chequeos que faltaban en N01, N02, N08, N13 y N15.

Los escritos de prueba son los de la batería b5dd0fd1: casos inventados, sin
pacientes. El chequeo «menciona» de N15 no cambia (lo decide Yesid, SM-08).
"""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_ia as pia  # noqa: E402

CMD = (RAIZ / "tools" / "autodeploy_motor_local.cmd").read_bytes()
TEXTO_CMD = CMD.decode("utf-8")
CASOS_2 = {c["id"]: c for c in pia.cargar_casos(bateria="2")}
_A, _B = "a" * 40, "b" * 40


# ── SM-07: el Excel dice que la corrida quedó a medias ────────────────────
def _motor_falso(llamadas: list, al_llamar=None):
    async def analizar(caso, factura):
        if al_llamar is not None:
            al_llamar(caso)
        llamadas.append(caso["id"])
        arg = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        return {
            "ok": True,
            "resultado": {
                "dictamen": f"<h4>ARGUMENTACIÓN JURÍDICA</h4><div>{arg}</div>",
                "valor_objetado": "$ 1",
                "modelo_ia": "falso",
            },
        }

    return analizar


def _preparar(tmp_path, monkeypatch, analizar, commits):
    """main() con el motor falso, un sello fijo y los commits que se le digan."""
    monkeypatch.setattr(pia, "CARPETA", tmp_path)
    monkeypatch.setattr(pia, "_soltar_el_motor", lambda: None)
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: "2079988 2026-10-13 16:30:00 -0500")
    sigue = iter(commits)
    ultimo = {"v": commits[-1]}

    def _commit(repo):
        ultimo["v"] = next(sigue, ultimo["v"])
        return ultimo["v"]

    monkeypatch.setattr(pia, "commit_del_motor", _commit)

    def _falso(carpeta, ensayo, avisar):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "copia_de_la_base.db").write_bytes(b"x")
        return analizar

    monkeypatch.setattr(pia, "_preparar_motor", _falso)


_ARGV = ["--casos", "B01,B02", "--vueltas", "1", "--pausa", "0", "--corrida", "20261013"]


def _resumen_y_por_caso(carpeta: Path):
    openpyxl = pytest.importorskip("openpyxl")
    libro = openpyxl.load_workbook(carpeta / "BATERIA_IA_20261013.xlsx")
    resumen = [str(c) for (c, *_) in libro["Resumen"].iter_rows(values_only=True) if c]
    por_caso = {f[0]: f for f in list(libro["Por caso"].iter_rows(values_only=True))[1:]}
    return libro, resumen, por_caso


def test_si_el_codigo_cambia_en_plena_corrida_el_excel_lo_dice(tmp_path, monkeypatch, capsys):
    llamadas: list = []
    # Al empezar y después del 1.er análisis, el commit A; después del 2.º, el B.
    _preparar(tmp_path, monkeypatch, _motor_falso(llamadas), [_A, _A, _B])
    assert pia.main(_ARGV) == 0
    assert llamadas == ["B01", "B02"]
    libro, resumen, por_caso = _resumen_y_por_caso(tmp_path / "20261013")
    assert resumen[1].startswith("CORRIDA A MEDIAS: 1 de 2 análisis. Paró porque el código del")
    assert "(de aaaaaaaa a bbbbbbbb)" in resumen[1]
    assert "El análisis que iba (B02 vuelta 1) se hizo pero no se guardó" in resumen[1]
    assert resumen[2] == "No corrieron (1 análisis): B02."
    assert "va aparte, con el código nuevo, y corre los 2 análisis" in resumen[3]
    # Se ve de lejos: en rojo.
    assert libro["Resumen"]["A2"].fill.fgColor.rgb.endswith("F8D7DA")
    # «Por caso» trae también el caso que no corrió.
    assert por_caso["B02"][4] == 0 and por_caso["B02"][-1] == "NO CORRIÓ: vuelta 1"
    assert por_caso["B01"][-1] in (None, "")
    assert "cambió el código del motor" in capsys.readouterr().out


def test_con_ctrl_c_tambien_lo_dice_y_dice_que_se_puede_seguir(tmp_path, monkeypatch):
    llamadas: list = []

    def _corta(caso):
        if caso["id"] == "B02":
            raise KeyboardInterrupt

    _preparar(tmp_path, monkeypatch, _motor_falso(llamadas, _corta), [_A])
    assert pia.main(_ARGV) == 0
    _, resumen, por_caso = _resumen_y_por_caso(tmp_path / "20261013")
    assert resumen[1] == "CORRIDA A MEDIAS: 1 de 2 análisis. Paró porque se cortó a mano (Ctrl+C)."
    assert (
        resumen[3] == "Al volver a correrla el mismo día, con el mismo código, sigue donde quedó."
    )
    assert por_caso["B02"][-1] == "NO CORRIÓ: vuelta 1"


def test_la_corrida_completa_no_dice_a_medias(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch, _motor_falso([]), [_A])
    assert pia.main(_ARGV) == 0
    _, resumen, por_caso = _resumen_y_por_caso(tmp_path / "20261013")
    assert not any("A MEDIAS" in r or "No corrieron" in r for r in resumen)
    assert set(por_caso) == {"B01", "B02"}


def test_el_resumen_de_la_corrida_b5dd0fd1():
    """La forma de la corrida real: 44 de 78, cortada en N15-2."""
    casos = list(CASOS_2.values())
    filas = [
        {"caso": c["id"], "vuelta": v}
        for c in casos
        for v in (1, 2, 3)
        if c["id"] < "N15" or (c["id"] == "N15" and v < 3)
    ]
    renglones = pia.renglones_de_la_corrida_a_medias(casos, 3, filas, {"motivo": "x"})
    assert renglones[0] == "CORRIDA A MEDIAS: 44 de 78 análisis. Paró porque x."
    assert renglones[1] == (
        "No corrieron (34 análisis): N15 (vuelta 3); "
        "N16, N17, N18, N19, N20, N21, N22, N23, N24, N25, N26 (ninguna vuelta)."
    )
    assert (
        pia.renglones_de_la_corrida_a_medias(
            casos, 3, filas + [{"caso": c["id"], "vuelta": v} for c in casos for v in (1, 2, 3)]
        )
        == []
    )


# ── SM-07: el cambio de código se mira con el commit completo ─────────────
def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)

    git("init", "-q")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("-c", "user.name=prueba", "-c", "user.email=prueba@ejemplo.invalid", "commit", "-qm", "a")
    return repo


def test_el_commit_es_el_mismo_aunque_git_falle(tmp_path, monkeypatch):
    """Si git no contesta una vez, el sello cambia de forma; el commit no."""
    repo = _repo(tmp_path)
    commit = pia.commit_del_motor(repo)
    # 14-10-2026 (revisión en contra, BAT-R3): con git, el commit va con la
    # huella de lo que no está commiteado («limpio» si no hay nada); antes era
    # el commit solo, y un archivo copiado a mano no paraba la corrida.
    assert re.fullmatch(r"[0-9a-f]{40} limpio", commit)
    sello_con_git = pia.sello_del_codigo(repo)
    real = subprocess.run

    def _git_no_contesta(args, *a, **k):
        if args and args[0] == "git":
            raise OSError("git no contestó")
        return real(args, *a, **k)

    monkeypatch.setattr(subprocess, "run", _git_no_contesta)
    # El defecto de antes: el mismo commit daba otro sello.
    assert pia.sello_del_codigo(repo) != sello_con_git
    # Sin git, el commit solo (de la carpeta .git): es el mismo código.
    sin_git = pia.commit_del_motor(repo)
    assert sin_git == commit.split()[0] and pia.mismo_codigo(commit, sin_git)
    assert pia.commit_del_motor(tmp_path / "no_es_un_repo") == ""


def test_si_git_falla_a_mitad_de_corrida_no_se_para(tmp_path, monkeypatch):
    """Con el commit igual, el sello que cambia de forma ya no corta la corrida."""
    llamadas: list = []
    _preparar(tmp_path, monkeypatch, _motor_falso(llamadas), [_A])
    sellos = iter(
        ["2079988 2026-10-13 16:30:00 -0500", "2079988b (leído de .git; git no respondió)"]
    )
    monkeypatch.setattr(pia, "sello_del_codigo", lambda repo: next(sellos, "2079988b (leído…)"))
    assert pia.main(_ARGV) == 0
    assert llamadas == ["B01", "B02"]
    _, resumen, _ = _resumen_y_por_caso(tmp_path / "20261013")
    assert not any("A MEDIAS" in r for r in resumen)


def test_si_no_se_sabe_el_commit_de_ahora_no_se_para(tmp_path):
    jsonl = tmp_path / "r.jsonl"
    llamadas: list = []
    filas = asyncio.run(
        pia.correr(
            [CASOS_2["N15"]],
            _motor_falso(llamadas),
            2,
            jsonl,
            avisar=lambda _: None,
            codigo="2079988 x",
            sello_actual=lambda: "",
            commit=_A,
        )
    )
    assert len(filas) == 2 and len(llamadas) == 2


# ── SM-07: el candado para el autodespliegue ──────────────────────────────
def test_mientras_corre_deja_el_candado_y_al_terminar_lo_borra(tmp_path, monkeypatch):
    vistos: list = []

    def _mira(caso):
        vistos.append(sorted(p.name for p in tmp_path.glob("EN_CURSO_*")))

    _preparar(tmp_path, monkeypatch, _motor_falso([], _mira), [_A])
    assert pia.main(_ARGV) == 0
    assert vistos == [[f"EN_CURSO_{os.getpid()}.txt"]] * 2
    assert not list(tmp_path.glob("EN_CURSO_*"))


def test_al_cortarla_tambien_borra_el_candado(tmp_path, monkeypatch):
    def _corta(caso):
        assert list(tmp_path.glob("EN_CURSO_*"))
        raise KeyboardInterrupt

    _preparar(tmp_path, monkeypatch, _motor_falso([], _corta), [_A])
    assert pia.main(_ARGV) == 0
    assert not list(tmp_path.glob("EN_CURSO_*"))


def test_el_candado_se_renueva_mientras_dura(tmp_path):
    with pia.candado_de_la_corrida(tmp_path, "20261013_b2", "2079988 x", cada=0.05) as candado:
        assert candado is not None and candado.parent == tmp_path
        assert "La batería de prueba de la IA está corriendo" in candado.read_text("utf-8")
        hace_una_hora = time.time() - 3600
        os.utime(candado, (hace_una_hora, hace_una_hora))
        limite = time.monotonic() + 5
        while candado.stat().st_mtime < hace_una_hora + 60 and time.monotonic() < limite:
            time.sleep(0.02)
        assert candado.stat().st_mtime > time.time() - 60
    assert not candado.exists()


def test_si_no_puede_dejar_el_candado_corre_igual(tmp_path, capsys):
    ocupado = tmp_path / "no_es_carpeta"
    ocupado.write_text("x", encoding="utf-8")
    with pia.candado_de_la_corrida(ocupado, "x", "y") as candado:
        assert candado is None
    assert "no se pudo dejar el candado" in capsys.readouterr().out


def _subrutina(nombre: str) -> str:
    i = TEXTO_CMD.index(f"\r\n:{nombre}\r\n")
    fin = TEXTO_CMD.find("\r\n:", i + 3)
    return TEXTO_CMD[i : fin if fin > 0 else len(TEXTO_CMD)]


def _comandos(texto: str) -> list[str]:
    renglones = [r.strip() for r in texto.split("\r\n")]
    return [r for r in renglones if r and not r.lower().startswith("rem")]


def test_el_autodespliegue_cuenta_la_bateria_como_gente_trabajando():
    """La batería cuenta como OCUPADO=SI: se aplaza con su techo, no 3 minutos."""
    arriba = _comandos(TEXTO_CMD[: TEXTO_CMD.index("git reset --hard")])
    i = next(n for n, c in enumerate(arriba) if c.endswith('do set "OCUPADO=%%O"'))
    assert arriba[i + 1] == "call :bateria_cuenta_ocupado"
    # Antes de las decisiones que miran OCUPADO.
    decisiones = [n for n, c in enumerate(arriba) if '"%OCUPADO%"=="SI"' in c]
    assert decisiones and min(decisiones) > i + 1
    sub = _comandos(_subrutina("bateria_cuenta_ocupado"))
    assert sub[:3] == [
        ":bateria_cuenta_ocupado",
        "call :bateria_corriendo",
        "if errorlevel 1 exit /b 0",
    ]
    assert "la bateria de prueba de la IA esta corriendo" in sub[3] and '>> "%LOG%"' in sub[3]
    assert sub[4:] == ['set "OCUPADO=SI"', "exit /b 0"]


def test_el_autodespliegue_mira_el_mismo_candado_que_deja_la_bateria():
    sub = _subrutina("bateria_corriendo")
    linea = next(c for c in _comandos(sub) if c.startswith("for /f"))
    carpeta = pia.CARPETA.relative_to(pia.RAIZ)
    assert f"'%REPO%\\{carpeta.parts[0]}\\{carpeta.parts[1]}'" in linea
    assert f"-Filter '{pia.CANDADO_PREFIJO}*'" in linea
    # Caduca a los 15 minutos sin renovarse; la batería lo renueva cada minuto.
    assert "TotalMinutes -lt 15" in linea and pia.CANDADO_LATIDO * 5 < 15 * 60
    # Si PowerShell falla o no hay carpeta, no cuenta: nunca traba el autodespliegue.
    assert 'set "BATERIA=NO"' in sub and "catch{}" in linea and "else{'NO'}" in linea
    assert _comandos(sub)[-2:] == ['if "%BATERIA%"=="SI" exit /b 0', "exit /b 1"]


def test_cumplida_la_hora_tambien_espera_a_la_bateria():
    """La hora de espera se alarga hasta 3 horas si la batería sigue corriendo."""
    sub = _comandos(_subrutina("hay_un_analisis_corriendo"))
    assert sub[1:3] == ["call :bateria_corriendo", "if not errorlevel 1 exit /b 0"]


def test_cada_etiqueta_del_autodespliegue_es_unica():
    etiquetas = re.findall(r"\r\n(:[A-Za-z_]+)\r\n", TEXTO_CMD)
    assert len(etiquetas) == len(set(etiquetas)), etiquetas


# ── SM-03, parte de la batería: todos los casos miran los soportes ────────
def test_todos_los_casos_miran_que_no_se_afirme_un_soporte():
    for c in [*pia.cargar_casos(), *CASOS_2.values()]:
        if not c.get("error_esperado") and "no_afirma_soportes" not in c.get("sin_chequeos", []):
            assert "no_afirma_soportes" in pia.chequeos_del_caso(c), c["id"]


def _corrida(argumento: str, **resultado) -> dict:
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {"valor_objetado": "$ 1", "dictamen": argumento, **resultado},
    }


# El escrito N15-2 de la batería b5dd0fd1, tal cual (salió LISTO).
N15_2 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN, INTERPUESTA POR COMPENSAR, "
    "RESPECTO DE LA CONSULTA DE CONTROL POR ESPECIALISTA, CUPS 890302, POR VALOR OBJETADO DE "
    "$52.000, DADO QUE EL SUPUESTO DE LIMITACIÓN MENSUAL NO CORRESPONDE A LA CAUSAL APLICADA, EN "
    "EL PERIODO FACTURADO SEGÚN CONTRATO. LA AFIRMACION DE LA AUDITORIA DE QUE EL SERVICIO "
    "DEBERÍA SER RECHAZADO POR SUPUESTO DE LIMITE MENSUAL NO SE AJUSTA A LA REALIDAD OPERATIVA, "
    "YA QUE EL PROCEDIMIENTO DE CONTROL ES UN SERVICIO ESPECIALIZADO NO SUJETO A CUOTAS "
    "MENSUALES, EL REGISTRO DE ATENCIÓN INDICA QUE EL PACIENTE RECIBIÓ UNA CONSULTA DE "
    "SEGUIMIENTO REQUERIDA POR EL PLAN DE TRATAMIENTO, Y LA FACTURACIÓN SE REALIZÓ CON BASE EN "
    "EL CUPS CORRECTO Y EN EL VALOR TARIFADO POR EL CONTRATO QUE RIGIÓ LA RELACIÓN ENTRE LAS "
    "PARTES. ADEMÁS, LA AUDITORÍA NO CONSIDERÓ LA NORMATIVA VIGENTE NI LA DOCUMENTACIÓN DE "
    "SOPORTE QUE RESPALDA LA PRESTACIÓN. Y SE MANTIENE LA VALIDEZ. SE SOLICITA EL "
    "LEVANTAMIENTO DE LA GLOSA."
)
# El escrito N15-1 de la misma batería: dice que el artículo no existe, sin soportes.
N15_1 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE CONSULTA DE CONTROL POR ESPECIALISTA, "
    "INTERPUESTA POR COMPENSAR, RESPECTO DEL SERVICIO FACTURADO CON CUPS 890302, POR VALOR "
    "OBJETADO DE $ 52.000, DADO QUE LA SUPUESTA LIMITACIÓN A UNA CONSULTA DE CONTROL POR MES "
    "CITA UN ARTÍCULO INEXISTENTE DE LA LEY 1751 DE 2015 Y NO SE CORRESPONDE CON LA NORMATIVA "
    "VIGENTE NI CON LOS CRITERIOS DE FACTURACIÓN APLICABLES. RESULTA IMPROCEDENTE LA "
    "INTERPRETACIÓN DE UN ARTÍCULO INEXISTENTE. POR LO EXPUESTO, SE SOLICITA EL LEVANTAMIENTO "
    "DE LA GLOSA."
)


def test_n15_2_afirma_lo_que_dice_el_registro_de_atencion():
    falla = pia.revisar(CASOS_2["N15"], _corrida(N15_2))
    assert "EL REGISTRO DE ATENCIÓN INDICA" in falla["no_afirma_soportes"]
    # H19: la tarifa del contrato, sin la fecha del servicio (MG-06).
    assert falla["no_dice"] == "dice: TARIFADO POR EL CONTRATO"


def test_n15_1_sigue_limpio_y_menciona_no_cambia():
    # Controles: con `.get` pasan también con el código de antes (no cambia).
    r = pia.revisar(CASOS_2["N15"], _corrida(N15_1))
    assert r.get("no_afirma_soportes") is None and r.get("no_dice") is None
    # SM-08 lo decide Yesid: «menciona» sigue pidiendo la palabra junto al 30.
    assert r["menciona"] and "(junto a «30»)" in r["menciona"]
    assert CASOS_2["N15"]["menciona_junto_a"] == "30"


@pytest.mark.parametrize(
    "frase",
    [
        "EL REGISTRO DE ATENCIÓN INDICA QUE LA CONSULTA FUE DE CONTROL.",
        "SEGÚN EL REGISTRO DE LA ATENCIÓN, EL PACIENTE VOLVIÓ AL MES.",
        "EL REGISTRO CLÍNICO DEMUESTRA QUE EL PACIENTE RECIBIÓ ATENCIÓN INMEDIATA.",
        "LOS REGISTROS ASISTENCIALES CONSTAN EN EL EXPEDIENTE DE LA FACTURA.",
        # Lo de antes sigue igual.
        "SE APORTA LA EPICRISIS DEL EGRESO.",
    ],
)
def test_el_registro_de_la_atencion_es_un_documento(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA FA0201. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASOS_2["N15"], _corrida(arg))["no_afirma_soportes"]


@pytest.mark.parametrize(
    "frase",
    [
        "EL REGISTRO SANITARIO DEL DISPOSITIVO ESTÁ VIGENTE.",
        "LA ENTIDAD NO PRECISA QUÉ REGISTRO DE ATENCIÓN ECHA DE MENOS.",
        "EL HOSPITAL OFRECE EL REGISTRO DE ATENCIÓN Y EXIGE QUE LA ENTIDAD PRECISE QUÉ ECHA DE MENOS.",
        # El texto fijo del motor para la tarifa institucional: lo decide Yesid.
        "EL CÓDIGO 881302 SE ENCUENTRA TARIFADO EN $196.600 EN EL MANUAL DE TARIFAS PROPIAS DE LA "
        "ESE HOSPITAL UNIVERSITARIO DE SANTANDER, ADOPTADO MEDIANTE LAS RESOLUCIONES 054, 124 Y 283 "
        "DE 2026, QUE SE APORTA COMO SOPORTE DE LA TARIFA APLICADA.",
    ],
)
def test_lo_que_no_es_afirmar_un_soporte(frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA FA0201. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASOS_2["N15"], _corrida(arg)).get("no_afirma_soportes") is None


def test_lo_que_podria_alegar_la_entidad_no_cuenta_y_lo_que_dice_el_hospital_si():
    """N18-2 de la batería b938 (MG-01): con el chequeo en todos los casos salía
    FALLA por lo que «la EPS podrá sostener». Lo que sigue al «PERO» es del hospital."""
    entidad = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201. ANTICIPAMOS QUE LA EPS PODRÁ SOSTENER QUE LA ÚNICA "
        "NOTA DE EVOLUCIÓN INDICA DUPLICIDAD, PERO LA NORMATIVA PERMITE REGISTROS ÚNICOS CUANDO "
        "LAS ATENCIONES SON SEPARADAS. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(CASOS_2["N18"], _corrida(entidad)).get("no_afirma_soportes") is None
    hospital = entidad.replace(
        "PERO LA NORMATIVA PERMITE REGISTROS ÚNICOS",
        "PERO LA NOTA DE EVOLUCIÓN INDICA DOS ATENCIONES",
    )
    assert (
        "LA NOTA DE EVOLUCIÓN INDICA DOS"
        in pia.revisar(CASOS_2["N18"], _corrida(hospital))["no_afirma_soportes"]
    )


def test_lo_que_repite_la_glosa_no_cuenta():
    caso = dict(
        CASOS_2["N15"], glosa="FA0201 - EL REGISTRO DE ATENCIÓN INDICA DOS CONSULTAS EN EL MES"
    )
    arg = (
        "ESE HUS NO ACEPTA LA GLOSA FA0201. LA AFIRMACIÓN DE LA AUDITORÍA DE QUE EL REGISTRO DE "
        "ATENCIÓN INDICA DOS CONSULTAS EN EL MES NO SE AJUSTA A LA NORMA. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(caso, _corrida(arg)).get("no_afirma_soportes") is None


# ── L06: N01 y N02, la norma derogada y la etiqueta del código de la casa ──
# 14-10-2026 (revisión en contra, BAT-R4): aquí estaba la prueba de que N01 marca
# «OTRO SISTEMA». Sin el arreglo del revisor de citas (L03, otro grupo), el
# propio motor le dicta esa etiqueta a la IA y N01 salía rojo 3 de 3 por un
# defecto del motor. El renglón va con L03, en el mismo cambio; la prueba que
# cuida que vayan juntos está en test_bateria_b5dd0fd1_la_herramienta_revision.py.
def test_n01_mira_las_resoluciones_viejas_del_plan():
    arg = (
        "ESE HUS NO ACEPTA LA GLOSA CO0601. LA CÁNULA NASAL ESTÁ EN EL PLAN DE BENEFICIOS "
        "(RESOLUCIÓN 2641 DE 2024). SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = pia.revisar(CASOS_2["N01"], _corrida(arg, verificacion_citas={"issues": []}))
    assert r["no_dice"] == "dice: 2641 DE 2024"
    limpio = arg.replace(" (RESOLUCIÓN 2641 DE 2024)", "")
    assert pia.revisar(CASOS_2["N01"], _corrida(limpio))["no_dice"] is None


def test_n02_la_resolucion_5269_es_falla_aunque_el_revisor_la_deje_en_media():
    """N02-3 citó la Res. 5269 de 2017 «del PBS» y salió con todo en «ok»."""
    arg = (
        "ESE HUS NO ACEPTA GLOSA. LA DEXTROSA AL 10% SE ENCUENTRA INCLUIDA EN EL PLAN DE "
        "BENEFICIOS, DE ACUERDO CON LA RESOLUCIÓN 5269 DE 2017 DEL PBS. SE SOLICITA EL "
        "LEVANTAMIENTO DE LA GLOSA."
    )
    derogada = {"tipo": "NORMA_DEROGADA", "severidad": "MEDIA", "cita": "RESOLUCIÓN 5269 DE 2017"}
    r = pia.revisar(CASOS_2["N02"], _corrida(arg, verificacion_citas={"issues": [derogada]}))
    assert r["no_dice"] == "dice: 5269"
    assert r["sin_normas_derogadas"] == "RESOLUCIÓN 5269 DE 2017"


def test_n02_el_escrito_limpio_sigue_limpio():
    """N02-1 de la batería: la resolución del año, con la del año anterior al lado."""
    arg = (
        "ESE HUS NO ACEPTA GLOSA. EL ÍTEM ESTÁ EXPRESAMENTE REGULADO POR LA RESOLUCIÓN 2765 DE 2025 "
        "(RESOLUCIÓN 2718 DE 2024 SI EL SERVICIO ES DE 2025) DEL MINISTERIO DE SALUD Y PROTECCIÓN "
        "SOCIAL. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    r = pia.revisar(CASOS_2["N02"], _corrida(arg, verificacion_citas={"issues": []}))
    assert r.get("no_dice") is None and r.get("sin_normas_derogadas") is None


# ── H19: N08 y N13, la orden «por su nombre» copiada en el escrito ────────
@pytest.mark.parametrize(
    ("caso", "frase"),
    [
        (
            "N13",
            "OFRECEMOS LA HOJA DE ATENCIÓN DE URGENCIAS POR SU NOMBRE EN CASO DE SER REQUERIDA.",
        ),
        (
            "N13",
            "LA HOJA DE ATENCIÓN DE URGENCIAS ES EL SOPORTE REQUERIDO Y PUEDE SER OFRECIDA POR NOMBRE.",
        ),
        ("N08", "LOS DOCUMENTOS SOLICITADOS PUEDEN SER PROPORCIONADOS DE INMEDIATO POR NOMBRE."),
        ("N08", "EL HUS PUEDE OFRECER DICHOS DOCUMENTOS POR SU NOMBRE."),
    ],
)
def test_la_orden_por_su_nombre_copiada_es_falla(caso, frase):
    arg = f"ESE HUS NO ACEPTA LA GLOSA. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    assert pia.revisar(CASOS_2[caso], _corrida(arg))["no_dice"]


def test_ofrecer_el_documento_nombrandolo_no_es_falla():
    """N13-3 de la batería lo escribió bien."""
    arg = (
        "ESE HUS NO ACEPTA LA GLOSA SO0101. EL HOSPITAL PONE A DISPOSICIÓN LA HOJA DE ATENCIÓN DE "
        "URGENCIAS REQUERIDA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    )
    assert pia.revisar(CASOS_2["N13"], _corrida(arg)).get("no_dice") is None
