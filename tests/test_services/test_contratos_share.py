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
        # Revisión en contra del 26-10: lo que decía «contrato» y no lo es.
        ("OT3-0525-2017-MINUTA-ESE HOSPITAL UNIVERSITARIO DE SANTANDER ESE.pdf", "otrosi"),
        ("MODIFICACIÓN CONTRATO POLICÍA NACIONAL (2)-1.pdf", "otrosi"),
        ("NOTIFICACION TERMINACION CONTRATO CD255.pdf", "otro"),
        ("ENVIO CONTRATOS 2023.pdf", "otro"),
        (
            "EPS COMPENSAR Acuerdo Tarifario E.S.E. HOSPITAL UNIVERSITARIO DE SANTANDER.pdf",
            "anexo_tarifario",
        ),
        ("MINUTA ACUERDO DE VOLUNTADES.pdf", "contrato"),
    ],
)
def test_cada_archivo_se_clasifica_por_su_nombre(nombre, tipo):
    assert cs.tipo_de_documento(nombre) == tipo


def test_en_la_carpeta_de_un_otrosi_la_minuta_es_el_otrosi_y_el_excel_su_anexo():
    sub = "2025\\OTRO SI 12-12-2025"
    assert cs.tipo_de_documento("MINUTA FIRMADA.pdf", sub) == "otrosi"
    assert cs.tipo_de_documento("OT3-0525-2017-ANEXO 1-HUS ESE.xlsb", sub) == "tarifario"
    assert cs.tipo_de_documento("CONTRATO HUS.pdf", "2024\\CONTRATO ONCOLOGIA") == "contrato"


def test_la_carpeta_dice_el_pagador_como_la_malla():
    assert cs.pagador_de_la_carpeta("COMPAÑÍA DE SEGUROS DE VIDA AURORA S.A") == "AURORA"
    # Yesid, 26-10: «DISPENSARIO MEDICO BUCARAMANGA porque tambien hay
    # dispensario naval y aero».
    assert (
        cs.pagador_de_la_carpeta("DISPENSARIO MEDICO DE BUCARAMANGA")
        == "DISPENSARIO MEDICO BUCARAMANGA"
    )
    assert cs.pagador_de_la_carpeta("BASER 5-SANIDAD MILITAR") == "DISPENSARIO MEDICO BUCARAMANGA"
    assert cs.pagador_de_la_carpeta("AURORA-INPEC") == "AURORA"
    # La malla lo sigue llamando «DISPENSARIO MEDICO»: los números se buscan igual.
    assert "440DIGSADMBUG2025" in sum(cs.numeros_de_la_malla("DISPENSARIO MEDICO BUCARAMANGA"), [])
    assert cs.pagador_de_la_carpeta("COOSALUD") == "COOSALUD"
    assert (
        cs.pagador_de_la_carpeta("POLICIA NACIONAL", "2026\\ONCOLOGIA N° 068-5-200006-26")
        == "POLICIA NACIONAL ONCOLOGIA"
    )
    # El tarifario de oncología guardado con los de la Policía general.
    assert (
        cs.pagador_de_la_carpeta(
            "POLICIA NACIONAL",
            "2025\\CONTRATO\\20 NOVIEMBRE",
            "TARIFARIO NUEVAS TARIFAS 2025 -ONCOLOGIA.xlsx",
        )
        == "POLICIA NACIONAL ONCOLOGIA"
    )


def test_el_fideicomiso_viejo_es_de_ppl():
    """P-115 (27-10): el PDF de esa carpeta es el otrosí 13 al IPS-001B-2022 de PPL."""
    assert cs.pagador_de_la_carpeta("FIDEICOMISO") == "PPL"


def test_cada_policia_busca_solo_los_numeros_de_su_contrato():
    """La malla empareja por palabras: «POLICIA NACIONAL» traía también el
    número del contrato de oncología, y una minuta de oncología guardada con
    los de la general se proponía como el contrato de la general."""
    general = sum(cs.numeros_de_la_malla("POLICIA NACIONAL"), [])
    oncologia = sum(cs.numeros_de_la_malla("POLICIA NACIONAL ONCOLOGIA"), [])
    assert general and oncologia
    assert not set(general) & set(oncologia)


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


