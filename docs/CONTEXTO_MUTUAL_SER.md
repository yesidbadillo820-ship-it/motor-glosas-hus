# Contexto HUS MUTUAL SER — Respuesta de Glosas (portal Zona Ser)

> **Estado al 04-11-2026 (al rescatarlo de su rama).** El documento es de julio
> de 2026 y se trae tal cual. Se revisó antes de traerlo: **todo el código que
> nombra sigue existiendo** en la rama principal, no cita normas derogadas y no
> contiene claves ni datos de pacientes. Lo que diga de rutas del PC se lee
> contra `docs/DECISIONES_DEL_AUDITOR.md`, que es lo vigente.

> **Cómo usar este archivo:** pegá su contenido como primer mensaje en un nuevo chat
> de Claude Code y el asistente tendrá el contexto del flujo de **RESPUESTA DE
> GLOSAS de MUTUAL SER** desde donde quedó.

---

## 1) Quién soy y qué hago

- Soy auditor de cartera del **Hospital Universitario de Santander** (HUS,
  NIT 900006037-4), Bucaramanga, Colombia.
- Tarea: **responder glosas** que la EPS **MUTUAL SER** impone a las facturas del
  HUS, en su portal web.
- Trabajo en Windows con PowerShell.

## 2) Plataforma

- MUTUAL SER usa el portal **Zona Ser**: `https://portalzonaser.mutualser.com`.
- Módulo: **AUDITORIA DE CUENTAS MEDICAS → GESTIÓN DE RESPUESTAS DE GLOSAS →
  CONSULTAR CUENTAS MÉDICAS GLOSADAS**.
- **NO confundir con COOSALUD (`vco.ctamedicas.com`) ni con SIMED/Dispensario
  (`auditool25.tool.com.co`) ni con DGH (escritorio).** Son plataformas distintas.
- ⚠ **El login tiene reCAPTCHA** ("No soy un robot"). Es la mayor diferencia con
  COOSALUD/SIMED (que no lo tenían) — ver §6.

## 3) Repositorio y credenciales

- **Repo:** `motor-glosas-hus`. Branch de trabajo: `claude/mutual-ser-glosa-responses-fa4k2g`.
- **Credenciales SIEMPRE en variables de entorno**, nunca en el código ni en el
  historial de comandos:

  ```cmd
  setx MUTUALSER_USER  <correo institucional de gerencia>
  setx MUTUALSER_PASSWORD  <contraseña>
  ```

  Después cerrar y reabrir la terminal para que las tome.

## 4) Pipeline de respuesta (2 pasos)

```
PDF "Trámite de Objeción" (CRRPTramiteObjecion, uno por factura, generado en DGH)
    │
    ├─ 1. extraer_respuestas_glosa_mutualser.py
    │       → lee el/los PDF y genera Excel con 1 fila por objeción/ítem
    │
    └─ 2. responder_glosas_mutual_ser.py
            → recorre cada factura en el portal y carga la respuesta
```

### Paso 1 — `tools/extraer_respuestas_glosa_mutualser.py`

Lee los PDF de Trámite de Objeción y produce un Excel con columnas:

| Columna | Uso |
|---|---|
| `Factura` | HUS0000XXXXXX |
| `# Objeción` | 1, 2, 3, … (orden de aparición) |
| `Código Glosa` | código de 6 chars del Manual Único de Glosas (ej. `CL0101`, `TA0201`, `FA0802`) |
| `Código Respuesta` | `RE9901` (código de respuesta del prestador) |
| `Servicio` | descripción del servicio glosado |
| `Valor Objetado` | valor que MUTUAL SER objetó |
| `Valor Aceptado` | valor que el HUS acepta (normalmente **$0** = rechazo total) |
| `Detalle Respuesta` | texto de la respuesta del HUS (campo "Observaciones:" del PDF) |

Detalles de parseo (verificados contra los totales oficiales de los PDF):
- El PDF trae la tabla `CONCEPTO OBJECIÓN | CONCEPTO RESPUESTA | SERVICIO |
  VALOR OBJETADO | VALOR ACEPTADO`. pdfplumber parte los códigos por el ancho de
  columna: el 6º dígito cae al inicio de la línea siguiente (`CL010`+`1` = `CL0101`;
  `RE990`+`1` = `RE9901`). El extractor reconstruye ambos.
- El texto de "Observaciones:" se limpia del pie/encabezado de página que se cuela
  cuando una objeción cruza un salto de página, así todos los ítems con la misma
  respuesta quedan **idénticos** (clave para la respuesta masiva).

