"""El paso 2 de «Radicar facturas nuevas», como lo escribió Yesid el 17-11-2026.

Fue el primer recorrido con las carpetas de verdad. Al ver la pantalla, reescribió
la tarjeta del paso 2: «Armar paquete - Una carpeta por factura LISTA, con lo del
ZIP de: ("\\\\Prime\\radicacion_2026\\10. OCTUBRE 2026 - SOPORTES RADICACION" …) y
los soportes de: (las mismas carpetas de mes) en D:\\USUARIO
CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION\\<ENTIDAD>\\<fecha>. Primero, los
pilotos con la facturas falsas de todas las entidades».

Lo que cambia con eso:
- el ZIP de la factura se toma de su carpeta de Y: (el envío del ejemplo,
  ENV-237885, trae `HUS576677.zip` al lado de los soportes) y, solo si ahí no
  está, de net22;
- la carpeta de los paquetes es la que él escribió;
- los pilotos son de todas las entidades de la ficha, cada uno en la carpeta de
  su entidad, y salen marcados en la lista y en el paso 3.

Todo con carpetas inventadas en una carpeta temporal: ni Y:, ni net22, ni D:.
"""

from __future__ import annotations

import zipfile
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.services import armar_paquete as ap
from app.services import radicar_marcas as rm

NIT = "900006037"
HOY = date(2026, 11, 17)
DIA = "2026-11-17"


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    y = tmp_path / "Y"
    net22 = tmp_path / "net22"
    destino = tmp_path / "RADICACION"
    # Las carpetas de origen de la prueba (Y: y net22): ahí no se escribe.
    monkeypatch.setattr(ap, "_raices_de_origen", lambda raiz: [str(y), str(net22), raiz])
    return {"y": y, "net22": net22, "destino": destino}


def _envio(raiz: Path, numero: str) -> Path:
    """La carpeta de una factura en Y:, con la forma del envío del ejemplo."""
    c = (
        raiz
        / "11. NOVIEMBRE 2026 - SOPORTES RADICACION"
        / "ALIANZA MEDELLIN"
        / "KARIN"
        / "ENV-237885"
        / f"HUS{numero}"
    )
    c.mkdir(parents=True, exist_ok=True)
    return c


def _zip(ruta: Path, contenido: dict[str, str]) -> str:
    with zipfile.ZipFile(ruta, "w") as z:
        for nombre, texto in contenido.items():
            z.writestr(nombre, texto)
    return str(ruta)


def _suelto(carpeta: Path, nombre: str, texto: str) -> str:
    (carpeta / nombre).write_text(texto, encoding="utf-8")
    return str(carpeta / nombre)


def _electronico(numero: str, marca: str = "") -> dict[str, str]:
    return {
        f"ad0{NIT}0002600{numero}.xml": f"<AttachedDocument/>{marca}",
        f"HUS{numero}.pdf": f"%PDF factura{marca}",
        f"RIPS_{NIT}_HUS{numero}.json": "{}" + marca,
        f"RIPS_CUV_{NIT}_HUS{numero}.json": "{}" + marca,
    }


def _zip_net22(raiz: Path, numero: str, marca: str = " (de net22)") -> None:
    carpeta = raiz / "pdf" / "2026" / "11" / "05" / f"HUS{numero}"
    carpeta.mkdir(parents=True)
    _zip(carpeta / f"HUS{numero}.zip", _electronico(numero, marca))


def _fila(numero: str, archivos: list[str]) -> dict:
    return {
        "factura": f"HUS{numero}",
        "entidad": "ALIANZA MEDELLIN",
        "mes": "2026-11",
        "estado": "LISTA",
        "valor": 100000.0,
        "f_factura": "2026-11-05",
        "archivos": archivos,
    }


def _cifrar(ruta: str) -> None:
    """Marca como cifrado cada archivo de un ZIP (el bit 0 de sus banderas), que
    es lo que el motor mira antes de abrirlo: `zipfile` no escribe ZIP cifrados."""
    datos = bytearray(Path(ruta).read_bytes())
    for firma, salto in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        i = datos.find(firma)
        while i != -1:
            datos[i + salto] |= 0x1
            i = datos.find(firma, i + 4)
    Path(ruta).write_bytes(bytes(datos))


