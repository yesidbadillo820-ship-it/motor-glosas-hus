"""Prepara el modelo 3D de D.A.N.Y para el motor (02-12-2026, P-291).

QUÉ ES
    D.A.N.Y, en Navidad, es el muñeco de nieve de la imagen de Yesid. Él mismo lo
    pasó a 3D con TRELLIS (Hugging Face), desde su celular, y mandó el archivo
    (`.glb`). El motor lo muestra en la esquina con `static/dany3d.js`.

    Esta herramienta deja ese archivo listo para el motor, sin cambiar la forma
    del muñeco:
      · la foto de su color pasa de PNG a JPG (pesa la mitad y se ve igual);
      · si la foto es más grande de lo que hace falta, se achica a 512 puntos de
        lado. En el botón el muñeco mide 80 puntos: con 512 se ve idéntico que con
        1024 (se comparó foto a foto el 02-12-2026) y el archivo pesa menos de
        500 KB, el tope de .pre-commit-config.yaml;
      · la lista de triángulos usa números cortos cuando caben (la mitad de
        bytes; los triángulos son los mismos).
    Al final revisa que el archivo traiga solo lo que el motor sabe leer: una
    sola pieza, con su foto de color. Lo mismo comprueba la prueba
    `tests/test_frontend/test_dany_en_3d.py` sobre el archivo del motor.

EL BRAZO QUE FALTABA (--espejar-rama, 02-12-2026)
    El primer modelo de TRELLIS salió con un solo brazo. En la imagen de Yesid,
    la rama izquierda pasa por encima del menú del visor y es café oscura sobre
    fondo gris oscuro: TRELLIS la borró casi toda al quitar el fondo. Yesid:
    «es que solo salio con un solo brazo». Con --espejar-rama se copia la rama
    derecha al otro lado, en espejo respecto del centro del cuerpo y un poco
    metida en él para que no se vea el corte. Yesid vio el resultado: «me gusta
    la propuesta». La rama son los triángulos con todos sus vértices más allá de
    X_CORTE y a la altura de los brazos (las medidas de ese modelo).

LOS BOTONES TORCIDOS (--enderezar-botones, 02-12-2026)
    En la imagen de Yesid el muñeco tiene 3 botones en línea, en el centro del
    pecho. TRELLIS le puso 4, en zigzag. Yesid: «los botones salieron
    torcidos». Los botones tienen relieve (como carboncitos): pintura negra
    sobre un bulto de la malla. Con --enderezar-botones:
      · al cuarto botón (el de la derecha) y al de abajo se les aplana el bulto
        y se les borra la pintura con la nieve de alrededor;
      · el de abajo vuelve a la línea del de arriba y el del medio, a la misma
        distancia: con el bulto y la pintura del botón del medio, copiados.
    El de arriba y el del medio quedan como venían. Las medidas (BOTON_*,
    CENTRO_BOLA, RADIO_BOLA) son las de ese modelo; si no las encuentra, no
    toca nada y lo dice.

CÓMO SE USA (si Yesid manda otro muñeco)
    python -I tools/preparar_modelo_dany.py <entrada.glb> static/dany/<nombre>.glb [--espejar-rama] [--enderezar-botones]

    Después se cambia el nombre en `static/dany3d.js` (MODELO) y en
    `static/dany/LEEME.md`. Un nombre nuevo hace que ningún navegador se quede
    con el muñeco viejo.
"""

from __future__ import annotations

import io
import json
import math
import struct
import sys
from pathlib import Path

MAGIA = b"glTF"
TROZO_JSON = 0x4E4F534A
TROZO_BIN = 0x004E4942

# Los tipos de número del formato: 5121 = byte, 5123 = entero corto, 5125 = entero
# largo, 5126 = decimal.
_TAMANO = {5121: 1, 5123: 2, 5125: 4, 5126: 4}
_FORMATO = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}
_COMPONENTES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def leer_glb(datos: bytes) -> tuple[dict, bytes]:
    """La descripción (JSON) y el bloque binario de un archivo .glb."""
    if len(datos) < 20:
        raise ValueError("el archivo es demasiado corto para ser un modelo 3D")
    magia, version, total = struct.unpack("<4sII", datos[:12])
    if magia != MAGIA or version != 2:
        raise ValueError("no es un modelo GLB 2.0")
    if total != len(datos):
        raise ValueError("el archivo está incompleto (dice medir otra cosa)")
    largo_json, tipo_json = struct.unpack("<II", datos[12:20])
    if tipo_json != TROZO_JSON:
        raise ValueError("falta la descripción del modelo")
    descripcion = json.loads(datos[20 : 20 + largo_json])
    pos = 20 + largo_json
    if pos + 8 > len(datos):
        raise ValueError("falta el bloque de datos del modelo")
    largo_bin, tipo_bin = struct.unpack("<II", datos[pos : pos + 8])
    if tipo_bin != TROZO_BIN:
        raise ValueError("falta el bloque de datos del modelo")
    return descripcion, datos[pos + 8 : pos + 8 + largo_bin]


