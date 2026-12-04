"""El comando del PC que dice lo que está por vencer (04-12-2026).

Yesid, 04-12-2026: «dígame cómo estamos de facturas próximas a vencer y cómo está en el
motor para radicarlas desde allá», y «pero solo las mías, las de Yesid» (G-70). Desde la
nube no se ve el motor del PC: `tools\\POR_VENCER.cmd` saca la lista allá.

Lo que se cuida:
  · con --gestor salen solo las suyas, y el informe dice a quiénes incluyó;
  · lo que vence hoy va primero y lo ya vencido al final, con tope y diciendo cuántas más hay;
  · cada renglón dice los días que mandan y la fecha de cada cuenta (el motor y Cartera);
  · la base queda igual, y no sale el nombre del paciente ni su documento;
  · sin base, con otro tipo de base o con un gestor que no existe, lo dice en claro;
  · el lanzador es de doble clic, en ASCII y con CRLF, y dice con qué permisos se corre.

Los nombres, las facturas y los valores son de juguete. «Hoy» es el viernes 04-12-2026.
"""

from __future__ import annotations

import hashlib
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import por_vencer as pvt  # noqa: E402

from app.database import Base  # noqa: E402
from app.models.db import ConceptoGlosaRecord, GlosaRecord  # noqa: E402
from app.services import veredicto_guardado  # noqa: E402

HOY = "2026-12-04"
PERSONALES = ("PACIENTE DE PRUEBA", "1098765432")
ESCRITO = "<p>ESE HUS NO ACEPTA LA GLOSA: el servicio se prestó y está soportado.</p>"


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
    ruta = tmp_path / "motor_de_prueba.db"
    motor = create_engine(f"sqlite:///{ruta.as_posix()}")
    Base.metadata.create_all(motor)
    with Session(motor) as db:
        lista = _glosa(
            "HUS0000990001",
            "FAMISANAR",
            date(2026, 11, 12),  # vence hoy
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
                _glosa(  # 4 días por el motor, 2 por Cartera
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
                _glosa("HUS0000990010", "FAMISANAR", date(2026, 3, 2)),  # vencidas hace meses
                _glosa("HUS0000990011", "FAMISANAR", date(2026, 3, 3)),
                _glosa("HUS0000990012", "FAMISANAR", date(2026, 3, 4)),
            ]
        )
        db.flush()
        for n in range(3):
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
    assert "Entran las de: ANA PRUEBA (8)." in texto
    assert "Contra el reloj (sin radicar ni resolver): 8." in texto
    assert "Vencidas o a 10 días hábiles o menos: 7 · $ 2.100.000." in texto
    for suya in ("990001", "990002", "990003", "990004", "990010", "990011", "990012"):
        assert f"HUS0000{suya}" in texto
    for ajena in ("990005", "990006", "990007"):
        assert f"HUS0000{ajena}" not in texto
    assert "OTRO GESTOR" not in texto and "OJO" not in texto


def test_sin_gestor_salen_las_de_todos_con_el_nombre_en_cada_renglon(base, capsys):
    codigo, texto, _ = _correr(base, capsys)
    assert codigo == pvt.SALE_BIEN
    assert "· todos los gestores ·" in texto and "Entran las de" not in texto
    assert "HUS0000990005 · FAMISANAR · $ 100.000 · OTRO GESTOR DE PRUEBA\n" in texto
    assert "HUS0000990002 · FOMAG · $ 100.000 · ANA PRUEBA" in texto


def test_un_gestor_que_no_esta_no_lista_nada_y_dice_quienes_hay(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "NADIE")
    assert codigo == pvt.SALE_SIN_ESE_GESTOR
    assert "No hay facturas contra el reloj de un gestor que contenga «NADIE»" in texto
    assert "   ANA PRUEBA: 8\n   OTRO GESTOR DE PRUEBA: 1" in texto
    assert "HUS0000" not in texto and "RESUMEN" not in texto


def test_un_pedazo_de_nombre_que_coincide_con_dos_lo_avisa(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "prueba")
    assert codigo == pvt.SALE_BIEN
    assert "Entran las de: ANA PRUEBA (8) · OTRO GESTOR DE PRUEBA (1)." in texto
    assert "OJO: «prueba» coincide con 2 gestores." in texto
    assert "HUS0000990005" in texto and "HUS0000990001" in texto
    # Con el nombre completo queda una sola.
    _, una, _ = _correr(base, capsys, "--gestor", "ana prueba")
    assert "Entran las de: ANA PRUEBA (8)." in una and "OJO" not in una


# ── Qué dice de cada una ─────────────────────────────────────────────────


