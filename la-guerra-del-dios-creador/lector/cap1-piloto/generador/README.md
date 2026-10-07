# Generador de viñetas — capítulo 1 de «La Guerra del Dios Creador»

**Qué es.** Un solo programa (`generador.py`) que dibuja las viñetas del manga
con Animagine XL 4.0 en esta máquina, sin tarjeta gráfica. Junta las dos
mitades que había:

- `prompts-personajes/pruebas/probar_local.py` aportaba leer los prompts
  como el Space público.
- `arte-local/gen.py` aportaba IP-Adapter y ControlNet.

Hecho el 06-10-2026.

## Qué hace

- **Lee los prompts igual que el Space.** «(white plate armor:1.3)» pesa de
  verdad, y «hatching \\(texture\\)» llega con los paréntesis escritos. Al
  final agrega «masterpiece, high score, great score, absurdres», como la
  casilla *Quality Tags* del Space. Usa Euler a, 28 pasos y CFG 5.
  - Para eso usa la **misma función** de la tubería del Space
    (`lpw_stable_diffusion_xl.py`, ya descargada). Los números que salen de
    ahí se le pasan a las tuberías oficiales de diffusers, que sí saben de
    IP-Adapter y de ControlNet.
  - No se usó *compel*: escribe los pesos con otra sintaxis y los aplica con
    otra fórmula, así que los prompts ya probados en el Space darían otras
    imágenes.
- **Cara de referencia (IP-Adapter), opcional.** Una imagen del personaje
  ayuda a que la cara se parezca. Ver la tabla de abajo.
- **Composición forzada (ControlNet de profundidad), opcional.** Un mapa en
  gris: blanco es cerca y negro es lejos.
- **Varias candidatas por viñeta.** Una por cada semilla. Por cada una deja:
  - el PNG en color tal como sale;
  - una copia en gris;
  - un JSON con el prompt exacto enviado, el negativo, la semilla, los
    ajustes, los tiempos y la memoria.

  Al terminar la viñeta arma `<id>_hoja.png`, con las candidatas lado a lado
  y la semilla escrita debajo.
- **Retomable.** Lo ya dibujado se salta. Los latentes se guardan antes de
  decodificar, así que si algo se corta en el último minuto no se pierde la
  media hora de dibujo.
- **Nunca se queda mudo.** Escribe la hora, la viñeta, la candidata y el
  paso n/28, cuánto tardó ese paso, cuánto falta y la RAM. En las fases
  largas sin pasos avisa cada 30 s que sigue vivo.
- **Cuida la RAM.**
  - Codifica primero todos los textos y las caras, y suelta esos
    codificadores antes de cargar la UNet.
  - Carga IP-Adapter y ControlNet solo si un trabajo los pide, y los suelta
    cuando el siguiente no los usa.
  - Antes de cada pieza mira si hay memoria. Si no hay, avisa, espera y, si
    sigue sin haber, deja el trabajo pendiente y dice qué hacer.

## Cómo se usa

```
cd .../scratchpad/cap1/gen
../../arte-local/venv/bin/python generador.py trabajos.json > log.txt 2>&1
```

Opciones:

| Opción | Para qué |
|---|---|
| `--revisar` | Valida el archivo y estima el tiempo, sin dibujar. Úsela antes de lanzar algo largo. |
| `--solo id1,id2` | Solo esos trabajos. |
| `--hojas` | Solo rearma las hojas de contactos. |
| `--precision auto\|fp32\|bf16` | `auto` usa bf16 si la CPU tiene AMX y fp32 si no (ver «Velocidad»). |
| `--espera-memoria N` | Minutos que espera si falta RAM (30 por defecto). |

Para seguirlo mientras corre: `tail -f log.txt`.

## Formato del trabajo

El archivo es una lista JSON. Los campos con `?` son opcionales; entre
paréntesis va el valor que toman si no se ponen.

```json
[
  {
    "id": "c01_p5.2",
    "prompt": "1girl, safe, solo, ..., (white plate armor:1.3), ..., hatching \\(texture\\), ...",
    "negative": "lowres, bad anatomy, ..., color, colorful, partially colored, spot color",
    "width": 832, "height": 1216,
    "seeds": [1201, 1202, 1203],
    "out_dir": ".../cap1/arte/c01_p5.2",

    "ref_image": ".../lector/assets/art/juana_portrait.webp",
    "ref_crop": [155, 15, 455, 315],
    "ref_gray": true,
    "ref_scale": 0.4,
    "ref_weights": "plus-face",

    "control_image": ".../arte-local/control/p1-1_depth.png",
    "control_scale": 0.5,
    "control_end": 0.7,

    "steps": 28, "cfg": 5
  }
]
```

