### G-73 grupo E lote 3: el código SOAT que usó la entidad y lo aceptado de cada concepto (09-12)

Tercer lote del grupo E del informe. Yesid escribió el 09-12-2026: «E: de acuerdo con la
propuesta de cada una». Este lote hace los dos puntos del motor que quedaban, P-60 y P-50.
Rama `opencode/g73-grupo-e-lote-3`, PR en borrador contra `motor-glosas`.

**P-60 · El escrito dice con qué código SOAT liquidó la entidad.** Lo que quedó: «Que lo
diga, también en el texto fijo. Es un dato que sale de la tabla del motor, no de la IA».

El caso real es N06, de la batería del 14-10. FAMISANAR objetó la incubadora (CUPS 120B01)
y reconoció $ 279.900 por día. En la equivalencia del motor, ese CUPS tiene un código SOAT
por nivel:
- 38715, instituciones de primer nivel;
- 38725, de segundo nivel;
- 38735, de tercer nivel.

Con la tabla SOAT 2026 y el −5 % del contrato de FAMISANAR (la malla), $ 279.900 es
exactamente el 38715. El hospital es de tercer y cuarto nivel (lo dice el propio hospital,
29-10-2026), así que le corresponde el 38735. El motor arma la frase: «LA ENTIDAD LIQUIDÓ
EL SERVICIO CON EL CÓDIGO SOAT 38715 (SALA ESPECIAL, INCUBADORA - INSTITUCIONES DE PRIMER
NIVEL): LOS $ 279.900 POR UNIDAD QUE RECONOCE SON LA TARIFA DE ESE CÓDIGO EN 2026, CON EL
−5 % DEL CONTRATO…».
- **Con la IA:** la recibe como dato, para copiarla tal cual. Si el escrito no la trae,
  sale un aviso con la frase, para pegarla con «✍ Corregir a mano». Es un aviso, no un NO
  LISTO.
- **En el texto fijo de tarifa** (entidad sin contrato): va después del «EN TERCER LUGAR».

Solo se dice cuando no hay nada que adivinar:
- es una glosa de tarifa (TA);
- hay fecha cierta del servicio, la del RIPS;
- el CUPS tiene códigos que se distinguen por el nivel, y uno es el de tercer nivel;
- la entidad reconoció una cifra, y la de un solo código cuadra con ella, a la centena;
- ese código no es el de tercer nivel.

La fecha del RIPS hace falta por dos reglas. La fecha de radicación no es la del servicio
(P-45). Y con ella el escrito no afirma la tarifa del contrato (MG-12). De la fecha salen
la tabla del año y el porcentaje del contrato.

Lo que reconoce la entidad se lee de la glosa con el mismo lector y las mismas unidades
del motor, también cuando el motor no tiene cargada la fila de la tarifa. No reescribe el
escrito: es un dato, no una red.

**P-50 · En el Formato DGH, cada concepto con su propio aceptado.** Lo que quedó: «Cada
concepto con su propio aceptado. Es lo que pide el DGH por renglón». Antes, cuando los
conceptos de una glosa no tenían respuesta propia, cada renglón repetía lo aceptado de
toda la glosa, y el DGH lo sumaba tantas veces como renglones. Ahora:
- si no se aceptó nada, cada renglón va en $ 0;
- si se aceptó todo, cada uno lleva su valor objetado;
- con un solo concepto, todo lo aceptado es de ese concepto;
- el concepto contestado en «Analizar» (PN-82) sigue con lo suyo, como desde el 01-12;
- si se aceptó una parte de toda la glosa en un solo escrito, no hay de dónde saber cuánto
  le toca a cada concepto. Repartirlo sería inventar, y es plata. Esa glosa no va en el
  archivo, y al bajarlo un aviso dice de qué facturas son, para contestar cada concepto
  con su aceptado en «Analizar».

