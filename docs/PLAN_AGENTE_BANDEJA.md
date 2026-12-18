# Plan del piloto: agente de bandeja

## Objetivo

Pasar el motor de ejecutar solo reglas fijas a un agente de IA enfocado en
salud, aprovechando el conocimiento que ya tiene el motor. El primer piloto
es acotado:

> Tomar una glosa abierta de la bandeja, revisar los soportes de su factura y
> dejar la respuesta escrita lista para revisión humana.

El agente no envía correos, no radica respuestas y no marca glosas como
respondidas. La decisión final siempre queda en manos de una persona.

## Punto de partida

El motor ya tiene las piezas necesarias:

- **Análisis completo con IA:** `app/api/routers/analizar.py` y
  `app/api/routers/glosas.py` (`_reanalizar_impl`) leen los soportes del
  servidor, usan contratos, tarifas, normas, precedentes y verifican el escrito.
- **Revisión de soportes:** `bandeja_glosas.soportes_de_la_glosa` lista los
  documentos de la factura, cuáles exige la causal y cuáles no se han podido
  leer.
- **Borradores para revisión humana:** `auto_pilot_worker` ya define el estado
  `PENDIENTE_APROBACION_HUMANA` y la bitácora inmutable
  `AutoPilotBitacoraRecord`. La máquina nunca escribe `RESPONDIDA`.
- **Herramientas del asistente:** `asistente_maestro.py` ya expone consultas de
  soportes, expediente, normas, contratos y tarifas.

El piloto no reemplaza nada de eso: lo orquesta de forma controlada.

## Qué se construye en esta primera entrega

1. Servicio `app/services/agente_bandeja.py`:
   - `tomar_de_la_bandeja`: elige la siguiente glosa abierta de la bandeja del
     usuario, sin las que ya están esperando aprobación humana y sin las que ya
     tienen decisión de la entidad.
   - `revisar_soportes`: resume cuántos soportes hay, cuántos exige la causal,
     cuántos cita el escrito y si el índice de soportes está a medio construir.
   - `preparar_glosa`: ejecuta el análisis completo del motor sobre esa misma
     glosa, revisa los soportes, verifica que el escrito sea real y deja la
     glosa en `PENDIENTE_APROBACION_HUMANA` con una nota clara.
2. Rutas nuevas en `app/api/routers/agente_bandeja.py`:
   - `POST /agente/bandeja/siguiente`: toma la siguiente glosa y la prepara.
   - `POST /agente/bandeja/preparar/{glosa_id}`: prepara una glosa específica.
   - Las dos corren siempre por detrás (trabajo pesado): contestan `202` con
     `trabajo_id` y el resultado se recoge con `GET /por-detras/{trabajo_id}`
     y `GET /por-detras/{trabajo_id}/respuesta`. Así el túnel no corta el
     análisis con IA real.
3. Registro en la bitácora de decisiones del piloto y en la auditoría:
   - quién lo corrió, qué glosa, qué soportes revisó, qué modelo escribió y si
     quedó lista o no;
   - nunca se guardan nombres de pacientes en la bitácora.

## Reglas de seguridad del piloto

- El agente solo puede dejar la glosa en `PENDIENTE_APROBACION_HUMANA`.
- Nunca escribe `RESPONDIDA`, `ENVIADA` ni radica ante la EPS.
- No envía correos.
- No corre si el índice de soportes está a medio construir.
- Si el análisis no produce un escrito real (por ejemplo, solo un letrero de
  «requiere soportes»), no la deja en aprobación humana: informa el motivo.
- No toca glosas cerradas ni glosas con decisión de la entidad.
- Todo fallo se registra y deja la glosa como estaba.

## Flujo del piloto

1. Tomar una glosa abierta de la bandeja del usuario.
2. Revisar los soportes de la factura en el índice del motor.
3. Rehacer el escrito con el mismo motor completo de «Analizar glosa»,
   incluyendo la lectura de soportes.
4. Verificar que el escrito sea real y haya quedado calificado.
5. Dejar la glosa en la bandeja de aprobación humana, con el escrito y el
   resumen de lo revisado.
6. Mostrar en la respuesta los pasos y el motivo si no quedó lista.

