"""El freno del quality gate se decide sobre el escrito que de verdad se entrega.

10-12-2026, medición del gate en el PC (`MEDIR_QUALITY_GATE`, del 02-12 al 07-12). El
gate revisa el escrito de la IA y, si ninguna versión pasa, el motor le pone el freno
(NO LISTO). Pero DESPUÉS corren las redes del motor sobre el escrito, y una de ellas le
quita el rótulo de CUPS a un código que no está en el catálogo
(`glosa_service._neutralizar_cups_sin_respaldo`): «CUPS 730102» queda «código 730102».
El gate había frenado justo por ese «CUPS 730102»: el escrito salía NO LISTO por algo
que ya no tenía, y la misma red le cambiaba el texto al recuadro («1 cita(s) GRAVE(s)
inválida(s): código 730102»). 23 de los 104 frenos de esa semana nombraban un código así.

Lo que se cuida:
  · el freno lleva escondido lo que no pasó, y las redes no se lo pueden cambiar;
  · al final se vuelve a mirar: lo que el texto final ya no trae deja de frenar; si no
    queda nada, el freno se quita y el auditor lo lee en las correcciones;
  · lo que el motor no arregla sigue frenando, con el motivo al día;
  · un freno que no se puede leer, o una revisión que no se puede repetir, se queda.
"""

from __future__ import annotations

import pytest

from app.services import quality_gate_adapter as qga
from app.services.marcas_de_bloqueo import (
    MARCA_QUALITY_GATE_NO_APROBO,
    MOTIVO_QUALITY_GATE_NO_APROBO,
)
from app.services.quality_gate import QualityGateResult
from app.services.quality_gate.orchestrator import IntentoGeneracion
from app.services.quality_gate.post_validator import (
    PostCheckResult,
    PostValidationResult,
    check_citas_verificadas,
    citas_graves,
    es_cita_grave,
    post_validar_dictamen,
    razon_de_citas_graves,
)

ESCRITO_CON_CUPS = (
    "LA ESE HUS NO ACEPTA LA GLOSA FA0101. EL PROCEDIMIENTO CUPS 730102 FUE PRESTADO Y "
    "FACTURADO CONFORME A LO PACTADO, Y LA ENTIDAD PAGADORA OBJETA SIN APORTAR EVIDENCIA "
    "QUE DESVIRTUE LO FACTURADO. EL EXPEDIENTE CONTIENE LOS DOCUMENTOS QUE ACREDITAN LA "
    "ATENCION BRINDADA. EN CONSECUENCIA, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL "
    "PAGO INTEGRO DEL VALOR FACTURADO."
)


def _escrito(texto: str) -> str:
    return f'<div style="white-space:pre-wrap">{texto}</div>'


def _sin_la_voz_del_motor(html: str) -> str:
    from app.services.glosa_service import _sin_la_voz_del_motor as quitar

    return quitar(html)


def _gate(post: PostValidationResult, texto: str = ESCRITO_CON_CUPS) -> QualityGateResult:
    return QualityGateResult(
        estado="ESCALAR_HUMANO",
        dictamen_final=texto,
        modelo_final="stub",
        score_final=post.score,
        intentos=[
            IntentoGeneracion(
                numero=1,
                modelo_solicitado="groq",
                modelo_usado="stub",
                texto=texto,
                post_validation=post,
            )
        ],
    )


def _revision(*, citas: list[str] = (), otras: dict[str, str] | None = None):
    """Una revisión del gate: la de citas con las citas graves dadas, y otras que fallan."""
    checks: dict[str, PostCheckResult] = {}
    problematicas = [{"tipo": "CUPS_INEXISTENTE", "severidad": "ALTA", "cita": c} for c in citas]
    if citas:
        checks["citas"] = PostCheckResult(
            ok=False, severidad="ERROR", razon=razon_de_citas_graves(list(citas))
        )
    for nombre, razon in (otras or {}).items():
        checks[nombre] = PostCheckResult(ok=False, severidad="ERROR", razon=razon)
    checks["cierre"] = PostCheckResult(ok=True)
    return PostValidationResult(
        aprobado=False,
        checks=checks,
        citas_problematicas=problematicas,
        razones_rechazo=[f"[{n}] {c.razon}" for n, c in checks.items() if not c.ok],
        score=40,
    )


def _volver_a_mirar(dictamen: str):
    return qga.frenos_sobre_el_texto_final(
        dictamen, eps="FAMISANAR EPS", texto_del_escrito=_sin_la_voz_del_motor
    )


# ── La regla de las citas graves, en un solo sitio ───────────────────────────