```cmd
py tools\extraer_respuestas_glosa_mutualser.py ^
    --carpeta "D:\...\MUTUALSER\SOPORTES" ^
    --salida  "D:\...\respuestas_mutualser.xlsx"
```

### Paso 2 — `tools/responder_glosas_mutual_ser.py`

Bot Playwright (mismo patrón que COOSALUD/SIMED). Estado **v0 (andamiaje +
calibración)**:

- ✅ **Login con reCAPTCHA vía sesión persistida**: con `--con-cabeza` el humano
  resuelve el captcha UNA vez; el bot guarda la sesión (`--storage-state`, default
  `mutualser_session.json`) y la reutiliza sin captcha en las corridas siguientes.
- ✅ **Lector del Excel** (columnas del extractor) y **agrupación por
  (código respuesta + texto)** — en glosa ratificada TODOS los ítems comparten
  `RE9901` + el mismo texto → **1 solo grupo por factura** (respuesta masiva).
- ✅ **Modo `--explorar`**: navega al módulo y **vuelca el DOM** (inputs, botones,
  selects, cabeceras de la grilla) + screenshot, para calibrar los selectores reales
  (equivalente web del `dump_dg.py` de DGH).
- ✅ Reporte CSV incremental, logging, screenshots.
- ⏳ **Falta calibrar (marcado `# TODO(portal)`):** selectores de la grilla,
  apertura de factura, formulario de respuesta por glosa y botón de finalizar.

```cmd
REM 1) Calibrar el portal (browser visible, resolver captcha a mano):
py tools\responder_glosas_mutual_ser.py --explorar --con-cabeza

REM 2) Piloto de una factura (reutiliza la sesión guardada):
py tools\responder_glosas_mutual_ser.py --excel respuestas_mutualser.xlsx ^
    --solo HUS0000492542 --con-cabeza

REM 3) Masivo:
py tools\responder_glosas_mutual_ser.py --excel respuestas_mutualser.xlsx --todas ^
    --reporte reporte_mutualser.csv
```

## 5) Conceptos de negocio observados en los PDF de muestra

- **Glosa ratificada:** MUTUAL SER insistió tras la respuesta inicial del HUS. El
  HUS **mantiene su respuesta** y **solicita conciliación** (mesa de auditoría
  médica/técnica; si no hay acuerdo, Supersalud — Art. 57 y 126 Ley 1438/2011).
- **Respuesta uniforme:** en las dos facturas de muestra, TODOS los ítems se
  responden con `Código Respuesta = RE9901`, `Valor Aceptado = $0` (rechazo total) y
  el mismo texto:
  > "ESE HUS NO ACEPTA GLOSA RATIFICADA; SE MANTIENE LA RESPUESTA DADA EN TRÁMITE DE
  > LA GLOSA INICIAL Y SE DA CONTINUACIÓN AL PROCESO… SE SOLICITA LA PROGRAMACIÓN DE
  > LA FECHA DE CONCILIACIÓN… SE DARÁ POR LEVANTADA LA RESPECTIVA OBJECIÓN."
- **Familias de código de glosa** vistas (Manual Único de Glosas): **TA** (tarifas),
  **FA** (facturación), **CL** (pertinencia/calidad). Concuerdan con el banco de
  objeciones del HUS (`scripts/banco_objeciones_glosas_hus.py`).
- **Columnas de la grilla del portal** (a nivel de factura): `FACTURA`,
  `FECHA DE RADICACIÓN`, `VALOR FACTURADO`, `FECHA DE GLOSA`, `VALOR GLOSADO`,
  `CONTRATO`, `FECHA DE RESPUESTA IPS`, `FECHA DE VALIDACIÓN`,
  `FECHA RESPUESTA SUBSANACIÓN`. → El portal modela **dos rondas** (respuesta
  inicial + subsanación). `FECHA DE RESPUESTA IPS` vacía = factura **pendiente**;
  con fecha = **ya respondida** (señal de idempotencia legible desde la grilla).
- **Contratos vistos:** `U22025 - MUTUAL SER EPS` y
  `U22062 - MUTUAL SER ESS EPSS CONTRIBUTIVO` (tercero 806008394).

### Facturas de muestra procesadas (extracción verificada)

