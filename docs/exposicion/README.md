# La exposición integral en Word

Aquí está lo necesario para volver a armar
`docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.docx`, la versión en Word de
`docs/EXPOSICION_INTEGRAL_MOTOR_DE_GLOSAS.md`. La pidió Yesid el 09-11-2026
«para presentarlo».

| Archivo | Qué es |
|---|---|
| `md_a_docx_sinac.py` | Arma el Word sobre la plantilla de SINAC (`.claude/skills/oficios-sinac/plantilla/`), sin tocar el membrete. Solo usa la biblioteca estándar de Python. |
| `diagramas.html` | El dibujo de las seis figuras, hecho en HTML. No baja nada de internet. |
| `dibujar_diagramas.js` | Saca las figuras de `diagramas.html` como PNG, con Playwright. |
| `img/` | Las seis figuras ya sacadas, reducidas a 96 colores para que pesen menos. |

## Cuándo se usa

- **Si cambió el texto del `.md`**, desde la raíz del repositorio se corre:

  ```
  python docs/exposicion/md_a_docx_sinac.py
  ```

  Después se sube el `.docx` nuevo junto con el `.md`.
- **El mismo programa arma la guía de uso** (`docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`, con
  sus capturas de `docs/guia/img/`):

  ```
  python docs/exposicion/md_a_docx_sinac.py --md docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md --salida docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx
  ```

  Las imágenes de un `.md` se ponen con la forma de siempre, `![pie de figura](ruta)`,
  con la ruta relativa al `.md`.
- **Si cambió un dibujo**:
  1. se edita `diagramas.html`;
  2. se corre `node docs/exposicion/dibujar_diagramas.js`;
  3. se vuelve a armar el Word.

## Qué figuras lleva, y en lugar de qué

| Figura | Archivo | Reemplaza en el Word a |
|---|---|---|
| 1. Cómo se integra el motor en el hospital | `img/d4.png` | El dibujo en texto del capítulo 2.5, que no cabe a lo ancho de la hoja |
| 2. El camino de una glosa | `img/d1.png` | El diagrama Mermaid del capítulo 4.1 |
| 3. Cómo se lanza un bot desde la página | `img/d5.png` | El dibujo en texto del capítulo 6.1 |
| 4. Cómo se relacionan los componentes | `img/d2.png` | El diagrama Mermaid del capítulo 9.2 |
| 5 y 6. El recorrido de una factura | `img/d3a.png`, `img/d3b.png` | El diagrama de secuencia del capítulo 9.3, partido en dos para que la letra se lea en hoja carta |

Las frases «La misma secuencia, en texto…» y «La misma idea, en texto:» y su
bloque no se ponen en el Word, porque ahí el dibujo sí se ve.

## Para hacer diapositivas en Gamma

`GUION_DIAPOSITIVAS_GAMMA.md` es un guion de 10 diapositivas, sacado de la
exposición sin agregar nada, listo para pegar en Gamma (gamma.app). Se pidió el
09-11-2026: «como usar este word en gamma para que me haga unas diapositivas».

**Hay otro guion para directivos:** `GUION_DIAPOSITIVAS_GAMMA_DIRECTIVOS.md`, con 20
diapositivas. Se usa igual. En el plan gratis de Gamma se pega en dos tandas: de la 1
a la 10 y de la 11 a la 20.

**Por qué el guion y no el Word entero.** Gamma resume y reescribe lo que le
llega. Con 140 hojas, sobre todo en el plan gratis (unas 10 diapositivas por vez),
se pierde lo más importante: qué está en uso, qué falta validar y qué es
experimental. Además, el Word trae detalles internos del PC que no hace falta
subir a un servicio de afuera.

**Cómo se usa:**

1. En Gamma: «Crear nuevo» → «Pegar texto». Se pega el guion completo.
2. Se escoge «Presentación».
   - Si ofrece «Tarjeta por tarjeta», se escoge: cada bloque separado por `---` sale
     en su propia diapositiva.
   - Si ofrece «Conservar» el texto, también se escoge, para que no lo reescriba.
3. Antes de presentar, se revisa que no haya cambiado las cifras (73 %, 18 %, 25.451,
   7.738) ni haya pasado lo experimental a «en uso».
4. En la diapositiva «El camino de una glosa» se puede poner la figura
   `img/d1.png`.

## La letra

El texto va en Bookman Old Style: 11 puntos el cuerpo y 10 las tablas, como pide
la habilidad oficios-sinac. Word en Windows la trae. Para un PDF con la letra
exacta, se abre el `.docx` en Word y se guarda como PDF.