def escribir_glb(descripcion: dict, binario: bytes) -> bytes:
    """Arma el .glb: la descripción y los datos, cada bloque alineado a 4 bytes."""
    texto = json.dumps(descripcion, separators=(",", ":")).encode("utf-8")
    texto += b" " * (-len(texto) % 4)
    binario = bytes(binario) + b"\0" * (-len(binario) % 4)
    total = 12 + 8 + len(texto) + 8 + len(binario)
    return (
        struct.pack("<4sII", MAGIA, 2, total)
        + struct.pack("<II", len(texto), TROZO_JSON)
        + texto
        + struct.pack("<II", len(binario), TROZO_BIN)
        + binario
    )


def _vistas(descripcion: dict, binario: bytes) -> list[bytes]:
    return [
        binario[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]]
        for v in descripcion["bufferViews"]
    ]


def _rearmar(descripcion: dict, vistas: list[bytes]) -> bytes:
    """Vuelve a juntar las vistas en un solo bloque, cada una alineada a 4 bytes."""
    nuevo = bytearray()
    for v, contenido in zip(descripcion["bufferViews"], vistas):
        nuevo.extend(b"\0" * (-len(nuevo) % 4))
        v["byteOffset"] = len(nuevo)
        v["byteLength"] = len(contenido)
        nuevo.extend(contenido)
    nuevo.extend(b"\0" * (-len(nuevo) % 4))
    descripcion["buffers"] = [{"byteLength": len(nuevo)}]
    return bytes(nuevo)


def aligerar(datos: bytes, lado_maximo: int = 512, calidad: int = 88) -> bytes:
    """El mismo muñeco, en menos bytes (ver arriba)."""
    from PIL import Image

    descripcion, binario = leer_glb(datos)
    vistas = _vistas(descripcion, binario)
    for img in descripcion.get("images", []):
        i = img["bufferView"]
        foto = Image.open(io.BytesIO(vistas[i])).convert("RGB")
        if max(foto.size) > lado_maximo:
            foto.thumbnail((lado_maximo, lado_maximo), Image.Resampling.LANCZOS)
        salida = io.BytesIO()
        foto.save(salida, "JPEG", quality=calidad, optimize=True, progressive=True)
        vistas[i] = salida.getvalue()
        img["mimeType"] = "image/jpeg"
    # Los triángulos con números cortos, si todos los vértices caben (menos de 65.535).
    for malla in descripcion.get("meshes", []):
        for prim in malla.get("primitives", []):
            if "indices" not in prim:
                continue
            acc = descripcion["accessors"][prim["indices"]]
            if (
                acc["componentType"] != 5125
                or acc.get("byteOffset", 0)
                or max(acc.get("max", [70000])) >= 65535
            ):
                continue
            i = acc["bufferView"]
            numeros = struct.unpack(f"<{acc['count']}I", vistas[i][: acc["count"] * 4])
            vistas[i] = struct.pack(f"<{acc['count']}H", *numeros)
            acc["componentType"] = 5123
    return escribir_glb(descripcion, _rearmar(descripcion, vistas))


def _leer(d: dict, binario: bytes, i: int) -> list:
    """Los números de un dato del modelo (posiciones, coordenadas de la foto, triángulos)."""
    a = d["accessors"][i]
    v = d["bufferViews"][a["bufferView"]]
    n = a["count"] * _COMPONENTES[a["type"]]
    desde = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return list(struct.unpack_from(f"<{n}{_FORMATO[a['componentType']]}", binario, desde))


# La rama derecha del modelo del 02-12 (medidas del archivo de TRELLIS, sin escalar): sale
# del cuerpo en x = 0,15 y sube hasta x = 0,42, entre y = -0,04 y 0,28.
X_CORTE = 0.155
Y_BRAZOS = (-0.04, 0.28)
HUNDIR = 0.02


