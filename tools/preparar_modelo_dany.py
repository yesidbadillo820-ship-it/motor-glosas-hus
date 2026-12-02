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

CÓMO SE USA (si Yesid manda otro muñeco)
    python -I tools/preparar_modelo_dany.py <entrada.glb> static/dany/<nombre>.glb

    Después se cambia el nombre en `static/dany3d.js` (MODELO) y en
    `static/dany/LEEME.md`. Un nombre nuevo hace que ningún navegador se quede
    con el muñeco viejo.
"""

from __future__ import annotations

import io
import json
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
    if len(argv) != 3:
        print(__doc__)
        return 2
    entrada, salida = Path(argv[1]), Path(argv[2])
    datos = entrada.read_bytes()
    nuevo = aligerar(datos)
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
