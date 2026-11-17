"""Tests del bot de POSITIVA (tools/organizar_objeciones_positiva.py).

POSITIVA es la ARL y no manda Excel: manda la «Notificación de glosa» en PDF
(«ESTADO_DE_GLOSA_INICIAL…»), con un cuadro por cada glosa. El lote real del
24-10-2026 trajo una factura (HUS575460) con 283 registros por $30.491.254.

Lo que hay que cuidar:
- que el PDF se lea completo, por las rayas del cuadro: un dato en tres líneas
  es un solo dato, el rótulo que va a la mitad del alto no se mezcla con él, el
  corte entre rótulo y dato cambia de un cuadro a otro, y un renglón partido
  entre dos páginas no pierde su primera línea (ahí va el código de la glosa);
- que si no cuadra al peso con el «Valor total glosado», no se entregue nada;
- que el servicio vaya con el código que nombra POSITIVA cuando la factura lo
  tiene en DGH, aunque el nombre sea otro (el genérico contra el comercial);
- que el código que la factura no tiene (M19275 por la glucometría) se busque
  por el nombre y el valor, y que el lote diga cuál quedó en lugar de cuál;
- que ninguna celda de SLNSERPRO quede vacía ni con un código inventado
  (DGH-06);
- que el código viejo de tres cifras («208 - Tarifas - 08 Ayudas
  diagnósticas») salga con el de seis del Manual, y no vacío: así vinieron 369
  de las 477 glosas de la HUS573099 (11-11-2026).

Los PDF de estas pruebas se arman a propósito, con la forma del real y sin
datos de pacientes.
"""

from __future__ import annotations

import datetime as dt
import io
import sys
from pathlib import Path

import pytest

_TOOLS = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS))

import _cruce_dgh as cd  # noqa: E402
import organizar_objeciones_positiva as bot  # noqa: E402

openpyxl = pytest.importorskip("openpyxl")
pymupdf = pytest.importorskip("pymupdf")

_FECHA = dt.datetime(2026, 11, 10)
F = "HUS0000500001"
F2 = "HUS0000500002"

_GRIS = (0.867, 0.867, 0.867)
_ALTO_LINEA = 10.5
_FONDO = 817  # la raya que cierra el cuadro al pie de la página, en el PDF real

_SOPORTES = ["SO4201 - Soportes - Existe ausencia total, parcial o inconsistencia de la lista"]
_TARIFAS = [
    "TA0801 - Tarifas - Los cargos por apoyo diagnóstico que vienen relacionados en los",
    "soportes de cobro presentan diferencias con los valores pactados o la norma",
]
_COBERTURA = ["CO5701 - Cobertura - Los apoyos terapéuticos no están incluidos en la cobertura"]


def _plata(v: int) -> str:
    return "$" + f"{v:,}".replace(",", ".")


class _Lienzo:
    """Pinta la notificación como el PDF real: el rótulo a la izquierda, a la
    mitad del alto del renglón; el dato a la derecha, en una o varias líneas; y
    debajo de cada renglón una raya gris partida en dos donde cambia la
    columna."""

    def __init__(self) -> None:
        self.doc = pymupdf.open()
        self.p = None
        self.y = 0.0

    def pagina(self) -> None:
        self.p = self.doc.new_page(width=595.3, height=841.9)
        self.y = 30.0

    def texto(self, x: float, y: float, t: str) -> None:
        self.p.insert_text((x, y), t, fontsize=7)

    def raya(self, y: float, corte: float) -> None:
        for x0, x1 in ((53, corte - 1), (corte, 542)):
            self.p.draw_rect(pymupdf.Rect(x0, y, x1, y + 0.7), color=_GRIS, fill=_GRIS)

    def fila(self, rotulo: str, lineas: list[str], corte: float) -> None:
        alto = max(len(lineas), 1) * _ALTO_LINEA + 4
        if self.y + alto > _FONDO - 5:
            self.pagina()
        for i, linea in enumerate(lineas):
            self.texto(corte + 1, self.y + 9 + i * _ALTO_LINEA, linea)
        self.texto(54, self.y + alto / 2 + 2.5, rotulo)
        self.y += alto
        self.raya(self.y, corte)

    def fila_partida(self, rotulo: str, lineas: list[str], corte: float, rotulo_arriba: bool):
        """El renglón que el salto de página parte en dos: la primera línea al
        pie de una página y el resto en la siguiente. El rótulo queda en uno
        solo de los pedazos."""
        self.texto(corte + 1, _FONDO - 30, lineas[0])
        if rotulo_arriba:
            self.texto(54, _FONDO - 30, rotulo)
        self.raya(_FONDO, corte)
        self.pagina()
        for i, linea in enumerate(lineas[1:]):
            self.texto(corte + 1, self.y + 9 + i * _ALTO_LINEA, linea)
        if not rotulo_arriba:
            self.texto(54, self.y + 9, rotulo)
        self.y += max(len(lineas) - 1, 1) * _ALTO_LINEA + 4
        self.raya(self.y, corte)


def _pdf(
    tmp_path: Path,
    facturas: list[dict],
    nombre: str = "ESTADO_DE_GLOSA_INICIAL.pdf",
    entidad: str = "Positiva Compañía de Seguros S.A.",
) -> Path:
    """Cada factura: {"factura", "registros": [(glosa, servicio, observación,
    valor)], y si se quiere "total", "numeros", "cortes", "partir", "radicado"}.
    Glosa, servicio y observación son listas de líneas; con `None`, ese renglón
    del cuadro no se pinta. El valor puede ser un texto, que se pinta tal cual."""
    lz = _Lienzo()
    for f in facturas:
        registros = f["registros"]
        total = f.get("total", sum(r[3] for r in registros if isinstance(r[3], int)))
        lz.pagina()
        lz.texto(400, 74, f"Radicado: {f.get('radicado', '202601110000001')}")
        lz.texto(430, 87, f"Fecha: {f.get('fecha', '24/10/2026')}")
        lz.texto(44, 192, "Notificación de glosa")
        lz.texto(
            44, 220, "Una vez efectuado el proceso de auditoría a las cuentas médicas presentadas"
        )
        lz.texto(44, 233, f"por concepto de Prestaciones Asistenciales en {entidad}")
        lz.texto(44, 600, "Datos generales de la Factura")
        lz.texto(57, 640, "Número factura:")
        lz.texto(205, 640, f["factura"])
        lz.texto(57, 660, "Valor total factura:")
        lz.texto(205, 660, _plata(f.get("valor_factura", 1_000_000)))
        lz.pagina()
        lz.texto(57, 39, "Datos del paciente:")
        lz.texto(205, 39, "PACIENTE DE PRUEBA / 123")
        lz.texto(57, 58, "Valor total glosado:")
        lz.texto(205, 58, _plata(total))
        lz.y = 100.0
        numeros = f.get("numeros", range(1, len(registros) + 1))
        cortes = f.get("cortes", {})
        partir = f.get("partir", {})  # {número: (campo, ¿el rótulo queda arriba?)}
        for n, (glosa, servicio, obs, valor) in zip(numeros, registros):
            corte = cortes.get(n, 152)
            filas = [
                ("Registro N°", [str(n)]),
                ("Glosa", glosa),
                ("Tipo de servicio:", servicio),
                ("Observaciones:", obs),
                ("Valor de la glosa:", [valor if isinstance(valor, str) else _plata(valor)]),
            ]
            campo_partido, rotulo_arriba = partir.get(n, ("", False))
            for rotulo, lineas in filas:
                if lineas is None:
                    continue
                if rotulo.startswith(campo_partido) and campo_partido:
                    lz.fila_partida(rotulo, lineas, corte, rotulo_arriba)
                else:
                    lz.fila(rotulo, lineas, corte)
            lz.y += 36
    ruta = tmp_path / nombre
    lz.doc.save(str(ruta))
    lz.doc.close()
    return ruta


