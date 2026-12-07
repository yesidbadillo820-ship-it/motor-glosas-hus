"""Pruebas del informe masivo de seguimientos SIIFA.

Cubren las dos fallas que aparecieron en la corrida real del auditor del
03-08-2026:

1. La consulta completa se cortó a mitad de camino (el servidor del
   Ministerio se sobrecargó) y el bot se conformó con lo poco que llevaba,
   en vez de completar el informe mes por mes.
2. Ese informe a medias se guardó ENCIMA del informe bueno de una corrida
   anterior, que se perdió sin aviso.
"""

from __future__ import annotations

import contextlib
import sys
from datetime import date
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from siifa_client import SiifaApiError  # noqa: E402

import siifa_reporte_seguimientos as rep  # noqa: E402


def _registro(id_: int, mes: int) -> dict:
    """Un seguimiento como lo devuelve la API de SIIFA."""
    return {
        "idSeguimientoFactura": id_,
        "tipoSeguimiento": "GLOSA",
        "valor": 100000,
        "fechaCreacion": f"2026-{mes:02d}-10T08:00:00",
        "factura": {
            "numeroFactura": f"HUS{500000 + id_}",
            "valorBruto": 250000,
            "emisor": {"nitEmisor": "890201235", "razonSocial": "ESE HUS"},
            "adquiriente": {"nitAdquiriente": "900156264", "razonSocial": "EPS DE PRUEBA"},
        },
    }


class ClienteFalso:
    """Imita a SiifaClient. `guion` decide qué hace cada consulta."""

    def __init__(self, guion):
        self._guion = guion
        self.consultas: list[tuple[str | None, str | None]] = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def nit_entidad(self):
        # El del HUS: el script comprueba que el token sea de la IPS pedida
        # antes de bajar nada, y por defecto se trabaja con el HUS.
        return "900006037"

    def login(self, usuario, password):
        return "token-de-prueba"

    def listar_seguimientos(self, **kw):
        ini = kw.get("fecha_creacion_inicio")
        fin = kw.get("fecha_creacion_final")
        self.consultas.append((ini, fin))
        yield from self._guion(ini, fin)


@pytest.fixture
def entorno(monkeypatch, tmp_path):
    """Deja listo el script para correr sin red ni credenciales reales.

    Las credenciales van por IPS (SIIFA_USER_HUS y compañía) desde que el
    auditor trabaja cuatro prestadores a la vez.
    """
    monkeypatch.setenv("SIIFA_USER_HUS", "USUARIO")
    monkeypatch.setenv("SIIFA_PASSWORD_HUS", "CLAVE")
    return tmp_path


def _correr(monkeypatch, cliente, salida: Path, extra: list[str] | None = None) -> None:
    monkeypatch.setattr(rep, "SiifaClient", lambda *a, **k: cliente)
    argv = ["siifa_reporte_seguimientos.py", "--salida", str(salida), "--desde", "2026-01-01"]
    argv += ["--hasta", "2026-03-31"]
    monkeypatch.setattr(sys, "argv", argv + (extra or []))
    rep.main()


def _filas_del_excel(ruta: Path) -> int:
    from openpyxl import load_workbook

    ws = load_workbook(ruta)["SEGUIMIENTOS"]
    return ws.max_row - 1  # menos el encabezado


def test_si_la_consulta_completa_se_corta_a_medias_sigue_mes_por_mes(monkeypatch, entorno):
    """La falla 1 de la corrida real.

    El servidor entrega un pedazo y después se cae. Antes, el bot guardaba
    ese pedazo y daba la corrida por terminada: el auditor se quedaba con 50
    de 2.597 registros. Ahora completa el informe mes por mes.
    """

    def guion(ini, fin):
        if ini == "2026-01-01" and fin == "2026-03-31":
            # Consulta de todo el rango: entrega 2 y se sobrecarga.
            yield _registro(1, 1)
            yield _registro(2, 1)
            raise SiifaApiError(500, "El servidor de SIIFA no alcanza a responder", None)
        # Mes por mes sí responde. Enero repite los 2 que ya habían bajado.
        mes = int(ini[5:7])
        if mes == 1:
            yield _registro(1, 1)
            yield _registro(2, 1)
            yield _registro(3, 1)
        elif mes == 2:
            yield _registro(4, 2)
        else:
            yield _registro(5, 3)

    cliente = ClienteFalso(guion)
    salida = entorno / "informe.xlsx"
    _correr(monkeypatch, cliente, salida)

    # El informe está completo y en el archivo que se pidió (no en un _PARCIAL).
    assert salida.exists()
    assert not (entorno / "informe_PARCIAL.xlsx").exists()
    # 5 registros distintos: los repetidos de enero se quitaron por id.
    assert _filas_del_excel(salida) == 5


