"""Pruebas del consolidador de evidencias (PNG → PDF del expediente).

Lo que se cuida acá es lo que se rompió de verdad el 17-09: el auditor pidió
unir 706 pantallazos de un paquete y con Pillow no se podía, porque su
escritor de PDF acumula el documento en memoria y el consumo crece LINEAL con
las páginas (unos 5,6 MB cada una: cerca de 4 GB en 706). Ahora se escribe con
reportlab, página por página.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

from evidencias_a_pdf import (  # noqa: E402
    consolidar,
    factura_de,
    leer_lista,
    main,
    reunir_paginas,
)

PIL = pytest.importorskip("PIL", reason="hace falta Pillow para fabricar los PNG de prueba")


def _png(carpeta: Path, nombre: str, tam=(400, 300)) -> Path:
    from PIL import Image

    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / nombre
    Image.new("RGB", tam, (240, 240, 250)).save(p)
    return p


def _paginas_del_pdf(pdf: Path) -> int:
    """Cuenta páginas leyendo el PDF crudo.

    A propósito no se usa pypdf: no es dependencia del proyecto y una prueba
    no puede exigir instalar algo nuevo para leer un número.
    """
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))


class TestElPdfSale:
    def test_une_las_paginas_en_el_orden_dado(self, tmp_path):
        ps = [_png(tmp_path, f"HUS{500000 + i}_cierre.png") for i in range(3)]
        out = tmp_path / "salida.pdf"
        assert consolidar(ps, out) == 3
        assert out.is_file()
        assert _paginas_del_pdf(out) == 3

    def test_con_gi_agrega_la_caratula(self, tmp_path):
        ps = [_png(tmp_path, f"HUS{500000 + i}_cierre.png") for i in range(3)]
        sin = tmp_path / "sin.pdf"
        con = tmp_path / "con.pdf"
        consolidar(ps, sin)
        consolidar(ps, con, gi="GI-33-5487-2026")
        assert _paginas_del_pdf(con) == _paginas_del_pdf(sin) + 1, (
            "con --gi tiene que haber una página más: la carátula"
        )

    def test_el_gi_queda_escrito_en_el_pdf(self, tmp_path):
        ps = [_png(tmp_path, "HUS0000547990_cierre.png")]
        out = tmp_path / "con_gi.pdf"
        consolidar(ps, out, gi="GI-33-5487-2026")
        crudo = out.read_bytes()
        # reportlab guarda el texto comprimido, y encima lo codifica en ASCII85
        # (los flujos terminan en «~>»). Se prueban las dos capas.
        import base64
        import zlib

        texto = b""
        for m in re.finditer(rb"stream\r?\n(.*?)endstream", crudo, re.S):
            dato = m.group(1).strip()
            for intento in (
                lambda d: zlib.decompress(base64.a85decode(d, adobe=True)),
                lambda d: zlib.decompress(d),
                lambda d: base64.a85decode(d, adobe=True),
                lambda d: d,
            ):
                try:
                    texto += intento(dato)
                    break
                except Exception:
                    continue
        assert b"GI-33-5487-2026" in texto, "el código del paquete no quedó en el PDF"
        assert b"HUS0000547990" in texto, "la factura no quedó al pie de su folio"

    def test_sin_gi_no_escribe_pie(self, tmp_path):
        ps = [_png(tmp_path, "HUS0000547990_cierre.png")]
        out = tmp_path / "sin_gi.pdf"
        consolidar(ps, out)
        assert b"GI-33" not in out.read_bytes()


class TestLoQueRompioEl1709:
    def test_la_memoria_no_crece_con_el_numero_de_paginas(self, tmp_path):
        """El defecto que impedía el expediente de 706 folios.

        Se mide el pico de memoria con pocas páginas y con muchas: si el
        escritor acumulara, el segundo sería varias veces el primero.
        """
        resource = pytest.importorskip("resource", reason="solo en Unix")
        from PIL import Image

        car = tmp_path / "png"
        car.mkdir()
        for i in range(120):
            Image.new("RGB", (1200, 800), (240, 240, 250)).save(car / f"p{i:04d}.png")
        todas = sorted(car.iterdir())

        consolidar(todas[:20], tmp_path / "pocas.pdf")
        pico_pocas = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        consolidar(todas, tmp_path / "muchas.pdf")
        pico_muchas = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

        crecimiento_mb = (pico_muchas - pico_pocas) / 1024
        assert crecimiento_mb < 150, (
            f"la memoria creció {crecimiento_mb:.0f} MB al pasar de 20 a 120 páginas. "
            f"Con Pillow crecía ~5,6 MB por página y 706 folios pedían 4 GB; si esto "
            f"falla, el escritor volvió a acumular y el expediente grande no se puede armar."
        )

    def test_una_imagen_dañada_no_tumba_el_expediente(self, tmp_path):
        """700 folios no se pueden perder porque uno esté corrupto."""
        ps = [_png(tmp_path, "HUS500001_cierre.png")]
        mala = tmp_path / "HUS500002_cierre.png"
        mala.write_bytes(b"esto no es un PNG")
        ps.append(mala)
        ps.append(_png(tmp_path, "HUS500003_cierre.png"))
        out = tmp_path / "salida.pdf"
        assert consolidar(ps, out, gi="GI-33-5487-2026") == 2, (
            "las dos buenas tienen que entrar; la dañada se salta"
        )
        assert out.is_file()

    def test_dice_cuales_quedaron_fuera(self, tmp_path, capsys):
        mala = tmp_path / "HUS500002_cierre.png"
        mala.write_bytes(b"roto")
        consolidar([_png(tmp_path, "HUS500001_cierre.png"), mala], tmp_path / "s.pdf")
        salida = capsys.readouterr().out
        assert "NO se pudieron abrir" in salida
        assert "HUS500002" in salida


class TestElPieNombraLaFactura:
    @pytest.mark.parametrize(
        "nombre,esperado",
        [
            ("HUS0000547990_cierre.png", "HUS0000547990"),
            ("EVIDENCIAS_VCO__HUS547990_cierre.png", "HUS547990"),
            ("hus123_cierre.png", "HUS123"),
            ("pantallazo.png", ""),
        ],
    )
    def test_saca_la_factura_del_nombre(self, nombre, esperado):
        assert factura_de(Path(nombre)) == esperado


class TestLasFuentesDePaginas:
    def test_lista_conserva_el_orden_y_aguanta_comillas(self, tmp_path):
        a, b = _png(tmp_path, "b.png"), _png(tmp_path, "a.png")
        lst = tmp_path / "l.txt"
        lst.write_text(f'"{a}"\n# comentario\n\n{b}\n', encoding="utf-8")
        assert leer_lista(lst) == [a, b], "el orden del archivo manda, no el alfabético"

    def test_carpeta_ordena_por_nombre_y_filtra_lo_que_no_es_imagen(self, tmp_path):
        _png(tmp_path, "b.png")
        _png(tmp_path, "a.png")
        (tmp_path / "notas.txt").write_text("x", encoding="utf-8")
        args = type("A", (), {"lista": None, "paginas": None, "carpeta": tmp_path})()
        nombres = [p.name for p in reunir_paginas(args)]
        assert nombres == ["a.png", "b.png"]

    def test_sin_paginas_no_escribe_nada(self, tmp_path):
        with pytest.raises(SystemExit):
            consolidar([], tmp_path / "s.pdf")
        assert not (tmp_path / "s.pdf").exists()

    def test_un_archivo_que_no_esta_se_avisa_antes_de_empezar(self, tmp_path, capsys):
        with pytest.raises(SystemExit):
            consolidar([tmp_path / "no_existe.png"], tmp_path / "s.pdf")
        assert "no existen" in capsys.readouterr().err


class TestLaLineaDeComandos:
    def test_le_pone_pdf_si_falta_la_extension(self, tmp_path):
        p = _png(tmp_path, "HUS1_cierre.png")
        main(["--paginas", str(p), "--salida", str(tmp_path / "sin_extension")])
        assert (tmp_path / "sin_extension.pdf").is_file()

    def test_exige_una_fuente(self):
        with pytest.raises(SystemExit):
            main(["--salida", "x.pdf"])


class TestDejarFueraLosFoliosAjenos:
    """17-09-2026. En la carpeta del GI-33-5487-2026 aparecieron 42
    pantallazos de otros paquetes: el filtro que los recogió miró la fecha y
    no el lote. Un expediente que puede ir a conciliación no puede llevar
    folios de facturas ajenas firmados con un GI que no es el suyo."""

    def test_saca_las_facturas_de_la_lista(self, tmp_path, capsys):
        from evidencias_a_pdf import main

        car = tmp_path / "png"
        for n in ("HUS0000547990", "HUS525129", "HUS0000548005"):
            _png(car, f"{n}_cierre.png")
        fuera = tmp_path / "ajenas.txt"
        fuera.write_text("HUS525129\n", encoding="utf-8")
        out = tmp_path / "s.pdf"
        main(
            [
                "--carpeta",
                str(car),
                "--salida",
                str(out),
                "--excluir",
                str(fuera),
                "--gi",
                "GI-33-5487-2026",
            ]
        )
        salida = capsys.readouterr().out
        assert "Se dejaron FUERA 1 folios" in salida
        # 2 folios + carátula
        assert _paginas_del_pdf(out) == 3

    def test_los_ceros_de_adelante_no_la_dejan_pasar(self, tmp_path, capsys):
        """El pantallazo se llama HUS525129 y la lista puede decir
        HUS0000525129: es la misma factura."""
        from evidencias_a_pdf import main

        car = tmp_path / "png"
        _png(car, "HUS525129_cierre.png")
        _png(car, "HUS0000547990_cierre.png")
        fuera = tmp_path / "ajenas.txt"
        fuera.write_text("HUS0000525129\n", encoding="utf-8")
        main(["--carpeta", str(car), "--salida", str(tmp_path / "s.pdf"), "--excluir", str(fuera)])
        assert "Se dejaron FUERA 1 folios" in capsys.readouterr().out

    def test_avisa_cuando_la_lista_no_saca_nada(self, tmp_path, capsys):
        from evidencias_a_pdf import main

        car = tmp_path / "png"
        _png(car, "HUS0000547990_cierre.png")
        fuera = tmp_path / "ajenas.txt"
        fuera.write_text("HUS999999\n", encoding="utf-8")
        main(["--carpeta", str(car), "--salida", str(tmp_path / "s.pdf"), "--excluir", str(fuera)])
        assert "ninguno de los que figuran en la lista" in capsys.readouterr().out


class TestUnirTramitesEnPDF:
    """`consolidar_pdfs()` (G-53, 23-11-2026): une PDF, uno por factura, con la carátula
    y el pie del GI-33-5738-2026. Nada de lo que traiga un PDF tumba el paquete."""

    @staticmethod
    def _tramite(ruta: Path, texto: str, **cifrado) -> Path:
        fitz = pytest.importorskip("pymupdf")
        doc = fitz.open()
        doc.new_page().insert_text((72, 72), texto)
        doc.save(str(ruta), **cifrado)
        doc.close()
        return ruta

    @staticmethod
    def _hojas(ruta: Path) -> list[str]:
        import pymupdf as fitz

        with fitz.open(str(ruta)) as doc:
            return [h.get_text() for h in doc]

    def test_el_que_pide_clave_queda_por_fuera_y_se_dice(self, tmp_path):
        """23-11-2026: un trámite con clave de apertura tumbaba el paquete entero
        («document closed or encrypted») y, con él, la copia del GI a Z:."""
        import pymupdf as fitz

        from evidencias_a_pdf import consolidar_pdfs

        normal = self._tramite(tmp_path / "HUS100.pdf", "tramite 100")
        con_clave = self._tramite(
            tmp_path / "HUS200.pdf",
            "tramite 200",
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw="clave",
            owner_pw="dueno",
        )
        salida = tmp_path / "GI-33-9999-2026_SOPORTES.pdf"
        hojas, dentro, danados = consolidar_pdfs(
            [("HUS100", normal), ("HUS200", con_clave)], salida, "GI-33-9999-2026"
        )
        assert (hojas, dentro) == (1, 1)
        assert danados == [(con_clave, "pide clave para abrirlo: quedó por fuera")]
        texto = self._hojas(salida)
        assert len(texto) == 2 and "tramite 100" in texto[1]
        assert "1 factura, 1 folio" in texto[0]

    def test_una_hoja_que_no_se_copia_deja_su_aviso_y_la_cuenta_no_se_corre(
        self, tmp_path, monkeypatch
    ):
        import pymupdf as fitz

        from evidencias_a_pdf import consolidar_pdfs

        a = self._tramite(tmp_path / "HUS100.pdf", "tramite 100")
        b = self._tramite(tmp_path / "HUS200.pdf", "tramite 200")
        original = fitz.Page.show_pdf_page
        llamadas = []

        def falla_la_primera(self, *args, **kw):
            llamadas.append(1)
            if len(llamadas) == 1:
                raise RuntimeError("hoja rota")
            return original(self, *args, **kw)

        monkeypatch.setattr(fitz.Page, "show_pdf_page", falla_la_primera)
        salida = tmp_path / "GI.pdf"
        hojas, dentro, danados = consolidar_pdfs(
            [("HUS100", a), ("HUS200", b)], salida, "GI-33-9999-2026"
        )
        assert (hojas, dentro) == (2, 2)
        assert len(danados) == 1 and "la hoja 1 no se pudo copiar (hoja rota)" in danados[0][1]
        texto = self._hojas(salida)
        assert "La hoja 1 del trámite de HUS100 no se pudo copiar aquí." in texto[1]
        assert "GI-33-9999-2026   ·   HUS100" in texto[1] and "Página 1 de 2" in texto[1]
        assert "tramite 200" in texto[2] and "Página 2 de 2" in texto[2]

    def test_el_pie_sale_bien_aunque_el_tramite_traiga_la_misma_letra(self, tmp_path):
        """23-11-2026: con un trámite hecho con PyMuPDF (su letra se llama «helv», como
        la del pie), el pie salía «GI · HUS…  PÆgina 1 de 1»: reusaba esa letra sin
        anotarla en la hoja. Ahora el pie se escribe antes de pegar la hoja."""
        from evidencias_a_pdf import consolidar_pdfs

        tramite = self._tramite(tmp_path / "HUS300.pdf", "tramite 300")
        salida = tmp_path / "GI.pdf"
        consolidar_pdfs([("HUS300", tramite)], salida, "GI-33-9999-2026")
        hoja = self._hojas(salida)[1]
        assert "GI-33-9999-2026   ·   HUS300" in hoja
        assert "Página 1 de 1" in hoja
        assert "tramite 300" in hoja