# Un registro: (glosa, servicio, observación, valor)
_ANTEPIE = (
    _SOPORTES,
    ["873432 - Radiografia de antepie (ap oblicua)"],
    ["Los cargos por apoyo diagnostico existe ausencia total, parcial o", "inconsistencia."],
    83788,
)
_COOMBS = (
    _TARIFAS,
    [
        "911003 - ANTICUERPOS IRREGULARES DETECCION (COOMBS INDIRECTO RASTREO",
        "ANTICUERPOS IRREGULARES PRUEBA DE ANTIGLOBULINA INDIRECTA ESCRUTINIO DE",
        "ANTICUERPOS IRREGULARES) POR MICROTECNICA",
    ],
    ["Los cargos por apoyo diagnostico presentan diferencias con los valores pactados"],
    5543,
)
_GLUCOMETRIA = (_COBERTURA, ["M19275 - GLUCOMETRIA"], ["ESTUDIO Y MANEJO DE ENF GENERAL"], 4700)
_ENOXAPARINA = (
    _SOPORTES,
    ["19950452-109 - ENOXAPARINA SODICA (DE ORIGEN PORCINO)"],
    ["Se glosan medicamentos, existe ausencia total de la Lista de precios pactados."],
    12940,
)
_BURETROL = (
    _SOPORTES,
    ["FMQ0535-2 - EQUIPO DE ADMINISTRACION VOLUMETRICA DE SOLUCIONES", "BURETROL"],
    [
        "Se glosan INSUMOS existe ausencia total, parcial o inconsistencia de la Lista de",
        "precios.",
    ],
    6900,
)


def _dgh(lineas):
    """{factura: [LineaDgh]}; cada línea es (factura, código, desc, cant, valor)
    o (factura, código, desc, cant, valor, CUPS)."""
    fuera: dict[str, list] = {}
    for factura, codigo, desc, cant, valor, *cups in lineas:
        fuera.setdefault(factura, []).append(
            cd.LineaDgh(codigo, desc, "", "", cups[0] if cups else "", "", "", cant, valor)
        )
    for ls in fuera.values():
        peso, indice = cd.pesos_propios(ls), cd.indice_palabras(ls)
        for x in ls:
            x.pesos, x.indice = peso, indice
    return fuera


_LINEAS = [
    (F, "873333", "RADIOGRAFIA DE PIE (AP, LATERAL Y OBLICUA)", 1, 83788),
    (F, "873431", "RADIOGRAFIA DE TOBILLO (AP, LATERAL Y ROTACION INTERNA)", 1, 83788),
    (F, "911003", "ANTICUERPOS IRREGULARES DETECCION (COOMBS INDIRECTO)", 1, 18343),
    (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700, "903883"),
    (F, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700, "903883"),
    (F, "19950452-109", "HEPARINA DE BAJO PESO MOLECULAR ENOXAPARINA AMP X 40MG/0.4ML", 1, 12940),
    (F, "FMQ0535-2", "EQUIPO DE ADMINISTRACION VOLUMETRICA DE SOLUCIONES BURETROL", 1, 6900),
    (F, "129A02H", "INTERNACION ADULTOS COMPLEJIDAD ALTA HABITACION MULTIPLE", 2, 876800, "129A02"),
    (F, "29523-5", "SOLUCION SALINA NORMAL BOLSA X 500 ML", 1, 3500),
    (F, "29523-3", "SOLUCION SALINA NORMAL BOLSA X 100 ML", 1, 3500),
    (F, "19924520-4", "TRAMADOL GOTAS FCO X 100 MG/ 10ML", 1, 3000),
    (F, "903895", "CREATININA EN SUERO U OTROS FLUIDOS", 1, 23798),
    (F, "FMO01699", "SET DE ARTROSCOPIA DE CADERA", 1, 8312800),
]  # fmt: skip


def _objecion(cod: str, servicio: str, valor: int, codigo: str = "SO4201", **mas) -> dict:
    return {
        "cxc": F,
        "radicado": "1",
        "archivo": "x.pdf",
        "pagina": 2,
        "registro": 1,
        "codigo": codigo,
        "concepto": "Soportes - Existe ausencia total de la lista de precios",
        "cod_positiva": cod,
        "servicio": servicio,
        "observacion": "Se glosa.",
        "valor": valor,
    } | mas


def _armar(objeciones: list[dict], lineas=None):
    trazas: list[dict] = []
    servicios = _dgh(lineas if lineas is not None else _LINEAS)
    filas = bot.construir_filas(objeciones, _FECHA, servicios, trazas)
    return filas, trazas, servicios


# ─── La lectura del PDF ──────────────────────────────────────────────────────