Ese aviso es aparte del de «instrucciones del motor»: la descarga cuenta cada uno por su
lado. *Lo propuso Claude:* en la bitácora del lote 1 quedó «avisarlo en la descarga»; dejar
la glosa por fuera se agregó ahora, para que al DGH no llegue una cifra repetida ni una
inventada. Si Yesid prefiere otra cosa, se cambia.

**Lo que salió en la batería (10-12).** Salió VERDE a la tercera:
- **La primera, ROJO por una prueba de este lote.** La de P-50 pasaba sola y fallaba
  después de las pruebas que corren «Analizar» de punta a punta. Sus dos escritos de
  prueba tenían 47 y 48 letras, y el motor cuenta como escrito solo lo que pasa de 50.
  Con los oyentes que ponen al día la glosa del libro al guardar, que en el motor siempre
  están, el concepto quedaba «todavía no tiene respuesta». Se alargaron los textos y la
  prueba corre ahora como en el motor.
- **La segunda, ROJO por una prueba que el lote no toca:** 11 del informe del Validador
  FURIPS. La batería cruzó la medianoche y la prueba tenía la fecha del día anterior.
  El bot no tiene defecto; la prueba ahora le fija al bot el mismo día.
- *Lo vio Claude de paso:* otras dos pruebas calculan la fecha al cargarse
  (`test_inteligencia_cuenta_como_inicio.py` y `test_certificados_nueva_eps.py`). No
  han fallado; podrían, si una batería cruza la medianoche.

#### PENDIENTE
- **P-60, en el PC:** analizar una glosa de tarifa con varios niveles SOAT, con su RIPS,
  y mirar la frase. Se probó con el texto real de N06 y la tabla del motor, sin IA.
- **P-50:** que Yesid confirme el camino de dejar por fuera la glosa con lo aceptado sin
  repartir (lo propuso Claude).
- **Lo que sigue del grupo E con obra:** los bots (P-04, P-09, P-16, P-19, P-81, P-172 y
  P-197) y P-263, el robot de GENESIS desde «Marcar radicada».

#### LO QUE SIGUE
- En el PC, después de fusionar: bajar el Formato DGH de un día con una glosa de varios
  conceptos aceptada en un solo escrito y mirar el aviso.

#### CHANGELOG
- **P-60.**
  - `app/services/codigo_soat_de_la_entidad.py` (nuevo):
    - `el_codigo_que_uso_la_entidad` y `para_el_analisis`;
    - `frase_para_el_escrito`, `dato_para_la_ia` y `el_escrito_lo_dice`;
    - `_porcentaje_del_contrato`, que lee la malla.
  - `app/services/glosa_service.py`:
    - el cálculo después de las unidades, solo con TA y la fecha del RIPS;
    - el dato al final del prompt de la IA;
    - el parámetro `codigo_de_la_entidad` de `generar_texto_injustificada`;
    - el aviso cuando el escrito no lo dice.
- **P-50.**
  - `app/services/exportar_dgh.py`: el reparto en `generar_filas_dgh`, y
    `MOTIVO_ACEPTADO_SIN_REPARTIR` con sus dos encabezados;
  - `app/api/routers/exportar.py`: separa las que no van por eso de las de «instrucciones
    del motor», con sus encabezados y el registro;
  - `static/index.html`: el aviso «Ojo: lo aceptado no se puede repartir».
- **Guía:** la fila «Contrato y tarifa» de 3.5 y un párrafo después de la tabla de 4.7.
- **Pruebas nuevas:**
  - `tests/test_services/test_el_codigo_soat_que_uso_la_entidad.py` (27). Cuatro corren
    «Analizar» de punta a punta con el texto real de N06 y una IA de mentira;
  - `tests/test_services/test_el_dgh_con_lo_aceptado_de_cada_concepto.py` (7).
- **Pruebas arregladas después de la batería:**
  - `test_el_dgh_con_lo_aceptado_de_cada_concepto.py`: escritos de más de 50 letras y
    los oyentes de `respuesta_del_concepto`;
  - `test_validar_furips_salida.py`: el bot usa el mismo día que la prueba
    (`_el_mismo_dia`).
