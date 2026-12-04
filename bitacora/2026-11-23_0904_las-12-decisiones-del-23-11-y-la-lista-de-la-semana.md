### Las 12 decisiones del 23-11 y la lista de la semana (23-11)

Lunes 23-11. Yesid pidió lo pendiente de la semana anterior: «inicio de semana que
tenemos pendiente de lo solicitado la semana anterior para empezar a realizar hoy
mismo».

**La lista.** Salió de las 72 notas de `bitacora/` del 17 al 20-11 y del registro,
quitando lo que ya estaba hecho o decidido. Yesid la depuró:
- **No hace falta por ahora, o ya lo hizo él:**
  - Guane / Comparta;
  - lo de plata o plazo en el PC (ADRES 31112 y 31126, Dispensario, NUEVA EPS,
    SIIFA, POSITIVA, MUNDIAL);
  - las claves de NUEVA EPS en el archivo de la Suite.
- **Para hacer:**
  - las decisiones que esperaban su respuesta;
  - lo que Claude puede hacer sin el PC;
  - las pruebas con facturas reales, que él dejó para hoy.

**Las 12 decisiones.** Las contestó en tres tandas, todas con la opción
recomendada. Quedaron en el registro, de PN-73 a PN-79.
- **Cambian algo:**
  - **P-227 → PN-73:** la «S» de «DEVOLUCION S/N» en la hoja de glosas cuenta como
    glosa también en Inicio y en el informe de Y:. La devolución se reconoce por su
    causal (DE…).
  - **P-232 → PN-74:** el Excel radicable deja por fuera, como el Formato DGH, el
    escrito con instrucciones del motor («NO AFIRMAR…»), y las dos pantallas que lo
    bajan dicen cuántas y cuáles.
  - **P-186 → PN-77:** en el cobro doble y en las cantidades, el escrito que no dice
    qué hará el hospital si se confirma queda NO LISTO, con la oración que falta.
  - **P-236 (4) → PN-79:** la «Confianza» de la ficha trae «¿Qué es?».
- **Quedan como estaban:**
  - P-214 y P-215 (PN-75);
  - P-216 y P-217 (PN-76): lo confirmado ya no sale como «Por confirmar» en la
    validación del paquete;
  - P-202 y P-206 (PN-78).

**Cómo se comprobó.** Cada cambio tiene sus pruebas, y con el código de antes fallan:
- el radicable, 8;
- la fórmula, la del L002 de la batería;
- la «S», 3;
- la Confianza, todas.

La Confianza y la ventana se miraron en capturas. La batería completa va en el PR.

**Lo que se vio de paso.** El comentario del cálculo de la confianza dice que lo
alto empieza en 80 y lo medio en 60. El código usa 70 y 50, y la ficha dice lo del
código.

#### PENDIENTE
- **P-216, punto 4 (nuevo):** el PDF «solo con el número de la factura» de ASMET SALUD
  y de PROTEGER. El motor lo nombra con el prefijo (`HUS576677.pdf`). No entró en lo
  que se preguntó el 23-11.
- **Sin tocar:** las estadísticas `/stats/tecnico-recepcion-actividad` y
  `/stats/devoluciones-resumen` siguen contando la «S» como devolución. No tienen
  pantalla.
- **En el PC (Yesid):** las pruebas con facturas reales, paso a paso. Primero
  `tools\concepto_en_su_glosa_del_libro.py` sin opciones (PN-62), y su resultado se
  pega en el chat.
- **El agente (PN-80).** Yesid: «la idea es convertir este motor en un agente de
  código y auditoria especializado y 100% practico y funcional». Escogió empezar por
  la auditoría de glosas, y que «agente de código» sea las dos cosas: la codificación
  médica y que arme bots y reglas.
  - Lo que se vio al prepararlo: el Constructor de Agentes que describía
    `docs/CONSTRUCTOR_AGENTES.md` se retiró el 19-08 por su orden («no hace nada»,
    solo con Anthropic, «Agentes creados: 0»). El documento ya dice que fue retirado.
  - Las piezas para el agente ya existen sueltas: «Preparar el día», el piloto
    automático (encendido desde el 03-09) con su bandeja de borradores, «Calificar
    sin IA» y el lote de la IA.
- **La batería de estas decisiones** dio ROJO en 4 pruebas que fijaban lo de antes de
  P-186 («hoy sale LISTO con REVISAR: es la pregunta P-186»). Se pusieron al día.

#### LO QUE SIGUE
- **El agente de auditoría de glosas (PN-80), paso a paso:**
  1. la bandeja de aprobación en la página nueva, con «Liberar» y «Devolver»;
  2. «Trabajar esta lista» en la Bandeja, con su ensayo y lo que cuesta;
  3. el avance a la vista y que se retome si se corta.
- Lo de la Bandeja (F3): la selección múltiple, los botones repetidos de la ficha y
  «Eliminar» con confirmación y «Deshacer».

#### CHANGELOG
- `app/services/glosa_service.py`: `_sin_la_formula_del_auditor` y
  `_aviso_sin_la_formula`, en los frenos del cobro doble y de las cantidades;
  `app/services/marcas_de_bloqueo.py`: la marca nueva.
- `app/services/excel_radicable.py`:
  - `_filas_del_lote` deja por fuera la glosa con instrucciones del motor;
  - `mensaje_con_instrucciones` y `encabezados_con_instrucciones`;
  - `SinRespuestasParaRadicar` y `RadicableGenerado` con `con_instrucciones`.

  `app/api/routers/glosas.py` (las dos rutas), `static/index.html` y
  `static/importar-recepcion.html` (`textoAvisoRadicable`).
- `app/services/inicio_del_mes.py` y `app/services/informe_radicacion_y.py`: la
  devolución por su causal (`causales_devolucion.es_causal_de_devolucion`).
- `app/data/instructivos_radicacion.json`: «confirmado».
- `static/v2/v2-bandeja.js` (`QUE_ES_LA_CONFIANZA`) y `static/v2/v2.css`
  (`.fx-que-es`).
- **Pruebas nuevas:**
  - `test_sin_la_formula_queda_no_listo.py`;
  - `test_el_radicable_deja_por_fuera_las_instrucciones.py`;
  - `test_la_confianza_se_explica.py`.

  Al día con las decisiones: `test_inicio_del_mes.py`, `test_informe_radicacion_y.py`
  y `test_paquete_radicacion.py`.
- **Documentos:** el registro (PN-73 a PN-79; P-186, P-202, P-206, P-214 a P-217,
  P-227, P-232 y P-236 contestadas) y la guía (la ficha, el historial y las
  devoluciones).
