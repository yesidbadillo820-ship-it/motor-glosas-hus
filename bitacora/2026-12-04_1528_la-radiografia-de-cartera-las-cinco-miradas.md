### La Radiografía de cartera, las cinco miradas (04-12)

**04-12-2026.** Yesid preguntó: «que es lo mas pro que puedes realizar y que poca gente te
pide?». Claude le propuso cinco trabajos (lo propuso Claude):

1. hacer de auditor de la EPS antes de radicar;
2. buscar plata escondida en la cartera;
3. volver tabla los contratos;
4. preparar la mesa de conciliación;
5. medir los tiempos del proceso.

Yesid contestó: «arranca de una vez con todas estas 5 y para mañana ya entregame todo
listo no pares ni un segundo yo te apruebo hacer lo que necesites».

**Lo primero fue mirar qué existía.** Casi todo estaba ya en el motor, en pedazos:

- el riesgo de que la entidad ratifique;
- la sugerencia de la mesa y su historial;
- el extractor de cláusulas, la malla y las tablas de contratos y tarifas;
- el reloj de los cinco plazos;
- la forma de contar de los informes.

No se hizo nada repetido: la Radiografía junta esas piezas.

**Lo que se hizo: la Radiografía de cartera.** Un robot que mira todas las glosas del motor
a la vez y deja un Excel en Documentos, con la fecha y la hora en el nombre. Una hoja por
mirada:

1. **La EPS lee primero.** Los escritos hechos que todavía no han salido, con el riesgo de
   ratificación (0 a 100) y por dónde los tumbaría la entidad. Si el veredicto es NO LISTO,
   el riesgo sube a ALTO, como en «Analizar glosa».
2. **Plata escondida.** Siete hallazgos:
   - extemporánea y aceptada;
   - extemporánea y el escrito no lo alega;
   - plazo del HUS vencido;
   - posible doble glosa;
   - glosado por encima de la factura;
   - aceptada sin nota crédito;
   - nota crédito distinta a lo aceptado.

   Cada hallazgo dice qué se ve, qué hacer y de qué regla sale.
3. **Contratos.** Por entidad: qué dice la malla, qué tiene cargado el motor (el PDF, las
   cláusulas, las tarifas pactadas, los documentos confirmados del share) y qué falta. A
   las aseguradoras y las ARL no se les pide contrato: el motor las trata como pagadores
   sin contrato pactado. La hoja 3b trae los contratos que se acaban en 60 días y los que
   vencieron después de la fecha de la malla.
4. **La mesa, por entidad.** La sugerencia de la mesa para cada glosa en disputa: defender,
   ya aceptada, la decide el médico o revisar. Cada peso va a un solo montón, así que los
   montones suman lo que está en disputa. Trae lo que pasó en las mesas cerradas con esa
   entidad. La hoja 4b va glosa por glosa.
5. **Los tiempos.** Del reloj de los plazos, por entidad y por gestor (hoja 5b):
   - el HUS: a tiempo, tarde y vencidas;
   - la entidad: si glosó después de los 20 días y si decidió dentro de los 10.

**No se inventó ninguna regla.** Cada mirada usa una que el motor ya tenía:

- el riesgo, de `riesgo_ratificacion.py`;
- la extemporaneidad con la que el motor contesta (más de 20 días hábiles; nunca a
  aseguradoras ni ARL);
- la sugerencia de la mesa (`sugerencia_mesa.sugerir`);
- el reloj de `motor_vencimientos`;
- la malla de contratación;
- las mismas glosas que cuentan los informes, sin anuladas ni copias ocultas;
- el nombre de la entidad como lo muestra la Bandeja (P-299).

**Lo que no hace:**

- No escribe en la base: la abre en solo lectura, y una prueba compara su huella antes y
  después.
- No lleva nombres de pacientes. Sí lleva números de factura y nombres de gestores: es
  para el área.
- No decide nada (mandamiento 9). Las cifras estimadas («plata en riesgo», «recuperación
  posible») lo dicen en su columna.
