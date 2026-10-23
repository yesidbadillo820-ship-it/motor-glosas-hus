### El motor ya puede hablar con Claude por Google Vertex (ruta alterna) (20-10)

Como la red del HUS corta `api.anthropic.com` (ver la bitácora
`…claude-no-conecta-desde-la-red-del-hospital`) pero SÍ alcanza
`us-east5-…googleapis.com`, y Google aloja los mismos modelos Claude en
Vertex AI, el motor ahora puede mandar sus llamadas a Claude por Vertex en
vez de por Anthropic directo. Es un interruptor en el `.env`:

- `IA_RUTA_CLAUDE=directo` (lo de siempre, y lo que queda por defecto): no
  cambia nada.
- `IA_RUTA_CLAUDE=vertex`: las llamadas a Claude salen por Google Cloud con
  la llave de una cuenta de servicio del hospital.

Yesid lo pidió así: «este trabajo es mío y solo mío… no ponga a trabajar a
un tercero algo que debemos hacer los dos». No se toca el filtro del
hospital ni se pide nada a Sistemas: se llega a Claude por una puerta
(Google) que la red ya deja abierta.

**Lo que se hizo en el código:**

- Un solo punto por donde pasan TODAS las llamadas a Claude
  (`app/services/anthropic_endpoint.py`): en «directo» hace el mismo POST de
  siempre a `api.anthropic.com`; en «vertex» usa el cliente oficial de
  Anthropic para Vertex (`AnthropicVertex`), que la red sí alcanza. Devuelve
  algo que se comporta como la respuesta de `httpx`, para no cambiar cómo
  cada sitio lee el resultado.
- Se enrutaron por ahí los **12 sitios** del motor que llamaban a Claude
  (dictamen, dictamen con herramientas, multimodal, asistente maestro,
  multi-agentes, auditor forense, OCR de PDF, extractor de cláusulas ×2 y
  los dos *pings* de estado).
- El import del SDK de Vertex es **perezoso**: solo se carga en la ruta
  «vertex». El contenedor de GitHub y las pruebas corren en «directo» y no
  necesitan el paquete.
- Pruebas nuevas: `tests/test_services/test_anthropic_endpoint.py` (12).
  Control de calidad VERDE.

#### PENDIENTE

- **Lo hace Yesid en Google (su cuenta, es decisión suya; hay gasto):**
  1. En **console.cloud.google.com**: crear un proyecto y anotar el **ID del
     proyecto**.
  2. Habilitar la **Vertex AI API** (pide asociar una tarjeta de
     facturación).
  3. En **Vertex AI → Model Garden**: habilitar los modelos **Claude** que
     aparezcan, y anotar sus nombres exactos.
  4. Crear una **cuenta de servicio** con rol **«Usuario de Vertex AI»**, y
     bajarle una **clave JSON**.
  5. Copiar el `.json` al PC **fuera del repo** (p. ej.
     `C:\motor-glosas\credenciales\vertex.json`), porque el autodespliegue
     hace `git reset --hard`.
- **Decisión de plata/datos (es de Yesid):** por Vertex el gasto corre por
  la cuenta de Google, no por los créditos de Anthropic (la promoción de
  200 US$ del 23-11 no aplica ahí). El texto de glosa que ya se manda hoy a
  Anthropic y a Groq viaja igual de protegido por Google (que no entrena con
  él). Lo decidió seguir adelante el 20-10.

#### LO QUE SIGUE

- Cuando Yesid tenga el ID del proyecto y la ruta del JSON, agregar al
  **`.env` del PC** (`C:\motor-glosas\repo\.env`), fuera del repo igual que
  las demás llaves:
  ```
  IA_RUTA_CLAUDE=vertex
  VERTEX_PROJECT_ID=<id-del-proyecto>
  VERTEX_REGION=us-east5
  VERTEX_ANTHROPIC_MODEL=<id exacto del modelo en el Model Garden>
  GOOGLE_APPLICATION_CREDENTIALS=C:\motor-glosas\credenciales\vertex.json
  ```
  Reiniciar el motor. En **Diagnóstico → Actualizar** debe decir que Claude
  responde. Si el *ping* nombra un modelo que no está habilitado, poner en
  `VERTEX_ANTHROPIC_MODEL` uno de los que sí aparezcan.
- Probar con **una glosa real** (mandamiento 12): que el dictamen salga por
  Claude, no por Groq.
- El autodespliegue corre `pip install -r requirements.txt`, así que el PC
  instalará solo `anthropic[vertex]` la primera vez.

#### CHANGELOG

- Nuevo `app/services/anthropic_endpoint.py` (ruta única: directo | vertex).
- `app/core/config.py`: `ia_ruta_claude`, `vertex_project_id`,
  `vertex_region`, `vertex_anthropic_model`, `google_application_credentials`
  (+ puente de `GOOGLE_APPLICATION_CREDENTIALS` al entorno).
- Enrutados por el punto único (sin cambiar su lógica de lectura ni sus
  reintentos): `asistente_maestro.py`, `multi_agent.py` (×2),
  `glosa_service.py` (×3; el caché de prompt extendido queda solo en
  «directo»), `auditor_forense.py`, `pdf_service.py`,
  `extractor_clausulas_contrato.py` (×2), `ia_status.py`, `diagnostico.py`.
- `requirements.txt`: `anthropic[vertex]>=0.40.0` (solo ruta vertex, import
  perezoso).
- `tests/test_services/test_anthropic_endpoint.py` (nuevo, 12 pruebas).
- 21-10: el ping del Diagnóstico (y el de `ia_status`), en ruta Vertex, usa
  `VERTEX_ANTHROPIC_MODEL` (`anthropic_endpoint.modelo_de_diagnostico`) y
  corre aunque no haya clave de Anthropic. Antes iba siempre a un Haiku con
  fecha, que podía no estar habilitado en el Model Garden y daba error aunque
  el dictamen funcionara. 3 pruebas más.
- 21-10: en el Model Garden del proyecto aparecen todos los Claude actuales
  (Haiku/Sonnet/Opus 5.5, Fable 5.1, Opus 5, Sonnet 5, Opus 4.8/4.7/4.6/4.5,
  Sonnet 4.6, Haiku 4.5). Se escoge **Sonnet 5.5** para los dictámenes
  (`VERTEX_ANTHROPIC_MODEL=claude-sonnet-5-5`); Opus 4.7 opcional para los
  casos complejos. *Lo propuso Claude.*
