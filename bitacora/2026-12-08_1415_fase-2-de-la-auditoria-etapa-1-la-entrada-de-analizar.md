### La Fase 2 de la auditoría, etapa 1: la entrada de `analizar` en su propia función (08-12)

**08-12-2026.** Es del frente del Motor de Glosas: el plan de la auditoría de Yesid (P-311,
`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3f). El plan dice: «partir analizar sin
cambiar comportamiento… Se extrae por etapas, una por PR, sin tocar reglas… No se reescribe:
se muda». La rama sale de la de la Fase 5. *Lo entendió Claude:* la orden de Yesid del 07-12
en la noche («Sigue implementaciones hasta corregir todo lo solicitado…») incluye la Fase 2,
que antes había quedado esperando su orden.

**Lo que se hizo.**

- **Se midió `analizar` por dentro, con el árbol de Python:**
  - tiene 9.328 renglones, 184 sentencias de primer nivel, 15 salidas y 13 funciones adentro;
  - tiene tres bloques gigantes, y el mayor (`if argumento_fijo:`) mide 4.211 renglones, con
    11 de las 15 salidas;
  - se contó cuántas variables cruzan cada posible corte: pocas al principio y al final, y
    entre 60 y 94 en el medio.
- **La etapa 1, mudada tal cual.** Los primeros 82 renglones (la entrada y la fecha del
  servicio) quedaron en `GlosaService._leer_la_entrada`, con sus comentarios, en el mismo
  orden y en el mismo punto. `analizar` recibe de vuelta las mismas nueve variables, con los
  mismos nombres.
- **Una traba anotada para las siguientes etapas.** Unas 30 pruebas leen el texto de
  `analizar` y buscan una frase. Si esa frase se muda, la prueba falla aunque el motor haga lo
  mismo. Ninguna nombraba algo de la etapa 1; para las siguientes hay que mirarlas antes.
- **Otra traba, más peligrosa.** `analizar` lee unas 30 variables por su nombre con
  `locals()`. Si una etapa no devuelve una de ellas, la lectura de más abajo la encuentra
  vacía, sin error. En la etapa 1 no hay ninguna. En la etapa 2 hay dos, y esa etapa tiene
  que devolverlas.

**Cómo se probó.**

- El contrato de `analizar` (Fase 1) y los 347 casos del juego dorado: igual.
- Las 4.178 pruebas de los 112 archivos que llaman a `analizar`: pasan.
- Se dañó a propósito lo que devuelve la etapa de cinco maneras, y la red notó las cinco
  (5 de 5).
- Batería completa: **VERDE** en `2d0f605b4` (la punta, encima del #1448): 38.339 pruebas y
  los 347 casos del juego dorado. La cobertura de `glosa_service.py` subió de 87,70 % a
  87,73 %: los 24 renglones nuevos de la etapa (la función, sus datos y lo que `analizar`
  recibe de vuelta) los recorre la batería. Como subió, el piso subió de 87,30 % a 87,40 %
  (`python tools/piso_de_cobertura.py --subir`, como pide la Fase 1.3). Tardó 41 minutos.

#### PENDIENTE
- Las siguientes etapas: la 2 (la tarifa del contrato, la base SOAT y las fechas), el final
  de `analizar` (el armado del escrito) y el bloque gigante del medio, por partes. Una por PR.

#### LO QUE SIGUE
- La etapa 2 de la Fase 2.

#### CHANGELOG
- `app/services/glosa_service.py`: `_LaEntrada` (lo que sale de la etapa 1) y
  `GlosaService._leer_la_entrada` (los primeros 82 renglones de `analizar`, tal cual).
  `analizar` la llama en el mismo punto.