def test_un_informe_incompleto_no_pisa_al_bueno(monkeypatch, entorno):
    """La falla 2 de la corrida real, que es la grave.

    El informe bueno (2.597 filas) se perdió porque una corrida fallida
    guardó 50 filas encima, en la misma ruta. Ahora el informe a medias se
    guarda al lado, con «_PARCIAL» en el nombre, y el bueno queda intacto.
    """
    salida = entorno / "informe.xlsx"
    salida.write_bytes(b"este es el informe bueno de la corrida anterior")
    antes = salida.read_bytes()

    def guion(ini, fin):
        if ini == "2026-01-01" and fin == "2026-03-31":
            yield _registro(1, 1)
            raise SiifaApiError(500, "sobrecargado", None)
        # Ni mes por mes responde: el informe no se puede completar.
        raise SiifaApiError(500, "sobrecargado", None)
        yield  # pragma: no cover  (hace de esto un generador)

    cliente = ClienteFalso(guion)
    _correr(monkeypatch, cliente, salida)

    # El bueno quedó tal cual: nadie lo tocó.
    assert salida.read_bytes() == antes
    # Lo bajado a medias quedó al lado, marcado.
    parcial = entorno / "informe_PARCIAL.xlsx"
    assert parcial.exists()
    assert _filas_del_excel(parcial) == 1


def test_dos_corridas_fallidas_no_se_pisan_entre_si(entorno):
    """Si ya hay un _PARCIAL, el siguiente se numera en vez de pisarlo."""
    pedido = entorno / "informe.xlsx"
    assert rep.ruta_para_informe_incompleto(pedido).name == "informe_PARCIAL.xlsx"

    (entorno / "informe_PARCIAL.xlsx").write_text("primera corrida fallida")
    assert rep.ruta_para_informe_incompleto(pedido).name == "informe_PARCIAL_2.xlsx"


def test_un_periodo_que_no_se_pudo_traer_deja_el_informe_marcado(monkeypatch, entorno):
    """Si un mes se pierde, el informe está incompleto aunque los otros
    hayan salido bien: tampoco puede pisar al bueno."""
    salida = entorno / "informe.xlsx"
    salida.write_text("informe bueno anterior")

    def guion(ini, fin):
        if ini == "2026-01-01" and fin == "2026-03-31":
            raise SiifaApiError(0, "sin respuesta", None)
            yield  # pragma: no cover
        mes = int(ini[5:7])
        if mes == 2:
            # Febrero no se puede traer ni partiéndolo en pedazos.
            raise SiifaApiError(500, "sobrecargado", None)
        yield _registro(mes, mes)

    cliente = ClienteFalso(guion)
    _correr(monkeypatch, cliente, salida)

    assert salida.read_text() == "informe bueno anterior"
    assert (entorno / "informe_PARCIAL.xlsx").exists()


def test_una_corrida_completa_si_reemplaza_al_informe_anterior(monkeypatch, entorno):
    """Lo normal: si la corrida sale entera, actualiza el archivo de siempre."""
    salida = entorno / "informe.xlsx"
    salida.write_text("informe viejo")

    def guion(ini, fin):
        yield _registro(1, 1)
        yield _registro(2, 2)

    cliente = ClienteFalso(guion)
    _correr(monkeypatch, cliente, salida)

    assert _filas_del_excel(salida) == 2
    assert not (entorno / "informe_PARCIAL.xlsx").exists()


def test_los_meses_del_rango_se_recorren_completos():
    """El barrido mes por mes cubre el rango sin dejar huecos ni solaparse."""
    tramos = rep._meses(date(2026, 1, 1), date(2026, 3, 31))
    assert tramos == [
        (date(2026, 1, 1), date(2026, 1, 31)),
        (date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 3, 31)),
    ]