## Cómo se mide

- Una glosa de prueba en la bandeja termina en la lista de borradores para
  aprobación humana.
- El escrito quedó generado y calificado por el motor.
- La bitácora muestra la decisión con el actor, el modelo y los soportes.
- La glosa no queda marcada como respondida ni se envía nada.
- El reporte de la respuesta dice cuántos soportes había, cuántos se leyeron y
  qué avisos dio el motor.

## Fase 0: el piloto endurecido (17-12-2026)

La auditoría del piloto (17-12-2026, `Auditoria_Piloto_Agente_Bandeja_2026-12-17`)
encontró once fallas, de la A1 a la A11. El prompt maestro del agente
(`PROMPT_AGENTE_IA_MOTOR`, sección 22) pide cerrarlas antes de usar el piloto
con más glosas. Lo que cambió:

- **El piloto vive en `app/services/agente/`.** `agente_bandeja.py` queda como
  fachada, con los mismos nombres. El caso de uso está en `orquestador.py`; el
  retrato de la glosa, en `huella.py`; la tabla de trabajos y la bitácora, en
  `repositorio.py`; los estados del trabajo, en `estado.py`.
- **A1. Modo borrador del re-análisis.** `_reanalizar_impl(...,
  modo_borrador=True)` deja el escrito en la fila sin guardar, sin RESPONDIDA,
  sin versión y sin auditoría. El agente guarda todo en un solo commit o
  descarta todo. Si el motor no deja un escrito real, o si algo falla, la
  glosa queda exactamente como estaba.
- **A2. Nadie se pisa.** Antes de guardar, el agente toma la fila para
  escribir y la compara con el retrato que tomó al empezar. Si una persona la
  cambió mientras corría la IA, no guarda nada (`cambio_durante_el_analisis`).
- **A3. Sin expediente no hay IA.** `soportes_de` dice en qué está el índice
  (`estado_indice`). Si no está `listo`, o la factura no tiene soportes, el
  agente no llama a la IA.
- **A4. La calificación a la vista.** Un borrador `NO_LISTO` queda para
  revisión, pero la nota, la bitácora (riesgo alto) y la respuesta lo dicen.
- **A5.** El código de respuesta ya no cuenta como «decisión de la entidad».
- **A6.** El servicio carga la glosa por su id y mira de quién es.
- **A7.** Los registros dicen el tipo de error, no su texto, porque el texto
  puede traer rutas o nombres de archivo.
- **A8.** La bitácora guarda siempre un JSON válido.
- **A9.** El flujo se compara sin mayúsculas ni espacios.
- **A10. Un trabajo por glosa, también entre procesos.** La tabla
  `agente_trabajos` tiene un índice único parcial: una sola fila activa por
  glosa. `/siguiente` pasa a la siguiente glosa si otra ya está tomada. Un
  trabajo caído se cierra solo a los 45 minutos.
- **A11.** Se quitó el parámetro que sobraba en las rutas; lo del cupo de IA
  quedó explicado en el módulo de rutas.
- **Sin gastar IA dos veces seguidas en la misma glosa** (lo propuso Claude).
  Como ahora la glosa queda intacta cuando el motor no escribe, `/siguiente` la
  volvería a tomar de primera. Una glosa que terminó sin escrito real o sin
  soportes espera 24 horas (`HORAS_DE_ESPERA`) antes de volver a salir en
  `/siguiente`; pedida por su número, no espera.

Las pruebas están en `tests/test_services/test_agente_fase0_auditoria.py`, una
o más por hallazgo.

## Fase 1: el núcleo del agente (17-12-2026)

El agente trabaja por pasos; cada paso es una herramienta del registro
(`app/services/agente/herramientas.py`) y lo corre el ejecutor (`ejecutor.py`):

| Paso | Herramienta | Efecto |
|---|---|---|
| 1 | `leer_glosa` | lectura |
| 2 | `leer_factura` | lectura |
| 3 | `analizar_motivo_eps` | lectura |
| 4 | `revisar_soportes` | lectura |
| 5 | `redactar_dictamen` (re-análisis en modo borrador) | borrador |
| 6 | `validar_dictamen` | lectura |
| 7 | `guardar_borrador` | escritura (la única) |

