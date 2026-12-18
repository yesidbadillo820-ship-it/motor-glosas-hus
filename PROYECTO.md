# PROYECTO — Tablero maestro

> **Desde el 27-11-2026 este es el único tablero** (E1 del plan del fin de semana). Los
> planes viejos (`MASTER_IMPROVEMENT_PLAN.md`, `PLAN_TRANSFORMACION_2026.md` y
> `PLAN_MOTOR_OCTUBRE_2026.md`) están en `docs/historico/`, solo para consulta.

**Última actualización:** 02-12-2026, la sección «El plan único». La de «Qué falta y
qué está bloqueado» es del 04-12-2026. Los módulos y las secciones de más abajo son del
13-08-2026 y no se han puesto al día.
**Uso:** este archivo es el centro de control. Se actualiza cuando cambia el
estado de un módulo, el objetivo actual o las próximas tareas. No es
documentación: es un tablero de trabajo.

---

## EL PLAN ÚNICO (desde el 01-12-2026)

Manda el orden de trabajo del motor: un frente por rama, uno a la vez (PU-01 del
registro). El plan completo, como lo escribió Yesid, está en
`docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md`. Una casilla se marca solo cuando el frente está
hecho **y probado**: batería VERDE, PR, y lo que se ve en pantalla visto.

**Decidido el 01-12 (PU-07 a PU-16):** la meta del indicador 1 se fija con la cifra de
partida; los temas animados iban en la semana 4 (el 04-12 Yesid mandó arrancarlos ya:
G-71); el cifrado no se enciende ahora; el
quality gate va primero una semana solo en el PC; los 480 pendientes no se tocan en
bloque; las siete cifras y los tres cuadres son los del plan (Parte V, sección 17).
Después de cada PR, el siguiente frente espera a que Yesid despliegue y confirme que el
motor arranca.

**La línea base está congelada** desde el 02-12, con corte a las 8:21 a. m. y la versión
del #1368. Sus tres archivos están en `data/linea_base/` (#1374), y en el PC dan la misma
huella. Las cifras 1 y 2 se leen con la nota de P-289, que ya está resuelta (PU-30).

