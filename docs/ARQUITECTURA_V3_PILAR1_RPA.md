# V3 · Pilar 1 — Radicación autónoma en los portales (RPA)

> **Qué es este documento.** La arquitectura acordada para que el motor radique
> por sí solo, en los portales de las EPS, las respuestas de glosa que un humano
> ya aprobó. Aprobada por el auditor el 03-09-2026 sin modificaciones.
>
> **Para quién.** La primera mitad se lee sin ser programador: explica dónde
> corre cada cosa y por qué. La segunda mitad tiene el detalle técnico
> (esquema de tabla, estados, protocolo).

---

## 0) Las dos decisiones que fijó el auditor

1. **El reloj.** `RADICADA_EN_EPS` **detiene definitivamente** el reloj interno
   de respuesta del hospital. La glosa sale de la semaforización de urgencia
   (las barras rojas y ámbar) y pasa a una bandeja **«En espera de EPS»**, con
   un reloj **pasivo** que cuenta los días legales que tiene el pagador para
   emitir su fallo.
2. **Matriz de portales.**
   - **Automatización total** (usuario y contraseña): **COOSALUD, SIMED,
     Mutual Ser** → van a la cola RPA de Playwright.
   - **Intervención humana** (captcha o token dinámico): **FOMAG, DGH,
     NUEVA EPS** → sus filas **nacen en `HUMANO_REQUERIDO`**. No se promete
     autonomía donde técnicamente no la hay.

---

## 1) Punto de partida: esto no se construye desde cero

Antes de diseñar se revisó el código existente. **La mitad del RPA ya está
construida** y se reutiliza tal cual:

| Pieza que ya existe | Dónde | Qué resuelve |
|---|---|---|
| Playwright sync + Chromium, **headless por defecto** | `tools/responder_glosas_coosalud.py` (`headless=not args.con_cabeza`), `..._simed.py` | El motor de navegación |
| `TrabajoBotRecord` — «cola **universal** de trabajos para los bots del PC» | `app/models/db.py` | Encolar / reclamar / reportar |
| Protocolo de despacho | `/bots/trabajos/reclamar`, `/progreso`, `/finalizar`, `/{bot}/ejecutar`, `/cancelar`, `/reintentar` | El servidor encola, el PC ejecuta |
| Agente local | `tools/agente_bots_hus.py` + `tools/AGENTE_BOTS.cmd` | Quien de verdad abre el navegador |
| Catálogo declarativo | `app/services/bots_hus.py` (`BotHUS`, `comando_pc=...`) | Registro de bots |

**Por eso el Pilar 1 es**: añadir un bot radicador al tejido de despacho que ya
existe, más un **libro de radicación por glosa**. Eso último es lo único
genuinamente nuevo.

---

## 2) Dependencias en Windows

**No entra ninguna librería nueva.** Se consolida la que ya se usa:

| Dependencia | Hoy | Acción |
|---|---|---|
| `playwright` | importado con `try/except`, instalado a mano por el auditor | **declararlo y fijarlo** en `requirements.txt` |
| Chromium de Playwright | `py -m playwright install chromium` manual | comprobación al arrancar el agente; si falta, mensaje claro. **No se instala solo** |
| `openpyxl`, `httpx` | ya declarados | sin cambio |

**Selenium queda descartado.** Añadiría un segundo motor de navegador, otro
driver que versionar contra Chrome, y partiría en dos el conocimiento de los
bots que ya funcionan.

**Privilegios** (regla de runbook del 03-09-2026):
- El agente radicador corre **con la sesión del auditor, sin elevación** —
  necesita el share `\\Prime\radicacion_2026` para adjuntar soportes.
- Si se quiere que sobreviva al reinicio nocturno, va por la misma tarea de
  Windows del motor, y **esa instalación sí exige «Ejecutar como
  administrador»**, una única vez.

---

## 3) Dónde corre cada cosa, y por qué

El servidor del motor **no puede** alcanzar los portales: no tiene las
credenciales y **no debe tenerlas**. El PC del auditor sí.