def _hojas(ruta) -> dict[str, list[list]]:
    libro = load_workbook(ruta, read_only=True)
    return {h.title: [list(f) for f in h.iter_rows(values_only=True)] for h in libro.worksheets}


class TestElZipSaleDeLaCarpetaDeY:
    def test_el_zip_de_y_va_primero_y_el_de_net22_ni_se_mira(self, entorno):
        c = _envio(entorno["y"], "576677")
        de_y = [
            _zip(
                c / "HUS576677.zip",
                _electronico("576677") | {f"HEV_{NIT}_HUS576677.pdf": "historia"},
            ),
            # El mismo soporte, suelto al lado del ZIP y adentro: queda uno.
            _suelto(c, f"HEV_{NIT}_HUS576677.pdf", "historia"),
            _suelto(c, f"EPI_{NIT}_HUS576677.pdf", "epicrisis"),
        ]
        _zip_net22(entorno["net22"], "576677")
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576677", de_y), dia, str(entorno["net22"]), {})
        carpeta = dia / "HUS576677"
        assert sorted(p.name for p in carpeta.iterdir()) == sorted(
            [*_electronico("576677"), f"HEV_{NIT}_HUS576677.pdf", f"EPI_{NIT}_HUS576677.pdf"]
        )
        # Lo de adentro es lo del ZIP de Y:, no lo de net22; y el ZIP no va de más.
        assert (carpeta / "HUS576677.pdf").read_text() == "%PDF factura"
        assert not (carpeta / "HUS576677.zip").exists()
        assert r["estado"] == "ARMADA" and r["zip_origen"] == "Y:"
        assert r["zips_de_y"] == ["HUS576677.zip"] and r["zip_net22"] is None
        assert {a["origen"] for a in r["archivos"]} == {"ZIP de Y:", "Y:"}
        assert any("igual al del ZIP de Y:; quedó uno" in n for n in r["notas"])

    def test_si_en_y_no_esta_el_zip_se_toma_el_de_net22_y_queda_anotado(self, entorno):
        c = _envio(entorno["y"], "576678")
        de_y = [_suelto(c, f"HEV_{NIT}_HUS576678.pdf", "historia")]
        _zip_net22(entorno["net22"], "576678")
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576678", de_y), dia, str(entorno["net22"]), {})
        assert r["estado"] == "ARMADA" and r["zip_origen"] == "net22"
        assert r["zip_net22"] == "HUS576678.zip" and r["zips_de_y"] == []
        assert (dia / "HUS576678" / "HUS576678.pdf").read_text() == "%PDF factura (de net22)"
        assert {a["origen"] for a in r["archivos"]} == {"ZIP de net22", "Y:"}

    def test_sin_zip_en_ninguna_parte_lo_dice_con_las_dos_carpetas(self, entorno):
        c = _envio(entorno["y"], "576679")
        de_y = [_suelto(c, f"HEV_{NIT}_HUS576679.pdf", "historia")]
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576679", de_y), dia, str(entorno["net22"]), {})
        assert r["estado"] == "REVISAR" and r["zip_origen"] is None
        assert r["faltantes"][0].startswith("no se encontró el ZIP")
        assert "ni en su carpeta de Y: ni en net22" in r["faltantes"][0]

    def test_un_zip_de_y_cifrado_no_se_abre_queda_tal_cual_y_se_busca_el_de_net22(self, entorno):
        """POSITIVA manda `encrypted_HUS….zip`: sin la clave no se puede sacar
        nada. No se pierde: queda en la carpeta, con REVISAR."""
        c = _envio(entorno["y"], "576680")
        cifrado = _zip(c / "encrypted_HUS576680.zip", _electronico("576680", " (cifrado)"))
        _cifrar(cifrado)
        _zip_net22(entorno["net22"], "576680")
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576680", [cifrado]), dia, str(entorno["net22"]), {})
        carpeta = dia / "HUS576680"
        assert (carpeta / "encrypted_HUS576680.zip").is_file()
        assert (carpeta / "HUS576680.pdf").read_text() == "%PDF factura (de net22)"
        assert r["estado"] == "REVISAR" and r["zip_origen"] == "net22"
        assert any(
            n.startswith("REVISAR: encrypted_HUS576680.zip (Y:) está cifrado") for n in r["notas"]
        )

    def test_un_zip_de_y_danado_tampoco_tumba_el_armado(self, entorno):
        c = _envio(entorno["y"], "576681")
        malo = _suelto(c, "HUS576681.zip", "esto no es un zip")
        de_y = [malo, _suelto(c, f"HEV_{NIT}_HUS576681.pdf", "historia")]
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576681", de_y), dia, str(entorno["net22"]), {})
        assert r["estado"] == "REVISAR"
        assert (dia / "HUS576681" / "HUS576681.zip").is_file()
        assert (dia / "HUS576681" / f"HEV_{NIT}_HUS576681.pdf").is_file()
        assert any("HUS576681.zip (Y:) no se pudo leer" in n for n in r["notas"])
        assert r["faltantes"][0].startswith("no se encontró el ZIP")

    def test_dos_zip_de_y_con_el_mismo_archivo_distinto_nunca_se_tapan(self, entorno):
        c = _envio(entorno["y"], "576682")
        de_y = [
            _zip(c / f"{NIT}_HUS576682.zip", {"HUS576682.pdf": "una versión"}),
            _zip(c / "HUS576682.zip", {"HUS576682.pdf": "otra versión", "igual.txt": "x"}),
            _zip(c / "ZZ_HUS576682.zip", {"igual.txt": "x"}),
        ]
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576682", de_y), dia, "", {})
        carpeta = dia / "HUS576682"
        assert {p.name: p.read_text() for p in carpeta.iterdir()} == {
            "HUS576682.pdf": "una versión",
            "HUS576682__de_Y.pdf": "otra versión",
            "igual.txt": "x",
        }
        assert r["estado"] == "REVISAR"
        assert any("viene en dos ZIP de la factura con distinto contenido" in n for n in r["notas"])
        assert any("igual al de otro ZIP de la factura; quedó uno" in n for n in r["notas"])

    def test_con_el_zip_de_y_lo_electronico_suelto_con_otro_nombre_si_entra(self, entorno):
        """Con el ZIP de net22 manda la copia del sistema de Facturación y lo
        electrónico suelto de Y: no se copia (04-11-2026). Con el ZIP de Y: no se
        puede decir cuál manda: lo suelto entra, y lo que se llame igual y sea
        distinto queda dos veces, con REVISAR."""
        c = _envio(entorno["y"], "576683")
        de_y = [
            _zip(c / "HUS576683.zip", _electronico("576683")),
            _suelto(c, "FEV_HUS576683.xml", "<Invoice/>"),
            _suelto(c, f"RIPS_{NIT}_HUS576683.json", '{"otro": 1}'),
        ]
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        r = ap.armar_factura(_fila("576683", de_y), dia, "", {})
        carpeta = dia / "HUS576683"
        assert (carpeta / "FEV_HUS576683.xml").is_file()
        assert (carpeta / f"RIPS_{NIT}_HUS576683__de_Y.json").read_text() == '{"otro": 1}'
        assert r["estado"] == "REVISAR"
        assert any("viene en el ZIP de Y: y suelto en Y:" in n for n in r["notas"])
        assert not any("no se copió" in n for n in r["notas"])

    def test_la_lista_dice_de_donde_salio_el_zip_de_cada_factura(self, entorno):
        c = _envio(entorno["y"], "576677")
        de_y = [_zip(c / "HUS576677.zip", _electronico("576677"))]
        _zip_net22(entorno["net22"], "576678")
        dia = entorno["destino"] / "ALIANZA MEDELLIN" / DIA
        hechos = [
            ap.armar_factura(_fila("576677", de_y), dia, str(entorno["net22"]), {}),
            ap.armar_factura(_fila("576678", []), dia, str(entorno["net22"]), {}),
            ap.armar_factura(_fila("576679", []), dia, str(entorno["net22"]), {}),
        ]
        hojas = _hojas(ap.escribir_lista(dia, "ALIANZA MEDELLIN", "", hechos))
        cabeza = hojas["LISTA"][2]
        zip_de, del_zip = cabeza.index("El ZIP salió de"), cabeza.index("Del ZIP")
        filas = {f[1]: f for f in hojas["LISTA"][3:]}
        assert (filas["HUS576677"][zip_de], filas["HUS576677"][del_zip]) == ("Y:", 4)
        assert (filas["HUS576678"][zip_de], filas["HUS576678"][del_zip]) == ("net22", 4)
        assert (filas["HUS576679"][zip_de] or "", filas["HUS576679"][del_zip]) == ("", 0)
        origenes = {(f[0], f[2]) for f in hojas["ARCHIVOS"][1:]}
        assert ("HUS576677", "ZIP de Y:") in origenes and ("HUS576678", "ZIP de net22") in origenes

    def test_un_paquete_armado_antes_tambien_dice_de_donde_salio_su_zip(self):
        viejo = {"archivos": [{"nombre": "x.pdf", "origen": "ZIP de net22"}]}
        assert ap._de_donde_el_zip(viejo) == "net22"
        assert ap._de_donde_el_zip({"archivos": [{"nombre": "x.pdf", "origen": "Y:"}]}) == ""