def test_un_numero_de_la_malla_que_ya_no_rige_no_tapa_un_contrato_mas_nuevo():
    """La malla del motor es del 28-07: si el contrato que conoce ya venció y
    en el share hay uno más nuevo, se proponen los dos, y la propuesta dice
    que el de la malla ya no rige. Más nuevo por año y fecha: la Policía
    renueva dentro del mismo año (en 2025 firmó tres), y en el share el
    vencido y el nuevo de oncología están los dos en «2026»."""
    onco = "POLICIA NACIONAL\\2026\\ONCOLOGIA NUEVO CONTRATO N-068-5-200171-26\\"
    viejo = "POLICIA NACIONAL\\2026\\ONCOLOGIA N° 068-5-200006-26\\6. MINUTA 068-5-200006-26.pdf"
    docs = [
        cs.Documento("POLICIA NACIONAL ONCOLOGIA", viejo,
                     "6. MINUTA 068-5-200006-26.pdf", ".pdf", "contrato", 2026, 1, "2026-03-01"),
        cs.Documento("POLICIA NACIONAL ONCOLOGIA", onco + "CONTRATO 068-5-200171-26 FIRMADO.pdf",
                     "CONTRATO 068-5-200171-26 FIRMADO.pdf", ".pdf", "contrato", 2026, 1, "2026-10-20"),
    ]  # fmt: skip
    p = cs.proponer(docs, ([], ["068520000626"]))
    assert sorted(p["contratos"]) == sorted([onco + "CONTRATO 068-5-200171-26 FIRMADO.pdf", viejo])
    assert p["origen"] == "malla_no_vigente"
    assert cs.proponer(docs[:1], (["068520000626"], []))["origen"] == "malla_vigente"
    # Con números en la malla que ningún archivo trae, y sin ningún número.
    assert cs.proponer(docs, ([], ["999999999"]))["origen"] == "mas_reciente"
    assert cs.proponer(docs, ([], []))["origen"] == "sin_numero_en_la_malla"
    assert cs.proponer([], ([], []))["origen"] is None


def test_un_numero_es_vigente_si_cualquiera_de_sus_contratos_rige_hoy(monkeypatch):
    """PPL: el IPS-001B-2022 venció, pero su otrosí 26 lo prorrogó y rige."""
    from datetime import date, timedelta
    from types import SimpleNamespace

    from app.services import malla_contractual as malla

    hoy = date.today()
    contratos = [
        SimpleNamespace(pagador="PPL", numero="IPS-001B-2022",
                        desde=hoy - timedelta(days=900), hasta=hoy - timedelta(days=30)),
        SimpleNamespace(pagador="PPL", numero="IPS-001B-2022 Otrosí N° 26",
                        desde=hoy - timedelta(days=29), hasta=hoy + timedelta(days=60)),
    ]  # fmt: skip
    monkeypatch.setattr(malla, "contratos_de", lambda pagador: contratos)
    assert cs.numeros_de_la_malla("PPL") == (["IPS001B2022"], [])
    contratos.reverse()
    assert cs.numeros_de_la_malla("PPL") == (["IPS001B2022"], [])


def test_solo_se_propone_como_contrato_un_pdf_un_word_o_un_tiff():
    docs = [
        cs.Documento("ASMET SALUD", "ASMET SALUD\\SAN-099-S18 CONTRATO NUEVO ASMETSALUD 2021.txt",
                     "SAN-099-S18 CONTRATO NUEVO ASMETSALUD 2021.txt", ".txt", "contrato", 2021, 1, "2021-01-01"),
        cs.Documento("ASMET SALUD", "ASMET SALUD\\CONTRATO 2020\\CONTRATO ASMED SALUD.PDF",
                     "CONTRATO ASMED SALUD.PDF", ".pdf", "contrato", 2020, 1, "2020-01-01"),
    ]  # fmt: skip
    assert cs.proponer(docs)["contratos"] == [
        "ASMET SALUD\\CONTRATO 2020\\CONTRATO ASMED SALUD.PDF"
    ]


