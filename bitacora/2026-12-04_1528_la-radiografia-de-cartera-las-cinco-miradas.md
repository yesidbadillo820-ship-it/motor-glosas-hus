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

**La primera corrida en el PC (04-12, 4:02 p. m.).** Yesid la corrió con la base de
verdad: 7.694 glosas. El Excel quedó en
`D:\USUARIO CARTERA\Documents\RADIOGRAFIA_DE_CARTERA_04122026_1602.xlsx`. El Resumen dijo:

| Mirada | Lo que salió |
|---|---|
| 1 · La EPS lee primero | 1.238 escritos por radicar; 27 con riesgo ALTO; $1.260.208.150 en riesgo (estimado). |
| 2 · Plata escondida | Extemporánea y aceptada: 0. Extemporánea sin alegar: 5, $48.784.713. Plazo del HUS vencido: 6.330, $18.235.067.937. Posible doble glosa: 5, $34.493.500. Por encima de la factura: 6, $560.580. Aceptada sin nota crédito: 6, $1.230.080. Nota distinta: 0. |
| 3 · Contratos | 63 entidades con glosas en disputa; 41 con algo por resolver; 3 contratos por vencer o por confirmar. |
| 4 · La mesa | $19.560.744.027 en disputa: $4.403.994.647 a defender, $312.989 ya aceptados, $24.470.303 para el médico y $15.131.966.088 por revisar. |
| 5 · Los tiempos | 91,7 % a tiempo; 1.957 glosas formuladas después de los 20 días; 0 respuestas sin decidir con el plazo vencido. |

**Lo que no cuadraba, y el diagnóstico.** Las 6.330 vencidas eran el 82 % de todo. Se le
pasó a Yesid un diagnóstico que solo lee la base y cuenta. Dio esto:

- **Las 6.330 tienen escrito, todas.** Por estado: RESPONDIDA 5.120, EXTEMPORANEA 860,
  REQUIERE_SOPORTES 192, RATIFICADA 140 y RADICADA 18. Llegaron de julio (84) a
  diciembre (1); la mayoría, de agosto a noviembre.
- Les falta la fecha en que la respuesta se radicó ante la entidad. El reloj de los plazos
  da el plazo por cumplido solo con esa fecha (PU-30.2). Casi todas salieron por fuera del
  motor (portales, correo, DGH), o antes de que existiera «Marcar radicada».
- **Los 1.238 por radicar:** EXTEMPORANEA 866, REQUIERE_SOPORTES 204 y RADICADA 168. De
  noviembre, 1.028.
- **Las 1.957 glosadas tarde** cuadran con la regla del motor: 1.885 son extemporáneas
  también por los días de Cartera, 65 tienen días y la regla no las da por extemporáneas,
  y 7 no tienen días.
- **Un error de Claude, ya corregido ante Yesid:** había dicho que «la regla encontró
  solo 5». La regla da 1.885; los 5 son los escritos que no alegan la extemporaneidad.

**El ajuste (04-12, lo propuso Claude).** Para que el Excel diga eso y no asuste de más:

- **Hoja 2:** las vencidas van en tres, cada una con qué hacer:
  - «sin escrito»: responder ya y avisarle a jurídica;
  - «el escrito espera soportes»: conseguirlos y radicar;
  - «escrito hecho, sin fecha de radicación»: si ya se radicó por fuera, anotarla con su
    fecha («Marcar radicada», o «Radicar respuestas por entidad» para varias con el mismo
    GI); si no, radicarla ya.
- **Hoja 1:** la columna «Estado en el motor».
- **Hoja 5:**
  - «plazo vencido sin fecha de radicación» en lugar de «vencidas sin responder»;
  - «de esas, sin escrito»;
  - al lado de «glosó después de los 20 días», cuántas son extemporáneas también por los
    días de Cartera.
- **Resumen:** de cuántas respuestas sale el 91,7 %. Solo cuentan las que tienen la fecha
  de radicación.

