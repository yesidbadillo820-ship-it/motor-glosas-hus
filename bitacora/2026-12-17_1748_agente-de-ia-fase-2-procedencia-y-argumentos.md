### Agente de IA, Fase 2: la procedencia de la glosa y los argumentos (17-12)

Tercera fase del prompt maestro del agente (G-80), encima de la Fase 1. Ahora el agente,
antes de llamar a la IA, examina la glosa punto por punto y dice si la entidad tiene
razón o no, y por qué. Lo que cambia para el área:

- **Mide el plazo de la glosa.** Cuenta los días hábiles entre la radicación de la
  factura y la recepción de la glosa, con el mismo calendario de festivos y el mismo
  límite de 20 días que usa el motor. Si la glosa llegó tarde, lo dice con las dos fechas.
  A una aseguradora o una ARL no se le alega (MG-30), y la recepción de una ratificación
  no cuenta para el plazo (MC-24).
- **Busca el contrato que regía**, en la malla de contratación, para ESA entidad y esa
  fecha. Nunca el de otra entidad ni uno vencido. Si no había contrato, lo dice: la
  defensa va con la norma y no con cláusulas.
- **En las glosas de tarifa, compara lo facturado con lo pactado** (la misma tarifa que
  ya usa el análisis).
- **Las normas de la causal, solo las que regían.** Una derogada, suspendida o que ese
  día no regía no se usa como argumento.
- **Qué decidió antes la entidad** en glosas de la misma familia (cuántas levantó y
  cuántas ratificó). Solo como apoyo: cada glosa tiene sus hechos.
- **Después de la IA, busca en el borrador artículos que no existen** (por ejemplo, «el
  artículo 450 de la Ley 1438», que termina en el 145). Si los hay, lo dice en la nota,
  en lo que falta y sube el riesgo a alto.

Con eso el resultado dice la **procedencia**: improcedente (llegó tarde, o lo facturado es
lo pactado), «la entidad podría tener razón en una parte» (con la cifra), faltan soportes,
o la tiene que juzgar el auditor. **El agente no acepta nada ni propone aceptar**: cuando
la entidad parece tener razón, lo dice y deja la decisión en manos del auditor (MG-25).
Y trae los **argumentos ordenados por fuerza**, cada uno con su prueba, lo que diría la
entidad y cómo responderle.

Un detalle honesto: la glosa no trae la fecha de la atención. El contrato, las normas y la
tarifa se miran a la fecha de radicación de la factura, y el resultado dice qué fecha usó.

#### PENDIENTE

- Probar con glosas reales en el PC: una extemporánea, una de tarifa con contrato y una de
  pertinencia, cuando las fases 0, 1 y 2 estén fusionadas.

#### LO QUE SIGUE

- Fase 3: el redactor usa la evidencia y los argumentos, el verificador completo con
  reparaciones acotadas, y el cuestionario de faltantes (ESPERANDO_DATOS que el auditor
  contesta y el trabajo sigue).

#### CHANGELOG

- `app/services/agente/fuentes.py` (nuevo): herramientas `revisar_oportunidad`,
  `buscar_contrato`, `buscar_tarifa`, `buscar_normativa`, `buscar_precedente` y
  `verificar_citas`, sobre `festivos_colombia`, `glosa_ratificada`, `glosa_service`
  (límite y aseguradoras), `malla_contractual`, `tarifa_lookup_service`,
  `normativa_completa` y `citation_verifier`.
- `app/services/agente/procedencia.py` y `argumentos.py` (nuevos).
- `modelos.py`: `CriterioProcedencia`, `Procedencia`; `ResultadoAgente.criterios`.
- `evidencia.py`: `de_las_fuentes` y las posiciones de cada prueba.
- `informe.py`: la procedencia en el resumen, los argumentos y las citas que no existen.
- `orquestador.py`: las fuentes y la procedencia antes de decidir si hay IA; la revisión
  de citas después del borrador. `config.TOPE_PASOS` a 20; `planificador.PASOS` con los
  pasos nuevos.
- Pruebas: `tests/test_services/test_agente_fase2_procedencia.py` (20).
