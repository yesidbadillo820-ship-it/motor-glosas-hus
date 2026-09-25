# BIBLIA VISUAL — Guía de uso con ComfyUI / Stable Diffusion local

> Esta guía explica **cómo usar** las fichas de personaje y los prompts de
> capítulo de esta carpeta. Está escrita para la opción sin límites: Stable
> Diffusion corriendo en tu propia máquina con ComfyUI, sin créditos, sin
> suscripción, sin censura de plataforma.

---

## 1. Qué necesitas instalado

| Pieza | Para qué | Nota |
|---|---|---|
| **ComfyUI** | El motor con el que generas todo | Interfaz de nodos; corre local |
| **Un checkpoint SDXL orientado a ilustración/anime** | El "estilo" base de todo el manga | Se descargan gratis de Civitai. Elige uno entrenado con etiquetas tipo Danbooru: son los que responden bien al formato de prompt de estas fichas |
| **ControlNet** (OpenPose, Lineart, Depth) | Controlar pose y composición de cada viñeta | Imprescindible para que un panel salga como lo pide el guion, no como la IA quiera |
| **IP-Adapter / reference-only** | Consistencia rápida de un personaje | Solución de nivel intermedio |
| **kohya_ss** (o el entrenador de LoRA que prefieras) | Entrenar un LoRA por personaje | Esta es **la** solución real para 270 páginas |

**Hardware mínimo realista:** GPU con 8 GB de VRAM para generar; 12 GB o más
si vas a entrenar LoRAs cómodamente. Con menos, funciona igual pero más lento.

---

## 2. El problema real: consistencia, no calidad

Generar *una* imagen bonita de Alejandro Magno es fácil. Generar **796 paneles**
donde Alejandro se vea siempre igual, es el trabajo de verdad. Hay tres niveles
de solución, y conviene subirlos en este orden:

**Nivel 1 — Prompt fijo + seed fijo.**
Usa el `Prompt base` de la ficha tal cual, sin cambiar una palabra, y mantén el
mismo seed entre generaciones del mismo personaje. Barato, imperfecto: el
personaje se parecerá pero variará entre panel y panel.

**Nivel 2 — Hoja de referencia + IP-Adapter.**
Genera 1 imagen buena del personaje, cúrala, y úsala como referencia visual en
cada panel nuevo vía IP-Adapter. Mucho mejor, todavía no perfecto.

**Nivel 3 — LoRA por personaje. (El que de verdad resuelve esto.)**
1. Genera 30-40 imágenes del personaje usando el prompt base, variando pose,
   ángulo y expresión.
2. Cura las 15-20 mejores (que se vean como la misma persona).
3. Entrena un LoRA con ellas: ~1.500-2.500 pasos suele bastar para un
   personaje. Nombra el LoRA con el token de la ficha (`alejandro_magno`).
4. A partir de ahí, invocas `<lora:alejandro_magno:0.8>` en cualquier panel y
   sale el mismo hombre siempre.

**Orden recomendado de trabajo:** no entrenes los 40 de una. Empieza por los
10 que más aparecen: Alejandro Magno, Juana de Arco, Nerea, Tobías, Catalina
de Erauso, Musashi, Boudica, Espartaco, Vlad III y Zeus.

---

## 3. Estilo base del proyecto (va en TODOS los prompts)

Pega este bloque al final de cada prompt para que toda la obra se vea como una
sola obra:

```
dark fantasy manga style, seinen illustration, dramatic chiaroscuro lighting,
heavy ink shading, screentone texture, cinematic composition, detailed linework,
muted desaturated palette, high contrast
```

**Prompt negativo global** (el mismo siempre):

```
lowres, bad anatomy, bad hands, missing fingers, extra fingers, fused fingers,
extra limbs, deformed face, mutated, text, watermark, signature, username,
jpeg artifacts, blurry, out of focus, 3d render, photorealistic, chibi, moe,
cute, bright saturated colors, modern clothing, modern background, nsfw
```

**Regla dura del proyecto:** nunca escribas en un prompt el nombre de un anime,
manga o personaje existente para "copiar su estilo". La obra tiene su propia
identidad visual y esa regla ya aplicaba al guion; ahora aplica también al arte.
Describe el estilo con adjetivos, no con franquicias ajenas.

---

## 4. Formato de las fichas

Cada personaje tiene:

- **Token** — el identificador único. Úsalo siempre igual, en prompts y como
  nombre del LoRA. Nunca lo traduzcas ni lo cambies.
- **Físico / Vestimenta / Arma / Marca del Eco** — la descripción canónica.
  Si algo no está aquí, es libre; si está aquí, no lo cambies entre capítulos.
- **Paleta** — 3 colores. El primero domina la figura, el segundo el detalle,
  el tercero es el acento (normalmente el color de su Eco o su cultura).
- **Prompt base** — listo para pegar. Ya está en formato de etiquetas
  (`tag, tag, tag`) porque es lo que entienden los modelos tipo Danbooru.

---

## 5. Resoluciones por tipo de viñeta

| Tipo de panel | Resolución SDXL | Uso |
|---|---|---|
| Splash / página completa | 832 × 1216 | Aperturas y cierres de capítulo |
| Panel ancho / horizontal | 1216 × 832 | Campos de batalla, establecimientos |
| Panel estándar | 1024 × 1024 | La mayoría de las viñetas |
| Close-up de rostro | 896 × 1152 | Reacciones, diálogo cargado |

El guion ya te dice cuál es cuál: donde el capítulo dice `(panel ancho)`,
`(splash)` o `(close-up)`, usa la resolución correspondiente.

---

## 6. Flujo de trabajo sugerido, de principio a fin

1. **Fase 1 — Diseño.** Genera hojas de referencia de los 40 personajes con los
   prompts base de `01-comandantes-humanos.md` y `02-generales-divinos.md`.
2. **Fase 2 — Consistencia.** Cura imágenes y entrena LoRAs de los 10
   principales.
3. **Fase 3 — Producción.** Abre el archivo de prompts del capítulo que vas a
   ilustrar (carpeta `prompts-capitulos/`), y genera panel por panel usando
   ControlNet para forzar la composición que pide el guion.
4. **Fase 4 — Montaje.** Los paneles se arman en páginas en cualquier editor
   (Krita, Photoshop, Clip Studio). El texto de diálogo y las CAPTION salen
   directo del guion de `capitulos/`.

---

## 7. Advertencia honesta

Esto no es un botón mágico. Ilustrar 270 páginas con este método es un proyecto
de meses, no de tardes — pero es el único camino que no te cobra por imagen, no
te limita el contenido, y te deja dueño de todo lo que produzcas. Las fichas y
los prompts de esta carpeta existen para que no tengas que decidir dos veces
cómo se ve nada.