- `ref_*?`: cara de referencia.
  - `ref_crop?`: recorte de la cara en píxeles, [x0, y0, x1, y1].
  - `ref_gray?` (true): pasa la referencia a gris para que no se cuele color.
  - `ref_scale?` (0.4): cuánto pesa la referencia.
  - `ref_weights?` ("plus-face"): «plus-face» para la cara o «plus» para el
    personaje entero. Los pesos «plus» no están descargados todavía
    (~850 MB). El generador los baja solo la primera vez que se pidan.
- `control_*?`: mapa de profundidad.
  - `control_scale?` (0.5): cuánto manda el mapa.
  - `control_end?` (0.7): hasta qué fracción de los pasos manda el mapa.
    Después la IA termina libre los detalles.
- `steps?` (28) y `cfg?` (5): pasos y CFG.
- `nota?`: texto libre, se copia tal cual al JSON de cada candidata.
- El mapa de control debe tener la **misma proporción** que la viñeta; si
  no, el generador avisa, porque la composición saldría estirada.
- Ejemplo completo y probado: `prueba/trabajos_prueba.json`.

## Velocidad y memoria (medidas el 06-10-2026, máquina sola)

**Lo que cambió.** El 06-10 la máquina se reinició en otra CPU, que **no
tiene AMX** (la instrucción que acelera bfloat16). Lo comprueba
`grep amx /proc/cpuinfo`: hoy no sale nada. Con AMX, bf16 tardaba ~11 s por
paso; sin AMX tarda ~117 s. Por eso el generador escoge solo: bf16 si hay
AMX y fp32 si no.

Medido con `medir_velocidad.py`: 832x1216, CFG 5, semilla 1201, prompt de
Juana rezando. Los segundos por paso se promedian sin contar el primero.

| Motor de la UNet | s/paso (3 pasos) | s/paso (28 pasos) | RAM al dibujar | Pico al cargar | Desvío tras 3 pasos frente a fp32 |
|---|---|---|---|---|---|
| PyTorch bf16 (lo usado hasta el 05-10) | 117,2 | — | 5,8 GB | 10,3 GB | 14,3 % |
| PyTorch «mixto» (bf16, convoluciones en fp32) | 96,0 | — | 6,5 GB | 10,3 GB | 10,9 % |
| **PyTorch fp32 (el escogido)** | **42,1** | **42,5** | **10,4–10,6 GB** | **13,2 GB** | referencia |
| OpenVINO 2026.4, UNet con pesos fp16 y cálculo fp32 | 34,2 | — | 13,3 GB | 13,3 GB | 0,56 % |
| OpenVINO 2026.4, pesos int8 (NNCF) | 26,8 | 27,3 | 8,4 GB | 9,4 GB | 12,8 % |

Notas sobre la tabla:

- **La «RAM al dibujar»** se midió entre un paso y otro. El pico real
  dentro de cada paso lo mide el generador cada segundo (ver «Pruebas
  hechas»).
- **El pico al cargar** sale de que el archivo del modelo y la copia
  convertida están un momento juntos.
- **El desvío tras 3 pasos** mide cuánto se aparta cada motor del cálculo
  en fp32 (lo más fiel al Space, que corre en fp16 en GPU). Sirve de vara:
  bf16 es lo que se venía usando.
- **El VAE** (decodificar la imagen) tarda 48–49 s en fp32 por mosaicos,
  con cualquier motor.
- **Por candidata de 28 pasos, medido con el generador** (ver «Pruebas
  hechas»):
  - fp32: 19,8 min sin extras, 21,0 con IP-Adapter, 22,9 con ControlNet;
  - bf16 sin AMX: ~55 min;
  - IP-Adapter + ControlNet (van solos en bf16): ~62 min.
- **Por qué fp32 y no OpenVINO:**
  - OpenVINO int8 es un 36 % más rápido. Con la misma semilla dio la misma
    composición y la misma pose, y la línea es igual de nítida
    (`_bench/comparacion_fp32_vs_ovint8.png`). Cambian detalles: pelo,
    oreja, el anillo de tiza.
  - Pero se desvía de fp32 tanto como bf16. Además, la UNet convertida **no
    admite IP-Adapter ni ControlNet** sin una conversión a medida.
  - Se queda PyTorch fp32: un solo motor, que hace todo y es el más fiel al
    Space.
  - Si algún día se quiere OpenVINO int8 solo para las viñetas sin
    referencia ni mapa, `convertir_ov.py` rehace la UNet en ~2 min (pico
    13 GB de RAM, 2,4 GB de disco) y `unet_ov.py` la conecta. Los archivos
    convertidos se borraron para cuidar el disco.

### El techo de memoria es 13,36 GB, no 15,7

La máquina tiene 15,7 GB. Pero todo lo que se lanza desde la terminal de
Claude Code vive en un grupo de procesos (cgroup) con tope de **13,36 GB**.

