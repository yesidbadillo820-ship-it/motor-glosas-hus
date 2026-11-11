"""Lo que dejó el botón «Auto-balancear», y su corrección (P-193, 11-11-2026).

CASO REAL. Yesid corrió en el PC dos consultas el 11-11-2026. El clic del
28-09-2026 repartió 100 glosas que estaban a nombre de una sola cuenta de
administración: 88 quedaron en 23 gestores, 8 en 2 cuentas de administración y 4
en un correo que hoy no tiene cuenta. En las 100, donde va el nombre del gestor
quedó un correo. Yesid, 11-11-2026: «bueno arregla y corrige lo pendiente».

Lo que se cuida:
- ver no cambia nada, y no muestra nombres ni correos;
- el nombre se corrige con el de la cuenta; sin cuenta no se inventa;
- pasar las que no están en gestores exige el correo de un gestor activo;
- el piloto cambia una sola glosa;
- no se toca lo que alguien movió después del clic, ni el escrito, el estado o
  la plata de ninguna;
- cada cambio queda en el registro de actividad con lo que había antes.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.db import AuditLogRecord, GlosaRecord, UsuarioRecord
from app.services import correccion_auto_asignar as correccion

QUIEN = "herramienta:prueba"
ADMIN = "admin.uno@ejemplo.test"
ADMIN_2 = "admin.dos@ejemplo.test"
GESTOR_A = "gestor.a@ejemplo.test"
GESTOR_B = "gestor.b@ejemplo.test"
SIN_CUENTA = "ya.no.esta@ejemplo.test"


@pytest.fixture
def Session():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    yield sessionmaker(bind=eng)
    eng.dispose()


def _cuenta(correo, nombre, rol, activo=1):
    return UsuarioRecord(email=correo, nombre=nombre, rol=rol, activo=activo, password_hash="x")


def _armar(Session) -> dict[str, list[int]]:
    """El clic, como lo dejó el botón viejo: el correo en los dos campos."""
    s = Session()
    s.add_all(
        [
            _cuenta(ADMIN, "Administración Uno", "SUPER_ADMIN"),
            _cuenta(ADMIN_2, "Administración Dos", "SUPER_ADMIN"),
            _cuenta(GESTOR_A, "Gestora A", "AUDITOR"),
            _cuenta(GESTOR_B, "Gestor B", "AUDITOR"),
            _cuenta("inactivo@ejemplo.test", "Gestor Retirado", "AUDITOR", activo=0),
            _cuenta("consulta@ejemplo.test", "Solo Consulta", "VIEWER"),
            _cuenta("sin.nombre@ejemplo.test", "", "AUDITOR"),
        ]
    )
    reparto = (
        [GESTOR_A] * 3
        + [GESTOR_B] * 2
        + [ADMIN_2] * 2
        + [SIN_CUENTA]
        + ["sin.nombre@ejemplo.test"]
        + [GESTOR_A]
    )
    grupos: dict[str, list[int]] = {}
    for i, destino in enumerate(reparto, start=1):
        g = GlosaRecord(
            eps="ENTIDAD FICTICIA",
            paciente="PACIENTE FICTICIO",
            factura=f"HUS00009990{i:02d}",
            codigo_glosa="TA0201",
            valor_objetado=1000.0 * i,
            valor_aceptado=0.0,
            etapa="RESPUESTA A GLOSA",
            estado="RESPONDIDA",
            workflow_state="RESPONDIDA",
            dictamen=f"<p>escrito {i}</p>",
            auditor_email=destino,
            gestor_nombre=destino,
        )
        s.add(g)
        s.flush()
        s.add(
            AuditLogRecord(
                usuario_email=ADMIN,
                usuario_rol="SUPER_ADMIN",
                accion="AUTO_ASIGNAR",
                tabla="glosas",
                registro_id=g.id,
                valor_anterior=ADMIN,
                valor_nuevo=destino,
                detalle="round-robin balanceado",
            )
        )
        grupos.setdefault(destino, []).append(g.id)
    # La última la pasó después una persona a Gestor B, con su nombre.
    ultima = s.get(GlosaRecord, grupos[GESTOR_A][-1])
    ultima.auditor_email, ultima.gestor_nombre = GESTOR_B, "Gestor B"
    grupos["movida_despues"] = [grupos[GESTOR_A].pop()]
    # Una glosa que el botón nunca movió, con un correo por nombre: no es de esto.
    ajena = GlosaRecord(
        eps="ENTIDAD FICTICIA",
        paciente="PACIENTE FICTICIO",
        factura="HUS0000999099",
        valor_objetado=5.0,
        valor_aceptado=0.0,
        etapa="RESPUESTA A GLOSA",
        estado="RESPONDIDA",
        auditor_email=ADMIN_2,
        gestor_nombre=ADMIN_2,
    )
    s.add(ajena)
    s.commit()
    grupos["ajena"] = [ajena.id]
    s.close()
    return grupos


def _foto(Session) -> dict[int, tuple]:
    s = Session()
    try:
        return {
            g.id: (g.auditor_email, g.gestor_nombre, g.estado, g.dictamen, g.valor_objetado)
            for g in s.query(GlosaRecord).order_by(GlosaRecord.id)
        }
    finally:
        s.close()


def _anotado(Session) -> list[AuditLogRecord]:
    s = Session()
    try:
        filas = s.query(AuditLogRecord).filter(AuditLogRecord.accion == correccion.ACCION).all()
        s.expunge_all()
        return filas
    finally:
        s.close()


def test_ver_cuenta_lo_que_dejo_el_boton_y_no_cambia_nada(Session):
    _armar(Session)
    antes = _foto(Session)
    s = Session()
    try:
        d = correccion.diagnostico(s)
    finally:
        s.close()
    assert d == {
        "movidas_por_el_boton": 10,
        "ya_no_estan": 0,
        "las_movio_alguien_despues": 1,
        "siguen_como_las_dejo": 9,
        "por_rol": {"(sin cuenta)": 1, "AUDITOR": 6, "SUPER_ADMIN": 2},
        "no_estan_en_gestores": 3,
        "nombre_es_un_correo": 9,
        "nombre_se_puede_corregir": 7,
        "nombre_sin_cuenta_de_donde_sacarlo": 2,
    }
    assert _foto(Session) == antes and not _anotado(Session)
    # Ni un correo ni un nombre en lo que se muestra.
    assert "@" not in repr(d) and "Gestor" not in repr(d)


def test_el_piloto_de_nombres_cambia_una_sola_glosa(Session):
    grupos = _armar(Session)
    antes = _foto(Session)
    s = Session()
    try:
        r = correccion.corregir_nombres(s, quien=QUIEN, solo_una=True)
    finally:
        s.close()
    assert r["corregidas"] == 1 and r["quedan_por_corregir"] == 6
    assert r["sin_cuenta_de_donde_sacar_el_nombre"] == 2
    (gid,) = r["glosas"]
    assert gid == grupos[GESTOR_A][0]
    despues = _foto(Session)
    assert despues[gid] == (GESTOR_A, "Gestora A", *antes[gid][2:])
    assert {k: v for k, v in despues.items() if k != gid} == {
        k: v for k, v in antes.items() if k != gid
    }
    (fila,) = _anotado(Session)
    assert (fila.registro_id, fila.campo) == (gid, "gestor_nombre")
    assert (fila.valor_anterior, fila.valor_nuevo) == (GESTOR_A, "Gestora A")
    assert fila.usuario_email == QUIEN and "P-193" in fila.detalle


def test_arreglar_los_nombres_pone_el_de_la_cuenta_y_no_inventa(Session):
    grupos = _armar(Session)
    antes = _foto(Session)
    s = Session()
    try:
        r = correccion.corregir_nombres(s, quien=QUIEN)
        otra_vez = correccion.corregir_nombres(s, quien=QUIEN)
    finally:
        s.close()
    assert r["corregidas"] == 7 and r["quedan_por_corregir"] == 0
    assert r["sin_cuenta_de_donde_sacar_el_nombre"] == 2
    # Correrlo dos veces no cambia nada más.
    assert otra_vez["corregidas"] == 0
    despues = _foto(Session)
    for gid in grupos[GESTOR_A]:
        assert despues[gid][:2] == (GESTOR_A, "Gestora A")
    for gid in grupos[GESTOR_B]:
        assert despues[gid][:2] == (GESTOR_B, "Gestor B")
    for gid in grupos[ADMIN_2]:
        assert despues[gid][:2] == (ADMIN_2, "Administración Dos")
    # Sin cuenta, o con cuenta sin nombre: no se sabe cómo se llama. Se deja.
    for gid in grupos[SIN_CUENTA] + grupos["sin.nombre@ejemplo.test"]:
        assert despues[gid] == antes[gid]
    # La que una persona movió después, y la que el botón nunca tocó: iguales.
    for gid in grupos["movida_despues"] + grupos["ajena"]:
        assert despues[gid] == antes[gid]
    # Ni el escrito, ni el estado, ni la plata de ninguna.
    assert {k: v[2:] for k, v in despues.items()} == {k: v[2:] for k, v in antes.items()}
    assert len(_anotado(Session)) == 7


@pytest.mark.parametrize(
    "destino, dice",
    [
        ("", "Falta el correo"),
        ("nadie@ejemplo.test", "No hay ninguna cuenta"),
        ("inactivo@ejemplo.test", "inactiva"),
        (ADMIN, "no es de un gestor"),
        ("consulta@ejemplo.test", "no es de un gestor"),
    ],
)
def test_pasar_exige_el_correo_de_un_gestor_activo(Session, destino, dice):
    _armar(Session)
    antes = _foto(Session)
    s = Session()
    try:
        with pytest.raises(correccion.NoSePuedeCorregir) as e:
            correccion.pasar_a_un_gestor(s, destino, quien=QUIEN)
    finally:
        s.close()
    assert dice in str(e.value) and "No se movió nada" in str(e.value)
    assert _foto(Session) == antes and not _anotado(Session)


def test_el_piloto_de_pasar_mueve_una_sola(Session):
    grupos = _armar(Session)
    antes = _foto(Session)
    s = Session()
    try:
        r = correccion.pasar_a_un_gestor(s, "  GESTOR.B@ejemplo.test ", quien=QUIEN, solo_una=True)
    finally:
        s.close()
    assert r["pasadas"] == 1 and r["quedan_por_pasar"] == 2
    (gid,) = r["glosas"]
    assert gid == grupos[ADMIN_2][0] and r["valor_objetado"] == antes[gid][4]
    despues = _foto(Session)
    assert despues[gid] == (GESTOR_B, "Gestor B", *antes[gid][2:])
    assert sum(1 for k in antes if antes[k] != despues[k]) == 1
    (fila,) = _anotado(Session)
    assert (fila.registro_id, fila.campo) == (gid, "auditor_email")
    assert (fila.valor_anterior, fila.valor_nuevo) == (ADMIN_2, GESTOR_B)


def test_pasar_mueve_solo_las_que_no_estan_en_gestores(Session):
    grupos = _armar(Session)
    antes = _foto(Session)
    s = Session()
    try:
        r = correccion.pasar_a_un_gestor(s, GESTOR_B, quien=QUIEN)
        otra_vez = correccion.pasar_a_un_gestor(s, GESTOR_B, quien=QUIEN)
        d = correccion.diagnostico(s)
    finally:
        s.close()
    fuera = grupos[ADMIN_2] + grupos[SIN_CUENTA]
    assert r["pasadas"] == 3 and r["quedan_por_pasar"] == 0 and otra_vez["pasadas"] == 0
    assert r["valor_objetado"] == sum(antes[g][4] for g in fuera)
    despues = _foto(Session)
    for gid in fuera:
        assert despues[gid] == (GESTOR_B, "Gestor B", *antes[gid][2:])
    assert {k: v for k, v in despues.items() if k not in fuera} == {
        k: v for k, v in antes.items() if k not in fuera
    }
    # Ya no queda ninguna fuera de los gestores. Y la del botón que se pasó deja
    # de contarse como «sigue como la dejó»: ahora la movió una persona.
    assert d["no_estan_en_gestores"] == 0 and d["por_rol"] == {"AUDITOR": 6}
    assert d["las_movio_alguien_despues"] == 4


def test_si_falla_a_la_mitad_no_queda_nada_a_medias(Session, monkeypatch):
    _armar(Session)
    antes = _foto(Session)
    llamadas = {"n": 0}
    de_verdad = correccion._anotar

    def _se_cae(*a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 3:
            raise RuntimeError("se cayó la base")
        return de_verdad(*a, **k)

    monkeypatch.setattr(correccion, "_anotar", _se_cae)
    s = Session()
    try:
        with pytest.raises(RuntimeError):
            correccion.corregir_nombres(s, quien=QUIEN)
    finally:
        s.close()
    assert _foto(Session) == antes and not _anotado(Session)


# ── El comando del PC ─────────────────────────────────────────────────────


@pytest.fixture
def comando(Session, monkeypatch, capsys):
    import app.database as _database
    from tools import corregir_clic_auto_balancear as herramienta

    monkeypatch.setattr(_database, "SessionLocal", Session)

    def correr(*args):
        codigo = herramienta.main(list(args))
        return codigo, capsys.readouterr().out

    return correr


def test_el_comando_sin_opciones_solo_lee_y_no_muestra_a_nadie(Session, comando):
    _armar(Session)
    antes = _foto(Session)
    codigo, salida = comando()
    assert codigo == 0 and "Solo se leyó" in salida
    assert "Glosas que movió el botón ................ 10" in salida
    assert "No están en gestores ..................... 3" in salida
    assert "@" not in salida and "Gestor" not in salida and "Administración" not in salida
    assert _foto(Session) == antes


@pytest.mark.parametrize(
    "args, dice",
    [
        (("--piloto",), "Falta decir qué corregir"),
        (("--arreglar",), "Falta decir qué corregir"),
        (("--nombres", "--piloto", "--arreglar"), "Escoja una"),
        (("--nombres", "--pasar-a", GESTOR_B, "--arreglar"), "Una cosa a la vez"),
    ],
)
def test_el_comando_mal_pedido_no_cambia_nada(Session, comando, args, dice):
    _armar(Session)
    antes = _foto(Session)
    codigo, salida = comando(*args)
    assert codigo == 2 and dice in salida and "No se cambió nada" in salida
    assert _foto(Session) == antes


def test_el_comando_sin_piloto_ni_arreglar_solo_lee(Session, comando):
    _armar(Session)
    antes = _foto(Session)
    codigo, salida = comando("--nombres")
    assert codigo == 0 and "Agregue --piloto" in salida
    assert _foto(Session) == antes


def test_el_comando_piloto_y_despues_arreglar(Session, comando):
    grupos = _armar(Session)
    codigo, salida = comando("--nombres", "--piloto")
    assert codigo == 0 and "Nombres corregidos: 1" in salida
    assert f"Glosa del piloto: GL-{grupos[GESTOR_A][0]}" in salida
    assert "Faltan por corregir: 6" in salida
    codigo, salida = comando("--nombres", "--arreglar")
    assert codigo == 0 and "Nombres corregidos: 6" in salida
    assert "Sin tocar, porque su correo no tiene cuenta con nombre: 2" in salida
    assert "@" not in salida


def test_el_comando_dice_por_que_no_pasa_a_quien_no_es_gestor(Session, comando):
    _armar(Session)
    antes = _foto(Session)
    codigo, salida = comando("--pasar-a", ADMIN, "--arreglar")
    assert codigo == 1 and "no es de un gestor" in salida
    assert _foto(Session) == antes


def test_el_comando_pasa_las_que_no_estan_en_gestores(Session, comando):
    _armar(Session)
    codigo, salida = comando("--pasar-a", GESTOR_B, "--arreglar")
    assert codigo == 0 and "Glosas pasadas a ese gestor: 3 ($ 21.000)" in salida
    assert "No están en gestores ..................... 0" in salida.split("Así quedó:")[1]
    assert GESTOR_B not in salida