def test_la_vigencia_anterior_va_a_la_eps_aunque_este_dentro_de_otra_carpeta(tmp_path):
    """La mitad de la vigencia anterior está dentro de «CONTRATOS ESE HUS - EPS-
    EPSS Y SS», y varias carpetas llevan el año: «COOSALUD 2014»."""
    agrupa = "CONTRATOS VIGENCIA ANTERIOR/CONTRATOS ESE HUS - EPS- EPSS Y SS"
    raiz = _arbol(
        tmp_path,
        {
            agrupa + "/COOSALUD 2014/Contrato SSA 2014.pdf": 2015,
            agrupa + "/COMPARTA 2013-2014/CONTRATO COMPARTA.pdf": 2015,
            "CONTRATOS VIGENCIA ANTERIOR/UAES ARAUCA_2014/CONTRATO.pdf": 2015,
            "COOSALUD/2024/CONTRATO- 68001C00060340-24 -CONTRIBUTIVO.pdf": 2024,
        },
    )
    r = cs.recorrer(str(raiz))
    assert sorted(p["pagador"] for p in r["pagadores"]) == ["COMPARTA", "COOSALUD", "UAES ARAUCA"]
    assert cs.pagador_de_la_carpeta("SSSANTANDER") == "SECRETARIA DE SANTANDER"
    assert cs.pagador_de_la_carpeta("POLINAL") == "POLICIA NACIONAL"
    (viejo,) = [d for d in _de(r, "COOSALUD")["documentos"] if d["vigencia_anterior"]]
    assert viejo["anio"] == 2014
    assert viejo["ruta_relativa"] == (
        "CONTRATOS VIGENCIA ANTERIOR\\CONTRATOS ESE HUS - EPS- EPSS Y SS\\COOSALUD 2014\\Contrato SSA 2014.pdf"
    )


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

    from app.api.deps import get_usuario_actual
    from app.main import app
    from app.models.db import UsuarioRecord

    raiz = _arbol(tmp_path, {"FOMAG/CONTRATO FOMAG.pdf": 2025})
    monkeypatch.setenv("CONTRATOS_SHARE_ROOT", str(raiz))
    cs.olvidar_lo_leido()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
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


def test_el_de_solo_consulta_la_lee_pero_no_manda_a_recorrer_el_servidor(tmp_path, monkeypatch):
    """11-11-2026 (prueba y error de «Contratos y tarifas»). Al usuario de solo
    consulta la pantalla le abría con un aviso rojo («Se requiere rol AUDITOR o
    superior»). Leer la tarjeta es solo leer; lo que no puede es mandar a
    recorrer otra vez el servidor de archivos."""
    from fastapi.testclient import TestClient

    from app.api.deps import get_usuario_actual
    from app.main import app
    from app.models.db import UsuarioRecord

    raiz = _arbol(tmp_path, {"FOMAG/CONTRATO FOMAG.pdf": 2025})
    monkeypatch.setenv("CONTRATOS_SHARE_ROOT", str(raiz))
    cs.olvidar_lo_leido()
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=9, email="consulta@hus.gov.co", rol="VIEWER", activo=1
    )
    try:
        cliente = TestClient(app)
        r = cliente.get("/contratos/share")
        assert r.status_code == 200, r.text
        assert _de(r.json(), "FOMAG")["total"] == 1
        _arbol(tmp_path, {"FOMAG/TARIFAS FOMAG.xlsx": 2026})
        # Aunque lo pida, para él no se vuelve a leer: sigue viendo lo guardado.
        assert _de(cliente.get("/contratos/share?volver_a_leer=true").json(), "FOMAG")["total"] == 1
    finally:
        app.dependency_overrides.clear()
        cs.olvidar_lo_leido()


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
    cs.olvidar_lo_leido()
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


# ─── Revisión en contra del 26-10: el share lento no puede congelar el motor ──


@pytest.fixture
def share_lento(monkeypatch):
    """Un share que no contesta hasta que la prueba lo suelta, y cuenta cuántas
    veces lo recorrieron."""
    import threading

    cs.olvidar_lo_leido()
    suelta = threading.Event()
    vueltas = []

    def recorrer(raiz_share=None):
        vueltas.append(raiz_share)
        suelta.wait(10)
        return {"accesible": True, "carpeta": "x", "pagadores": []}

    monkeypatch.setattr(cs, "recorrer", recorrer)
    yield suelta, vueltas
    suelta.set()
    cs.olvidar_lo_leido()


def test_varias_lecturas_a_la_vez_recorren_el_share_una_sola_vez_y_nadie_espera_de_mas(
    share_lento,
):
    """Antes cada «Volver a leer el share» encolaba otro recorrido completo
    detrás del candado, y cada petición en espera tenía tomada una conexión."""
    import concurrent.futures
    import time

    suelta, vueltas = share_lento
    inicio = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(6) as hilos:
        respuestas = list(
            hilos.map(lambda _: cs.recorrer_con_memoria(forzar=True, espera_s=0.3), range(6))
        )
    assert time.monotonic() - inicio < 3
    assert len(vueltas) == 1
    assert all(r["leyendo"] and r["accesible"] is False for r in respuestas)
    assert "leyendo" in respuestas[0]["aviso"]
    suelta.set()
    for _ in range(50):
        r = cs.recorrer_con_memoria(espera_s=0.2)
        if not r.get("leyendo"):
            break
    assert r["accesible"] is True and not r.get("leyendo")
    assert len(vueltas) == 1