def espejar_rama(datos: bytes, x_corte: float = X_CORTE, hundir: float = HUNDIR) -> bytes:
    """Le pone a la pieza la rama que le falta: copia en espejo la de la derecha (ver arriba)."""
    d, binario = leer_glb(datos)
    if revisar(datos):
        raise ValueError("el modelo no es el de una sola pieza que esta herramienta sabe leer")
    prim = d["meshes"][0]["primitives"][0]
    acc = d["accessors"]
    pos = _leer(d, binario, prim["attributes"]["POSITION"])
    uv = _leer(d, binario, prim["attributes"]["TEXCOORD_0"])
    tri = _leer(d, binario, prim["indices"])
    n_vert = len(pos) // 3
    xs, ys = pos[0::3], pos[1::3]
    # El centro del cuerpo: el mismo con el que el motor lo para (el 30 % de abajo).
    ymin = min(ys)
    alto = max(ys) - ymin
    abajo = [x for x, y in zip(xs, ys) if y < ymin + alto * 0.3]
    cx = (min(abajo) + max(abajo)) / 2
    en_rama = [xs[k] > x_corte and Y_BRAZOS[0] < ys[k] < Y_BRAZOS[1] for k in range(n_vert)]
    rama = [
        tri[i : i + 3] for i in range(0, len(tri), 3) if all(en_rama[k] for k in tri[i : i + 3])
    ]
    if not rama:
        raise ValueError("no se encontró la rama de la derecha")
    usados = sorted({k for t in rama for k in t})
    nuevo = {k: n_vert + j for j, k in enumerate(usados)}
    for k in usados:
        pos += [2 * cx - xs[k] + hundir, ys[k], pos[3 * k + 2]]
        uv += uv[2 * k : 2 * k + 2]
    for a, b, c in rama:  # el espejo voltea las caras: se invierte el orden
        tri += [nuevo[c], nuevo[b], nuevo[a]]
    n_total = len(pos) // 3
    corto = n_total < 65535
    fmt_tri = "H" if corto else "I"
    vistas = _vistas(d, binario)
    i_tri = acc[prim["indices"]]["bufferView"]
    i_pos = acc[prim["attributes"]["POSITION"]]["bufferView"]
    i_uv = acc[prim["attributes"]["TEXCOORD_0"]]["bufferView"]
    vistas[i_tri] = struct.pack(f"<{len(tri)}{fmt_tri}", *tri)
    vistas[i_pos] = struct.pack(f"<{len(pos)}f", *pos)
    vistas[i_uv] = struct.pack(f"<{len(uv)}f", *uv)
    a_tri = acc[prim["indices"]]
    a_tri.update(count=len(tri), componentType=5123 if corto else 5125, max=[n_total - 1], min=[0])
    a_tri.pop("byteOffset", None)
    a_pos = acc[prim["attributes"]["POSITION"]]
    a_pos.update(
        count=n_total,
        max=[max(pos[i::3]) for i in range(3)],
        min=[min(pos[i::3]) for i in range(3)],
    )
    a_pos.pop("byteOffset", None)
    a_uv = acc[prim["attributes"]["TEXCOORD_0"]]
    a_uv["count"] = n_total
    a_uv.pop("byteOffset", None)
    return escribir_glb(d, _rearmar(d, vistas))


# ── Los botones torcidos (--enderezar-botones, ver arriba) ───────────────────────
# Medidas del modelo del 02-12 (sin escalar): el centro de cada botón sobre la
# superficie, y la bola del medio como una esfera (ajustada con su frente, lejos de los
# botones y de la bufanda). El bulto de un botón mide unos 0,027 de radio y su pintura,
# con el borde, unos 0,031.
BOTON_ARRIBA = (-0.0262, 0.0593, 0.1885)
BOTON_MEDIO = (-0.0291, 0.0069, 0.2108)
BOTON_ABAJO = (-0.0100, -0.0581, 0.2190)  # se corre a la línea
BOTON_DE_MAS = (0.0205, -0.0102, 0.2050)  # el cuarto: se quita
CENTRO_BOLA = (-0.024, -0.030, 0.051)
RADIO_BOLA = 0.147
_PASO = 0.003  # el ancho de los anillos con que se mide un botón
_ANILLOS = [(i + 0.5) * _PASO for i in range(12)]


def _radio(p) -> float:
    return math.dist(p, CENTRO_BOLA)


def _llevar(p, radio: float) -> tuple:
    """El punto p, movido sobre la línea que sale del centro de la bola, a ese radio."""
    r = _radio(p)
    return tuple(CENTRO_BOLA[i] + (p[i] - CENTRO_BOLA[i]) * radio / r for i in range(3))


