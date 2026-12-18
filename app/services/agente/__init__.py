"""El agente de IA del motor de glosas (17-12-2026).

Yesid lo pidió el 17-12-2026 con el «PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS
HUS» y la auditoría del piloto del agente de bandeja (PR #1547): pasar del piloto, que
toma una glosa y deja el escrito para revisión humana, a un agente que lea los soportes,
verifique la procedencia de la glosa, argumente con evidencia, diga qué falta y prepare
la radicación, siempre con la decisión final en manos de una persona.

Se construye por fases (sección 22 del prompt). Este paquete crece con ellas:

- Fase 0: el piloto endurecido. Los once hallazgos de la auditoría (A1 a A11),
  la tabla de trabajos con su reclamación atómica, el retrato de la glosa para dejarla
  como estaba si algo falla, y el re-análisis en modo borrador, sin RESPONDIDA a mitad
  de camino. `app/services/agente_bandeja.py` queda como fachada de compatibilidad.

- Fase 1: el núcleo. Cada paso es una herramienta registrada que corre el ejecutor y
  queda anotada (`agente_pasos`); las pruebas se guardan con su fuente
  (`agente_evidencias`); el plan sale sin IA; el resultado para Cartera es uno solo
  (`ResultadoAgente`); un trabajo se puede consultar después (`/agente/trabajos/{id}`).

- Fase 2: la procedencia y los argumentos. Antes de la IA, el agente mide el plazo, busca
  el contrato, la tarifa, las normas vigentes y los precedentes (`fuentes`), dice si la
  glosa parece procedente y por qué (`procedencia`) y arma los argumentos por fuerza
  (`argumentos`). Después de la IA, busca en el borrador artículos que no existen.
- Fase 3: el verificador y el cuestionario. Antes de guardar, el verificador separa lo
  que impide liberar el borrador (bloqueos) de lo que hay que mirar (advertencias); el
  agente nunca deja plata aceptada (MG-25). Lo que falta sale como cuestionario numerado,
  y el auditor lo contesta en `/agente/trabajos/{id}/responder-faltantes`.
- Fase 4: la aprobación humana y la radicación asistida. La persona aprueba lo que ve (la
  huella del escrito) y recibe un token de un solo uso que vence en 10 minutos; con él se
  libera el borrador o se radica, siempre por los clics de siempre (la bandeja de
  borradores y el robot de «Marcar radicada»). Sin modo completo o sin robot, el agente
  contesta `no_disponible` y dice el paso a mano.
- Fase 5: la pantalla y las métricas. La pantalla «Agente de IA» de la página nueva
  (`static/v2/v2-agente.js`) lanza el agente, muestra lo que hizo y deja aprobar sin
  consola; las métricas cuentan sin datos de pacientes y comparan con el trabajo a mano.
- Fase 6 (18-12-2026, G-81): responder una entidad completa. El gestor escoge la entidad
  y, si la entidad contesta con su Excel (SANITAS), sube el que mandó; el agente prepara
  por detrás todas las glosas sin escrito, y un solo clic del gestor con el GI envía el
  correo de la entidad con su Excel lleno y un PDF por factura, deja radicado y baja el
  ZIP del GI (`lote_por_entidad`).

Módulos:
- `config`: el modo del agente y sus límites.
- `estado`: los estados del trabajo y las transiciones válidas.
- `modelos`: los contratos (lo que falta, los argumentos, el resultado, lo que leen las
  herramientas, el plan y la evidencia).
- `huella`: el retrato de la glosa y la comprobación de que nadie la cambió.
- `repositorio`: la tabla de trabajos y la bitácora del piloto.
- `herramientas`: el registro de herramientas y las de lectura.
- `ejecutor`: corre las herramientas registradas y anota cada paso.
- `evidencia`: las pruebas con su fuente, sin datos del paciente.
- `planificador`: el plan, sin IA.
- `informe`: el resultado para Cartera.
- `privacidad`: lo que nunca se guarda (rutas, archivos, el paciente).
- `consulta`: ver un trabajo después de que corrió.
- `fuentes`: plazo, contrato, tarifa, normas, precedentes y citas (Fase 2).
- `procedencia`: si la glosa parece procedente y por qué; nunca acepta (MG-25).
- `argumentos`: la matriz de argumentos, por fuerza, con su prueba y su contraargumento.
- `verificador`: bloqueos y advertencias del borrador, sin IA (Fase 3).
- `faltantes`: contestar el cuestionario de un trabajo y volver a preparar (Fase 3).
- `aprobacion`: ver, aprobar, liberar y rechazar, con el token de un solo uso (Fase 4).
- `radicacion`: preparar la radicación, radicar con una aprobación y el seguimiento.
- `metricas`: las métricas del agente, sin datos de pacientes (Fase 5).
- `orquestador`: el caso de uso (tomar, revisar soportes, preparar, dejar en revisión).
- `lote_por_entidad`: el lote de una entidad completa: armar, preparar, enviar (Fase 6).

Reglas que no se negocian (sección 1 del prompt): el agente, solo, nunca envía correos ni
radica ni deja una glosa RESPONDIDA ni ENVIADA: eso lo hace una persona con su
aprobación, por los clics de siempre (Fase 4; en la Fase 6, el clic «Enviar a la
entidad» del gestor, que manda exactamente lo que vio); no inventa datos; ante una duda
se detiene y dice qué falta; y no guarda datos de pacientes en la bitácora, los registros
ni las respuestas.

Reglas de importación: este paquete puede importar los servicios del motor; ningún
servicio existente lo importa, salvo `agente_bandeja.py`, que es su fachada.
"""