**El ajuste se fusionó el 04-12 en el PR #1430.** Yesid volvió a correr la Radiografía a
las 4:37 p. m. (7.705 glosas), pero el #1430 se fusionó a las 4:38. Esa corrida es del
código de antes: todavía dice «Se venció el plazo del HUS para responder».

**El diagnóstico de la mesa (04-12, 4:40 p. m.).** Yesid corrió el diagnóstico que solo
lee la base. Así reparte la mesa lo que está en disputa:

| Sugerencia | Glosas | Plata |
|---|---|---|
| Revisar antes de decidir | 5.314 | $15.131.966.088 |
| No aceptar | 2.318 | $4.418.281.270 |
| La decide el médico | 35 | $24.470.303 |
| Aceptar | 3 | $127.639 |
| Aceptar en parte | 2 | $989.000 |

Ninguna de las 5.314 «por revisar» tiene la fecha del escrito, y ninguna tiene código de
respuesta. La sospecha quedó confirmada. Por estado:

- RESPONDIDA: 4.776 glosas ($12.442 millones), de ellas 2.313 sin código de glosa
  ($12.085 millones);
- RATIFICADA: 177, sin código de glosa ($1.054 millones);
- REQUIERE_SOPORTES: 193 ($1.285 millones);
- RADICADA, el estado con que nace la glosa: 168, sin código de glosa ($350 millones).

**Dos causas, y las dos se arreglaron con reglas que el motor ya tenía (lo propuso
Claude):**

1. **La mesa reconocía el escrito solo por su fecha.** La regla de Yesid (PN-54) dice
   «contestada por escrito». La fecha era solo la manera de saberlo, y muchas glosas no
   la tienen: las que el motor contestó solo antes del 11-11-2026 (P-194) y las de los
   caminos que no la anotan. Ahora manda el texto, con el criterio del motor para todo
   lo que se radica (`detector_requiere_soportes.sin_dictamen_real`). El letrero de
   «pendiente de análisis» o «requiere soportes» no cuenta como escrito. Si falta la
   fecha, la razón lo dice. Esto vale también en la pantalla de la mesa.
2. **2.830 de las «por revisar» no tienen código propio.** Lo más probable es que
   sean glosas del libro, con la respuesta en sus conceptos (PN-82); no está comprobado
   una por una. El control de calidad ya lee así la glosa del libro, con
   `respuesta_del_concepto.para_auditar`. Se sacó de ahí una versión que lee muchas
   glosas con dos consultas por tanda (`vistas_para_radicar`), y la Radiografía la usa.
   Si alguna no tiene conceptos contestados, se queda como está.

**Y un error de la Radiografía, que salió al buscar la causa.** Contaba como escrito
cualquier cosa en el campo, también el letrero. En la hoja 1 había 204 glosas en
«requiere soportes» y 168 recién importadas como «escritos por radicar». Ahora usa el
mismo criterio del motor. Por eso las vencidas quedan en este orden: espera soportes,
sin escrito (vacío o letrero) y escrito hecho sin fecha de radicación.

**Fusionado el 07-12 en el PR #1432.** La batería había quedado en VERDE: 37.730
pruebas, en 13 minutos y 9 segundos. Las revisiones de GitHub no arrancaron por el cobro
de la cuenta; se dejó dicho en un solo comentario del PR.

#### PENDIENTE

- Correr la Radiografía en el PC con el #1432: primero `autodeploy_motor_local.cmd YA`,
  sin bots corriendo. Si el resumen todavía dice «Se venció el plazo del HUS para
  responder», corrió el código viejo. Lo que se espera, con el diagnóstico:
  - en la hoja 4, «por revisar» baja a cerca de $1.635 millones, lo de REQUIERE_SOPORTES y
    RADICADA;
  - si el escrito de las glosas del libro está en sus conceptos, pasan a «no aceptar» o a
    lo que diga su código de respuesta;
  - en la hoja 1 salen los letreros.

  Si cuadra, se marca la casilla en `PROYECTO.md`.
