# Prueba del piloto del agente de bandeja en el PC de cartera

**Para qué sirve.** Probar el piloto con **una glosa real**, con la IA real del
motor, y medir tiempos y calidad sin enviar correos, sin radicar y sin dejar la
glosa como respondida.

**Qué hace el piloto.** Toma una glosa abierta, revisa los soportes de su
factura y deja el escrito en la bandeja de aprobación humana. La decisión final
sigue siendo de una persona.

---

## 1. Requisitos antes de empezar

1. **El piloto debe estar en el motor del PC.** El piloto ya está fusionado en
   `motor-glosas` (PR #1547) y desplegado. El endurecimiento de la Fase 0 del
   agente (17-12-2026: el modo borrador, la glosa que queda igual si algo falla,
   el freno sin índice de soportes y los demás hallazgos de la auditoría del
   piloto) va en su propio PR. Para probar con él, ese PR tiene que estar
   fusionado. Después:
   - espere al autodespliegue (cada 5 minutos), o
   - corra `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` en una
     sesión normal y sin bots corriendo.

   **Cómo confirmar que quedó:** el motor debe responder en
   `http://127.0.0.1:8080`. Las rutas nuevas son
   `POST /agente/bandeja/preparar/{glosa_id}` y
   `POST /agente/bandeja/siguiente`.

2. **La IA real debe estar cargada.** Revise `tools\ESTADO_MOTOR.cmd` o
   `http://127.0.0.1:8080/sistema/ia-presence`. Groq (y Anthropic si se usa)
   debe decir «cargada». No muestre claves en pantalla ni en el chat.

3. **El índice de soportes debe estar listo, y la factura debe tener
   soportes en él.** Si el índice se está armando, si el motor no alcanza el
   servidor de soportes, si el índice está vacío o si la factura no tiene
   ningún soporte, el piloto no llama a la IA: anota `OMITIDA` en su bitácora
   y no toca la glosa. Se comprueba en el paso 3.

4. **Escoja UNA glosa de prueba.** En la Bandeja (`/v2`, pestaña «Abiertas»,
   alcance «Las mías», un usuario auditor, coordinador o administrador):
   - que esté abierta (no cerrada, no `RESPONDIDA`, no `ENVIADA`);
   - que no tenga decisión de la entidad;
   - que **no tenga un escrito real** (que el escrito esté vacío o sea solo un
     letrero como «requiere soportes»);
   - que tenga soportes en el índice;
   - anote el número de la glosa (`#glosa`), no el nombre del paciente.

   Puede comprobarlo con el paso 3. Una glosa de una factura con pocos
   soportes es más fácil de revisar para medir calidad.

5. **No pulse «Liberar»** sobre la glosa de prueba hasta que termine de
   revisar. «Liberar» es el clic humano que la pasa a `RESPONDIDA`. El piloto
   no lo hace.

6. **No reinicie el motor** durante la prueba. El trabajo corre por detrás en
   la memoria del servidor; si el motor se reinicia, el trabajo se pierde. La
   glosa no queda a medias: el piloto no guarda nada hasta el final, y la
   próxima vez que se prepare esa glosa, el trabajo caído se cierra solo
   (después de 45 minutos).

7. **Un trabajo pesado por persona.** Mientras corre la prueba, el usuario
   que la lanzó no puede lanzar otro trabajo por detrás (otro análisis, otro
   re-análisis): el motor deja uno por persona a la vez. Haga la prueba con un
   usuario que no esté analizando otra cosa.

---

## 2. Abrir sesión y obtener el token (PowerShell)

Abra **PowerShell en sesión normal (sin administrador)**. El motor del PC
escucha en `127.0.0.1:8080`. Pegue esto; le pedirá correo y clave sin
mostrarla:

```powershell
$base = "http://127.0.0.1:8080"
$correo = Read-Host "Correo del motor"
$segura = Read-Host "Clave del motor" -AsSecureString
$puntero = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($segura)
$clave = [Runtime.InteropServices.Marshal]::PtrToStringAuto($puntero)
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($puntero)
$form = @{ username = $correo; password = $clave }
Remove-Variable clave, segura
$token = (Invoke-RestMethod -Method Post -Uri "$base/token" -Body $form -ContentType "application/x-www-form-urlencoded").access_token
$H = @{ Authorization = "Bearer $token" }
Remove-Variable form
"Token listo"
```

**Si la cuenta tiene doble clave (2FA):** la primera petición responde 401 con
el aviso «2FA requerido». Vuelva a correr el inicio de sesión agregando el
código de 6 dígitos al formulario:

```powershell
$segura = Read-Host "Clave del motor" -AsSecureString
$puntero = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($segura)
$clave = [Runtime.InteropServices.Marshal]::PtrToStringAuto($puntero)
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($puntero)
$totp = Read-Host "Código de 6 dígitos"
$form = @{ username = $correo; password = $clave; totp = $totp }
Remove-Variable clave, segura, totp
$token = (Invoke-RestMethod -Method Post -Uri "$base/token" -Body $form -ContentType "application/x-www-form-urlencoded").access_token
$H = @{ Authorization = "Bearer $token" }
Remove-Variable form
"Token listo"
```

El token dura 8 horas. No lo guarde en archivos del repositorio ni lo pegue en
el chat. El inicio de sesión tiene límite de 5 intentos por minuto.

---

## 3. Comprobaciones previas (antes de tocar la glosa)

```powershell
# 1) Claves de IA cargadas (no muestra las claves)
Invoke-RestMethod "$base/sistema/ia-presence" | ConvertTo-Json -Depth 4

# 2) Índice de soportes: debe decir construyendo = False y facturas_indexadas > 0
Invoke-RestMethod "$base/soportes-auto/stats" -Headers $H |
  Select-Object construyendo, facturas_indexadas, ultimo_escaneo

# 3) Ponga aquí el número de la glosa escogida
$id = 12345

# 4) Cómo estaba la glosa ANTES
$antes = Invoke-RestMethod "$base/glosas/$id" -Headers $H
$antes | Select-Object id, factura, eps, estado, workflow_state, numero_radicado,
  consecutivo_dgh, fecha_decision_eps, valor_recuperado, valor_aceptado,
  codigo_respuesta, dictamen_generado_en,
  @{n='largo_dictamen';e={($_.dictamen | Out-String).Trim().Length}}
```

- El largo del dictamen debe ser 0, o el texto no debe ser un escrito real.
  Si ya tiene un escrito real, **escoja otra glosa**: el piloto responderá
  `ya_tiene_respuesta` y no cambiará nada.
- Mire los soportes de la factura (solo tipos y cantidades):

```powershell
$sop = Invoke-RestMethod "$base/bandeja-glosas/$id/soportes" -Headers $H
$sop | ConvertTo-Json -Depth 4
```

- Anote cuántas glosas hay en «Para aprobar» antes:

```powershell
(Invoke-RestMethod "$base/bandeja-glosas/resumen?alcance=mias" -Headers $H).para_aprobar.glosas
```

- Anote la bitácora del piloto de esta glosa antes (normalmente vacía):

```powershell
Invoke-RestMethod "$base/autopilot/bitacora?glosa_id=$id" -Headers $H | ConvertTo-Json -Depth 5
```

Si el índice está construyendo, espere. El piloto registrará `OMITIDA` y no
cambiará la glosa.

---

## 4. Lanzar la prueba y medir el tiempo

Se prepara la glosa escogida (una sola). El motor contesta enseguida `202`
con un número de trabajo y sigue analizando por detrás; así el túnel no corta
la IA real aunque tarde más de 100 segundos.

```powershell
$reloj = [Diagnostics.Stopwatch]::StartNew()
$r = Invoke-RestMethod -Method Post -Uri "$base/agente/bandeja/preparar/$id" -Headers $H
$tid = $r.trabajo_id
"Trabajo: $tid"
$r | ConvertTo-Json -Depth 5
```

**Seguimiento** (cada 5 segundos). No cierre la ventana ni lance otro trabajo
para la misma glosa:

```powershell
do {
  Start-Sleep -Seconds 5
  $e = Invoke-RestMethod -Uri "$base/por-detras/$tid" -Headers $H
  "Estado: $($e.estado) - $($e.segundos) s"
} while ($e.estado -eq "en_curso")
$reloj.Stop()
"Tiempo total medido en el PC: {0:N1} s" -f $reloj.Elapsed.TotalSeconds
```

El campo `estado` del trabajo pasa de `en_curso` a `listo`. El tiempo total
que se reporta es el del cronómetro de arriba. Para comparar con el tiempo que
midió el motor, busque la línea del trabajo en el registro:

```powershell
Select-String -Path "C:\motor-glosas\repo\data\servidor.log" -Pattern "POR DETRÁS $tid" |
  Select-Object -Last 2
```

La línea «terminó en X s» es el tiempo del servidor.

**Bajar la respuesta del trabajo:**

```powershell
$resp = Invoke-WebRequest -Uri "$base/por-detras/$tid/respuesta" -Headers $H -UseBasicParsing
$resultado = $resp.Content | ConvertFrom-Json
$resultado | ConvertTo-Json -Depth 8
```

Si la petición falla con un error HTTP, copie el mensaje que salga (no copie
datos de pacientes) y revise el registro del motor.

**Qué significa cada resultado:**

| `estado` en la respuesta | Qué pasó | Qué revisar |
|---|---|---|
| `lista_para_revision` | Quedó el borrador para una persona | Es el resultado esperado |
| `sin_glosas` | No había glosa abierta para preparar con ese alcance | Se usó `/siguiente`; con `/preparar/{id}` no debería salir |
| `ya_lista_para_revision` | Ya estaba en la bandeja de aprobación con escrito | No se tocó |
| `ya_tiene_respuesta` | Ya tenía un escrito real | No se reemplazó; escoja otra glosa |
| `cerrada` | Cerrada, `RESPONDIDA` o `ENVIADA` | No se tocó |
| `con_decision_de_la_entidad` | La entidad ya decidió | No se tocó |
| `soportes_en_construccion` | El índice se está armando | Espere y repita |
| `soportes_no_disponibles` | El motor no alcanza el servidor de soportes, el índice está vacío o no se pudo consultar | No se llamó a la IA; el mensaje dice por qué |
| `sin_soportes` | El índice no tiene ningún soporte de esa factura | No se llamó a la IA; revise que la factura esté radicada en el servidor |
| `en_curso` | Ya hay otro trabajo con esa glosa (en este proceso o en otro) | Espere a que termine |
| `sin_respuesta` | El motor no dejó un escrito real | No pasó a aprobación humana; la glosa quedó exactamente como estaba; `faltan` dice qué pidió el motor. `/siguiente` no la vuelve a tomar en 24 horas (pedida por su número, sí) |
| `cambio_durante_el_analisis` | Alguien cambió la glosa mientras corría la IA | El piloto no guardó su borrador para no pisar ese cambio; `campos_cambiados` dice cuáles |
| `sin_permiso` | La glosa es de otra persona | No se tocó |
| `error` | Falló el análisis | La glosa queda como estaba; mire el mensaje y el registro |

En `lista_para_revision` mire en el JSON: `modelo`, `confianza`, `riesgo`,
`veredicto` (la calificación del motor: `LISTO` o `NO_LISTO`, y cuántos
motivos), `soportes` (estado del índice, total, exigidos, citados, tipos),
`soportes_leidos`, `soportes_en_el_indice`, `avisos` y `pasos`. Si el motor lo
calificó `NO_LISTO`, el borrador igual queda para revisión, pero la nota y el
mensaje lo dicen: revíselo antes de liberarlo.

---

## 5. Comprobaciones después de la prueba

### 5.1 La glosa NO quedó respondida ni enviada ni radicada

```powershell
$despues = Invoke-RestMethod "$base/glosas/$id" -Headers $H
$despues | Select-Object id, estado, workflow_state, numero_radicado, consecutivo_dgh,
  fecha_decision_eps, valor_recuperado, valor_aceptado, codigo_respuesta,
  dictamen_generado_en
```

Debe cumplirse:

- `estado` sigue siendo el mismo estado abierto de antes (por ejemplo
  `RADICADA`). **No** puede ser `RESPONDIDA` ni `ENVIADA`.
- `numero_radicado`, `consecutivo_dgh`, `fecha_decision_eps` y
  `valor_recuperado` quedan iguales a `$antes`.
- `valor_aceptado` y `codigo_respuesta`: compárelos con `$antes`. Si el
  resultado fue `lista_para_revision`, el borrador puede traer el código que
  propone el motor (por ejemplo `RE9901`). Con cualquier otro resultado
  (`sin_respuesta`, `error`, los de soportes o `cambio_durante_el_analisis`),
  **los dos tienen que quedar iguales a `$antes`**: el piloto no guarda nada.
- No cambió el radicado de la factura.

El piloto no llama a correo ni a radicación. Aun así, confirme en pantalla que
la glosa sigue en la bandeja de trabajo y que no salió ningún envío.

### 5.2 El borrador quedó en la bandeja de aprobación humana

```powershell
$b = Invoke-RestMethod "$base/autopilot/borradores?limite=500" -Headers $H
$b.borradores | Where-Object { $_.glosa_id -eq $id } | Format-List
```

Debe aparecer con `workflow_state = PENDIENTE_APROBACION_HUMANA`, el modelo, la
confianza y la nota que empieza por «Agente de bandeja: respuesta preparada
para revisión humana».

También puede verlo en la pantalla: `/v2` » Bandeja » pestaña «Para aprobar»,
con la glosa abierta. Allí revise la nota y el escrito. **No pulse «Liberar»**
mientras hace la prueba.

```powershell
Invoke-RestMethod "$base/bandeja-glosas/$id" -Headers $H | ConvertTo-Json -Depth 6
```

### 5.3 La bitácora del piloto y la auditoría

```powershell
# Bitácora de decisiones del piloto para esta glosa
Invoke-RestMethod "$base/autopilot/bitacora?glosa_id=$id" -Headers $H | ConvertTo-Json -Depth 6

# Registro de auditoría de la glosa
Invoke-RestMethod "$base/audit/glosa/$id" -Headers $H | ConvertTo-Json -Depth 6
```

Debe haber una decisión `CANDIDATA` (o `SIN_RESPUESTA`/`ERROR` si no quedó)
con:

- `actor`: el correo de quien lanzó la prueba;
- `modelo_utilizado`: el modelo que escribió;
- `soportes_analizados`: solo tipos, como `soporte:HC`, `soporte:FACTURA`;
  **no** deben salir nombres de archivo ni del paciente.

En la auditoría debe estar la acción `AGENTE_BANDEJA_PREPARAR` con la glosa, la
cantidad de soportes, los leídos y el modelo.

### 5.4 Calidad del escrito con las herramientas del motor

```powershell
# Ficha de la bandeja: veredicto del motor y motivo
Invoke-RestMethod "$base/bandeja-glosas/$id" -Headers $H | ConvertTo-Json -Depth 6

# Auto-auditoría del dictamen: hallazgos de calidad
Invoke-RestMethod "$base/glosas/$id/auditoria" -Headers $H | ConvertTo-Json -Depth 6
```

Revise en la ficha:

- `veredicto`: `LISTO`, `NO_LISTO` o `SIN` (sin calificar), y su motivo;
- `dictamen_stale`: si el escrito quedó desactualizado frente a los datos;
- los avisos que devolvió la respuesta del piloto.

### 5.5 Calidad del escrito con ojos humanos

Abra el escrito en la Bandeja y revíselo contra la glosa y los soportes. Use
esta lista y anote cada punto:

- [ ] Responde la causal de la glosa, no otra cosa.
- [ ] Cita soportes concretos que sí existen en la factura.
- [ ] Cita normas que corresponden y están vigentes.
- [ ] Las cifras (valores, fechas, códigos) coinciden con la glosa y la
      factura.
- [ ] No inventa hechos, soportes ni citas.
- [ ] El tono es respetuoso y claro para la entidad.
- [ ] La extensión es la justa: ni un texto vacío ni relleno.
- [ ] Cuánto le falta para poder enviarlo: nada / corrección menor /
      corrección de fondo.
- [ ] Si lo hubiera escrito una persona, cuánto habría tardado (minutos).

Tome como **señal de paso** que el borrador termine en
`PENDIENTE_APROBACION_HUMANA`, que no cambie el estado a respondida ni el
radicado, y que el escrito sirva con correcciones menores, sin cifras ni citas
inventadas.

---

## 6. Qué hacer al terminar

- **Si el borrador le sirve:** déjelo en «Para aprobar» para que lo revise y,
  si decide usarlo, lo libere o lo responda como siempre.
- **Si no lo quiere dejar:** pulse «Devolver a revisión» o llame:

```powershell
Invoke-RestMethod -Method Post -Uri "$base/autopilot/devolver/$id?motivo=Prueba%20del%20piloto" -Headers $H
```

Eso la saca de «Para aprobar» y la deja en `RADICADA` sin radicar nada. El
escrito generado queda guardado; por eso el piloto no volverá a elegir esa
glosa (ya tiene escrito real). No edite la base a mano con el motor corriendo.

- **Anote los resultados** en la bitácora del tema, sin nombres de pacientes ni
  datos identificables: número de glosa, tiempo total, tiempo del servidor,
  modelo, soportes leídos, veredicto, avisos, calidad (lista de 5.5) y
  decisión (dejar o devolver).
- **Cierre la sesión** de prueba si quiere: `POST /auth/logout` con el mismo
  encabezado `$H` (opcional; el token vence solo).

---

## 7. Plantilla para anotar la medición

| Dato | Valor |
|---|---|
| Fecha y hora | |
| Glosa # / factura / entidad / causal | |
| Quién lanzó la prueba | |
| Tiempo total en el PC (s) | |
| Tiempo del servidor (s, registro) | |
| Modelo | |
| Confianza | |
| Soportes: total / exigidos / citados / leídos / en índice | |
| Veredicto del motor y avisos | |
| Estado final de la glosa | |
| ¿Cambió estado, radicado o decisión? | |
| Calidad (lista 5.5) | |
| Correcciones necesarias y minutos | |
| Tiempo manual de referencia (min) | |
| Decisión: dejar o devolver | |

---

## 8. Sin consola: la pantalla «Agente de IA» (Fase 5, 17-12-2026)

Desde la Fase 5 todo lo de arriba se hace en la página nueva, sin PowerShell. Está en
el menú **2 · Responder → Agente de IA** (con la etiqueta «En prueba»). La ven el gestor
(con sus glosas, la regla de «Las mías») y coordinación (todas). Consulta no la tiene.

1. **Lanzar.** «Tomar la siguiente glosa» o «Preparar esta glosa» con el número de la
   glosa. Tarda minutos: la pantalla dice cuánto lleva y se puede seguir en otra.
2. **Abrir el trabajo.** En «Por aprobar» sale el trabajo. «Abrir» muestra el resumen,
   lo que falta, lo que impide liberarlo (en rojo) y lo que hay que mirar (en ámbar), el
   borrador completo, los pasos y la evidencia. El título del escrito dice de quién es:
   - «El borrador del agente», si es el mismo que dejó el agente;
   - «El borrador del agente, cambiado después», si alguien lo cambió después;
   - «El escrito que la glosa tiene ahora», si el trabajo no guardó la huella de un
     borrador.
3. **Si espera datos,** se contesta el cuestionario ahí mismo y el agente vuelve a
   preparar la glosa.
4. **Aprobar y liberar.** Aprueba exactamente el borrador que se ve. Si alguien lo cambió
   mientras tanto, el motor pide volver a mirarlo. Si el verificador lo frena, aparece
   «Aprobar igual» (G-79), y queda escrito que fue decisión de la persona.
5. **Rechazar** pide el motivo y devuelve la glosa a revisión manual.
6. **Preparar radicación** muestra la lista de chequeo y por dónde se radica la entidad.
   No radica nada.
7. **Radicar.** En el modo de siempre (asistido) la pantalla dice «El agente no la
   radica» y los pasos de «Marcar radicada». Solo con `AGENTE_MODO=completo` y en las
   entidades con robot que escribe la respuesta (FOMAG, SIMED, DUSAKAWI, GENESIS) pide el
   GI del día y le pasa la glosa al robot, como el botón «🤖 Radicar» de la Bandeja.
8. **Seguimiento** dice si la entidad ya la tiene radicada. Cuando sí, el trabajo se
   cierra con el número y el comprobante.
9. **Ver lo que cambió** compara el borrador del agente con el escrito de ahora (las
   palabras quitadas y agregadas). Así se ve qué corrige la persona.

Coordinación ve arriba las métricas de los últimos 30 días, sin datos de pacientes:
trabajos, los que esperan a una persona, aprobados, corregidos antes de aprobar,
rechazados, el tiempo por trabajo, por qué se detuvieron y los días de la recepción a la
respuesta con el agente y a mano.


## 9. Responder una entidad completa (Fase 6, 18-12-2026)

Para no ir factura por factura (lo pidió Yesid el 18-12-2026, G-81). Está arriba en la
misma pantalla **Agente de IA**, en el recuadro «Responder una entidad completa». La usan
el gestor (con sus facturas) y coordinación. También se llega con el botón **«Responder
una entidad completa»** de la barra de arriba de «Mis glosas», «Vencimientos» y las demás
pantallas de siempre, donde antes estaba el robot de «Lo urgente de hoy». Ese cajón se
sigue abriendo con la tecla A o desde el buscador de acciones (Ctrl K).

1. **Escoger la entidad.** La lista trae las entidades con glosas abiertas, con cuántas
   tiene cada una, y SANITAS siempre («con el Excel que mandó»).
2. **Subir el Excel de la entidad, si lo pide.** Hoy solo SANITAS: el `900006037.xlsx` que
   mandó. Si falta, el motor lo dice y no arma el lote. Si la entidad no usa Excel, no se
   sube nada.
3. **Armar el lote.** No gasta IA ni cambia ninguna glosa. Sale el tablero: cada factura
   con su estado (lista, NO LISTO con el motivo, sin escrito, sin calificar, ya radicada)
   y, en ámbar, las facturas del Excel que no están en su Bandeja. Con una sola que
   falte, el Excel no sale, porque la entidad recibe su Excel con todas las facturas:
   primero se importa (o se pide a quien la tiene asignada).
4. **Preparar con el agente.** Antes de empezar dice cuántas glosas pasan por la IA y
   cuánto cuesta más o menos en dólares, y cómo va el mes. Corre por detrás y dice
   cuántas lleva; se puede seguir en otra pantalla. «Detener» lo para entre una glosa y
   la siguiente, y la próxima vez sigue donde iba. Las que ya tienen escrito no gastan IA.
5. **Revisar el tablero.** «Abrir» lleva a la glosa en la Bandeja para corregir lo que
   esté NO LISTO. «Actualizar» vuelve a leer el tablero.
6. **Enviar una prueba al buzón** (recomendado la primera vez): manda el correo completo
   al buzón del hospital y baja la constancia. No libera ni radica nada.
7. **Enviar a la entidad.** Se escribe el GI del día y se oprime una vez. La pantalla
   pregunta con cuántas facturas, cuánto y qué GI. Sale el correo con el Excel lleno y un
   PDF por factura, las facturas quedan radicadas con ese GI y baja el ZIP del GI. Las
   NO LISTO y las sin calificar solo van si se marca «Incluir las NO LISTO» («Enviar
   igual», G-79).

Debajo de la entidad salen los **últimos lotes** (coordinación ve los de todos, con quién
los armó); cada uno se abre con un clic. Si el gestor se fue a otra pantalla mientras el
agente preparaba, al volver a «Agente de IA» le aparece abierto su último lote sin
enviar.

Si algo cambió desde que se armó el tablero (otro escrito, una glosa que se radicó o
quedó lista), el motor no envía nada y pide «Actualizar» para ver el tablero de ahora.
Si la entidad no contesta por correo, el lote deja los escritos listos y la pantalla
dice que se radique por su canal en «Radicar respuestas».

## 10. El tono y los pedidos repetidos (Fase 7, 18-12-2026)

- **El tono del escrito del agente** se escoge en el PC con la variable `AGENTE_TONO`, en el
  `.env` del motor: `conciliador`, `neutral` o `firme`, los mismos tres de «Analizar glosa».
  Sin ella, el agente escribe con el tono de siempre del motor. En una ratificación el
  motor ya escribe firme. El agente siempre defiende: aceptar es de una persona (MG-25).
- **Si la pantalla se queda sin respuesta** y se vuelve a oprimir «Tomar la siguiente
  glosa» o «Preparar esta glosa», el motor devuelve el mismo trabajo, no toma otra glosa ni
  gasta otra vez la IA. Si el primero sigue corriendo, la pantalla lo espera y muestra su
  resultado. Si ya terminó hace rato, o el motor se reinició, dice «Ese pedido ya se hizo»
  y abre ese trabajo.
- En cada trabajo, el paso que escribe el borrador dice cuántos tokens de la IA gastó
  (Claude y Groq).
