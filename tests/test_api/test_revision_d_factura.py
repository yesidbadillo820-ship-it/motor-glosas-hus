"""La factura que el motor saca del texto (cuarta revisión en contra, 20-10-2026, p75).

Con el campo «N° Factura» vacío, el rescate (MP-07) tomaba cualquier número de
5 a 9 cifras, o cualquier HUS del texto, y solo le preguntaba al índice si tenía
archivos. El índice responde por el número, no por lo que el texto dice que es:
el CUPS 514201 caía en la llave de la HUS0000514201, y en una FA2702 la entidad
nombra la OTRA factura, donde dice que ya se cobró. Desde fe241805 esa factura
llegaba también al servicio y salía en el encabezado del escrito, en la relación
de soportes y en la fecha del servicio (con la que se escogen contrato y tarifa).

Ahora cuenta la factura de LA FILA (segura) y, solo si la fila no trae ninguna,
un número sin HUS rotulado como factura; ese deja el escrito NO LISTO hasta que
el auditor lo escriba en el campo. Nunca un CUPS ni una cifra en pesos.

El índice es un `SoportesIndexer` de verdad, recorrido sobre una carpeta
temporal. Los textos son inventados, sin pacientes reales.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

import app.services.soportes_autodiscovery_service as sas
from app.api.routers.analizar import (
    _factura_que_reconoce_el_servidor,
    es_la_factura_de_la_fila,
)

LA_DE_LA_FILA = "547913"
LA_OTRA = "514201"  # otro paciente, y a la vez un número con forma de CUPS
FECHA_DE_LA_FILA = date(2026, 2, 10)
FECHA_DE_LA_OTRA = date(2025, 11, 3)

# El CUPS del renglón tiene el mismo número que la factura de otro paciente.
AU0601 = (
    "AU0601 - PROCEDIMIENTO PROGRAMADO REALIZADO SIN AUTORIZACION: LA AUTORIZACION "
    f"EMITIDA CORRESPONDE A OTRO CUPS - CUPS {LA_OTRA} - COLECISTECTOMIA POR LAPAROSCOPIA "
    "- Valor objetado: $ 1.840.000"
)
# Doble facturación: la entidad nombra la OTRA factura, donde dice que ya se cobró.
FA2702 = (
    f"FA2702 - COBRO DOBLE: EL SERVICIO YA FUE FACTURADO EN LA FACTURA HUS0000{LA_OTRA} "
    "- CUPS 890701 - CONSULTA DE URGENCIAS - Valor objetado: $ 45.000"
)
MOTIVO = "La factura salió del texto de la glosa: confírmela en el campo «N° Factura»"
MARCA = "LA FACTURA DEL ESCRITO SALIÓ DEL TEXTO DE LA GLOSA"


def _servidor(monkeypatch, tmp_path: Path, facturas) -> sas.SoportesIndexer:
    """El servidor de radicación con HEV, FEV y RIPS de cada factura."""
    raiz = tmp_path / "radicacion_2026" / "NUEVA EPS" / "2026" / "03"
    raiz.mkdir(parents=True)
    rips_base = json.loads(Path("tests/fixtures/rips/Rips_HUS558039.json").read_text())
    for fac in facturas:
        carpeta = raiz / f"ENV_{fac}"
        carpeta.mkdir()
        for pref in ("HEV", "FEV"):
            nombre = f"{pref}_900006037_HUS{fac}.pdf"
            (carpeta / nombre).write_bytes(b"%PDF-1.4\n" + nombre.encode() + b"|" + b"x" * 200)
        rips = json.loads(json.dumps(rips_base))
        rips["numFactura"] = f"HUS{fac}"
        fecha = FECHA_DE_LA_OTRA if fac == LA_OTRA else FECHA_DE_LA_FILA
        rips["usuarios"][0]["servicios"]["consultas"][0]["fechaInicioAtencion"] = (
            f"{fecha.isoformat()} 08:00"
        )
        (carpeta / f"HUS{fac}.json").write_text(json.dumps(rips))
    indice = sas.SoportesIndexer(raiz=str(tmp_path / "radicacion_2026"))
    indice.rebuild()
    monkeypatch.setattr(sas, "get_indexer", lambda: indice)
    return indice


# ── 1. Qué número del texto cuenta como la factura ────────────────────────


class TestQueNumeroEsLaFactura:
    @pytest.mark.parametrize(
        "texto",
        [
            AU0601,
            # El que encuentra el lector de CUPS de la ruta, sin el rótulo.
            f"AU0601 - SIN AUTORIZACION - {LA_OTRA} - COLECISTECTOMIA - VALOR $ 1.840.000",
            # Una cifra en pesos.
            f"SO3401 FALTA ORDEN MEDICA. VALOR GLOSADO {LA_OTRA}",
        ],
        ids=["cups_rotulado", "cups_del_lector", "valor"],
    )
    def test_un_cups_o_una_cifra_del_texto_no_es_la_factura(self, monkeypatch, tmp_path, texto):
        """Antes: «514201», con los soportes, el RIPS y la fecha de otro paciente."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        assert _factura_que_reconoce_el_servidor(texto, "t") == ""

    @pytest.mark.parametrize(
        "texto",
        [
            FA2702,
            f"FA2702\tSERVICIO YA COBRADO EN LA FACTURA HUS0000{LA_OTRA}\t 45.000,00 \tSE GLOSA",
        ],
        ids=["renglon", "celdas"],
    )
    def test_la_factura_que_nombra_la_observacion_de_una_fa2702_no_se_toma(
        self, monkeypatch, tmp_path, texto
    ):
        """Antes: «HUS0000514201», la factura donde la entidad dice que ya se cobró."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        assert _factura_que_reconoce_el_servidor(texto, "t") == ""

    @pytest.mark.parametrize(
        "rotulo",
        ["N° FACTURA", "FACTURA", "FACTURA No.", "FACT.", "FV", "FV-", "No. de factura:"],
    )
    def test_la_factura_rotulada_si_se_toma(self, monkeypatch, tmp_path, rotulo):
        """Con el CUPS del renglón que también responde en el índice: antes
        respondían dos y no se escogía ninguna; ahora el CUPS no cuenta."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        texto = f"{AU0601} - OBSERVACION DE LA {rotulo} {LA_DE_LA_FILA}"
        assert _factura_que_reconoce_el_servidor(texto, "t") == LA_DE_LA_FILA
        assert not es_la_factura_de_la_fila(texto, LA_DE_LA_FILA)

    def test_la_rotulada_que_el_texto_da_como_cups_no_cuenta(self, monkeypatch, tmp_path):
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        texto = f"FA2702 - FACTURA {LA_OTRA} - CUPS {LA_OTRA} - CONSULTA - Valor objetado: $ 45.000"
        assert _factura_que_reconoce_el_servidor(texto, "t") == ""

    def test_la_primera_celda_de_la_fila_si(self, monkeypatch, tmp_path):
        """Antes respondían dos (la de la fila y el CUPS) y no se escogía ninguna."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        texto = f"{LA_DE_LA_FILA}\t{AU0601}"
        assert _factura_que_reconoce_el_servidor(texto, "t") == LA_DE_LA_FILA
        assert es_la_factura_de_la_fila(texto, LA_DE_LA_FILA)

    def test_si_la_de_la_fila_no_esta_en_el_servidor_no_se_va_a_otra(self, monkeypatch, tmp_path):
        """La fila nombra su factura y el servidor no la tiene (radicada en otra
        carpeta): antes respondía solo el CUPS y el escrito salía con la 514201."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        assert _factura_que_reconoce_el_servidor(f"{LA_DE_LA_FILA}\t{AU0601}", "t") == ""

    @pytest.mark.parametrize(
        "texto",
        [
            f"HUS0000{LA_DE_LA_FILA}\t{AU0601}",
            f"FACTURA HUS{LA_DE_LA_FILA} - {AU0601}",
            f"N° FACTURA: {LA_DE_LA_FILA} - {AU0601}",
        ],
        ids=["hus_primera_celda", "hus_rotulada_al_arrancar", "numero_rotulado_al_arrancar"],
    )
    def test_la_factura_con_que_arranca_la_fila_es_segura(self, monkeypatch, tmp_path, texto):
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        rescatada = _factura_que_reconoce_el_servidor(texto, "t")
        assert re.sub(r"\D", "", rescatada).lstrip("0") == LA_DE_LA_FILA
        assert es_la_factura_de_la_fila(texto, rescatada)

    def test_el_aviso_de_la_otra_fila_lee_la_misma_regla(self):
        """«FACTURA HUS… - …» al arrancar es la de la fila también para el aviso
        GL-4964: con otra en el campo, avisa."""
        from app.services.glosa_service import factura_de_otra_fila

        texto = f"FACTURA HUS0000{LA_DE_LA_FILA} - SO0801 FALTA EL RESULTADO"
        assert factura_de_otra_fila(texto, "HUS0000528024") == f"HUS0000{LA_DE_LA_FILA}"
        assert factura_de_otra_fila(texto, f"HUS{LA_DE_LA_FILA}") == ""
        assert factura_de_otra_fila(FA2702, "HUS0000528024") == ""


