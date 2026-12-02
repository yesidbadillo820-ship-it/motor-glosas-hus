### Paquete F7 a F10, y lo que se comprobó en el PC después del #1392 (02-12)

**02-12-2026.** Yesid fusionó el #1392 (el paquete del 02-12) y pidió: «sigue con F7 y
todas las demas pendientes». Todo va en un solo PR nuevo, en la rama
`opencode/paquete-f7-a-f10` (PU-33).

**Lo que se comprobó en el PC** (Yesid pegó la salida en el chat a las 4:15 p. m.):
- **La bandera del quality gate quedó encendida.** Antes de desplegar, agregó
  `QUALITY_GATE_ENABLED=1` al `.env` y corrió `autodeploy_motor_local.cmd YA`. La semana de
  prueba de F6 empieza el 02-12 y cierra el 09-12. Al cerrarla se corre
  `tools\MEDIR_QUALITY_GATE.cmd` y se decide P-295.
- **F4 cuadró con la base real:** «Cuadra con la línea base congelada: 7600 glosas,
  $19.681.236.106». Las glosas de la línea base van de julio a diciembre de 2026. F4 se
  marcó hecho en `PROYECTO.md`.
- **Lo que mostró F4:** TA2901, «Recargos no pactados previamente entre las partes o
  establecidos por la norma», del área de Facturación y Contratación, es la primera causa
  de agosto a noviembre. Suma $10.136.463.663 de los $19.681.236.106 (51 %):
  - agosto: $220.003.609, el 41,8 % del mes;
  - septiembre: $4.977.986.707, el 62,3 %;
  - octubre: $2.686.526.960, el 43,7 %;
  - noviembre: $2.251.946.387, el 47,7 %.

  Por la causal DE y por la hoja DEVOLUCIONES salió $0.