- **El plan** (`planificador.py`) sale sin IA: si faltan el código de causal, el
  texto de la entidad o el valor, el trabajo termina en `datos_insuficientes` sin
  llamar a la IA. Dice qué soporte pide la causal y si el índice lo tiene.
- **La evidencia** (`evidencia.py`, tabla `agente_evidencias`): lo que objeta la
  entidad, si los conceptos cuadran con la glosa, los documentos de la factura y
  lo que cita el escrito, con página. Nunca el paciente ni nombres de archivo.
- **Los pasos** (tabla `agente_pasos`): herramienta, huella y resumen de los
  argumentos, resumen de lo que salió, estado, duración y tipo de error.
- **El resultado para Cartera** (`informe.py`): la respuesta de «preparar» trae
  `resultado` (`ResultadoAgente`, sección 13 del prompt maestro) con resumen,
  faltantes, evidencia, verificación, pasos y qué sigue. Siempre dice «No se envió
  ni se radicó nada».
- **Consultar un trabajo después:** `GET /agente/trabajos/{id}` y
  `GET /agente/trabajos/{id}/evidencias` (`consulta.py`). Los ve el gestor de la
  glosa y coordinación.

Pruebas: `tests/test_services/test_agente_fase1_nucleo.py` y
`tests/test_api/test_agente_trabajos.py`.

## Fase 2: la procedencia y los argumentos (17-12-2026)

Antes de llamar a la IA, el agente examina la glosa punto por punto (sección 9
del prompt maestro), sin IA:

| Criterio | Herramienta | De dónde sale |
|---|---|---|
| Oportunidad | `revisar_oportunidad` | días hábiles entre la radicación y la glosa (límite 20); nunca a aseguradoras ni ARL (MG-30) |
| Contractual | `buscar_contrato` | la malla de contratación, para ESE pagador y esa fecha |
| Tarifa | `buscar_tarifa` | solo en TA: la tarifa pactada u oficial del motor |
| Normas | `buscar_normativa` | las de la causal, con su estado; la derogada no sirve |
| Precedentes | `buscar_precedente` | qué decidió la entidad en glosas de la misma familia (solo de apoyo) |
| Citas del borrador | `verificar_citas` | artículos que no existen (después de la IA) |

Con eso dice la **procedencia** (`procedencia.py`): improcedente (glosa tarde, o
lo facturado es lo pactado), la entidad podría tener razón en una parte (tarifa
distinta a la pactada: se dice la cifra, **no se acepta nada**, MG-25), faltan
soportes, o la tiene que juzgar el auditor. Nunca dice «procedente total».

Los **argumentos** (`argumentos.py`) van ordenados por fuerza, cada uno con su
prueba (posición en la evidencia), lo que diría la entidad y cómo se le
responde. La fecha de la atención no está en la glosa: contrato, normas y tarifa
se miran a la radicación de la factura, y el resultado lo dice.

Pruebas: `tests/test_services/test_agente_fase2_procedencia.py` (incluye norma
derogada, contrato ajeno y cita inventada).

## Fase 3: el verificador y el cuestionario de faltantes (17-12-2026)

- **El verificador** (`verificador.py`) mira el borrador antes de guardarlo, sin
  IA. **Bloquea** (el borrador queda en la bandeja de aprobación para corregirlo,
  pero no se puede liberar): la calificación NO LISTO del motor, un artículo que
  no existe, el valor objetado mal dicho y un borrador que acepta plata.
  **Advierte**: cifras que no salen de la glosa, un número de documento o de
  teléfono, y un escrito sin citas con página en causales que se prueban con la
  historia clínica. La nota del flujo empieza por «NO LIBERAR TODAVÍA» cuando hay
  bloqueos, y el resultado dice `borrador_listo = false`.
- **MG-25 en el guardado:** si el borrador trae más plata aceptada que la que
  había, el agente deja la de antes.
- **El cuestionario:** lo que falta sale numerado (primero lo que bloquea). El
  auditor lo contesta en `POST /agente/trabajos/{id}/responder-faltantes` (corre
  por detrás): el trabajo pasa a OMITIDO con las respuestas (sin el nombre del
  paciente), se le quita la espera de 24 horas y la glosa se vuelve a preparar.
