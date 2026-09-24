# Lector — Edición coleccionista

Lector web autónomo de **La Guerra del Dios Creador**: un único archivo HTML
que funciona sin conexión en cualquier PC o celular.

- **Tira de manga vertical**: viñetas compuestas por página, con globos de
  diálogo, cartelas, onomatopeyas y la acotación de cada viñeta.
- **Arte en tinta procedural** (`src/art.js`): 29 escenarios, siluetas por
  personaje, poses, contraluz, efectos (líneas de acción, relámpagos, grietas,
  luz divina…) y los Doce Hermanos como figuras abstractas.
- **El mundo cambia al romperse las Llaves**: el cielo se tiñe de rojo tras el
  Sol Oscuro, las rocas flotan tras el Eje Invertido, los caídos permanecen
  tras el Velo Roto.
- **Portadas y cierres de capítulo**: tarjeta de título, memorial de caídos y
  la Llave que se rompe en pantalla.
- **Códice** (56 fichas, sin spoilers hasta leer), **mapa de Pangea Nova** y
  ajustes de lectura.
- Las **ilustraciones a color** de `assets/art/` se usan en portadas, códice y
  como láminas dentro del capítulo.

## Estructura

| Ruta | Contenido |
|---|---|
| `src/app.js` | Aplicación: rutas, tira de lectura, rotulación, códice, mapa |
| `src/art.js` | Motor de arte procedural en canvas |
| `src/reader.css` | Diseño (tokens de tema claro/oscuro) |
| `src/template.html` | Plantilla del HTML final |
| `src/build.js` | Ensambla todo en `edicion/la-guerra-del-dios-creador.html` |
| `src/parse-chapters.js` | Convierte los capítulos `.md` en `datos/guerra-data.json` |
| `datos/direccion.json` | Dirección visual de las 796 viñetas (escenario, plano, efecto, personajes, SFX…) |
| `datos/codex.json` | Fichas del códice |
| `assets/art/` | Ilustraciones (webp) |
| `assets/fonts/` | Tipografías embebidas (Shippori Mincho B1, Dela Gothic One, Comic Neue, JetBrains Mono) |
| `tools/assemble-direccion.js` | Reconstruye `direccion.json` y `codex.json` desde el flujo de dirección visual |

## Compilar

```bash
node la-guerra-del-dios-creador/lector/src/build.js
```

Genera `edicion/la-guerra-del-dios-creador.html` (≈2,5 MB, todo embebido).

## Añadir ilustraciones

Guarda la imagen en `assets/art/` como `<personaje>_portrait.webp` (retrato
vertical) o `<personaje>_full.webp` (cuerpo entero), añade el personaje al
mapa `ILLUS` de `src/app.js` y vuelve a compilar.
