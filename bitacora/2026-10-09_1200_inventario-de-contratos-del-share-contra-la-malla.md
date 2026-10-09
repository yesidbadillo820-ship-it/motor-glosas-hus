### Inventario de contratos del share contra la malla del motor (09-10)

**Cómo se sacó el inventario.**
- El primer intento salió con 0 archivos: corrió con la cuenta `esehus\cpimiento`, que no ve `\\Prime\servidor_cartera_glosas`.
- Con la cuenta `cartera` (sesión normal) sí entró, y dejó en el Escritorio `inventario_coordinacion_20261009_1123.csv`.
  - Son 1.655 archivos de «7. CONTRATOS Y MINUTAS», «2. NORMATIVIDAD» y «6. FORMATOS».
  - Solo nombres, tamaños y fechas: no se abrió ningún archivo.
- 22 carpetas no se pudieron leer: son resoluciones viejas del HUS (2018-2019) con rutas de más de 260 caracteres, el límite de Windows en PowerShell 5.1. No afectan los contratos.
- El comando que funciona está en el chat del 09-10. Dice, nivel por nivel, hasta dónde llega y con qué código de Windows se cae.

**Lo que se encontró.** Se cruzaron por entidad los 321 archivos de contratos de las carpetas actuales con `app/services/malla_contractual.py` (malla del 28-07-2026). Hubo un revisor aparte para cada grupo de entidades.

| Entidad | La malla del motor dice | Lo más nuevo en el share (por nombre y fecha) |
|---|---|---|
| NUEVA EPS | vencido el 31-03-2026 | actas de negociación del contributivo 2024 y 2025 (12-11-2025); nada de 2026 |
| COMPENSAR | vencido el 03-04-2026 | acuerdo tarifario y notificación (22-09-2025); nada de 2026 |
| COOSALUD subsidiado | vencido el 30-04-2026 | un correo del 12-03-2026 y otra copia del contrato |
| SALUD MÍA | vencido el 31-05-2026 | tarifario «ACTUALIZADO» (10-09-2026), sin contrato nuevo |
| DISPENSARIO (contrato 440) | vencido el 30-07-2026 | «PROPUESTA ECONÓMICA … VIGENCIA FUTURA» (30-07-2026): por el nombre, una propuesta |
| POLICÍA, mediana y alta | vencido el 15-08-2026 | «CTR MUNICIPOS hus.pdf» (13-08-2026): hay que abrirlo |
| POLICÍA, oncología | vencido el 31-07-2026 | nada después de marzo; el catálogo habla de «+ 4 meses (cláusula octava)» |
| PPL | otrosí 26 vencido | el mismo «OTROSI NO. 26.pdf», guardado otra vez el 07-10-2026 |
| SUMIMEDICAL | vencido | nada posterior a mayo de 2026 |
| AURORA | vencido el 31-08-2026 | solo las minutas de 2025 |

- **Al día según la malla:**
  - COOSALUD contributivo, hasta el 30-04-2027.
  - FAMISANAR, del 15-04-2026 al 14-04-2027. Los anexos de tarifas se volvieron a guardar en agosto y octubre de 2026: hay que cotejar lo cargado.
  - SEGUROS MUNDIAL, aunque le falta el número del contrato.
  - POSITIVA, con dos fechas de fin: 11-12-2026 en la malla y 19-01-2027 en el catálogo y en lo que se transcribió del otrosí 3 el 24-08.
- **No están en la malla:**
  - ASMET SALUD: los contratos más nuevos que se ven son de 2022.
  - SECRETARÍA DE SANTANDER: el último contrato es de 2019, y hay un acta de 2025 sobre la Resolución 15997 de 2017.
  - PRECIMED: según el repositorio, el 319 de 2024 es un contrato de suministro y no un pagador; se sacó a propósito.
- **Lo que no se sabe:** en casi todos los vencidos, el share no tiene el papel que los renueve. O esas entidades están hoy sin contrato, o las renovaciones existen y no están en esa carpeta. Eso lo sabe Contratación, no el listado.

**Defectos del motor que salieron del cruce:**
- **Comprobado leyendo el código:**
  - Las cláusulas del contrato guardadas en la base entran al prompt de la IA sin mirar si el contrato regía en la fecha del servicio (`app/services/glosa_service.py:13464` → `glosa_ia_prompts.get_clausulas_para_glosa`). Con un contrato vencido, la ficha dice «SIN CONTRATO PACTADO» y la cláusula dice «se facturará a SOAT −15 %».
- **Según los revisores, que corrieron las funciones del motor (no lo volví a comprobar):**
  - En COMPENSAR no coinciden las fuentes: −15 % en la malla, −10 % en el catálogo y en la cláusula guardada.
  - La ficha de NUEVA EPS mezcla el número del acta con las fechas del contrato de 2017.
  - El régimen de COOSALUD se pierde al leer el nombre, y el subsidiado y el contributivo se mezclan.
  - «SALUDMIA», escrito todo junto, no se reconoce.
  - La pre-auditoría avisa «sin contrato» en las atenciones anteriores al primer contrato que tiene la malla (por ejemplo, el Dispensario antes del 30-12-2025).
- **Fuera del motor (es de otro chat):** los textos fijos del consolidado de COOSALUD (`tools/consolidar_coosalud.py`) dicen que los dos contratos están «VIGENTES», y según la malla el subsidiado venció el 30-04-2026.

#### PENDIENTE

- **Contratación / Yesid:** ¿hay prórroga, otrosí o contrato de 2026 de las entidades vencidas? Si no hay, el motor ya contesta bien («SIN CONTRATO PACTADO»). Si los hay, defiende con la tarifa equivocada y dice por escrito que no hubo adición.
- Si los hay: mandar los PDF para poner la malla al día. La lista de rutas por entidad está en el chat del 09-10.
- Decidir si las cláusulas guardadas dejan de entrar al prompt cuando el contrato no regía en la fecha del servicio. Es coherente con lo que ya dice la ficha, pero cambia lo que se le dice a la IA en plata.

#### LO QUE SIGUE

- Con la respuesta de Contratación: actualizar `malla_contractual.py` y las pruebas que dan por vencidos a NUEVA EPS, COMPENSAR y COOSALUD subsidiado.
- Unificar las fuentes de cada contrato (malla, catálogo y cláusulas) para que no se contradigan.

#### CHANGELOG

- Sin cambios de código en este frente; solo el inventario y el cruce.
