### La mesa de conciliación sugiere aceptar o no, y se explica sola (06-10)

**Qué pidió Yesid:** «quiero que en la página del motor sea más intuitiva,
más detallada, porque me salen botones como "todo A" o "todo L"; que ya que
el motor tiene contratos y soportes, le sugiera al gestor si debe aceptar o
no debe aceptar; que sea también una ayuda, ya que este apartado es súper
importante, como el de Glosas ADRES o Preauditoría».

**Lo que se hizo en la pantalla de la mesa:**
- Una guía **«Cómo se trabaja la mesa»** encima de la tabla (se puede
  plegar). Dice qué es cada casilla: Acepta IPS = lo que el hospital
  reconoce (va a nota crédito); Levanta EPS = lo que la EPS retira (se
  paga); Ratifica = lo que la EPS sostiene; Pendiente = lo que falta
  repartir. También dice cómo se escribe la plata (25.100) y qué bajar al
  final.
- Los botones «todo A / todo L / todo R» ahora dicen **«Acepta todo»,
  «Levanta todo» y «Ratifica todo»**. Al pasar el mouse dicen cuánto ponen.
- Los títulos de las columnas explican lo mismo al pasar el mouse.
- Columna nueva **«Sugerencia del motor»** en cada renglón, con color:
  «No aceptar» (verde), «Aceptar» / «Aceptar $X» (ámbar), «Decide el
  médico» (morado) y «Revisar» (gris). Al pulsarla se abre el panel
  «Gestionar», que ahora empieza por **«Lo que sugiere el motor»**, con
  todas las razones.

**Cómo decide la sugerencia** (reglas fijas, a la vista en
`app/services/sugerencia_mesa.py`):
1. **Primero, lo que el hospital ya respondió en el trámite de esa glosa**,
   si la glosa está en el motor:
   - extemporánea (RE9502) → no aceptar, citando el art. 57 de la Ley 1438;
   - no aceptada (RE9901, RE9602) → no aceptar;
   - aceptada (RE9702, o con nota crédito) → aceptar;
   - parcial (RE9801) → aceptar solo lo que ya se aceptó, con el valor.
2. **Si no hay trámite, según el tipo de glosa:**
   - pertinencia (CL) → decide el médico;
   - cobertura (CO) → no aceptar, que es lo que el motor responde por
     defecto: el servicio está en el Plan de Beneficios salvo exclusión
     expresa. Los topes SOAT (CO46) → pedir el certificado de agotamiento;
   - soportes (SO) → no aceptar si la factura tiene soportes en el
     archivo, revisar si no;
   - tarifas y lo demás → revisar (comparar con la tarifa pactada).
3. **Siempre, como razones:** cuántos soportes tiene la factura (y de qué
   tipo) y cómo terminó ese mismo código en las mesas ya cerradas con la
   misma EPS.

**La sugerencia no decide** (mandamiento 9): no llena ningún valor. Lo que
se acepta, levanta o ratifica lo escribe el gestor. Cada razón dice de
dónde salió: el código de respuesta, la glosa GL-…, el conteo de soportes.

**Arreglo que salió en el camino:** el enlace de cada renglón con la glosa
del motor buscaba la factura «por parecido», y la 51588 podía quedar
enlazada con la HUS0000515888. Ahora tiene que ser exactamente la misma
factura. Importa porque la sugerencia lee lo que se respondió en ESE
trámite.

**Con los archivos reales del 05-10:**
- Hoja de S.O.S.: los 9 renglones salen «No aceptar» (son de cobertura).
  Coincide con lo que pasó en la mesa: la EPS levantó todo.
- ACTA_SINAC_NUEVA (1), 146 renglones: los 3 de pertinencia salen «Decide
  el médico», los 4 CO4601 salen «Revisar» (certificado de agotamiento) y
  los de soportes, tarifas y facturación salen «Revisar».
- Ojo: en esta prueba no había archivo de soportes, por eso las glosas de
  soportes salieron «Revisar». En el PC, las que tengan soportes saldrán
  «No aceptar».
- Se tomó una foto de la pantalla con una mesa de ejemplo: la guía, la
  columna de sugerencia y el panel se ven bien.

**Pruebas:** 28 en `tests/test_services/test_sugerencia_mesa.py` (cada regla
y su orden; que las razones digan su fuente; que nunca diga «no tiene
soportes» mientras el índice se arma). 10 más en
`tests/test_api/test_mesa_conciliacion.py`: la ruta, el panel, el enlace
exacto de la factura, el historial de mesas anteriores y la pantalla.

#### PENDIENTE

- **Las glosas de tarifa todavía salen «Revisar».** El motor sí sabe
  comparar contra la tarifa pactada (`tarifa_lookup_service`), pero
  necesita el CUPS del servicio, y el renglón de la mesa no lo trae. Se
  puede sacar de la glosa del motor (`ConceptoGlosaRecord.cups_codigo`)
  cuando está enlazada. Es el siguiente paso, si Yesid lo aprueba.
- **La extemporaneidad solo se sugiere si el hospital ya la respondió en el
  trámite.** La hoja de trabajo de S.O.S. trae FECHA RADICACION y FECHA DE
  OBJECCION, que bastarían para calcular los 20 días hábiles. Pero la mesa
  hoy no guarda esas fechas, y guardarlas pide cambiar la base de datos.
  Decidir si se hace.
- **En cobertura, el motor no comprueba la lista de exclusiones:** sugiere
  la posición por defecto y pide verificarla. No hay en el motor una
  función que diga si un servicio está excluido.

#### LO QUE SIGUE

- Fusionar el PR de este arreglo cuando entre el #874. No toca la base de
  datos.
- Probar la mesa de S.O.S. con la sugerencia y decir si las razones se
  entienden, o qué falta.

#### CHANGELOG

## Sesión 06-oct-2026 — La mesa sugiere aceptar o no, y se explica sola

- **`app/services/sugerencia_mesa.py`** (nuevo):
  - `sugerir(cod, glosa_inicial, glosa, soportes, historial) -> Sugerencia`
    aplica tres reglas en orden: el trámite del motor (por
    `codigo_respuesta`, `estado`, `valor_aceptado` y
    `numero_nota_credito`), luego el tipo de glosa y siempre las razones
    de soportes y del historial de mesas cerradas con la misma EPS (por NIT
    o por razón social).
  - `sugerencias_de_la_mesa()` hace tres consultas para toda la mesa, no
    tres por renglón.
  - `sugerencia_de_la_linea()` sirve para el panel.
  - Se descarta el enlace si la clave de la factura no coincide.
- **`app/services/mesa_conciliacion.py`**:
  - `glosa_del_motor()` exige la misma `clave_factura`; el `LIKE` con
    `%51588%` traía la HUS0000515888.
  - `detalle_linea()` incluye `sugerencia`.
- **`app/api/routers/conciliacion.py`** — `GET /mesa/{id}/sugerencias`, con
  `response_model=dict[int, SugerenciaOut]`.
- **`static/index.html`** — guía `.mesa-guia`; columna «Sugerencia del
  motor» (`mesaInsigniaSugerencia`, `mesaTraerSugerencias`, repinta la
  celda 8); `mesaPintarSugerencia` en el panel; botones «Acepta todo» /
  «Levanta todo» / «Ratifica todo»; títulos en los encabezados; `colspan`
  16.
- **Pruebas** — `tests/test_services/test_sugerencia_mesa.py` (28) y
  `TestLaSugerenciaDelMotor` y `TestLaPantallaDeLaMesaSeExplicaSola` en
  `tests/test_api/test_mesa_conciliacion.py`.
