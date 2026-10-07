#!/usr/bin/env python3
"""Mide los segundos por paso de la UNet en esta máquina, con distintas precisiones.

Para qué sirve: la máquina se reinició el 06-10 sin AMX (la CPU ya no tiene la
instrucción que acelera bfloat16). Hay que escoger la forma más rápida de
correr la UNet sin perder calidad.

USO   ../../arte-local/venv/bin/python medir_velocidad.py MODO [--pasos 3] [--ancho 832 --alto 1216] [--png]
MODO  bf16   UNet en bfloat16 (como hasta hoy)
      fp32   UNet en float32 (~9,6 GB de RAM)
      mixto  UNet en bfloat16, pero las convoluciones en float32
Usa el prompt de Juana rezando (c01_p5.2) y la semilla 1201. Los textos se
codifican una vez con la función del Space y quedan en _bench/textos.pt.
Deja _bench/<modo>_<pasos>p.json con los tiempos y, con --png, la imagen.
"""

import argparse
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import generador as G  # noqa: E402
import torch  # noqa: E402

BENCH = os.path.join(AQUI, "_bench")
PROMPT = (
    "1girl, safe, solo, young woman, adult, tomboy, very short hair, boyish haircut, black hair, messy hair, singed hair ends, "
    "brown eyes, thick eyebrows, plain peasant face, short stature, slender, narrow shoulders, burn scars on forearms, "
    "(white plate armor:1.3), breastplate, pauldrons, gambeson, kneeling, praying, own hands clasped, head down, half-closed eyes, "
    "parted lips, inside glowing chalk circle, cold light, smoke, night, black sky, dark background, cowboy shot, (monochrome:1.2), "
    "(greyscale:1.2), manga, comic, screentones, hatching \\(texture\\), crosshatching, ink \\(medium\\), traditional media, "
    "dark fantasy manga style, seinen illustration, dramatic chiaroscuro lighting, heavy ink shading, detailed linework, "
    "cinematic composition, high contrast"
)


def textos():
    ruta = os.path.join(BENCH, "textos.pt")
    if os.path.exists(ruta):
        return torch.load(ruta)
    P = json.load(
        open(
            "/home/user/motor-glosas-hus/la-guerra-del-dios-creador/biblia-visual/animagine/personajes.json"
        )
    )
    j = next(p for p in P["personajes"] if p["id"] == "juana_de_arco")
    neg = (
        P["negativo_comun"]
        + ", "
        + j["negativo_extra"]
        + ", color, colorful, partially colored, spot color"
    )
    lpw = G.cargar_lpw()
    tx = G._Textos(G.ruta_snapshot(G.MODELO))
    e = G.codificar(lpw, tx, G.prompt_enviado({"prompt": PROMPT}), neg)
    os.makedirs(BENCH, exist_ok=True)
    torch.save(e, ruta)
    return e


def convs_en_fp32(unet):
    """Convoluciones en float32 (rápidas sin AMX); lo demás sigue en bfloat16."""
    n = 0
    for nombre, m in unet.named_modules():
        # conv_in/conv_out (pequeñas) quedan en bf16: la UNet deduce su tipo del primer parámetro
        if isinstance(m, torch.nn.Conv2d) and nombre not in ("conv_in", "conv_out"):
            m.float()
            m.register_forward_pre_hook(lambda _m, args: (args[0].float(), *args[1:]))
            m.register_forward_hook(lambda _m, _a, out: out.to(torch.bfloat16))
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["bf16", "fp32", "mixto", "ov_fp16", "ov_int8"])
    ap.add_argument("--pasos", type=int, default=3)
    ap.add_argument("--ancho", type=int, default=832)
    ap.add_argument("--alto", type=int, default=1216)
    ap.add_argument("--png", action="store_true")
    args = ap.parse_args()
    G.ceder_ante_el_oom()
    from diffusers import AutoencoderKL, EulerAncestralDiscreteScheduler, StableDiffusionXLPipeline

    e = textos()
    G.liberar()
    dtype = torch.bfloat16 if args.modo in ("bf16", "mixto") else torch.float32
    ov = args.modo.startswith("ov_")
    e = {k: v.to(dtype) for k, v in e.items()}
    ruta = G.ruta_snapshot(G.MODELO)
    t = time.time()
    vae = AutoencoderKL.from_pretrained(ruta, subfolder="vae", dtype=torch.float32)
    extra = {"unet": None} if ov else {}
    pipe = StableDiffusionXLPipeline.from_pretrained(
        ruta,
        vae=vae,
        text_encoder=None,
        text_encoder_2=None,
        dtype=dtype,
        add_watermarker=False,
        **extra,
    )
    if ov:
        from unet_ov import UNetOV

        pipe.unet = UNetOV(
            os.path.join(AQUI, "..", "ov", "unet_" + args.modo[3:], "openvino_model.xml"),
            ruta,
            avisar=lambda m: print(m, flush=True),
        )
    pipe.vae.enable_tiling()
    pipe.set_progress_bar_config(disable=True)
    pipe.scheduler = EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
    if args.modo == "mixto":
        print("convoluciones pasadas a fp32:", convs_en_fp32(pipe.unet), flush=True)
    G.liberar()
    t_carga = time.time() - t
    rss0, libre0, _ = G.memoria()
    print(
        f"[{args.modo}] cargado en {t_carga:.0f} s · RAM {rss0:.1f} GB · libre {libre0:.1f} GB",
        flush=True,
    )
    marcas = [time.time()]
    picos = []

    def paso(_p, i, _t, kw):
        marcas.append(time.time())
        rss, libre, _ = G.memoria()
        picos.append(rss)
        print(
            f"[{args.modo}] paso {i + 1}/{args.pasos}: {marcas[-1] - marcas[-2]:.1f} s · RAM {rss:.1f} GB · libre {libre:.1f} GB",
            flush=True,
        )
        return kw

    with torch.no_grad():
        lat = pipe(**e, width=args.ancho, height=args.alto, num_inference_steps=args.pasos, guidance_scale=5.0,
                   generator=torch.Generator("cpu").manual_seed(1201), output_type="latent", callback_on_step_end=paso).images  # fmt: skip
    pasos = [round(b - a, 1) for a, b in zip(marcas, marcas[1:])]
    res = {
        "modo": args.modo,
        "resolucion": f"{args.ancho}x{args.alto}",
        "segundos_carga": round(t_carga, 1),
        "segundos_por_paso": pasos,
        "promedio_sin_el_primero": round(sum(pasos[1:]) / max(1, len(pasos) - 1), 1),
        "ram_gb_tras_cargar": round(rss0, 2),
        "ram_gb_pico_pasos": round(max(picos), 2),
        "ram_gb_pico_proceso": round(G.memoria()[2], 2),
    }
    torch.save(lat, os.path.join(BENCH, f"{args.modo}_{args.pasos}p.latentes.pt"))
    if args.png:
        t1 = time.time()
        with torch.no_grad():
            img = pipe.vae.decode(lat.float() / pipe.vae.config.scaling_factor).sample
            img = pipe.image_processor.postprocess(img, output_type="pil")[0]
        res["segundos_vae"] = round(time.time() - t1, 1)
        img.save(os.path.join(BENCH, f"{args.modo}_{args.pasos}p.png"))
        img.convert("L").save(os.path.join(BENCH, f"{args.modo}_{args.pasos}p_gris.png"))
        res["ram_gb_pico_proceso"] = round(G.memoria()[2], 2)
    json.dump(res, open(os.path.join(BENCH, f"{args.modo}_{args.pasos}p.json"), "w"), indent=2)
    print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
