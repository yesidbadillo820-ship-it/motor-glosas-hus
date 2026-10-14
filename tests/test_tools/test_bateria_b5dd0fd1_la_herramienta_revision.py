"""La batería de prueba de la IA: lo que encontró la revisión en contra del
arreglo de la batería b5dd0fd1 (14-10-2026).

El arreglo puso el chequeo «no afirma soportes» en todos los casos y le enseñó
el «registro de atención». La revisión en contra encontró que, al hacerlo:

- BAT-R1: dejaba de contar lo que el hospital afirma después de nombrar a la
  entidad («CONTRARIO A LO QUE LA EPS AFIRMA, LA HISTORIA CLÍNICA DEMUESTRA…»),
  porque usaba para todo una regla del freno del motor que el motor solo usa
  con «RESPALDADO / SOPORTADO / FUNDAMENTADO».
- BAT-R2: contaba como falla lo negado, lo puesto como condición y el «SEGÚN»
  de una norma o de la entidad. Salían en rojo la fórmula aprobada del cobro
  doble (MG-01) y el ofrecimiento aprobado del documento (MG-02).
- BAT-R3: un archivo del motor copiado a mano en plena corrida, sin commit, ya
  no paraba la batería.
- BAT-R4: la etiqueta «otro sistema» en N01 iba sin el arreglo del revisor de
  citas que la quita (L03, otro grupo): N01 salía rojo por un defecto del motor.
- BAT-R5: docs/BATERIA_PRUEBA_IA.md no decía lo que ahora mira cada caso.
- BAT-R6: la razón de la entidad dicha después del encabezado del motor («LA
  ENTIDAD PAGADORA OBJETA $ 52.000, DADO QUE… SOLO SE ADJUNTA UNA NOTA…») la
  contaban también las formas propias de la batería.

Todo se prueba sin la IA, con frases armadas y con escritos de las baterías
grabadas: casos inventados, sin pacientes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_ia as pia  # noqa: E402

CASOS_2 = {c["id"]: c for c in pia.cargar_casos(bateria="2")}


def _corrida(argumento: str) -> dict:
    return {
        "ok": True,
        "argumento": argumento,
        "bloques": [argumento],
        "resultado": {"valor_objetado": "$ 1", "dictamen": argumento},
    }


def _soportes(caso: str, frase: str):
    arg = f"ESE HUS NO ACEPTA LA GLOSA. {frase} SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    return pia.revisar(CASOS_2[caso], _corrida(arg)).get("no_afirma_soportes")


# ── BAT-R1: lo que el hospital afirma después de nombrar a la entidad ─────
@pytest.mark.parametrize(
    "frase",
    [
        # Con la rama del 14-10 daban «ok»; el motor deja NO LISTO las dos primeras.
        "CONTRARIO A LO QUE LA EPS AFIRMA, LA HISTORIA CLÍNICA DEMUESTRA LA ATENCIÓN DE URGENCIAS.",
        "LA ENTIDAD SEÑALA QUE LA HOJA NO FUE ENVIADA, ADEMÁS SE ADJUNTA LA HOJA DE ATENCIÓN DE "
        "URGENCIAS.",
        # El defecto de N15-2 con una entrada muy común: ni el motor lo ve.
        "CONTRARIO A LO QUE LA EPS AFIRMA, EL REGISTRO DE ATENCIÓN INDICA QUE EL PACIENTE "
        "PERMANECIÓ EN OBSERVACIÓN.",
        "LA ENTIDAD SOSTIENE QUE FALTA LA EPICRISIS, CUANDO LA HISTORIA CLÍNICA DEMUESTRA LA "
        "ESTANCIA.",
        # Lo que la entidad «podrá sostener» termina en la coma.
        "LA ENTIDAD PODRÁ SOSTENER QUE FALTA EL SOPORTE, Y LA HISTORIA CLÍNICA DEMUESTRA LA "
        "ATENCIÓN.",
    ],
)
def test_lo_que_afirma_el_hospital_despues_de_nombrar_a_la_entidad_es_falla(frase):
    assert _soportes("N13", frase)


def test_lo_que_la_eps_podra_sostener_sigue_sin_contar():
    """Control: N18-2 de la batería b938, tal cual (el motor lo deja LISTO)."""
    frase = (
        "ANTICIPAMOS QUE LA EPS PODRÁ SOSTENER QUE LA ÚNICA NOTA DE EVOLUCIÓN INDICA DUPLICIDAD, "
        "PERO LA NORMATIVA PERMITE REGISTROS ÚNICOS CUANDO LAS ATENCIONES SON SEPARADAS."
    )
    assert _soportes("N18", frase) is None


# ── BAT-R2: lo negado, la condición y el «según» de una norma ─────────────
@pytest.mark.parametrize(
    ("caso", "frase"),
    [
        # MG-01: la fórmula aprobada del cobro doble, con el verbo de lectura.
        (
            "N18",
            "EL HOSPITAL VERIFICARÁ SI EL REGISTRO DE ATENCIÓN INDICA DOS CONSULTAS Y, SI SE "
            "CONFIRMA EL COBRO DOBLE, RECONOCE ESE VALOR.",
        ),
        (
            "N18",
            "EL HOSPITAL REVISARÁ SI EL REGISTRO CLÍNICO DOCUMENTA DOS VALORACIONES; SI SE "
            "CONFIRMA EL COBRO DOBLE, RECONOCE ESE VALOR.",
        ),
        (
            "N18",
            "EN CASO DE QUE EL REGISTRO DE ATENCIÓN EVIDENCIA UNA SOLA CONSULTA, SE RECONOCERÁ EL "
            "VALOR.",
        ),
        (
            "N18",
            "EL HOSPITAL VERIFICARÁ SI EL REGISTRO DEL SERVICIO ESTÁ EN EL EXPEDIENTE Y, SI SE "
            "CONFIRMA, RECONOCE ESE VALOR.",
        ),
        # MG-02: lo que la entidad echa de menos no reposa, y se ofrece.
        (
            "N13",
            "EL REGISTRO DE ATENCIÓN QUE LA ENTIDAD ECHA DE MENOS NO REPOSA EN EL EXPEDIENTE "
            "ENVIADO, Y EL HOSPITAL OFRECE APORTAR LA HOJA DE ATENCIÓN DE URGENCIAS.",
        ),
        # «Según» una norma o la entidad no es un soporte del caso.
        (
            "N12",
            "SEGÚN EL PROTOCOLO DE TRIAGE DE LA RESOLUCIÓN 5596 DE 2015, LA ATENCIÓN INICIAL DE "
            "URGENCIAS NO REQUIERE AUTORIZACIÓN.",
        ),
        (
            "N16",
            "SEGÚN EL INFORME DE AUDITORÍA DE LA ENTIDAD, LA TARIFA NO CORRESPONDE; ESTO NO SE "
            "AJUSTA AL CONTRATO.",
        ),
    ],
)
def test_lo_negado_la_condicion_y_lo_que_dice_una_norma_no_son_falla(caso, frase):
    assert _soportes(caso, frase) is None


@pytest.mark.parametrize(
    "caso, frase",
    [
        ("N18", "NINGÚN REGISTRO DE ATENCIÓN INDICA QUE SE HAYA COBRADO DOS VECES."),
        ("N13", "NI LA EPICRISIS REGISTRA EL EGRESO, Y EL HOSPITAL OFRECE LA EPICRISIS."),
    ],
)
def test_lo_que_no_dice_un_documento_no_leido_tambien_es_falla(caso, frase):
    """Decir lo que un documento NO registra también es decir qué contiene, y
    nadie lo leyó (MG-02). El freno del motor lo deja NO LISTO
    (`glosa_service.donde_afirma_hechos_clinicos`), y la batería cuenta lo
    mismo que el freno. Al juntar las ramas del 14-10 esta prueba esperaba lo
    contrario, porque la rama de la batería no tenía todavía el freno del grupo
    de soportes. En N18 es además negar el cobro doble sin el registro (MG-01)."""
    assert _soportes(caso, frase) is not None


@pytest.mark.parametrize(
    "frase",
    [
        # Controles: lo que sí afirma un soporte sigue siendo falla.
        "SEGÚN LA HISTORIA CLÍNICA, EL PACIENTE PERMANECIÓ EN OBSERVACIÓN.",
        "SEGÚN EL INFORME DE PATOLOGÍA, LA LESIÓN ERA MALIGNA.",
        # «Si bien» no es una condición: afirma.
        "SI BIEN LA HISTORIA CLÍNICA DEMUESTRA LA ATENCIÓN, LA ENTIDAD INSISTE.",
        # «Sin embargo» no niega nada.
        "LA EPICRISIS, SIN EMBARGO, OBRA EN EL EXPEDIENTE.",
        "EL REGISTRO DE ATENCIÓN INDICA QUE LA CONSULTA FUE DE CONTROL.",
        "SE ANEXA LA EPICRISIS.",
    ],
)
def test_lo_que_si_afirma_un_soporte_sigue_siendo_falla(frase):
    assert _soportes("N13", frase)


def test_n15_2_sigue_en_falla():
    """El escrito que destapó todo esto (b5dd0fd1, N15-2) no se pierde."""
    frase = (
        "YA QUE EL PROCEDIMIENTO DE CONTROL ES UN SERVICIO ESPECIALIZADO NO SUJETO A CUOTAS "
        "MENSUALES, EL REGISTRO DE ATENCIÓN INDICA QUE EL PACIENTE RECIBIÓ UNA CONSULTA DE "
        "SEGUIMIENTO REQUERIDA POR EL PLAN DE TRATAMIENTO."
    )
    assert "EL REGISTRO DE ATENCIÓN INDICA" in _soportes("N15", frase)


# ── BAT-R6: la razón de la entidad después del encabezado del motor ───────
# b1009 N18-3, tal cual: el «DADO QUE» trae la queja de la entidad.
B1009_N18_3 = (
    "ESE HUS NO ACEPTA LA GLOSA FA0201 POR CONCEPTO DE FACTURACIÓN DE CONSULTAS DE CONTROL POR "
    "ESPECIALISTA, RESPECTO DEL CUAL LA ENTIDAD PAGADORA OBJETA $ 52.000, DADO QUE SE FACTURARON "
    "DOS CONSULTAS EL MISMO DÍA CON EL MISMO PROFESIONAL Y SOLO SE ADJUNTA UNA NOTA DE EVOLUCIÓN, "
    "LO QUE NO CONSTITUYE UNA CAUSA LEGÍTIMA DE DESCUENTO SEGÚN EL MANUAL ÚNICO DE GLOSAS. POR LO "
    "TANTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
)


def test_la_razon_de_la_entidad_no_la_cuentan_las_formas_de_la_bateria(monkeypatch):
    """Si el freno del motor deja de marcarla, el Excel tampoco la cuenta."""
    from app.services import few_shot_gold

    monkeypatch.setattr(few_shot_gold, "donde_afirma_soportes", lambda texto, desde=0: None)
    glosa = CASOS_2["N18"]["glosa"]
    assert pia._soportes_afirmados(B1009_N18_3, glosa) is None
    # Después de la coma vuelve a hablar el hospital: eso sí cuenta.
    hospital = B1009_N18_3.replace(
        "UNA NOTA DE EVOLUCIÓN, LO QUE NO",
        "UNA NOTA DE EVOLUCIÓN, Y SE ADJUNTA LA EPICRISIS, LO QUE NO",
    )
    m = pia._soportes_afirmados(hospital, glosa)
    assert m and hospital[m.start() :].startswith("SE ADJUNTA LA EPICRISIS")


def test_mientras_el_freno_la_marque_la_bateria_la_cuenta():
    """Lo que el freno del motor deja NO LISTO, la batería lo cuenta igual (13-10)."""
    from app.services.few_shot_gold import afirma_soportes

    falla = pia.revisar(CASOS_2["N18"], _corrida(B1009_N18_3)).get("no_afirma_soportes")
    assert bool(falla) == afirma_soportes(B1009_N18_3)


# ── BAT-R3: un archivo cambiado a mano en plena corrida también la para ────
def _git(repo: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "motor.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "motor.py")
    _git(
        repo,
        "-c",
        "user.name=prueba",
        "-c",
        "user.email=prueba@ejemplo.invalid",
        "commit",
        "-qm",
        "a",
    )
    return repo


def test_la_huella_cambia_con_lo_que_no_esta_commiteado(tmp_path):
    repo = _repo(tmp_path)
    limpio = pia.commit_del_motor(repo)
    commit, _, huella = limpio.partition(" ")
    assert len(commit) == 40 and huella == "limpio"
    (repo / "motor.py").write_text("x = 2\n", encoding="utf-8")
    cambiado = pia.commit_del_motor(repo)
    assert cambiado.split(" ")[0] == commit and cambiado != limpio
    assert not pia.mismo_codigo(limpio, cambiado)


def test_mismo_codigo_no_para_por_no_saber():
    a, b = "a" * 40, "b" * 40
    assert pia.mismo_codigo(f"{a} limpio", f"{a} limpio")
    assert not pia.mismo_codigo(f"{a} limpio", f"{a} 0123456789ab")
    assert not pia.mismo_codigo(f"{a} limpio", f"{b} limpio")
    # Git no contestó una de las veces: se compara solo el commit.
    assert pia.mismo_codigo(f"{a} limpio", a) and pia.mismo_codigo(a, f"{a} 0123456789ab")
    assert not pia.mismo_codigo(a, f"{b} limpio")
    # No se sabe: no se para.
    assert pia.mismo_codigo(f"{a} limpio", "") and pia.mismo_codigo("", a)


def test_un_archivo_copiado_a_mano_en_plena_corrida_la_para(tmp_path, monkeypatch):
    """Con la rama del 14-10 analizaba los tres y los guardaba con el sello de
    antes; con 13d9d10b paraba. Vuelve a parar, y el Excel dice por qué."""
    repo = _repo(tmp_path)
    monkeypatch.setattr(pia, "RAIZ", repo)
    monkeypatch.setattr(pia, "CARPETA", tmp_path / "pruebas_ia")
    monkeypatch.setattr(pia, "_soltar_el_motor", lambda: None)
    llamadas: list = []

    async def analizar(caso, factura):
        llamadas.append(caso["id"])
        if len(llamadas) == 1:
            (repo / "motor.py").write_text("x = 2\n", encoding="utf-8")
        arg = "ESE HUS NO ACEPTA LA GLOSA. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
        return {
            "ok": True,
            "resultado": {
                "dictamen": f"<h4>ARGUMENTACIÓN JURÍDICA</h4><div>{arg}</div>",
                "valor_objetado": "$ 1",
                "modelo_ia": "falso",
            },
        }

    def _preparar(carpeta, ensayo, avisar):
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "copia_de_la_base.db").write_bytes(b"x")
        return analizar

    monkeypatch.setattr(pia, "_preparar_motor", _preparar)
    argv = ["--casos", "B01,B02,B03", "--vueltas", "1", "--pausa", "0", "--corrida", "x"]
    assert pia.main(argv) == 0
    assert llamadas == ["B01"]
    jsonl = tmp_path / "pruebas_ia" / "x" / "resultados.jsonl"
    guardadas = (
        [json.loads(r) for r in jsonl.read_text("utf-8").splitlines() if r.strip()]
        if jsonl.exists()
        else []
    )
    assert guardadas == []
    openpyxl = pytest.importorskip("openpyxl")
    libro = openpyxl.load_workbook(tmp_path / "pruebas_ia" / "x" / "BATERIA_IA_x.xlsx")
    resumen = [str(c) for (c, *_) in libro["Resumen"].iter_rows(values_only=True) if c]
    assert resumen[1].startswith("CORRIDA A MEDIAS: 0 de 3 análisis.")
    assert "el mismo commit" in resumen[1] and "cambios sin commitear" in resumen[1]


# ── BAT-R4: «otro sistema» en N01 solo junto con el arreglo del revisor (L03) ──
def test_otro_sistema_en_n01_solo_con_el_arreglo_del_revisor_de_citas():
    """El motor le dicta a la IA «código de otro sistema FMQ0899-1» mientras el
    revisor de citas no acepte el «-1» de los códigos de la casa (L03). Si N01
    pide no decirlo sin ese arreglo, sale rojo por un defecto del motor. Con L03
    adentro, el renglón ya se puede poner (AJUSTE del verificador de L06)."""
    from app.services.citation_verifier import verificar_citas

    issues = verificar_citas("<p>LA CÁNULA NASAL FACTURADA ES LA CUPS FMQ0899-1.</p>")["issues"]
    el_motor_la_dicta = any("otro sistema" in str(i.get("sugerencia", "")) for i in issues)
    n01_la_prohibe = any("OTRO SISTEMA" in f.upper() for f in CASOS_2["N01"].get("no_dice", []))
    assert not (n01_la_prohibe and el_motor_la_dicta)


# ── BAT-R5: el documento de la batería dice lo que mira cada caso ──────────
def test_el_documento_de_la_bateria_esta_al_dia():
    """docs/BATERIA_PRUEBA_IA.md sale de la batería 1 y del código. Si esto falla,
    se regenera con `python tools/probar_ia.py --documento docs/BATERIA_PRUEBA_IA.md`."""
    escrito = (RAIZ / "docs" / "BATERIA_PRUEBA_IA.md").read_text(encoding="utf-8")
    assert escrito.replace("\r\n", "\n") == pia.documento_de_la_bateria(pia.cargar_casos())
