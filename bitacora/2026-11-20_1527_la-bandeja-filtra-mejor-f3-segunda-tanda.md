### La bandeja filtra mejor: pestañas, entidad y buscador (F3, segunda tanda) (20-11)

Tercer «sigue» del 20-11. Después de la primera tanda de F3 (pasar de glosa con J y K,
PR #1230), se hizo lo que la revisión del 20-11 (PN-67) pedía para la lista de la
Bandeja y no chocaba con nada pendiente.

**Lo que se hizo.**
- **Cinco pestañas a la vista** (Abiertas, Vencidas, Vencen pronto, Listas para
  radicar y Sin calificar); las otras cuatro (No listas, Ratificadas, Cerradas y
  Todas) salen con «Más (4) ▾». La que está escogida se ve siempre: un enlace de
  Inicio a «Ratificadas» la muestra. Ninguna se quitó (PN-04).
- **La entidad trae la lista** de las que el motor conoce (las de las glosas, las
  de las actas y el catálogo). Se escoge de ahí o se sigue escribiendo una parte del
  nombre, como antes.
- **El buscador acepta el número de la glosa con numeral** (#8814, el que sale en la
  ficha) **y el NIT** de la entidad. El numeral no se salta la regla de quién ve qué:
  la glosa de otro gestor no le sale al gestor aunque escriba su número.

**Cómo se comprobó.**
- 14 pruebas en `tests/test_frontend/test_la_bandeja_filtra_mejor.py`: 8 en el
  navegador contra el motor de verdad, con glosas inventadas (los NIT también son
  inventados), y 6 sobre el código.
- 7 pruebas más en `tests/test_api/test_bandeja_de_glosas.py`, en el motor:
  - el numeral;
  - el NIT;
  - lo ajeno;
  - números raros que no revientan.
- Con el código de antes, las pruebas fallan.
- La batería completa: el resultado va en el PR.

#### PENDIENTE
- **De F3 falta:**
  - la selección múltiple para reasignar y calificar;
  - los botones repetidos de la ficha (copiar y PDF);
  - «Eliminar» con confirmación escribiendo la factura y «Deshacer».
- **F-10** espera P-238. Siguen P-236 (de ahí depende F1) y P-237.
- **En el PC:** que un gestor use las pestañas, la lista de entidades y el buscador
  con datos reales.

#### LO QUE SIGUE
- Lo que falta de F3, empezando por «Eliminar» con confirmación (evita borrar por un
  clic de más).
- F4, la entrada con el archivo guardado en el servidor, solo de coordinación.

#### CHANGELOG
- `app/services/bandeja_glosas.py` (`lista`): «#número» busca la glosa por su
  número, dentro de lo que el usuario ve; el texto busca también en `tercero_nit`.
- `static/v2/v2-bandeja.js`: `A_LA_VISTA` y «Más» en `pintarPestanas`;
  `llenarEntidades` y el `datalist` de la entidad; el texto del buscador.
- `static/v2/v2.css`: `.bj-pestana[hidden]` y `.bj-mas`.
- `tests/test_frontend/test_la_bandeja_filtra_mejor.py` (nuevo), siete pruebas más
  en `tests/test_api/test_bandeja_de_glosas.py` y NIT inventados en
  `tests/test_frontend/navegador/motor_de_la_bandeja.py`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (3.2), `docs/DECISIONES_DEL_AUDITOR.md`
  (PN-67) y `docs/REVISION_DE_EXPERIENCIA_20-11-2026.md` (cómo va).