```
Motor (8080)                     Agente del PC              Portal de la EPS
  encola trabajo   ──────────▶  reclama
  (QUÉ radicar)                 abre Chromium headless ──▶  login + radica
  recibe evidencia ◀──────────  reporta radicado + PDF ◀──  comprobante
```

**La cola transporta QUÉ radicar, jamás CÓMO autenticarse.** Las claves siguen
en `config/entidades.credenciales.json` (local, no versionado), leídas solo por
el agente. Esa frontera es la que impide que una filtración de la base de datos
exponga los portales de la entidad.

---

## 4) La cola: qué se reutiliza y qué es nuevo

- **Capa de despacho → `TrabajoBotRecord`, sin tocar.** Un trabajo = una
  corrida del radicador para una EPS. Ya trae `estado`, `progreso`, `equipo`,
  `error`, cancelación y reintento.
- **Capa de evidencia → tabla nueva `radicaciones_eps`.** `TrabajoBotRecord` es
  por *corrida*; la radicación necesita estado y prueba **por glosa**. Meter eso
  en el JSON de `resultado` haría imposible responder «¿esta factura quedó
  radicada?» sin parsear texto libre.

---

## 5) Tabla nueva: `radicaciones_eps` (el libro de radicación)

Una fila por glosa a radicar. Se **inserta y se le cambia el estado**; la
evidencia, una vez escrita, **no se edita** (misma doctrina que la bitácora del
Auto-Pilot).

| Campo | Tipo | Propósito |
|---|---|---|
| `id` | int PK | — |
| `creado_en` | timestamp | — |
| `glosa_id` | int, índice | la glosa que se radica |
| `clave_idempotencia` | str(200), **único** | `eps\|factura\|codigo\|etapa` — reconoce el mismo trabajo aunque cambie el id |
| `trabajo_bot_id` | int, índice | qué corrida la ejecutó (`trabajos_bot.id`) |
| `eps`, `portal` | str | destino |
| `estado` | str(40), índice | ver máquina de estados |
| `intentos` | int | diagnóstico sin adivinar |
| `ultimo_error` | text | el último fallo, en palabras |
| `radicado_numero` | str(120) | **la evidencia** que devuelve el portal |
| `comprobante_ruta` | str(500) | PDF o captura del comprobante |
| `comprobante_sha256` | str(64) | hash del comprobante (engancha con el Pilar 6) |
| `radicado_en` | timestamp | cuándo quedó radicada |
| `verificado_en`, `verificado_por` | timestamp, str | quién confirmó una dudosa |
| `actor` | str(120) | `radicador-rpa`, o el correo de quien confirmó |

**El índice único sobre `clave_idempotencia` es la barrera anti-duplicado**: la
base impide físicamente dos radicaciones vivas de la misma glosa, aunque falle
toda la lógica de arriba.

---

## 6) Máquina de estados

```
PENDIENTE ─▶ RECLAMADA ─▶ EN_PORTAL_SIN_CONFIRMAR ─▶ RADICADA
     ▲            │                 │
     │            │                 └─▶ VERIFICAR_MANUAL ─▶ RADICADA
     │            │                                      └─▶ PENDIENTE
     │            ├─▶ FALLIDA            (reintentable)
     │            └─▶ HUMANO_REQUERIDO   (captcha, token, portal cambiado,
     │                                    dictamen obsoleto)
     │
     └── RESCATE: el bot se cayó ANTES de tocar el portal (04-09-2026).
         Vuelve a la cola para que otro equipo la tome; a los 3 intentos
         (`MAX_INTENTOS_RESCATE`) pasa a HUMANO_REQUERIDO en vez de seguir
         rebotando. SOLO desde RECLAMADA: una fila que ya se pulsó en el
         portal NO se trae de vuelta jamás — ver §7.
```

| Estado | Significa |
|---|---|
| `PENDIENTE` | encolada, nadie la ha tomado |
| `RECLAMADA` | un agente la tomó (reclamo atómico) |
| `EN_PORTAL_SIN_CONFIRMAR` | **se pulsó radicar y no se leyó el comprobante** |
| `RADICADA` | hay número de radicado y comprobante guardado |
| `VERIFICAR_MANUAL` | hay que mirar el portal antes de decidir |
| `FALLIDA` | falló limpio (no llegó a enviar): se puede reintentar |
| `HUMANO_REQUERIDO` | no es automatizable: lo hace una persona |

