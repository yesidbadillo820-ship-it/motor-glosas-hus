### La plantilla SO-G05 solo se usa con la orden médica leída (MG-20) (04-11)

Viene de la glosa #5119. La plantilla **SO-G05** del banco del hospital
(«ÓRDENES MÉDICAS Y PRESCRIPCIÓN FACULTATIVA — LEY 23/1981») se usa en toda
glosa que hable de la orden médica. Afirma que la orden «FUE SUSCRITA POR EL
MÉDICO TRATANTE CON SU REGISTRO MÉDICO VIGENTE… Y CONTIENE LA IDENTIFICACIÓN
DEL PACIENTE, FECHA Y HORA… JUSTIFICACIÓN CLÍNICA Y FIRMA», aunque nadie la haya
leído. La IA la copia sin cambiarla.

Se le preguntó a Yesid si reescribirla, usarla solo con la orden leída o
dejarla como está. Contestó: **«Solo con la orden leída»**. Quedó como **MG-20**
en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que cambió.**
- El texto de la plantilla no se tocó.
- El motor la usa solo si entre los PDF de la factura en el servidor está la
  orden médica (su archivo OPF) o la historia clínica, que la trae.
- Si no está, la IA escribe sin la plantilla y ofrece la orden sin decir qué
  contiene.
- Si el motor no sabe qué hay en el servidor (el índice no tiene la factura o se
  está armando), sigue como antes. Ahí manda el freno de «afirmar sin haber
  leído». Esto lo propuso Claude.
- En la consulta de control, la SO-G05 tampoco va (MG-19, arreglo de esta misma
  mañana).

#### PENDIENTE

- **Probar la #5119 en el PC**, cuando se fusione y el motor se actualice:
  «Abrir en Analizar» → «🧠 Re-analizar con IA». La argumentación debe salir
  nueva: contestar la orden médica con el plan de manejo de la consulta anterior.
- La glosa #7416 de la misma factura (por $ 0, sin código, marcada «Listo»)
  parece un registro duplicado o vacío. No se revisó.

#### LO QUE SIGUE

- La R2 de la radicación (correo), cuando Yesid decida el buzón, la primera
  entidad y si cada envío se confirma.

#### CHANGELOG

- `app/services/few_shot_gold.py`:
  - `por_que_la_plantilla_no_aplica(…, tipos_del_expediente=None)` y
    `obtener_ejemplos_gold(…, tipos_del_expediente=None)`;
  - sin OPF ni historia clínica, la SO-G05 queda apartada, con el motivo en el
    registro del motor (`_DONDE_SE_LEE_LA_ORDEN`).
- `app/services/glosa_service.py`: en las glosas SO le pasa los tipos del
  expediente (`factura_de_compra.tipos_del_expediente`).
- `tests/test_services/test_la_consulta_de_control_no_lleva_orden.py`: 7 pruebas
  más.
  - Las 6 que fallaban ahora pasan: sin la orden, con la historia, con el OPF,
    «no se sabe», las otras plantillas y la selección del banco.
  - La selección del banco se probó con NUEVA EPS y con el nombre completo de
    MUNDIAL SOAT. «MUNDIAL» a secas se toma por la ARL, que no lleva
    plantillas.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-20.