- **Las cerca de 6.138 sin fecha de radicación (la mayor parte de los $18.235 millones).**
  Yesid decide si se anotan radicadas y con qué fecha. Es lo único que vuelve reales el
  reloj y los tiempos. Una fecha inventada sería peor que ninguna (mandamiento 9).
- La pantalla de la mesa, renglón por renglón: el renglón de un concepto de la glosa del
  libro sale por el tipo de glosa. Desde el 17-11-2026 la mesa usa el trámite solo si el
  código es el de la glosa misma. Con PN-82 (23-11) cada concepto tiene su propia
  respuesta, y la mesa podría usarla. No se tocó: es otro frente (lo propuso Claude; no
  está pedido).
- Revisar con Yesid las 5 posibles dobles glosas y las 6 glosadas por encima de la factura:
  si son casos reales o falsas alarmas. Si marcan de más, se ajusta esa regla; no se
  agrega otra.
- El riesgo de ratificación es el indicador del motor, con pesos fijos. Con la base de
  verdad se puede medir si acierta, cruzándolo con lo que decidió la entidad (lo propuso
  Claude; no está pedido).

#### LO QUE SIGUE

- Las extemporáneas que el escrito no alega ($48.784.713 en la primera corrida): es la
  plata más clara. Se vuelven a contar con este arreglo: si alguna era un letrero, sale.
- Los escritos con riesgo ALTO de la hoja 1, antes de radicarlos (Nivel = ALTO).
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
- **El ajuste de la primera corrida (04-12):**
  - `app/services/radiografia_cartera.py`:
    - `VENCIDA` se parte en tres: `VENCIDA`, `VENCIDA_SIN_SOPORTES` y `VENCIDA_SIN_RADICAR`
      (`_vencida()`);
    - `EscritoPorRadicar.estado`;
    - `Tiempos.hus_vencidas_sin_escrito` y `Tiempos.eps_formulo_tarde_regla`;
    - en el Resumen, la base del % a tiempo.
  - `tools/radiografia_de_cartera.py`: el Léame.
  - Pruebas: 5 nuevas y 3 ampliadas en `tests/test_services/test_radiografia_cartera.py`.
    Con el código de antes fallan 8.
  - La guía de uso, 4.12.
- **El escrito de verdad y la glosa del libro (04-12):**
  - `app/services/sugerencia_mesa.py`: `datos_de_la_glosa()` dice `con_escrito`
    (`_hay_escrito`, con `sin_dictamen_real`), y la regla PN-54 lo usa. La fecha va en la
    razón, si la hay.
  - `app/services/respuesta_del_concepto.py`: de `para_auditar` salen
    `VistaParaRadicar`, `vista_para_radicar()` y `vistas_para_radicar()`. Esta última lee
    por tandas de 500, con dos consultas por tanda.
  - `app/services/radiografia_cartera.py`: `tiene_escrito()`. La usan `aligerar`,
    `esta_por_radicar`, «extemporánea sin alegar», las vencidas y los tiempos. Las
    vencidas van en el orden soportes, sin escrito, sin radicar.
  - `tools/radiografia_de_cartera.py`: lee las glosas con `vistas_para_radicar`; el
    Léame lo explica.
  - Pruebas:
    - `tests/test_services/test_vistas_para_radicar.py` (5, nuevo);
    - `test_la_mesa_sabe_lo_que_contesto_el_motor.py`: 8 nuevas;
    - `test_radiografia_cartera.py`: 2 nuevas y 3 ampliadas;
    - `test_radiografia_de_cartera.py`: 2 nuevas, con una glosa del libro y un letrero.

    Con el código de antes fallan 8 de la mesa y 6 de la Radiografía.
  - Documentación:
    - la guía de uso: la mesa y la 4.12;
    - `docs/DECISIONES_DEL_AUDITOR.md`: una nota en PN-54, marcada «lo propuso Claude».
