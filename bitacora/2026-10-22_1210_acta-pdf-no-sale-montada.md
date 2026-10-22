### Mesa de conciliación: el PDF del acta ya no sale «montado» (22-10)

**Qué pidió Yesid:** mandó el PDF del acta Nº 899 de una clínica (68 glosas)
con dos pantallazos y pidió «arreglar en el motor que cuando descargue un pdf
no me salgan montados».
- En las hojas 1 y 2 el encabezado azul salía **otra vez a mitad de hoja**.
- La glosa siguiente quedaba **partida**: una mitad al pie de la hoja y la
  otra, sin número, arriba de la hoja siguiente.

**La causa:** es la misma del oficio de devolución del 21-10. La tabla del
acta (`app/services/acta_conciliacion_pdf.py`) usaba la de reportlab con
`splitInRow=1`.
- La librería parte primero entre filas.
- El pedazo que sobra lo vuelve a intentar en lo que queda de la misma hoja,
  con el encabezado repetido.
- Como la glosa siguiente no cabe, la parte por dentro ahí mismo.

Lo mismo pasaba en la **evidencia del ADRES** (`evidencia_adres_pdf.py`).
Pasó en los 12 casos de prueba, aunque nadie lo había reportado.

**Lo que se hizo:**
- La tabla del oficio pasó a un módulo común,
  `app/services/tabla_pdf_entre_hojas.py`, y la usan los tres PDF (oficio,
  acta y evidencia del ADRES).
- Una fila que cabe en una hoja **no se parte**: si no cabe en lo que queda,
  pasa entera a la siguiente. El encabezado sale solo arriba de cada hoja.
- Solo se parte una glosa más alta que una hoja entera. Esa fila se alinea
  arriba.
  - El acta centra el texto en vertical, y al partir una fila centrada la
    librería rellenaba la continuación de blanco: quedaba un pedazo de 805
    puntos con 4 de texto, que ya no se podía partir, y el PDF se caía.
  - Con la tabla vieja la misma glosa gigante salía en 10 hojas con texto
    repetido; ahora sale en 5.
- **Red de seguridad:** si en una hoja nueva una fila igual no se deja partir
  con el mínimo de renglones, se parte como lo hace la librería, para que el
  acta salga siempre.
- La decisión quedó en `docs/DECISIONES_DEL_AUDITOR.md` como **MC-23**, con
  sus palabras. Del MC-18 al MC-22 ya los habían tomado otras sesiones. *(Al
  principio se anotó como MC-19; se renumeró el 29-10 al pasar el cambio
  encima de la rama principal.)*

**Comprobado:**
- Un acta inventada con la forma de la 899 (68 glosas):
  - con la tabla vieja salía montada en las hojas 1, 2, 3 y 13;
  - ahora ninguna hoja repite el encabezado ni parte una glosa;
  - el total sale una vez, en la última hoja;
  - se miraron en imágenes las hojas 1, 2 y 14.
- La glosa más alta que una hoja sale completa en 5 hojas.
- Hay 5 pruebas nuevas en `tests/test_services/test_acta_no_sale_montada.py`,
  y las cinco fallan con el código anterior.
- Las pruebas del oficio, del acta y de la evidencia del ADRES pasan.

#### PENDIENTE

- Que Yesid descargue de nuevo el PDF del acta 899, ya con el motor
  actualizado, y confirme que no sale montado. Es la prueba con el caso real.

#### LO QUE SIGUE

- Después de fusionar el PR, actualizar el motor con
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal,
  sin «Ejecutar como administrador», sin bots corriendo).

#### CHANGELOG

- `app/services/tabla_pdf_entre_hojas.py` (nuevo):
  - `tabla_entre_hojas(filas, alto_hoja, ...)`, `clase_tabla_entre_hojas`,
    `alto_de_la_hoja` y `MINIMO_AL_PARTIR`, salidos del oficio;
  - alinea arriba la fila que se parte;
  - red de seguridad con `splitInRow=1` en una hoja nueva.
- `app/services/oficio_devolucion_pdf.py`: usa el módulo común (sin cambio de
  comportamiento).
- `app/services/acta_conciliacion_pdf.py` y `app/services/evidencia_adres_pdf.py`:
  la tabla grande usa `tabla_entre_hojas`.
- Pruebas: `tests/test_services/test_acta_no_sale_montada.py` (nuevo), y
  `test_oficio_sale_completo.py` importa del módulo común.
