"""El banco de pruebas del script «Oro PRO» (04-12-2026): un solo script, probado antes de entregarlo.

Yesid, 04-12-2026: «si le subo mil fotos me va a abrir mil PR con mil SCRITP […] la idea es hacer algo que pase
pruebas que con un solo scritp ya estemos seguros de que va a funcionar». Esto es ese banco:

1. **Compila.** El código del script (sin comentarios) es el mismo que compiló sin errores ni avisos en el compilador
   de TradingView: lo anota ``python -m mercados.oro.tradingview.compilar … --anotar`` en ``compilados.json``. Si
   alguien cambia el código y no lo vuelve a compilar, esta prueba sale en rojo.
2. **La copia dice lo mismo que el script.** ``mapa.py`` copia en Python el mapa y el tablero «Ahora»: los mismos
   textos, los mismos ajustes de fábrica y las mismas constantes.
3. **Nada se ve mal en ningún minuto.** En cada minuto de las semanas de velas reales (Dukascopy, desde el
   25-10-2026; con cada foto nueva se agregan las de su día) y de semanas armadas a propósito (con saltos de precio,
   compras de la Ruptura que salen en el stop en la hora del toque, el viernes y a las 5 velas): ninguna etiqueta
   montada en otra ni lejos de su línea, ningún texto más largo de lo que cabe, ningún «NaN», el cono no pasa del
   cierre y la Ruptura dice lo mismo que su regla.
4. **El banco sí ve los errores.** Con los dos que encontró el 04-12 puestos de nuevo (y uno más, inventado, en la
   salida a las 5 velas), las mismas semanas salen con problemas.
5. **Las fotos son casos.** Los números de las capturas de TradingView (desde el 04-12) salen en el banco
   (``tests/golden/oro_capturas_tradingview.json``), con los centavos de diferencia entre Dukascopy y Tickmill.

No es una recomendación (G-47).
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import json
import math
import random
import re
import sys
import types
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mercados.oro.tradingview import compilar as K
from mercados.oro.tradingview import cono as C
from mercados.oro.tradingview import mapa as M
from mercados.oro.tradingview import replica as R

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "mercados" / "oro" / "tradingview"
ESTRATEGIA = CARPETA / "oro_pro_estrategia.pine"
SCRIPTS = sorted(CARPETA.glob("*.pine"))
CAPTURAS = json.loads(
    (RAIZ / "tests" / "golden" / "oro_capturas_tradingview.json").read_text(encoding="utf-8")
)
DESDE = 3000  # las primeras velas calientan los promedios (la EMA de 200, el ATR de 200 velas de 1 hora)


def _pine() -> str:
    return ESTRATEGIA.read_text(encoding="utf-8")


# ───────────────────────────── 1. Compila, y sin datos personales ─────────────────────────────


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_el_script_es_el_que_compilo_sin_errores_ni_avisos(script: Path):
    registro = json.loads(K.COMPILADOS.read_text(encoding="utf-8"))
    anotado = registro.get(script.name)
    assert anotado, (
        f"{script.name} nunca se compiló: python -m mercados.oro.tradingview.compilar {script} --anotar"
    )
    assert anotado["errores"] == 0 and anotado["avisos"] == 0
    assert K.huella(script.read_text(encoding="utf-8")) == anotado["huella"], (
        f"El código de {script.name} cambió desde que compiló el {anotado['compilado']}. Compílelo de nuevo: "
        f"python -m mercados.oro.tradingview.compilar {script.relative_to(RAIZ)} --anotar"
    )


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_al_compilador_no_le_llegan_datos_personales(script: Path):
    fuente = script.read_text(encoding="utf-8")
    codigo = K.sin_comentarios(fuente)
    assert codigo.count("\n") == fuente.count(
        "\n"
    )  # los renglones de los errores son los del archivo
    assert codigo.startswith("//@version=6")
    assert K.datos_personales(codigo) == []
    # Los comentarios sí los traen: por eso se quitan.
    assert "motor-glosas-hus" in fuente and "motor-glosas-hus" not in codigo


def test_sin_comentarios_deja_los_textos_y_los_renglones():
    fuente = '//@version=6\n// de Yesid\nx = "a // b" // nota\ny = \'c\' + "d\\"//e"\n'
    assert K.sin_comentarios(fuente) == '//@version=6\n\nx = "a // b" \ny = \'c\' + "d\\"//e"\n'
    # Un comentario no cambia la huella; el código sí.
    assert K.huella(fuente) == K.huella(fuente.replace("// nota", "// otra nota"))
    assert K.huella(fuente) != K.huella(fuente.replace('"a // b"', '"a // c"'))


def test_con_datos_personales_no_se_manda_nada(monkeypatch: pytest.MonkeyPatch):
    def no_llamar(*args, **kwargs):  # pragma: no cover - si se llama, la prueba falla
        raise AssertionError("se intentó mandar el script")

    monkeypatch.setattr(K.urllib.request, "urlopen", no_llamar)
    for texto in (
        '"Hola Yesid"',
        '"SINAC"',
        '"correo@dominio.com"',
        '"cédula 1098765432"',
        '"motor-glosas"',
    ):
        with pytest.raises(ValueError, match="datos personales"):
            K.compilar(f'//@version=6\nindicator("x")\nlabel.new(0, 0, {texto})\n')
    assert K.datos_personales('//@version=6\nindicator("x")\nx = 100000\n') == []


def test_lo_que_dice_el_compilador_sale_con_su_renglon():
    respuesta = {
        "success": True,
        "result": {
            "errors2": [
                {
                    "start": {"line": 3, "column": 5},
                    "message": 'Undeclared identifier "{name}"',
                    "ctx": {"name": "x"},
                }
            ],
            "warnings2": [
                {
                    "start": {"line": 96, "column": 44},
                    "message": "math.sum should be called on each bar",
                }
            ],
        },
    }
    res = K.leer_respuesta(respuesta)
    assert res.errores == ['renglón 3:5: Undeclared identifier "x"']
    assert res.avisos == ["renglón 96:44: math.sum should be called on each bar"]
    assert not res.limpio
    assert K.leer_respuesta({"success": True, "result": {"variables2": []}}).limpio
    caido = K.leer_respuesta({"success": False, "reason": "algo raro"})
    assert not caido.limpio and caido.errores == ["algo raro"]


def test_el_programa_termina_en_0_1_o_2(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys):
    script = tmp_path / "x.pine"
    script.write_text('//@version=6\nindicator("x")\n', encoding="utf-8")
    monkeypatch.setattr(K, "COMPILADOS", tmp_path / "compilados.json")
    monkeypatch.setattr(K, "compilar", lambda fuente: K.Resultado(True))
    assert K.main([str(script), "--anotar"]) == 0
    assert json.loads((tmp_path / "compilados.json").read_text(encoding="utf-8"))["x.pine"][
        "huella"
    ] == K.huella(script.read_text(encoding="utf-8"))
    monkeypatch.setattr(
        K, "compilar", lambda fuente: K.Resultado(True, avisos=["renglón 1:1: ojo"])
    )
    assert K.main([str(script)]) == 1

    def sin_red(fuente: str) -> K.Resultado:
        raise OSError("sin red")

    monkeypatch.setattr(K, "compilar", sin_red)
    assert K.main([str(script)]) == 2
    assert "sin red" in capsys.readouterr().out


# ───────────────────────────── 2. La copia dice lo mismo que el script ─────────────────────────────

#: Las palabras que mapa.py usa por dentro y no salen en el gráfico.
_INTERNAS = {"columna", "encima", "hora"}


def _textos_de(funcion: ast.AST) -> set[str]:
    """Los textos entre comillas de una función de mapa.py, sin su explicación, sin las claves de los diccionarios
    (``ru["tocada"]``) y sin las palabras internas."""
    padres = {hijo: padre for padre in ast.walk(funcion) for hijo in ast.iter_child_nodes(padre)}
    textos: set[str] = set()
    for nodo in ast.walk(funcion):
        if not (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)):
            continue
        padre = padres.get(nodo)
        if isinstance(padre, ast.Expr) or isinstance(padre, (ast.Subscript, ast.JoinedStr)):
            continue  # la explicación de la función, una clave o un texto con {}
        if nodo.value not in _INTERNAS:
            textos.add(nodo.value)
    return textos


def _funciones_del_mapa() -> dict[str, ast.AST]:
    arbol = ast.parse(Path(M.__file__).read_text(encoding="utf-8"))
    funciones: dict[str, ast.AST] = {}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef):
            funciones[nodo.name] = nodo
    return funciones


def test_la_copia_escribe_los_mismos_textos_que_el_script():
    """Cada texto que la copia pone en una etiqueta o en el tablero está, tal cual, en el script."""
    pine = _pine()
    funciones = _funciones_del_mapa()
    faltan = []
    for nombre in (
        "_frenos",
        "poner",
        "dibujar",
        "nivel_del_dia",
        "_tablero",
        "_en_r",
        "_texto_ruptura",
    ):
        for texto in _textos_de(funciones[nombre]):
            en_pine = (
                '"' + texto.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"') + '"'
            )
            if en_pine not in pine:
                faltan.append(f"{nombre}: {en_pine}")
    assert faltan == []
    # Los niveles del día, con su nombre completo y el corto, en el mismo llamado.
    for completo, corto in M.NIVELES_DEL_DIA.items():
        assert f'"{completo}", "{corto}", ' in pine, completo


def _defecto(variable: str) -> str:
    m = re.search(rf"^{variable} = input\.\w+\(([^,]+),", _pine(), re.M)
    assert m, variable
    return m.group(1).strip()


def test_los_ajustes_de_fabrica_y_las_constantes_son_los_del_script():
    aj = M.Ajustes()
    for variable, valor in {
        "verPlanPro": aj.ver_plan_pro,
        "verPlanRup": aj.ver_plan_rup,
        "verNoche": aj.ver_noche,
        "verDia": aj.ver_dia,
        "verCono": aj.ver_cono,
        "verAhora": aj.ver_ahora,
    }.items():
        assert _defecto(variable) == str(valor).lower(), variable
    for variable, valor in {
        "riesgoPct": aj.riesgo_pct,
        "onzasPorLote": aj.onzas_por_lote,
        "loteMinimo": aj.lote_minimo,
    }.items():
        assert float(_defecto(variable)) == valor, variable
    pine = _pine()
    assert re.search(rf"^LARGO_ETIQUETA = {M.LARGO_ETIQUETA}$", pine, re.M)
    assert re.search(rf"^VELAS_VISTA = {M.VELAS_VISTA}$", pine, re.M)
    assert f"int largo = verAhora ? LARGO_ETIQUETA : {100_000}" in pine
    assert "LARGO_ETIQUETA if ver_ahora else 100_000" in Path(M.__file__).read_text(
        encoding="utf-8"
    )


def test_el_renglon_de_los_filtros_cabe_con_los_cuatro_que_pueden_frenar():
    """La EMA nunca frena la entrada posible (la vela que cierra un centavo más allá queda del lado bueno de la EMA),
    así que lo más largo es con la temporalidad mayor, el RSI, el ADX y el horario a la vez: justo 48."""
    p = dataclasses.replace(R.Parametros(), usar_adx=True)
    g = types.SimpleNamespace(
        aj=M.Ajustes(estrategia=p),
        ema_t=[100.0],
        htf_c=[1.0],
        htf_m=[2.0],
        rsi=[80.0],
        adx=[5.0],
        en_horario=[False],
    )
    corto = M._frenos(g, 0, 1, 101.0, corto=True)
    assert corto == "temporalidad mayor, RSI, ADX y horario"
    assert len("no pasan: " + corto) == M.ANCHO_TABLERO
    assert (
        M._frenos(g, 0, 1, 101.0)
        == "temporalidad mayor a la baja; RSI 70 o más; ADX bajo el mínimo; fuera del horario"
    )
    assert M._frenos(g, 0, 1, 99.0, corto=True).startswith(
        "la EMA, "
    )  # solo si el precio queda del otro lado


# ───────────────────────────── 3. Nada se ve mal en ningún minuto ─────────────────────────────


@pytest.fixture(scope="module")
def velas_reales():
    filas = M.leer_velas(RAIZ / CAPTURAS["datos"])
    return M.velas_tradingview(filas, CAPTURAS["ajuste_precio"])


def _sin_problemas(res: M.Resultado) -> list[str]:
    return [f"{clase}: {texto}" for clase, lista in res.problemas.items() for _, texto in lista[:5]]


@pytest.mark.parametrize(
    "aj",
    [
        M.Ajustes(saldo=7632.82),
        M.Ajustes(saldo=7632.82, estrategia=dataclasses.replace(R.Parametros(), usar_adx=True)),
        M.Ajustes(saldo=7632.82, ver_ahora=False),
    ],
    ids=["de fabrica", "con ADX", "sin tablero"],
)
def test_en_las_semanas_reales_nada_se_ve_mal(velas_reales, aj: M.Ajustes):
    g = M.preparar(*velas_reales, aj)
    res = M.correr(g, DESDE)
    assert res.minutos > 37_000
    assert _sin_problemas(res) == []
    if aj.ver_ahora:
        assert res.largo_maximo <= M.LARGO_ETIQUETA and res.ancho_maximo <= M.ANCHO_TABLERO
        assert (
            res.juntadas > 1000 and res.con_ocultos > 100
        )  # hubo etiquetas que juntar, y algunas no cabían


def _semanas(n_semanas: int, semilla: int, base: float = 2.5e-4, saltos: float = 0.004):
    """Velas de 1 minuto armadas a propósito, con la sesión de Tickmill (domingo 18:02 a viernes 16:56) desde el
    domingo 05-01-2025: el movimiento de cada minuto sigue el perfil de las medias horas, y de vez en cuando salta
    12 veces lo normal (para que haya compras que salen en el stop en la misma hora del toque)."""
    azar = random.Random(semilla)
    t0 = 1736035200  # domingo 05-01-2025 00:00 (hora de Nueva York contada como UTC)
    t, o, h, lo, c = [], [], [], [], []
    precio = 2600.0
    for minuto_total in range(n_semanas * 7 * 1440):
        tt = t0 + minuto_total * 60
        if not M.en_sesion(tt):
            continue
        sigma = base * C.factor((tt % 86400) // 60) * C.RAIZ_PI_MEDIOS
        paso = azar.gauss(0.0, sigma)
        if saltos and azar.random() < saltos:
            paso += azar.choice((-1, 1)) * 12 * sigma
        abre, cierra = precio, precio * math.exp(paso)
        t.append(tt)
        o.append(abre)
        h.append(max(abre, cierra) + abs(azar.gauss(0, sigma)) * precio * 0.5)
        lo.append(min(abre, cierra) - abs(azar.gauss(0, sigma)) * precio * 0.5)
        c.append(cierra)
        precio = cierra
    return t, o, h, lo, c


#: Semillas donde, con 4 semanas, el viernes a las 16:00 cae en medio de una vela de 1 hora con una orden pendiente
#: (las encontró el banco el 04-12, buscando entre 70).
SEMILLAS_VIERNES = (14, 40, 60)
#: Semanas tranquilas donde una compra de la Ruptura llega a las 5 velas de 1 hora: la única de 24 semillas probadas
#: el 04-12. En las semanas reales (hasta el 07-12) y en las demás armadas, todas salieron antes, en el stop.
CINCO_VELAS = {"n_semanas": 4, "semilla": 7, "base": 6e-5}


def _motivos(g: M.Grafico) -> set[str]:
    """Por qué salieron, en la hora que corre, las compras de la Ruptura."""
    return {r["sal_por"] for r in g.rup[DESDE:] if r["salio"]}


def test_en_semanas_armadas_nada_se_ve_mal():
    g = M.preparar(*_semanas(8, 0), M.Ajustes())
    res = M.correr(g, DESDE)
    assert _sin_problemas(res) == []
    assert res.largo_maximo <= M.LARGO_ETIQUETA and res.ancho_maximo <= M.ANCHO_TABLERO
    # Hubo compras que salieron en el stop en la misma hora del toque y que la regla de 1 hora daba por compradas
    # (31 minutos y 295 el 04-12), y compras que salieron en el stop que sube.
    rup = g.rup[DESDE:]
    assert sum(r["tocada"] and r["fuera"] for r in rup) > 5
    assert sum(r["ya_salio"] for r in rup) > 50
    assert "en el stop" in _motivos(g)


@pytest.mark.parametrize("semilla", SEMILLAS_VIERNES)
def test_el_viernes_el_mapa_y_la_regla_dicen_lo_mismo(semilla: int):
    g = M.preparar(*_semanas(4, semilla), M.Ajustes())
    assert M.revisar_ruptura(g, DESDE) == []
    assert "el viernes" in _motivos(g)


def test_la_compra_que_llega_a_las_5_velas_se_ve_bien():
    g = M.preparar(*_semanas(**CINCO_VELAS), M.Ajustes())
    res = M.correr(g, DESDE)
    assert _sin_problemas(res) == []
    assert "a las 5 velas" in _motivos(g)


# ───────────────────────────── 4. El banco sí ve los errores ─────────────────────────────


def _mapa_con(cambios: list[tuple[str, str]]) -> types.ModuleType:
    """Una copia de mapa.py con un error puesto a propósito."""
    fuente = Path(M.__file__).read_text(encoding="utf-8")
    for antes, despues in cambios:
        assert fuente.count(antes) == 1, f"mapa.py cambió: ya no está «{antes}»"
        fuente = fuente.replace(antes, despues)
    modulo = types.ModuleType("mapa_con_error")
    modulo.__dict__["__file__"] = M.__file__
    sys.modules["mapa_con_error"] = modulo
    try:
        exec(compile(fuente, "mapa_con_error", "exec"), modulo.__dict__)
    finally:
        del sys.modules["mapa_con_error"]
    return modulo


def test_el_banco_ve_el_viernes_contado_por_minuto():
    """Hasta el 04-12, el mapa miraba el viernes en el minuto (16:00) y la regla en la vela de 1 hora (la de las
    16:02 en Tickmill). A las 16:00 y a las 16:01 el mapa decía «el viernes ya no compra» y la regla compraba."""
    viejo = _mapa_con(
        [
            (
                "viernes = _es_viernes_tarde(hora)",
                "viernes = g.dia[i] == 6 and g.minuto[i] >= 16 * 60",
            )
        ]
    )
    for semilla in SEMILLAS_VIERNES:
        velas = _semanas(4, semilla)
        assert viejo.revisar_ruptura(viejo.preparar(*velas, viejo.Ajustes()), DESDE), semilla


def test_el_banco_ve_las_5_velas_mal_contadas():
    """Un error puesto a propósito (no pasó): si el mapa contara una vela de más, a la hora de salir seguiría
    diciendo «comprada» y la regla ya habría salido."""
    viejo = _mapa_con(
        [
            (
                "r.en_curso + 1 >= 5 or abre_hora <= stop_sube",
                "r.en_curso + 1 >= 6 or abre_hora <= stop_sube",
            )
        ]
    )
    problemas = viejo.revisar_ruptura(
        viejo.preparar(*_semanas(**CINCO_VELAS), viejo.Ajustes()), DESDE
    )
    assert any(
        "salió a las 5 velas en esta hora y el mapa no lo dice" in texto for _, texto in problemas
    )


def test_el_banco_ve_la_compra_que_vuelve_despues_de_salir():
    """Sin la «salida vista», una compra que el mapa vio salir en el stop en la hora del toque volvía a salir como
    «comprada desde» en la hora siguiente, porque la regla de 1 hora (sin minutos) la seguía dando por comprada."""
    viejo = _mapa_con(
        [
            (
                "ya_salio = not tocada and not math.isnan(vista_ent) and (sigue_regla or reciente)",
                "ya_salio = False",
            )
        ]
    )
    velas = _semanas(8, 0)
    problemas = viejo.revisar_ruptura(viejo.preparar(*velas, viejo.Ajustes()), DESDE)
    assert any("ya había salido" in texto for _, texto in problemas)


# ───────────────────────────── 5. Las fotos son casos ─────────────────────────────


def _numeros(texto: str) -> list[float]:
    """Los números como los escribe el script (3.786,85; −0,32)."""
    return [
        float(x.replace(".", "").replace(",", ".").replace("−", "-"))
        for x in re.findall(r"−?\d{1,3}(?:\.\d{3})*,\d+", texto)
    ]


def _filtros(nombres: list[str]) -> str:
    """El renglón «Filtros ahora» con los filtros que frenaban en la foto: «no pasan: RSI, ADX y horario»."""
    if not nombres:
        return "pasan"
    return "no pasan: " + (
        nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]
    )


def _precio_en(
    etiquetas: list[M.Etiqueta], nombre: str
) -> tuple[float, M.Etiqueta] | tuple[None, None]:
    patron = re.compile(r"(?<![\w.])" + re.escape(nombre) + r" (−?\d{1,3}(?:\.\d{3})*,\d{2})")
    for e in etiquetas:
        m = patron.search(e.texto)
        if m:
            return _numeros(m.group(1))[0], e
    return None, None


@pytest.fixture(scope="module")
def grafico_real(velas_reales):
    return M.preparar(*velas_reales, M.Ajustes())


def _comparar_con_la_foto(grafico: M.Grafico, foto: dict) -> None:
    """El tablero «Ahora» y las etiquetas del banco en el minuto de la foto, contra lo que se leía en ella."""
    # Una foto tomada en plena noticia trae sus propias tolerancias, con el porqué en «se_leia».
    propias = foto.get("tolerancias", {})
    assert set(propias) <= set(CAPTURAS["tolerancias"]), "tolerancia que no existe"
    tol = {**CAPTURAS["tolerancias"], **propias}
    g = copy.copy(grafico)
    g.aj = M.Ajustes(saldo=foto["saldo"])  # el saldo solo cambia el lote
    hora = datetime.fromisoformat(foto["ultima_vela"]).replace(tzinfo=UTC)
    i = g.t.index(int(hora.timestamp()))
    # El título del tablero dice la hora del cierre de la última vela.
    assert M.hhmm(g.t[i] + 60) == foto["foto"]
    m = M.dibujar(g, i)
    tablero = [v for _, v in m.tablero]
    esperado = foto["tablero"]

    color = "verde" if esperado["supertrend"] == "al alza" else "rojo"
    assert tablero[0] == f"Supertrend {esperado['supertrend']} ({color})"
    senal = esperado["senal"]
    compra = senal["lado"] == "compra"
    assert tablero[1].startswith("Compra si cierra > " if compra else "Venta si cierra < ")
    assert ("(la EMA; a " in tablero[1]) == senal["la_ema"]
    nivel, distancia = _numeros(tablero[1])
    assert nivel == pytest.approx(senal["nivel"], abs=tol["precio"])
    assert distancia == pytest.approx(senal["a"], abs=tol["distancia"])
    assert tablero[2] == _filtros(esperado["filtros"])  # los de la foto, en corto
    lote, stop = _numeros(tablero[3])
    assert lote == pytest.approx(esperado["lote"], abs=tol["lote"])
    assert stop == pytest.approx(esperado["stop"], abs=tol["stop"])
    if esperado["operacion"] == "por fuera":
        assert tablero[4] == "Por fuera"
    else:
        assert tablero[4].startswith("Comprado desde ")
        entrada = esperado["operacion"]["entrada"]
        assert _numeros(tablero[4])[0] == pytest.approx(entrada, abs=tol["precio"])

    ru, texto = esperado["ruptura"], tablero[5]
    if ru["estado"] == "orden":
        assert texto.startswith("orden en ") and texto.endswith(f" · vale {ru['vale']} h")
        assert _numeros(texto)[0] == pytest.approx(ru["nivel"], abs=tol["precio"])
    elif ru["estado"] == "compró":
        assert texto.startswith("compró ") and f" a las {ru['hora']} · stop " in texto
        entrada, stop_r = _numeros(texto)
        assert entrada == pytest.approx(ru["entrada"], abs=tol["precio"])
        assert stop_r == pytest.approx(ru["stop"], abs=tol["precio"])
    elif ru["estado"] == "salió":
        assert texto.startswith("salió en el stop ") and f" a las {ru['hora']} (" in texto
        precio, rr = _numeros(texto)
        assert precio == pytest.approx(ru["precio"], abs=tol["precio"])
        assert rr == pytest.approx(ru["r"], abs=tol["r"])
    else:  # la que salió en una hora anterior: la regla de 1 hora ya la cerró
        assert texto.startswith("salió en el stop a ")
        precio, rr = _numeros(texto)
        assert precio == pytest.approx(ru["precio"], abs=tol["precio"])
        assert rr == pytest.approx(ru["r"], abs=tol["r"])

    if "fila_noche" in esperado:
        assert tablero[6] == esperado["fila_noche"]
    assert _numeros(tablero[7]) == [esperado["media_hora"]]
    for de_banco, de_foto in zip(_numeros(tablero[8]), esperado["proxima_hora"], strict=True):
        assert de_banco == pytest.approx(de_foto, rel=tol["cono_relativo"])
    ayer_y_noche = _numeros(tablero[9]) + _numeros(tablero[10])
    for de_banco, de_foto in zip(ayer_y_noche, esperado["ayer"] + esperado["noche"], strict=True):
        assert de_banco == pytest.approx(de_foto, abs=tol["precio"])

    # Las etiquetas: cada una con su precio (sola o junto a otra), y «frenada» solo si en la foto lo decía (la del
    # 07-12 fue la primera con los filtros en «pasan»: la venta posible iba sin «frenada»).
    for etiqueta in foto["etiquetas"]:
        precio, e = _precio_en(m.etiquetas, etiqueta["nombre"])
        assert precio is not None, f"falta «{etiqueta['nombre']}»"
        assert precio == pytest.approx(etiqueta["precio"], abs=tol["precio"]), etiqueta["nombre"]
        frenada = re.search(re.escape(etiqueta["nombre"]) + r" −?[\d.]+,\d{2} · frenada", e.texto)
        assert bool(frenada) == bool(etiqueta.get("frenada")), etiqueta["nombre"]
    for nombre in foto.get("sin", []):
        assert _precio_en(m.etiquetas, nombre) == (None, None), f"sobra «{nombre}»"
    # Y nada se ve mal en ese minuto.
    assert M.revisar(g, m) == []


def _dia_y_hora(foto: dict) -> str:
    """«07-12 08:47»: la foto por su día y la hora del título del tablero."""
    return f"{foto['ultima_vela'][8:10]}-{foto['ultima_vela'][5:7]} {foto['foto']}"


@pytest.mark.parametrize("foto", CAPTURAS["capturas"], ids=_dia_y_hora)
def test_las_fotos_salen_en_el_banco(grafico_real, foto: dict):
    _comparar_con_la_foto(grafico_real, foto)


def _alterada(hora: str, cambio) -> dict:
    foto = copy.deepcopy(next(f for f in CAPTURAS["capturas"] if f["foto"] == hora))
    cambio(foto)
    return foto


def _como_a_las_14_30(foto: dict) -> None:  # la orden todavía pendiente, ya tocada a las 14:09
    foto["tablero"]["ruptura"] = {"estado": "orden", "nivel": 3777.98, "vale": 3}


def _como_a_las_15_22(foto: dict) -> None:  # la compra todavía dibujada, ya salida a las 15:03
    del foto["sin"]
    foto["etiquetas"].append({"nombre": "Ruptura: comprada desde", "precio": 3777.98})


def _con_la_venta_frenada(foto: dict) -> None:
    """A las 08:47 del 07-12 los filtros pasaban: la etiqueta de la venta no decía «frenada»."""
    next(e for e in foto["etiquetas"] if e["nombre"] == "Venta posible <")["frenada"] = True


def _con_la_venta_sin_frenar(foto: dict) -> None:
    """A las 08:36 del 09-12 la temporalidad mayor frenaba: la etiqueta de la venta sí decía «frenada»."""
    del next(e for e in foto["etiquetas"] if e["nombre"] == "Venta posible <")["frenada"]


def _con_la_ruptura_como_a_las_13_55(foto: dict) -> None:
    """A las 14:07 la salida de las 13:05 ya era de una hora anterior: el renglón ya no decía la hora."""
    foto["tablero"]["ruptura"] = {"estado": "salió", "precio": 3780.08, "hora": "13:05", "r": -1.00}


@pytest.mark.parametrize(
    "foto",
    [
        _alterada("14:30", _como_a_las_14_30),
        _alterada("15:22", _como_a_las_15_22),
        _alterada("16:21", lambda f: f["tablero"]["senal"].update(nivel=3787.85)),
        _alterada("13:50", lambda f: f["tablero"].update(filtros=["temporalidad mayor"])),
        _alterada("10:58", lambda f: f["etiquetas"].append({"nombre": "TP1", "precio": 3700.0})),
        _alterada("08:47", _con_la_venta_frenada),
        _alterada("08:36", _con_la_venta_sin_frenar),
        _alterada("13:55", lambda f: f["tablero"]["ruptura"].update(hora="13:06")),
        _alterada("14:07", _con_la_ruptura_como_a_las_13_55),
    ],
    ids=[
        "14:30 como el script viejo",
        "15:22 como el script viejo",
        "16:21 con la entrada 1 USD más arriba",
        "13:50 sin el horario",
        "10:58 con un TP1 que no hay",
        "07-12 08:47 con la venta frenada",
        "09-12 08:36 con la venta sin frenar",
        "09-12 13:55 con la salida de la Ruptura un minuto después",
        "09-12 14:07 con la Ruptura como a las 13:55",
    ],
)
def test_con_lo_que_mostraba_el_script_viejo_las_fotos_fallan(grafico_real, foto: dict):
    """La prueba de las fotos no pasa «por pasar»: con lo que mostraban los scripts viejos a las 14:30 y a las
    15:22, o con un número, un filtro o una etiqueta que la foto no tenía (o un «frenada» que decía o no decía, o
    la salida de la Ruptura en otro minuto), falla."""
    with pytest.raises(AssertionError):
        _comparar_con_la_foto(grafico_real, foto)