- No busca en el archivo de soportes, como sí lo hace la mesa.
- No mide el plazo de radicar la factura: el motor no guarda la fecha de expedición.

**Cómo se corre.** Desde la página: Centro de robots, ficha «Radiografía de cartera»
(grupo «Informes»). O en el PC, en PowerShell, en sesión normal y sin administrador:

```
cd C:\motor-glosas\repo
.\tools\RADIOGRAFIA_DE_CARTERA.cmd
```

Con `--desde 2026-01-01`, solo las glosas que llegaron desde esa fecha.

**Probado solo con datos de ensayo** (mandamiento 12):

- 38 pruebas de las reglas, con los casos borde: sin glosas, glosa en cero, fechas al
  revés y datos rotos;
- 15 pruebas del robot con una base SQLite armada con las tablas del motor.

Todavía no se ha corrido con la base de verdad del PC.

**Lo que corrigió la batería.** La primera corrida salió en ROJO por dos guardias del
repositorio, no por las reglas:

- la hoja 1 tomaba los días del reloj de los plazos, y la guardia del «número congelado»
  pide que lo que lee una persona salga de `vencimiento_dinamico`. Ahora la fecha y los
  días que quedan son los mismos de la Bandeja y de Vencimientos;
- el robot tenía un `except` sin su razón escrita. Ya la dice.

Antes de eso, el ejemplo con datos inventados mostró dos cosas, y se arreglaron con su
prueba:

- una glosa aceptada en parte, con nota crédito, se contaba entera como aceptada;
- las aseguradoras salían con «algo por resolver» en el contrato.

Con eso, la batería quedó en VERDE: 37.531 pruebas, en 12 minutos y 54 segundos.

**Fusionado el 04-12 en el PR #1428.** Las revisiones de GitHub no arrancaron por el cobro
de la cuenta; se dejó dicho en un solo comentario del PR. Para tenerla en el PC: 
`tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots corriendo) y después 
`.\tools\RADIOGRAFIA_DE_CARTERA.cmd`.

#### PENDIENTE

- Correr la Radiografía en el PC con la base de verdad y mirar el Resumen. Con eso se marca
  la casilla en `PROYECTO.md`.
- Con el primer Excel de verdad, revisar si «posible doble glosa» y «glosado por encima de
  la factura» marcan casos reales o falsas alarmas. Si marcan de más, se ajusta esa regla;
  no se agrega otra.
- El riesgo de ratificación es el indicador del motor, con pesos fijos. Con la base de
  verdad se puede medir si acierta, cruzándolo con lo que decidió la entidad (lo propuso
  Claude; no está pedido).

#### LO QUE SIGUE

- Con el Excel de verdad, Yesid escoge por cuál hallazgo empezar: primero los de más plata.
- Antes de cada mesa con una entidad: sus hojas 4 y 4b.

#### CHANGELOG

- `app/services/radiografia_cartera.py` (nuevo): las cinco miradas, sin base ni Excel.
- `app/services/sugerencia_mesa.py`:
  - `datos_de_la_glosa()`, lo que antes armaba `_glosas_del_tramite` por dentro;
  - `historial_de_la_entidad()`.

  La mesa no cambia.
- `tools/radiografia_de_cartera.py` y `tools/RADIOGRAFIA_DE_CARTERA.cmd` (nuevos): la base
  en solo lectura (`linea_base_glosas.abrir_en_lectura`) y el Excel.
- `app/services/bots_hus.py`: la ficha `radiografia-cartera`.
- Pruebas:
  - `tests/test_services/test_radiografia_cartera.py` (38);
  - `tests/test_tools/test_radiografia_de_cartera.py` (15);
  - `tests/test_api/test_bots_corren_de_verdad.py`: ahora son 42 bots de cola.
- Documentación: la guía de uso (4.12 y la tabla de novedades) y `PROYECTO.md` (la casilla,
  sin marcar).
