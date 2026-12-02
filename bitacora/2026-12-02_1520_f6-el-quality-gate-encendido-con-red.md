### F6 · el quality gate encendido, con red: lo que va antes de la semana en el PC (02-12)

**02-12-2026.** Yesid: «sí a las áreas, sigue con F6». El plan: «encender
QUALITY_GATE_ENABLED con red: primero en el PC, una semana, con el costo medido. Ningún
dictamen puede quedar peor; si el refinamiento falla, sale NO LISTO con el motivo». PU-10:
«con la bandera y su reversa a mano».

El quality gate revisa el escrito de la IA y, si no pasa sus revisiones, lo vuelve a pedir,
hasta tres veces. Está en el motor desde junio:
- para el escrito principal, apagado detrás de la bandera;
- en las glosas de varios códigos, corre siempre en cada sección adicional.

Leyendo el código antes de encenderlo, salieron dos cosas que no dejaban hacer la semana
como pide el plan:
- **Cuando el gate no aprobaba el escrito, el «mejor intento» salía como un escrito
  más.** El estado (ESCALAR_HUMANO) quedaba en una variable que ninguna parte leía. En
  varios códigos salía un aviso rojo, «REVISAR ESTE BLOQUE», que no frenaba.
- **Ninguna corrida quedaba guardada.** La tabla `quality_gate_runs` y su función
  existían, pero nadie la llamaba. Por eso la consulta E de la línea base daba cero, y
  con la bandera encendida la semana no habría dejado números que mirar.

**Lo que se hizo** (rama `opencode/f6-gate-encendido`, que va en el PR único del paquete del
02-12, PU-33):
- **El NO LISTO con el motivo, solo con la bandera.** El escrito que el gate no aprueba
  lleva el recuadro «⛔ EL QUALITY GATE NO APROBÓ ESTE ESCRITO», que dice lo que no pasó
  (en las palabras del gate y solo lo que lo frenó), y queda NO LISTO.
  - En varios códigos, la sección que no pasó lleva el mismo aviso, y todo el escrito
    queda NO LISTO.
  - El recuadro nunca llega al papel de la entidad.
  - Sin la bandera, todo queda exactamente como antes.
  - No es una red nueva: no reescribe el texto, como los frenos del 26-11.
- **Cada corrida queda guardada:** el estado, el puntaje, los intentos, lo que falló,
  lo que tardó y quién la pidió (el análisis o una sección de varios códigos).
  - Empieza con el despliegue, con la bandera o sin ella, porque los varios códigos ya
    pasaban por el gate.
  - No se guardan las repeticiones de glosas grabadas.
  - Si la base falla, el análisis sigue.
- **La reversa a mano:** el archivo `data\quality_gate_apagado.txt` apaga el gate desde
  el siguiente análisis. No hay que reiniciar el motor (que corre con otra cuenta y puede
  pedir permisos que la sesión del auditor no tiene) ni tocar el `.env`.
- **La medición:** `tools\MEDIR_QUALITY_GATE.cmd` pone la semana con la bandera al lado de
  los mismos días de antes. Muestra:
  - los análisis, cuántos con la bandera, cuántos NO LISTO y cuántos por el gate;
  - las llamadas a la IA y los dólares, en total y por análisis;
  - los segundos por análisis;
  - las corridas del gate y lo que más falla.

  Solo lee y no saca nombres ni facturas.
- **P-295 en el registro:** con qué números se deja fija la bandera. Lo propone Claude, sin
  cifras inventadas, y decide Yesid.

**Probado:**
- 16 pruebas de F6, entre ellas el análisis completo con un gate de prueba:
  - con la bandera, el escrito no aprobado sale NO LISTO y el aprobado no;
  - en varios códigos, con la bandera frena y sin ella queda como antes;
  - con el archivo de la reversa, el principal ni pasa por el gate;
  - el papel no lleva el recuadro, aunque lo que diga el gate traiga las palabras con que
    el papel reconoce el escrito;
  - la corrida se guarda, la repetición no, y sin base el análisis sigue.
