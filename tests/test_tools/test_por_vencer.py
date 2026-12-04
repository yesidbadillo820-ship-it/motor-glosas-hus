"""El comando del PC que dice lo que está por vencer (04-12-2026).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá», y «pero solo las mías, las de Yesid» (G-70). Desde la
nube no se ve el motor del PC: `tools\\POR_VENCER.cmd` saca la lista allá.

Lo que se cuida:
  · con --gestor salen solo las suyas, y el informe dice a quiénes incluyó;
  · manda la fecha del motor (P-293) y el VENCE de Cartera sale como margen. La factura
    que vence hoy con el margen ya pasado sale en «vencen hoy», no en «ya vencidas»;
  · si las dos fechas se llevan más de 3 días hábiles, lo avisa;
  · lo que vence hoy va primero y lo ya vencido al final;
  · lo vencido se cuenta todo, por entidad. En detalle salen las de los últimos días, y
    la entidad que tiene muchas va en un renglón, para que no tape a las demás;
  · la base queda igual, y no sale el nombre del paciente ni su documento;
  · sin base, con otro tipo de base o con un gestor que no existe, lo dice en claro;
  · el lanzador es de doble clic, en ASCII y con CRLF, y dice con qué permisos se corre;
  · con --factura dice cómo está cada factura que se le escriba, aunque ya no corra: si
    sigue contra el reloj, si ya está radicada (cuándo, con qué GI y por dónde), si quedó
    cerrada de otra manera o si no está en el motor. No inventa un GI ni una fecha.

EL CASO REAL (04-12-2026, 11:15 a. m., en el PC). La primera versión dijo «Entran las de:
YESID PEREZ (4401)», leyó 400 y dejó 4.001 «vencidas hace más tiempo» sin leer. De las 388
vencidas que leyó, 381 eran de COOSALUD, que se contesta en VCO: taparon a las demás. Y
llamó «ya vencida hace 2 días» a una factura lista a la que el motor le daba plazo hasta
ese día, porque ordenaba por la fecha de Cartera. De ahí salen estas pruebas.

Los nombres, las facturas y los valores son de juguete. «Hoy» es el viernes 04-12-2026.
"""

from __future__ import annotations

import hashlib
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import por_vencer as pvt  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import ConceptoGlosaRecord, EnvioFacturaRecord, GlosaRecord  # noqa: E402
from app.services import veredicto_guardado  # noqa: E402

HOY = "2026-12-04"
EL_DIA = date(2026, 12, 4)
PERSONALES = ("PACIENTE DE PRUEBA", "1098765432")
ESCRITO = "<p>ESE HUS NO ACEPTA LA GLOSA: el servicio se prestó y está soportado.</p>"


def _recibida_con(dias: int) -> date:
    """Un día de recepción al que el 04-12 el motor le cuenta esos días."""
    from app.services.vencimiento_dinamico import dias_restantes_hoy

    d = EL_DIA
    for _ in range(400):
        if d.weekday() < 5 and dias_restantes_hoy(d, EL_DIA) == dias:
            return d
        d -= timedelta(days=1)
    raise AssertionError(f"no hay recepción con {dias} días")


def _glosa(factura: str, eps: str, recibida: date, gestor: str = "ANA PRUEBA", **campos):
    datos = dict(
        eps=eps,
        paciente="PACIENTE DE PRUEBA 1098765432",
        factura=factura,
        codigo_glosa="TA0201",
        valor_objetado=100_000.0,
        etapa="INICIAL",
        estado="RADICADA",
        workflow_state="RADICADA",
        gestor_nombre=gestor,
        fecha_recepcion=datetime(recibida.year, recibida.month, recibida.day),
    )
    datos.update(campos)
    return GlosaRecord(**datos)


@pytest.fixture
def base(tmp_path) -> Path:
    """La base de un gestor parecida a la del PC: una que vence hoy con el margen pasado,
    unas por vencer, unas vencidas hace poco (ocho de una sola entidad) y unas viejas."""
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    with Session(motor) as db:
        lista = _glosa(
            "HUS0000990001",
            "FAMISANAR",
            date(2026, 11, 12),  # el motor: vence hoy
            fecha_vencimiento=datetime(2026, 12, 2),  # el margen de Cartera pasó
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            valor_objetado=1_500_000.0,
            dictamen=ESCRITO,
            veredicto_radicar=veredicto_guardado.LISTO,
            veredicto_huella=veredicto_guardado.huella(ESCRITO),
        )
        db.add_all(
            [
                lista,
                _glosa("HUS0000990002", "FOMAG", date(2026, 11, 11)),  # venció ayer
                _glosa(  # 4 días por el motor; el margen de Cartera, en 2
                    "HUS0000990003",
                    "DISPENSARIO MEDICO BUCARAMANGA",
                    date(2026, 11, 19),
                    fecha_vencimiento=datetime(2026, 12, 9),
                ),
                _glosa("HUS0000990004", "NUEVA EPS", date(2026, 11, 19)),  # 4 días
                _glosa(
                    "HUS0000990005", "FAMISANAR", date(2026, 11, 12), gestor="OTRO GESTOR DE PRUEBA"
                ),
                _glosa("HUS0000990006", "FAMISANAR", date(2026, 12, 1)),  # 12 días: no entra
                _glosa(  # ya radicada en la entidad: no corre
                    "HUS0000990007",
                    "FAMISANAR",
                    date(2026, 11, 12),
                    workflow_state="RADICADA_EN_EPS",
                ),
                _glosa(  # el motor: 16/12; Cartera: 03/12. Ocho días hábiles entre las dos
                    "HUS0000990008",
                    "MUTUAL SER EPS",
                    date(2026, 11, 24),
                    fecha_vencimiento=datetime(2026, 12, 3),
                ),
            ]
        )
        # Ocho de una entidad, vencidas hace 3 días hábiles; y tres vencidas hace meses.
        for n in range(8):
            db.add(
                _glosa(
                    f"HUS00009801{n:02d}",
                    "COOSALUD EPS",
                    _recibida_con(-3),
                    valor_objetado=1000.0,
                    dictamen=ESCRITO,
                )
            )
        for n in range(3):
            db.add(
                _glosa(
                    f"HUS00009701{n:02d}",
                    "COOSALUD EPS",
                    date(2026, 3, 2 + n),
                    valor_objetado=500.0,
                )
            )
        db.flush()
        for _ in range(3):
            db.add(
                ConceptoGlosaRecord(
                    glosa_id=lista.id,
                    factura=lista.factura,
                    codigo_glosa="CO0701",
                    valor_objetado=500_000,
                    respondido_en=datetime(2026, 12, 1),
                )
            )
        db.commit()
    motor.dispose()
    return ruta


