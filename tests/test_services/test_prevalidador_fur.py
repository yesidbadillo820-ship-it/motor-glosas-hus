"""La revisión del FUR y del FUR de servicios antes de subirlos al ADRES (09-12-2026).

Yesid, 09-12-2026: «si hagalo porque no encontre esa pantalla de prevalidador». Estas
pruebas fijan cada regla de `app/services/prevalidador_fur.py`, que sale de algo que se
puede mostrar: las plantillas que subió Yesid el 07-12-2026, las fechas, las cuentas, la
tabla oficial CUPS→SOAT (AD-30) y el RIPS de la factura. Y fijan lo que dice que NO
revisa: los valores permitidos de cada campo del FUR.

Las facturas, los nombres y los documentos de este archivo son inventados.
"""

from __future__ import annotations

import io
import json
import sys
from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.services import prevalidador_fur as pf

RAIZ = Path(__file__).resolve().parents[2]
HOY = date(2026, 12, 9)
FACTURA = "HUS999001"
NIT = "900006037"


def _fila_fur(**cambios) -> dict:
    datos = {t: None for t in pf.TITULOS_FUR}
    datos.update(
        NIT_PRESTADOR=NIT,
        NUM_FACTURA=FACTURA,
        Tipo_documento_identidad_victima="CC",
        Numero_documento_identidad_victima="1000000001",
        Primer_nombre_victima="NOMBRE",
        Primer_apellido_victima="DE PRUEBA",
        Naturaleza_del_evento="01",
        Condicion_victima="01",
        Fecha_de_ocurrencia_evento="2026-07-08",
        Zona_de_ocurrencia_evento="02",
    )
    datos.update(cambios)
    return datos


def _fila_ser(**cambios) -> dict:
    datos = {
        "NUM_FACTURA": FACTURA,
        "NIT_PRESTADOR": NIT,
        "Tipo_de_servicio": "2",
        "Codigo_general_del_procedimiento_quirurgico": None,
        "Consecutivo_procedimiento_quirurgico": None,
        "Codigo_del_servicio": "29112",
        "Codificacion_CUPS": "931001",
        "Descripcion_del_servicio_o_elemento_reclamado": "TERAPIA FÍSICA INTEGRAL",
        "Cantidad_de_servicios": "1",
        "Valor_unitario_facturado": "35100",
        "Valor_unitario_reclamado": "35100",
        "Valor_total_facturado": "35100",
        "Valor_total_reclamado": "35100",
    }
    datos.update(cambios)
    return datos


def _excel(titulos, filas, hoja: str, otra_hoja: bool = False) -> bytes:
    libro = Workbook()
    h = libro.active
    h.title = hoja
    h.append(list(titulos))
    for f in filas:
        h.append([None] if f is None else [f.get(t) for t in titulos])
    if otra_hoja:
        libro.create_sheet("INFO")
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _fur(*filas, titulos=pf.TITULOS_FUR, hoja=pf.HOJA_FUR, **kw) -> bytes:
    return _excel(titulos, filas or (_fila_fur(),), hoja, **kw)


def _ser(*filas, titulos=pf.TITULOS_SER, hoja=pf.HOJA_SER, **kw) -> bytes:
    return _excel(titulos, filas or (_fila_ser(),), hoja, **kw)


def _revisar(fur=None, ser=None, **kw) -> pf.Revision:
    kw.setdefault("cruzar_rips", False)
    return pf.revisar(fur, ser, hoy=HOY, **kw)


def _ques(hallazgos) -> str:
    return " | ".join(f"{h.nivel}:{h.donde}:{h.que}" for h in hallazgos)