# ── 2. El escrito no lleva una factura insegura ───────────────────────────


def _analizar(client, monkeypatch, texto: str, numero_factura: str = "") -> tuple[dict, list]:
    """POST /analizar con el GlosaService de verdad y la IA de mentiras.

    Devuelve la respuesta y las (factura, fecha) con que el motor buscó la
    fecha del servicio.
    """
    from app.api.deps import get_usuario_actual
    from app.api.routers import analizar as ruta
    from app.main import app
    from app.models.db import UsuarioRecord
    import app.services.dictamen_directo as dd
    import app.services.few_shot_gold as fsg
    import app.services.glosa_service as gs

    monkeypatch.setenv("GLOSA_AUDITOR_FORENSE_PREPASS", "0")
    for v in ("QUALITY_GATE_ENABLED", "TOOL_USE_HABILITADO", "MULTI_AGENT_HABILITADO"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    async def _nativo(self, contenido):
        nombre = contenido[9:].split(b"|", 1)[0].decode()
        return f"{nombre}: EVOLUCION DEL PACIENTE DEL EXPEDIENTE. " * 30

    async def _ocr(self, contenido, **k):
        return await _nativo(self, contenido), "nativo"

    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer", _nativo)
    monkeypatch.setattr("app.services.pdf_service.PdfService.extraer_con_ocr", _ocr)
    monkeypatch.setattr(dd, "puede_emitir_directo", lambda *a, **k: False)
    monkeypatch.setattr(fsg, "obtener_ejemplos_gold", lambda *a, **k: [])
    monkeypatch.setattr(gs, "obtener_plantilla_por_codigo", lambda codigo: None)

    async def fake_ia(self, system, user, eps="", codigo="", **k):
        if k.get("llamada_corta"):
            return ("PUEDE_RADICAR: SI\nCALIDAD: 80\nRESUMEN: x\nHALLAZGOS:\n", "stub")
        return (
            "<paciente>N/A</paciente><argumento>ESE HUS NO ACEPTA LA GLOSA. EL SERVICIO SE "
            "PRESTO CONFORME A LO PACTADO ENTRE LAS PARTES, POR LO QUE LA OBJECION CARECE DE "
            "FUNDAMENTO TECNICO Y ADMINISTRATIVO. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y "
            "EL PAGO DEL VALOR OBJETADO.</argumento>",
            "stub",
        )

    monkeypatch.setattr(gs.GlosaService, "_llamar_ia", fake_ia)
    fechas: list = []
    _original = gs._fecha_del_servicio

    def _con_registro(data):
        r = _original(data)
        fechas.append((getattr(data, "numero_factura", None), r[0]))
        return r

    monkeypatch.setattr(gs, "_fecha_del_servicio", _con_registro)
    servicio = gs.GlosaService(groq_api_key=None)
    app.dependency_overrides[get_usuario_actual] = lambda: UsuarioRecord(
        id=1, email="auditor@hus.gov.co", nombre="Auditor", rol="AUDITOR", activo=1
    )
    app.dependency_overrides[ruta.get_glosa_service] = lambda: servicio
    try:
        r = client.post(
            "/analizar",
            data={
                "eps": "NUEVA EPS",
                "etapa": "INICIAL",
                "valor_aceptado": "0",
                "tabla_excel": texto,
                "numero_factura": numero_factura,
            },
        )
    finally:
        app.dependency_overrides.pop(get_usuario_actual, None)
        app.dependency_overrides.pop(ruta.get_glosa_service, None)
    assert r.status_code == 200, r.text
    return r.json(), fechas


def _encabezado(dictamen: str) -> str:
    plano = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", dictamen or ""))
    m = re.search(r"N° Factura:\s*(\S+)", plano)
    return m.group(1) if m else ""


class TestElEscritoNoLlevaUnaFacturaInsegura:
    @pytest.mark.parametrize("texto", [AU0601, FA2702], ids=["cups", "fa2702"])
    def test_ni_el_cups_ni_la_otra_factura_salen_en_el_papel(
        self, client, monkeypatch, tmp_path, texto
    ):
        """Antes: «N° Factura: 514201», la relación con el HEV de otro paciente
        y la fecha del servicio de su RIPS."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        resp, fechas = _analizar(client, monkeypatch, texto)
        assert LA_OTRA not in _encabezado(resp["dictamen"])
        assert f"HUS{LA_OTRA}.pdf" not in resp["dictamen"]
        assert all(f != FECHA_DE_LA_OTRA for _, f in fechas), fechas
        assert LA_OTRA not in str(resp.get("factura") or "")

    def test_la_rotulada_deja_el_escrito_no_listo(self, client, monkeypatch, tmp_path):
        """Se usa —el expediente y la fecha son los de esa factura—, pero el
        papel no se radica hasta que el auditor la escriba en el campo."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        texto = f"{AU0601} - REVISADA LA FACTURA {LA_DE_LA_FILA}"
        resp, fechas = _analizar(client, monkeypatch, texto)
        assert _encabezado(resp["dictamen"]) == LA_DE_LA_FILA
        assert (LA_DE_LA_FILA, FECHA_DE_LA_FILA) in fechas
        assert MARCA in resp["dictamen"]
        assert resp["bloqueado_para_radicar"] is True
        assert MOTIVO in resp["motivos_bloqueo"]

    def test_la_otra_sin_hus_en_una_fa2702_tambien_queda_no_lista(
        self, client, monkeypatch, tmp_path
    ):
        """Lo que queda: la entidad nombra la otra factura sin HUS y con rótulo.
        No se distingue de la de la fila, y por eso el escrito no se radica."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        texto = (
            f"FA2702 - COBRO DOBLE: YA FUE FACTURADO EN LA FACTURA {LA_OTRA} - "
            "CONSULTA DE URGENCIAS - Valor objetado: $ 45.000"
        )
        resp, _ = _analizar(client, monkeypatch, texto)
        assert resp["bloqueado_para_radicar"] is True
        assert MOTIVO in resp["motivos_bloqueo"]

    def test_con_la_factura_en_el_campo_no_hay_aviso(self, client, monkeypatch, tmp_path):
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        texto = f"{AU0601} - REVISADA LA FACTURA {LA_DE_LA_FILA}"
        resp, _ = _analizar(client, monkeypatch, texto, numero_factura=LA_DE_LA_FILA)
        assert MARCA not in resp["dictamen"]
        assert MOTIVO not in (resp["motivos_bloqueo"] or [])

    def test_la_de_la_fila_sigue_llegando_al_escrito_sin_aviso(self, client, monkeypatch, tmp_path):
        """El arreglo del hallazgo 19 de la tercera revisión se queda: la de la
        fila llega al servicio, con sus soportes y la fecha de su RIPS."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        resp, fechas = _analizar(client, monkeypatch, f"HUS0000{LA_DE_LA_FILA}\t{AU0601}")
        assert _encabezado(resp["dictamen"]) == f"HUS0000{LA_DE_LA_FILA}"
        assert f"HUS{LA_DE_LA_FILA}.pdf" in resp["dictamen"]
        assert f"HUS{LA_OTRA}.pdf" not in resp["dictamen"]
        assert (f"HUS0000{LA_DE_LA_FILA}", FECHA_DE_LA_FILA) in fechas
        assert MARCA not in resp["dictamen"]
        assert MOTIVO not in (resp["motivos_bloqueo"] or [])


class TestLaFacturaPorConfirmarNoQuedaGuardada:
    """La factura rotulada que el motor saca del texto deja el escrito NO LISTO
    hasta que el auditor la escriba en el campo. Si se guardaba en la fila,
    re-analizar y reabrir la glosa la tomaban como confirmada y el aviso se
    perdía sin que nadie la confirmara (cuarta revisión en contra, 20-10)."""

    @staticmethod
    def _factura_guardada(glosa_id):
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        s = SessionLocal()
        try:
            return (s.get(GlosaRecord, glosa_id).factura or "").strip()
        finally:
            s.close()

    def test_la_rotulada_no_queda_en_la_fila(self, client, monkeypatch, tmp_path):
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        texto = f"{AU0601} - REVISADA LA FACTURA {LA_DE_LA_FILA}"
        # Una glosa NUEVA: si ya estaba guardada con su factura confirmada (otra
        # prueba de este archivo la deja así), se reutiliza esa fila y la
        # conserva (sexta revisión, `TestLaPorConfirmarEncuentraLaFilaConSuFactura`).
        s = SessionLocal()
        try:
            s.query(GlosaRecord).filter(GlosaRecord.texto_glosa_original == texto).delete()
            s.commit()
        finally:
            s.close()
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        resp, _ = _analizar(client, monkeypatch, texto)
        assert resp["bloqueado_para_radicar"] is True
        assert self._factura_guardada(resp["glosa_id"]) == ""

    def test_la_de_la_fila_si_queda(self, client, monkeypatch, tmp_path):
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        resp, _ = _analizar(client, monkeypatch, f"HUS0000{LA_DE_LA_FILA}\t{AU0601}")
        assert self._factura_guardada(resp["glosa_id"]) == f"HUS0000{LA_DE_LA_FILA}"


class TestConfirmarLaFacturaNoDuplicaLaGlosa:
    """Quinta revisión en contra (20-10). La factura por confirmar deja la fila
    sin factura; al hacer lo que pide el aviso (escribirla en el campo y volver
    a analizar), o al repetir el análisis, la misma glosa quedaba dos veces y
    la plata se contaba doble. Ahora se reutiliza la fila sin factura del mismo
    texto, y se le escribe la factura confirmada."""

    TEXTO = f"{AU0601} - REVISADA LA FACTURA {LA_DE_LA_FILA}"

    @staticmethod
    def _filas(texto):
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        s = SessionLocal()
        try:
            return [
                (g.id, (g.factura or "").strip())
                for g in s.query(GlosaRecord).filter(GlosaRecord.texto_glosa_original == texto)
            ]
        finally:
            s.close()

    def _limpiar(self):
        from app.database import SessionLocal
        from app.models.db import GlosaRecord

        s = SessionLocal()
        try:
            s.query(GlosaRecord).filter(GlosaRecord.texto_glosa_original == self.TEXTO).delete()
            s.commit()
        finally:
            s.close()

    def test_escribir_la_factura_y_volver_a_analizar_es_la_misma_fila(
        self, client, monkeypatch, tmp_path
    ):
        self._limpiar()
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        primero, _ = _analizar(client, monkeypatch, self.TEXTO)
        segundo, _ = _analizar(client, monkeypatch, self.TEXTO, numero_factura=LA_DE_LA_FILA)
        assert segundo["glosa_id"] == primero["glosa_id"]
        assert self._filas(self.TEXTO) == [(primero["glosa_id"], LA_DE_LA_FILA)]

    def test_repetir_con_el_campo_vacio_tampoco_duplica(self, client, monkeypatch, tmp_path):
        self._limpiar()
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        primero, _ = _analizar(client, monkeypatch, self.TEXTO)
        segundo, _ = _analizar(client, monkeypatch, self.TEXTO)
        assert segundo["glosa_id"] == primero["glosa_id"]
        assert len(self._filas(self.TEXTO)) == 1


# ── 3. La factura por confirmar encuentra la fila que ya tiene esa factura ──


class TestLaPorConfirmarEncuentraLaFilaConSuFactura:
    """Sexta revisión en contra (20-10), hallazgo 3. Con la factura por
    confirmar solo se buscaba la fila SIN factura: si la glosa ya estaba
    guardada con su factura y se volvía a pegar con el campo vacío, salía otra
    fila, y escribir la factura (lo que pide el aviso) ya no la juntaba. Ahora
    se busca primero la fila con esa factura, y conserva su factura. Las
    reglas de la fila sin factura: `test_revision_f_fila.py`."""

    TEXTO = f"{AU0601} - SE REVISA LA FACTURA {LA_DE_LA_FILA}"

    @staticmethod
    def _sesion():
        from app.database import SessionLocal

        return SessionLocal()

    @pytest.fixture(autouse=True)
    def _base_limpia(self, client):
        """Sin filas de otras pruebas con la 547913 (la búsqueda por factura no
        mira el texto), y sin dejarle las de acá a las que siguen.

        07-12-2026: pide el `client`, que deja listas las tablas. Corridas en paralelo,
        si una de estas pruebas era la primera de su proceso, borraba antes de que
        existiera la tabla («no such table: historial»)."""
        self._limpiar()
        yield
        self._limpiar()

    def _limpiar(self):
        from sqlalchemy import or_

        from app.models.db import GlosaRecord

        facturas = (LA_DE_LA_FILA, f"HUS{LA_DE_LA_FILA}", f"HUS0000{LA_DE_LA_FILA}")
        s = self._sesion()
        try:
            s.query(GlosaRecord).filter(
                or_(
                    GlosaRecord.texto_glosa_original == self.TEXTO,
                    GlosaRecord.factura.in_(facturas),
                )
            ).delete(synchronize_session=False)
            s.commit()
        finally:
            s.close()

    def _filas(self):
        from app.models.db import GlosaRecord

        s = self._sesion()
        try:
            return [
                (g.id, (g.factura or "").strip(), g.estado, g.codigo_respuesta)
                for g in s.query(GlosaRecord)
                .filter(GlosaRecord.texto_glosa_original == self.TEXTO)
                .order_by(GlosaRecord.id)
            ]
        finally:
            s.close()

    def _dgh(self):
        from app.models.db import GlosaRecord
        from app.services.exportar_dgh import generar_filas_dgh

        s = self._sesion()
        try:
            glosas = (
                s.query(GlosaRecord).filter(GlosaRecord.texto_glosa_original == self.TEXTO).all()
            )
            # P-98 (09-12-2026): la glosa que el motor dejó NO LISTO no va en el Excel
            # del DGH; queda en `fuera`, y la descarga lo dice. Se cuenta igual: lo que
            # se prueba aquí es que sea UN renglón y no dos.
            fuera: list[dict] = []
            filas = [
                (f["FacturaCartera.Factura"], f["CODIGO RESPUESTA"])
                for f in generar_filas_dgh(s, glosas, fuera=fuera)
            ]
            return filas + [(x["factura"], "POR FUERA (NO LISTO)") for x in fuera]
        finally:
            s.close()

    def test_con_factura_vacio_con_factura_es_una_sola_fila(self, client, monkeypatch, tmp_path):
        """Antes: el segundo análisis creaba una fila sin factura, y el tercero
        volvía a la primera; el Excel del DGH llevaba dos renglones, uno sin
        factura, y lo glosado salía doble."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        uno, _ = _analizar(client, monkeypatch, self.TEXTO, numero_factura=LA_DE_LA_FILA)
        dos, _ = _analizar(client, monkeypatch, self.TEXTO)
        # El escrito sigue NO LISTO: la factura salió del texto.
        assert dos["bloqueado_para_radicar"] is True
        assert MOTIVO in dos["motivos_bloqueo"]
        assert dos["glosa_id"] == uno["glosa_id"]
        tres, _ = _analizar(client, monkeypatch, self.TEXTO, numero_factura=LA_DE_LA_FILA)
        assert tres["glosa_id"] == uno["glosa_id"]
        filas = self._filas()
        assert [(i, f) for i, f, *_ in filas] == [(uno["glosa_id"], LA_DE_LA_FILA)]
        # Un solo renglón, con su factura; el escrito está NO LISTO, así que desde
        # P-98 (09-12-2026) queda por fuera del Excel del DGH y se avisa.
        assert self._dgh() == [(LA_DE_LA_FILA, "POR FUERA (NO LISTO)")]

    def test_vacio_con_factura_vacio_es_una_sola_fila(self, client, monkeypatch, tmp_path):
        """Antes: el tercero (campo vacío otra vez) creaba otra fila sin
        factura, al lado de la que ya tenía la 547913."""
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        uno, _ = _analizar(client, monkeypatch, self.TEXTO)
        dos, _ = _analizar(client, monkeypatch, self.TEXTO, numero_factura=LA_DE_LA_FILA)
        tres, _ = _analizar(client, monkeypatch, self.TEXTO)
        assert uno["glosa_id"] == dos["glosa_id"] == tres["glosa_id"]
        # La fila conserva la factura confirmada: el campo vacío no se la borra.
        assert [(i, f) for i, f, *_ in self._filas()] == [(uno["glosa_id"], LA_DE_LA_FILA)]
        # Un solo renglón, con su factura; el escrito está NO LISTO, así que desde
        # P-98 (09-12-2026) queda por fuera del Excel del DGH y se avisa.
        assert self._dgh() == [(LA_DE_LA_FILA, "POR FUERA (NO LISTO)")]


# ── 4. Segunda vuelta de la sexta revisión (20-10) ─────────────────────────


def _filas_del_texto(texto):
    from app.database import SessionLocal
    from app.models.db import GlosaRecord

    s = SessionLocal()
    try:
        return [
            (g.id, (g.factura or "").strip(), g.estado, g.valor_objetado, g.codigo_respuesta)
            for g in s.query(GlosaRecord)
            .filter(GlosaRecord.texto_glosa_original == texto)
            .order_by(GlosaRecord.id)
        ]
    finally:
        s.close()


def _borrar_el_texto(texto):
    from app.database import SessionLocal
    from app.models.db import GlosaRecord

    s = SessionLocal()
    try:
        s.query(GlosaRecord).filter(GlosaRecord.texto_glosa_original == texto).delete(
            synchronize_session=False
        )
        s.commit()
    finally:
        s.close()


def _dgh_del_texto(texto):
    from app.database import SessionLocal
    from app.models.db import GlosaRecord
    from app.services.exportar_dgh import generar_filas_dgh

    s = SessionLocal()
    try:
        glosas = s.query(GlosaRecord).filter(GlosaRecord.texto_glosa_original == texto).all()
        # P-98 (09-12-2026): la que el motor dejó NO LISTO queda en `fuera` y se cuenta.
        fuera: list[dict] = []
        filas = [
            (f["FacturaCartera.Factura"], f["CODIGO RESPUESTA"])
            for f in generar_filas_dgh(s, glosas, fuera=fuera)
        ]
        return filas + [(x["factura"], "POR FUERA (NO LISTO)") for x in fuera]
    finally:
        s.close()


SIN_SERVIDOR = [
    f"HUS0000{LA_DE_LA_FILA}\t{AU0601} - SIN SERVIDOR",
    f"{LA_DE_LA_FILA}\t{AU0601} - SIN SERVIDOR",
    f"{AU0601} - SIN SERVIDOR - REVISADA LA FACTURA {LA_DE_LA_FILA}",
]


class TestSinElServidorLaFacturaDelTextoTambienJunta:
    """Punto 1. El texto nombra la factura (la de la fila o la rotulada), pero
    el servidor no la tiene: es de 2025, o el índice no responde. El campo va
    vacío y la glosa se guarda sin factura. Con 8ef820af, volver a darle
    Analizar dejaba otra fila sin factura con el mismo objetado: lo glosado
    salía doble (afe447a1 la dejaba en una). Ahora cuenta la única factura que
    el texto nombra."""

    @pytest.fixture(autouse=True)
    def _base_limpia(self, client):
        """Con `client`: las tablas ya existen cuando se limpia."""
        for t in SIN_SERVIDOR:
            _borrar_el_texto(t)
        yield
        for t in SIN_SERVIDOR:
            _borrar_el_texto(t)

    @pytest.mark.parametrize("texto", SIN_SERVIDOR, ids=["fila-hus", "fila-numero", "rotulada"])
    def test_vacio_y_vacio_es_una_sola_fila(self, client, monkeypatch, tmp_path, texto):
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        uno, _ = _analizar(client, monkeypatch, texto)
        dos, _ = _analizar(client, monkeypatch, texto)
        assert dos["glosa_id"] == uno["glosa_id"]
        filas = _filas_del_texto(texto)
        assert filas == [(uno["glosa_id"], "", "RESPONDIDA", 1_840_000, "RE9901")]
        # Un solo renglón; NO LISTO, así que desde P-98 queda por fuera y se avisa.
        assert _dgh_del_texto(texto) == [("", "POR FUERA (NO LISTO)")]

    @pytest.mark.parametrize("texto", SIN_SERVIDOR[:1], ids=["fila-hus"])
    def test_sin_indice_tampoco_duplica(self, client, monkeypatch, tmp_path, texto):
        def _caido():
            raise RuntimeError("el índice no responde")

        monkeypatch.setattr(sas, "get_indexer", _caido)
        uno, _ = _analizar(client, monkeypatch, texto)
        dos, _ = _analizar(client, monkeypatch, texto)
        assert dos["glosa_id"] == uno["glosa_id"]
        assert len(_filas_del_texto(texto)) == 1

    def test_vacio_y_despues_la_factura_en_el_campo_es_la_misma_fila(
        self, client, monkeypatch, tmp_path
    ):
        texto = SIN_SERVIDOR[0]
        _servidor(monkeypatch, tmp_path, [LA_OTRA])
        uno, _ = _analizar(client, monkeypatch, texto)
        dos, _ = _analizar(client, monkeypatch, texto, numero_factura=f"HUS0000{LA_DE_LA_FILA}")
        assert dos["glosa_id"] == uno["glosa_id"]
        assert [f[:2] for f in _filas_del_texto(texto)] == [
            (uno["glosa_id"], f"HUS0000{LA_DE_LA_FILA}")
        ]


FA2702_SIN_HUS = (
    f"FA2702 - COBRO DOBLE: YA FUE FACTURADO EN LA FACTURA {LA_OTRA} - "
    "CONSULTA DE URGENCIAS - Valor objetado: $ 45.000"
)


class TestLaFa2702ConLaOtraPorConfirmar:
    """Punto 2. En una FA2702 sin HUS, la factura por confirmar es la OTRA (la
    514201, donde la entidad dice que ya se cobró). El auditor escribe la buena
    (547913), como pide el aviso, y vuelve a analizar. La fila sin factura del
    primer análisis no se junta con esta: con el mismo texto, dos glosas
    distintas pueden nombrar la misma otra factura, y juntarlas le pisaría la
    plata a la primera. Lo decide Yesid; mientras tanto se toma el lado seguro:
    no se toca lo guardado y la respuesta nombra esa fila
    (`glosa_sin_factura_del_mismo_texto`) para que el gestor la revise. Antes
    quedaban las dos filas sin ningún aviso, y lo glosado salía doble."""

    @pytest.fixture(autouse=True)
    def _base_limpia(self, client):
        _borrar_el_texto(FA2702_SIN_HUS)
        yield
        _borrar_el_texto(FA2702_SIN_HUS)

    def test_escribir_la_buena_no_pisa_la_fila_sin_factura_y_la_nombra(
        self, client, monkeypatch, tmp_path
    ):
        _servidor(monkeypatch, tmp_path, [LA_OTRA, LA_DE_LA_FILA])
        uno, _ = _analizar(client, monkeypatch, FA2702_SIN_HUS)
        assert uno["bloqueado_para_radicar"] is True
        assert uno.get("glosa_sin_factura_del_mismo_texto") is None
        guardada = _filas_del_texto(FA2702_SIN_HUS)
        assert guardada == [(uno["glosa_id"], "", "RESPONDIDA", 45_000, "RE9901")]

        dos, _ = _analizar(client, monkeypatch, FA2702_SIN_HUS, numero_factura=LA_DE_LA_FILA)
        assert dos["glosa_id"] != uno["glosa_id"]
        # La primera sigue como estaba.
        filas = _filas_del_texto(FA2702_SIN_HUS)
        assert filas[0] == guardada[0]
        assert filas[1][:2] == (dos["glosa_id"], LA_DE_LA_FILA)
        # Y la respuesta la nombra, con su plata.
        assert dos["glosa_sin_factura_del_mismo_texto"] == {
            "id": uno["glosa_id"],
            "estado": "RESPONDIDA",
            "valor_objetado": 45_000,
            "valor_aceptado": 0,
            "codigo_respuesta": "RE9901",
        }

        # Repetir con la buena reutiliza la suya, y sigue avisando.
        tres, _ = _analizar(client, monkeypatch, FA2702_SIN_HUS, numero_factura=LA_DE_LA_FILA)
        assert tres["glosa_id"] == dos["glosa_id"]
        assert tres["glosa_sin_factura_del_mismo_texto"]["id"] == uno["glosa_id"]
        assert len(_filas_del_texto(FA2702_SIN_HUS)) == 2
