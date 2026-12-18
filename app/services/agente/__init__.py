"""El agente de IA del motor de glosas (17-12-2026).

Yesid lo pidió el 17-12-2026 con el «PROMPT MAESTRO — AGENTE DE IA DEL MOTOR DE GLOSAS
HUS» y la auditoría del piloto del agente de bandeja (PR #1547): pasar del piloto, que
toma una glosa y deja el escrito para revisión humana, a un agente que lea los soportes,
verifique la procedencia de la glosa, argumente con evidencia, diga qué falta y prepare
la radicación, siempre con la decisión final en manos de una persona.

Se construye por fases (sección 22 del prompt). Este paquete crece con ellas:

- Fase 0 (esta): el piloto endurecido. Los once hallazgos de la auditoría (A1 a A11),
  la tabla de trabajos con su reclamación atómica, el retrato de la glosa para dejarla
  como estaba si algo falla, y el re-análisis en modo borrador, sin RESPONDIDA a mitad
  de camino. `app/services/agente_bandeja.py` queda como fachada de compatibilidad.

Módulos:
- `config`: el modo del agente y sus límites.
- `estado`: los estados del trabajo y las transiciones válidas.
- `modelos`: los contratos (lo que falta, los argumentos, el resultado).
- `huella`: el retrato de la glosa y la comprobación de que nadie la cambió.
- `repositorio`: la tabla de trabajos y la bitácora del piloto.
- `orquestador`: el caso de uso (tomar, revisar soportes, preparar, dejar en revisión).

Reglas que no se negocian (sección 1 del prompt): el agente nunca envía correos, nunca
radica y nunca deja una glosa RESPONDIDA ni ENVIADA; no inventa datos; ante una duda se
detiene y dice qué falta; y no guarda datos de pacientes en la bitácora, los registros ni
las respuestas.

Reglas de importación: este paquete puede importar los servicios del motor; ningún
servicio existente lo importa, salvo `agente_bandeja.py`, que es su fachada.
"""