def test_lo_grave_es_lo_alto_y_la_norma_sin_comprobar():
    assert es_cita_grave({"severidad": "ALTA", "tipo": "CUPS_INEXISTENTE"})
    assert es_cita_grave({"severidad": "MEDIA", "tipo": "NORMA_SIN_VERIFICAR"})
    assert not es_cita_grave({"severidad": "MEDIA", "tipo": "NORMA_DEROGADA"})
    assert razon_de_citas_graves(["A", "B", "C", "D"]) == (
        "4 cita(s) GRAVE(s) inválida(s): A, B, C"
    )


def test_el_cups_que_la_red_ya_rotulo_como_codigo_no_es_grave():
    assert citas_graves("EL PROCEDIMIENTO CUPS 730102 FUE PRESTADO.") == ["CUPS 730102"]
    assert citas_graves("EL PROCEDIMIENTO CÓDIGO 730102 FUE PRESTADO.") == []


def test_la_revision_del_gate_sigue_diciendo_lo_mismo():
    post = post_validar_dictamen(ESCRITO_CON_CUPS, eps="FAMISANAR EPS")
    assert post.checks["citas"].razon == "1 cita(s) GRAVE(s) inválida(s): CUPS 730102"
    assert not post.aprobado


# ── El freno lleva escondido lo que no pasó ──────────────────────────────────


def test_el_freno_lleva_lo_que_no_paso_y_se_ve_igual():
    r = _gate(_revision(citas=["CUPS 730102"], otras={"valores_fabricados": "cifra inventada"}))
    recuadro = qga.recuadro_no_aprobado(r)
    assert MARCA_QUALITY_GATE_NO_APROBO in recuadro
    assert "• 1 cita(s) GRAVE(s) inválida(s): CUPS 730102" in recuadro
    assert "• cifra inventada" in recuadro
    hallado = qga._PAT_FRENO.search(recuadro)
    assert hallado and hallado.group(0) == recuadro  # el recuadro entero, nada más
    datos = qga._desempacar(hallado.group(1))
    assert datos["errores"][0] == {
        "revision": "citas",
        "razon": "1 cita(s) GRAVE(s) inválida(s): CUPS 730102",
        "citas": ["CUPS 730102"],
    }
    nota = qga.nota_de_seccion_no_aprobada("TA0201", r)
    assert f"{MARCA_QUALITY_GATE_NO_APROBO} — sección del TA0201" in nota
    assert qga._desempacar(qga._PAT_FRENO.search(nota).group(1))["codigo"] == "TA0201"


def test_lo_que_una_red_le_cambie_al_recuadro_no_cambia_lo_escondido():
    r = _gate(_revision(citas=["CUPS 730102"]))
    recuadro = qga.recuadro_no_aprobado(r).replace("CUPS 730102", "código 730102")
    datos = qga._desempacar(qga._PAT_FRENO.search(recuadro).group(1))
    assert datos["errores"][0]["citas"] == ["CUPS 730102"]


# ── Al final se vuelve a mirar ───────────────────────────────────────────────


def test_si_el_texto_final_ya_no_trae_la_cita_el_freno_se_quita():
    r = _gate(_revision(citas=["CUPS 730102"]))
    dictamen = _escrito(ESCRITO_CON_CUPS.replace("CUPS 730102", "CÓDIGO 730102"))
    final, avisos = _volver_a_mirar(dictamen + qga.recuadro_no_aprobado(r))
    assert final == dictamen
    assert MARCA_QUALITY_GATE_NO_APROBO not in final
    assert avisos == [
        "El escrito no había pasado el quality gate por «CUPS 730102», y el texto final ya "
        "no lo trae: el motor lo corrigió después del gate. Eso ya no lo deja NO LISTO."
    ]


def test_si_el_texto_final_todavia_la_trae_el_freno_se_queda_igual():
    r = _gate(_revision(citas=["CUPS 730102"]))
    dictamen = _escrito(ESCRITO_CON_CUPS) + qga.recuadro_no_aprobado(r)
    assert _volver_a_mirar(dictamen) == (dictamen, [])


def test_el_recuadro_no_cuenta_como_escrito():
    """El recuadro nombra la cita objetada; si se revisara con el escrito, nunca se iría."""
    r = _gate(_revision(citas=["CUPS 730102"]))
    final, _ = _volver_a_mirar(
        _escrito("SE SOLICITA EL LEVANTAMIENTO.") + qga.recuadro_no_aprobado(r)
    )
    assert MARCA_QUALITY_GATE_NO_APROBO not in final