class TestLaLecturaDelPdf:
    def test_lee_cada_registro_completo_y_cuadra_con_el_total(self, tmp_path):
        pdf = _pdf(
            tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE, _COOMBS, _GLUCOMETRIA]}]
        )
        (n,) = bot.leer_notificaciones([pdf])
        assert n["factura"] == F and n["radicado"] == "202601110000001"
        assert n["fecha"] == dt.datetime(2026, 10, 24)
        assert (n["valor_factura"], n["total_glosado"]) == (1_000_000, 83788 + 5543 + 4700)
        antepie, coombs, gluco = n["registros"]
        assert (antepie["n"], antepie["codigo"], antepie["valor"]) == (1, "SO4201", 83788)
        assert antepie["cod_servicio"] == "873432"
        assert antepie["servicio"] == "Radiografia de antepie (ap oblicua)"
        assert antepie["observacion"].endswith("parcial o inconsistencia.")
        assert (gluco["cod_servicio"], gluco["servicio"]) == ("M19275", "GLUCOMETRIA")

    def test_el_dato_en_tres_lineas_es_uno_y_el_rotulo_no_se_le_mezcla(self, tmp_path):
        """El rótulo va a la mitad del alto: en un dato de tres líneas queda en
        la misma línea que la segunda («Tipo de servicio: ANTICUERPOS…»)."""
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_COOMBS]}])
        (r,) = bot.leer_notificaciones([pdf])[0]["registros"]
        assert r["cod_servicio"] == "911003"
        assert r["servicio"] == (
            "ANTICUERPOS IRREGULARES DETECCION (COOMBS INDIRECTO RASTREO ANTICUERPOS "
            "IRREGULARES PRUEBA DE ANTIGLOBULINA INDIRECTA ESCRUTINIO DE ANTICUERPOS "
            "IRREGULARES) POR MICROTECNICA"
        )
        assert r["codigo"] == "TA0801"
        assert r["concepto"].startswith("Tarifas - Los cargos por apoyo diagnóstico")
        assert r["concepto"].endswith("valores pactados o la norma"), "las dos líneas de la glosa"
        assert "Glosa" not in r["concepto"] and "Tipo de servicio" not in r["servicio"]

    def test_el_corte_entre_rotulo_y_dato_cambia_de_un_cuadro_a_otro(self, tmp_path):
        """En el PDF real el dato empieza en 153, 145 o 135 según el cuadro. Con
        un corte fijo, «FMQ0535-2» y «BURETROL» quedaban dentro del rótulo
        («FMQ0535-2 Tipo de servicio: BURETROL») y el registro salía sin
        servicio."""
        pdf = _pdf(
            tmp_path,
            [
                {
                    "factura": "HUS500001",
                    "registros": [_ANTEPIE, _BURETROL, _ENOXAPARINA],
                    "cortes": {2: 144, 3: 134},
                }
            ],
        )
        _, buretrol, enoxa = bot.leer_notificaciones([pdf])[0]["registros"]
        assert buretrol["cod_servicio"] == "FMQ0535-2"
        assert buretrol["servicio"].endswith("SOLUCIONES BURETROL")
        assert buretrol["observacion"].startswith("Se glosan INSUMOS")
        assert buretrol["observacion"].endswith("precios.")
        assert (enoxa["cod_servicio"], enoxa["valor"]) == ("19950452-109", 12940)

    @pytest.mark.parametrize("rotulo_arriba", [False, True])
    def test_el_renglon_partido_entre_dos_paginas_no_pierde_su_primera_linea(
        self, tmp_path, rotulo_arriba
    ):
        """La glosa del registro 6 de la HUS575460 empieza al pie de la página 2
        («TA0801 - Tarifas - Los cargos…») y sigue en la 3, donde quedó el
        rótulo. La primera línea es la que trae el código de la glosa."""
        pdf = _pdf(
            tmp_path,
            [
                {
                    "factura": "HUS500001",
                    "registros": [_ANTEPIE, _COOMBS, _GLUCOMETRIA],
                    "partir": {2: ("Glosa", rotulo_arriba)},
                }
            ],
        )
        (n,) = bot.leer_notificaciones([pdf])
        coombs = n["registros"][1]
        assert coombs["codigo"] == "TA0801"
        assert coombs["concepto"].endswith("valores pactados o la norma")
        assert coombs["cod_servicio"] == "911003" and coombs["valor"] == 5543
        assert [r["n"] for r in n["registros"]] == [1, 2, 3]

    def test_la_observacion_partida_entre_dos_paginas(self, tmp_path):
        pdf = _pdf(
            tmp_path,
            [
                {
                    "factura": "HUS500001",
                    "registros": [_BURETROL, _GLUCOMETRIA],
                    "partir": {1: ("Observaciones", False)},
                }
            ],
        )
        buretrol, gluco = bot.leer_notificaciones([pdf])[0]["registros"]
        assert buretrol["observacion"] == (
            "Se glosan INSUMOS existe ausencia total, parcial o inconsistencia de la Lista de "
            "precios."
        )
        assert (buretrol["valor"], gluco["valor"]) == (6900, 4700)

    def test_la_pagina_sin_rayas_usa_el_corte_con_que_termino_la_anterior(self):
        """Un dato tan largo que llena una página no deja ninguna raya en ella.
        Sin el corte de la página anterior, todo se tomaba como rótulo y ese
        pedazo del dato se perdía sin avisar."""
        doc = pymupdf.open()
        pagina = doc.new_page(width=595.3, height=841.9)
        pagina.insert_text((153, 100), "sigue la observacion", fontsize=7)
        pagina.insert_text((153, 110.5), "en la otra pagina", fontsize=7)
        (banda,) = bot._bandas_de_pagina(pagina, 3, 152)
        assert banda["rotulo"] == []
        assert " ".join(banda["dato"]) == "sigue la observacion en la otra pagina"
        # Y la primera página, la de la carta, no tiene corte: nada es dato.
        (carta,) = bot._bandas_de_pagina(pagina, 1)
        assert carta["dato"] == [] and len(carta["rotulo"]) == 7

    def test_si_no_cuadra_con_el_total_glosado_no_entrega_nada(self, tmp_path):
        pdf = _pdf(
            tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE, _COOMBS], "total": 99999}]
        )
        with pytest.raises(ValueError, match=r"suman \$89\.331 y el PDF dice \$99\.999"):
            bot.leer_notificaciones([pdf])

    def test_un_registro_que_falta_para_todo(self, tmp_path):
        pdf = _pdf(
            tmp_path,
            [{"factura": "HUS500001", "registros": [_ANTEPIE, _COOMBS], "numeros": [1, 3]}],
        )
        with pytest.raises(ValueError, match="no van corridos"):
            bot.leer_notificaciones([pdf])

    def test_el_mismo_pdf_dos_veces_se_lee_una_vez(self, tmp_path):
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE]}])
        avisos: list[str] = []
        (n,) = bot.leer_notificaciones([pdf, pdf], avisos)
        assert len(n["registros"]) == 1
        assert any("viene dos veces" in a for a in avisos)

    def test_dos_notificaciones_distintas_de_la_misma_factura_paran_todo(self, tmp_path):
        """¿La segunda es la ratificación? Eso lo decide el auditor."""
        uno = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE]}], "a.pdf")
        otro = _pdf(
            tmp_path,
            [{"factura": "HUS500001", "registros": [_COOMBS], "radicado": "202601110000002"}],
            "b.pdf",
        )
        with pytest.raises(ValueError, match="dos notificaciones distintas"):
            bot.leer_notificaciones([uno, otro])

    def test_varias_facturas_cada_una_con_su_total(self, tmp_path):
        uno = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE]}], "a.pdf")
        otro = _pdf(tmp_path, [{"factura": "HUS500002", "registros": [_COOMBS]}], "b.pdf")
        a, b = bot.leer_notificaciones([uno, otro])
        assert (a["factura"], a["total_glosado"]) == (F, 83788)
        assert (b["factura"], b["total_glosado"]) == (F2, 5543)
        objeciones = bot.objeciones_de([a, b])
        assert [(o["cxc"], o["registro"]) for o in objeciones] == [(F, 1), (F2, 1)]

    def test_dos_facturas_en_un_mismo_pdf(self, tmp_path):
        pdf = _pdf(
            tmp_path,
            [
                {"factura": "HUS500001", "registros": [_ANTEPIE, _COOMBS]},
                {
                    "factura": "HUS500002",
                    "registros": [_GLUCOMETRIA],
                    "radicado": "202601110000002",
                    "fecha": "25/10/2026",
                },
            ],
        )
        a, b = bot.leer_notificaciones([pdf])
        assert (a["factura"], a["radicado"], len(a["registros"])) == (F, "202601110000001", 2)
        assert (b["factura"], b["radicado"], len(b["registros"])) == (F2, "202601110000002", 1)
        assert (a["total_glosado"], b["total_glosado"]) == (89331, 4700)
        assert (a["fecha"].day, b["fecha"].day) == (24, 25), "cada carta trae su fecha"
        assert bot.fecha_del_lote([a, b]) == dt.datetime(2026, 10, 25)

    @pytest.mark.parametrize(
        "frase",
        [
            "Valor total glosado: $1",
            "Número factura: HUS123456 es la anterior",
            "Valor total factura: $5",
            "Fecha: 01/01/2020 de la atención",
            "Radicado: 999999999 anterior",
            "Registro N° 5 no aplica",
        ],
    )
    def test_una_observacion_que_parece_la_carta_no_cambia_la_notificacion(self, tmp_path, frase):
        """Los datos de la carta sólo se buscan por fuera de los cuadros. Con
        «Valor total glosado: $1» en una observación el bot decía que no
        cuadraba; con «Número factura: HUS…» abría otra factura a la mitad
        del registro."""
        raro = (_SOPORTES, ["873432 - Radiografia de antepie"], [frase], 83788)
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [raro, _GLUCOMETRIA]}])
        (n,) = bot.leer_notificaciones([pdf])
        assert (n["factura"], n["radicado"]) == (F, "202601110000001")
        assert n["fecha"] == dt.datetime(2026, 10, 24)
        assert (n["valor_factura"], n["total_glosado"]) == (1_000_000, 88488)
        assert n["registros"][0]["observacion"] == frase
        assert [r["valor"] for r in n["registros"]] == [83788, 4700]

    def test_el_registro_al_que_le_falta_un_dato_para_todo(self, tmp_path):
        sin_servicio = (_SOPORTES, None, ["Se glosa."], 83788)
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_COOMBS, sin_servicio]}])
        with pytest.raises(ValueError, match=r"el 2, en la página 2, no trae: servicio"):
            bot.leer_notificaciones([pdf])

    def test_el_valor_que_no_es_plata_para_todo(self, tmp_path):
        """«PENDIENTE» no vale cero: si se leyera como $0 y el total también
        dijera $0, el registro pasaría sin su valor."""
        raro = (_SOPORTES, ["873432 - Radiografia de antepie"], ["Se glosa."], "PENDIENTE")
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [raro], "total": 0}])
        with pytest.raises(ValueError, match="no trae: valor"):
            bot.leer_notificaciones([pdf])

    def test_la_observacion_vacia_no_es_un_dato_que_falte(self, tmp_path):
        vacia = (_SOPORTES, ["873432 - Radiografia de antepie"], [], 83788)
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [vacia]}])
        notificaciones = bot.leer_notificaciones([pdf])
        assert notificaciones[0]["registros"][0]["observacion"] == ""
        filas, _, _ = _armar(bot.objeciones_de(notificaciones))
        # Sin observación, el CRDOBSERV lleva lo que dice la glosa.
        assert filas[0]["CRDOBSERV"].endswith(
            "POSITIVA reg. 1: Soportes - Existe ausencia total, parcial o inconsistencia de "
            "la lista$83788"
        )

    def test_el_pdf_danado_se_dice_claro(self, tmp_path):
        """pymupdf tiene su propio error: sin cambiarlo, la pantalla contestaba
        con un error del servidor en vez de decir qué archivo es."""
        roto = tmp_path / "roto.pdf"
        roto.write_bytes(b"%PDF-1.4 esto no es un pdf de verdad")
        with pytest.raises(ValueError, match="roto.pdf no se pudo abrir"):
            bot.leer_notificaciones([roto])

    def test_un_pdf_que_no_es_la_notificacion(self, tmp_path):
        doc = pymupdf.open()
        doc.new_page().insert_text((40, 60), "Cualquier otra cosa", fontsize=9)
        ruta = tmp_path / "otro.pdf"
        doc.save(str(ruta))
        with pytest.raises(ValueError, match="no parece una notificación de glosa de POSITIVA"):
            bot.leer_notificaciones([ruta])
        assert not bot.es_notificacion_positiva(ruta.read_bytes())
        assert not bot.es_notificacion_positiva(b"%PDF-1.4 roto")

    def test_reconoce_su_notificacion(self, tmp_path):
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE]}])
        assert bot.es_notificacion_positiva(pdf.read_bytes())

    def test_la_notificacion_con_el_codigo_viejo_sale_con_el_de_seis(self, tmp_path):
        """La HUS573099: 369 de 477 glosas con «208 - Tarifas - 08 Ayudas
        diagnósticas» y sus parientes. El botón las dejaba sin CRNCONOBJ."""
        tarifa = (["208 - Tarifas - 08 Ayudas diagnósticas"], *_GLUCOMETRIA[1:])
        lectura = (
            ["308 - Soportes - 08 Ayudas diagnósticas"],
            ["911003 - ANTICUERPOS IRREGULARES DETECCION (COOMBS INDIRECTO)"],
            ["se objeta sin interpretacion medica en hc para toma de conducta"],
            18343,
        )
        honorarios = (
            [
                "302 - Soportes - 02 Consultas, interconsultas y visitas médicas 03 Honorarios",
                "médicos en procedimientos",
            ],
            ["873431 - RADIOGRAFIA DE TOBILLO"],
            ["Sin soporte de procedimiento"],
            83788,
        )
        pdf = _pdf(
            tmp_path,
            [{"factura": "HUS500001", "registros": [tarifa, lectura, honorarios, _ENOXAPARINA]}],
        )
        notificaciones = bot.leer_notificaciones([pdf])
        objeciones = bot.objeciones_de(notificaciones)
        filas, trazas, servicios = _armar(objeciones)
        assert [f["CRNCONOBJ"] for f in filas] == ["TA0801", "SO0803", "SO0201", "SO4201"]
        assert filas[0]["CRDOBSERV"].startswith("TA0801 M19275 GLUCOMETRIA: POSITIVA reg. 1:")
        # El respaldo deja ver lo que POSITIVA escribió.
        assert trazas[0]["observacion"].startswith("208 - Tarifas - 08 Ayudas diagnósticas")
        # A REVISAR va solo el que nombra otro concepto.
        assert [bool(t["aviso"]) for t in trazas] == [False, False, True, False]
        avisos = bot.avisos_del_lote(notificaciones, objeciones, filas, servicios)
        assert any(
            "3 glosa(s) con el código viejo" in a
            and "208 → TA0801 (1)" in a
            and "308 → SO0803 (1)" in a
            for a in avisos
        )
        assert any("El código viejo 308 tiene varios en el Manual" in a for a in avisos)
        assert not any("sin código de glosa" in a for a in avisos)

    def test_el_codigo_de_glosa_que_no_viene_no_se_inventa(self, tmp_path):
        sin_codigo = (["Soportes - Existe ausencia total de la lista"], *_ANTEPIE[1:])
        pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [sin_codigo]}])
        notificaciones = bot.leer_notificaciones([pdf])
        objeciones = bot.objeciones_de(notificaciones)
        assert objeciones[0]["codigo"] == ""
        filas, trazas, servicios = _armar(objeciones)
        assert filas[0]["CRNCONOBJ"] is None
        assert "no trae el código de glosa" in trazas[0]["aviso"]
        avisos = bot.avisos_del_lote(notificaciones, objeciones, filas, servicios)
        assert any("sin código de glosa" in a for a in avisos)


