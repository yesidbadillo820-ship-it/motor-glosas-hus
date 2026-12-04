### Oficios SINAC: el ancho de las columnas según su contenido (04-12)

**Qué pidió Yesid.** Al armar el informe de pendientes del 04-12 en Word con el membrete,
Claude vio que el armador de oficios partía los números de factura en dos renglones, y
lo dejó propuesto como tarea aparte. Yesid: «Haz esta tarea aquí: “Ajustar el ancho de
las columnas en los oficios SINAC”».

**Qué pasaba.** El armador (`.claude/skills/oficios-sinac/scripts/armar_oficio.py`)
repartía el ancho de la hoja por igual entre las columnas de una tabla:
- con cinco columnas, «HUS0000572027» salía como «HUS000057202» y, abajo, «7»;
- con dos columnas, la primera, que es corta, ocupaba media hoja, y la del texto largo
  quedaba apretada.

**Qué se hizo.**
- **Cada columna mide lo que pide su contenido.** Primero recibe lo de su palabra más
  larga, para que un número de factura o un valor en pesos (con su signo) no se parta. Lo
  que sobra se reparte según cuánto texto le falta a cada una para caber en un renglón.
  Las columnas siempre suman el ancho de la hoja.
- **Cómo se mide sin tener la letra instalada:** por clase de letra (dígito, mayúscula,
  minúscula…), con las medidas de Bookman sacadas de TeX Gyre Bonum, que es la misma
  letra. Se le suma un 8 % de holgura, porque Word no mide exactamente igual.
- **El encabezado de la tabla se repite en cada hoja.**
- **Un renglón de hasta 10 líneas no se parte entre dos hojas.** Uno más largo sí puede
  partirse: entero dejaba un hueco grande al pie de la hoja. Eso se vio en el documento
  del mapa de defensa, y por eso se puso el tope.
- **Los títulos y los renglones enteros en negrita** («**Esta semana**») van pegados a
  lo que sigue: ya no se quedan solos al pie de una hoja.
- La guía de la skill (`SKILL.md`) lo dice.

**Cómo se comprobó.**
- 15 pruebas nuevas en `tests/test_tools/test_oficios_sinac.py`, y las 12 de antes siguen
  igual: el membrete queda idéntico y la plantilla no se toca.
- 16 daños hechos a propósito en el armador, uno por uno. Las pruebas los notan todos.
  Tres pasaban al principio: quitar la holgura, contar las líneas sin el margen de la
  celda y dejar que un encabezado larguísimo se partiera. Para esos se agregaron pruebas.
- **Dos documentos reales**, armados con el armador nuevo, pasados a PDF y mirados hoja
  por hoja:
  - el informe de pendientes del 04-12: 7 hojas, ningún número de factura partido;
  - el documento para validar el mapa de defensa (`tools/mapa_de_defensa_para_validar.py`):
    pasa de 59 a 53 hojas. Su título «8. Lo que hoy le dice el motor a la IA» ya no queda
    solo al pie de una hoja; era uno de los dos detalles anotados el 02-12 en la bitácora
    de la Fase 2.
- Los dos pasan el validador del esquema de Office (el formato oficial de Word).
- La batería completa dio VERDE sobre el commit 3e01b93c: 37.318 pruebas pasaron, 218
  se saltaron y ninguna falló, en 16 min 19 s. Lo que vino después son dos pruebas más
  en el mismo archivo (se corrió entero: 27 pasan) y esta nota.
- **Sin comprobar:** aquí no hay Word. Los PDF se sacaron con LibreOffice y una letra
  igual a Bookman en medidas, pero no idéntica.

**Lo que no se hizo, y por qué.** Un espacio que no se parte entre el «$» y la cifra, en
los párrafos. Si alguien copia un valor del Word a Excel, ese espacio puede hacer que
Excel no lo lea como número. En las tablas no hace falta: la columna ya da el ancho del
valor entero.

#### PENDIENTE

- **claude.ai sigue con el armador de antes** hasta que se vuelva a subir la skill.
  Cuando el PC tenga el cambio, Yesid corre (sesión normal, sin administrador)
  `cd C:\motor-glosas\repo` y `py tools\empaquetar_skills_claude.py`. Después, en
  claude.ai, reemplaza la skill «oficios-sinac» con el `oficios-sinac.zip` nuevo, que
  queda en `Documentos\SKILLS_CLAUDE`.
- Que Yesid abra en Word un oficio con una tabla y diga si se ve bien.

#### LO QUE SIGUE

- Si un documento trae una tabla que se ve mal en Word, se manda y se ajustan las medidas.

#### CHANGELOG

- `.claude/skills/oficios-sinac/scripts/armar_oficio.py`:
  - funciones nuevas `medida`, `anchos_de_columnas` y `lineas`;
  - constantes nuevas `ANCHO_UTIL`, `MARGEN_CELDA`, `TAM_TABLA` y `LINEAS_SIN_PARTIR`;
  - `_tabla`:
    - columnas con su ancho;
    - `tblLayout` fijo después de `tblBorders`, como pide el esquema;
    - `cantSplit` en los renglones cortos y `tblHeader` en el encabezado;
  - `_parrafo(con_lo_que_sigue=)` pone `keepNext`. Lo llevan:
    - `#` y `##`;
    - los renglones enteros en negrita;
    - el encabezado de la tabla;
  - `poner` pone `pageBreakBefore` después de `keepNext`.
- `.claude/skills/oficios-sinac/SKILL.md`: cómo quedan las tablas y los títulos.
- `tests/test_tools/test_oficios_sinac.py`: 15 pruebas.