def test_si_queda_una_de_dos_el_freno_dice_solo_la_que_queda():
    r = _gate(_revision(citas=["CUPS 730102", "CUPS 734106"]))
    escrito = _escrito(
        ESCRITO_CON_CUPS.replace("CUPS 730102", "CÓDIGO 730102") + " EL INSUMO CUPS 734106 SE USÓ."
    )
    final, avisos = _volver_a_mirar(escrito + qga.recuadro_no_aprobado(r))
    caja = qga._PAT_FRENO.search(final).group(0)
    assert "• 1 cita(s) GRAVE(s) inválida(s): CUPS 734106" in caja
    assert "730102" not in caja
    assert "«CUPS 730102»" in avisos[0] and "sigue frenándolo" in avisos[0]


def test_lo_que_el_motor_no_arregla_sigue_frenando():
    r = _gate(_revision(citas=["CUPS 730102"], otras={"valores_fabricados": "cifra inventada"}))
    escrito = _escrito(ESCRITO_CON_CUPS.replace("CUPS 730102", "CÓDIGO 730102"))
    final, avisos = _volver_a_mirar(escrito + qga.recuadro_no_aprobado(r))
    caja = qga._PAT_FRENO.search(final).group(0)
    assert MARCA_QUALITY_GATE_NO_APROBO in caja
    assert "• cifra inventada" in caja and "GRAVE" not in caja
    assert len(avisos) == 1 and "sigue frenándolo" in avisos[0]


def test_la_seccion_de_varios_codigos_se_vuelve_a_mirar_igual():
    r = _gate(_revision(citas=["CUPS 730102"]))
    nota = qga.nota_de_seccion_no_aprobada("TA0201", r)
    escrito = _escrito(ESCRITO_CON_CUPS.replace("CUPS 730102", "CÓDIGO 730102"))
    final, avisos = _volver_a_mirar(escrito + nota)
    assert final == escrito
    assert avisos[0].startswith("La sección del TA0201 no había pasado el quality gate")


@pytest.mark.parametrize(
    "freno",
    [
        # De antes de este arreglo: sin lo escondido.
        '<div style="background:#fee2e2;">⛔ ' + MARCA_QUALITY_GATE_NO_APROBO + "</div>",
        # Lo escondido no se puede leer.
        '<div data-freno-del-gate="no-es-base64!">⛔ ' + MARCA_QUALITY_GATE_NO_APROBO + "</div>",
        '<div data-freno-del-gate="">⛔ ' + MARCA_QUALITY_GATE_NO_APROBO + "</div>",
    ],
    ids=["sin-datos", "datos-rotos", "vacio"],
)
def test_un_freno_que_no_se_puede_leer_se_queda(freno):
    dictamen = _escrito("SE SOLICITA EL LEVANTAMIENTO.") + freno
    assert _volver_a_mirar(dictamen) == (dictamen, [])


def test_sin_las_citas_de_la_revision_no_se_adivina():
    """Si el gate no dejó las citas (una revisión armada a mano), se queda como está."""
    post = _revision(citas=["CUPS 730102"])
    post.citas_problematicas = [{"tipo": "CUPS_INEXISTENTE", "severidad": "ALTA", "cita": ""}]
    dictamen = _escrito("SE SOLICITA EL LEVANTAMIENTO.") + qga.recuadro_no_aprobado(_gate(post))
    assert _volver_a_mirar(dictamen) == (dictamen, [])


# ── El análisis completo, con la bandera ─────────────────────────────────────

TEXTO_CON_EL_CODIGO = "FA0101 $ 7.700,00 FALTA SOPORTE DEL SERVICIO 730102 ENTREGADO AL PACIENTE"


@pytest.fixture(autouse=True)
def _sin_reversa(tmp_path, monkeypatch):
    monkeypatch.setattr(qga, "APAGADO_A_MANO", tmp_path / "quality_gate_apagado.txt")


def _entorno(monkeypatch):
    from tests.test_services.test_multi_codigo import _instalar_stub_ia, _preparar_entorno

    _preparar_entorno(monkeypatch)
    _instalar_stub_ia(monkeypatch, [])
    monkeypatch.setenv("QUALITY_GATE_ENABLED", "1")


def _gate_que_revisa_de_verdad(escrito: str, otras: dict[str, str] | None = None):
    async def gate(**kw):
        post = post_validar_dictamen(
            escrito,
            eps="FAMISANAR EPS",
            texto_glosa_input=kw["texto_glosa"],
            valor_objetado_input=kw["valor_objetado"],
            fuentes_adicionales=[kw.get("user_prompt") or ""],
        )
        for nombre, razon in (otras or {}).items():
            post.checks[nombre] = PostCheckResult(ok=False, severidad="ERROR", razon=razon)
        return _gate(post, escrito)

    return gate


