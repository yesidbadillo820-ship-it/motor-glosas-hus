# Diseño de referencia del Motor de Glosas IA (Google Stitch, 29-10-2026)

**Qué es.** Son las maquetas que Yesid sacó de Google Stitch el 29-10-2026, con los prompts
de `docs/PROMPTS_STITCH_REDISENO.md`. Sirven de guía para el rediseño: la bandeja con la
ficha completa, el calendario de conciliaciones y el aspecto de toda la página (bitácora
`2026-10-29_1016_rediseno-visual-y-calendario-de-conciliaciones.md`).

**Qué NO es.** No es código del motor y no se sirve en la página. Los datos son de
ejemplo, inventados por Stitch: pacientes, facturas, valores y personas. También son de
ejemplo algunas frases legales, y varias no son ciertas:
- «Acuerdo 256 de 2001, derogado por la Res. 2284»;
- «sujeto a cobro ejecutivo según Ley 1438»;
- el artículo que se le atribuye al Dec. 4747.

En la página real, cada texto y cada cifra los pone el motor.

**Qué hay:**
- `DESIGN.md`: el sistema de diseño, con colores, letra, tamaños y espaciado.
- Una carpeta por pantalla, cada una con:
  - `pantalla.jpg`, la foto achicada;
  - `code.html`, la maqueta: usa Tailwind y fuentes de Google desde internet, solo para verla.
- Las pantallas son: ingreso, hoja de estilo, inicio, bandeja de glosas, analizar glosa,
  conciliaciones, objeciones DGH, pre-auditoría, contratos y tarifas, e informes.

**Cómo se usa al construir.** Los colores y medidas de `DESIGN.md` se pasan a las
variables `--sds-*` de `static/sinac-ds.css`. Así la página no depende de Tailwind ni de
internet. Cada pantalla se arma con los datos reales del motor y se compara con su
`pantalla.jpg`.