class TestLaCarpetaDeLosPaquetes:
    def test_la_ruta_mas_larga_cabe_en_lo_que_windows_acepta(self):
        """Con la carpeta de RF-10 la lista del nombre más largo de la ficha medía
        252 letras; con la del 17-11, diez más: pasaba de las 260 de Windows."""
        larga = max(ap.entidades_de_la_ficha(), key=len)
        assert len(larga) >= 75
        dia = Path(ap.RUTA_DEFECTO.replace("\\", "/")) / ap.sanitizar(larga) / DIA
        corto = ap.sanitizar(ap.sanitizar(larga)[: ap.TOPE_NOMBRE_EN_LA_LISTA])
        lista = f"{ap.PREFIJO_LISTA}{corto}_{DIA}.tmp.xlsx".replace(" ", "_")
        assert len(str(dia / lista)) < 250
        soporte = f"RIPS_CUV_{NIT}_HUS9999999.json"
        assert len(str(dia / "HUS9999999.armando" / soporte)) < 250

    def test_la_lista_de_un_nombre_largo_se_guarda_y_se_encuentra(self, entorno):
        larga = max(ap.entidades_de_la_ficha(), key=len)
        dia = entorno["destino"] / ap.sanitizar(larga) / DIA
        hecho = ap.armar_factura(_fila("576679", []) | {"entidad": larga}, dia, "", {})
        ruta = ap.escribir_lista(dia, larga, "", [hecho])
        assert len(ruta.name) < 85 and ruta.name.endswith(f"_{DIA}.xlsx")
        assert ap.lista_de(larga, entorno["destino"]) == ruta