---

## 7) El punto crítico: idempotencia

Radicar dos veces es un daño real ante la EPS. El riesgo **no** es el reintento
normal — es **el corte a mitad del envío**: el bot pulsó «Radicar» y se cayó la
red antes de leer el comprobante. No se sabe si quedó.

**Regla:** ese caso entra a `EN_PORTAL_SIN_CONFIRMAR` y **está prohibido el
reintento automático desde ahí**. Solo sale por una pasada de *verificación* que
consulta el portal por número de factura antes de decidir. Es la misma doctrina
del cortacircuito OCR de la V2: **ante la duda, no se actúa a ciegas**.

Refuerzos:
- **Reclamo atómico** de la fila (`UPDATE ... WHERE estado='PENDIENTE'`): dos
  agentes no pueden tomar la misma.
- **Índice único** por `clave_idempotencia`.
- **Piloto obligatorio de 1 factura** por EPS antes del masivo — regla del
  `CLAUDE.md`, codificada en el bot, no confiada a la memoria del auditor.

---

## 8) El reloj: `RADICADA_EN_EPS` y la bandeja «En espera de EPS»

Al confirmarse la radicación, la glosa pasa a `RADICADA_EN_EPS`. Eso:

1. **La saca del semáforo de urgencia.** El estado entra a `ESTADOS_CERRADOS`
   de `motor_vencimientos`: ya no compite contra el reloj del hospital, no sale
   en rojo ni en ámbar, y el Auto-Pilot deja de considerarla.
2. **Arranca el reloj pasivo del pagador.** Se cuentan los días hábiles que la
   EPS tiene para emitir su fallo desde `radicado_en` (Art. 57 de la Ley 1438 de
   2011, el mismo artículo que ya rige los plazos del trámite en este motor).
   Ese contador es **informativo**: mide a la EPS, no al hospital.

> El plazo exacto del pagador se toma del artículo citado, nunca de la memoria
> del modelo — la regla 1.bis del prompt aplica también aquí.

---

## 9) Enganche con los 12 escudos de la V2 — ninguno se toca

| Escudo | Cómo lo respeta el radicador |
|---|---|
| 2 · cuarentena | Solo consume `workflow_state == RESPONDIDA`. **Jamás** `PENDIENTE_APROBACION_HUMANA` |
| 2 + 3 | Si la glosa vino del Auto-Pilot, exige una fila `LIBERADA_POR_HUMANO` en `auto_pilot_bitacora`. **Sin clic humano, no se radica** |
| 3 · bitácora inmutable | `radicaciones_eps` es su equivalente: se inserta, no se edita la evidencia |
| 9 · botón condicionado | Se replica en el servidor: un dictamen con hallazgo grave o confianza bajo umbral **no entra a la cola** |
| 11 · una sola puerta | El radicador se despacha solo por `bots_hus` + agente; nunca a lo crudo |

**Escudo nuevo (nº 13) — no radicar un dictamen obsoleto.** Si se cargaron
tarifas o contratos después de `dictamen_generado_en`, la fila va a
`HUMANO_REQUERIDO` en vez de radicarse.

---

## 10) Alcance de la primera entrega

**Dentro:** la tabla `radicaciones_eps` con su migración, el router de despacho,
el estado `RADICADA_EN_EPS` con sus transiciones, y el primer script headless
**exclusivo para COOSALUD** como prueba de concepto, con el piloto de 1 factura.

**Entregado en la segunda fase (04-09-2026):** la bandeja «En espera de EPS»
con sus botones de resolución, y los radicadores de SIMED y Mutual Ser sobre
un módulo común (`tools/radicador_comun.py`).

---

## 11) Dos correcciones que salieron al construir

**1. Mutual Ser SÍ pide reCAPTCHA.** La matriz lo clasificó como «usuario y
contraseña», pero el bot de respuestas que ya existía entra con
`login_interactivo(...timeout_captcha_s=240)`: una persona resuelve el captcha
y la sesión queda guardada. Un radicador headless **no puede** pasar eso en
frío. Se implementó de la forma honesta:

- con **sesión sembrada válida** → radica solo, escondido;
- **sin ella** → marca `HUMANO_REQUERIDO` con el motivo y dice cómo entrar.

No se promete autonomía donde no la hay, ni siquiera cuando la matriz lo dijo.

**Corrección del 04-09-2026 (tarde).** La primera versión solo sabía leer una
sesión guardada (`storage_state`), y ese es justamente el camino que el propio
repositorio advierte como poco fiable: al lanzar el navegador desde Playwright,
reCAPTCHA lo detecta como automatizado y **se niega a validar**. Es decir, el
radicador quedaba colgando del único camino que suele fallar.

Ahora el camino preferente es **`--cdp`**: el auditor abre SU Chrome con el
puerto de depuración, entra al portal a mano —resolviendo el captcha como una
persona— y el bot se engancha a esa pestaña. reCAPTCHA nunca ve un robot porque
nunca lo hubo en el login.

```
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\temp-notas\zonaser-chrome"
py tools/radicar_glosas_mutual_ser.py --cdp http://127.0.0.1:9222
```

Dos detalles que no son adorno:

- **Ese Chrome es del auditor y no se cierra** al terminar (`cerrar` es un
  no-op en modo CDP). Cerrarle el navegador a alguien a mitad de su trabajo
  sería inaceptable.
- **Enganchado pero sin sesión, no se pulsa nada.** Si la pestaña no tiene el
  portal abierto, el radicador levanta `SesionNoDisponible` en vez de empezar a
  hacer clics a ciegas — la misma doctrina del cortacircuito OCR.
- En Windows «localhost» resuelve a IPv6 y Chrome escucha en IPv4: el helper
  prueba `127.0.0.1` solo. Ese tropiezo ya costó tiempo una vez.

**2. «Radicar» aquí significa CERRAR, no redactar.** Los tres bots reutilizan
el paso final del portal —`terminar_respuesta` en COOSALUD, `enviar_finalizar`
en SIMED, `solo_finalizar` en Mutual Ser—, que **cierra una respuesta ya
cargada**. Escribir la respuesta en el portal sigue siendo trabajo de los bots
`responder_glosas_*`. El libro de radicación cubre el cierre y su evidencia.

---

## 12) FOMAG (Horus): el robot ESCRIBE la respuesta (27-11-2026)

**Por qué.** Yesid, con la HUS0000580849 abierta en Horus: «LA IDEA ES QUE DESDE EL
MOTOR LO HAGAMOS PARA QUE QUEDE DE UNA VEZ EN EL MOTOR» y «nunca dije que ibamos a
poner a mano le dije desde el motor hacer todo» (G-59). FOMAG sale de la matriz del
§0 («intervención humana») y pasa a tener robot, igual que Mutual Ser, que también
pide reCAPTCHA (§11).

**Lo que cambia frente a los otros tres.** En COOSALUD, SIMED y Mutual Ser «radicar»
es cerrar una respuesta ya cargada (§11, punto 2). En Horus el formulario de
respuesta **es** la radicación. Por eso el robot escribe cada renglón (código, escrito,
lo aceptado y lo no aceptado), da ✓, sube el PDF y al final oprime GUARDAR RESPUESTA.
Esos portales están en `PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`.

El PDF va **después** del ✓: en PENDIENTES la respuesta nace con el ✓. Antes, Horus
contesta «Aun no existe una respuesta!» y borra lo escrito en el renglón. Es el orden en
que Yesid la radicó con la grabadora abierta el 27-11-2026. El ✓ guardado pasa a ser
«Reiniciar glosa», y el robot nunca lo oprime. En RATIFICADAS es al revés: la respuesta
ya existe, y el PDF va antes (`responder_glosas_fomag.py`).

Desde el 16-12-2026 (la HUS0000585876), el robot hace tres cosas más:

- espera a que el renglón quede guardado (el ✓ pasa a «Reiniciar glosa» y se va
  «Procesando Información») antes de subir el PDF, y lo reintenta si Horus todavía dice
  «Aun no existe una respuesta!»;