- **La repetición de las 10 últimas glosas grabadas** (las de FAMISANAR, #3907 a #3916) dio
  10 iguales, 0 cambiadas y 0 peores. Los «cambió» falsos por los avisos de pantalla ya no
  salen. Sello de F2: verificado con soporte, 10 → 10.

**Lo que se hizo en el paquete:**

- **F10 · el aging por pagador** (`tools\AGING_POR_PAGADOR.cmd`, guía
  `docs/AGING_POR_PAGADOR.md`). Es de solo lectura. Por cada pagador muestra la plata
  glosada en cada tramo de días (0-30, 31-60, 61-90 y más de 90) y en cada etapa:
  - sin contestar;
  - contestada, esperando a la entidad;
  - con decisión de la entidad o cerrada.

  Usa las mismas glosas y el mismo día de llegada de la línea base, y la plata suma exacto.
  Los días hasta el pago dicen «sin fecha», porque el motor no guarda la fecha de pago
  (PU-30.4). Qué cuenta como pendiente de pago, y de dónde sale esa fecha, lo decide Yesid
  (P-296).
- **F8 · el mapa de uso de las rutas.** Hasta hoy nadie guardaba cuántas veces se usa cada
  ruta del motor.
  - **El contador:** desde que el motor arranque con este cambio, cuenta cada llamada por
    la plantilla de la ruta y por día, en la tabla `uso_rutas`. No guarda el número de la
    glosa, ni sus datos, ni quién llamó. Suma en memoria y escribe cada 5 minutos en un hilo
    aparte, para no frenar ninguna pantalla. Al cerrarse el motor, escribe lo que falte.
  - **El informe:** `tools\MAPA_DE_USO.cmd` (guía `docs/MAPA_DE_USO.md`) lista cada ruta
    con las veces de los últimos 30 días. También dice las que nunca se usaron, las que
    tienen uso pero el motor ya no tiene y las registradas dos veces. El CSV trae la
    columna «decision» vacía, para marcar «se queda» o «se apaga». No apaga ni borra nada.
  - **Cuándo sirve:** a los 30 días el informe ya dice algo. Antes avisa cuántos días lleva
    contando.
- **F7 · los datos cifrados: preparado, sin ejecutar** (PU-09). La guía es
  `docs/DATOS_CIFRADOS_F7.md`. Trae:
  - lo que hay hoy: ningún campo cifrado, y el nombre del paciente sin cifrar en
    `historial.paciente`. Dos frases del plan ya no eran exactas y quedaron corregidas;
  - el orden de los campos, empezando por el nombre;
  - lo que se rompe al cifrarlo: 8 consultas buscan o comparan por el nombre (P-297);
  - el respaldo probado, el diseño de la migración con `--piloto` y `--deshacer`, y quién
    hace qué.

  Además quedó una herramienta de solo lectura, `tools\PROBAR_RESPALDO.cmd`. Prueba que
  una copia de la base sirve: la revisión completa de SQLite y los renglones de cada tabla
  contra la base. Hasta hoy el motor sacaba copias cada madrugada, pero nadie las probaba.
- **F9 · el gate más rápido: medido, y la cifra corregida.**
  - **La medición, sin cambiar nada:** en el contenedor (4 núcleos), la batería entera
    tardó 963 segundos (16 minutos), con 36.273 pruebas.
  - **Con 8 trabajadores no se pudo medir:** el procesador iba al 98 %, y cada trabajador
    usa cerca de 1,6 GB de memoria. Con 8 se acabó la memoria del contenedor (16 GB): el
    sistema mató un proceso, y la corrida se detuvo antes de terminar. (Corregido el
    02-12 a las 5:30 p. m.: antes decía «no baja», y eso no quedó comprobado.)
  - **La cifra vieja quedó corregida** en `CLAUDE.md`, `scripts/verificar.sh` y
    `tools/VERIFICAR.cmd`. Decían «13.800 pruebas» y «menos de cuatro minutos»; ahora dicen
    «más de 36.000» y «unos 16 minutos con 4 núcleos».
  - **Las dos corridas en el mismo commit** se anotan abajo, en el cierre.
- **Pendientes sueltos:**
  - **Los vencimientos que no cuadraban.** En la ficha de la Bandeja, «vence» era el VENCE
    del libro de Cartera, y los días eran la cuenta del motor. Con la HUS0000577180 decía
    «vence 30/11/2026» junto a «2 días», y la cuenta de la ley daba el 2-12. Vencimientos
    ya usaba la fecha del motor desde el 10-11 (PN-23). Ahora la ficha también: la fecha y
    los días salen de la misma cuenta, y si el libro dice otra fecha, se muestra aparte como
    «Cartera: …». La regla vive en un solo lugar (`vence_para_mostrar`), que usan las dos
    pantallas.
  - **«Paciente: no identificado en los soportes» con el nombre en la ficha.** Ahora la
    cabecera de Analizar dice el nombre de la ficha, con la nota «(de la ficha; no aparece
    en los soportes)». Solo si quien analiza puede ver al paciente, con la regla de la
    Bandeja (Ley 1581), y con la cédula tapada.
  - **El «Fundamento normativo» del escrito fijo de cobertura (CO):** cita siempre las
    mismas cinco normas, sea un caso de medicamentos o de dispositivos. Es texto legal que va
    a la entidad, así que no se tocó: quedó como pregunta P-298, con la propuesta de Claude.

**Cómo se probó:**
- Pruebas nuevas, todas con datos de juguete:
  - el contador y el mapa de uso: 17;
  - la prueba del respaldo: 7;
  - los vencimientos de la ficha: 5;
  - el paciente de la ficha: 4;
  - el aging: 16.
- Se metieron daños a propósito en el código nuevo, 30 en total, y cada uno lo atrapó una
  prueba:
  - 15 en el contador, el mapa y el respaldo;
  - 7 en los vencimientos y el paciente;
  - 8 en el aging.
- Una sola prueba se escapaba: la que debía ver una copia dañada por dentro. Ahora prueba
  ese caso con una copia de verdad con un índice roto.
- La prueba del contador pasa por el motor completo, con todas sus capas.

#### PENDIENTE
- **En el PC, después de desplegar:**
  - correr `tools\AGING_POR_PAGADOR.cmd` y ver los tramos de los pagadores;
  - abrir una ficha de la Bandeja que tenga VENCE del libro, y ver que «vence» y los días
    cuadren, con «Cartera: …» aparte cuando el libro dice otra fecha;
  - analizar una glosa sin el paciente en los soportes, y ver el nombre de la ficha en la
    cabecera.
- **F8:** dejar contar al motor 30 días. El 02-01-2027 correr `tools\MAPA_DE_USO.cmd
  --guardar` y marcar «se queda» o «se apaga». Apagar una ruta es otro cambio, con su
  prueba.
- **F7:** espera a Sistemas (PU-09) y a P-297. Cuando vengan, el primer paso es probar un
  respaldo con `tools\PROBAR_RESPALDO.cmd` y el motor detenido.
- **Decisiones de Yesid:**
  - P-296: qué cuenta como pendiente de pago en el aging, y de dónde sale la fecha de pago;
  - P-297: la búsqueda por paciente cuando el nombre esté cifrado;
  - P-298: las normas del escrito fijo de cobertura;
  - P-295: cerrar la semana del quality gate el 09-12.
- **De la tanda del #1392:** ver que «Marcar factura como RESPONDIDA» de la HUS0000577354
  abra sin el candado.

#### LO QUE SIGUE
- Desplegar este PR y hacer las tres pruebas del PC de arriba.
- Contestar P-296, P-297 y P-298.
- El 09-12, cerrar la semana del quality gate con `tools\MEDIR_QUALITY_GATE.cmd` (P-295).

#### CHANGELOG
- `PROYECTO.md`:
  - F4 marcado hecho, con lo que se vio en el PC;
  - F6 con la fecha en que empezó la semana, y F2 con la repetición del 02-12;
  - F7, F8, F9 y F10 con lo de este paquete;
  - los vencimientos que no cuadraban, resueltos.
- **F10:** `tools/aging_por_pagador.py`, `tools/AGING_POR_PAGADOR.cmd`,
  `docs/AGING_POR_PAGADOR.md` y `tests/test_tools/test_aging_por_pagador.py`.
- **F8:**
  - `app/models/db.py`: el modelo `UsoRutaRecord`, tabla `uso_rutas`, con un renglón por
    día, método y ruta;
  - `app/services/uso_rutas.py`: el contador;
  - `app/arranque/capas.py`: el cronómetro suma cada petición;
  - `app/arranque/ciclo.py`: el arranque enciende el hilo, y el cierre lo apaga y escribe;
  - `tools/mapa_de_uso.py`, `tools/MAPA_DE_USO.cmd` y `docs/MAPA_DE_USO.md`;
  - las pruebas `tests/test_services/test_uso_rutas.py` y
    `tests/test_tools/test_mapa_de_uso.py`.
- **F7:** `docs/DATOS_CIFRADOS_F7.md`, `tools/probar_respaldo.py`,
  `tools/PROBAR_RESPALDO.cmd` y `tests/test_tools/test_probar_respaldo.py`.
- **F9:** la cifra corregida en `CLAUDE.md`, `scripts/verificar.sh` y `tools/VERIFICAR.cmd`.
- **Los vencimientos:**
  - `app/services/vencimiento_dinamico.py`: `vence_para_mostrar`, la regla de PN-23 en un
    solo lugar;
  - `app/services/motor_vencimientos.py` la usa, y da lo mismo que antes;
  - `app/services/bandeja_glosas.py`: la ficha manda la fecha del motor y `vence_cartera`;
  - `static/v2/v2-bandeja.js`: `venceDeLaFicha`;
  - la prueba `tests/test_services/test_vence_de_la_ficha.py`.
- **El paciente de la ficha:**
  - `app/services/glosa_service.py`: `paciente_de_la_ficha`;
  - `app/models/schemas.py`: el campo `paciente_de_la_ficha` de la respuesta;
  - `app/api/routers/analizar.py` lo llena;
  - `static/index.html`: la cabecera de Analizar;
  - las pruebas en `tests/test_api/test_analizar_no_borra_el_paciente.py` y
    `tests/test_frontend/test_la_cabecera_dice_que_es_cada_dato.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - la nota de P-295 (la bandera encendida el 02-12);
  - las preguntas nuevas P-296, P-297 y P-298.