class TestLosPilotosDeTodasLasEntidades:
    def test_un_piloto_por_cada_entidad_de_la_ficha_en_su_carpeta(self, entorno):
        entidades = ap.entidades_de_la_ficha()
        r = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY)
        assert r["pilotos"] == r["entidades"] == len(entidades) > 100
        assert r["fallidas"] == [] and r["para_revisar"] == 0
        assert r["carpeta"] == str(entorno["destino"]) and r["fecha"] == DIA
        carpetas = {p.name for p in entorno["destino"].iterdir()}
        assert carpetas == {ap.sanitizar(e) for e in entidades}
        assert "PILOTO" not in carpetas  # ya no hay una carpeta aparte
        numeros = ap.numeros_de_piloto(entidades)
        for entidad in ("MUTUAL SER", "COOSALUD ENTIDAD PROMOTORA DE SALUD S.A."):
            factura = numeros[entidad]
            dia = entorno["destino"] / ap.sanitizar(entidad) / DIA
            assert sorted(p.name for p in (dia / factura).iterdir()) == sorted(
                [
                    f"ad0{NIT}000260{factura[3:]}.xml",
                    f"{factura}.pdf",
                    f"PDX_{NIT}_{factura}.pdf",
                    f"RIPS_{NIT}_{factura}.json",
                    f"RIPS_CUV_{NIT}_{factura}.json",
                    f"HEV_{NIT}_{factura}.pdf",
                    f"EPI_{NIT}_{factura}.pdf",
                ]
            )
            leame = (dia / "LEAME_PILOTO.txt").read_text(encoding="utf-8")
            assert "FACTURA FALSA" in leame and factura in leame and entidad in leame
            assert "No se radica ante ninguna entidad" in leame

    def test_todas_las_entidades_son_las_de_la_ficha_una_vez_cada_una(self):
        from app.services.radicacion_entidades import _ficha

        entidades = ap.entidades_de_la_ficha()
        assert len(entidades) == len({ap.clave_carpeta(e) for e in entidades})
        assert {ap.clave_carpeta(f["nombre"]) for f in _ficha() if f["nombre"].strip()} == {
            ap.clave_carpeta(e) for e in entidades
        }

    def test_cada_entidad_tiene_su_propia_factura_falsa_y_no_cambia(self):
        entidades = ap.entidades_de_la_ficha()
        numeros = ap.numeros_de_piloto(entidades)
        assert len(set(numeros.values())) == len(entidades)
        assert all(
            n.startswith("HUS99") and len(n) == 10 and n[3:].isdigit() for n in numeros.values()
        )
        # La de una entidad no depende de cuáles otras haya ni del orden.
        sola = ap.numeros_de_piloto(["MUTUAL SER"])
        assert sola["MUTUAL SER"] == numeros["MUTUAL SER"]
        al_reves = ap.numeros_de_piloto(reversed(entidades))
        assert al_reves == numeros
        # Ninguna se puede confundir con una factura de verdad (van por las 570.000).
        assert all(int(n[3:]) >= 9_900_000 for n in numeros.values())

    def test_el_piloto_se_arma_con_el_zip_de_su_carpeta_de_y(self, entorno):
        r = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY, entidades=["MUTUAL SER"])
        factura = r["ejemplo"]["factura"]
        anotado = ap.leer_manifiesto(entorno["destino"] / "MUTUAL SER" / DIA, factura)
        assert anotado["piloto"] is True and anotado["zip_origen"] == "Y:"
        assert anotado["zips_de_y"] == [f"{factura}.zip"]

    def test_la_lista_de_solo_pilotos_lo_dice_en_el_titulo_y_en_la_fila(self, entorno):
        r = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY, entidades=["MUTUAL SER"])
        dia = entorno["destino"] / "MUTUAL SER" / DIA
        hojas = _hojas(ap.lista_de("MUTUAL SER", entorno["destino"]))
        assert hojas["LISTA"][0][0].startswith("PILOTO — FACTURA FALSA, NO SE RADICA")
        cabeza = hojas["LISTA"][2]
        fila = hojas["LISTA"][3]
        assert fila[1] == r["ejemplo"]["factura"] and fila[cabeza.index("Estado")] == "PILOTO"
        assert fila[cabeza.index("Qué mirar")].startswith("FACTURA FALSA DEL PILOTO")
        assert any("PILOTO" in str(f[0]) for f in hojas["LEAME"])
        assert dia.is_dir()

    def test_el_piloto_no_toca_los_paquetes_de_verdad_del_mismo_dia(self, entorno):
        dia = entorno["destino"] / "MUTUAL SER" / DIA
        _zip_net22(entorno["net22"], "576678")
        de_verdad = ap.armar_factura(
            _fila("576678", []) | {"entidad": "MUTUAL SER"}, dia, str(entorno["net22"]), {}
        )
        ap.escribir_lista(dia, "MUTUAL SER", "", [de_verdad])
        r = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY, entidades=["MUTUAL SER"])
        falsa = r["ejemplo"]["factura"]
        assert (dia / "HUS576678" / "HUS576678.pdf").is_file()
        hojas = _hojas(ap.lista_de("MUTUAL SER", entorno["destino"]))
        # La lista del día trae las dos, y ya no dice «PILOTO» en el título.
        assert hojas["LISTA"][0][0].startswith("Lista para radicar · MUTUAL SER")
        estado = hojas["LISTA"][2].index("Estado")
        assert {f[1]: f[estado] for f in hojas["LISTA"][3:]} == {
            "HUS576678": "ARMADA",
            falsa: "PILOTO",
        }
        # Y al revés: armar de verdad después del piloto no lo borra ni lo esconde.
        _zip_net22(entorno["net22"] / "otra", "576679")
        ap.armar_factura(
            _fila("576679", []) | {"entidad": "MUTUAL SER"},
            dia,
            str(entorno["net22"] / "otra"),
            {},
        )
        assert (dia / falsa).is_dir()

    def test_los_pilotos_no_se_arman_dentro_de_y(self, entorno):
        with pytest.raises(ValueError):
            ap.armar_pilotos(destino=entorno["y"] / "RADICACION", hoy=HOY, entidades=["X"])
        assert not (entorno["y"] / "RADICACION").exists()

    def test_si_una_entidad_falla_las_demas_se_arman_y_se_dice_cual(self, entorno, monkeypatch):
        real = ap.armar_factura

        def a_veces(fila, *a, **k):
            if fila["entidad"] == "MALA":
                raise OSError(13, "Acceso denegado")
            return real(fila, *a, **k)

        monkeypatch.setattr(ap, "armar_factura", a_veces)
        r = ap.armar_pilotos(destino=entorno["destino"], hoy=HOY, entidades=["BUENA", "MALA"])
        assert r["pilotos"] == 1 and r["entidades"] == 2
        assert r["fallidas"] == [{"entidad": "MALA", "motivo": "Acceso denegado"}]


