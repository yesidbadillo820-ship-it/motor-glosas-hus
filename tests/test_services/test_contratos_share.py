"""Contratos del share: qué hay por EPS y qué se propone como vigente (MG-13).

26-10-2026. Yesid pidió anclar Contratos y Tarifas a las carpetas oficiales del
servidor de cartera. El motor recorre `7. CONTRATOS Y MINUTAS`, propone el
contrato y el tarifario vigentes de cada pagador y el coordinador los confirma.
Los nombres de archivo de estas pruebas son los del inventario real del 26-10
(1.545 archivos), que es donde la propuesta tiene que acertar.
"""

from __future__ import annotations

import os

import pytest

from app.services import contratos_share as cs


@pytest.mark.parametrize(
    "nombre,tipo",
    [
        ("CORREO NOTIFICACION DEL CONTRATO 2026.pdf", "correo"),
        ("(625) Bandeja de entrada _ Correo _ SOGo.pdf", "correo"),
        ("PROPUESTA ECONOMICA CONTRATO VIGENCIA FUTURA 440-DIGSA-DMBUG-2025 (2).XLSX", "propuesta"),
        ("CARTA DE INICIO HUS 283-25.pdf", "acta_inicio"),
        ("CARTA DE INTENCION AGOSTO 2025.pdf", "carta_intencion"),
        ("23. Otrosí No. 09_IPS-001B-2022 (1).pdf", "otrosi"),
        ("FULL PRORROGA Y ADICION_200-57-63 (1) (2).pdf", "otrosi"),
        ("TARIFAS ESE HUS 2025- COOSALUD.xlsx", "tarifario"),
        ("03. AT EMPRESA SOCIAL DEL ESTADO HOSPITAL UNIVERSITARIO DE SANTANDER.xlsx", "tarifario"),
        ("ANEXO 3.1 MEDICAMENTOS_HOSPITAL UNIVERSITARIO SANTANDER_PBS.pdf", "anexo_tarifario"),
        ("CONTRATO FIRMADO FAMISANAR 2026.pdf", "contrato"),
        ("6. MINUTA 068-5-200006-26 ONCOLOGIA (1).pdf", "contrato"),
        ("CTO SALUD MIA EPS 2018 FIRMADO.PDF", "contrato"),
        ("ACTA DE NEGOCIACION EMPRESA SOCIAL DEL ESTADO.pdf", "acta"),
        ("MALLA CONTRATACIÓN 01-06-2026.xlsx", "malla"),
        ("CTR  MUNICIPOS hus.pdf", "otro"),
        ("MEDIANA Y ALTA COMPLEJIDAD N° 068-5-200004-26.zip", "comprimido"),
    ],
)
def test_cada_archivo_se_clasifica_por_su_nombre(nombre, tipo):
    assert cs.tipo_de_documento(nombre) == tipo


def test_la_carpeta_dice_el_pagador_como_la_malla():
    assert cs.pagador_de_la_carpeta("COMPAÑÍA DE SEGUROS DE VIDA AURORA S.A") == "AURORA"
    assert cs.pagador_de_la_carpeta("DISPENSARIO MEDICO DE BUCARAMANGA") == "DISPENSARIO MEDICO"
    assert cs.pagador_de_la_carpeta("COOSALUD") == "COOSALUD"
    assert (
        cs.pagador_de_la_carpeta("POLICIA NACIONAL", "2026\\ONCOLOGIA N° 068-5-200006-26")
        == "POLICIA NACIONAL ONCOLOGIA"
    )