async def _analizar(texto: str):
    from tests.test_services.test_multi_codigo import _CONTRATOS, _data, _servicio

    return await _servicio().analizar(_data(texto), contratos_db=_CONTRATOS)


async def test_el_cups_que_la_red_ya_corrigio_no_deja_no_listo(monkeypatch):
    from app.services.glosa_service import _bloqueos_para_radicar

    _entorno(monkeypatch)
    monkeypatch.setattr(
        qga, "ejecutar_con_quality_gate", _gate_que_revisa_de_verdad(ESCRITO_CON_CUPS)
    )
    r = await _analizar(TEXTO_CON_EL_CODIGO)
    assert "CUPS 730102" not in _sin_la_voz_del_motor(r.dictamen).upper()  # sin el rótulo
    assert MARCA_QUALITY_GATE_NO_APROBO not in r.dictamen
    assert MOTIVO_QUALITY_GATE_NO_APROBO not in _bloqueos_para_radicar(
        r.dictamen, r.verificacion_citas
    )
    assert qga.AVISO_DEL_FRENO not in (r.correcciones or [])
    assert any("ya no lo trae" in c and "«CUPS 730102»" in c for c in r.correcciones)


async def test_si_queda_algo_que_el_motor_no_arregla_sigue_no_listo(monkeypatch):
    from app.services.glosa_service import _bloqueos_para_radicar

    _entorno(monkeypatch)
    monkeypatch.setattr(
        qga,
        "ejecutar_con_quality_gate",
        _gate_que_revisa_de_verdad(ESCRITO_CON_CUPS, {"valores_fabricados": "cifra inventada"}),
    )
    r = await _analizar(TEXTO_CON_EL_CODIGO)
    caja = qga._PAT_FRENO.search(r.dictamen).group(0)
    assert MARCA_QUALITY_GATE_NO_APROBO in caja
    assert "cifra inventada" in caja and "GRAVE" not in caja and "730102" not in caja
    assert MOTIVO_QUALITY_GATE_NO_APROBO in _bloqueos_para_radicar(r.dictamen, r.verificacion_citas)
    assert qga.AVISO_DEL_FRENO in r.correcciones


async def test_la_seccion_cuyo_cups_ya_corrigio_el_motor_no_frena(monkeypatch):
    """Varios códigos: la nota de la sección se vuelve a mirar igual que el recuadro."""
    from app.services import multi_codigo as mc
    from app.services.glosa_service import _bloqueos_para_radicar
    from tests.test_services.test_multi_codigo import TEXTO_3_CODIGOS, _respuesta_stub

    _entorno(monkeypatch)
    de_verdad = _gate_que_revisa_de_verdad(ESCRITO_CON_CUPS.replace("FA0101", "TA0201"))
    llamadas: list[str] = []

    async def gate(**kw):
        llamadas.append(kw["codigo_glosa"])
        if kw["codigo_glosa"] == "TA0201":
            return await de_verdad(**kw)
        texto = _respuesta_stub(kw["codigo_glosa"]).split("<argumento>")[1]
        return QualityGateResult(
            estado="APROBADO",
            dictamen_final=texto.split("</argumento>")[0],
            modelo_final="stub",
            score_final=95,
        )

    monkeypatch.setattr(qga, "ejecutar_con_quality_gate", gate)
    monkeypatch.setattr(mc, "ejecutar_con_quality_gate", gate)
    r = await _analizar(TEXTO_3_CODIGOS.replace("SEGUN LO PACTADO", "DEL SERVICIO 730102"))
    assert "TA0201" in llamadas
    assert MARCA_QUALITY_GATE_NO_APROBO not in r.dictamen
    assert MOTIVO_QUALITY_GATE_NO_APROBO not in _bloqueos_para_radicar(
        r.dictamen, r.verificacion_citas
    )
    assert any(c.startswith("La sección del TA0201 no había pasado") for c in r.correcciones)


# ── P-66 también en el gate: citar la glosa tal cual no es inventar ───────────

GLOSA_LARGA = (
    "FA0101 $ 7.700,00 FALTA SOPORTE DE ENTREGA DE LA FACTURA AL PACIENTE SEGUN LO PACTADO "
    "EN EL ACUERDO"
)