- Lo compruebas con
  `cat /sys/fs/cgroup/memory/process_api/*/claude-code-bash/memory.limit_in_bytes`.
- Se descubrió el 06-10, cuando el sistema cerró el generador con
  IP-Adapter + ControlNet en fp32 (13,29 GB ocupados).
- El generador lee ese tope y no la RAM de la máquina.
- Ese tope es **compartido**: dos dibujos en fp32 a la vez no caben. No lance
  otro proceso pesado mientras corre uno.

### Qué hace cuando algo no cabe

Antes de cargar nada, estima el pico de cada trabajo. Si en fp32 no cabe
(hoy: IP-Adapter + ControlNet juntos):

- ese trabajo se hace solo en bf16 y se deja para el final;
- lo dice en el log, por ejemplo: `-> va en bf16, más lento (~117 s por paso): en fp32 necesitaría ~14.8 GB y hay ~13.3 GB (IP-Adapter + ControlNet juntos)`;
- el JSON de la candidata dice `"precision": "bf16"`.

Si aun así el sistema cierra el proceso, queda una marca en
`out_dir/_cache/en_curso_*.json`. La siguiente corrida hace ese trabajo en
bf16 en vez de volver a caer igual.

## Pruebas hechas

### 1. Lectura de prompts igual que el Space (`prueba_pesos.py`)

Todo en OK: 18 comprobaciones en la prueba rápida y 19 con `--completa`
(`prueba_pesos.log`, `prueba_pesos_completa.log`).

- «(x:1.3)» se lee como `[['x', 1.3]]`.
- «hatching \\(texture\\)» se lee como `[['hatching (texture)', 1.0]]`: las
  fichas que llegan al codificador son `hat · ching · ( · texture · )`, todas
  con peso 1.
- Sin la barra, «hatching (texture)» le daría a *texture* peso 1,1.
- **Que el peso pesa:** en «1girl, (monochrome:1.3), manga», solo la
  posición de *monochrome* cambia. Su vector se movió 17,2 (norma) y coincide
  con la fórmula del Space, e' = fin + (e − fin) × 1,3, con diferencia máxima
  de 0,046 por redondeo. Las otras 7 posiciones quedan idénticas.
- **Los mismos latentes que la tubería del Space** (512x512, 4 pasos, semilla
  1201, bf16): la tubería del Space (`SDXLLongPromptWeightingPipeline`) y el
  generador dan diferencia máxima **0,0**, o sea, bit a bit iguales.

### 2. Imágenes de prueba, una semilla cada una

Todas en fp32, a 832x1216, con 28 pasos y CFG 5. Archivos en `prueba/`.

| Trabajo | Qué es | Total | Difusión (s/paso) | VAE | Pico RAM dibujando / VAE |
|---|---|---|---|---|---|
| `c01_p5.2_sinref` | Control: Juana rezando sin referencia, semilla 1201 | 1186 s (19,8 min) | 1136 s (40,6) | 49,6 s | 11,21 / 11,45 GB |
| `c01_p5.2_ip04` | Prueba (a): lo mismo + IP-Adapter plus-face 0,4 | 1259 s (21,0 min) | 1207 s (43,1) | 52,1 s | 12,90 / 13,02 GB |
| `c01_p1.1_cn` | Prueba (b): Fortaleza Cero + ControlNet depth 0,5 hasta el 70 %, semilla 1001 | 1374 s (22,9 min) | 1324 s (47,3) | 49,6 s | 12,77 / 12,62 GB |
| `humo_ip_cn` | Prueba corta, solo de memoria: IP-Adapter + ControlNet, 3 pasos | en fp32: **no cupo**, el sistema cerró el proceso | — | — | pasó de 13,3 GB |
| `humo_ip_cn` | Lo mismo, pasado solo a bf16 | 447 s | 395 s (131) | 51,7 s | 7,83 / 8,16 GB |

**Otros tiempos medidos:**

- **Carga del modelo:** el pico es 13,2 GB, y se debe a que el archivo y la
  copia en fp32 están un momento juntos. Con el disco en caché tarda 6–20 s.
  En frío, la primera vez tras reiniciar, tarda minutos: el disco lee unos
  14 MB/s.
- **Textos:** ~4 s por prompt.
- **Cara de referencia:** 4 s, o 3,5 min la primera vez que se lee del disco
  el codificador de 2,4 GB.
- **IP-Adapter + ControlNet en bf16, con 28 pasos:** ~62 min por candidata.

**Cómo salieron (juicio honesto, mirando las imágenes):**

- **Control sin referencia** (`c01_p5.2_sinref_s1201_gris.png`).
  - Bien: buen arte de tinta. Perfil, cabeza baja, ojos casi cerrados, manos
    juntas rezando.
  - Mal: la armadura de placas casi no se ve (sale gambesón y guantelete), el
    pelo queda algo largo para Juana y abajo aparece una franja blanca curva
    extraña. Esa franja es la lectura del modelo de «inside glowing chalk
    circle»: es del prompt, no del motor.
  - Sale casi idéntica a la del medidor fp32 con la misma semilla, como debe
    ser.