def test_una_ruta_de_salida_que_no_sirve_se_avisa_antes_de_bajar_nada(tmp_path):
    """Bajar el informe toma minutos: la ruta se revisa primero.

    Pasó de verdad: se escribió un comando en vez de una carpeta, se bajaron
    los 2.598 seguimientos y todo se perdió al intentar guardarlos.
    """
    un_archivo = tmp_path / "no_soy_carpeta.txt"
    un_archivo.write_text("x", encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        rep.verificar_se_puede_guardar(un_archivo / "informe.xlsx")

    assert "no se va a poder guardar" in str(exc.value)


def test_una_ruta_buena_pasa_y_deja_la_carpeta_creada(tmp_path):
    destino = tmp_path / "SIIFA" / "informe_seguimientos.xlsx"

    rep.verificar_se_puede_guardar(destino)

    assert destino.parent.is_dir()
    assert not list(destino.parent.iterdir()), "no debe dejar basura"


def test_al_pasar_a_meses_tambien_se_achica_la_tanda(monkeypatch, entorno):
    """Si la consulta completa falló por peso, partirla en meses pero seguir
    pidiendo tandas de 1.000 es repetir el error a pedazos.

    Pasó el 13-08-2026 con Girón y Guane: la consulta completa se agotó por
    tiempo, el script pasó a meses conservando las tandas grandes y se atoró
    igual, mes tras mes.
    """
    tamanos: list[int] = []

    class ClienteQueSeAtora:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def nit_entidad(self):
            return "900006037"

        def login(self, *a):
            return "token"

        def listar_seguimientos(self, **kw):
            tamanos.append(kw.get("registros_por_pagina"))
            if kw.get("fecha_creacion_inicio") is None:
                raise SiifaApiError(0, "The read operation timed out")
            yield from ()

    salida = entorno / "informe.xlsx"
    monkeypatch.setattr(rep, "SiifaClient", lambda *a, **k: ClienteQueSeAtora())
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "x",
            "--salida",
            str(salida),
            "--pagina-tam",
            "1000",
            "--desde",
            "2026-01-01",
            "--hasta",
            "2026-02-28",
        ],
    )
    with contextlib.suppress(SystemExit):
        rep.main()

    assert tamanos[0] == 1000, "la primera consulta va con lo que pidió el auditor"
    assert all(t <= 200 for t in tamanos[1:]), (
        f"al pasar a meses siguió pidiendo tandas de {tamanos[1:]}"
    )


def test_ver_campos_muestra_lo_que_el_informe_no_recoge(monkeypatch, entorno, capsys):
    """El informe sólo guarda las columnas conocidas. Para saber si SIIFA ya
    trae, por ejemplo, la decisión final de la EPS sobre una subsanación, hay
    que ver el registro tal cual —y eso no debe dejar ningún archivo—."""
    registro = _registro(1, 9)
    registro["campoQueElInformeNoConoce"] = "DECISION FINAL"
    cliente = ClienteFalso(lambda ini, fin: iter([registro]))
    monkeypatch.setattr(rep, "SiifaClient", lambda *a, **k: cliente)
    argv = ["siifa_reporte_seguimientos.py", "--factura", "HUS500001", "--ver-campos"]
    monkeypatch.setattr(sys, "argv", argv)

    with pytest.raises(SystemExit) as fin:
        rep.main()

    assert fin.value.code == 0
    salida = capsys.readouterr().out
    assert "campoQueElInformeNoConoce" in salida
    assert "DECISION FINAL" in salida
    assert list(entorno.iterdir()) == []


def test_ver_campos_sin_factura_no_se_trae_todo(monkeypatch, entorno):
    monkeypatch.setattr(sys, "argv", ["siifa_reporte_seguimientos.py", "--ver-campos"])

    with pytest.raises(SystemExit) as fin:
        rep.main()

    assert "--factura" in str(fin.value.code)


class ClienteQueCuenta(ClienteFalso):
    """Como ClienteFalso, pero además dice cuántos hay en total en SIIFA."""

    def __init__(self, guion, total):
        super().__init__(guion)
        self._total = total

    def contar_seguimientos(self, **_filtros):
        return self._total


def _uno_por_mes(ini, fin):
    yield _registro(int(ini.replace("-", "")), int(ini[5:7]))


def _por_meses_sin_rango(monkeypatch, cliente, salida: Path) -> None:
    monkeypatch.setattr(rep, "SiifaClient", lambda *a, **k: cliente)
    argv = ["siifa_reporte_seguimientos.py", "--salida", str(salida), "--por-meses"]
    monkeypatch.setattr(sys, "argv", argv)
    rep.main()


