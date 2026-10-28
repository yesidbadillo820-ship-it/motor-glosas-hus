### La red del HUS SÍ alcanza Vertex: Claude responde, falta la cuota de Google (27-10)

**De dónde salió.** Yesid recargó créditos en Anthropic y el motor seguía sin
cargar dictámenes con Claude: «antes recargue unos token y me dejo cargar los
ditamenes en el motor con claude sonnet pero ahora no lo hace». Después insistió
en que no se quedara en el «no»: «tenemos que buscar soluciones que no
comprometan el motor… busca en millones de escenarios y dame soluciones que no
comprometan ni la informacion ni el codigo del motor pero si permita usar los
token de claude».

Tenía razón: la solución ya estaba construida desde el 20-10 (la ruta Vertex) y
no se le estaba ofreciendo. Se retomó ese camino.

**Lo que se comprobó, con pruebas suyas en el PC (esto es lo importante).**

La conclusión del 20-10 queda completada: la red corta `api.anthropic.com`,
pero **sí deja pasar Vertex**. Una llamada de verdad al modelo desde el PC de
cartera llegó hasta Google y volvió con respuesta. No se cortó la conexión.

Eso confirma que la ruta Vertex es viable, y que no hay que tocar el filtro del
hospital ni pedirle nada a Sistemas.

**Lo que quedó configurado en el PC (sesión normal, sin administrador).**
- Proyecto de Google: **`motor-glosas-hus`**, con la cuenta
  `yesidbadillo820@gmail.com`.
- En el Model Garden quedó habilitado **Claude Sonnet 5.5**
  (`claude-sonnet-5-5`), en «Casos de uso estándar».
- **No se usó clave JSON de cuenta de servicio.** La organización de Google lo
  impide con la política `iam.disableServiceAccountKeyCreation`, y el propio
  aviso de Google recomienda otra forma. Se usó la que Google aconseja: las
  credenciales del propio usuario (ADC), con el Google Cloud CLI instalado en
  el PC:
  ```
  gcloud auth application-default login
  gcloud auth application-default set-quota-project motor-glosas-hus
  ```
  La credencial quedó en
  `C:\Users\cartera\AppData\Roaming\gcloud\application_default_credentials.json`.
- El motor **no necesita cambios de código** para esto: `AnthropicVertex` no
  recibe credenciales explícitas, así que la librería de Google toma sola la
  credencial del usuario. En el `.env` basta con no poner
  `GOOGLE_APPLICATION_CREDENTIALS`, y el puente de `config.py` solo exporta esa
  variable si trae valor.

**Lo que falta, y por qué todavía no se prendió.**

Google arranca **todos** los modelos de Anthropic con cuota **0** en un
proyecto nuevo. La llamada de prueba contestó:

```
429 RESOURCE_EXHAUSTED — Quota exceeded for
online_prediction_input_tokens_per_minute_per_base_model
with base model: anthropic-claude-sonnet-5-5
```

Se probó también en `europe-west1` y `asia-southeast1`: el mismo 429. En la
pantalla de Cuotas, los 28 renglones de Claude están en 0 (Mistral Codestral sí
tiene 110.000, así que no es un bloqueo general). Todos dicen «Ajustable: Sí».

**El `.env` se dejó quieto a propósito.** Si se pone `IA_RUTA_CLAUDE=vertex`
antes de tener la cuota, el motor intentaría Claude y fallaría con ese mismo
429 en cada dictamen. Mientras tanto sigue con Groq, sin que el auditor haga
nada.

**La solicitud de cuota, enviada el 28-10 a las 8:30.**

En la lista de cuotas **no aparece** `anthropic-claude-sonnet-5-5`: es un
modelo nuevo y Google todavía no publicó su renglón (la propia pantalla avisa
que los valores por defecto se están actualizando, de 2 a 3 semanas). Lo que sí
está listado es el genérico `anthropic-claude-sonnet` y los `sonnet-4-5` y
`sonnet-4-6`.

Por eso se pidieron **cinco cuotas**, de 0 a **200.000** tokens por minuto, en
el caso **ID ba171c5c-0075-4c97-93a5-82d9c645caeb**:
- `anthropic-claude-sonnet` (el genérico, que suele cubrir toda la familia):
  Global y US multi-region;
- `anthropic-claude-sonnet-4-6`: Global, US multi-region y `us-east5`.

Si el genérico alcanza a cubrir el 5.5, se usa ese. Si no, se arranca con
**Sonnet 4.6**, que sirve igual para los dictámenes y solo cambia una línea del
`.env` (`VERTEX_ANTHROPIC_MODEL`).

**Google la negó el mismo 28-10, a los pocos minutos** (correo de
`cloudquota@google.com`, caso `#076caa49325d4ee1b6`):

> «Unfortunately, we are unable to grant you additional quota at this time.
> If this is a new project please wait 48h until you resubmit the request or
> until your Billing account has additional history.»

No es un no definitivo: es que el proyecto es nuevo y la cuenta de facturación
no tiene historial de uso. Google sugiere además hablar con un representante de
ventas.