class TestComoLaPlantilla:
    def test_las_plantillas_bien_llenas_no_tienen_reparos(self):
        r = _revisar(_fur(), _ser(*[_fila_ser() for _ in range(3)]))
        assert (r.veredicto, r.errores, r.avisos) == (pf.SIN_REPAROS, 0, 0), _ques(
            r.fur + r.ser + r.cruce
        )
        assert (r.factura, r.servicios, r.valor) == (FACTURA, 3, 105_300)
        assert any("diccionario oficial del FUR" in x for x in r.no_revisado)

    def test_el_titulo_con_tilde_es_un_error_y_lo_dice(self):
        titulos = list(pf.TITULOS_SER)
        titulos[7] = "Descripción_del_servicio_o_elemento_reclamado"
        r = _revisar(ser=_ser(titulos=titulos))
        (h,) = [h for h in r.ser if h.donde == "Título de la columna H"]
        assert h.nivel == pf.ERROR and "cambian las tildes" in h.que

    def test_falta_y_sobra_una_columna(self):
        faltando = _revisar(ser=_ser(titulos=pf.TITULOS_SER[:-1]))
        assert "Falta «Valor_total_reclamado»" in _ques(faltando.ser)
        sobrando = _revisar(ser=_ser(titulos=(*pf.TITULOS_SER, "OTRA")))
        assert "Sobra la columna «OTRA»" in _ques(sobrando.ser)

    def test_otra_hoja_u_hojas_de_mas_son_avisos(self):
        r = _revisar(ser=_ser(hoja="FUR_SERVICIOS", otra_hoja=True))
        assert r.errores == 0
        assert "en la plantilla del FUR de servicios, «Hoja»" in _ques(r.ser)
        assert "Trae 2 hojas" in _ques(r.ser)

    def test_renglon_vacio_en_medio_y_archivo_sin_datos(self):
        r = _revisar(ser=_ser(_fila_ser(), None, _fila_ser()))
        assert "Fila 3" in _ques(r.ser) and r.errores == 1
        assert "No trae ningún renglón de datos" in _ques(
            _revisar(ser=_excel(pf.TITULOS_SER, [], "Hoja")).ser
        )

    def test_el_numero_guardado_como_numero_es_un_aviso(self):
        r = _revisar(fur=_fur(_fila_fur(Naturaleza_del_evento=1)))
        (h,) = [h for h in r.fur if h.donde.startswith("Naturaleza_del_evento")]
        assert h.nivel == pf.AVISO and "ceros a la izquierda" in h.como


class TestElFur:
    def test_las_fechas(self):
        r = _revisar(
            fur=_fur(
                _fila_fur(
                    Fecha_de_ocurrencia_evento="2027-01-05",
                    Fecha_de_aceptacion="no sé",
                    Fecha_de_inicio_de_vigencia_de_la_poliza="15/03/2026",
                )
            )
        )
        texto = _ques(r.fur)
        assert (
            "ERROR:Fecha_de_ocurrencia_evento (fila 2):La fecha 05/01/2027 es del futuro." in texto
        )
        assert "ERROR:Fecha_de_aceptacion (fila 2):«no sé» no es una fecha." in texto
        assert "AVISO:Fecha_de_inicio_de_vigencia_de_la_poliza (fila 2)" in texto

    def test_la_vigencia_de_la_poliza(self):
        al_reves = _revisar(
            fur=_fur(
                _fila_fur(
                    Fecha_de_inicio_de_vigencia_de_la_poliza="2026-06-01",
                    Fecha_final_de_vigencia_de_la_poliza="2025-06-01",
                )
            )
        )
        assert "termina antes" in _ques(al_reves.fur) and al_reves.errores == 1
        fuera = _revisar(
            fur=_fur(
                _fila_fur(
                    Fecha_de_inicio_de_vigencia_de_la_poliza="2026-08-01",
                    Fecha_final_de_vigencia_de_la_poliza="2027-07-31",
                )
            )
        )
        assert "fuera de la vigencia" in _ques(fuera.fur) and fuera.errores == 0

    def test_la_hora_y_la_factura(self):
        r = _revisar(fur=_fur(_fila_fur(Hora_aceptacion="25:10", NUM_FACTURA=None)))
        texto = _ques(r.fur)
        assert "«25:10» no es una hora." in texto
        assert "ERROR:NUM_FACTURA (fila 2):Está vacío" in texto
        assert _revisar(fur=_fur(_fila_fur(Hora_aceptacion="08:45"))).errores == 0


class TestElDeServicios:
    def test_la_cuenta_y_lo_reclamado(self):
        r = _revisar(
            ser=_ser(
                _fila_ser(Cantidad_de_servicios="2"),
                _fila_ser(Valor_unitario_reclamado="40000", Valor_total_reclamado="40000"),
            )
        )
        texto = _ques(r.ser)
        assert "Valor_total_facturado (fila 2):No da la cuenta" in texto
        assert (
            "Valor_unitario_reclamado (fila 3):Es mayor que el Valor_unitario_facturado." in texto
        )

    def test_el_codigo_soat_es_el_de_la_tabla_oficial(self):
        r = _revisar(
            ser=_ser(
                _fila_ser(Codigo_del_servicio="85000000"),
                _fila_ser(Codigo_del_servicio=None),
                # Varios SOAT en la tabla: vale cualquiera de ellos.
                _fila_ser(Codificacion_CUPS="012403", Codigo_del_servicio="1102"),
                # Un CUPS que no está en la tabla: no se puede comprobar.
                _fila_ser(Codificacion_CUPS="999999", Codigo_del_servicio="12345"),
            )
        )
        texto = _ques(r.ser)
        assert (
            "Codigo_del_servicio (fila 2):Dice 85000000; para el CUPS 931001 la tabla oficial CUPS→SOAT da 29112 (AD-30)."
            in texto
        )
        assert "Codigo_del_servicio (fila 3):Está vacío; para el CUPS 931001" in texto
        assert "fila 4" not in texto
        assert "AVISO:Codigo_del_servicio (fila 5):El CUPS 999999 no está en la tabla" in texto

    def test_los_hallazgos_iguales_van_juntos(self):
        r = _revisar(
            ser=_ser(
                *[_fila_ser(Descripcion_del_servicio_o_elemento_reclamado=None) for _ in range(20)]
            )
        )
        (h,) = r.ser
        assert (h.donde, h.nivel) == (
            "Descripcion_del_servicio_o_elemento_reclamado (filas 2 a 21)",
            pf.AVISO,
        )

    def test_una_sola_factura_por_archivo(self):
        r = _revisar(ser=_ser(_fila_ser(), _fila_ser(NUM_FACTURA="HUS999002")))
        assert "Trae 2 facturas distintas" in _ques(r.ser)