def test_por_meses_llega_hasta_diciembre():
    """Lo formulado con fecha futura (748 glosas de SANITAS en Socorro, con
    día y mes invertidos) quedaba fuera de un recorrido que paraba en hoy+1."""
    assert rep._fin_por_defecto(date(2026, 9, 30)) == date(2026, 12, 31)


def test_por_meses_con_faltantes_queda_marcado_incompleto(monkeypatch, entorno):
    """Cada mes puede salir completo y aun así faltar lo que no cae en ninguno:
    si SIIFA dice que hay más de lo bajado, el informe es PARCIAL."""
    salida = entorno / "informe.xlsx"
    cliente = ClienteQueCuenta(_uno_por_mes, total=10_000)

    _por_meses_sin_rango(monkeypatch, cliente, salida)

    assert not salida.exists()
    assert (entorno / "informe_PARCIAL.xlsx").exists()


def test_por_meses_completo_se_guarda_con_su_nombre(monkeypatch, entorno):
    salida = entorno / "informe.xlsx"
    meses = len(rep._meses(date(2025, 1, 1), rep._fin_por_defecto()))
    cliente = ClienteQueCuenta(_uno_por_mes, total=meses)

    _por_meses_sin_rango(monkeypatch, cliente, salida)

    assert _filas_del_excel(salida) == meses
    assert not (entorno / "informe_PARCIAL.xlsx").exists()


# ── SIIFA que no contesta (14-10-2026, Socorro de enero a abril) ─────────────


def _sin_respuesta_nunca(ini, fin):
    raise SiifaApiError(0, "The read operation timed out")
    yield  # pragma: no cover


def test_si_siifa_no_contesta_nada_el_bot_para_pronto(monkeypatch, entorno):
    """El 14-10 SIIFA no contestó ni una consulta de Socorro, y el bot siguió
    partiendo cada mes en pedazos: 53 períodos fallidos y horas de pantalla
    (cada consulta caída gasta unos 3 minutos). Debe parar a las pocas."""
    cliente = ClienteFalso(_sin_respuesta_nunca)
    _correr(monkeypatch, cliente, entorno / "informe.xlsx", ["--por-meses"])

    assert len(cliente.consultas) == rep.SIN_RESPUESTA_SEGUIDAS


def test_al_parar_queda_anotado_todo_lo_que_falto():
    """Lo que ya salió se guarda, y lo que falta va desde el primer día sin
    respuesta hasta el final del rango, para repetir solo ese tramo."""

    def guion(ini, fin):
        if ini.startswith("2026-01"):
            yield _registro(1, 1)
            return
        raise SiifaApiError(0, "The read operation timed out")

    cliente = ClienteFalso(guion)
    filas, fallidos = [], []
    rep._bajar_por_meses(cliente, {}, date(2026, 1, 1), date(2026, 4, 30), filas, fallidos)

    assert len(filas) == 1
    # Febrero se parte hasta un pedazo de dos días que también se cae; con la
    # consulta siguiente se completa la racha y se para.
    assert fallidos == ["2026-02-01 a 2026-02-02", "2026-02-03 a 2026-04-30"]
    assert len(cliente.consultas) == 1 + rep.SIN_RESPUESTA_SEGUIDAS


def test_un_mes_pesado_que_sale_en_pedazos_no_hace_parar(monkeypatch, entorno):
    """Lo normal con un mes pesado: el mes, la mitad, el cuarto y el octavo se
    caen, y los pedazos de dos días sí salen. Eso no es SIIFA caído."""

    def guion(ini, fin):
        d_ini, d_fin = date.fromisoformat(ini), date.fromisoformat(fin)
        if (d_fin - d_ini).days > 2:
            raise SiifaApiError(0, "The read operation timed out")
        yield _registro(d_ini.toordinal(), d_ini.month)

    cliente = ClienteFalso(guion)
    salida = entorno / "informe.xlsx"
    _correr(monkeypatch, cliente, salida, ["--por-meses"])

    assert salida.exists(), "un mes pesado que salió completo no es un informe PARCIAL"
    assert _filas_del_excel(salida) > 30


# ── El RESUMEN cuenta cada devolución una vez ───────────────────────────────