def _url(base: Path) -> str:
    return f"sqlite:///{base.as_posix()}"


def _correr(base: Path, capsys, *argv: str) -> tuple[int, str, str]:
    codigo = pvt.main([*argv, "--hoy", HOY], url=_url(base))
    capturado = capsys.readouterr()
    return codigo, capturado.out, capturado.err


# ── Solo las suyas ───────────────────────────────────────────────────────


def test_con_el_gestor_salen_solo_las_suyas_y_dice_a_quien_incluyo(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "ana")
    assert codigo == pvt.SALE_BIEN
    assert "LO QUE ESTÁ POR VENCER · gestor «ana» · hoy 04/12/2026" in texto
    assert "Entran las de: ANA PRUEBA (17)." in texto
    assert "Contra el reloj (sin radicar ni resolver): 17." in texto
    for suya in ("990001", "990002", "990003", "990004", "990008"):
        assert f"HUS0000{suya}" in texto
    for ajena in ("990005", "990006", "990007"):
        assert f"HUS0000{ajena}" not in texto
    assert "OTRO GESTOR" not in texto and "OJO: «" not in texto


def test_sin_gestor_salen_las_de_todos_con_el_nombre_en_cada_renglon(base, capsys):
    codigo, texto, _ = _correr(base, capsys)
    assert codigo == pvt.SALE_BIEN
    assert "· todos los gestores ·" in texto and "Entran las de" not in texto
    assert "HUS0000990005 · FAMISANAR · $ 100.000 · OTRO GESTOR DE PRUEBA\n" in texto
    assert "HUS0000990002 · FOMAG · $ 100.000 · ANA PRUEBA\n" in texto


def test_un_gestor_que_no_esta_no_lista_nada_y_dice_quienes_hay(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "NADIE")
    assert codigo == pvt.SALE_SIN_ESE_GESTOR
    assert "No hay facturas contra el reloj de un gestor que contenga «NADIE»" in texto
    assert "   ANA PRUEBA: 17\n   OTRO GESTOR DE PRUEBA: 1" in texto
    assert "HUS0000" not in texto and "RESUMEN" not in texto and "Ya vencidas" not in texto


def test_un_pedazo_de_nombre_que_coincide_con_dos_lo_avisa(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "prueba")
    assert codigo == pvt.SALE_BIEN
    assert "Entran las de: ANA PRUEBA (17) · OTRO GESTOR DE PRUEBA (1)." in texto
    assert "OJO: «prueba» coincide con 2 gestores." in texto
    assert "HUS0000990005" in texto and "HUS0000990001" in texto
    # Con el nombre completo queda una sola.
    _, una, _ = _correr(base, capsys, "--gestor", "ana prueba")
    assert "Entran las de: ANA PRUEBA (17)." in una and "OJO: «" not in una


# ── Las cuentas de arriba ────────────────────────────────────────────────