def _arbol(tmp_path, archivos: dict[str, int]):
    """{ruta dentro de «7. CONTRATOS Y MINUTAS»: año de modificación}."""
    base = tmp_path / cs.CARPETA_CONTRATOS
    for ruta, anio in archivos.items():
        p = base.joinpath(*ruta.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
        t = __import__("datetime").datetime(anio, 6, 1).timestamp()
        os.utime(p, (t, t))
    return tmp_path


def _de(resultado, pagador):
    return next(p for p in resultado["pagadores"] if p["pagador"] == pagador)


def test_no_entra_a_los_soportes_ni_lee_archivos_de_sistema(tmp_path):
    raiz = _arbol(
        tmp_path,
        {
            "COMPENSAR/2025/TARIFAS ESE HUS 2025- COMPENSAR.xlsx": 2025,
            "COMPENSAR/desktop.ini": 2025,
            "17. SOPORTES TRAMITE INICIAL/HISTORIA CLINICA PACIENTE.pdf": 2026,
        },
    )
    r = cs.recorrer(str(raiz))
    assert r["accesible"] is True
    assert [p["pagador"] for p in r["pagadores"]] == ["COMPENSAR"]
    assert [d["nombre"] for d in _de(r, "COMPENSAR")["documentos"]] == [
        "TARIFAS ESE HUS 2025- COMPENSAR.xlsx"
    ]


def test_el_contrato_que_solo_trae_su_numero_se_propone():
    """SALUD MIA: «CSA2025EVE3A005 HUS FIRMX2.pdf» no dice «contrato»; el de
    2018 sí, pero no es el vigente."""
    docs = [
        cs.Documento("SALUD MIA", "SALUD MIA\\CTO SALUD MIA EPS 2018 FIRMADO.PDF",
                     "CTO SALUD MIA EPS 2018 FIRMADO.PDF", ".pdf", "contrato", 2018, 1, "2026-06-04"),
        cs.Documento("SALUD MIA", "SALUD MIA\\2025\\CSA2025EVE3A005 HUS FIRMX2.pdf",
                     "CSA2025EVE3A005 HUS FIRMX2.pdf", ".pdf", "otro", 2025, 1, "2026-04-30"),
    ]  # fmt: skip
    p = cs.proponer(docs, (["CSA2025EVE3A005"], []))
    assert p["contratos"] == ["SALUD MIA\\2025\\CSA2025EVE3A005 HUS FIRMX2.pdf"]


def test_el_numero_en_la_carpeta_no_vuelve_contrato_a_cualquier_archivo():
    """En la carpeta del contrato de la Policía de 2026 está «CTR MUNICIPOS»."""
    carpeta = "POLICIA NACIONAL\\2026\\MEDIANA Y ALTA COMPLEJIDAD N° 068-5-200004-26\\"
    docs = [
        cs.Documento("POLICIA NACIONAL", carpeta + "CTR  MUNICIPOS hus.pdf",
                     "CTR  MUNICIPOS hus.pdf", ".pdf", "otro", 2026, 1, "2026-08-13"),
        cs.Documento("POLICIA NACIONAL", "POLICIA NACIONAL\\2025\\CONTRATO 068-5-200209-25.pdf",
                     "CONTRATO 068-5-200209-25.pdf", ".pdf", "contrato", 2025, 1, "2025-09-24"),
    ]  # fmt: skip
    p = cs.proponer(docs, (["068520000426"], []))
    assert p["contratos"] == ["POLICIA NACIONAL\\2025\\CONTRATO 068-5-200209-25.pdf"]


def test_los_otrosies_van_aparte_y_solo_los_del_contrato():
    docs = [
        cs.Documento("PPL", "PPL\\FIDEICOMISO 2022\\CONTRATO IPS-001B-2022.pdf",
                     "CONTRATO IPS-001B-2022.pdf", ".pdf", "contrato", 2022, 1, "2026-07-15"),
        cs.Documento("PPL", "PPL\\2026\\ENERO\\OTROSI NO. 26.pdf",
                     "OTROSI NO. 26.pdf", ".pdf", "otrosi", 2026, 1, "2026-10-07"),
        cs.Documento("PPL", "PPL\\2024\\OTRO SI\\24. Otrosí No. 10_IPS-001B-2022_.pdf",
                     "24. Otrosí No. 10_IPS-001B-2022_.pdf", ".pdf", "otrosi", 2024, 1, "2026-07-15"),
        cs.Documento("PPL", "PPL\\OTROSI 1.pdf", "OTROSI 1.pdf", ".pdf", "otrosi", 2018, 1, "2018-01-01"),
    ]  # fmt: skip
    p = cs.proponer(docs, (["IPS001B2022"], []))
    assert p["contratos"] == ["PPL\\FIDEICOMISO 2022\\CONTRATO IPS-001B-2022.pdf"]
    assert p["otrosies"] == [
        "PPL\\2024\\OTRO SI\\24. Otrosí No. 10_IPS-001B-2022_.pdf",
        "PPL\\2026\\ENERO\\OTROSI NO. 26.pdf",
    ]


def test_la_vigencia_anterior_nunca_se_propone(tmp_path):
    raiz = _arbol(
        tmp_path,
        {
            "CONTRATOS VIGENCIA ANTERIOR/COOSALUD/CONTRATO COOSALUD 2026.pdf": 2026,
            "COOSALUD/2024/CONTRATO- 68001C00060340-24 -CONTRIBUTIVO.pdf": 2024,
        },
    )
    r = cs.recorrer(str(raiz))
    coosalud = _de(r, "COOSALUD")
    assert coosalud["propuesta"]["contratos"] == [
        "COOSALUD\\2024\\CONTRATO- 68001C00060340-24 -CONTRIBUTIVO.pdf"
    ]
    anteriores = [d for d in coosalud["documentos"] if d["vigencia_anterior"]]
    assert [d["nombre"] for d in anteriores] == ["CONTRATO COOSALUD 2026.pdf"]


def test_el_tarifario_mas_reciente_por_su_carpeta(tmp_path):
    raiz = _arbol(
        tmp_path,
        {
            "COOSALUD/2024/ANEXO No. 1 TARIFARIO 2024 - COOSALUD.xlsx": 2025,
            "COOSALUD/2025/TARIFAS ESE HUS 2025- COOSALUD.xlsx": 2026,
        },
    )
    p = _de(cs.recorrer(str(raiz)), "COOSALUD")["propuesta"]
    assert p["tarifario"] == "COOSALUD\\2025\\TARIFAS ESE HUS 2025- COOSALUD.xlsx"


def test_sin_acceso_al_share_lo_dice(tmp_path):
    r = cs.recorrer(str(tmp_path / "no-esta"))
    assert r["accesible"] is False and r["pagadores"] == []
    assert "Prime" in r["aviso"]


def test_la_ruta_contesta_y_guarda_unos_minutos(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.api.deps import get_auditor_o_superior
    from app.main import app
    from app.models.db import UsuarioRecord

    raiz = _arbol(tmp_path, {"FOMAG/CONTRATO FOMAG.pdf": 2025})
    monkeypatch.setenv("CONTRATOS_SHARE_ROOT", str(raiz))
    monkeypatch.setattr(cs, "_memoria", {"cuando": 0.0, "raiz": None, "resultado": None})
    app.dependency_overrides[get_auditor_o_superior] = lambda: UsuarioRecord(
        id=1, email="a@hus.gov.co", rol="COORDINADOR", activo=1
    )
    try:
        cliente = TestClient(app)
        r = cliente.get("/contratos/share")
        assert r.status_code == 200, r.text
        assert [p["pagador"] for p in r.json()["pagadores"]] == ["FOMAG"]
        # Un archivo nuevo no aparece hasta volver a leer.
        _arbol(tmp_path, {"FOMAG/TARIFAS FOMAG.xlsx": 2026})
        assert _de(cliente.get("/contratos/share").json(), "FOMAG")["total"] == 1
        assert _de(cliente.get("/contratos/share?volver_a_leer=true").json(), "FOMAG")["total"] == 2
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def cliente_con_share(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.api import deps
    from app.database import Base, get_db
    from app.main import app
    from app.models.db import UsuarioRecord

    raiz = _arbol(
        tmp_path,
        {
            "FOMAG/CONTRATO FOMAG 2025.pdf": 2025,
            "FOMAG/03. AT EMPRESA SOCIAL DEL ESTADO.xlsx": 2026,
        },
    )
    monkeypatch.setenv("CONTRATOS_SHARE_ROOT", str(raiz))
    monkeypatch.setattr(cs, "_memoria", {"cuando": 0.0, "raiz": None, "resultado": None})
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    db = sessionmaker(bind=eng)()
    coord = UsuarioRecord(id=1, email="coord@hus.gov.co", rol="COORDINADOR", activo=1)
    app.dependency_overrides[get_db] = lambda: db
    for d in (deps.get_auditor_o_superior, deps.get_coordinador_o_admin, deps.get_usuario_actual):
        app.dependency_overrides[d] = lambda: coord
    try:
        yield TestClient(app), db
    finally:
        app.dependency_overrides.clear()
        db.close()
        eng.dispose()


def test_confirmar_y_quitar_un_documento(cliente_con_share):
    cliente, db = cliente_con_share
    r = cliente.post(
        "/contratos/share/confirmar",
        json={
            "pagador": "FOMAG",
            "rol": "contrato",
            "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf",
        },
    )
    assert r.status_code == 201, r.text
    fomag = _de(cliente.get("/contratos/share").json(), "FOMAG")
    (conf,) = fomag["confirmados"]
    assert (conf["rol"], conf["confirmado_por"]) == ("contrato", "coord@hus.gov.co")
    # Confirmar dos veces lo mismo no lo duplica.
    cliente.post(
        "/contratos/share/confirmar",
        json={
            "pagador": "FOMAG",
            "rol": "contrato",
            "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf",
        },
    )
    assert len(_de(cliente.get("/contratos/share").json(), "FOMAG")["confirmados"]) == 1
    # Queda en la auditoría quién lo confirmó.
    from app.models.db import AuditLogRecord

    assert db.query(AuditLogRecord).filter_by(accion="CONFIRMAR_DOCUMENTO_SHARE").count() == 1

    assert cliente.delete(f"/contratos/share/confirmados/{conf['id']}").status_code == 200
    assert _de(cliente.get("/contratos/share").json(), "FOMAG")["confirmados"] == []
    assert cliente.delete(f"/contratos/share/confirmados/{conf['id']}").status_code == 404


@pytest.mark.parametrize(
    "cuerpo,dice",
    [
        (
            {
                "pagador": "FOMAG",
                "rol": "tarifario",
                "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf",
            },
            "tiene que ser un Excel",
        ),
        (
            {"pagador": "FOMAG", "rol": "contrato", "ruta_relativa": "C:\\Windows\\win.ini"},
            "no está en la carpeta de FOMAG",
        ),
        (
            {
                "pagador": "COOSALUD",
                "rol": "contrato",
                "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf",
            },
            "no está en la carpeta de COOSALUD",
        ),
        (
            {"pagador": "FOMAG", "rol": "jefe", "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf"},
            "no es un papel válido",
        ),
    ],
)
def test_lo_que_no_se_puede_confirmar_se_dice(cliente_con_share, cuerpo, dice):
    cliente, _ = cliente_con_share
    r = cliente.post("/contratos/share/confirmar", json=cuerpo)
    assert r.status_code == 400
    assert dice in r.json()["detail"]
