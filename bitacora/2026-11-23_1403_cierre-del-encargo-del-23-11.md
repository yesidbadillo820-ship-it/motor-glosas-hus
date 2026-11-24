### Cierre del encargo del 23-11: qué quedó, dónde y qué falta decidir (Claude Code)

Este es el cierre (bloque 5) del «Encargo para Claude Code · Motor de Glosas ·
23-11-2026». Cada bloque tiene su propia nota en `bitacora/`; aquí va el
resumen, para que el próximo chat sepa por dónde seguir.

**Lo que quedó hecho, bloque por bloque:**

| Bloque | Qué | PR | Estado |
|---|---|---|---|
| Paso 1 | La bandeja «Para aprobar» en la página nueva | #1239 | Fusionado |
| T3.2 | «Eliminar» pide la factura y se puede deshacer | #1242 | Fusionado |
| 0 | La bandeja y su enlace | #1243 | Fusionado |
| Aparte | Todos los GI con el formato del GI-33-5738-2026 (G-53) | #1244 | Fusionado |
| 1 | Sistema visual y nieve del menú | #1245 | Fusionado |
| 2 | La bandeja que se navega sola | #1246 | Fusionado |
| 3 | La ficha sin trampas | #1247 | Fusionado |
| 4 | Medir la bandeja, índice del orden y caché del resumen | (este PR) | En borrador |

Cada uno tuvo su batería en VERDE antes de abrir el PR. Los números están en cada
PR y en la nota de su bloque.

**Lo que no se hizo, y por qué:**
- **T1.2**, toda la página a 15 px: choca con PN-71. La letra crece pantalla
  por pantalla.
- **T1.5**, un azul y cuatro tamaños: se cruza con PN-71 y queda para otro día.
- **T3.1**, «Marcar radicada» apagado sin escrito: choca con PN-69. Yesid escogió
  «Pedir el motivo».
- **T3.5**, los botones repetidos de la ficha: espera su decisión (P-244).
- **T4.4**, paginación por llave: los números no la piden.

**Lo que se adaptó del encargo** (las anclas no coincidían, o pedía dos cosas
que no se podían a la vez):
- **T0.1:** `V2.fijarEntidad` no existía y se creó.
- **T1.1:** la nieve gruesa sigue de 10 px por la prueba del menú (P-245).
- **T4.2:** el índice lleva las tres partes del orden. El del encargo no lo
  usaba la base.
- **T4.3:** la llave de la caché lleva el usuario, y se borra sola con cualquier
  cambio a una glosa.

**Lo que necesito de Yesid** (las decisiones de la sección 13 del encargo y la
de hoy). Están en `docs/DECISIONES_DEL_AUDITOR.md`, sección 7:
- **P-243**: ¿el botón que abre Analizar se llama «Responder» a secas?
- **P-244**: los botones repetidos de la ficha: ¿(a) solo arriba, o (b) como
  están?
- **P-245**: la nieve gruesa del menú: ¿10 px como está, o 6 px?
- **P-246**: ¿permiso para medir la bandeja con una COPIA de la base real?

La autorización de entrega (commit, push y PR en borrador) la dio el 23-11.

#### PENDIENTE
- Las cuatro decisiones de arriba.
- Mirar en el PC lo que se probó en la nube: la bandeja con las glosas reales, el
  menú con su pantalla y su zoom, y un GI de verdad (punto 12).

#### LO QUE SIGUE
- Lo que Yesid decida de P-243 a P-246, cada cosa en su propia rama.
- Los pasos 2 y 3 del agente de glosas (PN-80), que quedaron después del
  encargo.