class TestLosPedazosDelTexto:
    @pytest.mark.parametrize(
        ("texto", "codigo", "nombre"),
        [
            ("873432 - Radiografia de antepie", "873432", "Radiografia de antepie"),
            ("19950452-109 - ENOXAPARINA SODICA", "19950452-109", "ENOXAPARINA SODICA"),
            ("FMQ1535 - CAMPO EN U 225*280 CM- ADHESIVO", "FMQ1535", "CAMPO EN U 225*280 CM- ADHESIVO"),
            ("m19275 - glucometria", "M19275", "glucometria"),
            # Sin código adelante no se toma una palabra del nombre como código.
            ("TERAPIA FISICA - INTEGRAL", "", "TERAPIA FISICA - INTEGRAL"),
            ("SOLO EL NOMBRE", "", "SOLO EL NOMBRE"),
        ],
    )  # fmt: skip
    def test_el_servicio_se_parte_en_codigo_y_nombre(self, texto, codigo, nombre):
        assert bot._separar_servicio(texto) == (codigo, nombre)

    @pytest.mark.parametrize(
        ("texto", "codigo"),
        [
            ("SO4201 - Soportes - Existe ausencia", "SO4201"),
            ("TA08 01 - Tarifas - Los cargos", "TA0801"),
            ("co5701 - Cobertura", "CO5701"),
            ("Soportes - Existe ausencia", ""),
            ("", ""),
        ],
    )
    def test_el_codigo_de_la_glosa_sale_limpio(self, texto, codigo):
        assert bot._separar_glosa(texto)[0] == codigo

    @pytest.mark.parametrize(
        ("glosa", "observacion", "codigo"),
        [
            # El concepto tiene un solo código en el Manual: es ése.
            ("208 - Tarifas - 08 Ayudas diagnósticas", "Mayor valor cobrado", "TA0801"),
            ("202 - Tarifas - 02 Consultas, interconsultas y visitas médicas", "", "TA0201"),
            ("229 - Tarifas - 29 Recargos no pactados", "Tarifa no pactada", "TA2901"),
            # Tiene varios: lo dice la observación, como lo codifica POSITIVA.
            ("308 - Soportes - 08 Ayudas diagnósticas", "calcio sin interpretacion medica en hc", "SO0803"),
            ("308 - Soportes - 08 Ayudas diagnósticas", "sin INTERPRETACIÓN médica", "SO0803"),
            # «Lectura» es la otra palabra con que el Manual define el SO0803.
            ("308 - Soportes - 08 Ayudas diagnósticas", "no se evidencia lectura del estudio", "SO0803"),
            ("308 - Soportes - 08 Ayudas diagnósticas", "los informes no estan adjuntos", "SO0801"),
            ("308 - Soportes - 08 Ayudas diagnósticas", "", "SO0801"),
        ],
    )  # fmt: skip
    def test_el_codigo_viejo_de_tres_cifras_pasa_al_de_seis(self, glosa, observacion, codigo):
        viejo = bot.codigo_del_viejo(glosa, observacion)
        assert viejo["codigo"] == codigo and not viejo["aviso"]
        assert viejo["viejo"] == glosa[:3]
        assert codigo in viejo["candidatos"]

    def test_el_codigo_viejo_que_nombra_otro_concepto_va_a_revisar(self):
        """«302» es consultas, pero el texto nombra también «03 Honorarios
        médicos en procedimientos» y la glosa es de un procedimiento. Va el
        del código, y el auditor confirma."""
        viejo = bot.codigo_del_viejo(
            "302 - Soportes - 02 Consultas, interconsultas y visitas médicas 03 Honorarios "
            "médicos en procedimientos",
            "Sin soporte de procedimiento",
        )
        assert viejo["codigo"] == "SO0201"
        assert "nombra también el concepto 03" in viejo["aviso"]
        assert "confirmar si era SO0301" in viejo["aviso"]

    @pytest.mark.parametrize(
        ("glosa", "por_que"),
        [
            ("208 - Soportes - 08 Ayudas diagnósticas", "no es el mismo grupo"),
            ("299 - Tarifas - 99 Algo que no existe", "el Manual no tiene ningún código TA99"),
            ("808 - Devoluciones - 08 Algo", "no tiene el grupo 8"),
        ],
    )
    def test_el_codigo_viejo_que_no_se_puede_pasar_no_se_inventa(self, glosa, por_que):
        viejo = bot.codigo_del_viejo(glosa, "")
        assert viejo["codigo"] == ""
        assert por_que in viejo["aviso"]

    def test_sin_el_manual_no_se_pone_ningun_codigo(self, monkeypatch):
        """Si el Manual no carga, no se pone el 01 a ciegas: sale sin código y
        el aviso dice por qué."""
        monkeypatch.setattr(bot, "MANUAL", {})
        viejo = bot.codigo_del_viejo("208 - Tarifas - 08 Ayudas diagnósticas", "")
        assert viejo["codigo"] == "" and viejo["candidatos"] == []
        assert "no se encontró el Manual" in viejo["aviso"]

    @pytest.mark.parametrize(
        "glosa", ["Soportes - Existe ausencia total", "SO4201 - Soportes - Existe", "", "20 - algo"]
    )
    def test_lo_que_no_es_un_codigo_viejo(self, glosa):
        assert bot.codigo_del_viejo(glosa, "") is None

    def test_cada_codigo_que_sale_del_viejo_esta_en_el_manual(self):
        """El final nunca se inventa: sale del Manual Único del repositorio."""
        from app.services.catalogo_glosas import CATALOGO_COMPLETO

        assert bot.MANUAL is CATALOGO_COMPLETO
        for codigo, _ in (p for pistas in bot.PISTAS_DEL_FINAL.values() for p in pistas):
            assert codigo in CATALOGO_COMPLETO

    def test_el_cum_con_ceros_de_mas(self):
        assert bot.codigo_positiva("00029523-05") == "29523-05"
        assert bot.codigo_positiva("29523-03") == "29523-03"
        # Sólo el CUM (número-número): a un CUPS no se le quitan los ceros.
        assert bot.codigo_positiva("010101") == "010101"
        assert bot.codigo_positiva("fmq0163-1") == "FMQ0163-1"


