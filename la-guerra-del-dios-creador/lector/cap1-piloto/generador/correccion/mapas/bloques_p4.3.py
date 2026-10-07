"""Muestra cómo parte el lector de prompts (el del Space) un prompt en bloques de 75 piezas.

POR QUÉ EXISTE (07-10-2026, corrección de p4.3)
  El lector del Space (get_weighted_text_embeddings_sdxl, en lpw_stable_diffusion_xl.py)
  corta el prompt cada 75 piezas («tokens») y codifica cada bloque por separado con el
  codificador de texto. Dentro de un bloque las etiquetas se «contagian» entre sí; entre
  bloques, mucho menos. En p4.3 sirve para dejar a Nerea en el bloque 1 y a Alejandro en
  el bloque 2, y que «de espaldas» no se le pegue a ella.
  Ojo: «BREAK» NO corta bloque en este lector: lo convierte en la palabra «break» con
  peso -1 (líneas 99-132 de lpw_stable_diffusion_xl.py). Por eso aquí no se usa.

CÓMO
  Imita a parse_prompt_attention + get_prompts_tokens_with_weights + group_tokens_and_weights
  con la librería liviana `tokenizers` (sin PyTorch) y el vocabulario de Animagine XL 4.0.
  Añade al final lo mismo que el generador: «, masterpiece, high score, great score, absurdres».

USO
  venv/bin/python bloques_p4.3.py archivo_trabajo.json [id]
"""

import glob
import json
import os
import re
import sys

from tokenizers import Regex, Tokenizer, normalizers, pre_tokenizers
from tokenizers.models import BPE

HF = "/tmp/claude-0/-home-user-motor-glosas-hus/64a57675-2b28-559c-bf8e-8b3336ce43f0/scratchpad/arte-local/hf"
TOK = glob.glob(
    os.path.join(HF, "hub/models--cagliostrolab--animagine-xl-4.0/snapshots/*/tokenizer")
)[0]
COLA_CALIDAD = ", masterpiece, high score, great score, absurdres"


def tokenizador() -> Tokenizer:
    vocab = json.load(open(os.path.join(TOK, "vocab.json"), encoding="utf-8"))
    merges = []
    for linea in open(os.path.join(TOK, "merges.txt"), encoding="utf-8").read().split("\n")[1:]:
        if linea.strip():
            a, b = linea.split()
            merges.append((a, b))
    t = Tokenizer(
        BPE(
            vocab=vocab,
            merges=merges,
            continuing_subword_prefix="",
            end_of_word_suffix="</w>",
            fuse_unk=False,
            unk_token="<|endoftext|>",
        )
    )
    t.normalizer = normalizers.Sequence(
        [normalizers.NFC(), normalizers.Replace(Regex(r"\s+"), " "), normalizers.Lowercase()]
    )
    t.pre_tokenizer = pre_tokenizers.Sequence(
        [
            pre_tokenizers.Split(
                Regex(r"""'s|'t|'re|'ve|'m|'ll|'d|[\p{L}]+|[\p{N}]|[^\s\p{L}\p{N}]+"""),
                behavior="removed",
                invert=True,
            ),
            pre_tokenizers.ByteLevel(add_prefix_space=False),
        ]
    )
    return t


RE_ATT = re.compile(r"\\\(|\\\)|\\\[|\\]|\\\\|\\|\(|\[|:([+-]?[.\d]+)\)|\)|]|[^\\()\[\]:]+|:", re.X)


def partes_con_peso(texto: str):
    """Copia de parse_prompt_attention del lector (sin el BREAK, que aquí no se usa)."""
    res, rb, sb = [], [], []

    def mult(p, m):
        for i in range(p, len(res)):
            res[i][1] *= m

    for m in RE_ATT.finditer(texto):
        s, w = m.group(0), m.group(1)
        if s.startswith("\\"):
            res.append([s[1:], 1.0])
        elif s == "(":
            rb.append(len(res))
        elif s == "[":
            sb.append(len(res))
        elif w is not None and rb:
            mult(rb.pop(), float(w))
        elif s == ")" and rb:
            mult(rb.pop(), 1.1)
        elif s == "]" and sb:
            mult(sb.pop(), 1 / 1.1)
        else:
            res.append([s, 1.0])
    for p in rb:
        mult(p, 1.1)
    for p in sb:
        mult(p, 1 / 1.1)
    return res


def bloques(prompt: str):
    t = tokenizador()
    piezas = []
    for txt, w in partes_con_peso(prompt + COLA_CALIDAD):
        for tok in t.encode(txt, add_special_tokens=False).tokens:
            piezas.append((tok.replace("</w>", " "), w))
    return [piezas[i : i + 75] for i in range(0, len(piezas), 75)]


if __name__ == "__main__":
    trabajos = json.load(open(sys.argv[1], encoding="utf-8"))
    quiero = sys.argv[2] if len(sys.argv) > 2 else None
    for tr in trabajos:
        if quiero and tr["id"] != quiero:
            continue
        bs = bloques(tr["prompt"])
        print(f"== {tr['id']}: {sum(len(b) for b in bs)} piezas en {len(bs)} bloque(s)")
        for i, b in enumerate(bs, 1):
            print(f"-- bloque {i} ({len(b)} piezas): " + "".join(p for p, _ in b).strip())
