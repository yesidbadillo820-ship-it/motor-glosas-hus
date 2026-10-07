#!/usr/bin/env python3
"""Prueba: el generador lee los prompts IGUAL que el Space.

QUÉ COMPRUEBA
  1. Lectura del texto (sin modelo):
     - «(x:1.3)» se lee como x con peso 1,3.
     - «hatching \\(texture\\)» se lee como el texto «hatching (texture)», con
       peso 1, y los paréntesis quedan escritos.
     - Sin la barra, «hatching (texture)» le daría a texture un peso de 1,1.
       Por eso los prompts llevan la barra.
  2. Fichas (tokens): los paréntesis escritos llegan al codificador como las
     fichas «(» y «)».
  3. Números (con los codificadores de texto de verdad, ~2 GB de RAM):
     - en las posiciones de «monochrome», «(monochrome:1.3)» cambia el vector
       exactamente como dice la fórmula del Space:
       e' = fin + (e − fin) × 1,3, donde fin es el vector de la ficha de cierre;
     - en las demás posiciones no cambia nada;
     - «hatching \\(texture\\)» da lo mismo que codificar directamente las
       fichas de «hatching (texture)».
  4. Con --completa (carga además la UNet; ~7 GB de RAM y unos minutos): la
     tubería del Space (SDXLLongPromptWeightingPipeline) y el camino del
     generador dan los MISMOS latentes con la misma semilla, a 512x512 y en
     4 pasos.

USO   ../../arte-local/venv/bin/python prueba_pesos.py [--completa]
"""

import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import generador as G  # noqa: E402
import torch  # noqa: E402

fallas = []


def ok(cond: bool, que: str) -> None:
    print(("  OK   " if cond else "  FALLA ") + que, flush=True)
    if not cond:
        fallas.append(que)


if "--completa" in sys.argv:
    # la tubería del Space necesita sus codificadores de texto y la UNet a la vez:
    # en bf16 caben (~7 GB); la lógica que se compara es la misma en cualquier precisión
    G.PRECISION.update(nombre="bf16", dtype=torch.bfloat16)
print("precisión de la prueba:", G.PRECISION["nombre"])
lpw = G.cargar_lpw()

print("1) Lectura del texto (parse_prompt_attention de la tubería del Space)")
r = lpw.parse_prompt_attention("(x:1.3)")
ok(r == [["x", 1.3]], f"'(x:1.3)' -> {r}")
r = lpw.parse_prompt_attention("hatching \\(texture\\)")
ok(r == [["hatching (texture)", 1.0]], f"'hatching \\(texture\\)' -> {r}")
r = lpw.parse_prompt_attention("hatching (texture)")
ok(
    r == [["hatching ", 1.0], ["texture", 1.1]],
    f"sin barra, 'hatching (texture)' -> {r}  (por eso la barra)",
)
r = lpw.parse_prompt_attention("(monochrome:1.2), (greyscale:1.2), ink \\(medium\\)")
ok(
    r == [["monochrome", 1.2], [", ", 1.0], ["greyscale", 1.2], [", ink (medium)", 1.0]],
    f"sufijo de tinta -> {r}",
)

print(f"2) y 3) Fichas y números (codificadores de texto reales, {G.PRECISION['nombre']})")
t0 = time.time()
ruta = G.ruta_snapshot(G.MODELO)
tx = G._Textos(ruta)
print(f"  (codificadores cargados en {time.time() - t0:.0f} s)")
tok = tx.tokenizer

fichas, pesos = lpw.get_prompts_tokens_with_weights(tok, "hatching \\(texture\\)")
nombres = [
    n.replace("</w>", "") for n in tok.convert_ids_to_tokens(fichas)
]  # CLIP marca fin de palabra con </w>
ok("(" in nombres and ")" in nombres, f"fichas de 'hatching \\(texture\\)': {nombres}")
ok(all(p == 1.0 for p in pesos), f"pesos: {pesos}")
ok(
    fichas == tok("hatching (texture)").input_ids[1:-1],
    "mismas fichas que el texto 'hatching (texture)' escrito tal cual",
)