# ─── El servicio de cada registro ────────────────────────────────────────────


class TestElServicio:
    def test_el_codigo_que_nombra_positiva_manda_aunque_el_nombre_sea_otro(self):
        """POSITIVA escribe el genérico y el DGH el comercial. El motor común lo
        deja en MEDIA con «el nombre no coincide» (28 renglones del lote real
        iban a REVISAR); pero el código es el de la factura."""
        filas, trazas, _ = _armar(
            [_objecion("19950452-109", "ENOXAPARINA SODICA (DE ORIGEN PORCINO)", 12940)]
        )
        assert filas[0]["SLNSERPRO"] == "19950452-109"
        assert trazas[0]["confianza"] == "ALTA" and not trazas[0]["aviso"]
        assert trazas[0]["motivos"] == bot.MOTIVO_CODIGO

    @pytest.mark.parametrize(
        ("positiva", "nombre", "valor", "dgh"),
        [
            ("903883", "GLUCOMETRIA", 4700, "903883H"),
            ("00029523-05", "SODIO CLORURO SOL INY 0.9% (SUERO FISIOLOGICO)", 3500, "29523-5"),
            ("19924520-04", "Tramadol 100mg/ml solucion oral", 3000, "19924520-4"),
        ],
    )
    def test_el_mismo_codigo_escrito_distinto(self, positiva, nombre, valor, dgh):
        filas, trazas, servicios = _armar([_objecion(positiva, nombre, valor)])
        assert filas[0]["SLNSERPRO"] == dgh
        assert trazas[0]["confianza"] == "ALTA" and not trazas[0]["aviso"]
        assert trazas[0]["motivos"].endswith(f"escrito distinto ({positiva} = {dgh})")
        assert bot.codigos_cambiados([_objecion(positiva, nombre, valor)], filas, servicios) == []

    @pytest.mark.parametrize(
        ("positiva", "nombre", "valor", "dgh"),
        [
            ("129A02", "INTERNACION ADULTOS COMPLEJIDAD ALTA", 876800, "129A02H"),
            ("39202", "DERECHOS DE SALA PARA CURACIONES", 2014, "5DS002"),
        ],
    )
    def test_el_cups_de_un_codigo_propio_del_hospital(self, positiva, nombre, valor, dgh):
        """En la HUS0000575880 POSITIVA nombra «39202 - DERECHOS DE SALA PARA
        CURACIONES» y el DGH tiene el 5DS002, con el 39202 en la columna del
        CUPS. Es el mismo servicio, pero no es «el mismo código escrito
        distinto»: el respaldo tiene que decirlo como es."""
        lineas = [*_LINEAS, (F, "5DS002", "DERECHOS DE SALA DE CURACIONES", 1, 30650, "39202")]
        filas, trazas, servicios = _armar([_objecion(positiva, nombre, valor)], lineas)
        assert filas[0]["SLNSERPRO"] == dgh
        assert trazas[0]["confianza"] == "ALTA" and not trazas[0]["aviso"]
        assert trazas[0]["motivos"] == bot.MOTIVO_CODIGO_CUPS.format(positiva=positiva, dgh=dgh)
        assert bot.codigos_cambiados([_objecion(positiva, nombre, valor)], filas, servicios) == []

    def test_el_codigo_que_la_factura_no_tiene_se_busca_por_el_nombre_y_el_valor(self):
        """M19275 es el código de POSITIVA para la glucometría; el DGH la tiene
        como 903883H."""
        objeciones = [
            _objecion("M19275", "GLUCOMETRIA", 4700, "CO5701", registro=1),
            _objecion("M19275", "GLUCOMETRIA", 4700, "CO5701", registro=2),
        ]
        filas, trazas, servicios = _armar(objeciones)
        assert [f["SLNSERPRO"] for f in filas] == ["903883H", "903883H"]
        assert all(t["confianza"] == "ALTA" and not t["aviso"] for t in trazas)
        (cambio,) = bot.codigos_cambiados(objeciones, filas, servicios)
        assert "M19275 de POSITIVA → 903883H del DGH, en 2 registro(s) por $9.400" in cambio

    def test_dos_servicios_valen_lo_mismo_y_el_nombre_desempata(self):
        """La radiografía de antepié (873432) no está en la factura: la de pie
        y la de tobillo valen lo mismo, y el nombre dice cuál."""
        filas, _, _ = _armar(
            [
                _objecion("873432", "Radiografia de antepie (ap oblicua)", 83788),
                _objecion("873431", "RADIOGRAFIA DE TOBILLO (AP LATERAL)", 35988, "TA0801"),
            ]
        )
        assert [f["SLNSERPRO"] for f in filas] == ["873333", "873431"]

    def test_el_cruce_que_no_es_seguro_va_a_revisar(self):
        """«Creatina en Suero» (903822-02) con la diferencia de tarifa: ni el
        código ni el valor son los del DGH."""
        filas, trazas, _ = _armar([_objecion("903822-02", "Creatina en Suero", 6898, "TA0801")])
        assert filas[0]["SLNSERPRO"] == "903895"
        assert trazas[0]["confianza"] != "ALTA" and trazas[0]["aviso"]

    def test_el_cruce_en_confianza_media_dice_que_el_codigo_no_esta(self):
        """El motor común deja pasar la confianza MEDIA sin aviso. Acá el código
        de POSITIVA no está en la factura: lo que no es ALTA va a REVISAR."""
        _, trazas, _ = _armar([_objecion("ZZ1", "SET DE ARTROSCOPIA", 1_000_000)])
        assert (trazas[0]["cod_dgh"], trazas[0]["confianza"]) == ("FMO01699", "MEDIA")
        assert trazas[0]["aviso"] == bot.AVISO_OTRO_CODIGO.format(positiva="ZZ1")
        _, trazas, _ = _armar([_objecion("", "SET DE ARTROSCOPIA", 1_000_000)])
        assert trazas[0]["confianza"] == "MEDIA"
        assert trazas[0]["aviso"] == bot.AVISO_SIN_CODIGO_SERVICIO

    _CALCIOS = [
        (F, "19177G", "CALCIO ARTERIAL", 1, 30609, "903603"),
        (F, "903603", "CALCIO AUTOMATIZADO", 1, 26136, "903603"),
        (F, "FMO01699", "SET DE ARTROSCOPIA DE CADERA", 1, 8312800),
    ]

    def test_el_codigo_que_tienen_dos_servicios_y_queda_el_que_positiva_escribio(self):
        """En la HUS0000573099 el CALCIO ARTERIAL (19177G) tiene el mismo CUPS,
        903603, que el CALCIO AUTOMATIZADO. Cuando queda, sin duda, el código
        que POSITIVA escribió, no hay nada que revisar: eran 88 de 92, y los
        92 iban a REVISAR."""
        for valor in (26136, 3834):  # la glosa completa y la diferencia de tarifa
            filas, trazas, _ = _armar(
                [_objecion("903603", "CALCIO AUTOMATIZADO", valor)], self._CALCIOS
            )
            assert filas[0]["SLNSERPRO"] == "903603"
            assert trazas[0]["confianza"] == "ALTA" and not trazas[0]["aviso"]

    def test_el_codigo_que_tienen_dos_servicios_y_el_valor_senala_al_otro(self):
        """POSITIVA nombra los dos «903603 - CALCIO AUTOMATIZADO». La glosa de
        $30.609 es la del arterial, el único que vale eso: va con el 19177G y
        a REVISAR, porque no es el código que POSITIVA escribió."""
        filas, trazas, _ = _armar(
            [_objecion("903603", "CALCIO AUTOMATIZADO", 30609)], self._CALCIOS
        )
        assert filas[0]["SLNSERPRO"] == "19177G"
        assert (
            "el código 903603 lo tienen varios servicios de esta factura (19177G y 903603): "
            "quedó el 19177G" in trazas[0]["aviso"]
        )

    def test_el_codigo_de_dos_servicios_sin_mas_pistas_no_sale_de_esos_dos(self):
        """Ni el nombre ni el valor dicen cuál: es uno de los dos que tienen ese
        código, nunca otro servicio de la factura, y va a REVISAR."""
        filas, trazas, _ = _armar(
            [_objecion("903603", "PROTESIS DE TITANIO", 8312800)], self._CALCIOS
        )
        assert filas[0]["SLNSERPRO"] in {"19177G", "903603"}
        assert "19177G y 903603" in trazas[0]["aviso"]
        assert trazas[0]["confianza"] != "ALTA"

    def test_al_completar_un_numero_suelto_no_es_el_nombre(self):
        """En la HUS0000573099 la «VASOPRESINA 20 UI» no cruzó, porque la
        factura tiene dos VASOPRESINA con códigos distintos, y quedó completada
        con el CATÉTER INTRAVENOSO 20: la única palabra en común era «20».
        Ahora cuentan las palabras del nombre, y entre las dos VASOPRESINA
        decide la cantidad que dice la observación."""
        lineas = [
            (F, "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800),
            (F, "20134604-9", "VASOPRESINA AMPX20UI/1ML", 10, 263000),
            (F, "20096205-1", "VASOPRESINA AMPX20UI/1ML", 12, 315600),
        ]
        vasopresina = _objecion(
            "00000VND-30",
            "VASOPRESINA 20 UI SOLUCION INYECTABLE NO PBS- VITAL NO DISPONIBLE",
            3600,
            "TA0701",
            observacion="Mayor valor cobrado, diferencia por unidad 300. cantidad 12.",
        )
        filas, trazas, _ = _armar([vasopresina], lineas)
        assert filas[0]["SLNSERPRO"] == "20096205-1", "la de 12 unidades, no el catéter"
        assert trazas[0]["confianza"] == "BAJA"
        assert "lo completó el bot" in trazas[0]["aviso"]
        assert "trae la cantidad que dice la observación, 12" in trazas[0]["aviso"]
        # Sin la cantidad en la observación, sigue siendo una VASOPRESINA.
        filas, _, _ = _armar([vasopresina | {"observacion": "Mayor valor cobrado."}], lineas)
        assert filas[0]["SLNSERPRO"].startswith("20")

    def test_al_completar_va_primero_el_nombre_y_despues_el_valor(self):
        """El número suelto no nombra nada: la «VASOPRESINA 20 UI» y el
        «CATETER INTRAVENOSO 20» no comparten nombre. Sin nombre en común va
        el que vale lo mismo, aunque ya se haya usado y haya otro sin usar que
        también alcance."""
        lineas = _dgh(
            [
                (F, "FMQ0113", "CATETER INTRAVENOSO 20", 1, 5800),
                (F, "FMQ0200", "GASA ESTERIL", 1, 9000),
                (F, "FMQ0300", "APOSITO TRANSPARENTE", 1, 20000),
            ]
        )[F]
        lineas[1].usos = 1
        elegido, por_que = bot._completar(_objecion("ZZ1", "VASOPRESINA 20 UI", 9000), lineas)
        assert elegido.codigo == "FMQ0200", "ni el catéter (por el «20») ni el que solo alcanza"
        assert por_que == "vale lo mismo"
        # Con nombre en común, el nombre va primero que el valor.
        elegido, por_que = bot._completar(_objecion("ZZ1", "CATETER 20", 9000), lineas)
        assert elegido.codigo == "FMQ0113"
        assert por_que.startswith("lo nombra; OJO: vale $5.800, menos de lo objetado")

    def test_lo_que_no_cruza_se_completa_con_un_servicio_de_la_factura(self):
        """DGH-06: ninguna celda vacía, y nunca un código que la factura no
        tenga."""
        filas, trazas, servicios = _armar([_objecion("ZZ999", "PROTESIS DE TITANIO", 5_000_000)])
        codigos = {x.codigo for x in servicios[F]}
        assert filas[0]["SLNSERPRO"] in codigos
        assert filas[0]["SLNSERPRO"] == "FMO01699", "el único que alcanza para lo objetado"
        assert trazas[0]["confianza"] == "BAJA"
        assert "lo completó el bot" in trazas[0]["aviso"]
        assert filas[0]["CROVALOBJ"] == 5_000_000, "el valor no se toca"

    def test_dos_corridas_seguidas_dan_lo_mismo(self):
        """Cada corrida empieza con los renglones del DGH sin usar. Si no, la
        segunda (la pantalla puede armar dos veces con el mismo export leído)
        completaba con otro servicio."""
        lineas = [
            (F, "FMQ0178-1", "JERINGA DESECHABLE 10 ML", 1, 4000),
            (F, "FMQ0178-3", "JERINGA DESECHABLE 10 ML", 1, 4000),
        ]
        servicios = _dgh(lineas)
        objeciones = [_objecion("ZZ9", "JERINGA DESECHABLE 10 ML", 4000)]
        primera = bot.construir_filas(objeciones, _FECHA, servicios)
        segunda = bot.construir_filas(objeciones, _FECHA, servicios)
        assert primera[0]["SLNSERPRO"] == segunda[0]["SLNSERPRO"]

    def test_la_factura_que_no_esta_en_el_export_del_dgh(self, tmp_path):
        pdf = _pdf(tmp_path, [{"factura": "HUS599999", "registros": [_ANTEPIE]}])
        notificaciones = bot.leer_notificaciones([pdf])
        objeciones = bot.objeciones_de(notificaciones)
        filas, trazas, servicios = _armar(objeciones)
        assert filas[0]["SLNSERPRO"] is None
        assert trazas[0]["aviso"] == bot.AVISO_SIN_FACTURA
        avisos = bot.avisos_del_lote(notificaciones, objeciones, filas, servicios)
        assert any("HUS0000599999 no está en el export del DGH" in a for a in avisos)

    def test_cada_glosa_toma_el_renglon_de_su_valor(self):
        """El DGH parte el servicio en un renglón por unidad: la glosa de $1.800
        va con el renglón de $1.800, y el reporte muestra ése."""
        lineas = [
            (F, "53560-5", "ACETAMINOFEN TAB X 500 MG", 4, 1200),
            (F, "53560-5", "ACETAMINOFEN TAB X 500 MG", 6, 1800),
        ]
        _, trazas, _ = _armar([_objecion("53560-5", "ACETAMINOFEN TABLETAS 500MG", 1800)], lineas)
        assert trazas[0]["unitario_dgh"] == 300


class TestElArchivo:
    def test_las_columnas_fijas_del_formato(self):
        filas, _, _ = _armar(
            [
                _objecion("873431", "RADIOGRAFIA DE TOBILLO", 35988, "TA0801", registro=2),
                _objecion("M19275", "GLUCOMETRIA", 4700, "CO5701", registro=57, cxc=F2),
            ],
            [*_LINEAS, (F2, "903883H", "GLUCOMETRIA GLUCOSA SEMIAUTOMATIZADA", 1, 4700)],
        )
        uno, dos = filas
        assert (uno["CDCONSEC"], dos["CDCONSEC"]) == ("1", "2"), "un consecutivo por factura"
        assert uno["CDFECDOC"] == uno["CROFECOBJ"] == _FECHA
        assert (uno["CROCLAOBJ"], uno["GENUSUARIO4"]) == (0, "999")
        assert all(f["CTNCENCOS"] is None for f in filas), "siempre vacía (DGH-04)"
        assert all(f["CROTIPOBJ"] == 0 for f in filas), "sólo administrativas"
        assert uno["CRDOBSERV"] == (
            "TA0801 873431 RADIOGRAFIA DE TOBILLO: POSITIVA reg. 2: Se glosa.$35988"
        )

    def test_el_tipo_de_objecion_se_decide_por_factura(self):
        filas, _, _ = _armar(
            [
                _objecion("873431", "RADIOGRAFIA DE TOBILLO", 35988, "TA0801"),
                _objecion("M19275", "GLUCOMETRIA", 4700, "CL5301"),
            ]
        )
        assert {f["CROTIPOBJ"] for f in filas} == {2}, "CL junto con administrativas: mixta"

    def test_avisa_la_glosa_mayor_que_el_renglon_mas_caro_del_servicio(self):
        filas, _, servicios = _armar([_objecion("903895", "CREATININA EN SUERO", 30000)])
        (aviso,) = bot.topes_por_renglon(filas, servicios)
        assert "903895" in aviso and "$30.000" in aviso and "$23.798" in aviso
        assert filas[0]["CROVALOBJ"] == 30000, "avisa, no cambia el valor (DGH-08)"

    def test_avisa_si_el_export_no_trae_la_factura_completa(self, tmp_path):
        pdf = _pdf(
            tmp_path,
            [{"factura": "HUS500001", "registros": [_ANTEPIE], "valor_factura": 50_000_000}],
        )
        notificaciones = bot.leer_notificaciones([pdf])
        objeciones = bot.objeciones_de(notificaciones)
        filas, _, servicios = _armar(objeciones)
        avisos = bot.avisos_del_lote(notificaciones, objeciones, filas, servicios)
        assert any("Revisar que el export esté completo" in a for a in avisos)


# ─── El archivo y la pantalla ────────────────────────────────────────────────


def _export_dgh(ruta: Path, lineas) -> Path:
    wb = openpyxl.Workbook()
    wb.active.append(["SERVICIOS DGH", "DESCRIPCION INSTITUCIONAL", "SLNSERPRO_CUPS",
                      "DESCRIPCION CUPS", "CODIGO_MEDICAMENTO", "FACTURA", "CAT_SERVICIOS",
                      "Vr_SERVICIO", "SALDO_FACT"])  # fmt: skip
    for factura, codigo, desc, cant, valor, *cups in lineas:
        wb.active.append([codigo, desc, cups[0] if cups else codigo, desc, "", factura, cant, valor, 1])  # fmt: skip
    wb.save(str(ruta))
    return ruta


_LOTE = [_ANTEPIE, _COOMBS, _GLUCOMETRIA, _ENOXAPARINA, _BURETROL]
_TOTAL_LOTE = sum(r[3] for r in _LOTE)


def test_por_la_linea_de_comandos_cuadra_y_cumple_las_reglas(tmp_path):
    pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": _LOTE}])
    dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
    assert bot.main(["--pdf", str(pdf), "--servicios-dgh", str(dgh), "--fecha", "2026-11-10"]) == 0
    # Sin --salida, los dos archivos quedan junto al PDF, con la fecha de la
    # notificación en el nombre (DGH-11) y la del cargue adentro (G-01).
    salida = tmp_path / "OBJECIONES_POSITIVA_24102026.xlsx"
    cruce = tmp_path / "CRUCE_POSITIVA_24102026.xlsx"
    ws = openpyxl.load_workbook(str(salida)).active
    cols = [c.value for c in ws[1]]
    assert len(cols) == 16 and cols[12] == "CTNCENCOS"
    filas = [dict(zip(cols, r, strict=True)) for r in ws.iter_rows(min_row=2, values_only=True)]
    assert sum(f["CROVALOBJ"] for f in filas) == _TOTAL_LOTE
    assert [f["SLNSERPRO"] for f in filas] == [
        "873333",
        "911003",
        "903883H",
        "19950452-109",
        "FMQ0535-2",
    ]
    assert {f["CDCONSEC"] for f in filas} == {"1"}
    assert all(f["CDFECDOC"].date() == dt.date(2026, 11, 10) for f in filas)
    assert {"CRUCE", "REVISAR", "RESUMEN"} <= set(openpyxl.load_workbook(str(cruce)).sheetnames)


def test_con_otro_nombre_de_salida_el_cruce_queda_al_lado(tmp_path):
    pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": _LOTE}])
    dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
    salida = tmp_path / "otra" / "para_subir.xlsx"
    assert bot.main(["--pdf", str(pdf), "--servicios-dgh", str(dgh), "--salida", str(salida)]) == 0
    assert salida.is_file() and (tmp_path / "otra" / "CRUCE_para_subir.xlsx").is_file()


def test_un_pdf_danado_sale_con_error_y_sin_rastro_de_python(tmp_path, caplog):
    roto = tmp_path / "roto.pdf"
    roto.write_bytes(b"%PDF-1.4 esto no es un pdf de verdad")
    dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
    assert bot.main(["--pdf", str(roto), "--servicios-dgh", str(dgh)]) == 1
    assert "roto.pdf no se pudo abrir" in caplog.text


def test_un_pdf_que_no_cuadra_sale_con_error_y_sin_archivos(tmp_path):
    pdf = _pdf(tmp_path, [{"factura": "HUS500001", "registros": _LOTE, "total": 1}])
    dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS)
    assert bot.main(["--pdf", str(pdf), "--servicios-dgh", str(dgh)]) == 1
    assert not list(tmp_path.glob("OBJECIONES_*.xlsx"))


