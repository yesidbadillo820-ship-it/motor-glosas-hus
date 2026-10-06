# Página viva del capítulo 1 (prototipo, 05-10-2026)

`pagina-viva-cap1.html` es una muestra de **dos páginas de manga del capítulo 1**
(«El ritual prohibido», 12 viñetas) para leer con el scroll en el celular o en
el PC. Es un solo archivo que funciona sin internet.

## Qué muestra

- Maqueta de manga: viñetas de tamaños distintos, diagonales, viñetas a
  sangre y orden de lectura claro.
- Rotulación: globos de diálogo, nube de pensamiento, murmullo con línea
  discontinua, grito con picos, cartelas y onomatopeyas dibujadas
  (ZUUUN, TUM, HAH, KLIK).
- Vida: la antorcha parpadea, el ritual respira, flotan brasas y ceniza, y
  hay un paralaje leve entre la figura y el fondo con el scroll, el ratón o
  la inclinación del teléfono. Los golpes entran en orden de lectura.
- Sonido (se activa con un toque): golpes y ambiente hechos por código.
  **Sin voces:** el autor las probó y decidió quitarlas el 06-10-2026
  («solo el sonido y movimiento»).
- El texto de los globos es el del guion, palabra por palabra
  (`../datos/guerra-data.json`).

## Lo que NO es todavía (dicho por el editor que la revisó tres veces)

- **El arte es provisional.** Los personajes son recortes de las 6
  ilustraciones del autor (`../assets/art/`), y el escenario está pintado
  por código. Por eso no hay poses nuevas, y se nota la mezcla de estilos.
  El arte definitivo sale de las indicaciones por viñeta de
  `../../biblia-visual/animagine/` (Animagine XL 4.0).
- Solo se probó en Chromium, sin tarjeta gráfica y sin teléfono real.
- Algunas decisiones de puesta en escena no están en el guion (las dos
  brechas del muro, dónde van las antorchas, Musashi junto a la brecha):
  las aprueba el autor.

Las fuentes de trabajo (scripts, capas, mediciones y las tres rondas del
editor) quedaron en el espacio temporal de la sesión que la hizo. Este
archivo es la versión final de la ronda 3.