def _interpolar(x: float, xs: list, ys: list) -> float:
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[-1]


def _resolver(filas: list, valores: list) -> list:
    """Mínimos cuadrados con pocas incógnitas (ecuaciones normales), sin librerías."""
    n = len(filas[0])
    m = [
        [sum(f[i] * f[j] for f in filas) for j in range(n)]
        + [sum(f[i] * v for f, v in zip(filas, valores))]
        for i in range(n)
    ]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        if abs(m[c][c]) < 1e-18:
            raise ValueError("no hay puntos suficientes alrededor del botón para medir la nieve")
        for r in range(n):
            if r != c:
                k = m[r][c] / m[c][c]
                m[r] = [a - k * b for a, b in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _malla_y_foto(d: dict, binario: bytes) -> tuple:
    """Los vértices, sus coordenadas en la foto, los triángulos y la foto del color."""
    from PIL import Image

    prim = d["meshes"][0]["primitives"][0]
    pos = _leer(d, binario, prim["attributes"]["POSITION"])
    uv = _leer(d, binario, prim["attributes"]["TEXCOORD_0"])
    t = _leer(d, binario, prim["indices"])
    pbr = d["materials"][prim["material"]]["pbrMetallicRoughness"]
    iv = d["images"][d["textures"][pbr["baseColorTexture"]["index"]]["source"]]["bufferView"]
    foto = Image.open(io.BytesIO(_vistas(d, binario)[iv])).convert("RGB")
    puntos = [tuple(pos[i : i + 3]) for i in range(0, len(pos), 3)]
    coords = [tuple(uv[i : i + 2]) for i in range(0, len(uv), 2)]
    return prim, puntos, coords, [tuple(t[i : i + 3]) for i in range(0, len(t), 3)], foto, iv


def _en_la_foto(coords, a: int, b: int, c: int, ancho: int, alto: int) -> tuple:
    return tuple((coords[k][0] * ancho - 0.5, coords[k][1] * alto - 0.5) for k in (a, b, c))


def _baricentricas(esq: tuple, x: float, y: float):
    """Cuánto pesa cada esquina del triángulo en el punto (x, y) de la foto; None si cae afuera."""
    (ua, va), (ub, vb), (uc, vc) = esq
    den = (vb - vc) * (ua - uc) + (uc - ub) * (va - vc)
    if abs(den) < 1e-12:
        return None
    l1 = ((vb - vc) * (x - uc) + (uc - ub) * (y - vc)) / den
    l2 = ((vc - va) * (x - uc) + (ua - uc) * (y - vc)) / den
    l3 = 1 - l1 - l2
    return (l1, l2, l3) if min(l1, l2, l3) >= -0.02 else None


def _texeles(tris, puntos, coords, ancho: int, alto: int) -> dict:
    """Cada punto de la foto que pintan estos triángulos, con su lugar en el muñeco."""
    salida = {}
    for a, b, c in tris:
        esq = _en_la_foto(coords, a, b, c, ancho, alto)
        us, vs = [e[0] for e in esq], [e[1] for e in esq]
        pa, pb, pc = puntos[a], puntos[b], puntos[c]
        for y in range(max(math.floor(min(vs)), 0), min(math.ceil(max(vs)), alto - 1) + 1):
            for x in range(max(math.floor(min(us)), 0), min(math.ceil(max(us)), ancho - 1) + 1):
                pesos = _baricentricas(esq, x, y)
                if pesos:
                    l1, l2, l3 = pesos
                    salida[(x, y)] = tuple(l1 * pa[i] + l2 * pb[i] + l3 * pc[i] for i in range(3))
    return salida


def _en_el_pecho(puntos, tris) -> list:
    """Los triángulos del frente de la bola del medio, donde van los botones."""
    return [
        t
        for t in tris
        if all(puntos[k][2] > 0.1 and math.dist(puntos[k], (-0.01, 0.0, 0.2)) < 0.16 for k in t)
    ]


def _grupos(puntos: list, celda: float) -> list:
    """Grupos de puntos vecinos, en una rejilla de `celda`."""
    celdas: dict = {}
    for i, p in enumerate(puntos):
        celdas.setdefault(tuple(math.floor(c / celda) for c in p), []).append(i)
    vistos: set = set()
    grupos = []
    for inicio in celdas:
        if inicio in vistos:
            continue
        vistos.add(inicio)
        pila, grupo = [inicio], []
        while pila:
            k = pila.pop()
            grupo += celdas[k]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        n = (k[0] + dx, k[1] + dy, k[2] + dz)
                        if n in celdas and n not in vistos:
                            vistos.add(n)
                            pila.append(n)
        grupos.append(grupo)
    return grupos


def _delante(tris, puntos, celda: float = 0.002) -> dict:
    """Lo más adelante del muñeco visto de frente (la z mayor), en una rejilla de `celda`."""
    muestras = [(s / 6, r / 6) for s in range(7) for r in range(7 - s)]
    z_max: dict = {}
    for a, b, c in tris:
        pa, pb, pc = puntos[a], puntos[b], puntos[c]
        for s, r in muestras:
            q = [pa[i] + s * (pb[i] - pa[i]) + r * (pc[i] - pa[i]) for i in range(3)]
            k = (math.floor(q[0] / celda), math.floor(q[1] / celda))
            if q[2] > z_max.get(k, -9.0):
                z_max[k] = q[2]
    return z_max


def botones(datos: bytes) -> list:
    """Los botones del pecho, de arriba abajo: el centro de cada grupo de puntos casi negros
    del frente de la bola del medio. Lo que queda tapado por dentro no cuenta: TRELLIS dejó
    dos manchas grises hasta 1,5 cm detrás de la superficie de adelante."""
    d, binario = leer_glb(datos)
    _prim, puntos, coords, tris, foto, _iv = _malla_y_foto(d, binario)
    px = foto.load()
    pecho = _en_el_pecho(puntos, tris)
    z_max = _delante(pecho, puntos)

    def hondo(p) -> float:
        """Cuánto queda p detrás de lo más adelante del muñeco, visto de frente."""
        kx, ky = math.floor(p[0] / 0.002), math.floor(p[1] / 0.002)
        adelante = max(z_max.get((kx + i, ky + j), -9.0) for i in (-1, 0, 1) for j in (-1, 0, 1))
        return adelante - p[2]

    negros = []
    for k, p in _texeles(pecho, puntos, coords, *foto.size).items():
        r, g, b = px[k]
        if (
            0.299 * r + 0.587 * g + 0.114 * b < 70
            and max(r, g, b) - min(r, g, b) < 40
            and -0.1 < p[1] < 0.09
            and _radio(p) > RADIO_BOLA + 0.002
        ):
            negros.append(p)
    centros = []
    for grupo in _grupos(negros, 0.004):
        q = [negros[i] for i in grupo]
        ancho = max(max(p[k] for p in q) - min(p[k] for p in q) for k in range(3))
        detras = sorted(hondo(p) for p in q)[len(q) // 2]
        if len(q) >= 20 and ancho < 0.05 and detras < 0.009:
            centros.append(tuple(sum(p[k] for p in q) / len(q) for k in range(3)))
    return sorted(centros, key=lambda c: -c[1])


def enderezar_botones(datos: bytes) -> bytes:
    """Deja los 3 botones del pecho en línea, como en la imagen de Yesid (ver arriba)."""
    if revisar(datos):
        raise ValueError("el modelo no es el de una sola pieza que esta herramienta sabe leer")
    hallados = botones(datos)
    esperados = (BOTON_ARRIBA, BOTON_MEDIO, BOTON_DE_MAS, BOTON_ABAJO)
    if len(hallados) != 4 or any(
        math.dist(h[:2], e[:2]) > 0.01 for h, e in zip(hallados, esperados)
    ):
        raise ValueError(
            f"no están los 4 botones torcidos del modelo del 02-12 (hay {len(hallados)}): no se toca nada"
        )
    d, binario = leer_glb(datos)
    prim, puntos, coords, tris, foto, iv = _malla_y_foto(d, binario)
    a_pos = d["accessors"][prim["attributes"]["POSITION"]]
    if any(a is not a_pos and a.get("bufferView") == a_pos["bufferView"] for a in d["accessors"]):
        raise ValueError("los vértices comparten su bloque con otros datos: no se toca nada")
    todos = (BOTON_ARRIBA, BOTON_MEDIO, BOTON_ABAJO, BOTON_DE_MAS)
    frente = [p[2] > 0.1 for p in puntos]

    def lejos(p, r: float) -> bool:
        return all(math.dist(p, b) >= r for b in todos)

    def relativo(p, centro) -> list:
        """p visto desde `centro`, en centímetros del modelo: así las cuentas no pierden
        precisión (con las medidas crudas, de centésimas, el relleno salía negro)."""
        return [(p[i] - centro[i]) / 0.01 for i in range(3)]

    def base(centro):
        """El radio de la superficie sin botones cerca de `centro`: la esfera y un desvío que
        cambia parejo, ajustado con los vértices de alrededor."""
        filas, valores = [], []
        for p, f in zip(puntos, frente):
            if f and 0.03 <= math.dist(p, centro) <= 0.055 and lejos(p, 0.03):
                filas.append([1.0, *relativo(p, centro)[:2]])
                valores.append(_radio(p) - RADIO_BOLA)
        k = _resolver(filas, valores)

        def radio(p) -> float:
            x, y, _z = relativo(p, centro)
            return RADIO_BOLA + k[0] + k[1] * x + k[2] * y

        return radio

    # El bulto del botón del medio, por anillos alrededor de su centro.
    base_medio = base(BOTON_MEDIO)
    anillos: list = [[] for _ in _ANILLOS]
    for p, f in zip(puntos, frente):
        dd = math.dist(p, BOTON_MEDIO)
        if f and dd < 0.033:
            anillos[int(dd / _PASO)].append(_radio(p) - base_medio(p))
    relieve = [
        max(sum(a) / len(a), 0.0) if a and r <= 0.027 else 0.0 for a, r in zip(anillos, _ANILLOS)
    ]
    # 1. La malla: al de abajo y al de más se les aplana el bulto (solo se baja)...
    nuevos = list(puntos)
    for b in (BOTON_ABAJO, BOTON_DE_MAS):
        base_b = base(b)
        for i, p in enumerate(nuevos):
            if frente[i] and math.dist(p, b) < 0.03:
                nuevos[i] = _llevar(p, min(_radio(p), base_b(p)))
    # ... y el de abajo vuelve a la línea, a la misma distancia, con el bulto del del medio.
    x_n = (BOTON_MEDIO[0] + BOTON_ARRIBA[0]) / 2
    y_n = BOTON_MEDIO[1] - (BOTON_ARRIBA[1] - BOTON_MEDIO[1])
    z_n = CENTRO_BOLA[2] + math.sqrt(
        RADIO_BOLA**2 - (x_n - CENTRO_BOLA[0]) ** 2 - (y_n - CENTRO_BOLA[1]) ** 2
    )
    sitio = (x_n, y_n, z_n)
    sitio = _llevar(sitio, base(sitio)(sitio))
    base_n = base(sitio)
    for i, p in enumerate(nuevos):
        dd = math.dist(p, sitio)
        if frente[i] and dd < 0.027:
            nuevos[i] = _llevar(p, base_n(p) + _interpolar(dd, _ANILLOS, relieve))
    # 2. La pintura del de abajo y del de más (con su brillo): la nieve de alrededor, con su
    # luz (ajustada como un plano inclinado en el espacio).
    px = foto.load()
    ancho, alto = foto.size
    tex = _texeles(_en_el_pecho(puntos, tris), puntos, coords, ancho, alto)
    color = {k: px[k] for k in tex}

    def luz(c) -> float:
        return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]

    pintado: dict = {}
    for b in (BOTON_ABAJO, BOTON_DE_MAS):
        filas: list = []
        canales: list = [[], [], []]
        for k, p in tex.items():
            if 0.032 <= math.dist(p, b) <= 0.05 and lejos(p, 0.032) and luz(color[k]) > 100:
                filas.append([1.0, *relativo(p, b)])
                for c in range(3):
                    canales[c].append(color[k][c])
        coef = [_resolver(filas, canales[c]) for c in range(3)]
        for k, p in tex.items():
            if math.dist(p, b) < 0.031:
                x, y, z = relativo(p, b)
                pintado[k] = tuple(
                    coef[c][0] + coef[c][1] * x + coef[c][2] * y + coef[c][3] * z for c in range(3)
                )
    # 3. El de abajo, con el dibujo del del medio: cuántas veces la nieve es cada anillo (sin el
    # brillo de alrededor, que en el bulto nuevo se veía como un anillo blanco).
    nieve = [luz(color[k]) for k, p in tex.items() if 0.033 <= math.dist(p, BOTON_MEDIO) < 0.045]
    nieve_medio = sum(nieve) / len(nieve)
    sumas = [[0.0, 0] for _ in _ANILLOS]
    for k, p in tex.items():
        dd = math.dist(p, BOTON_MEDIO)
        if dd < len(_ANILLOS) * _PASO:
            sumas[int(dd / _PASO)][0] += luz(color[k])
            sumas[int(dd / _PASO)][1] += 1
    dibujo = [min(s / n / nieve_medio, 1.0) if n else 1.0 for s, n in sumas]
    # Medido sobre la superficie que queda, con el bulto nuevo: desde lo más alto del bulto.
    cerca = [t for t in tris if all(math.dist(nuevos[k], sitio) < 0.06 for k in t)]
    tex2 = _texeles(cerca, nuevos, coords, ancho, alto)
    r_s = _radio(sitio)
    eje = tuple((sitio[i] - CENTRO_BOLA[i]) / r_s for i in range(3))

    def altura(p) -> float:
        return sum((p[i] - CENTRO_BOLA[i]) * eje[i] for i in range(3))

    def al_eje(p) -> float:
        h = altura(p)
        return math.dist(p, tuple(CENTRO_BOLA[i] + h * eje[i] for i in range(3)))

    tope = max((p for p in tex2.values() if al_eje(p) < 0.004), key=altura)
    for k, p in tex2.items():
        dd = math.dist(p, tope)
        if dd < 0.033:
            peso = min(max((0.033 - dd) / 0.006, 0.0), 1.0)
            veces = peso * _interpolar(dd, _ANILLOS, dibujo) + (1 - peso)
            pintado[k] = tuple(c * veces for c in pintado.get(k, px[k]))
    # 4. Los colores nuevos; y en los bordes de los pedacitos de la foto (puntos que ningún
    # triángulo pinta), el del punto cambiado más cercano: si no, al achicar la foto se cuela
    # el negro de antes.
    cambiados = {}
    for k, c in pintado.items():
        c = tuple(min(max(round(v), 0), 255) for v in c)
        if sum(abs(a - b) for a, b in zip(c, px[k])) > 1:
            cambiados[k] = c
    for k, c in cambiados.items():
        px[k] = c
    casillas: dict = {}
    for a, b, c in tris:
        esq = _en_la_foto(coords, a, b, c, ancho, alto)
        us, vs = [e[0] for e in esq], [e[1] for e in esq]
        for cy in range(math.floor(min(vs)) // 32, math.ceil(max(vs)) // 32 + 1):
            for cx in range(math.floor(min(us)) // 32, math.ceil(max(us)) // 32 + 1):
                casillas.setdefault((cx, cy), []).append(esq)

    def nadie_lo_pinta(x: int, y: int) -> bool:
        return not any(_baricentricas(e, x, y) for e in casillas.get((x // 32, y // 32), ()))

    vistos: set = set()
    for x, y in list(cambiados):
        for dy in range(-4, 5):
            for dx in range(abs(dy) - 4, 5 - abs(dy)):
                q = (x + dx, y + dy)
                if q in vistos or q in cambiados or not (0 <= q[0] < ancho and 0 <= q[1] < alto):
                    continue
                vistos.add(q)
                if nadie_lo_pinta(*q):
                    cerca_q = [
                        (math.dist(q, (q[0] + i, q[1] + j)), (q[0] + i, q[1] + j))
                        for j in range(-4, 5)
                        for i in range(-4, 5)
                        if (q[0] + i, q[1] + j) in cambiados
                    ]
                    px[q] = cambiados[min(cerca_q)[1]]
    salida = io.BytesIO()
    foto.save(salida, "PNG")
    vistas = _vistas(d, binario)
    vistas[iv] = salida.getvalue()
    vistas[a_pos["bufferView"]] = struct.pack(
        f"<{3 * len(nuevos)}f", *(c for p in nuevos for c in p)
    )
    a_pos.pop("byteOffset", None)
    a_pos["max"] = [max(p[i] for p in nuevos) for i in range(3)]
    a_pos["min"] = [min(p[i] for p in nuevos) for i in range(3)]
    return escribir_glb(d, _rearmar(d, vistas))


def revisar(datos: bytes) -> list[str]:
    """Lo que el lector del motor (static/dany3d.js) no sabría leer. Vacía = sirve."""
    try:
        d, binario = leer_glb(datos)
    except ValueError as e:
        return [str(e)]
    problemas: list[str] = []
    mallas = d.get("meshes", [])
    if len(mallas) != 1 or len(mallas[0].get("primitives", [])) != 1:
        return ["el motor espera una sola pieza (una malla con una sola parte)"]
    prim = mallas[0]["primitives"][0]
    if prim.get("mode", 4) != 4:
        problemas.append("la pieza no está hecha de triángulos")
    atributos = prim.get("attributes", {})
    for nombre in ("POSITION", "TEXCOORD_0"):
        if nombre not in atributos:
            problemas.append(f"a la pieza le falta {nombre}")
    sobran = set(atributos) - {"POSITION", "TEXCOORD_0", "NORMAL"}
    if sobran:
        problemas.append(f"la pieza trae datos que el motor no lee: {sorted(sobran)}")
    if "indices" not in prim:
        problemas.append("a la pieza le falta la lista de triángulos")
    if d.get("extensionsUsed"):
        problemas.append(f"usa extensiones que el motor no lee: {d['extensionsUsed']}")
    esperado = {
        "POSITION": ("VEC3", {5126}),
        "TEXCOORD_0": ("VEC2", {5126}),
        "NORMAL": ("VEC3", {5126}),
        "indices": ("SCALAR", {5123, 5125}),
    }
    usados = dict(atributos)
    if "indices" in prim:
        usados["indices"] = prim["indices"]
    for nombre, i in usados.items():
        acc = d["accessors"][i]
        tipo, numeros = esperado[nombre] if nombre in esperado else (None, set())
        if acc.get("type") != tipo or acc.get("componentType") not in numeros:
            problemas.append(f"{nombre} viene en un formato que el motor no lee")
            continue
        if acc.get("sparse") or acc.get("normalized"):
            problemas.append(f"{nombre} viene comprimido de una forma que el motor no lee")
        vista = d["bufferViews"][acc["bufferView"]]
        if vista.get("byteStride"):
            problemas.append(f"{nombre} viene intercalado con otros datos")
        tam = _TAMANO[acc["componentType"]]
        desde = vista.get("byteOffset", 0) + acc.get("byteOffset", 0)
        largo = acc["count"] * _COMPONENTES[acc["type"]] * tam
        if desde % tam or desde + largo > len(binario) or largo > vista["byteLength"]:
            problemas.append(f"{nombre} se sale de los datos del archivo")
    if problemas:
        return problemas
    # Los triángulos no pueden nombrar vértices que no existen.
    n_vertices = d["accessors"][atributos["POSITION"]]["count"]
    acc = d["accessors"][prim["indices"]]
    vista = d["bufferViews"][acc["bufferView"]]
    desde = vista.get("byteOffset", 0) + acc.get("byteOffset", 0)
    fmt = _FORMATO[acc["componentType"]]
    tri = struct.unpack_from(f"<{acc['count']}{fmt}", binario, desde)
    if acc["count"] % 3:
        problemas.append("la lista de triángulos no viene de a tres")
    if tri and max(tri) >= n_vertices:
        problemas.append("un triángulo nombra un vértice que no existe")
    # El color: una foto JPG o PNG dentro del archivo.
    materiales = d.get("materials", [])
    if "material" not in prim or not materiales:
        problemas.append("la pieza no trae material (sin color)")
        return problemas
    pbr = materiales[prim["material"]].get("pbrMetallicRoughness", {})
    if "baseColorTexture" not in pbr:
        problemas.append("el material no trae la foto de su color")
        return problemas
    textura = d["textures"][pbr["baseColorTexture"]["index"]]
    imagen = d["images"][textura["source"]]
    if imagen.get("mimeType") not in ("image/jpeg", "image/png") or "bufferView" not in imagen:
        problemas.append("la foto del color no viene dentro del archivo en JPG o PNG")
    if pbr["baseColorTexture"].get("texCoord", 0) != 0:
        problemas.append("la foto del color usa otras coordenadas")
    return problemas


def main(argv: list[str]) -> int:
    espejo = "--espejar-rama" in argv
    enderezar = "--enderezar-botones" in argv
    argv = [a for a in argv if a not in ("--espejar-rama", "--enderezar-botones")]
    if len(argv) != 3:
        print(__doc__)
        return 2
    entrada, salida = Path(argv[1]), Path(argv[2])
    datos = entrada.read_bytes()
    # Los botones, con la foto en su tamaño original; después se achica.
    nuevo = aligerar(enderezar_botones(datos) if enderezar else datos)
    if espejo:
        nuevo = espejar_rama(nuevo)
    problemas = revisar(nuevo)
    if problemas:
        print("El modelo no sirve para el motor:")
        for p in problemas:
            print("  -", p)
        return 1
    salida.write_bytes(nuevo)
    print(f"Listo: {salida} ({len(datos):,} bytes → {len(nuevo):,} bytes)".replace(",", "."))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