class TestLosCruces:
    def test_el_fur_y_el_de_servicios_de_facturas_distintas(self):
        r = _revisar(_fur(_fila_fur(NUM_FACTURA="HUS999009")), _ser())
        assert "El FUR es de HUS999009 y el de servicios, de HUS999001." in _ques(r.cruce)

    @staticmethod
    def _servidor(raiz: Path, valores: list[float]) -> None:
        carpeta = raiz / "202611" / "FACTURAS_SALUD" / FACTURA / "RIPS"
        carpeta.mkdir(parents=True)
        procedimientos = [{"codProcedimiento": "931001", "vrServicio": v} for v in valores]
        datos = {
            "numFactura": FACTURA,
            "usuarios": [{"servicios": {"procedimientos": procedimientos}}],
        }
        (carpeta / f"Rips_{FACTURA}.json").write_text(json.dumps(datos), encoding="utf-8")

    def test_lo_facturado_suma_lo_mismo_que_el_rips(self, tmp_path):
        self._servidor(tmp_path, [35100.0] * 3)
        r = _revisar(
            ser=_ser(*[_fila_ser() for _ in range(3)]), cruzar_rips=True, raiz_net22=str(tmp_path)
        )
        assert r.veredicto == pf.SIN_REPAROS, _ques(r.cruce)
        assert any("sume lo mismo que el RIPS de HUS999001" in x for x in r.revisado)

    def test_si_no_suma_lo_mismo_es_un_error(self, tmp_path):
        self._servidor(tmp_path, [35100.0] * 4)
        r = _revisar(
            ser=_ser(*[_fila_ser() for _ in range(3)]), cruzar_rips=True, raiz_net22=str(tmp_path)
        )
        texto = _ques(r.cruce)
        assert "El de servicios suma $105.300 y el RIPS de HUS999001 suma $140.400." in texto
        assert "AVISO:Servicios:El de servicios trae 3 filas y el RIPS, 4 servicios." in texto

    def test_sin_el_servidor_lo_dice(self, tmp_path):
        r = _revisar(ser=_ser(), cruzar_rips=True, raiz_net22=str(tmp_path / "no_existe"))
        assert any(
            x.startswith("El cruce con el RIPS: No se puede llegar al servidor")
            for x in r.no_revisado
        )


class TestLoQueNoSePuedeRevisar:
    def test_ningun_archivo(self):
        with pytest.raises(pf.ArchivoMalo, match="Suba el FUR"):
            pf.revisar(None, None)

    @pytest.mark.parametrize("contenido", [b"", b"esto no es un excel", b"PK\x03\x04roto"])
    def test_lo_que_no_es_un_excel(self, contenido):
        with pytest.raises(pf.ArchivoMalo, match="«servicios.xlsx»"):
            pf.revisar(None, contenido, nombre_ser="servicios.xlsx")


class TestConElRobot:
    """El robot del FUR de servicios y esta revisión hablan de la misma plantilla."""

    @staticmethod
    def _robot():
        sys.path.insert(0, str(RAIZ / "tools" / "adres"))
        import generar_fur_servicios as gfs

        return gfs

    def test_los_mismos_titulos(self):
        assert [n for n, _auto in self._robot().COLUMNAS] == list(pf.TITULOS_SER)

    def test_el_excel_del_robot_pasa_la_revision(self, tmp_path):
        gfs = self._robot()
        linea = {
            "num_factura": FACTURA,
            "nit_prestador": NIT,
            "tipo_rips": "procedimientos",
            "tipo_servicio_fur": "2",
            "cod_servicio": "29112",
            "cups": "931001",
            "descripcion": "TERAPIA FÍSICA INTEGRAL",
            "cantidad": "1",
            "vr_unitario": "35100",
            "vr_total": "35100",
        }
        ruta = tmp_path / "ser.xlsx"
        gfs.escribir_excel([gfs.fila_desde_linea(linea)] * 20, ruta)
        r = _revisar(ser=ruta.read_bytes())
        assert r.veredicto == pf.SIN_REPAROS, _ques(r.ser)
        assert (r.servicios, r.valor) == (20, 702_000)