- sigue desde un renglón que ya está guardado, si lo guardado es lo del motor (código,
  plata y escrito);
- solo da la factura por radicada si GUARDAR RESPUESTA trae el aviso «Respuesta guardada
  con éxito.» y la factura sale de PENDIENTES.

**Lo que el motor le entrega.**

| Puerta | Llave | Qué trae |
|---|---|---|
| `POST /radicacion/reclamar` | agente | además, `renglones`: uno por concepto, con su texto (el de «Copiar texto»), su código y su plata (`respuesta_del_concepto.renglones_para_el_portal`) |
| `GET /radicacion/portal/ensayo?factura=&portal=` | agente | lo mismo, **sin reclamar ni contar un intento**, y `motivo` si hoy no se radicaría |
| `GET /radicacion/portal/{glosa_id}/pdf` | agente | el PDF radicable de la Bandeja (`pdf_radicable`) |

**El aviso antes de pulsar.** `correr(..., avisa_el_bot=True)`: el bot llama
`avisar()` justo antes del primer ✓. Lo que falla antes no envió nada y queda en
FALLIDA, o en HUMANO_REQUERIDO si es `RequierePersona` (el renglón que no cuadra, la
factura que no está en PENDIENTES, el escrito que no cabe). Lo que falla después queda
en EN_PORTAL_SIN_CONFIRMAR, como siempre: nunca se reintenta solo (§7).

**El escudo 14.** Donde el robot escribe, cada renglón tiene que llevar su texto y su
código. Una factura contestada a medias no entra a la cola, y el rechazo dice qué
renglón falta.

**El escudo 15 (todos los portales y el correo, G-62).** El LISTO guardado puede ser de
los frenos de otro día. Pasó con el escrito de la HUS0000580849: calificado el 17-11, con
los frenos de hoy salía NO LISTO. Antes de salir, el escrito vuelve a pasar por los
frenos de hoy, sin IA (`frenos_de_hoy`): los mismos de «✍ Corregir a mano». Si no pasa,
no entra a la cola y queda NO LISTO en la Bandeja, con el motivo. El envío por correo
hace lo mismo.

**La glosa contestada por conceptos (PN-82).** Su escrito está en sus conceptos, y el
`dictamen` de la glosa del libro sigue siendo el letrero de la importación. Antes el
libro no la ofrecía, y al mandarla decía «No tiene dictamen». En los portales que
escriben ya cuenta con lo de sus conceptos, como el PDF radicable. Los escudos 13 y 9
miran el escrito de cada concepto, y el veredicto es el de todos ellos. En los portales
que solo cierran sigue como estaba: no se ha probado con ellos (P-261).

**El ensayo.** `radicar_glosas_fomag.py --ensayo --factura X` (en pantalla, «🧪 Ensayo
sin guardar») hace esto:
- llena el formulario y sale navegando, sin ✓ ni GUARDAR RESPUESTA;
- vuelve a abrir la factura y comprueba que Horus no guardó nada;
- deja dos pantallazos y el archivo `…_lo_que_va.txt` con el escrito de cada renglón.

Es la primera mirada de una persona antes del piloto de 1.

Detalle para el auditor: `tools/README_radicar_glosas_fomag.md`.

## 13) El robot desde la ventana de «Marcar radicada» (27-11-2026, G-63)

Yesid: «la idea es que todas queden como hicimos proteger que desde hay mismo el boton
de marcar radicada se envie la respuesta sin entrar a otros lados». Donde el robot
escribe la respuesta (`PORTALES_QUE_ESCRIBEN_LA_RESPUESTA`, hoy FOMAG), la ventana de la
Bandeja lo lanza para UNA glosa (`app/services/robot_desde_la_ventana.py`):

1. `POST /glosas/{id}/radicar-con-el-robot` (con el GI del gestor) manda la glosa al libro
   con los escudos de siempre (`encolar`) y deja una corrida del robot cuyos datos traen
   `glosa_id` y `gi`. El robot corre igual que siempre (`--limite 1`): esos datos no
   llegan a su línea de órdenes (`armar_argumentos` solo pasa los campos del catálogo).