def test_mientras_se_vuelve_a_leer_se_muestra_lo_ultimo_leido(share_lento):
    suelta, vueltas = share_lento
    suelta.set()
    primera = cs.recorrer_con_memoria()
    suelta.clear()
    forzada = cs.recorrer_con_memoria(forzar=True, espera_s=0.2)
    assert forzada["leyendo"] and forzada["accesible"] is True
    assert forzada["leido_en"] == primera["leido_en"]
    # Quien solo abre la pantalla (o la pantalla que vuelve a preguntar) no
    # espera a la lectura forzada, pero sabe que hay una en curso: así sigue
    # preguntando hasta ver lo nuevo, en vez de quedarse con lo viejo.
    import time

    inicio = time.monotonic()
    sondeo = cs.recorrer_con_memoria(espera_s=5)
    assert time.monotonic() - inicio < 1
    assert sondeo["leyendo"] and sondeo["leido_en"] == primera["leido_en"]
    suelta.set()
    for _ in range(100):  # como la pantalla: vuelve a preguntar hasta que termine
        if not cs.recorrer_con_memoria(espera_s=0.1).get("leyendo"):
            break
        time.sleep(0.05)
    assert not cs.recorrer_con_memoria().get("leyendo")
    assert len(vueltas) == 2


def test_con_el_share_lento_la_ruta_no_tiene_tomada_una_conexion(share_lento, tmp_path):
    """El congelón de las 9:46: 15 peticiones con una conexión tomada cada una
    agotan las 5+10 del motor."""
    import threading
    import time

    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    from app.api.routers.contratos import contratos_del_share
    from app.database import Base
    from app.models.db import UsuarioRecord

    suelta, vueltas = share_lento
    eng = create_engine(f"sqlite:///{tmp_path / 'motor.db'}")
    Base.metadata.create_all(eng)
    db = sessionmaker(bind=eng)()
    db.execute(text("select 1"))  # lo que hace la autenticación con la misma sesión
    assert eng.pool.checkedout() == 1
    hilo = threading.Thread(
        target=contratos_del_share,
        kwargs={"volver_a_leer": True, "db": db, "current_user": UsuarioRecord(rol="AUDITOR")},
    )
    hilo.start()
    for _ in range(500):  # con tope: si la ruta falla antes, la prueba no se cuelga
        if vueltas:
            break
        time.sleep(0.01)
    assert vueltas, "la ruta no llegó a leer el share"
    assert eng.pool.checkedout() == 0
    suelta.set()
    hilo.join(10)
    db.close()
    eng.dispose()


def test_sin_permiso_sobre_la_carpeta_lo_dice_en_vez_de_dar_error(tmp_path, monkeypatch):
    raiz = _arbol(tmp_path, {"FOMAG/CONTRATO FOMAG.pdf": 2025})
    real = os.scandir

    def scandir(ruta):
        if str(ruta).endswith(cs.CARPETA_CONTRATOS):
            raise PermissionError(13, "Acceso denegado")
        return real(ruta)

    monkeypatch.setattr(cs.os, "scandir", scandir)
    r = cs.recorrer(str(raiz))
    assert r["accesible"] is False and r["pagadores"] == []
    assert "Prime" in r["aviso"] and "permiso" in r["aviso"]


def test_lo_que_no_se_pudo_leer_se_cuenta_y_se_avisa(tmp_path, monkeypatch):
    raiz = _arbol(
        tmp_path,
        {
            "FOMAG/CONTRATO FOMAG.pdf": 2025,
            "COOSALUD/2025/TARIFAS ESE HUS 2025- COOSALUD.xlsx": 2025,
        },
    )
    real = os.scandir

    def scandir(ruta):
        if str(ruta).endswith("COOSALUD"):
            raise OSError(64, "El nombre de red ya no está disponible")
        return real(ruta)

    monkeypatch.setattr(cs.os, "scandir", scandir)
    r = cs.recorrer(str(raiz))
    assert r["accesible"] is True
    assert [p["pagador"] for p in r["pagadores"]] == ["FOMAG"]
    assert r["no_leidos"] == 1 and r["carpetas_no_leidas"] == ["COOSALUD"]
    assert "no se pudo leer" in r["aviso"]