def test_arriba_van_las_cuentas_de_lo_que_vence_y_de_todo_lo_vencido(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    cabecera = texto[: texto.index("\nVENCEN HOY")]
    assert "   Por vencer, a 10 días hábiles o menos: 4 · $ 1.800.000\n" in cabecera
    assert (
        "      Vencen hoy: 1 · $ 1.500.000\n"
        "      En 1 a 3 días hábiles: 0\n"
        "      En 4 días hábiles o más: 3 · $ 300.000\n"
        "      Con el margen de Cartera ya pasado: 2 · $ 1.600.000\n"
    ) in cabecera
    # Todo lo vencido: la de FOMAG, las ocho de hace poco y las tres de hace meses.
    assert "   Ya vencidas: 12 · $ 109.500\n" in cabecera
    assert (
        "      En los últimos 10 días hábiles: 9 · $ 108.000 (van abajo). "
        "Hace más tiempo: 3 (solo se cuentan).\n"
    ) in cabecera
    assert "      Por entidad: COOSALUD EPS: 11 ($ 9.500) · FOMAG: 1 ($ 100.000)\n" in cabecera
    assert "Manda la cuenta del motor: 15 desde la recepción del DGH." in cabecera
    assert "El VENCE del libro de Cartera sale como margen" in cabecera


def test_sin_nada_con_el_margen_pasado_no_lo_nombra(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "OTRO")
    assert "Con el margen de Cartera ya pasado" not in texto
    assert "   Ya vencidas: 0\n" in texto and "Por entidad" not in texto


def test_las_entidades_que_no_caben_en_la_cuenta_se_suman():
    info = {
        "hoy": EL_DIA,
        "dias": 10,
        "atras": 10,
        "gestor": "",
        "entidad": "",
        "entran": [],
        "gestores": [],
        "en_juego": 1234,
        "sin_mirar": 0,
        "filas": [],
        "vencidas": {
            "cuantas": 1234,
            "valor": 9_999_000.0,
            "por_entidad": [(f"ENTIDAD {n}", 200 - n, 1000.0) for n in range(10)],
        },
    }
    texto = pvt.en_pantalla(info)
    assert "Contra el reloj (sin radicar ni resolver): 1.234." in texto
    assert "   Ya vencidas: 1.234 · $ 9.999.000" in texto
    assert "ENTIDAD 7: 193 ($ 1.000)" in texto and "ENTIDAD 8" not in texto
    assert "      Y 2 entidades más, con 383 facturas." in texto
    assert "No hay nada por vencer ni vencido hace poco en ese plazo." in texto


# ── Qué dice de cada una ─────────────────────────────────────────────────


def test_la_que_vence_hoy_con_el_margen_pasado_no_sale_como_vencida(base, capsys):
    """El caso real: la primera versión la llamó «vencida hace 2 d»."""
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    assert (
        "\nVENCEN HOY: 1 · $ 1.500.000\n"
        "  hoy · vence 04/12 · margen de Cartera 02/12, ya pasó · HUS0000990001 · FAMISANAR"
        " · $ 1.500.000\n"
        "      escrito: LISTO · marcada respondida · renglones con respuesta: 3 de 3\n"
        "      sale por: correo desde el motor"
    ) in texto
    vencidas = texto[texto.index("\nYA VENCIDAS") :]
    assert "HUS0000990001" not in vencidas


def test_cada_renglon_dice_los_dias_la_fecha_el_margen_el_escrito_y_el_canal(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    # El motor: 11/12. El margen de Cartera: 09/12.
    assert (
        "  4 d · vence 11/12 · margen de Cartera 09/12 · HUS0000990003 · "
        "DISPENSARIO MEDICO BUCARAMANGA · $ 100.000\n"
        "      escrito: sin escrito · sin renglones del DGH\n"
        "      sale por: robot de SIMED (Dispensario), desde «Marcar radicada»"
    ) in texto
    assert "  4 d · vence 11/12 · HUS0000990004 · NUEVA EPS · $ 100.000\n" in texto
    assert "      sale por: a mano en NUEVA EPS: pide captcha o token" in texto
    assert (
        "  vencida hace 1 d · venció 03/12 · HUS0000990002 · FOMAG · $ 100.000\n"
        "      escrito: sin escrito · sin renglones del DGH\n"
        "      sale por: robot de Horus (FOMAG), desde «Marcar radicada»"
    ) in texto


def test_dos_fechas_que_se_llevan_mucho_llevan_su_aviso(base, capsys):
    """El caso real: Cartera decía 03/12 y el motor 16/12."""
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    assert (
        "  7 d · vence 16/12 · margen de Cartera 03/12, ya pasó · OJO: las dos fechas se llevan "
        "8 días hábiles · HUS0000990008 · MUTUAL SER EPS · $ 100.000"
    ) in texto
    assert texto.count("OJO: las dos fechas") == 1


def test_lo_que_vence_hoy_va_primero_y_lo_ya_vencido_al_final(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    orden = [
        texto.index("\nVENCEN HOY: 1 · $ 1.500.000"),
        texto.index("\nEN 4 DÍAS HÁBILES O MÁS: 3 · $ 300.000"),
        texto.index("\nYA VENCIDAS, EN LOS ÚLTIMOS 10 DÍAS HÁBILES: 9 · $ 108.000"),
        texto.index("\nRESUMEN DE LO QUE ESTÁ POR VENCER (4)"),
    ]
    assert orden == sorted(orden)
    assert "\nEN 1 A 3 DÍAS HÁBILES:" not in texto
    # Con el mismo plazo, primero la que tiene el margen de Cartera más cerca.
    assert texto.index("HUS0000990003") < texto.index("HUS0000990004")


def test_el_resumen_es_de_lo_que_esta_por_vencer(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    resumen = texto[texto.index("\nRESUMEN") :]
    # FAMISANAR por correo y el Dispensario con su robot; NUEVA EPS y MUTUAL SER, no.
    assert "  Salen con un botón de «Marcar radicada»: 2 · $ 1.600.000" in resumen
    assert "  Se radican a mano o por fuera de la ventana: 2 · $ 200.000" in resumen
    assert "  Cómo va el escrito: sin escrito: 3 · LISTO: 1" in resumen
    assert "  Renglones: 3; con respuesta, 3" in resumen
    # Lo vencido no entra en el resumen.
    assert "COOSALUD" not in resumen and "Horus" not in resumen


# ── Lo vencido ───────────────────────────────────────────────────────────


def test_la_entidad_con_muchas_vencidas_va_en_un_renglon(base, capsys):
    """El caso real: 381 de las 388 vencidas leídas eran de COOSALUD, y taparon a las demás."""
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    vencidas = texto[texto.index("\nYA VENCIDAS") : texto.index("\nRESUMEN")]
    assert (
        "  COOSALUD EPS: 8 facturas · $ 8.000 · vencieron el 01/12\n"
        "      escrito: sin calificar: 8\n"
        "      sale por: robot de COOSALUD con el Excel, desde «Radicar respuestas»\n"
        "      Para verlas una por una: --entidad con parte de ese nombre."
    ) in vencidas
    assert "HUS00009801" not in vencidas
    # La de la otra entidad sale con su renglón, y antes que el montón.
    assert vencidas.index("HUS0000990002") < vencidas.index("COOSALUD EPS: 8 facturas")
    # Las de hace meses no salen: solo se cuentan arriba.
    assert "HUS00009701" not in texto


def test_con_todas_o_con_la_entidad_salen_una_por_una(base, capsys):
    _, todas, _ = _correr(base, capsys, "--gestor", "ana", "--todas")
    assert todas.count("HUS00009801") == 8 and "COOSALUD EPS: 8 facturas" not in todas
    assert "  vencida hace 3 d · venció 01/12 · HUS0000980100 · COOSALUD EPS · $ 1.000\n" in todas
    codigo, suya, _ = _correr(base, capsys, "--gestor", "ana", "--entidad", "coosalud")
    assert codigo == pvt.SALE_BIEN
    assert "· gestor «ana» · entidad «coosalud» ·" in suya
    assert suya.count("HUS00009801") == 8 and "HUS0000990002" not in suya
    assert "Contra el reloj (sin radicar ni resolver): 11." in suya
    assert "   Ya vencidas: 11 · $ 9.500\n" in suya


def test_con_mas_dias_hacia_atras_salen_las_viejas(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana", "--atras", "400")
    assert "\nYA VENCIDAS, EN LOS ÚLTIMOS 400 DÍAS HÁBILES: 12 · $ 109.500" in texto
    assert "Hace más tiempo: 0 (solo se cuentan)." in texto
    assert "COOSALUD EPS: 11 facturas · $ 9.500 · vencieron del 24/03 al 01/12" in texto
    _, sin_detalle, _ = _correr(base, capsys, "--gestor", "ana", "--atras", "0")
    assert "YA VENCIDAS, EN LOS" not in sin_detalle
    assert "   Ya vencidas: 12 · $ 109.500\n" in sin_detalle
    assert "En los últimos 0 días hábiles: 0 (van abajo). Hace más tiempo: 12" in sin_detalle


def _vencida(entidad: str, n: int, hace: int) -> SimpleNamespace:
    return SimpleNamespace(
        factura=f"F{n:03d}",
        entidad=entidad,
        gestor="ANA",
        valor=10.0,
        renglones=0,
        contestados=0,
        dias=-hace,
        manda=-hace,
        vence=EL_DIA - timedelta(days=hace + 2),
        vence_cartera=None,
        dias_cartera=None,
        separacion=None,
        margen_pasado=False,
        fechas_lejos=False,
        escrito="sin escrito",
        respondida=False,
        canal="a mano en su portal",
        desde_la_bandeja=False,
    )


def test_seis_de_una_entidad_todavia_salen_una_por_una():
    seis = [_vencida("ENTIDAD A", n, 1) for n in range(pvt.MUCHAS_DE_UNA_ENTIDAD)]
    siete = [_vencida("ENTIDAD B", 100 + n, 2) for n in range(pvt.MUCHAS_DE_UNA_ENTIDAD + 1)]
    salida = "\n".join(pvt._las_vencidas(seis + siete, False, 2026, False))
    assert salida.count("· ENTIDAD A ·") == 6 and "ENTIDAD A:" not in salida
    assert "  ENTIDAD B: 7 facturas · $ 70 · vencieron el 30/11" in salida
    assert "· ENTIDAD B ·" not in salida
    una_por_una = "\n".join(pvt._las_vencidas(seis + siete, False, 2026, True))
    assert una_por_una.count("· ENTIDAD B ·") == 7 and "ENTIDAD B:" not in una_por_una


def test_de_lo_vencido_van_primero_las_que_vencieron_hace_menos():
    filas = [_vencida("ENTIDAD A", 1, 5), _vencida("ENTIDAD B", 2, 1), _vencida("ENTIDAD C", 3, 3)]
    salida = "\n".join(pvt._las_vencidas(filas, False, 2026, False))
    assert salida.index("F002") < salida.index("F003") < salida.index("F001")


def test_la_entidad_con_muchas_dice_como_van_sus_escritos_y_por_donde_salen():
    suyas = [_vencida("ENTIDAD B", n, 2 + n % 3) for n in range(9)]
    suyas[0].escrito, suyas[1].escrito = "LISTO", "LISTO"
    suyas[2].canal = "correo desde el motor"
    renglon = pvt._de_una_entidad("ENTIDAD B", suyas, 2026)
    assert "  ENTIDAD B: 9 facturas · $ 90 · vencieron del 28/11 al 30/11\n" in renglon
    assert "      escrito: sin escrito: 7 · LISTO: 2\n" in renglon
    assert "      sale por: a mano en su portal · correo desde el motor\n" in renglon


# ── Los días pedidos y el tope ───────────────────────────────────────────


def test_con_menos_dias_salen_menos(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana", "--dias", "0")
    assert "   Por vencer, a 0 días hábiles o menos: 2 · $ 1.600.000\n" in texto
    # La de MUTUAL SER entra por su margen de Cartera, que ya pasó; las de 4 días, no.
    assert "HUS0000990008" in texto
    assert "HUS0000990003" not in texto and "HUS0000990004" not in texto
    _, mas, _ = _correr(base, capsys, "--gestor", "ana", "--dias", "12")
    assert "HUS0000990006" in mas


def test_cuando_el_tope_deja_por_fuera_lo_dice(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana", "--tope", "5")
    assert "OJO: hay 8 más que no se leyeron, las vencidas hace más tiempo." in texto
    # Lo que queda por fuera es lo más viejo: lo que está por vencer sigue saliendo.
    for viva in ("990001", "990003", "990004", "990008"):
        assert f"HUS0000{viva}" in texto
    # Y la cuenta de todo lo vencido no cambia.
    assert "   Ya vencidas: 12 · $ 109.500\n" in texto


def test_si_no_hay_nada_en_el_plazo_lo_dice(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "OTRO", "--dias", "-5")
    assert codigo == pvt.SALE_BIEN
    assert "Entran las de: OTRO GESTOR DE PRUEBA (1)." in texto
    assert "No hay nada por vencer ni vencido hace poco en ese plazo." in texto
    assert "RESUMEN" not in texto


# ── La fecha de cada cuenta ──────────────────────────────────────────────


def _fila(**campos):
    datos = dict(
        dias=4,
        vence=date(2026, 12, 11),
        vence_cartera=None,
        dias_cartera=None,
        manda=4,
        separacion=None,
        margen_pasado=False,
        fechas_lejos=False,
    )
    datos.update(campos)
    return SimpleNamespace(**datos)


def test_la_fecha_de_cada_cuenta():
    assert pvt._cuando(_fila()) == "4 d · vence 11/12"
    igual = _fila(vence_cartera=date(2026, 12, 11), dias_cartera=4, separacion=0)
    assert pvt._cuando(igual) == "4 d · vence 11/12"
    con_margen = _fila(vence_cartera=date(2026, 12, 9), dias_cartera=2, separacion=2)
    assert pvt._cuando(con_margen) == "4 d · vence 11/12 · margen de Cartera 09/12"
    despues = _fila(vence_cartera=date(2026, 12, 15), dias_cartera=6, separacion=2)
    assert pvt._cuando(despues) == "4 d · vence 11/12 · margen de Cartera 15/12"
    pasado = _fila(
        dias=0,
        manda=0,
        vence=date(2026, 12, 4),
        vence_cartera=date(2026, 12, 2),
        dias_cartera=-2,
        separacion=2,
        margen_pasado=True,
    )
    assert pvt._cuando(pasado) == "hoy · vence 04/12 · margen de Cartera 02/12, ya pasó"
    lejos = _fila(
        dias=7,
        manda=7,
        vence=date(2026, 12, 16),
        vence_cartera=date(2026, 12, 3),
        dias_cartera=-1,
        separacion=8,
        margen_pasado=True,
        fechas_lejos=True,
    )
    assert pvt._cuando(lejos) == (
        "7 d · vence 16/12 · margen de Cartera 03/12, ya pasó · "
        "OJO: las dos fechas se llevan 8 días hábiles"
    )
    vencida = _fila(dias=-1, manda=-1, vence=date(2026, 12, 3), vence_cartera=date(2026, 12, 1))
    assert pvt._cuando(vencida) == "vencida hace 1 d · venció 03/12 · margen de Cartera 01/12"
    solo_cartera = _fila(
        dias=None, vence=None, vence_cartera=date(2026, 12, 2), dias_cartera=-2, manda=-2
    )
    assert pvt._cuando(solo_cartera) == (
        "vencida hace 2 d · venció 02/12 por Cartera (el motor no tiene su fecha de recepción)"
    )
    guardado = _fila(dias=3, vence=None, manda=3)
    assert pvt._cuando(guardado) == "3 d · sin fecha: es el plazo guardado"
    # El año solo se escribe cuando no es el de hoy.
    vieja = _fila(dias=-200, vence=date(2025, 12, 30), manda=-200)
    assert pvt._cuando(vieja, 2026) == "vencida hace 200 d · venció 30/12/2025"
    assert pvt._cuando(_fila(), 2026) == "4 d · vence 11/12"


def test_los_numeros_grandes_llevan_su_punto():
    assert (pvt._miles(4401), pvt._miles(999), pvt._miles(1234567)) == ("4.401", "999", "1.234.567")
    assert pvt._pesos(1183897286.4) == "$ 1.183.897.286"


def test_el_dia_se_puede_escribir_de_tres_maneras(base, capsys):
    de_siempre = pvt.main(["--gestor", "ana", "--hoy", "2026-12-04"], url=_url(base))
    uno = capsys.readouterr().out
    pvt.main(["--gestor", "ana", "--hoy", "04-12-2026"], url=_url(base))
    dos = capsys.readouterr().out
    pvt.main(["--gestor", "ana", "--hoy", "04/12/2026"], url=_url(base))
    tres = capsys.readouterr().out
    assert de_siempre == pvt.SALE_BIEN and uno == dos == tres
    # Lo que no es una fecha, y el año de dos cifras, no se adivinan.
    for mala in ("mañana", "04-12-26", "2026-13-01", "31/02/2026", "2026-12"):
        with pytest.raises(SystemExit):
            pvt.main(["--hoy", mala], url=_url(base))
        assert "no es una fecha" in capsys.readouterr().err, mala


def test_otro_dia_como_hoy(base, capsys):
    """El miércoles 09-12: la que vencía el 04 lleva dos días hábiles vencida (el 8 es
    festivo), y la del Dispensario está en el día de su margen de Cartera."""
    pvt.main(["--gestor", "ana", "--hoy", "2026-12-09"], url=_url(base))
    texto = capsys.readouterr().out
    assert "hoy 09/12/2026" in texto
    assert "  vencida hace 2 d · venció 04/12 · margen de Cartera 02/12 · HUS0000990001" in texto
    assert "  2 d · vence 11/12 · margen de Cartera 09/12 · HUS0000990003" in texto


# ── Solo lee, y no saca datos personales ─────────────────────────────────


def test_la_base_queda_igual_y_no_sale_ningun_dato_personal(base, tmp_path, capsys):
    huella = hashlib.sha256(base.read_bytes()).hexdigest()
    salida = tmp_path / "fuera del repo" / "POR VENCER.txt"
    codigo = pvt.main(["--hoy", HOY, "--todas", "--salida", str(salida)], url=_url(base))
    capturado = capsys.readouterr()
    assert codigo == pvt.SALE_BIEN
    assert hashlib.sha256(base.read_bytes()).hexdigest() == huella
    escrito = salida.read_text(encoding="utf-8")
    assert escrito.startswith("LO QUE ESTÁ POR VENCER") and escrito.endswith("\n")
    assert escrito.strip() in capturado.out and f"Quedó en: {salida}" in capturado.out
    for dato in PERSONALES:
        assert dato not in capturado.out and dato not in capturado.err and dato not in escrito


def test_no_deja_escribir_en_la_base(base):
    """La base se abre en solo lectura: aunque algo intentara guardar, no puede."""
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    motor = pvt.lb.abrir_en_lectura(_url(base))
    try:
        with Session(motor) as db, pytest.raises(OperationalError):
            db.execute(text("UPDATE historial SET estado = 'X'"))
    finally:
        motor.dispose()


def test_el_aviso_de_que_esta_leyendo_no_ensucia_el_informe(base, capsys):
    _, texto, avisos = _correr(base, capsys, "--gestor", "ana")
    assert texto.startswith("LO QUE ESTÁ POR VENCER")
    assert "Leyendo en solo lectura" in avisos and "Leyendo" not in texto


# ── Sin base ─────────────────────────────────────────────────────────────


def test_sin_la_base_lo_dice_en_claro(tmp_path, capsys):
    no_esta = f"sqlite:///{(tmp_path / 'no_esta.db').as_posix()}"
    assert pvt.main(["--hoy", HOY], url=no_esta) == pvt.SALE_SIN_BASE
    assert "No está la base del motor" in capsys.readouterr().out
    vacia = tmp_path / "vacia.db"
    vacia.write_bytes(b"")
    assert pvt.main(["--hoy", HOY], url=f"sqlite:///{vacia.as_posix()}") == pvt.SALE_SIN_BASE
    assert "está vacía" in capsys.readouterr().out
    assert pvt.main(["--hoy", HOY], url="postgresql://u@h/b") == pvt.SALE_SIN_BASE
    assert "SQLite" in capsys.readouterr().out


def test_una_base_que_no_es_del_motor_no_revienta(tmp_path, capsys):
    ajena = tmp_path / "ajena.db"
    motor = create_engine(f"sqlite:///{ajena.as_posix()}")
    with motor.begin() as con:
        con.exec_driver_sql("CREATE TABLE otra (id INTEGER)")
    motor.dispose()
    assert pvt.main(["--hoy", HOY], url=f"sqlite:///{ajena.as_posix()}") == pvt.SALE_SIN_BASE
    assert "No se pudo leer la base" in capsys.readouterr().out


# ── Cómo está cada factura que se pide por su número ─────────────────────


@pytest.fixture
def base_del_plan(tmp_path, monkeypatch) -> Path:
    """Las clases de factura que nombra el plan de trabajo del 04-12-2026: una vencida que
    sigue sin radicar, una ya radicada por correo, una que el robot de «Subir Excel» envió
    y nadie marcó, una levantada y una que solo tiene copias ocultas. Las facturas, el GI y
    los valores son de juguete."""
    carpetas = tmp_path / "carpetas de los GI"
    (carpetas / "GI-33-9784-2026").mkdir(parents=True)
    (carpetas / "GI-33-9784-2026" / "GI-33-9784-2026.pdf").write_bytes(b"%PDF-1.4")
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(carpetas))
    ruta = tmp_path / "motor_del_plan.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    with Session(motor) as db:
        vencida = _glosa(
            "HUS0000970942",
            "SEGUROS DEL ESTADO S.A.",
            date(2026, 11, 11),  # el motor: venció ayer
            fecha_vencimiento=datetime(2026, 12, 1),
            valor_objetado=1_265_400.0,
            dictamen=ESCRITO,
            veredicto_radicar=veredicto_guardado.LISTO,
            veredicto_huella=veredicto_guardado.huella(ESCRITO),
        )
        db.add_all(
            [
                vencida,
                _glosa(
                    "HUS0000970465",
                    "SANITAS EPS",
                    date(2026, 11, 10),
                    estado="RESPONDIDA",
                    workflow_state="RADICADA_EN_EPS",
                    valor_objetado=2_000_000.0,
                    numero_radicado="GI-33-9784-2026",
                    radicado_en=datetime(2026, 11, 30, 15, 0),
                    radicado_por="ana@hus.test",
                    radicado_observacion="Enviado por el motor desde glosas@hus.test a la entidad.",
                ),
                _glosa(
                    "HUS0000970786",
                    "MUNDIAL DE SEGUROS",
                    date(2026, 11, 10),
                    workflow_state="RADICADA_EN_EPS",
                    numero_radicado="778899",
                    radicado_en=datetime(2025, 12, 30, 15, 0),
                    radicado_observacion="en el portal",
                ),
                _glosa(  # el motor: 16/12; el robot de «Subir Excel» ya la envió
                    "HUS0000972027",
                    "MUTUAL SER EPS",
                    date(2026, 11, 24),
                    fecha_vencimiento=datetime(2026, 12, 3),
                    valor_objetado=398_600.0,
                ),
                EnvioFacturaRecord(
                    entidad="MUTUAL SER",
                    factura="HUS0000972027",
                    estado="ENVIADA",
                    valor=398_600.0,
                    enviada_en=datetime(2026, 12, 2, 16, 0),
                ),
                _glosa(  # radicada a mano, sin fecha ni número: no se le inventan
                    "HUS0000970787",
                    "MUNDIAL DE SEGUROS",
                    date(2026, 11, 10),
                    workflow_state="RADICADA_EN_EPS",
                ),
                # Una copia oculta de la que sigue corriendo: no cuenta ni se nombra.
                _glosa(
                    "HUS0000970942",
                    "SEGUROS DEL ESTADO S.A.",
                    date(2026, 11, 11),
                    estado="DUPLICADA_OCULTA",
                ),
                _glosa("HUS0000960001", "FAMISANAR", date(2026, 10, 1), estado="LEVANTADA"),
                _glosa("HUS0000970943", "FAMISANAR", date(2026, 11, 19), estado="DUPLICADA_OCULTA"),
                _glosa("HUS0001970942", "FAMISANAR", date(2026, 11, 19)),  # termina igual
            ]
        )
        db.flush()
        for _ in range(2):
            db.add(
                ConceptoGlosaRecord(
                    glosa_id=vencida.id,
                    factura=vencida.factura,
                    codigo_glosa="SO3601",
                    valor_objetado=632_700,
                    respondido_en=datetime(2026, 12, 1),
                )
            )
        db.commit()
    motor.dispose()
    return ruta


LAS_DEL_PLAN = (
    "HUS0000970942,HUS970465",
    "972027;HUS0000960001",
    "HUS0000970943",
    "HUS0000999999",
    "HUS0000970786",
)


def _bloques(texto: str) -> dict[str, str]:
    """Lo que el informe dice de cada factura: su título y sus renglones."""
    bloques = {}
    for bloque in texto.rstrip("\n").split("\n\n")[1:]:
        titulo, _, resto = bloque.partition("\n")
        bloques[titulo] = resto
    return bloques


def test_con_factura_dice_como_esta_cada_una_en_el_orden_pedido(base_del_plan, capsys):
    codigo, texto, _ = _correr(base_del_plan, capsys, "--factura", *LAS_DEL_PLAN)
    assert codigo == pvt.SALE_BIEN
    assert texto.startswith("CÓMO ESTÁ CADA FACTURA EN EL MOTOR · hoy 04/12/2026\n")
    assert (
        "Se pidieron 7: siguen contra el reloj, 2 · ya radicadas, 2 · cerradas de otra "
        "manera, 1 · no están en el motor, 2." in texto
    )
    assert list(_bloques(texto)) == [
        "HUS0000970942 · SIGUE CONTRA EL RELOJ",
        "HUS0000970465 · YA ESTÁ RADICADA",
        "HUS0000972027 · SIGUE CONTRA EL RELOJ",
        "HUS0000960001 · YA NO CORRE",
        "HUS0000970943 · NO ESTÁ EN EL MOTOR",
        "HUS0000999999 · NO ESTÁ EN EL MOTOR",
        "HUS0000970786 · YA ESTÁ RADICADA",
    ]
    # La que termina igual no se cuela, y no dice «por vencer»: es otra consulta.
    assert "HUS0001970942" not in texto and "LO QUE ESTÁ POR VENCER" not in texto


def test_la_que_sigue_corriendo_sale_con_el_renglon_del_informe(base_del_plan, capsys):
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000970942")
    assert _bloques(texto)["HUS0000970942 · SIGUE CONTRA EL RELOJ"] == (
        "  vencida hace 1 d · venció 03/12 · margen de Cartera 01/12 · HUS0000970942 · "
        "SEGUROS DEL ESTADO S.A. · $ 1.265.400 · ANA PRUEBA\n"
        "      escrito: LISTO · renglones con respuesta: 2 de 2\n"
        "      sale por: a mano en su portal"
    )


def test_la_radicada_dice_cuando_con_que_gi_por_donde_y_si_esta_la_evidencia(base_del_plan, capsys):
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000970465")
    assert _bloques(texto)["HUS0000970465 · YA ESTÁ RADICADA"] == (
        "  radicada el 30/11 · GI-33-9784-2026 · Correo, desde el motor · SANITAS EPS · "
        "$ 2.000.000\n"
        "      evidencia en el disco: SÍ"
    )


def test_si_falta_el_pdf_del_gi_en_el_disco_lo_dice(base_del_plan, capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("CARPETA_DE_LOS_GI", str(tmp_path / "otra carpeta"))
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000970465")
    assert "      evidencia en el disco: NO: GI-33-9784-2026.pdf" in texto


def test_la_radicada_sin_gi_no_se_le_inventa_y_la_de_otro_anio_lleva_el_anio(base_del_plan, capsys):
    """Radicada a mano con el número del portal: no hay GI ni carpeta. Se dice así."""
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000970786")
    assert _bloques(texto)["HUS0000970786 · YA ESTÁ RADICADA"] == (
        "  radicada el 30/12/2025 · sin GI anotado · A mano, con «Marcar radicada» · "
        "MUNDIAL DE SEGUROS · $ 100.000\n"
        "      sin evidencia anotada · radicado de la entidad: 778899"
    )


def test_la_radicada_sin_fecha_ni_numero_lo_dice(base_del_plan, capsys):
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000970787")
    assert _bloques(texto)["HUS0000970787 · YA ESTÁ RADICADA"] == (
        "  radicada sin fecha guardada · sin GI anotado · A mano, con «Marcar radicada» · "
        "MUNDIAL DE SEGUROS · $ 100.000\n"
        "      sin evidencia anotada"
    )


def test_la_que_envio_el_robot_y_sigue_corriendo_lleva_su_aviso(base_del_plan, capsys):
    """El robot de «Subir Excel» no marca la glosa: se ve el envío, la glosa que sigue
    contra el reloj y el aviso de que falta «Marcar radicada»."""
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000972027")
    bloque = _bloques(texto)["HUS0000972027 · SIGUE CONTRA EL RELOJ"]
    assert "  7 d · vence 16/12 · margen de Cartera 03/12, ya pasó · OJO: las dos fechas" in bloque
    assert (
        "  enviada el 02/12 · sin GI anotado · Robot del portal, desde «Subir Excel» · "
        "MUTUAL SER · $ 398.600" in bloque
    )
    assert bloque.endswith(
        "  OJO: tiene algo radicado y una glosa que sigue contra el reloj. Mire si es la misma "
        "respuesta: si lo es, falta «Marcar radicada» en la Bandeja."
    )
    # Las que no tienen las dos cosas no llevan ese aviso.
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000970942", "HUS0000970465")
    assert "falta «Marcar radicada»" not in texto


def test_la_cerrada_y_la_que_solo_tiene_copias_ocultas(base_del_plan, capsys):
    _, texto, _ = _correr(base_del_plan, capsys, "--factura", "HUS0000960001", "970943", "999999")
    bloques = _bloques(texto)
    assert bloques["HUS0000960001 · YA NO CORRE"] == "  LEVANTADA · FAMISANAR · $ 100.000"
    assert bloques["HUS0000970943 · NO ESTÁ EN EL MOTOR"] == (
        "  Solo tiene copias ocultas de la caja de conceptos (1): no cuentan."
    )
    assert bloques["HUS0000999999 · NO ESTÁ EN EL MOTOR"] == ""


@pytest.mark.parametrize(
    "escrito, facturas",
    [
        (["HUS1,HUS2"], ["HUS1", "HUS2"]),
        (["HUS1", "HUS2"], ["HUS1", "HUS2"]),
        (["HUS1; HUS2 ,", " HUS3\tHUS4\n"], ["HUS1", "HUS2", "HUS3", "HUS4"]),
        ([",", "  "], []),
    ],
)
def test_las_facturas_van_separadas_por_espacio_coma_o_punto_y_coma(escrito, facturas):
    assert pvt.facturas_escritas(escrito) == facturas


def test_sin_ninguna_factura_escrita_lo_dice(base_del_plan, capsys):
    with pytest.raises(SystemExit):
        pvt.main(["--factura", "--hoy", HOY], url=_url(base_del_plan))
    assert "--factura" in capsys.readouterr().err
    assert "No se escribió ninguna factura" in pvt.de_las_facturas({"hoy": EL_DIA, "facturas": []})
    # Solo comas: no hay factura que buscar, y sale el informe de siempre.
    codigo, texto, _ = _correr(base_del_plan, capsys, "--factura", ",")
    assert codigo == pvt.SALE_BIEN and texto.startswith("LO QUE ESTÁ POR VENCER")


def test_la_consulta_por_factura_tampoco_cambia_la_base_ni_saca_datos_personales(
    base_del_plan, tmp_path, capsys
):
    huella = hashlib.sha256(base_del_plan.read_bytes()).hexdigest()
    salida = tmp_path / "fuera del repo" / "COMO ESTAN.txt"
    codigo = pvt.main(
        ["--hoy", HOY, "--factura", *LAS_DEL_PLAN, "--salida", str(salida)],
        url=_url(base_del_plan),
    )
    capturado = capsys.readouterr()
    assert codigo == pvt.SALE_BIEN
    assert hashlib.sha256(base_del_plan.read_bytes()).hexdigest() == huella
    escrito = salida.read_text(encoding="utf-8")
    assert escrito.startswith("CÓMO ESTÁ CADA FACTURA EN EL MOTOR") and escrito.endswith("\n")
    assert escrito.strip() in capturado.out
    for dato in (*PERSONALES, "ana@hus.test"):
        assert dato not in capturado.out and dato not in capturado.err and dato not in escrito


def test_la_consulta_por_factura_con_otro_dia_como_hoy(base_del_plan, capsys):
    """Venció el 03-12. Vista el 09-12 lleva 3 días hábiles vencida: el 8 es festivo."""
    codigo = pvt.main(
        ["--factura", "HUS0000970942", "--hoy", "2026-12-09"], url=_url(base_del_plan)
    )
    texto = capsys.readouterr().out
    assert codigo == pvt.SALE_BIEN
    assert texto.startswith("CÓMO ESTÁ CADA FACTURA EN EL MOTOR · hoy 09/12/2026\n")
    assert "  vencida hace 3 d · venció 03/12 · margen de Cartera 01/12 · HUS0000970942" in texto


def test_con_un_gestor_que_no_existe_la_consulta_por_factura_sale_bien(base_del_plan, capsys):
    """No filtra por gestor: cada renglón dice de quién es."""
    codigo, texto, _ = _correr(
        base_del_plan, capsys, "--gestor", "NADIE", "--factura", "HUS0000970942"
    )
    assert codigo == pvt.SALE_BIEN and "· ANA PRUEBA\n" in texto


# ── El lanzador y la guía ────────────────────────────────────────────────


def test_el_lanzador_es_de_doble_clic_y_dice_con_que_permisos():
    crudo = (RAIZ / "tools" / "POR_VENCER.cmd").read_bytes()
    texto = crudo.decode("ascii")  # sin tildes: cmd.exe las daña
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\por_vencer.py %*" in texto
    assert "SOLO LEE" in texto
    assert ".\\tools\\POR_VENCER.cmd --gestor YESID" in texto
    assert ".\\tools\\POR_VENCER.cmd --factura HUS" in texto
    # No ofrece una opción que el comando ya no tiene.
    assert "--vencidas" not in texto


def test_cada_opcion_del_comando_esta_en_la_guia_y_ninguna_de_mas():
    guia = (RAIZ / "docs" / "POR_VENCER.md").read_text(encoding="utf-8")
    opciones = ("--gestor", "--entidad", "--dias", "--atras", "--hoy", "--todas", "--tope")
    for opcion in (*opciones, "--factura"):
        assert opcion in guia, opcion
    assert "--salida" in guia and "--vencidas" not in guia
    assert "cd C:\\motor-glosas\\repo" in guia
    assert "sin administrador" in guia
    assert "P-293" in guia


def test_la_opcion_que_se_quito_ya_no_se_acepta(base, capsys):
    with pytest.raises(SystemExit):
        pvt.main(["--vencidas", "3", "--hoy", HOY], url=_url(base))
    assert "--vencidas" in capsys.readouterr().err
