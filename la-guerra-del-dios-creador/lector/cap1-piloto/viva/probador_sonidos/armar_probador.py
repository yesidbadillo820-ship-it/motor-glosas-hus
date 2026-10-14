#!/usr/bin/env python3
"""Arma el probador de sonidos del capítulo 1 (index.html) a partir del catálogo de grabaciones.

Lee ../sonidos/catalogo.json (lo arma la búsqueda de grabaciones CC0) y copia cada mp3 escogido a
sonidos/ junto a la página. «Actual» es el sonido que fabrica hoy el motor del lector (sfx.min.js),
con la misma familia e intensidad que usa la versión viva.

Uso:  python3 armar_probador.py
"""

import json
import os
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
SON = os.path.join(AQUI, "..", "sonidos")
VIVA = os.path.dirname(AQUI)  # en el repositorio, el probador vive dentro de viva/

# Cada sonido: dónde va, cómo debería sonar y cómo lo toca hoy el lector.
FICHAS = [
    {
        "id": "viento",
        "onomatopeya": "Viento",
        "donde": "De fondo en todo el capítulo: el desierto de la Fortaleza Cero.",
        "debe": "Viento suave y continuo, sin pájaros ni gente. Suena en bucle mientras se lee.",
        "vineta": "p1.1",
        "foco": "50% 62%",
        "alt": "La Fortaleza Cero desde el aire, de noche.",
        "actual": {"ambiente": "desierto", "nivel": 0.28},
        "bucle": True,
    },
    {
        "id": "fwooom",
        "onomatopeya": "FWOOOM",
        "donde": "Página 3: los veinte círculos se encienden a la vez.",
        "debe": "Un golpe de aire y de fuego que se prende de una vez.",
        "vineta": "p3.1",
        "foco": "50% 50%",
        "alt": "Los veinte círculos encendidos en el suelo de la fortaleza.",
        "actual": {"golpes": [["llamarada", 3, "FWOOOM"]]},
    },
    {
        "id": "tum",
        "onomatopeya": "TUM",
        "donde": "Página 3: el ojo de Tobías late de miedo.",
        "debe": "Un solo latido grave y seco, como el de un corazón enorme.",
        "vineta": "p3.3",
        "foco": "50% 40%",
        "alt": "Primer plano de la cara asustada de Tobías.",
        "actual": {"golpes": [["tambor", 4, "TUM"]]},
    },
    {
        "id": "golpe_sordo",
        "onomatopeya": "¡GRAAAAH!",
        "donde": "Página 7: el grito de guerra de Boudica, que ahora suena como un golpe sordo.",
        "debe": "Un golpe pesado y opaco, sin chasquido brillante.",
        "vineta": "p7.1",
        "foco": "50% 30%",
        "alt": "Boudica gritando con los puños cerrados.",
        "actual": {"golpes": [["golpe", 4, "GRAAAAH"]]},
    },
    {
        "id": "vmmmmm",
        "onomatopeya": "VMMMMM",
        "donde": "Página 13: algo se acerca sobre las dunas.",
        "debe": "Un zumbido grave que crece, como presión en el aire.",
        "vineta": "p13.1",
        "foco": "50% 50%",
        "alt": "Las dunas con la calima del calor.",
        "actual": {"golpes": [["zumbido", 4, "VMMMMM"]]},
    },
    {
        "id": "kachik",
        "onomatopeya": "KACHIK",
        "donde": "Página 13: Musashi suelta la espada de la vaina con el pulgar.",
        "debe": "Un clic metálico corto, de la guarda de la espada.",
        "vineta": "p13.2",
        "foco": "50% 55%",
        "alt": "La mano de Musashi en la empuñadura de la espada.",
        "actual": {"golpes": [["clic", 4, "KACHIK"]]},
    },
    {
        "id": "zsh",
        "onomatopeya": "ZSH ZSH ZSH",
        "donde": "Página 14: el ejército de los Cambiantes avanza por la arena.",
        "debe": "Tres pasos en la arena, uno tras otro.",
        "vineta": "p14.1",
        "foco": "50% 70%",
        "alt": "Una multitud de figuras con capucha avanzando por el desierto.",
        "actual": {
            "golpes": [["marcha", 2, "ZSH"], ["marcha", 2, "ZSH"], ["marcha", 3, "ZSH"]],
            "separacion": 0.44,
        },
        "separacion": 0.44,
    },
]