- **Prueba (a), IP-Adapter 0,4** (`c01_p5.2_ip04_s1201_gris.png`; lado a lado
  en `comparacion_juana_ip04.png`).
  - **Se conserva lo esencial de la pose:** rezo, cabeza inclinada hacia las
    manos.
  - **Cambia el encuadre:** la figura sale espejada, con las manos al mentón,
    y la armadura se ve más.
  - **El pelo sí se acerca a la referencia:** negro, lacio, corto, con el
    mechón sobre el ojo.
  - **El parecido de la cara no se puede confirmar:** la referencia es de
    frente y la viñeta es de perfil.
  - **Efecto secundario:** el fondo se aclara con humo blanco, lo que
    contradice «night, black sky». Seguramente el IP-Adapter arrastra el
    fondo gris claro de la ilustración de referencia.
  - **Lo del 05-10 (`arte-local/tiempos.json` y `comparativa.png`):** con
    escala **0,6** el IP-Adapter «se comió pose y expresión». Juana quedó de
    frente, mirando al lector, sin rezar. Con **0,4** se conservó la pose de
    lado. Hoy se confirma: 0,4 mantiene la acción.
  - **Para mejorar el parecido** convendría una referencia de perfil o de
    tres cuartos, y una cara de referencia sobre fondo oscuro.
- **Prueba (b), ControlNet depth** (`c01_p1.1_cn_s1001_gris.png`; con el mapa
  al lado en `comparacion_cn_mapa.png`).
  - **Funciona en lo que debe hacer:** la composición sigue el mapa al pie de
    la letra. Se ven la muralla anular con 8 torres, la misma perspectiva
    oblicua, el rayado de tinta y un cielo dramático.
  - **No aparecen los «20 círculos de tiza» ni las «20 columnas de humo».**
    Sale una sola columna central. El mapa no los trae, y el texto solo no
    alcanza.
  - **El suelo sale como un remolino:** el modelo lee el degradado del mapa
    como un cuenco.
  - **Para la viñeta final** hace falta dibujar en el mapa los círculos y las
    columnas, o subir la escala.

**Lo que no se probó:** los pesos «plus» generales (no están descargados);
varias semillas en un mismo trabajo con imágenes reales (la hoja de
contactos con 3 candidatas y una faltante se probó con imágenes ya
existentes); IP-Adapter + ControlNet con 28 pasos (solo con 3, para medir
memoria).

## Archivos

| Archivo | Qué es |
|---|---|
| `generador.py` | El generador. |
| `prueba_pesos.py` | Prueba de que lee los prompts como el Space. `--completa` compara además los latentes contra la tubería del Space. |
| `medir_velocidad.py` | Mide los segundos por paso en cada precisión. |
| `convertir_ov.py`, `unet_ov.py` | La prueba con OpenVINO (ver «Velocidad»). No los usa el generador. |
| `prueba/` | Los trabajos de prueba (`trabajos_prueba.json`), sus imágenes, JSON y hojas, los logs y las comparaciones lado a lado. |
| `trabajos_personajes.json`, `log_personajes.txt` | Lote de retratos (Nerea, Tobías, Boudica × 4 semillas) lanzado el 06-10 a las 16:23. Salen en `cap1/arte/personajes/`. |
| `_bench/` | Las medidas de velocidad y las imágenes de comparación. |
| `probar_local.py`, `lote_clave.json`, `log_clave.txt` | El lote anterior, detenido el 06-10. |
| `trabajos_cap1_h.json`, `trabajos_cap1_i.json`, `trabajos_cap1_j.json`, `trabajos_cap1_k.json` | La corrección de las viñetas 4.3, 8.2, 10.2, 11.1 y 12.2 (07-10-2026). La tanda h es el primer intento de las cinco; la i, el segundo de 4.3 y 10.2; la j, el tercero de 11.1. La k, en la noche, ataca las tres pegas que quedaron: el fondo de 12.2 (pared de cuarto) y el de 10.2 (bloques y vigas), y las miradas a cámara de 11.1. |
| `correccion/` | Lo de esa corrección. Lleva los trabajos de cada viñeta (`trabajo_c01_*.json`), los scripts que dibujan sus mapas de composición (`mapas/mapa_*.py`, más `bloques_p4.3.py`, que muestra cómo se parte un prompt en bloques de 75 piezas) y los mapas en webp. `contar.py` dice cuántos bloques ocupan el prompt y el negativo de cada trabajo: si el negativo ocupa más, el lector le agrega al prompt un bloque vacío. `notas_de_revision.md` dice qué salió en cada candidata y por qué se escogió una. |