- **Sin reparaciones automáticas** (lo propuso Claude): otra llamada a la IA para
  corregir cuesta en cada glosa, y ese gasto lo decide Yesid.

Pruebas: `tests/test_services/test_agente_fase3_verificador.py`.

## Fase 4: la aprobación humana y la radicación asistida (17-12-2026)

El agente ya no se queda en «lo dejé en la bandeja». Una persona aprueba lo que ve y el
motor hace lo aprobado **por los clics de siempre**, nunca por un atajo:

1. **Ver** (`GET /agente/trabajos/{id}/aprobacion`): el borrador completo, su huella
   (SHA-256 del escrito, el código de respuesta, lo aceptado, la factura, la causal y lo
   objetado), el verificador corrido **ahora** (la persona pudo corregir a mano), lo que
   falta y qué se puede hacer.
2. **Aprobar** (`POST …/aprobar`, con la huella que vio): si el escrito sigue igual, si el
   verificador no frena (o la persona escoge «Aprobar igual», G-79) y si es el último
   trabajo de la glosa, el motor entrega un **token de un solo uso** que vence en
   **10 minutos**. Se guarda solo su huella, nunca el token (tabla
   `agente_aprobaciones`).
3. **Liberar** (`POST …/liberar`, con el token): el mismo clic de la bandeja de
   borradores (`auto_pilot_worker.liberar`): la glosa queda RESPONDIDA a nombre de
   quien aprobó, con su fila LIBERADA_POR_HUMANO. El trabajo pasa a
   APROBADO_PARA_RADICAR.
4. **Rechazar** (`POST …/rechazar`, con el motivo): el trabajo queda BLOQUEADO
   (RECHAZADO_POR_HUMANO) y la glosa vuelve a revisión manual con el clic de siempre
   (`auto_pilot_worker.devolver`). Un motivo que nombra al paciente no se guarda.
5. **Preparar la radicación** (`POST …/preparar-radicacion`): la lista de chequeo con
   los escudos de siempre (escrito real, verificador, frenos de calidad de hoy,
   liberada por una persona, renglones donde el robot escribe, todavía sin radicar) y
   el PDF radicable armado en memoria, con su huella. No radica ni guarda archivos. Si
   todo lo que depende del escrito pasa, el trabajo queda LISTO_PARA_RADICAR.
6. **Radicar** (`POST …/radicar`, con el token y el GI del día): solo con
   `AGENTE_MODO=completo` y solo donde el robot escribe la respuesta en el portal
   (FOMAG, SIMED, DUSAKAWI, GENESIS). Le pide el robot al PC por el mismo camino del
   botón «🤖 Radicar» de «Marcar radicada» (`robot_desde_la_ventana.pedir_al_robot`): el
   libro de radicación con sus escudos y su clave única contra radicar dos veces, una
   glosa por vez y el pantallazo del portal como comprobante. En modo asistido (el de
   siempre) o en una entidad sin ese robot, contesta **`no_disponible`** con el motivo
   y los pasos exactos de «Marcar radicada».
7. **Seguimiento** (`POST …/seguimiento`): cuando la entidad ya tiene la glosa radicada
   (el portal confirmó o una persona la marcó), el trabajo queda RADICADO con el número,
   la fecha y la huella del comprobante. Si una persona la radicó sin pasar por el
   agente, el trabajo que esperaba se cierra (OMITIDO, RADICADA_POR_FUERA).

Lo que **no** hace (y por qué): el agente no envía correos (`enviar_correo` no se
ofrece: el correo sale de «Marcar radicada» con el GI que da una persona), no radica en
COOSALUD ni Mutual Ser (allá el robot cierra lo que cargó el bot de respuestas, en
paquete, desde «Radicar respuestas») y nunca hace un cargue masivo: una glosa por
aprobación.

Lo propuso Claude: los 10 minutos del token; que entre ESPERANDO_APROBACION y
LISTO_PARA_RADICAR el trabajo vaya y venga según la última preparación; y que la
aprobación se pida sobre el último trabajo de la glosa.

