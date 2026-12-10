### G-73: el registro de decisiones y el tablero, al día con lo fusionado (10-12)

El registro (`docs/DECISIONES_DEL_AUDITOR.md`) tiene una regla para G-73: lo que había que
construir dice «Falta hacerlo» hasta que su PR esté fusionado. Por eso los lotes no tocaban
el registro: así no chocaban entre ellos. Yesid fusionó el 09-12 y el 10-12 los lotes B1 a
B4, R1 a R8, E1, E2, E3, E5 y E6, y los de P-199, P-262 y P-295, pero el registro y el
tablero seguían diciendo que faltaban.

Lo que se hizo:

- **Registro.** 28 puntos que decían «Falta hacerlo» ahora dicen «Hecho: PR #…, fusionado el
  …», cada uno con el PR que lo hizo. Son P-11, P-12, P-43, P-48, P-50, P-60, P-83, P-158,
  P-159, P-160, P-182, P-184, P-192, P-198, P-201, P-242, P-252, P-254, P-260, P-263,
  P-266, P-268, P-269, P-270, P-271, P-275, P-295 y P-305. En P-50, P-184 y P-201 la frase
  venía partida en dos renglones.
- **Lo que sigue diciendo «Falta hacerlo», con razón.**
  - Los 6 del lote E4 (#1486), que está en borrador: P-04, P-09, P-16, P-19, P-81 y P-172.
  - Los 6 que dependen del PC o de Yesid: P-34, P-58, P-178, P-185, P-210 y P-218.
  - La regla misma.
- **Tablero (`PROYECTO.md`).** En el bloque de G-73 quedan marcados P-295, P-262, P-199, P-39 y
  los grupos B, R y E con obra, con sus PR. Quedan abiertos E4 y lo que depende del PC o de
  Yesid.

Los puntos de R sin «Falta hacerlo» en el registro no se tocaron: su nota al pie ya decía
lo que queda, sin esa frase.

#### PENDIENTE

- Cuando se fusione el #1486 (E4), poner «Hecho» en sus 6 puntos y marcar su casilla del
  tablero.

#### LO QUE SIGUE

- Nada más de G-73 desde la nube: lo que queda es del PC (las lecturas de F, la del F8 a 30
  días) o de Yesid (P-34, P-58, P-273 y las preguntas del 09-12).

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: 28 «Falta hacerlo» → «Hecho: PR #…, fusionado el …».
- `PROYECTO.md`: el bloque de G-73, con lo fusionado marcado.