class TestLaPantalla:
    def test_reconoce_la_notificacion_y_no_se_la_quita_a_nadie(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        positiva = _pdf(tmp_path, [{"factura": "HUS500001", "registros": [_ANTEPIE]}])
        assert svc.detectar_entidad(positiva.read_bytes()).id == "positiva"
        assert svc.detectar_entidad(b"%PDF-1.4 cualquier cosa").id == "emssanar"
        assert "positiva" in {e["id"] for e in svc.catalogo_entidades()}
        assert svc.entidad_por_id("positiva").formato == "pdf"

    def test_el_pdf_danado_es_un_error_que_el_auditor_entiende(self, tmp_path):
        """Con la entidad escogida a mano, un PDF dañado llegaba al bot y el
        error de pymupdf salía como error del servidor."""
        from app.services import objeciones_dgh_service as svc

        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS).read_bytes()
        with pytest.raises(svc.ErrorObjeciones, match="no se pudo abrir"):
            svc.procesar(b"%PDF-1.4 esto no es un pdf de verdad", dgh, entidad_id="positiva")

    def test_de_punta_a_punta(self, tmp_path):
        from app.services import objeciones_dgh_service as svc

        uno = _pdf(tmp_path, [{"factura": "HUS500001", "registros": _LOTE}]).read_bytes()
        dgh = _export_dgh(tmp_path / "dgh.xlsx", _LINEAS).read_bytes()
        r = svc.procesar([uno, uno], dgh, fecha="2026-11-10")  # el mismo PDF dos veces
        assert r.entidad_id == "positiva" and r.objeciones == 5, "la repetida se lee una vez"
        assert r.valor_total == _TOTAL_LOTE
        assert r.reglas_ok, r.fallas_reglas
        assert r.nombre_objeciones == "OBJECIONES_POSITIVA_10112026.xlsx"
        assert any("M19275 de POSITIVA → 903883H del DGH" in a for a in r.avisos)
        ws = openpyxl.load_workbook(io.BytesIO(r.objeciones_xlsx)).active
        assert [c.value for c in ws["K"]][1:] == [
            "873333",
            "911003",
            "903883H",
            "19950452-109",
            "FMQ0535-2",
        ]