@pytest.fixture
def db():
    eng = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(eng)
    sesion = sessionmaker(bind=eng)()
    yield sesion
    sesion.close()


class TestElPilotoEnElPaso3:
    """«nos servirá para medir bien el flujo» (RF-04). Hasta el 17-11-2026 el
    piloto quedaba en una carpeta aparte que el paso 3 no miraba: no se podía
    probar la marca sin una factura de verdad."""

    def test_sale_entre_los_paquetes_de_su_entidad_con_su_marca_de_piloto(self, entorno, db):
        base = entorno["destino"]
        r = ap.armar_pilotos(destino=base, hoy=HOY, entidades=["MUTUAL SER", "COOSALUD"])
        _zip_net22(entorno["net22"], "576678")
        ap.armar_factura(
            _fila("576678", []) | {"entidad": "MUTUAL SER"},
            base / "MUTUAL SER" / DIA,
            str(entorno["net22"]),
            {},
        )
        assert r["pilotos"] == 2
        v = rm.vista(db, "MUTUAL SER", contenido={}, base=base)
        por_factura = {f["factura"]: f for f in v["filas"]}
        falsa = ap.numeros_de_piloto(["MUTUAL SER"])["MUTUAL SER"]
        assert set(por_factura) == {"HUS576678", falsa}
        assert por_factura[falsa]["piloto"] is True and por_factura["HUS576678"]["piloto"] is False
        assert v["totales"]["paquetes"] == 2 and v["totales"]["pilotos"] == 1

    def test_se_puede_marcar_y_el_de_otra_entidad_no_choca(self, entorno, db):
        base = entorno["destino"]
        ap.armar_pilotos(destino=base, hoy=HOY, entidades=["MUTUAL SER", "COOSALUD"])
        numeros = ap.numeros_de_piloto(["MUTUAL SER", "COOSALUD"])
        for entidad in ("MUTUAL SER", "COOSALUD"):
            hecho = rm.marcar(
                db,
                entidad,
                [numeros[entidad]],
                HOY,
                radicado="PRUEBA-1",
                quien="yesid",
                hoy=HOY,
                base=base,
                contenido={},
            )
            assert hecho["marcadas"] == [numeros[entidad]], hecho
        v = rm.vista(db, "COOSALUD", contenido={}, base=base)
        assert v["filas"][0]["situacion"] == rm.MARCADA and v["filas"][0]["piloto"] is True
        # La de una entidad no se puede marcar en la carpeta de otra.
        otra = rm.marcar(
            db, "COOSALUD", [numeros["MUTUAL SER"]], HOY, hoy=HOY, base=base, contenido={}
        )
        assert otra["marcadas"] == [] and otra["rechazadas"]

    def test_la_carpeta_piloto_de_antes_se_sigue_sin_mirar(self, entorno, db):
        base = entorno["destino"]
        viejo = base / "PILOTO" / "COOSALUD" / "2026-11-04"
        (viejo / "HUS9999999").mkdir(parents=True)
        (viejo / ap.CARPETA_DEL_MOTOR).mkdir()
        (viejo / ap.CARPETA_DEL_MOTOR / "HUS9999999.json").write_text(
            '{"factura": "HUS9999999", "estado": "ARMADA", "archivos": []}', encoding="utf-8"
        )
        assert rm.paquetes_armados("PILOTO", base) == []
        assert rm.paquetes_armados("COOSALUD", base) == []