fichas, pesos = lpw.get_prompts_tokens_with_weights(tok, "1girl, (monochrome:1.3), manga")
print(
    "  fichas y pesos de '1girl, (monochrome:1.3), manga':",
    list(zip(tok.convert_ids_to_tokens(fichas), pesos)),
)
fichas_planas, _ = lpw.get_prompts_tokens_with_weights(tok, "1girl, monochrome, manga")
ok(fichas == fichas_planas, "las fichas son las mismas con y sin peso (solo cambia el peso)")

with torch.no_grad():
    con = G.codificar(lpw, tx, "1girl, (monochrome:1.3), manga", "")["prompt_embeds"][0].float()
    sin = G.codificar(lpw, tx, "1girl, monochrome, manga", "")["prompt_embeds"][0].float()
pos_peso = [i + 1 for i, p in enumerate(pesos) if p != 1.0]  # +1 por la ficha de inicio
fin = sin[-1]
for j in range(con.shape[0]):
    if j in pos_peso:
        esperado = fin + (sin[j] - fin) * 1.3
        dif = (con[j] - esperado).abs().max().item()
        cambio = (con[j] - sin[j]).norm().item()
        ok(
            dif < 0.05 * esperado.abs().max().item() and cambio > 1.0,
            f"posición {j} (monochrome, peso 1.3): cambió {cambio:.1f} (norma); coincide con la fórmula del Space (dif. máx. {dif:.3f}, redondeo bf16)",
        )
    else:
        ok(torch.equal(con[j], sin[j]), f"posición {j} sin peso: idéntica")

with torch.no_grad():
    esc = G.codificar(lpw, tx, "hatching \\(texture\\)", "")["prompt_embeds"][0]
    ids = [tok.bos_token_id] + tok("hatching (texture)").input_ids[1:-1] + [tok.eos_token_id]
    ids_t = torch.tensor([ids])
    directo = torch.cat(
        [
            tx.text_encoder(ids_t, output_hidden_states=True).hidden_states[-2],
            tx.text_encoder_2(ids_t, output_hidden_states=True).hidden_states[-2],
        ],
        dim=-1,
    )[0]
    sin_barra = G.codificar(lpw, tx, "hatching (texture)", "")["prompt_embeds"][0]
ok(
    torch.equal(esc, directo),
    "'hatching \\(texture\\)' = codificar directamente 'hatching (texture)' (paréntesis literales, sin pesos)",
)
ok(
    not torch.equal(esc, sin_barra),
    "y es distinto de 'hatching (texture)' sin barra (que pesaría texture a 1.1)",
)

if "--completa" in sys.argv:
    print("4) Mismos latentes que la tubería del Space (512x512, 4 pasos, semilla 1201)")
    _, libre, _ = G.memoria()
    if libre < 7.5:
        print(
            f"  OMITIDA: hay {libre:.1f} GB libres y hacen falta ~7.5 GB. Córrala con la máquina libre."
        )
    else:
        G.ceder_ante_el_oom()
        motor = G.Motor(ruta, 0)
        p = motor.pipe
        espacio = lpw.SDXLLongPromptWeightingPipeline(
            vae=p.vae, text_encoder=tx.text_encoder, text_encoder_2=tx.text_encoder_2, tokenizer=tx.tokenizer,
            tokenizer_2=tx.tokenizer_2, unet=p.unet, scheduler=p.scheduler, add_watermarker=False,
        )  # fmt: skip
        espacio.set_progress_bar_config(disable=True)
        prompt = (
            "1girl, safe, solo, (white plate armor:1.3), praying, hatching \\(texture\\), (monochrome:1.2), "
            + G.CALIDAD
        )
        neg = "lowres, bad anatomy, color, colorful"
        comun = dict(
            width=512, height=512, num_inference_steps=4, guidance_scale=5.0, output_type="latent"
        )
        t1 = time.time()
        with torch.no_grad():
            a = espacio(
                prompt=prompt,
                negative_prompt=neg,
                generator=torch.Generator("cpu").manual_seed(1201),
                **comun,
            ).images
            b = p(
                **G.codificar(lpw, tx, prompt, neg),
                generator=torch.Generator("cpu").manual_seed(1201),
                **comun,
            ).images
        dif = (a.float() - b.float()).abs().max().item()
        ok(
            dif == 0.0,
            f"latentes Space vs generador: diferencia máxima {dif} ({time.time() - t1:.0f} s)",
        )

print()
print("RESULTADO:", "TODO BIEN" if not fallas else f"{len(fallas)} FALLA(S)")
sys.exit(1 if fallas else 0)