def _escrito_que_cita(cita: str) -> str:
    return (
        f"LA ESE HUS NO ACEPTA LA GLOSA FA0101. LA ENTIDAD SOSTIENE «{cita}», PERO NO PRECISA "
        "QUE DOCUMENTO ECHA DE MENOS. LOS SERVICIOS FUERON PRESTADOS Y FACTURADOS, Y EL "
        "EXPEDIENTE CONTIENE LOS DOCUMENTOS QUE ACREDITAN LA ATENCION. EN CONSECUENCIA, SE "
        "SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y EL PAGO INTEGRO DEL VALOR FACTURADO."
    )


def test_el_gate_no_frena_la_glosa_citada_tal_cual():
    """Yesid, 09-12-2026 (P-66): «citarla tal cual no es inventar». El gate frenaba ese
    escrito como cita falsa porque no recibía el texto de la glosa."""
    citada = "FALTA SOPORTE DE ENTREGA DE LA FACTURA AL PACIENTE SEGUN LO PACTADO EN EL ACUERDO"
    post = post_validar_dictamen(
        _escrito_que_cita(citada), eps="FAMISANAR EPS", texto_glosa_input=GLOSA_LARGA
    )
    assert post.checks["citas"].ok, post.razones_rechazo
    # Sin la glosa a la vista (los que no la pasan) se mira como antes.
    sin_glosa, _ = check_citas_verificadas(_escrito_que_cita(citada), eps="FAMISANAR EPS")
    assert not sin_glosa.ok


def test_lo_inventado_entre_comillas_sigue_frenando_en_el_gate():
    inventada = "LA FACTURA DEBE LLEVAR EL SELLO DE RECIBIDO DEL PACIENTE EN CADA FOLIO"
    post = post_validar_dictamen(
        _escrito_que_cita(inventada), eps="FAMISANAR EPS", texto_glosa_input=GLOSA_LARGA
    )
    assert not post.checks["citas"].ok
    assert "GRAVE" in post.checks["citas"].razon


# ── «Refinar» y la recalificación de lo LISTO viejo: con el escrito nuevo, lo mismo ──
# Los dos pasan por `escrito_cambiado.revisar`. Con «Corregir a mano» (y la respuesta de
# DGH o `pegar_escritos_en_el_motor.py`) el recuadro sale antes, en
# `escrito_a_mano.dictamen_con_el_escrito`: el texto es de una persona y el gate revisa
# lo que escribe la IA (10-12-2026, HUS0000580254, `sin_el_recuadro_no_aprobado`; su
# prueba es `test_el_gate_y_la_ley_estatutaria.py`). Ahí `revisar` lo ve ya sin recuadro.


def _glosa_guardada():
    from types import SimpleNamespace

    return SimpleNamespace(
        texto_glosa_original=TEXTO_CON_EL_CODIGO,
        codigo_glosa="FA0101",
        eps="FAMISANAR EPS",
        cups_servicio="",
        servicio_descripcion="",
        concepto_glosa="",
        valor_aceptado=0,
        estado="EN_REVISION",
        veredicto_soportes=None,
    )


def test_refinado_sin_la_cita_el_freno_sale():
    from app.services import escrito_cambiado as ec

    freno = qga.recuadro_no_aprobado(_gate(_revision(citas=["CUPS 730102"])))
    antes = _escrito(ESCRITO_CON_CUPS) + freno
    nuevo = _escrito(ESCRITO_CON_CUPS.replace("CUPS 730102", "CÓDIGO 730102")) + freno
    r = ec.revisar(_glosa_guardada(), nuevo, dictamen_anterior=antes)
    assert MARCA_QUALITY_GATE_NO_APROBO not in r.dictamen
    assert MOTIVO_QUALITY_GATE_NO_APROBO not in r.motivos
    assert MOTIVO_QUALITY_GATE_NO_APROBO not in r.sin_revisar


def test_refinado_con_la_cita_el_freno_se_queda_sin_revisar():
    from app.services import escrito_cambiado as ec

    freno = qga.recuadro_no_aprobado(_gate(_revision(citas=["CUPS 730102"])))
    antes = _escrito(ESCRITO_CON_CUPS) + freno
    nuevo = _escrito(ESCRITO_CON_CUPS + " SE ADJUNTA EL SOPORTE.") + freno
    r = ec.revisar(_glosa_guardada(), nuevo, dictamen_anterior=antes)
    assert MARCA_QUALITY_GATE_NO_APROBO in r.dictamen
    assert MOTIVO_QUALITY_GATE_NO_APROBO in r.motivos
    assert MOTIVO_QUALITY_GATE_NO_APROBO in r.sin_revisar