2. Al reclamar, `reclamar_una` busca la corrida del robot en ese PC
   (`corrida_en_curso`), lee `glosa_id` y no toma otra fila del libro, aunque esté antes.
   La corrida de «Radicar respuestas» no trae `glosa_id` y toma en orden, como antes.
3. `GET /glosas/{id}/robot` dice cómo va: la corrida, la fila del libro y si hay un PC
   con el agente escuchando (90 s sin latido = apagado, igual que la pantalla de bots).
4. Cuando el portal confirma (`confirmar_radicada`), `al_confirmar_el_portal` deja la
   glosa radicada con el GI (`dejar_radicada`, a nombre de quien la pidió) y arma la
   carpeta del GI con el pantallazo del portal y el PDF radicable (G-58). Si el
   pantallazo no está en el PC del motor, la carpeta lleva el PDF y la auditoría dice
   dónde quedó. Nada de eso tumba la confirmación del robot: si la carpeta falla, queda
   `CARPETA_GI_FALLIDA` y se arma con «Carpeta del GI».

El ensayo (`ensayo: true`) deja una corrida con `ensayo`, la factura y la glosa: el robot
llena el formulario y no guarda, y no toca el libro.

**Lo que quedó para una persona vuelve al robot (27-11-2026, auditoría del día).** Si
nadie marca el captcha de Horus, la fila pasa a HUMANO_REQUERIDO. Antes se quedaba ahí:
la ventana decía «está HUMANO_REQUERIDO», y «Radicar respuestas» solo ofrecía «Ya la
radiqué». Lo mismo pasaba con las de FOMAG que entraron al libro antes del 27-11, cuando
FOMAG no tenía robot. Ahora, cuando la persona vuelve a oprimir «Radicar» en la ventana,
`volver_a_mandar_al_robot` la devuelve a PENDIENTE, con el motivo de la vez anterior. Es
seguro porque el robot nunca deja en HUMANO_REQUERIDO una fila que haya guardado algo:
lo de después del primer guardar queda dudoso. Y antes de escribir, el robot mira que la
factura siga en PENDIENTES y sin contestar. La dudosa no vuelve: se resuelve mirando el
portal. Solo en un portal con robot.

**«Sí quedó» dice quién lo verificó.** Si una persona resuelve una dudosa, la glosa dice
«lo verificó …», no «Radicada por el robot». Si ya estaba marcada radicada con la carpeta
de su GI (la radicó a mano), no se vuelve a marcar ni se repite la carpeta
(`CARPETA_GI_YA_ESTABA`).

En COOSALUD, SIMED y Mutual Ser el robot cierra lo que cargó el bot de respuestas, en
paquete: la ventana no lo ofrece y dice por dónde se radica. GENESIS (PROTEGER) radica
desde la ventana desde el 09-12-2026 (P-263, `tools/radicar_glosas_genesis.py`): busca la
NG de la factura, y el motor le da el CUV y el RIPS (`app/services/cuv_y_rips.py`). No
tiene la clave: usa el Chrome que abre una persona con `ABRIR_CHROME_GENESIS.cmd`.

**Lo que salió en el primer ensayo de verdad (27-11-2026, 12:28, HUS0000580849):**
- **El código de respuesta de cada renglón** sale de `codigo_de_respuesta.para_el_portal`:
  1. el guardado en la glosa que contesta el concepto;
  2. si no hay, el de los dos textos fijos (extemporánea y ratificada);
  3. si tampoco, el de la celda «CÓDIGO RESPUESTA» del cuadro del escrito, solo si es del manual.

  Las respuestas que no decide una persona no guardan el código (`codigo_de_respuesta`, 12-11-2026). Por eso el robot paró con «el motor no tiene su código de respuesta», aunque el escrito decía RE9901.
- **El estado RESPONDIDA**, que el libro exige (escudo de la V2), la ventana lo dice antes del clic: `robot_de_la_glosa` trae `falta` y `puede_marcar_respondida`. El botón «✔ Marcar respondida» usa la misma transición de la ficha (`POST /workflow/{id}/transicionar`). El ensayo no la necesita.