@pytest.mark.parametrize(
    "ruta,es_windows,queda",
    [
        (r"\\Prime\servidor\7. CONTRATOS", True, r"\\?\UNC\Prime\servidor\7. CONTRATOS"),
        (r"Z:\COMPARTIDA\7. CONTRATOS", True, r"\\?\Z:\COMPARTIDA\7. CONTRATOS"),
        (r"\\?\UNC\Prime\servidor", True, r"\\?\UNC\Prime\servidor"),
        ("/srv/share/7. CONTRATOS", False, "/srv/share/7. CONTRATOS"),
    ],
)
def test_en_windows_las_rutas_largas_se_leen_con_el_prefijo_largo(ruta, es_windows, queda):
    """Con la raíz UNC real, 61 archivos del inventario pasan de 260
    caracteres, el límite de Windows sin LongPathsEnabled."""
    assert cs.ruta_para_leer(ruta, es_windows=es_windows) == queda


def test_confirmar_usa_la_ultima_lectura_aunque_tenga_mas_de_10_minutos(
    cliente_con_share, monkeypatch
):
    """El coordinador escoge de la lista que tiene en pantalla: confirmar no
    vuelve a recorrer el share entero dentro del POST."""
    cliente, _ = cliente_con_share
    assert cliente.get("/contratos/share").status_code == 200
    cs._memoria["cuando"] -= 3600

    def no_recorrer(*a, **k):
        raise AssertionError("confirmar no debe recorrer el share otra vez")

    monkeypatch.setattr(cs, "recorrer", no_recorrer)
    r = cliente.post(
        "/contratos/share/confirmar",
        json={
            "pagador": "FOMAG",
            "rol": "contrato",
            "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf",
        },
    )
    assert r.status_code == 201, r.text


def test_dos_confirmaciones_a_la_vez_no_dejan_dos_activas(cliente_con_share, monkeypatch):
    """El doble clic con el share lento dejaba dos filas activas y «Quitar»
    quitaba solo una."""
    from sqlalchemy.exc import IntegrityError

    from app.models.db import ContratoShareConfirmadoRecord as Conf

    cliente, db = cliente_con_share
    cuerpo = {
        "pagador": "FOMAG",
        "rol": "contrato",
        "ruta_relativa": "FOMAG\\CONTRATO FOMAG 2025.pdf",
    }
    assert cliente.post("/contratos/share/confirmar", json=cuerpo).status_code == 201
    # La base no deja dos activas del mismo documento…
    db.add(Conf(pagador="FOMAG", rol="contrato", ruta_relativa=cuerpo["ruta_relativa"],
                nombre="x", confirmado_por="otro", activo=1))  # fmt: skip
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    # …y si las dos peticiones pasan la consulta a la vez, la segunda devuelve la primera.
    real, consultas = cs._ya_confirmado, []

    def no_la_ve_la_primera_vez(*a):
        consultas.append(a)
        return None if len(consultas) == 1 else real(*a)

    monkeypatch.setattr(cs, "_ya_confirmado", no_la_ve_la_primera_vez)
    r = cliente.post("/contratos/share/confirmar", json=cuerpo)
    assert r.status_code == 201, r.text
    assert db.query(Conf).filter_by(activo=1).count() == 1
    # Quitada, se puede volver a confirmar.
    db.query(Conf).update({"activo": 0})
    db.commit()
    monkeypatch.setattr(cs, "_ya_confirmado", real)
    assert cliente.post("/contratos/share/confirmar", json=cuerpo).status_code == 201


def test_confirmar_con_el_share_leyendo_espera_una_sola_vez(share_lento, monkeypatch):
    """Tras reiniciar el motor no hay nada leído: confirmar espera la lectura
    una vez (el tope), no dos."""
    import time

    monkeypatch.setattr(cs, "ESPERA_S", 0.3)
    suelta, vueltas = share_lento
    inicio = time.monotonic()
    share = cs.leido_para_confirmar()
    assert time.monotonic() - inicio < 0.55
    assert share["leyendo"] and len(vueltas) == 1
    with pytest.raises(cs.ConfirmacionRechazada, match="leyendo el share"):
        cs.confirmar(None, "FOMAG", "contrato", "FOMAG\\X.pdf", "c@hus", share=share)