| Factura | Objeciones | Valor objetado | Valor aceptado |
|---|---|---|---|
| HUS0000492542 (Trámite 179474, contrato U22025) | 185 | $37.379.742 ✅ | $0 |
| HUS0000510639 (Trámite 179481, contrato U22062) | 18 | $2.482.335 ✅ | $0 |

(✅ = la suma de ítems coincide exactamente con el TOTAL del PDF.)

## 6) Flujo del portal — cómo se responde (observado en pantalla, 2026-07-01)

El módulo es una SPA (Angular). El flujo real de respuesta es una **SUBSANACIÓN**
(la glosa fue ratificada por la EPS y la IPS responde la ratificación):

1. **Grilla** *CONSULTAR CUENTAS MÉDICAS GLOSADAS* → click en el **link azul de la
   factura** (columna `FACTURA`).
2. Abre **"Detalle de respuesta de glosa — Factura HUSxxxxx"** con tarjetas de
   totales (`VALOR TOTAL FACTURADO`, `VALOR TOTAL GLOSADO`, `VALOR GLOSA ACTUAL`,
   `VALOR RATIFICADO EPS`, `VALOR TOTAL ACEPTADO IPS`, `VALOR TOTAL LEVANTADO EPS`) y
   una **tabla de ítems** (el portal **consolida** por tecnología/CUPS: HUS510639
   muestra 15–16 ítems aunque el PDF traía 18 objeciones — no importa porque la
   respuesta es uniforme).
3. **Botón `SUBSANAR GLOSA`** (arriba der.) → entra en **modo edición** (habilita
   los campos por ítem). ⚠ Hay que darle ANTES de poder escribir nada.