def test_cada_renglon_dice_los_dias_la_fecha_el_escrito_y_el_canal(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    assert (
        "  hoy · vence 04/12 · HUS0000990001 · FAMISANAR · $ 1.500.000\n"
        "      escrito: LISTO · marcada respondida · 3 de 3 renglones contestados\n"
        "      sale por: correo desde el motor"
    ) in texto
    assert (
        "  vencida hace 1 d · venció 03/12 · HUS0000990002 · FOMAG · $ 100.000\n"
        "      escrito: sin escrito · sin renglones del DGH\n"
        "      sale por: robot de Horus (FOMAG), desde «Marcar radicada»"
    ) in texto
    # Cartera vence antes que el motor: manda Cartera, y salen las dos fechas.
    assert "  2 d · vence 09/12 por Cartera, 11/12 por el motor · HUS0000990003" in texto
    assert "  4 d · vence 11/12 · HUS0000990004 · NUEVA EPS" in texto
    assert "      sale por: a mano en NUEVA EPS: pide captcha o token" in texto
    # Lo vencido este mismo año va sin el año.
    assert "venció 26/03 · HUS0000990012" in texto


def test_lo_que_vence_hoy_va_primero_y_lo_ya_vencido_al_final(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    orden = [
        texto.index("\nVENCEN HOY: 1 · $ 1.500.000"),
        texto.index("\nEN 1 A 3 DÍAS HÁBILES: 1 · $ 100.000"),
        texto.index("\nEN 4 DÍAS HÁBILES O MÁS: 1 · $ 100.000"),
        texto.index("\nYA VENCIDAS: 4 · $ 400.000"),
        texto.index("\nRESUMEN"),
    ]
    assert orden == sorted(orden)
    # Arriba, la cuenta de cada tramo, con lo vencido primero.
    cabecera = texto[: texto.index("\nVENCEN HOY")]
    assert "   Ya vencidas: 4 · $ 400.000\n   Vencen hoy: 1 · $ 1.500.000" in cabecera


def test_de_lo_vencido_salen_primero_las_que_vencieron_hace_menos_y_con_tope(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana", "--vencidas", "2")
    vencidas = texto[texto.index("\nYA VENCIDAS") : texto.index("\nRESUMEN")]
    assert vencidas.index("HUS0000990002") < vencidas.index("HUS0000990012")
    assert "HUS0000990011" not in vencidas and "HUS0000990010" not in vencidas
    assert "  … y 2 más, vencidas hace más tiempo. Con --vencidas 4 salen todas." in vencidas
    # El tope no cambia las cuentas.
    assert "YA VENCIDAS: 4 · $ 400.000" in texto
    _, todas, _ = _correr(base, capsys, "--gestor", "ana")
    assert "más, vencidas hace más tiempo" not in todas
    _, ninguna, _ = _correr(base, capsys, "--gestor", "ana", "--vencidas", "0")
    assert "  … y 4 más, vencidas hace más tiempo." in ninguna


def test_el_resumen_dice_cuantas_salen_con_un_boton(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana")
    resumen = texto[texto.index("\nRESUMEN") :]
    # FAMISANAR (4 por correo), FOMAG y el Dispensario (con su robot); NUEVA EPS, a mano.
    assert "  Salen con un botón de «Marcar radicada»: 6 · $ 2.000.000" in resumen
    assert "  Se radican a mano o por fuera de la ventana: 1 · $ 100.000" in resumen
    assert "  Cómo va el escrito: sin escrito: 6 · LISTO: 1" in resumen
    assert "     4 · correo desde el motor" in resumen


def test_con_menos_dias_salen_menos(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana", "--dias", "0")
    assert "Vencidas o a 0 días hábiles o menos: 5 · $ 1.900.000." in texto
    assert "HUS0000990003" not in texto and "HUS0000990004" not in texto
    _, solo_vencidas, _ = _correr(base, capsys, "--gestor", "ana", "--dias", "-1")
    assert "HUS0000990001" not in solo_vencidas and "HUS0000990002" in solo_vencidas
    _, mas, _ = _correr(base, capsys, "--gestor", "ana", "--dias", "12")
    assert "HUS0000990006" in mas


def test_cuando_el_tope_deja_por_fuera_lo_dice(base, capsys):
    _, texto, _ = _correr(base, capsys, "--gestor", "ana", "--tope", "5")
    assert "OJO: hay 2 más, vencidas hace más tiempo, que no se leyeron." in texto
    # Lo que queda por fuera es lo más viejo: lo que está por vencer sigue saliendo.
    for viva in ("990001", "990002", "990003", "990004"):
        assert f"HUS0000{viva}" in texto


def test_si_no_hay_nada_en_el_plazo_lo_dice(base, capsys):
    codigo, texto, _ = _correr(base, capsys, "--gestor", "OTRO", "--dias", "-5")
    assert codigo == pvt.SALE_BIEN
    assert "Entran las de: OTRO GESTOR DE PRUEBA (1)." in texto
    assert "No hay nada vencido ni por vencer en ese plazo." in texto
    assert "RESUMEN" not in texto


# ── La fecha de cada cuenta ──────────────────────────────────────────────


def _fila(**campos):
    datos = dict(
        dias=4,
        vence=date(2026, 12, 11),
        vence_cartera=None,
        dias_cartera=None,
        manda=4,
        manda_cartera=False,
    )
    datos.update(campos)
    return SimpleNamespace(**datos)


def test_la_fecha_de_cada_cuenta():
    assert pvt._cuando(_fila()) == "4 d · vence 11/12"
    igual = _fila(vence_cartera=date(2026, 12, 11), dias_cartera=4)
    assert pvt._cuando(igual) == "4 d · vence 11/12"
    cartera_antes = _fila(
        vence_cartera=date(2026, 12, 9), dias_cartera=2, manda=2, manda_cartera=True
    )
    assert pvt._cuando(cartera_antes) == "2 d · vence 09/12 por Cartera, 11/12 por el motor"
    cartera_despues = _fila(vence_cartera=date(2026, 12, 15), dias_cartera=6)
    assert pvt._cuando(cartera_despues) == "4 d · vence 11/12 por el motor, 15/12 por Cartera"
    solo_cartera = _fila(
        dias=None, vence=None, vence_cartera=date(2026, 12, 2), dias_cartera=-2, manda=-2
    )
    assert pvt._cuando(solo_cartera) == "vencida hace 2 d · venció 02/12 (Cartera)"
    guardado = _fila(dias=3, vence=None, manda=3)
    assert pvt._cuando(guardado) == "3 d · sin fecha: es el plazo guardado"
    assert pvt._cuando(_fila(dias=0, vence=date(2026, 12, 4), manda=0)) == "hoy · vence 04/12"
    # El año solo se escribe cuando no es el de hoy.
    vieja = _fila(dias=-200, vence=date(2025, 12, 30), manda=-200)
    assert pvt._cuando(vieja, 2026) == "vencida hace 200 d · venció 30/12/2025"
    assert pvt._cuando(_fila(), 2026) == "4 d · vence 11/12"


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
    """El miércoles 09-12: la que vencía hoy lleva dos días hábiles vencida (el 8 es festivo)."""
    pvt.main(["--gestor", "ana", "--hoy", "2026-12-09"], url=_url(base))
    texto = capsys.readouterr().out
    assert "hoy 09/12/2026" in texto
    assert "  vencida hace 2 d · venció 04/12 · HUS0000990001" in texto
    assert "  hoy · vence 09/12 por Cartera, 11/12 por el motor · HUS0000990003" in texto


# ── Solo lee, y no saca datos personales ─────────────────────────────────


def test_la_base_queda_igual_y_no_sale_ningun_dato_personal(base, tmp_path, capsys):
    huella = hashlib.sha256(base.read_bytes()).hexdigest()
    salida = tmp_path / "fuera del repo" / "POR VENCER.txt"
    codigo = pvt.main(["--hoy", HOY, "--salida", str(salida)], url=_url(base))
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


# ── El lanzador y la guía ────────────────────────────────────────────────


def test_el_lanzador_es_de_doble_clic_y_dice_con_que_permisos():
    crudo = (RAIZ / "tools" / "POR_VENCER.cmd").read_bytes()
    texto = crudo.decode("ascii")  # sin tildes: cmd.exe las daña
    assert b"\r\n" in crudo and b"\n" not in crudo.replace(b"\r\n", b"")
    assert "PERMISOS: sesion normal" in texto
    assert "tools\\por_vencer.py %*" in texto
    assert "SOLO LEE" in texto
    assert ".\\tools\\POR_VENCER.cmd --gestor YESID" in texto


def test_cada_opcion_del_comando_esta_en_la_guia():
    guia = (RAIZ / "docs" / "POR_VENCER.md").read_text(encoding="utf-8")
    for opcion in ("--gestor", "--dias", "--hoy", "--vencidas", "--tope", "--salida"):
        assert opcion in guia, opcion
    assert "cd C:\\motor-glosas\\repo" in guia
    assert "sin administrador" in guia