def main() -> None:
    cat = json.load(open(os.path.join(SON, "catalogo.json"), encoding="utf-8"))
    if isinstance(cat, dict):
        cat = cat.get("candidatas") or cat.get("sonidos") or list(cat.values())
    os.makedirs(os.path.join(AQUI, "sonidos"), exist_ok=True)
    sonidos, creditos, vistos = [], [], set()
    for F in FICHAS:
        ops = [
            {
                "clave": "actual",
                "etiqueta": "Actual",
                "corta": "Actual",
                "detalle": "fabricado por el programa",
                "sintetico": F["actual"],
            }
        ]
        mias = [
            c
            for c in cat
            if c["sonido"] == F["id"] or (F["id"] == "zsh" and c["sonido"].startswith("zsh"))
        ]
        # zsh: cada candidata puede traer varios archivos (tres pasos distintos)
        grupos = {}
        for c in mias:
            archivos = c.get("archivos") or [c["archivo"]]
            clave = c.get("candidata") or c.get(
                "archivo"
            )  # zsh: los tres pasos de una candidata van juntos
            g = grupos.setdefault(clave, {"c": c, "archivos": []})
            g["archivos"] += archivos
        for n, g in enumerate(grupos.values(), 1):
            c = g["c"]
            rutas = []
            for a in g["archivos"]:
                nombre = os.path.basename(a)
                shutil.copyfile(
                    os.path.join(SON, "listos", nombre) if not os.path.isabs(a) else a,
                    os.path.join(AQUI, "sonidos", nombre),
                )
                rutas.append("sonidos/" + nombre)
            dur = c.get("duracion_s")
            ops.append(
                {
                    "clave": str(n),
                    "etiqueta": f"Grabación {n}",
                    "corta": str(n),
                    "detalle": (
                        f"{dur:.1f} s · ".replace(".", ",") if isinstance(dur, (int, float)) else ""
                    )
                    + "grabación real",
                    "archivos": rutas,
                    "bucle": bool(F.get("bucle")),
                    "separacion": F.get("separacion", 0),
                }
            )
            clave_cred = c.get("url_fuente")
            if clave_cred not in vistos:
                vistos.add(clave_cred)
                creditos.append(
                    {
                        "texto": f"«{c.get('titulo_original', '')}», de {c.get('autor', 'autor sin nombre')} ({c.get('licencia', '')}).",
                        "url": clave_cred,
                    }
                )
        sonidos.append(
            {
                "id": F["id"],
                "onomatopeya": F["onomatopeya"],
                "donde": F["donde"],
                "debe": F["debe"],
                "miniatura": f"miniaturas/{F['vineta']}.webp",
                "foco": F["foco"],
                "alt": F["alt"],
                "opciones": ops,
            }
        )
    # Volumen parejo: medir/lufs.json (lo arma medir.py) trae, por opción, cuánto bajarla para que
    # todas las de una ficha suenen igual de fuerte al pasar por el motor.
    medidas = os.path.join(AQUI, "medir", "lufs.json")
    if os.path.exists(medidas):
        M = json.load(open(medidas, encoding="utf-8"))
        for x in sonidos:
            for op in x["opciones"]:
                op["ganancia"] = M["ganancia"].get(x["id"] + "|" + op["clave"], 1)
    # lo que mide medir.js (con la ganancia ya puesta, para corregirla en la vuelta siguiente)
    json.dump(
        [
            {"id": x["id"], "bucle": bool(F.get("bucle")), "opciones": x["opciones"]}
            for x, F in zip(sonidos, FICHAS)
        ],
        open(os.path.join(AQUI, "medir", "fichas.json"), "w", encoding="utf-8"),
        ensure_ascii=False,
    )
    datos = {
        "sonidos": sonidos,
        "creditos_intro": "Todas las grabaciones tienen licencia CC0 (dominio público): se pueden usar en el manga sin pagar ni pedir permiso. Igual se nombra a sus autores. Se les recortó el silencio del principio y se igualó el volumen, sin cambiarles el sonido.",
        "creditos": creditos,
    }
    tpl = open(os.path.join(AQUI, "plantilla.html"), encoding="utf-8").read()
    sfx = (
        open(os.path.join(VIVA, "src", "sfx.min.js"), encoding="utf-8")
        .read()
        .replace("</script", "<\\/script")
    )
    js = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    # las fuentes del lector (Kalam y EB Garamond, SIL OFL) van embebidas: así no dependen de internet
    caras = open(os.path.join(AQUI, "medir", "fuentes.css"), encoding="utf-8").read()
    html = (
        tpl.replace("/*FUENTES*/", caras, 1).replace("/*SFX*/", sfx, 1).replace("/*DATOS*/", js, 1)
    )
    open(os.path.join(AQUI, "index.html"), "w", encoding="utf-8").write(html)
    total = sum(
        os.path.getsize(os.path.join(AQUI, "sonidos", f))
        for f in os.listdir(os.path.join(AQUI, "sonidos"))
    )
    print(
        f"index.html {len(html) // 1024} KB · {sum(len(s['opciones']) - 1 for s in sonidos)} grabaciones · sonidos/ {total // 1024} KB"
    )


if __name__ == "__main__":
    main()