def _fila(factura: str, tipo: str, valor: int, respuesta: str = "SI") -> dict:
    return {
        "razon_social_eps": "SANITAS",
        "nit_eps": "800251440",
        "tipo_seguimiento": tipo,
        "numero_factura": factura,
        "valor_glosa": valor,
        "tiene_respuesta": respuesta,
    }


def test_el_resumen_cuenta_cada_devolucion_una_vez():
    """En SIIFA cada renglón de una devolución trae el valor de la factura
    entera. Sumados renglón por renglón, las 236 facturas devueltas de Socorro
    daban $3.489 millones en vez de $104 millones (13-10-2026)."""
    filas = [_fila("DHMB1", "DEVOLUCION", 1_000_000) for _ in range(171)]
    filas += [_fila("DHMB2", "GLOSA", 300, "NO"), _fila("DHMB2", "GLOSA", 200)]

    resumen = {(r[0], r[1]): r for r in rep._resumen(filas)}

    devolucion = resumen[("SANITAS", "DEVOLUCION")]
    assert devolucion[2:] == (171, 1, 0, 1_000_000)
    glosa = resumen[("SANITAS", "GLOSA")]
    assert glosa[2:] == (2, 1, 1, 500)


def test_la_hoja_resumen_no_pierde_los_centavos_de_cada_renglon(tmp_path):
    """La hoja RESUMEN daba $38 menos en las glosas del ISABU (25-11-2026): recortaba cada
    renglón. Tres glosas de 1.000,40 son 3.001,20: el grupo y el TOTAL dicen 3.001."""
    filas = [_fila("ISFE1", "GLOSA", 1000.4, "NO") for _ in range(3)]
    for f in filas:
        f.setdefault("id_seguimiento_factura_glosa", id(f))
    assert rep._resumen(filas)[0][2:] == (3, 1, 3, 3001)
    ruta = tmp_path / "informe.xlsx"

    rep.escribir_xlsx(filas, ruta)

    from openpyxl import load_workbook

    valores = [[c.value for c in fila] for fila in load_workbook(ruta)["RESUMEN"].iter_rows()]
    assert next(v for v in valores if v[0] == "TOTAL")[5] == 3001


def test_la_hoja_resumen_trae_el_total_y_explica_el_valor(tmp_path):
    filas = [_fila("DHMB1", "DEVOLUCION", 1_000_000) for _ in range(3)]
    filas.append(_fila("DHMB2", "GLOSA", 500, "NO"))
    for f in filas:
        f.setdefault("id_seguimiento_factura_glosa", id(f))
    ruta = tmp_path / "informe.xlsx"

    rep.escribir_xlsx(filas, ruta)

    from openpyxl import load_workbook

    ws = load_workbook(ruta)["RESUMEN"]
    valores = [[c.value for c in fila] for fila in ws.iter_rows()]
    total = next(v for v in valores if v[0] == "TOTAL")
    assert total[2:6] == [4, 2, 1, 1_000_500]
    assert any("una sola vez" in str(v[0]) for v in valores)


def test_la_nota_del_resumen_dice_que_trae_solo_lo_pendiente(tmp_path):
    """Con --sin-respuesta el informe trae solo lo pendiente; la nota decía «TODO»."""
    filas = [_fila("HUS1", "GLOSA", 500, "NO")]
    for f in filas:
        f.setdefault("id_seguimiento_factura_glosa", id(f))
    ruta = tmp_path / "pendientes.xlsx"

    rep.escribir_xlsx(filas, ruta, rep.alcance(True, None, None, None))

    from openpyxl import load_workbook

    notas = [str(f[0].value) for f in load_workbook(ruta)["RESUMEN"].iter_rows() if f[0].value]
    nota = next(n for n in notas if "una sola vez" in n)
    assert "SIN responder" in nota
    assert "respondido y sin responder" not in nota


def test_la_nota_del_resumen_dice_las_fechas_y_la_factura():
    assert rep.alcance(False, None, None, None).startswith("Es TODO lo que SIIFA tiene registrado")
    assert "entre 2026-10-01 y hoy" in rep.alcance(True, "2026-10-01", None, None)
    assert "de la factura HUS1" in rep.alcance(False, None, None, "HUS1")
    assert "no solo lo del mes" not in rep.alcance(False, None, None, "HUS1")
