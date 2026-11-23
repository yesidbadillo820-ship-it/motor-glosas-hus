### Bloque 3 del encargo: la ficha sin trampas (23-11)

Es el bloque 3 del «Encargo para Claude Code · Motor de Glosas · 23-11-2026».
Pide que la ficha no deje constancia de algo que no existe ni borre una glosa
por un clic errado. Va en la rama `opencode/bandeja-ficha-sin-trampas`, que sale
de `motor-glosas` a425ea5b, con el bloque 0 ya fusionado.

El encargo ponía este bloque en la rama del bloque 2 (`opencode/bandeja-navegable`).
Va en una propia porque Yesid pidió «una rama y un PR en borrador por tema».

**Cómo quedó cada tarea:**
- **T3.1** («Marcar radicada» apagado sin escrito) **no se hizo**: choca con
  PN-69. El 20-11 Yesid escogió «Pedir el motivo». El botón sigue para todo el
  que edita y, si la glosa no tiene respuesta en el motor, pide el motivo.
- **T3.2** («Eliminar» con el número de la factura y «Deshacer») ya salió en su
  propio PR, el #1242, que está fusionado.
- **T3.3, hecha.** El menú «Más acciones» deja un solo oyente de «clic afuera» en
  la página. Antes cada ficha dejaba el suyo: al pasar 40 glosas con J y K quedaban
  40 vivos hasta el siguiente clic. No se ve, pero se nota en las jornadas
  largas.
- **T3.4, hecha.** «Reasignar» y «Eliminar» van debajo de una raya con el rótulo
  «Zona delicada». Siguen en el mismo sitio y hacen lo mismo. El gestor no las
  tiene, así que no ve el rótulo.
- **T3.5** (los duplicados de «PDF radicable» y «Copiar el escrito»)
  **no se tocó**: falta la decisión de Yesid.

**Qué se probó** (en la nube, con Chromium y datos inventados):
- `test_la_ficha_sin_trampas.py`: 9 pruebas, todas pasan.
  - En el navegador se cuentan los oyentes de clic de la página, lo mismo que
    muestra DevTools, antes y después de recorrer 10 fichas con J.
  - Con la bandeja de antes de este bloque pasaban de 4 a 14, uno más por
    ficha. Ahora se quedan en 4.
  - Con la bandeja de antes fallan 4 pruebas: las de T3.3 y T3.4.
- El menú de coordinación termina en «Zona delicada», «Reasignar»,
  «Eliminar», y el del gestor no trae el rótulo.
- El menú se sigue cerrando con un clic afuera.
- Todas las de la bandeja y su API: 320 pruebas, todas pasan.

#### PENDIENTE
- Duplicados de PDF y copiar: falta la decisión del auditor (T3.5). Las
  opciones son dos:
  - (a) dejar solo los de la barra y, en la sección del escrito, una nota
    «PDF y copiar, arriba»;
  - (b) dejarlos como están.
- La figura 6 de la guía (`docs/guia/img/06-bandeja-mas.png`) todavía muestra
  el menú sin el rótulo.

#### LO QUE SIGUE
- Que Yesid revise el PR y lo fusione si le sirve. Después, el bloque 4 (medir
  la bandeja con datos inventados).

#### CHANGELOG
- `static/v2/v2-bandeja.js`:
  - `var cerrarFuera` a nivel del módulo; `activarAcciones()` quita el
    oyente anterior antes de poner el nuevo (T3.3);
  - `delicada: true` en reasignar y eliminar, y el separador
    `.fx-menu-zona` (`role="separator"`) antes de la primera (T3.4).
- `static/v2/v2.css`: `.fx-menu-zona`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: el rótulo, debajo de la tabla del menú
  «⋮».
- `tests/test_frontend/test_la_ficha_sin_trampas.py` (nueva):
  - por el texto, T3.1, T3.3, T3.4 y T3.5;
  - en el navegador, contra el motor de prueba de la bandeja: los oyentes
    de clic por CDP, y el menú de coordinación y el del gestor.