4. Por cada ítem (fila), columnas editables de subsanación:
   - **`VALOR RATIFICADO ACEPTADO IPS`**: input → el valor que la IPS acepta.
     En rechazo total = **`0`** (para todos). Al confirmarlo aparece un **check
     verde**; `VALOR RATIFICADO NO ACEPTADO` se calcula solo (= glosa − aceptado).
   - **`OBSERVACIONES DE SUBSANACIÓN`**: click en el **ícono azul de libro/chat**
     de la celda → abre modal **"Observaciones de subsanación"** con un **textarea
     (límite 1000 caracteres)** → pegar el texto de conciliación (**832 chars,
     entra**) → **`ACEPTAR`**. Es **campo obligatorio** ("Campo obligatorio, por
     favor diligenciar").
   - **`SOPORTE DE SUBSANACIÓN`** (ícono de **nube**): abre modal **"SOPORTE —
     Cargar archivos"** → arrastrar/seleccionar **UN PDF** → **`GUARDAR`**. Reglas:
     **solo PDF**, **máx 300 MB**, **un archivo por concepto de glosa**. Al subir
     aparece un toast verde **"Carga de archivo exitosa"** y el ítem queda con un
     **check verde** en la columna `SOPORTE DE SUBSANACIÓN` (fila completa). Los
     íconos de la fila (👁 ver, ☁ subir, ✕) se ponen **azules** al completarse.
     (Pendiente confirmar QUÉ PDF va y si es obligatorio — ver §7.)
5. Repetir para todos los ítems hasta que todos tengan valor + observación
   (+ soporte).
6. **Finalizar:** cuando están todos diligenciados, el botón **`ACEPTAR TOTAL
   RATIFICADO`** (abajo der.) se pone **azul/habilitado** → click → **tomar el
   screenshot de evidencia**. (Arriba también está **`ENVIAR SUBSANACIÓN`**;
   confirmar la relación/orden entre ambos — el operador usa `ACEPTAR TOTAL
   RATIFICADO` como cierre y evidencia.)

**Atajo masivo — `CÓDIGO SUBSANACIÓN`** (abajo der.): a confirmar si permite setear
valor/observación/soporte para TODOS los ítems de una, lo que evitaría abrir el `+`
de cada uno (clave para facturas de 185 ítems). **Prioridad de calibración.**

**Nota sobre `RE9901`:** en la pantalla de subsanación NO hay un campo editable de
"código de respuesta"; los campos son valor aceptado + observación + soporte. El
código `RE9901` podría ir en **`CÓDIGO SUBSANACIÓN`** o ser fijo del sistema — a
confirmar.

### 6b) La respuesta inicial, y correrla desde la página (05-11-2026)

Una glosa nueva (`Glosa_Inicial` en DGH) no se subsana: se **responde** en otra
pantalla. Lo vio Yesid el 05-11-2026 con HUS555612:
- **Botones:** `RESPONDER GLOSA` (pone la tabla en edición), `ENVIAR RESPUESTA DE
  GLOSA`, `ACEPTAR GLOSA TOTAL` (no se usa para defender) y `CÓDIGO RESPUESTA DE GLOSA
  GENERAL`.
- **Columnas:** ÍTEM, CLASIFICACIÓN, TECNOLOGÍA, CONCEPTO, CANTIDAD FACTURADA, VALOR
  FACTURADO, CANTIDAD GLOSADA, VALOR GLOSADO, VALOR GLOSA ACTUAL, CONCEPTO DE GLOSA,
  CÓDIGO DE GLOSA, OBSERVACIONES DE GLOSA, VALOR ACEPTADO IPS, VALOR NO ACEPTADO,
  OBSERVACIONES DE RESPUESTA y SOPORTE DE RESPUESTA.

El robot (`responder_glosas_mutual_ser.py`) ve solo en cuál de las dos pantallas está
cada factura. En la respuesta inicial:
- busca esas columnas por su encabezado;
- a cada glosa le pone el texto de **su código**. Por ejemplo, TA2901 (tarifa distinta
  a la del contrato) y TA0201 (servicio que no está en el contrato) llevan textos
  distintos.

Si falta el texto de un código, no la llena con el de otro y avisa.

Como Excel recibe el **MASIVO de DGH** (`tools/masivo_tramites_dgh.py`), el mismo que
se le manda al Ing. Nelson. También sirve el del extractor.

**Correrlo desde la página** (Yesid: «hacerlo desde la página el motor de glosas»):
1. En el PC, abrir el agente: doble clic en `tools\AGENTE_BOTS.cmd`, sesión normal.
2. Doble clic en `tools\ABRIR_CHROME_ZONASER.cmd` (sesión normal, 06-11-2026).
   - Cierra todos los Chrome, avisando antes.
   - Abre uno solo con el puerto 9222 y un perfil limpio en
     `D:\USUARIO CARTERA\Documents\ZONASER CHROME`.
   - Comprueba que el robot lo ve.

   En esa ventana se entra a Zona Ser a mano (el reCAPTCHA no deja entrar a un
   navegador automatizado) y se abre la lista **por el menú**.
3. En el motor: **3 · Enviar → Radicar respuestas a glosas → pestaña «Centro de
   robots» (la de «Automatización») → Bots del hospital → «Responder glosas MUTUAL
   SER» → Ejecutar.** Hasta el 09-11-2026 se entraba por «Más herramientas →
   Automatización» (PN-26).
   - En «Chrome del auditor ya abierto» va `http://127.0.0.1:9222`. Desde el
     06-11-2026 viene escrito y es obligatorio: sin él, el robot no arranca.
   - En «Excel de respuestas», la ruta del MASIVO.
   - En «Carpeta con los PDF de soporte», la carpeta con `<factura>.pdf`, el Trámite
     de Objeción de DGH.
4. **Piloto:** una sola factura, «máximo de ítems» 1 y **sin** «ENVIAR». Mirarla en el
   portal; si está bien, la factura entera con «ENVIAR» y después el resto.

**Cómo abre cada factura** (05-11-2026, HUS555612 y HUS554729).
- **Nunca recarga la lista a la fuerza.** Al recargar la dirección de la lista, el
  portal de Mutual Ser devolvía su página de error: «Se ha presentado un problema,
  Intente nuevamente en un momento», con «Código del evento 20000051». Entrando por
  el menú, la lista carga bien.
- **Al empezar, mira la pantalla y lo dice en el registro:** «detalle», «lista»,
  «error» u «otra».
  - Si ya muestra «Factura HUS…» de esa factura, sigue desde ahí.
  - Si está en la lista, busca la factura ahí mismo, página por página, con «Ir a
    la página siguiente».
  - Si está en otra factura, vuelve a la lista con VOLVER.
  - Si está en la página de error, o en cualquier otra pantalla, se detiene y pide
    entrar por el menú. **Nunca** carga la dirección de la lista.
- **La página de error la pone el cortafuegos de MUTUAL SER (06-11-2026).**
  - Su «Codigo del Evento 20000051» es, en la documentación de Fortinet (FortiWeb,
    referencia de mensajes de registro), el log ID de «Known Bots Detection»: el
    cortafuegos marcó esa sesión como robot.
  - Los «Código de error» del 05-11 iban subiendo con cada intento (004493249913,
    004494049850, 004494091030, 004494106144), como el número de mensaje de un
    cortafuegos.
  - Lo disparaba cargar directo la dirección de la lista (el robot ya no lo hace,
    #1087). También lo dispara el Chromium oculto de Playwright, cuyo nombre lleva
    «HeadlessChrome»: por eso el robot ya no arranca sin `--cdp`.
  - Un Chrome ya marcado sigue viendo el error aunque se recargue. Por eso el
    05-11 el robot veía el error en el Chrome del puerto 9222 mientras Yesid tenía
    la factura bien abierta en otro Chrome. La salida es abrir otro Chrome limpio
    con `tools\ABRIR_CHROME_ZONASER.cmd`.
  - No está comprobado cuánto dura la marca del cortafuegos sobre un Chrome.
- **Cómo se reconoce la página de error.** La frase «Se ha presentado un problema»
  va dentro de la imagen de fondo. Como texto, la página solo trae «Si el problema
  persiste, comuniquese con el area de soporte…», «Codigo de error» y «Codigo del
  Evento: 20000051».
- **El robot trabaja en la misma pestaña del Chrome del auditor.** Mientras corre
  no se trabaja a mano en esa pestaña.

**Cómo se cierra la respuesta inicial** (lo vio Yesid el 06-11-2026 con la
HUS554729, después de que el robot la llenó):
- Abajo, junto a ACEPTAR GLOSA TOTAL, hay una lista con dos opciones:
  «RE9602 INJUSTIFICADA» y «RE9901 SUBSANADA TOTAL». Mientras no se elige,
  sale en rojo «Sr. Prestador por favor seleccione una opción».
- Al elegir el código, ENVIAR RESPUESTA DE GLOSA se pone verde. Pide
  confirmar con «¿Está seguro que desea enviar la respuesta de glosa?» (Sí o
  No), y al decir Sí sale «Respuesta de glosa enviada a mutualser».
- Después los campos quedan apagados, y la lista se vuelve el botón «CÓDIGO
  RESPUESTA DE GLOSA GENERAL».
- Ese aviso verde, en un pantallazo, es la evidencia del envío (G-30).
- **Desde el 06-11-2026 lo hace el robot**, con «ENVIAR al terminar» marcado.
  Yesid: «la idea es que "Lo que hizo usted" es lo que tu hagas completo y saques
  el pantallazo y luego lo conviertas en pdf». El robot:
  1. elige el código (RE9901, el de la casilla «Código de respuesta») como lo
     hizo Yesid: pulsa el botón «CÓDIGO RESPUESTA DE GLOSA GENERAL», abre la
     lista que aparece y escoge la opción. Si la lista queda en otro código, se
     detiene antes de enviar;
  2. pulsa ENVIAR RESPUESTA DE GLOSA y confirma con Sí;
  3. espera hasta 30 segundos el aviso «Respuesta de glosa enviada»;
  4. con el aviso a la vista, guarda `<factura>_cierre.png` y el mismo pantallazo
     en `<factura>_cierre.pdf`, con un pie que dice la factura, el código y la
     hora, en `D:\USUARIO CARTERA\Documents\MUTUAL SER <dd-mm-aaaa>\EVIDENCIA`.
  - Si el aviso no sale, la factura queda en ERROR, con la foto
    `<factura>_sin_confirmacion.png`, y no se da por enviada.
  - ACEPTAR GLOSA TOTAL no se toca nunca.
  - **Si una corrida anterior la dejó llena sin enviar**, antes de volverla a
    correr se pulsa VOLVER en el Chrome, para que el robot empiece desde la
    lista, como en las corridas que ya funcionaron (#35 y #36). Lo que pasa si
    se arranca desde la factura en edición, pulsando otra vez RESPONDER GLOSA,
    no se ha visto en el portal.
  - **Después de VOLVER, la lista queda vacía** («0–0 de 0») hasta que se pulsa
    CONSULTAR. Así pasó en la corrida #37 (06-11-2026, HUS569939): el robot
    esperó 90 segundos en la lista vacía. Desde entonces, si no ve la factura en
    5 segundos, la consulta como lo hizo Yesid:
    1. si el panel «Cuentas médicas glosadas» está cerrado, lo abre con su
       título;
    2. escribe la factura en «Factura», con el número corto (HUS569939);
    3. pulsa CONSULTAR.
  - Si la lista ya la muestra, por ejemplo la que se abre por el menú, el robot
    no consulta nada.

**Glosas que el portal no deja contestar** (06-11-2026; volcado de las HUS572027,
572544 y 572525):
- En el portal un mismo servicio puede traer dos glosas: la de autorización (AU),
  por el valor total del servicio, y además una de tarifa (TA0201, TA2901). Por eso
  «VALOR GLOSA ACTUAL» puede pasar de lo facturado: $7.455.142 sobre $3.986.934 en la
  572027.
- **Las AU vienen con la casilla del valor apagada** y el aviso «Glosa por subsanar
  por nota de ajuste». No se contestan con texto en este formulario. El robot las
  salta y las nombra en el registro. Si en una factura no hay ninguna que se deje
  llenar, la deja en ERROR sin enviar nada.
- **Las TA sí se llenan**, y son las que el portal exige para enviar. En DGH no
  siempre están, porque Cartera registró las AU. Por eso, para el robot, los textos
  de esas TA van en un Excel aparte, con una fila por factura y código. Las columnas
  son FACTURA, CODIGO GLOSA, CODIGO RESPUESTA, VALOR ACEPTADO y DETALLE RESPUESTA. El
  MASIVO de DGH no se toca.
- Antes del arreglo, el robot se quedaba 30 segundos en la primera casilla apagada
  y la factura salía en ERROR («Falló el llenado de la glosa 1… Timeout»).

**La ventana «¿Está seguro…?» puede tardar** (06-11-2026, HUS572027 con 58 glosas):
- el robot la buscaba una sola vez, a 1,5 segundos de pulsar ENVIAR;
- la ventana salió después y nadie le dio Sí, así que no salió el aviso verde;
- las facturas siguientes tampoco encontraron VOLVER, porque la ventana seguía
  encima.

Ahora el robot la espera hasta 15 segundos (`ESPERA_CONFIRMACION_S`) y le da Sí
cuando sale.

**Cuando el portal pide la nota de ajuste** (06-11-2026, HUS572027, foto de Yesid):
- si la factura tiene glosas AU «por subsanar por nota de ajuste», al pulsar ENVIAR
  el portal no pregunta «¿Está seguro…?», sino: «Recuerde cargar la nota de ajuste
  para completar el envío de respuesta a la EPS»;
- las opciones son «Cargar Nota de Ajuste», «Enviar sin Nota de Ajuste» y
  «Cancelar»;
- **escoger es de Yesid.** El robot solo escoge «Enviar sin Nota de Ajuste» si se
  corre con `--sin-nota-de-ajuste`, que en la tarjeta es «Si el portal pide la nota
  de ajuste: enviar sin ella». Sin eso, cancela la ventana, toma la foto
  `<factura>_pide_nota_de_ajuste.png`, deja la factura sin enviar y sigue con la
  próxima.

**La revisión previa** (`--revisar`, en la tarjeta «Solo revisar antes»):
- abre cada factura y la pone en edición;
- lee cada glosa sin llenar ni enviar nada: tecnología, código, valor glosado, si se
  puede llenar o está bloqueada (con el aviso del portal) y si tiene texto en el
  Excel;
- deja el detalle en `revision_mutualser.csv`, junto al reporte;
- con el MASIVO de DGH como Excel, dice también por código si DGH y el portal
  cuadran **en valor**. Desde el 06-11-2026 el número de renglones no cuenta como
  diferencia: con la HUS554729, el portal traía 49 glosas y DGH 67 renglones por
  el mismo $7.883.928, porque DGH parte en más renglones algunos conceptos. Eso
  se dice aparte («mismo valor en distinto número de renglones»).

**Desde «Subir Excel», factura por factura (06-11-2026, entrega 2).** Lo pidió Yesid:
«Cargar archivos. Seleccionar facturas. Ejecutar la revisión previa… Solicitar
autorización. Ejecutar el envío autorizado. Guardar evidencia. Generar reporte
final». Detalle en `docs/ENTRADA_UNICA.md`. Lo que cambió en el robot:
- **`--proceso N`** (solo con `--revisar`): en vez de `--excel`, el robot baja del
  motor el libro de Cartera que se subió en «Subir Excel» y lee su hoja I (el
  export de DGH). La hoja D, de devoluciones, no la toma. Ese libro no trae los
  textos, así que con él solo se revisa: la factura queda «En revisión, faltan
  los textos».
- **Al terminar, le dice al motor cómo quedó cada factura**, en uno de los 9
  estados que pidió Yesid, con su explicación y lo que encontró, en la estructura
  común del buzón (`resultado_para_el_motor`, `informar_al_motor`). Va directo al
  motor, con la llave del agente, y además deja la línea `RESULTADO_BOT {…}` en el
  registro, por si la llamada no llegó. Desde la consola no hay motor y no hace
  nada de eso.
- **La evidencia del envío** (el PDF del aviso) se sube también al motor
  (`subir_evidencia`); la del PC queda siempre.
- **Lo que no cambió:** el robot solo da OK después de ver el aviso «Respuesta de
  glosa enviada» y guardar su foto. «Enviar sin Nota de Ajuste» sigue siendo de
  una sola factura (`--solo`), y queda con el usuario de Windows y la hora.

**El PDF de soporte en la respuesta inicial** (lo que enseñó la HUS554729 el
05-11-2026). Sin el PDF, la fila no queda lista y no se puede enviar.
- **Cómo se ve en la celda SOPORTE DE RESPUESTA:** hay 3 botones: ver, subir (la nube) y
  limpiar.
  - Sin PDF, «ver» y «limpiar» están apagados y la nube está en rojo.
  - Con PDF, los tres se encienden en azul.

  La ventana «SOPORTE - Cargar archivos» no existe hasta que se pulsa la nube. Su
  EXAMINAR pasa a GUARDAR al elegir el archivo, y después sale «Carga de archivo
  exitosa».
- **Lo que pasó:** el robot de esa mañana hacía clic en GUARDAR apenas aparecía.
  Puso ✓ en las 49 glosas y el portal no guardó ningún PDF; a mano sí quedaban. La
  causa se dedujo por los tiempos y no está comprobada.
- **Lo que hace ahora el robot:**
  - espera 1,5 segundos antes de GUARDAR;
  - **comprueba** que se encienda «ver»;
  - si no se enciende, lo intenta otra vez, y si tampoco se detiene y dice lo que
    mostró el portal;
  - no vuelve a subir el PDF a una glosa que ya lo tiene;
  - en la primera subida de cada factura deja foto y HTML de cada paso
    (`dbg_soporte_1_abierta`, `_2_elegido` y `_3_guardado`), para calibrar sin pedir
    volcados.
- **La carpeta de los PDF:** en el campo va **la carpeta**, no el PDF.
  - Si se da la carpeta y el PDF de una factura no está, la factura no se toca.
  - Si no se da carpeta, el robot avisa al empezar y solo pone el valor y el texto.

### Selectores del portal (hallazgos del volcado `--explorar`, 2026-07-01)

- **Framework: React + Material-UI (MUI).** Las clases CSS son **hasheadas/inestables**
  (`jss48`, `css-mfslm7`) y los ids son **auto-generados** (`:r4g:`) → **NO usar como
  selectores**. Usar **texto/rol** (`get_by_role("button", name=...)`) y estructura de
  tabla.
- **Módulo:** el link `CONSULTAR CUENTAS MÉDICAS GLOSADAS` apunta a
  `/dashboard/applications/auditoria-de-cuentas-medicas/GESTION-RESPUESTAS-GLOSAS`
  (ya es `PORTAL_MODULO`).
- **Botones estables por texto** (MUI, `<button>` con label visible):
  `SUBSANAR GLOSA`, `ENVIAR SUBSANACIÓN`, `CÓDIGO SUBSANACIÓN`, `VOLVER`. El botón que
  **envía** la subsanación es **`ENVIAR SUBSANACIÓN`** (arriba a la derecha); arranca
  **`Mui-disabled`** y sólo se habilita cuando **todos** los ítems tienen valor +
  observación y (normalmente) su **soporte PDF** cargado. `ACEPTAR TOTAL RATIFICADO`
  **NO** es el botón de envío de esta pantalla.
- **Tabla:** un solo `<table>` **ancho** (scroll horizontal) con ~24 columnas
  (`ÍTEM … SOPORTE DE SUBSANACIÓN`). Se opera por **fila** (`tbody tr`) mapeando por
  el índice de la columna (headers `th` conocidos). Índices usados:
  `COL_TECNOLOGIA=2` (botón `+`), `COL_VALOR_ACEPTADO=19`, `COL_OBSERVACION=21`,
  `COL_SOPORTE=22`. **No es acordeón:** el `+` inserta una sub-fila de detalle
  (`following-sibling::tr[1]`) y pueden quedar varias abiertas a la vez.
- **Campos por ítem:** el valor aceptado es un `<input class="MuiInputBase-inputAdornedEnd">`;
  la observación abre un **modal** (única `textarea:visible`) que se confirma con
  `ACEPTAR`. La celda **SOPORTE** tiene 3 `MuiIconButton` dentro de
  `<span aria-label=…>`: `Ver documentos`, el de **subir** (nube; su aria-label cambia
  con el estado, ej. `Soporte cargado`) y `Limpiar soporte` → el de subir es el **2º**.
  La paginación sí tiene aria-label (`Ir a la página anterior/siguiente`).
- **Pendiente crítico:** el volcado de la **grilla** (lista de facturas) salió de
  `/dashboard` (Inicio), no de la grilla → falta el selector del **link de la
  factura**. Y falta ver **`CÓDIGO SUBSANACIÓN`** (si es carga masiva, evita el
  clic-por-ícono de cada uno de los 185 ítems y hace el bot MUCHO más robusto).
- Nota: el volcado se ve con "mojibake" (`ÃTEM`) en la consola de PowerShell, pero el
  archivo está en **UTF-8** correcto — es solo cómo lo muestra `Get-Content`.

### Mapa de campos: Excel del extractor → portal

| Campo del portal (subsanación) | De dónde sale |
|---|---|
| `VALOR RATIFICADO ACEPTADO IPS` | `Valor Aceptado` del Excel (**$0** en rechazo total) |
| `OBSERVACIONES DE SUBSANACIÓN` (modal, ≤1000 chars) | `Detalle Respuesta` del Excel (832 chars, entra) |
| `SOPORTE DE SUBSANACIÓN` (PDF) | El mismo **Trámite de Objeción** PDF de la factura (`--soportes <carpeta>/<factura>.pdf`), subido en cada ítem |
| — | `Código Respuesta` (RE9901) y `Código Glosa`: referencia, no se tipean en esta pantalla |

## 7) Riesgos / decisiones abiertas

1. **reCAPTCHA en el login** (riesgo #1): se maneja con **sesión persistida** +
   login asistido a mano la primera vez. No se usan servicios de resolución de
   captcha de terceros.
2. **Formulario de respuesta:** ✅ RESUELTO y PROBADO (ver §6) — es una **subsanación**
   que se llena **por glosa**, no por ítem: cada ÍTEM padre tiene el botón `+` que al
   expandir revela **1..N sub-filas de glosa** (las tecnologías 799/dispositivos traen
   2: `TA0201` + `TA0601`). Hay que responder **TODAS** las sub-filas (valor `$0` +
   observación en modal + soporte PDF por glosa) o el envío no se habilita. En
   `HUS0000510639`: 15 ítems → **21 glosas** → 36 filas ("1–36 de 36"). Cierre en 2
   pasos: (a) elegir el **`CÓDIGO SUBSANACIÓN`** en el dropdown de abajo (opciones
   `RE9602 INJUSTIFICADA` / **`RE9901 SUBSANADA TOTAL`**; para glosa ratificada total
   se elige **RE9901**), lo que pone **verde** el botón; (b) **`ENVIAR SUBSANACIÓN`**
   (arriba a la derecha). El bot hace todo esto: sube el mismo Trámite PDF por glosa
   con `--soportes` y elige el código con `--codigo RE9901` (default).
3. **Selectores del DOM:** los botones de ícono (`+` expandir, libro/chat de
   observación, nube de soporte, check de valor) no tienen texto → hace falta el
   volcado de `--explorar` (o iterar en un piloto) para fijar sus selectores.
4. **Doble ronda (respuesta / subsanación):** confirmado — el flujo actual es la
   **subsanación** (2ª ronda tras la ratificación de la EPS).
5. **Idempotencia:** leer el estado real de la grilla (`FECHA DE RESPUESTA IPS` /
   `FECHA RESPUESTA SUBSANACIÓN`), nunca un flag propio; `--saltar-csv`/estados
   terminales como en COOSALUD (pendiente de sumar cuando se calibre el flujo).

## 8) Reglas que el asistente NO debe romper

1. **Nunca confundir MUTUAL SER con COOSALUD / SIMED / DGH.** Plataformas distintas.
2. **Nunca commitear passwords ni usuarios.** Solo en variables de entorno.
3. **Nunca incluir el identificador del modelo** en commits, PRs o código pusheado.
4. **Antes de un masivo, SIEMPRE un piloto** (`--solo HUS<n> --con-cabeza`).
5. **Cuando el usuario diga "SUBE / RESPONDE",** verificar primero que el asistente
   pueda (no tiene acceso al portal ni a Windows); si no, dar el comando para que lo
   corra el usuario.
