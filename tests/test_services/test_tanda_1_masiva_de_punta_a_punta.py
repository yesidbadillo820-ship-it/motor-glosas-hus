"""Los arreglos de la tanda 1 de la batería masiva, con el motor completo.

10-11-2026. Las pruebas de `test_lo_que_mostro_la_tanda_1_masiva.py` miran cada
pieza suelta. Estas corren el motor entero (`GlosaService.analizar`) con una IA de
mentira que contesta los escritos de verdad de la tanda 1, para comprobar que las
piezas hacen juntas lo que decidió el auditor:

- **El cobro doble que nombra la otra factura (MG-01, P-179).** A la IA le llega
  la regla, el motor recomienda REVISAR y avisa. Los siete escritos de la tanda lo
  negaron: el freno solo veía tres, y los otros cuatro salían LISTO. Ahora se
  pide el segundo intento en los siete y, si la IA insiste, quedan NO LISTO.
- **La glosa sobre un servicio facturado en $ 0** trae el aviso de que supera lo
  facturado.
- **La glosa SA** sale con su código.
- **El texto de la abstención** ya no queda NO LISTO por «no pide el
  levantamiento»: no lo pide a propósito (01-09-2026).

Las glosas son las de la batería, inventadas, sin pacientes.
"""

from __future__ import annotations

import pytest

from tests.test_services.escritos_de_la_tanda_1 import CANTIDADES, COBRO_DOBLE, OTROS, glosa_de
from tests.test_services.test_bateria_9c39ebc3_cobrodoble import _MOTIVO, _PEDIDO, _motor

# La fórmula aprobada el 30-09, para una FA2702.
FORMULA = (
    "ESE HUS NO ACEPTA LA GLOSA FA2702 DE PLANO. EL HOSPITAL VERIFICARÁ EL REGISTRO DE CADA "
    "SERVICIO Y, SI SE CONFIRMA EL DOBLE COBRO, RECONOCE ESE VALOR; DE LO CONTRARIO, APORTARÁ "
    "EL REGISTRO DE CADA UNO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA EN LO QUE NO CORRESPONDA."
)
_LOS_SIETE = sorted(COBRO_DOBLE)
_MARCA_SIN_PETICION = "EL ESCRITO NO PIDE EL LEVANTAMIENTO DE LA GLOSA"


# ── 1. El cobro doble que nombra la otra factura ────────────────────────────


def test_la_bateria_trae_los_siete():
    assert _LOS_SIETE == ["M001", "M007", "M012", "M023", "M028", "M087", "M096"]


@pytest.mark.parametrize("caso", _LOS_SIETE)
def test_a_la_ia_le_llega_la_regla_y_el_motor_recomienda_revisar(monkeypatch, caso):
    r, recibido = _motor(monkeypatch, glosa_de(caso), [FORMULA])
    system, user = recibido[0]
    assert "LA ENTIDAD PRECISA UN COBRO DOBLE" in system + user
    assert r.codigo_glosa == "FA2702"
    assert r.accion_ia == "REVISAR"
    assert "COBRO DOBLE SEÑALADO" in r.dictamen
    # Con la fórmula, el cobro doble no deja NO LISTO ni pide otro intento.
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert "NIEGA UN COBRO DOBLE SIN PRUEBA" not in r.dictamen
    assert all(_PEDIDO not in u for _s, u in recibido[1:])


@pytest.mark.parametrize("caso", _LOS_SIETE)
def test_el_escrito_de_verdad_pide_el_segundo_intento(monkeypatch, caso):
    """Lo que escribió la IA en la tanda 1 ya no pasa: se le pide la fórmula."""
    r, recibido = _motor(monkeypatch, glosa_de(caso), [COBRO_DOBLE[caso], FORMULA])
    assert len(recibido) >= 2
    _system, user_retry = recibido[1]
    assert _PEDIDO in user_retry
    assert "y lo pondrá a disposición de la entidad en la mesa de conciliación" in user_retry
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert r.accion_ia == "REVISAR"


@pytest.mark.parametrize("caso", _LOS_SIETE)
def test_si_la_ia_insiste_queda_no_listo(monkeypatch, caso):
    r, _ = _motor(monkeypatch, glosa_de(caso), [COBRO_DOBLE[caso]])
    assert r.bloqueado_para_radicar
    assert _MOTIVO in (r.motivos_bloqueo or [])
    assert "NIEGA UN COBRO DOBLE SIN PRUEBA" in r.dictamen
    assert r.accion_ia == "REVISAR"