**Los frentes:**
- [x] F0 · línea base (`opencode/linea-base-glosas`).
  - La primera versión se fusionó en el #1364.
  - La segunda, con las cinco consultas de la Parte V y lo que Yesid decidió (PU-17 a
    PU-29), se fusionó el 01-12 (#1368).
  - Se congeló en el PC el 02-12, y sus tres archivos se fusionaron ese día (#1374) y se
    desplegaron a las 9:53 a. m. En el PC, las huellas coinciden con el `.sha256`.
- [x] F1 · reloj de los cinco hitos (`opencode/reloj-cinco-hitos`).
  - Se fusionó el 02-12 (#1376), con las cinco dudas contestadas por Yesid (PU-30).
  - Se vio en el PC con la bandera encendida: pantallazo de Yesid de las 10:42 a. m., con
    la factura HUS0000569913. Sus fechas se volvieron a contar y cuadran.
  - Esa ficha trae dos fechas para el plazo de responder: el 09/12, del libro de Cartera,
    y el 11/12, del reloj. P-293 quedó contestada: la recepción es el 19/11 y manda el
    DGH. El 9/12 del libro es el mismo plazo contado desde el 17/11, y queda como margen.
- [ ] F3 · ficha del pagador (`opencode/ficha-del-pagador`).
  - La tarjeta «Lo que exige la entidad» en la ficha de la glosa: formato, soportes,
    canal, plazo y cláusula, cada dato con el archivo de donde salió. Guía:
    `docs/FICHA_DEL_PAGADOR.md`.
  - Se fusionó el 02-12 (#1384), y Yesid lo desplegó: «ya desplegué y abre» (PU-32).
  - Falta el pantallazo de la tarjeta con una glosa real; con eso se marca.
- [ ] F2 · evidencia por ítem (`opencode/evidencia-por-item`). Se fusionó el 02-12
  (#1385) y Yesid lo desplegó. Falta ver la chapa del sello en la ficha de una glosa
  analizada después del despliegue; con eso se marca.
  - El sello de cada ítem: verificado con soporte, no verificado o refutado, sin IA, con
    la huella del escrito; la chapa en la ficha de la Bandeja; la repetición de glosas
    grabadas lo cuenta; y la herramienta de solo lectura de las glosas sin ítems.
    Las seis respuestas de Yesid: PU-32. Guía: `docs/EVIDENCIA_POR_ITEM.md`.
  - El antes y el después, con las 10 últimas glosas grabadas: verificado con soporte,
    9 → 9; no verificado, 1 → 1 (el escrito N/A de la HUS0000576726); refutado, 0;
    peores, 0; cero llamadas de más a la IA. Glosas sin ningún ítem: 1.036, todas
    entradas por «Analizar» (PU-32).
  - Después del #1392 (02-12, en el PC), la repetición de las 10 últimas glosas grabadas
    (las de FAMISANAR) dio 10 iguales, 0 cambiadas y 0 peores. Los «cambió» falsos por los
    avisos de pantalla ya no salen. Sello: verificado con soporte, 10 → 10.
- [ ] F5 · límites por función (paquete del 02-12, `opencode/paquete-del-02-12`, PU-33).
  - La tabla de las seis acciones (se hace sola, pregunta antes, nunca), con lo que el
    motor hace hoy, y la prueba que falla con una acción o una tarea automática nueva sin
    límite. Guía: `docs/LIMITES_POR_FUNCION.md`.
  - Falta verlo en el PC después del despliegue: que el lote de la próxima recepción
    escriba como siempre. Con eso se marca.
- [x] F4 · causa raíz de las glosas (paquete del 02-12, #1392).
  - Mes a mes, las tres causas que más plata cuestan, con su área y la fila «Las demás».
    La plata se reparte por los ítems. Contra la línea base, cuenta lo cargado hasta el
    corte. Guía: `docs/CAUSA_RAIZ_GLOSAS.md`. Las áreas las confirmó Yesid: «sí a las
    áreas» (PU-34).
  - Corrido en el PC el 02-12 con la línea base: «Cuadra con la línea base congelada:
    7600 glosas, $19.681.236.106». Las glosas van de julio a diciembre de 2026.
  - Lo que mostró: TA2901 («Recargos no pactados», Facturación y Contratación) es la
    primera causa de agosto a noviembre: $10.136.463.663 de los $19.681.236.106 (51 %).
    Por la causal DE y por la hoja DEVOLUCIONES, $0.
- [x] F6 · quality gate encendido, con red: primero una semana solo en el PC (PU-10)
  - Preparado el 02-12, en el paquete del 02-12 (PU-33). Con la bandera, el escrito
    que el gate no aprueba sale NO LISTO con el motivo. Cada corrida del gate queda
    guardada; antes no la guardaba nadie. La reversa a mano es un archivo que lo apaga
    sin reiniciar, y la semana se mide con `tools\MEDIR_QUALITY_GATE.cmd`. Guía:
    `docs/QUALITY_GATE_F6.md`.
  - La semana empezó el 02-12: Yesid agregó `QUALITY_GATE_ENABLED=1` al `.env` y desplegó
    el #1392 con `autodeploy_motor_local.cmd YA`.
  - Falta cerrar la semana (hasta el 09-12), correr la medición y que Yesid decida
    P-295. El 07-12, con los números de la semana a la vista, Yesid dijo «dejelo hasta el
    09-12, siga con lo pendiente».
  - 07-12 (lo vio Claude en la medición de tiempos del PC): con la bandera, el gate manda
    primero a Claude, la IA de pago, toda glosa de FAMISANAR, POSITIVA, FOMAG,
    SUMIMEDICAL, la PPL, la Policía y el Dispensario, y la de las demás desde $ 1 millón.
    La guía no lo decía; ya lo dice. Ese día, de 7:56 a 11:20, Claude escribió 22 de 35
    escritos, con 35,5 s por llamada. Cuánto va en dólares lo dice
    `MEDIR_QUALITY_GATE.cmd`, que se puede correr antes del 09-12.
  - 07-12, la medición de la semana (02-12 a 07-12): 99 NO LISTO puestos por el gate,
    NO LISTO de 37,2 % a 40,8 %, Claude con 59 llamadas y US$ 5,82, y de 16,3 a 25,9 s por
    análisis. La medición dice ahora «llamadas a Claude» (decía «todas») y qué citas dio
    el gate por inválidas, para revisar si sus NO LISTO tenían razón (P-295).
  - 09-12: la semana se cerró y Yesid decidió P-295 c) (G-73): el gate sigue revisando y
    solo el caso difícil va a Claude, con tope de US$ 50 al mes (#1460, fusionado el
    09-12). Lo que mostró la medición del 10-12 se arregló en el #1493, fusionado el 10-12.
- [ ] F7 · datos cifrados: cierra preparado y documentado, sin ejecutar, hasta que acompañe Sistemas (PU-09)
  - Preparado el 02-12 (paquete F7 a F10, `opencode/paquete-f7-a-f10`). La guía es
    `docs/DATOS_CIFRADOS_F7.md`: lo que hay hoy, el orden de los campos, las 8 consultas
    que buscan por el nombre del paciente (P-297), el respaldo probado, la migración con
    `--piloto` y `--deshacer`, y quién hace qué. `tools\PROBAR_RESPALDO.cmd` prueba una
    copia de la base sin escribir nada.
  - Para cerrarlo falta correr `PROBAR_RESPALDO` en el PC con una copia de verdad.
    `CAMPOS_CIFRADOS` y la base no se tocan.
- [ ] F8 · mapa de uso de las rutas
  - Hecho el 02-12 (paquete F7 a F10). El motor cuenta cada ruta por día en `uso_rutas`,
    sin números de glosa ni quién. `tools\MAPA_DE_USO.cmd` saca el mapa de 30 días, con
    la columna «decision» vacía. Guía: `docs/MAPA_DE_USO.md`.
  - Falta que cuente 30 días en el PC desde el despliegue, y marcar «se queda» o «se apaga».
- [x] F9 · gate rápido (02-12; el reparto entra con la rama `opencode/f9-cierre-y-aging-en-el-pc`)
  - Medido el 02-12, sin cambiar nada: 963 s (16 minutos) con 4 núcleos y 36.273 pruebas.
  - Con 8 trabajadores no se pudo medir: cada trabajador usa cerca de 1,6 GB, y con 8 se
    acabó la memoria del contenedor antes de terminar. Con 4, el procesador va en promedio
    al 68 %.
  - Las dos corridas, en el mismo commit (`842587da4`) y con el mismo VERDE (36.326
    pasaron, 59 se saltaron): 929 s con el reparto de siempre y 877 s con `--dist
    worksteal`, 52 s menos. `scripts/verificar.sh` usa desde ahora ese reparto;
    `tools/VERIFICAR.cmd` sigue igual, porque en el PC no se midió.
  - La cifra vieja quedó corregida en `CLAUDE.md`, `scripts/verificar.sh` y
    `tools/VERIFICAR.cmd`.
- [x] F10 · aging por pagador (#1394, corrido en el PC el 02-12)
  - `tools\AGING_POR_PAGADOR.cmd` saca la plata de cada pagador por tramo (0-30, 31-60,
    61-90, más de 90) y por etapa. Los días hasta el pago dicen «sin fecha», como pide el
    plan cuando no hay fecha de pago (PU-30.4). Guía: `docs/AGING_POR_PAGADOR.md`.
  - En el PC, con corte al 02-12: 7.603 glosas y $19.681.480.006. Las 15 entidades más
    «Las demás» suman exacto el total. «Contestada, esperando a la entidad» tiene
    $13.835.865.749, el 70 %; 1.832 de esas glosas llevan más de 90 días.
  - El 03-12, resueltas por Claude con PU-35:
    - P-296: el aging dice el pendiente de pago (lo objetado menos lo aceptado, sin las
      cerradas) y, con `--pagos`, los días hasta el pago, sacados de la relación de pagos
      de la Suite (botón 📧). Solo se busca el pago de las levantadas;
    - P-299: la misma entidad ya no sale con dos nombres.
  - Falta correr `--pagos` en el PC con una relación de pagos de verdad.
- [ ] F11 · temas animados 1: el motor, Quieto/Suave/Festivo y cuatro temas. **Arrancan ya**
  (G-71, Yesid, 04-12: «haz todo de una vez… sin necesidad de parar»); ya no esperan la
  semana 4.
  Los tres frentes de temas se aceptan con la regla del 02-12 (PU-31), corregida ese día
  con el punto 6 del plan (P-292: manda el plan). Son la capa de movimiento de los 16
  temas de color. Primero el piloto, Azul noche, y nada más hasta que Yesid lo apruebe.
  En los dos límites de P-292 se aplica lo más estricto (lo propuso Claude): títulos con
  contraste ≥ 7:1, y solo mover y transparentar.
- [ ] F12 · temas animados 2: seis temas
- [ ] F13 · temas animados 3: seis temas, la pausa y la página de prueba
  - 04-12: **el piloto de F11 está hecho y fusionado** (#1429): el motor de los temas,
    «Quieto / Suave / Festivo» en «Mi cuenta» y Azul noche, en claro y en oscuro. Guía:
    `docs/TEMAS_ANIMADOS.md`. Falta mirarlo en el PC. En diciembre hay que abrir con
    `?festivo=off`, porque la Navidad va encima.
  - 04-12: **Océano, Índigo y Grafito hechos** (fusionado, #1433). La rejilla de Grafito
    queda tenue en claro (se distingue 7, y «se ve» pide 12): lo decide Yesid (P-292).
  - 04-12: **F12 hecho** (fusionado, #1434): Turquesa, Pino, Cielo, Cobalto, Lavanda y
    Uva, y las diez cabeceras miradas seguidas. Pino y Cielo quedan tenues en claro, como
    Grafito: lo decide Yesid (P-292).
  - 04-12: **F13 hecho: están los 16** (fusionado, #1435): Orquídea, Rosa, Café, Arena,
    Pizarra y Acero, el botón «Pausar el movimiento» y la página de prueba del equipo. En
    claro, Café, Arena y Acero casi no se ven con la regla estricta: hay una propuesta con
    números para que Yesid decida (P-292).
  - 07-12: **P-292 decidida** (Yesid: «sí, aplica la propuesta de P-292»; rama
    `opencode/temas-animados-p292`): el fondo que se mueve ya no cuenta la letra del color
    del tema. En claro se ven los siete que quedaban tenues (Café 22, Arena 24, Acero 14,
    Grafito 14, Pino 40, Cielo 30 y Pizarra 14), y las pestañas de la Bandeja y el mes de
    «Resumen del mes» llevan su fondo. Falta mirar los 16 en el PC.
- [ ] F14 · medición de cierre

**Fuera del plan, pedido por Yesid:**
- [ ] Radiografía de cartera (04-12-2026, `claude/bot-multifunctional-improvements-zhj4nw`).
  - Cinco miradas a todas las glosas en un Excel: los escritos por radicar con su riesgo,
    la plata escondida, los contratos, la mesa por entidad y los tiempos. Cada una usa una
    regla que el motor ya tiene. Solo lee la base.
  - Yesid, 04-12: «arranca de una vez con todas estas 5 y para mañana ya entregame todo
    listo».
  - Se corre con `tools\RADIOGRAFIA_DE_CARTERA.cmd` o con la ficha del Centro de robots.
  - Probada con datos de ensayo. Falta correrla en el PC con la base de verdad; con eso
    se marca.

---

## EL PLAN DE NORMATIVA (MG-36, desde el 01-12-2026)

Lo pidió Yesid el 01-12, en otro chat: «QUIERO QUE HAGAS UN PLAN COMPLETO Y QUE EL MOTOR
DE GLOSAS TENGA MUY BIEN CLARO ESTA NORMATIVA». El plan está en
`docs/PLAN_NORMATIVA_DEL_MOTOR.md`. No está en la fila del plan único: si va aparte o
entra en esa fila, y en qué puesto, lo decide Yesid.

- [ ] Fase 0 · verificar y corregir el catálogo de normas. Hecha y fusionada el 01-12
  (#1365), con la batería VERDE. Falta verla en pantalla en el PC: en la biblioteca de
  normas, la Circular 030 de 2013 sale en ámbar, «Suspendida».
- [ ] Fase 1 · fichas del nivel A, con sus artículos literales. Hecha y fusionada el 01-12
  (#1367), con la batería VERDE. Para verla en el PC: una glosa AU de 2026 trae los arts.
  8 y 9 de la Res. 2335 de 2023, con el «no podrá formular glosa».
  - Sus dos pendientes, hechos el 01-12, quedaron fusionados el 02-12 (#1369): el revisor
    lee el número con puntos del Decreto 780, y de la Ley 100 a la IA solo le llega el art.
    168. En el PC: una glosa AU sin urgencia ya no trae el art. 177.
- [ ] Fase 2 · mapa de defensa por familia de glosa. Las seis familias (TA, SO, AU, CO, CL y
  FA) y los plazos están en borrador desde el 02-12; la primera parte se fusionó (#1370). Los
  documentos para validar están listos; falta saber a quién se entregan (P-284). Lo que
  encontró en lo que el motor le dice a la IA espera a Jurídica (P-288 y P-290).
  - CO: los anexos 2 y 3 de la Res. 2765 de 2025 (procedimientos y laboratorio), como datos
    del motor. Se hicieron el 03-12 (tarea 54, P-301), con la batería VERDE, en el paquete
    del 03-12. Falta en el PC: una glosa CO0801 real, grabada en el juego dorado.
- [ ] Fase 3 · lo clínico
- [ ] Fase 4 · fichas cortas de los niveles B y C
- [ ] Fase 5 · la revisión mensual de vigencias

---

## LA AUDITORÍA DEL MOTOR (Yesid, 07-12-2026)

Yesid auditó el motor y mandó los hallazgos el 07-12: «bueno aparte de lo pendiente le
hice una auditoria a el motor y estos son los hallazgos que encontre». Diez hallazgos y un
plan en seis fases. El texto completo, con lo que comprobó Claude hallazgo por hallazgo,
está en `docs/AUDITORIA_DEL_MOTOR_07122026.md`. Va a la par de F14 (P-311, punto 1; lo
decidió Claude el 15-12-2026, por G-75): lo que se podía hacer sin el PC está hecho, y lo
que falta medir (4.2) se mide en el PC en la misma visita que F14.

- [x] Fase 0 · tapar y medir. Hecha el 07-12 (por G-71) y fusionada ese día (#1438): las
  dos rutas públicas ya no cuentan de más, la migración de emergencia responde 409 en
  SQLite, los tres documentos de mayo dicen que son históricos, y hay línea base de
  cobertura: las pruebas recorren el 89,5 % de `app/`
  (`docs/COBERTURA_LINEA_BASE_07122026.md`). Lo de los `except: pass` y los `open()` sin
  codificación ya estaba resuelto en `app/`.
- [x] Fase 1 · la red del dictamen. El «1.1 casos de oro» ya existe: el juego dorado, con
  347 papeles reales en cada batería.
  - 07-12, en la noche: **1.2 y 1.3 hechos** (con el «Sigue» de Yesid y G-71), en la rama
    `opencode/auditoria-fase-1`:
    - 1.2: el contrato de `analizar` (lo que entra y lo que sale) queda guardado en
      `tests/golden/contrato_de_analizar.json`, y una prueba falla si cambia. Comprueba
      también que cada campo que manda la pantalla lo reciba la ruta.
    - 1.3: el gate del contenedor mide la cobertura de `glosa_service.py` y sale ROJO si
      baja de su piso (87,3 %; medido el 07-12: 87,70 %, igual que la línea base). El del PC no la mide:
      lo decide Yesid (P-311).
  - Fusionada el 09-12 (#1445) (docs/AUDITORIA_DEL_MOTOR_07122026.md, sección 3b).
- [x] Fase 2 · partir `analizar` sin cambiar lo que hace. Solo después de la Fase 1.
  - 08-12: **etapa 1 hecha**, en la rama `opencode/auditoria-fase-2`: la entrada y la
    fecha del servicio (82 renglones) mudadas tal cual a `_leer_la_entrada`.
  - 08-12: **etapa 2 hecha**, en la rama `opencode/auditoria-fase-2-etapa-2`: la tarifa,
    la base SOAT, las fechas y las páginas radicadas (116 renglones) mudadas tal cual a
    `_preparar_tarifa_y_fechas`.
  - 08-12: **etapa 3 hecha**, en la rama `opencode/auditoria-fase-2-etapa-3`: los días
    hábiles, la extemporaneidad y lo aceptado en el texto (97 renglones) mudados tal cual
    a `_contar_los_dias`.
  - Las etapas 1, 2 y 3 se fusionaron el 09-12 (#1449, #1450 y #1452).
  - 10-12: **etapa 4 hecha**, en la rama `opencode/auditoria-fase-2-etapa-4`: la entidad,
    los ejemplos, los códigos, los subconceptos y el valor (260 renglones, entre la 2 y
    la 3) mudados tal cual a `_la_entidad_y_los_codigos`. La red notó los 11 daños de 11.
  - 10-12: **etapa 5 hecha**, en la rama `opencode/auditoria-fase-2-etapa-5`: el final de
    `analizar` (233 renglones: lo que bloquea, los avisos, el resultado, la memoria y el
    registro de uso) mudado tal cual a `_armar_el_resultado`. Las 26 pruebas que leen el
    código del análisis lo leen completo, con cada etapa en su sitio
    (`tests/el_analisis.py`): las de «esto ya no está» pasaban solas cuando el código se
    mudaba.
  - 10-12: **etapa 6 hecha**, en la rama `opencode/auditoria-fase-2-etapa-6`: las redes del
    final (1.310 renglones: los avisos sobre el escrito ya escrito y los retoques del texto
    final) mudadas tal cual a `_las_redes_del_final`.
  - 10-12: **etapa 7 hecha**, en la rama `opencode/auditoria-fase-2-etapa-7`: el `try` de
    la revisión de las citas (1.891 renglones) mudado tal cual a
    `_la_revision_de_las_citas`.
  - 10-12: **etapa 8 hecha**, en la rama `opencode/auditoria-fase-2-etapa-8`: el camino de
    la IA (la rama `else`, 4.076 renglones) mudado tal cual a `_el_camino_de_la_ia`.
  - 10-12: **etapa 9 hecha**, en la rama `opencode/auditoria-fase-2-etapa-9`: elegir el
    camino del escrito (708 renglones) mudado tal cual a `_elegir_el_camino`.
  - 10-12: **etapa 10 hecha**, en la rama `opencode/auditoria-fase-2-etapa-10`: escribir el
    escrito por el camino elegido (274 renglones) mudado tal cual a `_escribir_el_escrito`.
  - 10-12: **etapa 11 hecha**, en la rama `opencode/auditoria-fase-2-etapa-11`: lo de
    después de escribir (328 renglones) mudado tal cual a `_despues_de_escribir`.
  - 10-12: **etapa 12 hecha**, en la rama `opencode/auditoria-fase-2-etapa-12`: la
    confianza y el piloto (128 renglones) mudados tal cual a `_la_confianza_y_el_piloto`.
  - 10-12: **etapa 13 hecha**, en la rama `opencode/auditoria-fase-2-etapa-13`: lo que se
    sabe de la glosa (64 renglones) mudado tal cual a `_lo_que_se_sabe_de_la_glosa`.
  - 10-12: **etapa 14 hecha**, en la rama `opencode/auditoria-fase-2-etapa-14`: `analizar`
    queda como coordinador de 102 renglones: lo sabido en un dict y cada etapa con su tabla
    de entradas.
    - Hecha y probada: `analizar` es un coordinador de menos de 300 renglones, la meta de
      la sección 5 de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, secciones 3f,
      3g, 3i y de la 3j a la 3t).
    - Queda, de la sección 7 de la auditoría, «función más grande: menos de 300»: hoy es
      `_el_camino_de_la_ia`, con 4.152 renglones.
- [x] Fase 2b · que ninguna función del motor pase de 300 renglones, la señal de la sección
  7 de la auditoría («función más grande: menos de 300»). Mismo método de la Fase 2: tramos
  con nombre, movidos tal cual.
  - 11-12: **parte 1 hecha**, en la rama `opencode/auditoria-fase-2b-1`: las etapas 4, 6,
    7, 8, 9, 10 y 11 partidas por dentro en 49 tramos con nombre, movidos tal cual; el
    camino de la IA (de 4.152 a 267 renglones) y la revisión de las citas (de 1.984 a 181)
    quedan como coordinador; y la llamada a Groq y la del art. 168 bajan de 300 con tres
    textos fijos al módulo (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3u).
  - 11-12: **parte 2 hecha**, en la rama `opencode/auditoria-fase-2b-2`: el pedido a la IA
    (`build_user_prompt`, 1.999 renglones) queda como coordinador de diez tramos, en 133;
    lo común de los tramos pasa a `app/services/tramos.py`
    (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3v).
  - 11-12: **parte 3 hecha**, en la rama `opencode/auditoria-fase-2b-3`: las funciones
    grandes del resto de `app/` (los informes en Excel y PDF, el diagnóstico, guardar y
    responder, la revisión de las citas, los defectos críticos…), partidas en tramos con
    nombre, movidos tal cual; la prueba del tope mide ahora todo `app/`
    (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3w).
  - 11-12: **parte 4 hecha**, en la rama `opencode/auditoria-fase-2b-4`: 8 funciones más,
    partidas en tramos con nombre (`_procesar_filas_conceptos`, `_procesar_filas_hoja`,
    `_analizar_impl`, `lifespan`, `armar`, `_defectos_que_bloquean`,
    `_la_revision_del_escrito_de_la_ia`, `_portada_del_consolidado`); la herramienta parte
    ahora métodos y dentro de un `try` o de un ciclo, y se niega si un error a la mitad del
    tramo pudiera dejar algo distinto (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3x).
    - Ninguna función de `app/` pasa ya de 300 renglones (sección 3x).
  - Las cuatro partes se fusionaron el 14-12 (#1518, #1519, #1520 y #1521). La batería sobre
    `motor-glosas` del 15-12 (a43e3d68c) dio VERDE: 40.594 pruebas, cobertura 88,62 %.
- [ ] Fase 3 · la sesión y el navegador: CSP, vida del token y renovación, revocación al
  cambiar la clave, topes por costo. La vida del token ya la decidió Yesid: se quedan los
  480 minutos (P-311, (3), G-73).
  - 07-12 en la noche y 08-12: **hecha en parte**, en la rama `opencode/auditoria-fase-3`
    (sale de la de la Fase 1):
    - 3.3: cerrar sesión y cambiar la clave anulan los tokens de verdad, en todos los
      equipos (sin tocar los 480 minutos ni las llaves de integración);
    - 3.4: tope por minuto en las 13 rutas que llaman a la IA;
    - 3.1: el inventario de lo que las páginas traen en línea;
    - 3.2: la CSP en modo «solo avisar», apagada por defecto (`CSP_SOLO_AVISAR=1`).
    - Fusionada el 09-12 (#1446).
    - 11-12: **3.4 completa**, en la rama `opencode/auditoria-fase-3-4-exportaciones`
      (sección 3c): las 61 rutas que arman un Excel, un PDF, un ZIP o un CSV tienen tope por
      minuto, por persona (10, 30 o 60 según lo que arman; P-323, aprobado por Yesid el 13-12). El
      08-12 solo se habían puesto las de IA, y el plan pedía «IA y exportación».
    - Falta encender la CSP de verdad (mover los manejadores de `index.html`, semanas). La
      renovación del token no hace falta: los 480 minutos se quedan.
    - Cómo se enciende (lo decidió Claude el 15-12-2026, por G-75): sin un cambio grande de
      una vez. Cada pantalla de `index.html` que se toque por otra razón sale sin
      manejadores en línea. La CSP bloquea de verdad cuando una sesión de prueba en el PC
      con `CSP_SOLO_AVISAR=1` dé cero avisos de la página.
    - Se marca cuando se encienda la CSP
      (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3c).
- [ ] Fase 4 · los datos: Alembic como única vía, medir con datos reales, los N+1, y SQLite
  o PostgreSQL con esos números (con la regla de abajo, G-75).
  - 08-12: **4.1 hecha**, en la rama `opencode/auditoria-fase-4`: la migración base
    reproduce la base desde cero, una prueba compara las dos bases, los ALTER del
    arranque quedan congelados y el arranque sella la base del PC sin tocarla.
    - El caso real: el 10-12, `tools\COMPARAR_LA_BASE.cmd` en el PC, ya con el sellado,
      dijo «IGUAL AL MODELO».
    - 4.3, sin el PC: los diez listados que más llama la página no tienen N+1 (las mismas
      consultas con 10 glosas que con 40), y una prueba lo deja así.
    - 4.3, segunda parte (rama `opencode/auditoria-fase-4-3`, sección 3h): de 8 listados de
      conciliación, agenda y radicación, la lista de mesas preguntaba por cada mesa (42
      consultas con 40 mesas); ahora hace 3, con las mismas cifras. Los demás no crecían.
    - 4.1 y 4.3 se fusionaron el 09-12 (#1447 y #1451).
    - Faltan 4.2 y 4.4: necesitan el PC. La regla para 4.4 (lo decidió Claude el
      15-12-2026, por G-75, sobre lo que dijo Yesid el 09-12: «(4) con los números del PC»):
      se queda SQLite, salvo que con los datos de verdad la Bandeja, el tablero o la
      búsqueda tarden más de 2 segundos, o que el registro del motor muestre «database is
      locked». Si pasa algo de eso, se pasa a PostgreSQL.
    - Se marca cuando estén 4.2 y 4.4
      (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 3d).
- [ ] Fase 5 · orden, sin fecha de cierre.
  - 08-12: en la rama `opencode/auditoria-fase-5`, lo que no necesita el PC: contrato de
    respuesta en cuatro rutas de glosas, ninguna ruta tapa a otra (los prefijos
    repetidos no tapaban nada) y las «213 marcas» eran la palabra «TODO» del español.
    Fusionado el 09-12 (#1448).
    - Falta retirar la página vieja, pantalla por pantalla. La regla (lo decidió Claude el
      15-12-2026, por G-75): la decide el mapa de uso de 30 días (F8, `MAPA_DE_USO.cmd` en
      el PC). Se retira una pantalla vieja solo si en esos 30 días nadie la usó y la página
      nueva tiene la suya. Va una por PR, en borrador, y mientras tanto no se borra nada.
    - Sin fecha de cierre: no se marca (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección
      3e).

---

## QUÉ FALTA Y QUÉ ESTÁ BLOQUEADO (27-11-2026)

**La lista completa** sale de dos sitios:
- `python tools/juntar_pendientes.py` junta en un solo archivo los PENDIENTE de toda la
  bitácora, del más nuevo al más viejo. El 27-11 eran 478 archivos con pendiente.
- La sección 7 de `docs/DECISIONES_DEL_AUDITOR.md` tiene lo que espera una decisión de
  Yesid: 250 entradas el 27-11.

Lo de esta semana, con su fuente:

**Hecho el 03-12, en el PR de la rama `opencode/paquete-del-03-12-tarde`** (P-303)
- La página más liviana:
  - solo se baja el disfraz de la temporada;
  - las letras las sirve el motor, no Google Fonts.
- La espera tiene fin: las consultas de lectura se cortan a los 30 s, con «Reintentar».
  Mientras carga, sale el esqueleto de la bandeja.
- La landing:
  - se ve el foco del teclado;
  - el botón «Diagnóstico» sigue en la cabecera del celular;
  - la calculadora tiene tres veredictos, y el rótulo dice lo que calcula;
  - el menú del celular se cierra con Escape y al tocar fuera;
  - no se recarga sola;
  - el contacto se escribe en un solo sitio.
- El censo de botones sin sus tres puntos ciegos: 888 botones, ninguno roto.
- Falta verlo en el PC después de fusionar.

**Hecho el 03-12, en la rama `opencode/el-plazo-vivo`** (P-305)
- Los días que quedan se cuentan hoy en «Analizar», el panel de alertas, la cifra
  «pendientes», la campana y el correo de alertas. Antes salían de un número guardado:
  la misma factura decía «2 DÍAS» en la Bandeja y «Vence en 10 días» en «Analizar».
- El aviso de lo que está contra el reloj ya incluye la glosa vencida que tenía guardado
  un número alto.
- Quedan 152 sitios de tableros viejos, con un candado. Se revisan con el mapa de uso (F8).
- Falta verlo en el PC después de fusionar.

**Hecho el 03-12, en la rama `opencode/validar-con-los-dias-de-la-entidad`** (P-306)
- «🛡️ Validar» ya no avisa «extemporánea» de una glosa que llegó a tiempo: usa los días
  que tardó la entidad, con la regla del motor.
- «Mi día» de la página de siempre (el aviso rojo de críticas, la lista de chequeo, las
  sugerencias de orden, los avances rápidos y las observaciones) cuenta con los días de hoy.
- Del número guardado quedan 140 sitios, y ninguna pantalla los llama.
- Falta verlo en el PC después de fusionar.

**Hecho el 03-12, en la rama `opencode/pendientes-del-motor-del-03-12`** (P-308)
- Cinco defectos anotados entre el 24-11 y el 01-12, cada uno con su prueba:
  - el acta de SINAC ya no dice «$ 14» facturas;
  - el revisor de citas lee «del 2008», «No. 3047» y las normas en plural;
  - la versión corta de Salud Total no deja «FACTURADA POR.» ni pierde la petición;
  - «Mis glosas» no cuenta como pendiente lo ya radicado;
  - «Servicio objetado» no lleva el código que le cuelga la IA.
- Probado con casos armados a propósito. Falta verlo en el PC con un caso real.

**Hecho el 03-12, en la rama `opencode/analizar-todos-mas-rapido`** (P-309)
- «⚡ Analizar todos»: los soportes de la factura se leen una sola vez, y solo las hojas
  que se usan. Con un PDF armado de 300 hojas, de 24 segundos a 0,4, con el mismo texto.
- Cada análisis deja en el registro cuánto tardó cada parte, y
  `tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd` lo lee. Guía: `docs/TIEMPOS_DE_ANALIZAR.md`.
- 04-12: en el PC el registro solo traía 2 análisis, porque el motor lo borra al
  arrancar cuando pasa de 5 MB. El comando lee ahora también las grabaciones del motor,
  que guardan 120 días (rama `opencode/medir-con-las-grabaciones`).
- 04-12: «Re-analizar» deja su renglón de tiempos, y el comando dice por qué se pidió
  escribir otra vez y qué pasó con el mapa de folios.
- 04-12: la tarjeta «Dictamen ya generado» no ofrece «Marcar factura como RESPONDIDA» en
  una glosa ya radicada en la entidad. Falta verlo en el PC.
- 04-12: Yesid corrió el comando en el PC con las grabaciones del 01-12. En el lote de
  POSITIVA, cada análisis tardó 1 min 34 s: 19 s de escribir y 1 min 15 s de lo demás (el
  80 %). La IA escribió dos veces en el 85 % de los análisis del día. La tabla está en
  `docs/TIEMPOS_DE_ANALIZAR.md`.
- 04-12: el comando dice ahora por qué se pidió escribir otra vez (el nombre de la regla
  del motor), y cuánto de lo demás va con cada tipo de glosa y con el mapa de folios
  (rama `opencode/por-que-se-escribe-dos-veces`).
- 04-12, 1:15 p. m.: Yesid lo corrió. De 203 análisis reescritos, 154 fueron por
  `afirma_el_contrato_sin_fecha`: a la factura le faltó la fecha del servicio (la del
  RIPS) y el escrito afirmó el contrato. El mapa de folios no pesa. Qué hace el motor sin
  el RIPS es la pregunta P-185, que decide Yesid.
- 04-12: el comando dice a qué facturas les faltó la fecha y cómo quedaron los escritos
  reescritos. Con `--rips` abre el RIPS de esas facturas y dice por qué no dio la fecha,
  y lo busca también en el servidor de facturación electrónica, donde el análisis de
  glosas hoy no busca (rama `opencode/siifa-centavos-del-resumen`, con los centavos del
  RESUMEN de SIIFA).
- 04-12, tarde: **arreglado de raíz.** El análisis de la glosa lee el RIPS también del
  servidor de facturación electrónica (G-10, Yesid, 03-11), y de la carpeta de radicación
  prueba todos los `.json`. Con la fecha del RIPS ya no hay por qué pedir el segundo
  escrito. Rama `opencode/el-analisis-lee-el-rips-de-facturacion-electronica`.
- 07-12: Yesid lo corrió con `--rips` (el 01-12). POSITIVA y SALUD MÍA: su RIPS está en
  facturación electrónica, y el arreglo del 04-12 ya lo busca allá. El Dispensario: 148
  análisis llegaron sin número de factura, y sin él el motor no busca el RIPS; la
  medición dice ahora si el texto de la glosa la traía. Una factura escrita «HUS», sin
  número, ya cuenta como vacía (rama `opencode/medicion-sin-factura`).
- 07-12, segunda corrida (con el #1440): en ninguno de los 148 del Dispensario el texto
  nombraba la factura. El 07-12, a 35 análisis les faltó la fecha, todos sin número de
  factura (FAMISANAR 34). La medición dice ahora por dónde llegaron los que no traían
  factura y de dónde debía salir, cuenta la factura que va sola en la primera celda y
  dice cuántos pasaron por el quality gate (rama `opencode/medicion-gate-y-sin-factura`).
- 07-12, en la misma rama: **la fila del DGH trae su factura.** Con el campo vacío, la
  ruta usa la factura del concepto (el escogido en la lista o el de la fila del DGH
  pegada, con las reglas de PN-61) antes de buscar los soportes y el RIPS; antes solo al
  guardar el escrito. Sin comprobar en el PC que sea la causa de los 34 y los 148.
- Falta medir un lote con la versión de hoy (y volver a correr `--rips` con un día de
  después del 04-12). Siguen por escoger: varios a la vez y las tarifas sin IA. Y, con la
  medición nueva, ver si quedan análisis sin factura por otro camino.

**Hecho el 04-12, en la rama `opencode/por-vencer-desde-el-motor`** (P-310)
- `tools\POR_VENCER.cmd`, de solo lectura: lo vencido y lo que vence en los próximos días,
  solo lo del gestor que se le pida, con el escrito de cada factura (sin escrito, LISTO,
  NO LISTO) y por dónde se radica desde «Marcar radicada». Guía: `docs/POR_VENCER.md`.
- Cuenta lo mismo que Inicio y Vencimientos, y la respondida que falta radicar sale.
- La ventana de «Marcar radicada» abre sola el renglón donde se deja lo radicado a mano
  (la captura de la HUS0000568991).
- El mismo día se entregó el informe de pendientes, en Word con el membrete.
- 04-12, 11:15 a. m.: Yesid lo corrió en el PC. Tiene 4.401 glosas contra el reloj a su
  nombre, casi todas de COOSALUD (P-300), y sus 12 por vencer están sin contestar.
- 04-12: corregido con ese caso real (rama `opencode/plan-de-trabajo-04-12`): manda
  la fecha del motor y la de Cartera sale como margen (P-293); lo vencido se cuenta todo y
  sale por entidad; avisa cuando las dos fechas se llevan más de 3 días hábiles.
- 04-12, en la misma rama: `--factura`, que dice cómo está en el motor cada
  factura que se le escriba, aunque ya no corra. Sirve para las «sin constancia de
  radicación» del plan de trabajo del 04-12. En la misma rama, 25 guías dejaron de mandar
  a `C:\temp-notas`.
- Falta correr la versión corregida y `--factura` en el PC.

**Decidido por Yesid el 09-12-2026 (G-73), con el informe de decisiones pendientes**
- Ya no hay nada bloqueado esperando su palabra en esta lista: contestó los 196 puntos
  del informe del 09-12 (`docs/DECISIONES_DEL_AUDITOR.md`, G-73; cada punto de la
  sección 7 lleva al pie lo que decidió).
- Confirmados como quedaron: G-62, PN-90, PN-91 y PN-92; los estados viejos
  «OK_SIN_DIALOGO» y «TERMINADA_SIN_CARTEL» se quedan en la lista de éxitos.
- Lo que había que construir (cada uno con su prueba y en PR en borrador):
  - [x] P-295 · el gate sigue revisando y solo el caso difícil va a Claude (PN-44), con
    tope de US$ 50 al mes de Anthropic; la medición dice en qué glosa salió cada cita
    frenada (#1460, fusionado el 09-12).
  - [x] P-264 · no se manda nada a las entidades de la ficha hasta que Cartera revise sus
    direcciones (09-12, en el PR de G-73).
  - [x] P-262 · listar las 117 de PENDIENTES en Horus (solo lee) y cruzarlas con el motor
    (#1461, fusionado el 09-12).
  - [x] P-199 (4) · quitar el escritorio remoto y la llave de larga duración (#1458,
    fusionado el 09-12).
  - [x] P-39 · los datos del caso de NUEVA EPS en la prueba, por inventados (#1478,
    fusionado el 10-12).
  - [x] Grupo B: los 19 que no estaban aplicados (#1462, #1464, #1465 y #1467, fusionados
    el 09-12).
  - [x] Grupo R: de los 54, los 33 con obra (R1 a R8: #1470, #1473, #1474, #1482, #1483,
    #1484, #1485 y #1487, fusionados el 09-12 y el 10-12). Los otros 21 se quedan como están.
  - [x] Grupo E con obra: E1 (#1478), E2 (#1480), E3 (#1481), E5 (#1489) y E6 (#1488),
    fusionados el 10-12.
  - [ ] Grupo E, lote 4 (#1486, en borrador, VERDE con la base del 10-12): P-81, P-197,
    P-09, P-16, P-04, P-19 y P-172.
  - [ ] Lo que depende del PC o de Yesid: P-178 (F8, contar 30 días), P-185, P-210 y P-218
    (lecturas en el PC), y P-58, P-34 y P-273 (su palabra o su caso).
  - [ ] P-295, lo que mostró la medición del 10-12 (#1493, fusionado el 10-12): el freno del
    gate se decide con el texto final (también en «Refinar»; con «Corregir a mano» el
    recuadro sale siempre, #1496), el gate recibe la glosa (P-66) y la medición separa
    frenos, CUPS y avisos. Falta medir en el PC un día posterior al despliegue.
- Lo que espera a otros (grupo C, y P-44 y P-284): Contratación (FOMAG −15 % por escrito
  con el Acta 012, y los contratos nuevos de P-274), el abogado de SINAC y después
  Jurídica del HUS (P-285, P-288, P-290 y las demás de normas), Costos, Facturación,
  SANITAS y el área de Cartera.
- P-261 y P-273 · esperan su caso o la respuesta de quien sube a Salud Total.

**Hecho el 30-11, ya fusionado (#1315)**
- La malla del motor es la del 18-11-2026: COOSALUD subsidiado, COMPENSAR, NUEVA EPS,
  SALUD MÍA y el PPL ya no salen vencidos, y entran los contratos nuevos de la Policía,
  COLMENA, EVOLUZION y CLÍNICA REVIVIR. COOSALUD sale por el régimen del nombre.
- El TXT de Salud Total con un registro partido en dos renglones ya no deja una glosa
  sin respuesta ni un renglón dañado en el archivo.

**Hecho el 30-11, ya fusionado (#1318)**
- Salud Total desde la Bandeja (PN-90): «Marcar radicada» de SALUD TOTAL arma el
  archivo RTAGLOSA con lo contestado en la Bandeja, con la versión corta de 500 letras
  de cada grupo, y dice qué falta. Se sube con FileZilla.
- SANITAS desde la Bandeja (PN-91): «Marcar radicada» de SANITAS llena su Excel
  (`900006037.xlsx`) con ACEPTA, NO_ACEPTA y el escrito entero de cada grupo. Comprobado
  con el respondido de la HUS557819: 0 celdas distintas.

**Hecho el 30-11, en el PR de la rama `opencode/sanitas-correo-con-el-excel`** (falta fusionarlo)
- El correo de SANITAS es el del 03-11 (PN-92): las tres direcciones, su asunto y su
  texto. El motor pega el Excel lleno con lo de la Bandeja y el PDF con el GI por
  nombre, y guarda el Excel en la carpeta del GI.
- El Excel de SANITAS y el archivo de Salud Total no se llenan con un escrito NO LISTO
  (lo mostró la HUS0000570465).

**Falta hacer, sin bloqueo (30-11)**
- El robot de Salud Total desde la ventana: sube el archivo a `RESPUESTA_GLOSA`,
  comprueba que quedó y arma la evidencia y la carpeta del GI (PN-90; piloto y con la
  orden de Yesid).
- Probar el archivo de Salud Total con una notificación real y su factura contestada en
  la Bandeja.
- SANITAS: probar el correo con el Excel en el PC (primero «Enviar una prueba al
  buzón»), y el paquete de varias facturas del mismo GI con su Excel.
- El control del escrito: grabar en el juego dorado la HUS0000570465 (un párrafo de otra
  causal y un registro anestésico que no está en los soportes) y arreglar el freno.
- Los vencimientos que no cuadran (Bandeja «vence 30/11», Asistente «9 días»).
  → Arreglado el 02-12 (paquete F7 a F10). La ficha de la Bandeja dice «vence» con la
  misma cuenta de los días, como Vencimientos (PN-23); el VENCE del libro sale aparte,
  «Cartera: …». Falta verlo en el PC.

**Bloqueado: espera algo fuera del motor**
- Que Yesid cambie la clave de Horus (bitácora del 27-11, 15:42).
- Mirar en el PC (el plan del fin de semana ya está fusionado, #1308) que no salgan el
  aviso de la clave de IA, el de dos motores al reiniciar ni el del vigía con trabadas
  viejas.

**Hecho el 28-11, ya fusionado (#1309)**
- Los botones «Sí quedó» y «No quedó» en la ventana de «Marcar radicada» (G-63).
- 52 errores callados más revisados: los de los robots de la ventana, el estado de las
  glosas, la plata y lo que se radica.
- La guía de uso 1.4, en texto y en Word.
- DAN azul noche con los ojos ámbar y 17 temas de color en «Mi cuenta» (PN-88).

**Hecho el 28-11, ya fusionado (#1310)**
- Los 87 errores callados de `tools/` que tocaban radicación, estado o plata: 20 avisan
  y 67 llevan su razón. Ya no queda ninguno de esas tres clases sin revisar.
- La auditoría del 27-11 (#1307), que chocaba con lo fusionado: viene en este PR.
- F1: `app/main.py` partido en `app/arranque/`, sin cambiar lo que hace (de 2.438 a 164
  renglones; comprobado contra el motor de antes).
- El contador de las copias viejas de la caja de conceptos, solo leyendo
  (`tools/copias_de_la_caja_de_conceptos.py`).
- Los 253 errores callados que quedaban: 40 avisan y 213 llevan su razón. La guardia
  queda en cero: su lista de los conocidos está vacía, y un error callado nuevo sin su
  razón hace fallar la batería.

**Hecho el 28-11, ya fusionado (#1312)**
- «Corregir a mano» también corrige el fundamento normativo, que va al PDF; «Por qué
  este veredicto» dice que el escrito cambió; y dos ayudas (el escrito pegado en
  «Refinar» y el aviso rojo que se borra al escribir).
- El PDF radicable sin hojas casi en blanco: ni el renglón de los correos ni la firma
  quedan solos, y la carátula no se pasa a otra hoja con un renglón (P-269).

**Hecho el 30-11, ya fusionado (#1313) y corrido en el PC**
- P-267 resuelta (PN-89): el contador de las copias viejas de la caja de conceptos
  también las oculta, sin volver a analizar, con `--piloto`, `--arreglar` y `--deshacer`
  (`tools/copias_de_la_caja_de_conceptos.py`). En el PC dejaron de contarse aparte 168
  copias ($ 158.955.515) de 84 conceptos, y quedan a la vista 56 ($ 107.453.236).

**Falta hacer, sin bloqueo**
- El próximo piloto del robot de FOMAG, con otra factura de PENDIENTES (P-262).

---

## MÓDULOS

### 1. Motor de Glosas — aplicación web
- **Estado:** Activo · **Prioridad:** Crítica
- **Entrada:** `app/main.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** FastAPI · SQLite (`data/motorglosas.db`) · `static/index.html`
- **Próximo objetivo:** ninguno propio; sostiene el objetivo actual del proyecto
- **Riesgo:** una sola pantalla (`static/index.html`) concentra toda la interfaz

### 2. Dictamen con IA
- **Estado:** Activo · **Prioridad:** Crítica
- **Entrada:** `app/services/glosa_service.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** `glosa_ia_prompts.py` · Groq (primario) · Anthropic (respaldo)
- **Próximo objetivo:** validar en el motor del hospital las correcciones OT-001 a OT-022
- **Riesgo:** ninguno conocido sin verificar; 22 redes deterministas vigilan lo que afirma

### 3. Quality Gate — verificación del dictamen
- **Estado:** Experimental · **Prioridad:** Media
- **Entrada:** `app/services/quality_gate/orchestrator.py`
- **Responsable:** PENDIENTE DE VALIDAR
- **Dependencias:** `post_validator.py` · `citation_verifier.py` · `quality_gate_adapter.py`
- **Próximo objetivo:** decidir si se enciende (`QUALITY_GATE_ENABLED`)
- **Riesgo:** está apagado por defecto, así que sus guardas hoy no protegen nada

### 4. Pre-auditoría SINAC
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `app/api/routers/preauditoria.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** módulo 1 · base de datos · Excel de fuentes
- **Próximo objetivo:** decidir si el buscador lento de la pestaña Fuentes molesta en el día a día
- **Riesgo:** el buscador recorre 189.452 filas en cada consulta

### 5. Glosas ADRES — pantalla web
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `app/api/routers/glosas_adres.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** módulo 1 · `tools/preauditar_glosas_adres.py`
- **Próximo objetivo:** piloto con un gestor real (paquete 31068, 5 facturas)
- **Riesgo:** nunca se ha usado con un gestor real

### 6. Conciliación y acta
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `app/api/routers/conciliacion.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** módulo 1 · módulo 16 · plantilla de acta
- **Próximo objetivo:** firmar el acta de las 147 facturas
- **Riesgo:** bloqueado por la cuenta contable y por la discrepancia del aceptado

### 7. Contratos, cláusulas y tarifas
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `app/api/routers/contratos.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** `extractor_clausulas_contrato.py` · `tarifa_lookup_service.py` · base de datos
- **Próximo objetivo:** cargar las cláusulas de los contratos que todavía no tienen PDF
- **Riesgo:** ninguno conocido — 29 cláusulas y 6.655 tarifas de FAMISANAR cargadas y comprobadas en el motor (13-08)

### 8. Gobierno de IA y Diagnóstico
- **Estado:** Activo · **Prioridad:** Media
- **Entrada:** `app/api/routers/diagnostico.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** módulo 1 · `ia_status.py` · `motor_proceso.py`
- **Próximo objetivo:** PENDIENTE DE VALIDAR
- **Riesgo:** ninguno conocido

### 9. Agente local de lotes y bots
- **Estado:** Activo · **Prioridad:** Media
- **Entrada:** `tools/agente_lotes.py`
- **Responsable:** PENDIENTE DE VALIDAR
- **Dependencias:** módulo 1 · token `AGENTE_LOTES_TOKEN` · `tools/agente_bots_hus.py`
- **Próximo objetivo:** PENDIENTE DE VALIDAR
- **Riesgo:** si el token queda vacío, los endpoints del agente devuelven 503

### 10. Bot SIMED — Dispensario Médico
- **Estado:** Activo · **Prioridad:** Crítica
- **Entrada:** `tools/responder_glosas_simed.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** Playwright · credenciales SIMED · `tools/cargar_soportes_simed.py`
- **Próximo objetivo:** cargar las 23 pendientes (piloto con HUS0000513796 y luego la corrida completa)
- **Riesgo:** el portal acepta notas con CUV inválido y quedan mal radicadas

### 11. Bot COOSALUD
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `tools/responder_glosas_coosalud.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** Playwright · credenciales vco.ctamedicas.com · Excel consolidado
- **Próximo objetivo:** correr la pertinencia fusionada (37 facturas / 5.736 glosas) y cerrar los lotes 06, 07 y 08
- **En el motor (CO-32, 03-12-2026):** el paquete se sube en «Subir Excel» y de ahí salen VCO, los OBJECIONES, el MASIVO, el GI y la copia en el PC (`app/services/paquete_coosalud.py`). Falta el primer paquete real (mandamiento 12).
- **Riesgo:** quedan lotes sin confirmar resultado (02, 06, 07, 08)

### 12. Bot SIIFA — Ministerio de Salud
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `tools/responder_glosas_siifa.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** `tools/siifa_client.py` · API oficial de interoperabilidad · credenciales SIIFA
- **Próximo objetivo:** piloto de 1 glosa y cargue de las 1.082 respuestas reales del hospital
- **Riesgo:** 1.497 respuestas redactadas por el motor siguen sin revisar y la glosa sin responder se entiende aceptada

### 13. Bot Dinámica Gerencial (DGH)
- **Estado:** Activo · **Prioridad:** Media
- **Entrada:** `tools/responder_glosas_dgh.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** programa de escritorio DGH · `tools/login_dg.py` · red del hospital
- **Próximo objetivo:** PENDIENTE DE VALIDAR
- **Riesgo:** PENDIENTE DE VALIDAR

### 14. Bots de portales secundarios (FOMAG, Mutual Ser)
- **Estado:** Activo · **Prioridad:** Baja
- **Entrada:** `tools/responder_glosas_fomag.py`
- **Responsable:** PENDIENTE DE VALIDAR
- **Dependencias:** Playwright · credenciales del portal · `tools/responder_glosas_mutual_ser.py`
- **Próximo objetivo:** PENDIENTE DE VALIDAR
- **Riesgo:** sin uso registrado desde su entrega

### 15. Validador FURIPS (escritorio)
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `tools/adres/validar_furips.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** Circular 022/2023 · RIPS y XML DIAN · OCR para PDF escaneados
- **Próximo objetivo:** copiar el paquete completo al servidor y correr la v2.1 del bot DE4401
- **Riesgo:** ninguno conocido

### 16. Validador ADRES (web) — ahora también dentro del portal
- **Estado:** Activo · **Prioridad:** Media
- **Entrada:** `app/api/routers/validador_adres.py` (portal) · `validador-adres/app.py` (aparte)
- **Responsable:** Yesid (dueño)
- **Dependencias:** módulo 15 · `app/services/validador_adres_service.py` (código común) · rol AUDITOR
- **Próximo objetivo:** probarlo en el portal con un paquete real y comparar el Excel contra el de la app del puerto 8010
- **Riesgo:** ninguno conocido — la pantalla quedó el 13-08; falta probarla con un paquete real

### 17. Conciliación del Dispensario (cadena de escritorio)
- **Estado:** Activo · **Prioridad:** Alta
- **Entrada:** `tools/piloto_conciliacion_dispensario.py`
- **Responsable:** Yesid (dueño)
- **Dependencias:** `indexar_soportes_dispensario.py` · `motor_evidencia_dispensario.py` · `motor_decision_dispensario.py`
- **Próximo objetivo:** cerrar el listado de las 147 facturas para la mesa
- **Riesgo:** 29 facturas con diferencia entre el valor glosado del lote y el de cartera

### 18. Servidor y túnel local (motor en línea)
- **Estado:** Activo · **Prioridad:** Crítica
- **Entrada:** `tools/servidor_motor_local.cmd`
- **Responsable:** Yesid (dueño)
- **Dependencias:** `tools/tunel_motor_local.cmd` · Cloudflare Tunnel · PC de cartera
- **Próximo objetivo:** medir en el PC, ya desplegado, que no se acaban las conexiones (la lectura de `[LENTITUD]` y `[CONEXIONES]` del 18-12-2026)
- [x] 18-12-2026 — el motor no hace fila: 40 conexiones a la base (eran 15) y 100 puestos para atender (eran 40); la campanita y Pre-auditoría cuentan una vez y guardan; la página y la versión salen de memoria; 13 rutas pesadas dejan libre al despachador; el vigía anota toda trabada de 5 s o más con su renglón (`tests/test_core/test_el_motor_no_hace_fila.py`; falta medirlo en el PC)
- **Riesgo:** el hospital bloquea UDP, el túnel solo funciona con `--protocol http2`

### 19. Agente de IA de la bandeja (desde el 17-12-2026, G-80)
- **Estado:** Fases 0 a 7 hechas y probadas en el contenedor (la 6 ya corrió un lote real en el PC) · **Prioridad:** Alta
- **Entrada:** `app/services/agente/orquestador.py` (fachada: `app/services/agente_bandeja.py`; rutas: `POST /agente/bandeja/siguiente`, `POST /agente/bandeja/preparar/{id}`, `GET /agente/trabajos/{id}`, `GET /agente/trabajos/{id}/evidencias` y, desde la Fase 4, `…/aprobacion`, `…/aprobar`, `…/liberar`, `…/rechazar`, `…/preparar-radicacion`, `…/radicar` y `…/seguimiento`; desde la Fase 5, la pantalla `static/v2/v2-agente.js`, `GET /agente/trabajos`, `…/diferencias` y `…/metricas`; desde la Fase 6, `/agente/lotes-por-entidad`: armar, `…/entidades`, el tablero, `…/preparar`, `…/detener`, `…/cancelar` y `…/enviar`)
- **Responsable:** Yesid (dueño)
- **Dependencias:** módulos 1 y 2 · índice de soportes · tablas `agente_trabajos`, `agente_pasos`, `agente_evidencias`, `agente_aprobaciones` y `agente_lotes_por_entidad`
- **Plan:** `docs/PLAN_AGENTE_BANDEJA.md`; prueba en el PC: `docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md`
- [x] Fase 0 — el piloto endurecido: los once hallazgos de la auditoría del piloto (A1 a A11), el modo borrador del re-análisis, la tabla de trabajos (`tests/test_services/test_agente_fase0_auditoria.py`)
- [x] Fase 1 — núcleo del agente: herramientas de lectura, planificador, ejecutor, evidencia, resultado para Cartera y consulta del trabajo (`tests/test_services/test_agente_fase1_nucleo.py`; falta la prueba con una glosa real en el PC)
- [x] Fase 2 — procedencia y argumentos: plazo (MG-30), contrato de la malla, tarifa, normas vigentes, precedentes y citas inventadas; nunca acepta (MG-25) (`tests/test_services/test_agente_fase2_procedencia.py`; falta la prueba con una glosa real en el PC)
- [x] Fase 3 — verificador (bloqueos y advertencias, MG-25 en el guardado) y cuestionario de faltantes con `responder-faltantes` (`tests/test_services/test_agente_fase3_verificador.py`; sin reparaciones automáticas hasta que Yesid decida el gasto)
- [x] Fase 4 — aprobación humana con token de un solo uso (10 min, atado a la huella del escrito), liberar y rechazar con los clics de siempre, preparar la radicación (lista de chequeo y PDF) y radicar solo en modo completo con el robot de «Marcar radicada»; si no, `no_disponible` con el paso a mano (`tests/test_services/test_agente_fase4_aprobacion.py`; falta la prueba con una glosa real en el PC)
- [x] Fase 5 — la pantalla «Agente de IA» en la página nueva (lanzar, ver, contestar, aprobar, rechazar, preparar y radicar sin consola), la lista de trabajos de cada quien, las diferencias entre el borrador del agente y el escrito de ahora, y las métricas sin datos de pacientes con la comparación contra el trabajo a mano (`tests/test_services/test_agente_fase5_pantalla.py`; falta usarla con glosas reales en el PC)
- [x] Fase 6 — responder una entidad completa (G-81): el gestor escoge la entidad y sube el Excel que mandó (SANITAS), el agente prepara por detrás las glosas sin escrito (dice antes lo que cuesta y sigue donde iba si se corta) y un clic con el GI envía el correo con el Excel lleno y un PDF por factura, deja radicado y baja el ZIP del GI; manda exactamente lo que el gestor vio; en la barra de las pantallas de siempre, el botón «Responder una entidad completa» en lugar del robot de «Lo urgente de hoy» (`tests/test_services/test_agente_fase6_lote_por_entidad.py`). Primer lote real el 18-12-2026: Dispensario, 13 glosas en 8 min 22 s; 4 LISTO, 8 NO LISTO por frenos del motor y 1 frenada por el agente
- [x] Lo que salió en ese lote: la ventana de aprobación dice el motivo del NO LISTO en palabras (el trabajo guarda solo la cuenta, A4) y las horas salen con su zona (`tests/test_services/test_agente_lo_que_salio_en_el_primer_lote.py`)
- [x] El revisor de folios ya no toma la fecha por folio («PÁG. 1, 9/09/2026» no cita el folio 9; era lo único que frenaba la HUS0000571992 y hacía reescribir a la IA), el folio va con todas sus cifras y lo leído reconoce «Folio: 369» y «FOLIO N° 369» (`tests/test_services/test_el_folio_no_es_la_fecha.py`; falta mirar el #5 en sus PDF)
- [x] Fase 7 — lo que faltaba del prompt maestro: el tono se configura (`AGENTE_TONO`; el agente siempre defiende, MG-25), la clave de idempotencia (`Idempotency-Key`: el mismo pedido devuelve el mismo trabajo), `POST /agente/glosas/{id}/analizar`, los tokens de la IA de cada paso (Claude y Groq) y el redactor recibe lo que el agente comprobó, del argumento más fuerte al más débil (`tests/test_services/test_agente_fase7.py`)
- **Riesgo:** solo, nunca envía, radica ni deja nada RESPONDIDA (el lote por entidad envía con el clic del gestor); si el servidor de soportes no contesta, no llama a la IA

---

## OBJETIVO ACTUAL DEL PROYECTO (13-08-2026, sin revisar)

✔ **Validar en el motor del hospital las 33 correcciones (OT-001 a OT-033) con la tanda de glosas de prueba y con la notificación real de Salud Total.**

---

## PRÓXIMAS TAREAS (13-08-2026, sin revisar)

1. **Reiniciar el motor y repetir las glosas de prueba** — confirmar que en el arranque aparece `[SEED-CLAUSULAS]` y que los dictámenes salen sin los hechos inventados.
2. **Regenerar la respuesta de Salud Total desde el portal** con la fecha de recepción de la factura, y comprobar radicado completo, valor glosado real y sigla del motivo. El `RTAGLOSA_..._13082026.csv` viejo no se radica.
3. ~~**Cargar las 6.655 tarifas de FAMISANAR**~~ — **HECHO y COMPROBADO el 13-08:** 6.655 cargadas, con las 4.586 de UVB bien rotuladas como «UVB POR GRUPOS». El motor ya defiende las glosas TA de FAMISANAR con el valor pactado y no con SOAT pleno.
4. **Probar en el motor del hospital todo lo de OT-023 a OT-037** — está probado en el repositorio, pero solo la pantalla de Salud Total se ha visto correr allá.
5. **Cargar el PDF de los contratos que no tienen cláusulas** — hoy solo 11 pagadores tienen cláusulas base.

## BLOQUEANTES (13-08-2026, sin revisar)

1. **Cuenta contable del acta** — es el único campo del acta de las 147 facturas que no existe en ninguna base disponible. Depende de contabilidad/DGH.
2. **Discrepancia del aceptado** — el lote dice $0 y cartera registra $1.758.956 en 8 facturas. Sin resolverlo no se firma el acta.
3. **CUV rechazados** — SISTEMAS no ha corregido el RIPS de las 3 facturas con RVC086 ni reejecutado la validación de las otras 6. Sin eso no se radican en SIMED.
4. **Faltan 2 PDF del DIAN** — HUS413266 (radicado 492346) y HUS417459 (radicado 521665). Sin el PDF no se arman las carpetas.
5. ~~**Propuesta tarifaria 2026 de FAMISANAR sin firmar**~~ — **resuelto el 13-08:** Yesid subió el contrato firmado (219 páginas, vigencia 15/04/2026 a 14/04/2027) con sus anexos 3.0/3.1/3.2. Sus cláusulas ya están cargadas; falta cargar las 6.655 tarifas como pactadas (tarea 3).

---

## REGLAS DEL PROYECTO

1. No modificar código estable sin una razón técnica demostrable.
2. Un solo objetivo a la vez.
3. Cambio mínimo: se elige la solución que toque menos archivos.
4. No crear módulos duplicados: primero revisar si ya existe.
5. Nunca commitear usuarios ni contraseñas.
6. Nunca incluir el identificador del modelo en commits, PR ni código.
7. Antes de un cargue masivo con un robot, piloto de 1 factura.
8. Validar el CUV antes de cargar notas crédito al SIMED.
9. No confundir plataformas: COOSALUD, SIMED y DGH son sistemas distintos.
10. Toda entrega pasa la suite completa de pruebas antes del push.