#### PENDIENTE

- **Volver a pedir las mismas cinco cuotas el viernes 30-10** (48 horas
  después), igual que el 28.
- **Si la niegan otra vez**, responder al correo del caso
  `#076caa49325d4ee1b6` explicando el uso y pidiendo un mínimo para arrancar
  (50.000 tokens por minuto bastan):
  > Institutional internal use: generating technical-legal responses to medical
  > billing disputes for a public hospital in Colombia. The project has active
  > billing. We need a minimal quota to start.
- **Lo que Google alegó NO corresponde.** Se revisó la cuenta de facturación
  el 28-10 y tiene historial de sobra:
  - cuenta «motor glosas», ID `01B560-7DCA51-8387E3`, tipo Directa;
  - estado **Activo**;
  - **gasto de US$836 en los últimos 30 días**.

  Las dos «verificaciones de estado» que marca la consola son solo
  recomendaciones (dar acceso a informes de facturación y tener más de un
  administrador), no problemas que frenen nada. Las alertas de presupuesto
  están en verde.

  Con eso se respondió al correo del caso `#076caa49325d4ee1b6`, sin esperar
  las 48 horas, citando el ID de la cuenta, el estado y el gasto, y pidiendo un
  mínimo de 50.000 tokens por minuto para arrancar.

  **El reclamo escaló a un caso de soporte con persona asignada:
  `#76978865` — «Quota Increase Request For motor-glosas-hus»**, abierto el
  28-10 a las 8:49 desde `cloudsupport@google.com`. Es un canal distinto del
  automático de `cloudquota@google.com`. Ahí es donde hay que mirar la
  respuesta.
- **Ojo (no frena la cuota, pero es un riesgo):** esa cuenta de facturación
  tiene **un solo administrador**, `yesidbadillo820@gmail.com`. Si se pierde el
  acceso a ese correo, se pierde el control de la facturación. Conviene agregar
  un segundo administrador.
- **Lo de darle historial con Gemini quedó descartado**, porque el historial ya
  existe. De todos modos, `gemini-2.5-flash` no está disponible en ese proyecto
  (404), así que si alguna vez se necesita un modelo de Google por Vertex, hay
  que listar primero cuáles hay:
  ```
  $token = gcloud auth application-default print-access-token
  $g = '{"contents":[{"role":"user","parts":[{"text":"Responde solo: OK"}]}]}'
  [System.IO.File]::WriteAllText("$env:TEMP\prueba_gemini.json", $g)
  curl.exe -sS -X POST -H "Authorization: Bearer $token" -H "Content-Type: application/json" -d "@$env:TEMP\prueba_gemini.json" "https://us-central1-aiplatform.googleapis.com/v1/projects/motor-glosas-hus/locations/us-central1/publishers/google/models/gemini-2.5-flash:generateContent"
  ```
  Esa prueba sirve además para confirmar que la facturación del proyecto está
  activa, cosa que todavía no se ha podido descartar.
- **Cuando llegue**, probar primero cuál modelo responde, antes de tocar el
  `.env`:
  ```
  $token = gcloud auth application-default print-access-token
  foreach ($m in @("claude-sonnet-5-5","claude-sonnet-4-6")) {
    Write-Host "`n=== $m ==="
    curl.exe -sS -X POST -H "Authorization: Bearer $token" -H "Content-Type: application/json" -d "@$env:TEMP\prueba_vertex.json" "https://us-east5-aiplatform.googleapis.com/v1/projects/motor-glosas-hus/locations/us-east5/publishers/anthropic/models/${m}:rawPredict"
  }
  ```
  El que conteste `"text":"OK"` es el que va en `VERTEX_ANTHROPIC_MODEL`.
- **Cuando la cuota salga**, agregar al `.env` del PC
  (`C:\motor-glosas\repo\.env`) estas cuatro líneas y reiniciar el motor:
  ```
  IA_RUTA_CLAUDE=vertex
  VERTEX_PROJECT_ID=motor-glosas-hus
  VERTEX_REGION=us-east5
  VERTEX_ANTHROPIC_MODEL=claude-sonnet-5-5
  ```
- **Falta comprobar con qué cuenta de Windows corre el motor.** Esta forma de
  conectarse queda amarrada al usuario que inició sesión en Google (`cartera`).
  Si el motor arranca con una tarea de Windows bajo otra cuenta, no verá esa
  credencial y habrá que repetir el `login` con esa cuenta.
- **Falta confirmar la facturación del proyecto.** El 429 llegó antes de que se
  pudiera descartar; un proyecto sin tarjeta daría otro error, pero no se
  comprobó.

#### LO QUE SIGUE

- Con la cuota aprobada: poner el `.env`, reiniciar, mirar **Diagnóstico →
  Actualizar**, y correr **una glosa real** para ver que el dictamen salga por
  Claude y no por Groq (mandamiento 12).

#### CHANGELOG

- Sin cambios de código. El motor ya traía todo lo necesario desde el 20-10
  (`app/services/anthropic_endpoint.py`).