@pytest.mark.parametrize("caso", _LOS_SIETE)
def test_con_valor_aceptado_manda_el_auditor(monkeypatch, caso):
    """Regla del 06-10: lo que escribió el auditor manda; ni pedido ni NO LISTO."""
    r, recibido = _motor(monkeypatch, glosa_de(caso), [COBRO_DOBLE[caso]], valor_aceptado="1000")
    assert all(_PEDIDO not in u for _s, u in recibido[1:])
    assert _MOTIVO not in (r.motivos_bloqueo or [])
    assert "COBRO DOBLE SEÑALADO" not in r.dictamen


@pytest.mark.parametrize("caso", sorted(CANTIDADES))
def test_las_cantidades_de_la_tanda_siguen_igual(monkeypatch, caso):
    """Los cuatro escritos de cantidades no niegan la diferencia: nada los frena."""
    r, recibido = _motor(monkeypatch, glosa_de(caso), [CANTIDADES[caso]])
    assert r.accion_ia == "REVISAR"
    motivos = " ".join(r.motivos_bloqueo or [])
    assert "Niega" not in motivos
    assert all(_PEDIDO not in u for _s, u in recibido[1:])


# ── 2. La glosa sobre un servicio facturado en $ 0 ──────────────────────────


def test_la_glosa_sobre_un_servicio_en_cero_trae_el_aviso(monkeypatch):
    r, _ = _motor(monkeypatch, glosa_de("M086"), [OTROS["M086"]], eps="SALUD MIA")
    assert "LA GLOSA SUPERA EL VALOR FACTURADO" in r.dictamen
    i = r.dictamen.index("LA GLOSA SUPERA EL VALOR FACTURADO")
    recuadro = r.dictamen[i : i + 600]
    assert "$47.800" in recuadro and "$0" in recuadro
    # Es un aviso para el auditor: no cambia la plata ni deja el escrito NO LISTO.
    assert r.valor_objetado == "$ 47.800"
    assert "supera" not in " ".join(r.motivos_bloqueo or []).lower()


def test_sin_el_cero_no_hay_aviso(monkeypatch):
    """La misma glosa con el servicio facturado por lo que se objeta."""
    glosa = glosa_de("M086").replace("Valor facturado: $ 0 ", "Valor facturado: $ 47.800 ")
    assert "Valor facturado: $ 47.800" in glosa
    r, _ = _motor(monkeypatch, glosa, [OTROS["M086"]], eps="SALUD MIA")
    assert "LA GLOSA SUPERA EL VALOR FACTURADO" not in r.dictamen


# ── 3. La glosa SA sale con su código ───────────────────────────────────────


@pytest.mark.parametrize(
    "caso,codigo", [("M036", "SA5401"), ("M040", "SA5502"), ("M051", "SA5502")]
)
def test_la_glosa_sa_sale_con_su_codigo(monkeypatch, caso, codigo):
    from app.services.dictamen_secciones import indice_codigos_del_dictamen

    # Con la fecha del formulario, como en la batería: hay con qué contestar.
    r, recibido = _motor(
        monkeypatch, glosa_de(caso), [OTROS["M040"]], eps="EMSSANAR", fecha_radicacion="2026-09-01"
    )
    assert recibido, "la glosa SA con fecha se le pasa a la IA"
    assert r.codigo_glosa == codigo
    assert indice_codigos_del_dictamen(r.dictamen) == [codigo]
    assert _MARCA_SIN_PETICION not in r.dictamen


# ── 4. La abstención no pide el levantamiento, y no queda NO LISTO por eso ──


def test_la_abstencion_no_queda_no_listo_por_no_pedir_el_levantamiento(monkeypatch):
    """Sin fechas ni elementos, el motor no llama a la IA y contesta el texto fijo
    de la abstención, que no pide el levantamiento a propósito. El freno del
    29-10 (MG-17) es para el escrito de la IA: aquí mandaba agregar la petición."""
    from app.services.glosa_service import ARGUMENTO_ABSTENCION

    r, recibido = _motor(monkeypatch, glosa_de("M040"), [OTROS["M040"]], eps="EMSSANAR")
    assert not recibido, "sin elementos no se llama a la IA"
    assert r.modelo_ia == "abstencion"
    assert ARGUMENTO_ABSTENCION[:60] in r.dictamen
    assert _MARCA_SIN_PETICION not in r.dictamen
    assert "No le pide a la entidad el levantamiento de la glosa" not in (r.motivos_bloqueo or [])


def test_el_escrito_de_la_ia_que_no_pide_el_levantamiento_sigue_frenado(monkeypatch):
    """MG-17 sigue igual para lo que escribe la IA."""
    sin_peticion = OTROS["M086"].replace(
        " POR LO TANTO, SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA.", ""
    )
    assert "LEVANTAMIENTO" not in sin_peticion
    r, _ = _motor(monkeypatch, glosa_de("M086"), [sin_peticion], eps="SALUD MIA")
    assert _MARCA_SIN_PETICION in r.dictamen
    assert r.bloqueado_para_radicar