Pruebas: `tests/test_services/test_agente_fase4_aprobacion.py` y las rutas en
`tests/test_api/test_agente_trabajos.py`.

## Fase 5: la pantalla y las métricas (17-12-2026)

- **La pantalla «Agente de IA»** (`static/v2/v2-agente.js`, menú «2 · Responder»): lanzar
  el agente (la siguiente glosa o una por su número, por detrás y con su avance), la
  lista de trabajos por grupo y la ventana de cada uno con el resumen, lo que falta, el
  cuestionario, el borrador completo (como texto, nunca como HTML), el verificador de
  ahora, los pasos, la evidencia y los botones de la persona: aprobar y liberar, aprobar
  igual, rechazar, preparar la radicación, radicar y el seguimiento. Sin cuadros nativos
  para pedir datos: el motivo y el GI se escriben en la misma ventana.
- **La lista** (`GET /agente/trabajos`): una sola consulta, sin el paciente, y cada
  gestor ve lo suyo («Las mías», PN-70).
- **Las diferencias** (`GET /agente/trabajos/{id}/diferencias`): el borrador que dejó el
  agente (su versión `AGENTE_BORRADOR`) contra el escrito de ahora, en palabras quitadas
  y agregadas. Es la «revisión de diferencias para mejorar reglas y prompts» del prompt
  maestro.
- **Las métricas** (`GET /agente/trabajos/metricas`, coordinación): trabajos por estado y
  por motivo, tiempos (mediana y percentil 90, del trabajo y de cada herramienta),
  aprobaciones (con «Aprobar igual», rechazos y **corregidos antes de aprobar**: la huella
  del escrito aprobado no es la del borrador que guardó el agente) y la comparación con el
  trabajo a mano: los días de la recepción a la respuesta con el agente (la liberación
  aprobada) y a mano (el paso a RESPONDIDA del registro de actividad). Solo cuentas,
  medianas y códigos.
- El trabajo guarda, sin texto, la huella del borrador que dejó, si quedó listo y cuántos
  bloqueos tenía (`borrador_huella`, `borrador_listo`, `bloqueos`).

Lo propuso Claude: la comparación con el trabajo a mano usa el registro de actividad
(`WORKFLOW` → RESPONDIDA), que es la marca que hoy deja el cambio de estado a mano. Si
otra forma de responder no deja esa marca, esa glosa no entra en la cuenta.

Pruebas: `tests/test_services/test_agente_fase5_pantalla.py`, las rutas en
`tests/test_api/test_agente_trabajos.py` y la pantalla en las pruebas del menú y de las
rutas que llama.

## Fase 6: responder una entidad completa (18-12-2026, G-81)

Lo pidió Yesid el 18-12-2026: «que entre el gestor pueda seleccionar digamos sanitas
[...] el gestor sube el excel que envia sanitas el motor empieza su proceso [...] ARMA EL
EXCEL PARA ENVIAR A SANITAS - CREA EL CORREO Y LO ENVIA - SACA EL ZIP CON LA EVIDENCIA
[...] asi de esta manera el gestor no tendria que estar haciendolo uno a uno las
facturas». Vive en `app/services/agente/lote_por_entidad.py`, las rutas en
`app/api/routers/agente_lotes_por_entidad.py` (`/agente/lotes-por-entidad`) y la sección
«Responder una entidad completa» de la pantalla «Agente de IA». Ese mismo día Yesid pidió que
el robot de «Lo urgente de hoy» saliera de la barra de las pantallas de siempre y que en su
lugar quedara el botón «Responder una entidad completa» (`static/index.html`); el cajón de
«Lo urgente de hoy» sigue con la tecla A y en el buscador de acciones (Ctrl K).

1. **Armar** (sin IA, sin tocar ninguna glosa). El gestor escoge la entidad. Si la entidad
   contesta con su Excel (hoy SANITAS, `900006037.xlsx`), sube el que mandó: el lote trae
   las facturas de ese Excel, buscadas como las busca el correo de SANITAS
   (`glosa_del_libro`), y dice cuáles no están en su Bandeja. Sin Excel, el lote son las
   glosas abiertas de la entidad que son del gestor, las mismas de «Radicar respuestas».
   SANITAS siempre está en la lista, aunque sus glosas del libro no cuenten como
   abiertas: quedan RESPONDIDA al importarse y responden por sus conceptos.
