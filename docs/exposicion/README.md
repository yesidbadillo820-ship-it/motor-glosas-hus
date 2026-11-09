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

## La letra

El texto va en Bookman Old Style: 11 puntos el cuerpo y 10 las tablas, como pide
la habilidad oficios-sinac. Word en Windows la trae. Para un PDF con la letra
exacta, se abre el `.docx` en Word y se guarda como PDF.
