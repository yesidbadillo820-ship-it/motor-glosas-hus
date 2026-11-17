"""«Radicación y plazos» como asistente: una factura, documento por documento.

Yesid, 17-11-2026 (RF-16): «Si un documento está mal nombrado, debe mostrar:
nombre actual del archivo, nombre esperado, tipo documental identificado, ruta
donde se encuentra, motivo por el cual está marcado como incorrecto. No quiero
alertas genéricas que digan simplemente "soportes mal nombrados"». Y: «La
clasificación debe basarse en las reglas documentales correspondientes y en el
contenido real de los archivos, no únicamente en sus nombres».

Lo que se cuida:
- cada documento sale con su nombre, su tipo, su carpeta y el porqué;
- el XML, el RIPS y el CUV se validan por dentro (de qué factura dicen ser);
- el nombre esperado es una propuesta, y no se propone lo que no se sabe;
- lo que falta dice dónde se buscó, y lo que no se pudo abrir no se da por bueno;
- un paquete con un obligatorio pendiente nunca sale COMPLETO;
- nada se toca en Y: ni en net22.

El servidor inventado es el de `test_asistente_radicacion.py`.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.services import asistente_radicacion as asi
from app.services import evidencia_radicacion as ev
from app.services import informe_radicacion_y as inf
from app.services import ubicacion_soportes as us
from app.services.soportes_autodiscovery_service import SoportesIndexer
from tests.test_services.test_asistente_radicacion import (
    COMP,
    NOV,
    armar_servidor,
    completa,
    poner,
)


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    s = armar_servidor(tmp_path_factory.mktemp("asistente_detalle"))
    yield s
    s["db"].close()


def _d(servidor, numero: str, **mas) -> dict:
    return asi.detalle(numero, indexer=servidor["indice"], origen=servidor["destino"], **mas)


def _doc(d: dict, nombre: str) -> dict:
    return next(x for x in d["documentos"] if x["nombre"] == nombre)


def _oblig(d: dict, que: str) -> dict:
    return next(x for x in d["obligatorios"] if x["que"] == que)


class TestLaFacturaCompleta:
    def test_el_paquete_sale_completo(self, servidor):
        d = _d(servidor, "HUS910001")
        assert d["factura"] == "HUS910001"
        assert d["paquete"] == {"estado": asi.PAQUETE_COMPLETO, "pendiente": []}
        assert d["cuenta"] == {
            "documentos": 4,
            "validados": 4,
            "con_observacion": 0,
            "mal_nombrados": 0,
            "duplicados": 0,
            "revision_humana": 0,
            "faltantes": 0,
        }
        assert [(o["que"], o["estado"]) for o in d["obligatorios"]] == [
            ("XML de la factura", asi.ENCONTRADO),
            ("RIPS", asi.ENCONTRADO),
            ("CUV", asi.ENCONTRADO),
        ]
        assert _oblig(d, "RIPS")["archivo"] == "HUS910001.json"

    def test_cada_documento_dice_que_es_donde_esta_y_por_que(self, servidor):
        d = _d(servidor, "HUS910001")
        hev = _doc(d, "HEV_900006037_HUS910001.pdf")
        assert hev["tipo"] == "HEV" and hev["que_es"] == inf.CODIGOS_ANEXO_2["HEV"]
        assert hev["estado"] == asi.VALIDADO and hev["nombre_esperado"] == ""
        # La carpeta, como se lee desde la raíz de Y:; la ruta, completa.
        assert hev["carpeta"].startswith(NOV) and hev["carpeta"].endswith("HUS910001")
        assert "\\" in hev["carpeta"] and "/" not in hev["carpeta"]
        assert Path(hev["ruta"]).is_file() and hev["tamano"] > 0

    def test_el_xml_el_rips_y_el_cuv_se_validan_por_dentro(self, servidor):
        d = _d(servidor, "HUS910001")
        xml = _doc(d, "HUS910001.xml")
        assert xml["contenido_de_esta_factura"] == "SÍ" and xml["estado"] == asi.VALIDADO
        assert "Adentro dice: factura HUS910001 del 2026-10-30, por $ 100.000." in xml["por_que"]
        rips = _doc(d, "HUS910001.json")
        assert rips["tipo"] == "RIPS" and rips["contenido_de_esta_factura"] == "SÍ"
        assert "Adentro dice que es de la factura HUS910001." in rips["por_que"]
        assert _doc(d, "HUS910001_CUV.json")["contenido_de_esta_factura"] == "SÍ"

    def test_trae_lo_que_el_informe_dijo_de_ella(self, servidor):
        inf_ = _d(servidor, "HUS910001")["del_informe"]
        assert inf_["estado_texto"] == "Por radicar (en la carpeta de Facturación)"
        assert inf_["veredicto"] == inf.LISTA_PARA_RADICAR and inf_["dias"] == 2
        assert inf_["hallazgos"] == [
            {"codigo": asi.LISTA, "corto": "Lista para radicar", "grupo": "hacer"}
        ]
        assert inf_["generado_en"]

    @pytest.mark.parametrize("numero", ["910001", "HUS910001", "HUS0000910001", " hus 910001 "])
    def test_el_numero_se_puede_escribir_de_cualquier_forma(self, servidor, numero):
        assert _d(servidor, numero)["factura"] == "HUS910001"

    def test_la_pendiente_no_pregunta_por_la_evidencia_del_envio(self, servidor):
        assert _d(servidor, "HUS910001")["envios"] == []


class TestLoQueEstaMal:
    def test_el_mal_nombrado_dice_como_se_deberia_llamar(self, servidor):
        d = _d(servidor, "HUS910002")
        orden = _doc(d, "ORDEN MEDICA HUS910002.pdf")
        assert orden["estado"] == asi.MAL_NOMBRADO and orden["tipo"] == "SIN CÓDIGO"
        assert "16 abreviaturas del Anexo 2" in orden["por_que"]
        assert orden["nombre_esperado"] == "OPF_900006037_HUS910002.pdf"
        # Es una propuesta por el nombre, y lo dice.
        assert orden["como_se_propone"].startswith("Propuesta: el nombre dice «ORDEN MEDICA»")
        assert "Ábralo para confirmarlo" in orden["como_se_propone"]

    def test_el_repetido_es_el_mal_nombrado_y_no_se_le_propone_nombre(self, servidor):
        d = _d(servidor, "HUS910002")
        copia = _doc(d, "EPICRISIS HUS910002.pdf")
        assert copia["estado"] == asi.DUPLICADO and copia["nombre_esperado"] == ""
        assert "mismo contenido de EPI_900006037_HUS910002.pdf" in copia["por_que"]
        assert "se compararon por dentro" in copia["por_que"]
        assert _doc(d, "EPI_900006037_HUS910002.pdf")["estado"] == asi.VALIDADO

    def test_el_rips_de_otra_factura_se_ve_por_dentro(self, servidor):
        d = _d(servidor, "HUS910002")
        rips = _doc(d, "HUS910002.json")
        assert rips["estado"] == asi.REVISION_HUMANA
        assert rips["contenido_de_esta_factura"] == "NO"
        assert "HUS910009, no de la HUS910002" in rips["por_que"]
        # Hay un archivo que se llama como el RIPS, pero no cuenta como encontrado.
        assert _oblig(d, "RIPS")["estado"] == asi.ES_DE_OTRA_FACTURA
        assert _oblig(d, "RIPS")["detalle"] == (
            "Hay un archivo, pero adentro dice que es de otra factura."
        )
        # Hay un RIPS, pero no es el suyo: el paquete no está completo.
        assert d["paquete"]["estado"] == asi.PAQUETE_INCOMPLETO
        assert (
            "El archivo de RIPS dice adentro que es de otra factura." in d["paquete"]["pendiente"]
        )

    def test_el_pdf_con_solo_el_numero_no_se_adivina(self, servidor):
        """P-170, sin decidir: puede ser la factura o la historia clínica."""
        pdf = _doc(_d(servidor, "HUS910002"), "HUS910002.pdf")
        assert pdf["tipo"] == "FACTURA?" and pdf["estado"] == asi.CON_OBSERVACION
        assert pdf["nombre_esperado"] == "" and pdf["como_se_propone"] == ""
        assert "puede ser la factura o la historia clínica" in pdf["por_que"]

    def test_la_cuenta_dice_cuantos_hay_de_cada_cosa(self, servidor):
        d = _d(servidor, "HUS910002")
        assert d["cuenta"]["mal_nombrados"] == 1  # la orden; la epicrisis mal nombrada es repetida
        assert d["cuenta"]["duplicados"] == 1 and d["cuenta"]["revision_humana"] == 1
        assert d["cuenta"]["con_observacion"] == 1
        assert (
            sum(v for k, v in d["cuenta"].items() if k not in ("documentos", "faltantes"))
            == (d["cuenta"]["documentos"])
        )
        assert {h["codigo"] for h in d["del_informe"]["hallazgos"]} == {
            asi.PENDIENTE_VENCIDA,
            asi.MAL_NOMBRADOS,
        }

    def test_el_numero_mal_escrito_se_corrige_en_la_propuesta(self, servidor):
        d = _d(servidor, "HUS910013")
        crc = _doc(d, "CRC_900006037_HUS91013.pdf")
        assert crc["estado"] == asi.MAL_NOMBRADO
        assert "(HUS91013) no es el de la carpeta" in crc["por_que"]
        assert crc["nombre_esperado"] == "CRC_900006037_HUS910013.pdf"

    def test_el_archivo_de_otra_factura_en_su_carpeta(self, servidor):
        d = _d(servidor, "HUS910013")
        ajeno = _doc(d, "OPF_900006037_HUS910003.pdf")
        assert ajeno["estado"] == asi.REVISION_HUMANA
        assert "HUS910003, que es otra factura del informe" in ajeno["por_que"]
        # No le falta nada, pero hay dos cosas que mirar: no sale COMPLETO.
        assert d["faltantes"] == [] and d["paquete"]["estado"] == asi.PAQUETE_PARA_REVISAR
        assert d["paquete"]["pendiente"] == [
            "1 soporte mal nombrado.",
            "1 documento que alguien tiene que mirar.",
        ]

    def test_y_desde_la_otra_factura_se_ve_que_esta_en_carpeta_ajena(self, servidor):
        """El nombre está bien: lo que está mal es el sitio. No se propone
        renombrarlo."""
        d = _d(servidor, "HUS910003")
        orden = _doc(d, "OPF_900006037_HUS910003.pdf")
        assert orden["estado"] == asi.REVISION_HUMANA and orden["nombre_esperado"] == ""
        assert "Está guardado en la carpeta de la HUS910013" in orden["por_que"]
        assert orden["carpeta"].endswith("HUS910013")
        assert len(d["carpetas"]) == 2


class TestLoQueFalta:
    def test_dice_que_falta_y_donde_se_busco(self, servidor):
        d = _d(servidor, "HUS910003")
        (falta,) = d["faltantes"]
        assert falta["que"] == "CUV" and "La norma lo exige siempre" in falta["por_que"]
        assert falta["donde_se_busco"].startswith("En " + NOV)
        assert "HUS910003" in falta["donde_se_busco"]
        assert _oblig(d, "CUV") == {
            "que": "CUV",
            "estado": asi.FALTA,
            "archivo": "",
            "detalle": "No está en las carpetas de la factura.",
        }
        assert d["paquete"]["estado"] == asi.PAQUETE_INCOMPLETO
        assert d["paquete"]["pendiente"][0] == "Le falta: CUV."

    def test_lo_que_va_dentro_del_comprimido_no_falta(self, servidor):
        d = _d(servidor, "HUS910014")
        assert _oblig(d, "RIPS")["estado"] == asi.DENTRO_DEL_ZIP
        assert _oblig(d, "CUV")["archivo"] == "HUS910014.zip"
        zip_ = _doc(d, "HUS910014.zip")
        assert zip_["estado"] == asi.VALIDADO and "Trae 2 archivos." in zip_["por_que"]
        assert [(a["nombre"], a["tipo"]) for a in zip_["adentro"]] == [
            ("HUS910014.json", "RIPS"),
            ("HUS910014_CUV.json", "CUV"),
        ]
        assert d["faltantes"] == [] and d["paquete"]["estado"] == asi.PAQUETE_COMPLETO
        assert "RIPS dentro del .zip" in d["notas"] and "CUV dentro del .zip" in d["notas"]

    def test_un_comprimido_que_no_abre_no_se_da_por_bueno(self, servidor):
        d = _d(servidor, "HUS910012")
        zip_ = _doc(d, "HUS910012.zip")
        assert zip_["estado"] == asi.REVISION_HUMANA and "No se pudo abrir" in zip_["por_que"]
        assert [f["que"] for f in d["faltantes"]] == ["RIPS", "CUV"]
        assert (
            "Puede estar dentro de HUS910012.zip, que no se pudo abrir."
            in (d["faltantes"][0]["detalle"])
        )
        assert d["paquete"]["estado"] == asi.PAQUETE_INCOMPLETO

    def test_la_que_no_esta_en_ningun_lado(self, servidor):
        """Sin ningún archivo no hay qué revisar: se dice eso, y no «le falta el
        XML, el RIPS y el CUV»."""
        d = _d(servidor, "HUS777777")
        assert d["del_informe"] is None and d["documentos"] == [] and d["carpetas"] == []
        assert d["paquete"] == {
            "estado": asi.PAQUETE_SIN_ARCHIVOS,
            "pendiente": ["En Y: no hay ningún archivo con el número de esta factura."],
        }
        assert d["obligatorios"] == [] and d["faltantes"] == [] and d["cuenta"]["faltantes"] == 0
        assert d["net22"] is None and d["envios"] == []

    def test_un_numero_que_no_es_de_factura_se_rechaza(self, servidor):
        with pytest.raises(ValueError, match="no es un número de factura"):
            _d(servidor, "sin número")


class TestLoRadicado:
    def test_la_evidencia_del_envio_se_mira_ahora(self, servidor):
        (envio,) = _d(servidor, "HUS910005")["envios"]
        assert envio["estado"] == ev.POR_ACLARAR and envio["archivo"] == "238762653.pdf"
        assert envio["dudosos"] == ["238762653.pdf"] and envio["dice_ok"] is True
        assert envio["carpeta"].endswith("ENV-240003-OK")

    def test_con_su_certificado(self, servidor):
        (envio,) = _d(servidor, "HUS910008")["envios"]
        assert envio["estado"] == ev.CON_EVIDENCIA
        assert envio["evidencias"] == ["Certificado_03112026_10_20.pdf"]

    def test_la_misma_factura_en_dos_carpetas_no_es_un_repetido(self, servidor):
        """La de Facturación y la de la entidad: es la copia que queda al radicar."""
        d = _d(servidor, "HUS910008")
        assert [c["archivos"] for c in d["carpetas"]] == [4, 4]
        assert d["cuenta"]["documentos"] == 8 and d["cuenta"]["duplicados"] == 0
        assert d["paquete"]["estado"] == asi.PAQUETE_COMPLETO
        # Del envío de Facturación, que no dice «OK», no se pregunta la evidencia.
        assert len(d["envios"]) == 1

    def test_dice_lo_que_el_informe_vio_en_net22(self, servidor):
        net22 = _d(servidor, "HUS910005")["net22"]
        assert net22["mirado_ahora"] is False and "el RIPS" in net22["falta"]
        assert net22["nota"] == "Según el informe guardado."


class TestLaQueNoHaLlegadoAY:
    def test_muestra_lo_que_tiene_en_net22_ahora(self, servidor):
        d = _d(servidor, "HUS910009")
        assert d["del_informe"]["estado_texto"] == "Expedida, sin carpeta en Y:"
        assert d["documentos"] == [] and d["paquete"]["estado"] == asi.PAQUETE_SIN_ARCHIVOS
        net22 = d["net22"]
        assert net22["mirado_ahora"] is True and net22["carpeta"].endswith("HUS910009")
        assert "el RIPS" in net22["falta"] and "el XML de la factura" not in net22["falta"]
        # Facturación deja el RIPS: se ve de una vez, sin esperar al otro informe.
        rips = Path(net22["carpeta"]) / "RIPS"
        rips.mkdir()
        try:
            (rips / "HUS910009.json").write_text("{}", encoding="utf-8")
            (rips / "ResultadosDoker_HUS910009_1.json").write_text("{}", encoding="utf-8")
            assert _d(servidor, "HUS910009")["net22"]["falta"] == []
        finally:
            shutil.rmtree(rips)

    def test_si_la_carpeta_de_net22_ya_no_esta_dice_lo_del_informe(self, servidor, monkeypatch):
        from app.services import net22_facturas as n22

        monkeypatch.setattr(n22, "revisar_carpeta", lambda _c: {"error": "no se pudo listar: X"})
        net22 = _d(servidor, "HUS910009")["net22"]
        assert net22["mirado_ahora"] is False and "el RIPS" in net22["falta"]
        assert "No se pudo abrir su carpeta de net22" in net22["nota"]


class TestSoloLee:
    def test_no_toca_nada_en_y_ni_en_net22(self, servidor):
        """«Tampoco debe modificar ni eliminar los archivos originales»."""

        def foto() -> dict:
            return {
                str(p): (p.stat().st_size, p.stat().st_mtime_ns)
                for base in (servidor["raiz"], servidor["net22"])
                for p in sorted(base.rglob("*"))
            }

        antes = foto()
        for clave in ("910001", "910002", "910003", "910005", "910008", "910009", "910012"):
            _d(servidor, clave, mirar_pdf=True)
        assert foto() == antes


class TestUnaCarpetaQueYaNoEsta:
    def test_avisa_y_sigue_con_lo_que_tenia_el_indice(self, tmp_path):
        raiz = tmp_path / "radicacion_2026"
        carpeta = f"{COMP}/HUS930001"
        completa(raiz, carpeta, "930001")
        indice = SoportesIndexer(raiz=str(raiz))
        indice.rebuild()
        shutil.rmtree(raiz / carpeta)  # la movieron después del recorrido del índice
        d = asi.detalle("HUS930001", indexer=indice, origen=tmp_path / "no_hay.sqlite")
        assert "No se pudo leer la carpeta" in d["avisos"][0] and "Ya no existe" in d["avisos"][0]
        assert d["cuenta"]["documentos"] == 4 and d["del_informe"] is None
        # Lo que no se pudo abrir no se da por bueno.
        xml = _doc(d, "HUS930001.xml")
        assert xml["estado"] == asi.CON_OBSERVACION and xml["contenido_de_esta_factura"] == ""


def _pdf(texto: str) -> bytes:
    import pymupdf

    with pymupdf.open() as doc:
        pagina = doc.new_page()
        if texto:
            pagina.insert_text((72, 72), texto)
        return doc.tobytes()


class TestMirarAdentroDeLosPdf:
    @pytest.fixture
    def con_pdf(self, tmp_path):
        raiz = tmp_path / "radicacion_2026"
        carpeta = f"{COMP}/HUS920001"
        completa(raiz, carpeta, "920001")
        poner(raiz, f"{carpeta}/DOCUMENTO 1 HUS920001.pdf", _pdf("EPICRISIS\nPaciente inventado"))
        poner(raiz, f"{carpeta}/DOCUMENTO 2 HUS920001.pdf", _pdf(""))
        poner(raiz, f"{carpeta}/HUS920001.pdf", _pdf("FACTURA ELECTRÓNICA DE VENTA\nHUS920001"))
        poner(raiz, f"{carpeta}/DOCUMENTO 4 HUS920001.pdf", _pdf("Un texto cualquiera"))
        indice = SoportesIndexer(raiz=str(raiz))
        indice.rebuild()
        return lambda **mas: asi.detalle(
            "HUS920001", indexer=indice, origen=tmp_path / "no_hay.sqlite", **mas
        )

    def test_sin_pedirlo_no_se_abre_ninguno(self, con_pdf):
        d = con_pdf()
        assert d["pdf_mirados"] is False and d["pdf_sin_reconocer"] == 4
        doc = _doc(d, "DOCUMENTO 1 HUS920001.pdf")
        assert doc["pista_por_contenido"] == "" and doc["nombre_esperado"] == ""

    def test_el_titulo_de_la_primera_pagina_da_la_propuesta(self, con_pdf):
        d = con_pdf(mirar_pdf=True)
        assert d["pdf_mirados"] is True
        doc = _doc(d, "DOCUMENTO 1 HUS920001.pdf")
        assert doc["pista_por_contenido"] == "La primera página dice «EPICRISIS»."
        assert doc["nombre_esperado"] == "EPI_900006037_HUS920001.pdf"
        assert doc["como_se_propone"].startswith("Propuesta por el contenido")
        assert "Ábralo para confirmarlo" in doc["como_se_propone"]
        # Sigue mal nombrado: proponer no es corregir.
        assert doc["estado"] == asi.MAL_NOMBRADO

    def test_el_escaneado_dice_que_no_se_pudo_leer(self, con_pdf):
        doc = _doc(con_pdf(mirar_pdf=True), "DOCUMENTO 2 HUS920001.pdf")
        assert "No tiene texto que se pueda leer" in doc["pista_por_contenido"]
        assert doc["nombre_esperado"] == ""

    def test_sin_un_titulo_conocido_no_se_propone_nada(self, con_pdf):
        doc = _doc(con_pdf(mirar_pdf=True), "DOCUMENTO 4 HUS920001.pdf")
        assert "no trae el título de ningún documento" in doc["pista_por_contenido"]
        assert doc["nombre_esperado"] == ""

    def test_la_factura_se_reconoce_y_no_se_le_inventa_abreviatura(self, con_pdf):
        doc = _doc(con_pdf(mirar_pdf=True), "HUS920001.pdf")
        assert (
            doc["pista_por_contenido"] == "La primera página dice «FACTURA ELECTRONICA DE VENTA»."
        )
        assert doc["nombre_esperado"] == ""

    def test_el_texto_de_la_pagina_no_sale(self, con_pdf):
        """Trae datos del paciente: solo sale el título que se encontró."""
        assert "Paciente inventado" not in json.dumps(con_pdf(mirar_pdf=True), ensure_ascii=False)

    def test_se_abren_unos_pocos_y_se_dice_cuales_no(self, con_pdf, monkeypatch):
        """Cada PDF viaja por la red: en una carpeta con decenas de PDF sin
        nombre no se abren todos de una vez."""
        monkeypatch.setattr(asi, "TOPE_PDF", 1)
        d = con_pdf(mirar_pdf=True)
        pistas = [x["pista_por_contenido"] for x in d["documentos"] if x["pista_por_contenido"]]
        assert len(pistas) == 4
        assert pistas[0] == "La primera página dice «EPICRISIS»."
        assert pistas[1:] == ["No se abrió: se miran por dentro los primeros 1."] * 3

    def test_uno_muy_pesado_no_se_abre(self, con_pdf, monkeypatch):
        monkeypatch.setattr(us, "TOPE_KB", 0)
        doc = _doc(con_pdf(mirar_pdf=True), "DOCUMENTO 1 HUS920001.pdf")
        assert "no se abrió para mirar qué es" in doc["pista_por_contenido"]


class TestLaPistaPorElNombre:
    @pytest.mark.parametrize(
        "nombre,abreviatura",
        [
            ("EPICRISIS HUS1", "EPI"),
            ("epicrisis_paciente", "EPI"),
            ("RESUMEN DE HISTORIA CLINICA", "EPI"),  # antes que la historia
            ("HISTORIA CLÍNICA", "HEV"),
            ("DESCRIPCION-QUIRURGICA", "DQX"),
            ("nota operatoria", "DQX"),
            ("RECORD DE ANESTESIA", "RAN"),
            ("ORDEN_MEDICA", "OPF"),
            ("RESULTADOS DE LABORATORIO", "PDX"),
            ("KARDEX", "HAM"),
            ("FOTO", ""),
            ("SOPORTE 3", ""),
            ("", ""),
        ],
    )
    def test_lo_que_sugiere_cada_nombre(self, nombre, abreviatura):
        assert asi.abreviatura_que_sugiere(nombre)[0] == abreviatura

    def test_las_palabras_son_las_que_el_motor_ya_usaba(self):
        """No se inventa vocabulario: son los títulos de `ubicacion_soportes`."""
        conocidos = {us._sin_tildes(t) for ts in us.DOCUMENTOS_DE_LA_PANTALLA.values() for t in ts}
        terminos = asi._terminos_por_abreviatura()
        assert set(terminos) == set(asi._ORDEN_DE_LAS_PISTAS)
        assert all(t in conocidos for ts in terminos.values() for t in ts)
        # Y cada abreviatura es del Anexo Técnico 2.
        assert set(terminos) <= set(inf.CODIGOS_ANEXO_2)


class TestElNombreEsperado:
    def _r(self, nombre, factura="910001"):
        return inf.revisar_nombre(nombre, factura)

    def test_al_que_cumple_no_se_le_propone_nada(self):
        n = "HEV_900006037_HUS910001.pdf"
        assert asi.nombre_esperado(n, self._r(n), "910001") == ("", "")

    def test_se_corrige_la_forma_y_se_conserva_la_abreviatura(self):
        n = "hev 900006037 HUS910001.pdf"
        assert self._r(n).codigo == "SIN CÓDIGO"  # con espacios no hay abreviatura que valga
        n = "HEV_9000060_HUS910001.pdf"
        esperado, como = asi.nombre_esperado(n, self._r(n), "910001")
        assert esperado == "HEV_900006037_HUS910001.pdf" and "la que ya trae" in como

    def test_lo_que_no_es_pdf_no_se_arregla_con_el_nombre(self):
        n = "HEV_900006037_HUS910001.jpg"
        esperado, como = asi.nombre_esperado(n, self._r(n), "910001")
        assert esperado == "" and como == "Hay que pasarlo a PDF: cambiarle el nombre no basta."

    @pytest.mark.parametrize("n", ["HUS910001.xml", "HUS910001.json", "HUS910001_CUV.json"])
    def test_al_xml_al_rips_y_al_cuv_no_se_les_pone_nombre(self, n):
        assert asi.nombre_esperado(n, self._r(n), "910001") == ("", "")

    def test_sin_pista_no_hay_propuesta(self):
        n = "SOPORTE HUS910001.pdf"
        assert asi.nombre_esperado(n, self._r(n), "910001") == ("", "")


class TestComprobarPorDentro:
    def test_sin_poder_abrirlo_no_se_sabe(self):
        assert asi.comprobar_rips_o_cuv(None, "910001")[0] == ""

    def test_el_campo_del_numero_manda(self):
        datos = json.dumps({"numFactura": "HUS910002", "nota": "ver HUS910001"}).encode()
        assert asi.comprobar_rips_o_cuv(datos, "910001")[0] == "NO"
        assert asi.comprobar_rips_o_cuv(datos, "910002")[0] == "SÍ"

    def test_sin_el_campo_se_busca_el_numero_en_el_texto(self):
        assert asi.comprobar_rips_o_cuv(b"validacion de HUS0000910001 ok", "910001")[0] == "SÍ"
        assert asi.comprobar_rips_o_cuv(b"validacion de HUS910005 ok", "910001")[0] == "NO"

    def test_si_no_nombra_ninguna_factura_no_se_da_por_bueno(self):
        si_no, por_que = asi.comprobar_rips_o_cuv(b"{}", "910001")
        assert si_no == "" and "no se pudo comprobar" in por_que

    def test_uno_demasiado_grande_no_se_lee(self, tmp_path, monkeypatch):
        archivo = tmp_path / "HUS910001.json"
        archivo.write_text(json.dumps({"numFactura": "HUS910001"}), encoding="utf-8")
        monkeypatch.setattr(asi, "TOPE_LECTURA", 5)
        assert asi._leer_pequeno(str(archivo)) is None

    def test_un_xml_que_no_es_factura(self, tmp_path):
        archivo = tmp_path / "HUS910001.xml"
        archivo.write_text("<otra/>", encoding="utf-8")
        si_no, por_que = asi.comprobar_xml(str(archivo), "910001")
        assert si_no == "" and "No se pudo leer el número" in por_que


class TestLosRepetidos:
    def test_dos_muy_grandes_no_se_comparan_y_se_dice(self, tmp_path, monkeypatch):
        raiz = tmp_path / "radicacion_2026"
        carpeta = f"{COMP}/HUS940001"
        completa(raiz, carpeta, "940001")
        poner(raiz, f"{carpeta}/PDX_900006037_HUS940001.pdf", "resultado A")
        poner(raiz, f"{carpeta}/PDX_900006037_HUS940001 (1).pdf", "resultado B")
        indice = SoportesIndexer(raiz=str(raiz))
        indice.rebuild()
        origen = tmp_path / "no_hay.sqlite"
        # Pesan lo mismo y tienen distinto contenido: no son repetidos.
        d = asi.detalle("HUS940001", indexer=indice, origen=origen)
        assert d["cuenta"]["duplicados"] == 0 and d["cuenta"]["revision_humana"] == 0
        monkeypatch.setattr(asi, "TOPE_COMPARAR", 1)
        d = asi.detalle("HUS940001", indexer=indice, origen=origen)
        (dudoso,) = [x for x in d["documentos"] if x["estado"] == asi.REVISION_HUMANA]
        assert "No se compararon por dentro porque son muy grandes" in dudoso["por_que"]