2. **El tablero**: cada glosa con su estado (lista, NO LISTO con su motivo, sin escrito,
   sin calificar, ya radicada), cuántas pasan por la IA y **cuánto cuesta más o menos**,
   antes de gastar nada (mandamiento 4): el promedio de lo que costó cada glosa con Claude
   en los últimos 30 días, y cómo va el mes contra el tope.
3. **Preparar** (por detrás, `RUTAS_SIEMPRE_POR_DETRAS`): el agente de las fases 1 a 3
   prepara, una detrás de otra, las glosas que no tienen escrito. Lo que ya tiene escrito
   no gasta IA. Lo hecho queda anotado después de cada glosa: si el motor se reinicia o
   el gestor oprime «Detener», el lote sigue donde iba la próxima vez (mandamiento 6). Dos
   clics no lo preparan dos veces. Si el gestor se va a otra pantalla, al volver a «Agente
   de IA» le aparece su último lote sin enviar, y la lista de los últimos lotes abre los
   demás.
4. **Enviar a la entidad** (un clic del gestor, con el GI). Antes de tocar nada revisa que
   cada escrito sea el que el gestor vio en el tablero (su huella), que nada haya cambiado
   de estado desde entonces, que todo sea del gestor y que el verificador no frene un
   borrador del agente. Si algo falla, no sale nada. Después libera los borradores del
   agente con la aprobación de la Fase 4 (el clic es la aprobación) y envía por el camino
   de siempre (`enviar_el_paquete`): un correo por cada 30 facturas, el Excel de la
   entidad lleno, un PDF por factura, la carpeta del GI y la radicación. Baja el ZIP del
   GI. «Enviar una prueba al buzón» manda lo mismo al buzón del hospital y no libera ni
   radica nada.

Lo propuso Claude (bajo G-75), y se lo dijo a Yesid el 18-12: el envío es **un clic del
gestor** para todo el lote, nunca solo; y las NO LISTO y las sin calificar solo van si el
gestor marca «Incluir las NO LISTO» («Enviar igual», G-79). Si Yesid quiere que salga sin
ese clic, se cambia aquí.

Límites de hoy, dichos en la pantalla o en el mensaje: solo SANITAS recibe su Excel; las
entidades que no contestan por correo (portal, robot, físico) quedan con los escritos
preparados y se radican en «Radicar respuestas»; con Excel, el lote sale entero o no sale,
y si el Excel trae más de 30 facturas no cabe en un correo y no sale nada (lo dice el
mensaje; no ha llegado ninguno así); y un lote trae hasta 300 glosas.

Pruebas: `tests/test_services/test_agente_fase6_lote_por_entidad.py` (contra el servidor de
correo falso: nada sale del equipo).

### El primer lote real (18-12-2026)

Dispensario (DIRECCION DE SANIDAD EJERCITO), 13 glosas en 8 min 22 s: 4 LISTO, 8 con NO
LISTO del motor y 1 frenada por el verificador del agente. Lo que se cambió con lo que se
vio:

- **La ventana de aprobación dice el motivo del NO LISTO en palabras**, no solo cuántos
  (`verificador.revisar_ahora(..., con_motivos=True)`, sin rutas y sin el paciente). Lo que
  guarda el trabajo sigue con la cuenta (A4): el texto de un motivo puede citar el escrito.
  El envío del lote y la preparación de la radicación tampoco lo llevan.
- **Las horas de las ventanas del agente salen con su zona**: la base del PC las devuelve
  sin ella y la pantalla las mostraba cinco horas corridas.

Los motivos de ese lote fueron frenos del motor (revisión de citas, quality gate, «responde
a otra cosa», una cifra SOAT del «−X %» que escribió la IA, marcas sin llenar). La
reparación automática que los atendería es la P-342, que decide Yesid por el gasto.