- 8 pruebas de la medición. Revisan:
  - los bordes de la medianoche en hora de Bogotá;
  - el NO LISTO por el gate (y que un dato que falta no cuenta como NO LISTO);
  - que sin grabaciones lo diga, y que diga también las grabaciones con la fecha ilegible;
  - que la base quede igual y sin datos personales.
- Se dañó F6 a propósito de 9 maneras, y la medición de 6. Cada daño hizo fallar alguna
  prueba. Dos daños de la medición no los atrapaba nadie al principio: el inicio del tramo
  en UTC y no en hora de Bogotá, y contar como NO LISTO lo que solo es un dato que falta.
  Se agregaron los dos casos.
- La guardia de los errores mudos atrapó una grabación con la fecha ilegible que se
  saltaba sin decirlo. Ahora se cuenta y se dice en pantalla.
- La guardia del lector único de pesos tomó por lector de pesos la función que da
  formato a los números de la medición en pantalla. No lee pesos de ningún archivo:
  quedó en su lista de funciones que solo dan formato, con el motivo.
- Las 283 pruebas vecinas siguen pasando: el gate, sus conexiones, varios códigos, el
  papel, la grabadora y la repetición.
- La batería completa: se anota en el PR.

#### PENDIENTE
- **Yesid:** fusionar y desplegar. Si quiere empezar la semana con ese despliegue, antes
  de fusionar agrega la bandera (PowerShell normal, sin administrador):
  `cd C:\motor-glosas\repo` y
  ``Add-Content -Path .\.env -Value "`r`nQUALITY_GATE_ENABLED=1"``.
- **La semana en el PC** con la bandera. Si algo se pone rojo sin motivo, se apaga con
  `Set-Content -Path .\data\quality_gate_apagado.txt -Value "Apagado el AAAA-MM-DD: motivo"`
  y se anota.
- **Al cerrarla:** `.\tools\MEDIR_QUALITY_GATE.cmd --desde AAAA-MM-DD --hasta AAAA-MM-DD`
  (primer y último día con la bandera), y la salida al chat.
- **Yesid:** P-295, con qué números se queda la bandera.
- F6 no se marca en `PROYECTO.md` hasta cerrar la semana y decidir.

#### LO QUE SIGUE
- **F7 · datos cifrados:** se prepara y se documenta, sin ejecutar, hasta que acompañe
  Sistemas (PU-09). Si no hay respaldo probado, no se empieza.
- Mientras corre la semana de F6: F8 (el mapa de uso de las rutas), F9 (el gate rápido) y
  F10 (el aging por pagador).

#### CHANGELOG
- `app/services/marcas_de_bloqueo.py`: `MARCA_QUALITY_GATE_NO_APROBO` y su motivo, en la
  lista de lo que deja NO LISTO (un defecto del escrito).
- `app/services/quality_gate_adapter.py`:
  - la reversa a mano (`APAGADO_A_MANO`, `apagado_a_mano()`), que lee `es_quality_gate_activo()`;
  - `ejecutar_con_quality_gate(origen=…)` guarda cada corrida con lo que tardó
    (`_guardar_la_corrida`);
  - `errores_del_escrito_entregado()`, `recuadro_no_aprobado()` y
    `nota_de_seccion_no_aprobada()`.
- `app/services/glosa_service.py`: el escrito principal pide el gate con
  `origen="analizar"`, y después de los frenos del escrito va el del gate no aprobado.
- `app/services/multi_codigo.py`: las cuatro llamadas al gate con
  `origen="varios códigos"`; con la bandera, la sección no aprobada lleva el aviso con la
  marca.
- `app/services/grabadora_glosas.py`: `repitiendo_una_grabada()`.
- `tools/medir_quality_gate.py` y `tools/MEDIR_QUALITY_GATE.cmd` (CRLF).
- Guía `docs/QUALITY_GATE_F6.md`; P-295 en `docs/DECISIONES_DEL_AUDITOR.md`;
  `PROYECTO.md`.
- Pruebas: `tests/test_services/test_quality_gate_f6.py` (16) y
  `tests/test_tools/test_medir_quality_gate.py` (8).