De los cinco con el sello REFUTADO, tres eran una palabra mal escrita por la IA dentro de la
cita del art. 4 de la Res. 2284 («DISPOSADAS» por «DISPUESTAS»), y el revisor hizo bien en
frenarlos. Uno era un error del motor: en «PÁG. 1, 9/09/2026» el revisor de folios tomaba el
9 de la fecha como el folio 9, y el quality gate pedía otra versión a la IA por eso. Ahora
las fechas y las horas no son folios, el folio va con todas sus cifras y lo leído reconoce
«Folio: 369» y «FOLIO N° 369» (`extractor_folios`,
`tests/test_services/test_el_folio_no_es_la_fecha.py`).

## Fase 7: lo que faltaba del prompt maestro (18-12-2026)

Yesid preguntó «de lo que le había pedido ya está todo hecho?», y frente al prompt maestro
faltaban cinco cosas. Ya están:

1. **El tono se configura** (sección 11). Antes el código del agente decía «conciliador».
   Ahora sale de `AGENTE_TONO` (`conciliador`, `neutral` o `firme`, los tres del motor); sin
   ella, del mismo tono con que re-analiza el motor. En una ratificación el motor ya escribe
   firme. Lo que no se configura es que el agente defienda: aceptar es de una persona
   (MG-25), y por eso `config.MODO_RESPUESTA` queda en `defender`.
2. **La clave de idempotencia** (sección 18). Las rutas que crean un trabajo reciben la
   cabecera `Idempotency-Key`. El mismo pedido, con la misma clave, devuelve el mismo
   trabajo: no toma otra glosa ni gasta otra vez la IA.
   - La pantalla «Agente de IA» guarda la clave hasta que el motor contesta. Si no alcanzó a
     contestar y la persona vuelve a pedir, va la misma clave.
   - La clave es de cada persona: la de otra no le devuelve nada.
   - Si el primer pedido sigue corriendo, la capa de «por detrás» engancha el repetido a ese
     trabajo, antes del cupo de uno por persona; si ya terminó, también, mientras guarde su
     respuesta (15 minutos). Después de eso, o si el motor se reinició, contesta la ruta:
     «Ese pedido ya se hizo».
   - Va en `agente_trabajos.clave_idempotencia`, con su índice único
     (`ux_agente_trabajos_clave`) y su migración (`agente_clave_18122026`).
3. **`POST /agente/glosas/{glosa_id}/analizar`** (sección 17). Hace lo mismo que
   `POST /agente/bandeja/preparar/{glosa_id}`, por detrás y con los mismos permisos. La
   pantalla usa la nueva; las dos de siempre siguen.
4. **Los tokens de cada paso** (sección 3.13). El paso que escribe el borrador guarda los
   tokens de la IA que gastó, de Claude y de Groq (`app/core/cuenta_de_tokens.py`). Los suman
   los dos puntos por donde pasa cada llamada: el de Claude, que además la anota en
   `ai_calls`, y el de Groq. Un paso que no llamó a la IA queda sin dato, no en cero.
5. **El redactor recibe lo que el agente comprobó** (sección 11). Antes de redactar, el
   agente arma sus argumentos con lo que leyó (plazo, contrato, tarifa, soportes, normas
   vigentes, precedentes) y se los pasa al análisis, del más fuerte al más débil, para que
   el escrito no los contradiga (`argumentos.para_el_redactor`, hasta 2.500 letras). Van al
   final del pedido a la IA y solo cuando pide el agente: el análisis de siempre no cambia.

Pruebas: `tests/test_services/test_agente_fase7.py` y la clase `TestLaClaveDelAgente` de
`tests/test_api/test_por_detras.py`.

## Siguientes pasos, después del piloto

1. Probar el piloto con una glosa real en el PC de cartera y medir tiempos y
   calidad del escrito. La guía paso a paso está en
   `docs/GUIA_PRUEBA_PILOTO_AGENTE_BANDEJA.md`.
2. Agregar una pantalla sencilla para lanzar el piloto y ver el resultado.
3. Convertir más funciones del motor en herramientas del agente (correo listo,
   radicación, pagos, conciliación) y ampliar de a un flujo a la vez.
4. Medir cada flujo contra el proceso manual antes de darle más autonomía.
