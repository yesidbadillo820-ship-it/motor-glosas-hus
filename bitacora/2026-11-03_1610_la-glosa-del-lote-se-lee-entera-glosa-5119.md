### La glosa del Excel de recepción se lee entera: servicio y observación (glosa #5119) (03-11)

Yesid pegó la pantalla de la glosa #5119: COMPAÑIA MUNDIAL DE SEGUROS SOAT,
factura HUS0000555686, SO0201 por $ 79.100. El dictamen era del 14-10, pero
se repitió con el motor de hoy y tres de las fallas seguían ahí:

- **Servicio equivocado.** Decía «Servicio objetado: CONSULTA EXTERNA
  ESPECIALIZADA CÓDIGO 731101». El 731101 es el **centro de costo**. El
  servicio glosado es el **39143, CONSULTA DE CONTROL O DE SEGUIMIENTO POR
  ESPECIALISTA EN NEUROCIRUGIA**.
- **Aviso falso de que no contestó.** Decía «EL ESCRITO NO HABLA DE LO QUE LA
  ENTIDAD PIDIÓ» y citaba la causal del catálogo (consulta domiciliaria). Lo
  que objeta la entidad, en su observación, es la «orden y/o fórmula médica», y
  el escrito sí hablaba de eso.
- **Afirmaba sin haber leído.** El escrito decía «LA ORDEN MÉDICA SE ENCUENTRA
  INCORPORADA EN LA HISTORIA CLÍNICA APORTADA, FUE SUSCRITA POR EL MÉDICO
  TRATANTE…». Ni la orden ni la historia estaban en el expediente, y el freno no
  lo detuvo.

Había una cuarta, en el aviso «REVISE EL CÓDIGO… Busque el CUPS real del
servicio y cámbielo». El 39143 es el código SOAT con que la entidad glosó el
renglón (Decreto 2423 de 1996, art. 48: consulta ambulatoria de medicina
especializada, según la tabla CUPS-SOAT del motor). Cambiarlo es cambiar el
código que la entidad reconoce.

**La causa de las dos primeras es una sola, y afecta a TODAS las glosas que
entran por «Importar recepción».** La importación guarda el texto de cada
concepto en varias líneas: «Servicio/CUPS:», «Centro de costo:», «Valor
objetado:», «Observación EPS:». Los dos lectores del motor solo entendían el
renglón de una línea de la pantalla «Analizar glosa». Sin el renglón, el motor
tomó como servicio el primer número de seis cifras, que era el centro de costo.
Sin la observación, tomó la causal del catálogo como lo que pedía la entidad.

Lo que se cambió:

- El renglón del servicio y la observación de la entidad se leen también en el
  formato del lote.
- Con varios conceptos en el mismo lote no se adivina cuál es; queda como antes.
- El número del centro de costo nunca se toma como servicio.
- La fórmula «ausencia total o parcial, inconsistencia, enmendaduras o
  ilegibilidad en la orden y/o fórmula médica» se reconoce: lo que se pide es
  la ORDEN Y/O FÓRMULA MÉDICA.
- El freno de «afirmar sin haber leído» ahora reconoce también «SE ENCUENTRA
  INCORPORADA» y «FUE SUSCRITA».
- Al código SOAT con que la entidad glosó el renglón ya no se le pide «el CUPS
  real». En el escrito queda como «código», no como CUPS.

No se agregó ninguna red nueva sobre el texto del dictamen: se arreglaron dos
lectores y se completaron dos listas que ya existían.

#### PENDIENTE

- **Probarlo en el PC con la #5119**: «Rehacer la IA (sin correo)» en su
  importación, o «Re-analizar con IA» en la glosa.
  - Debe salir «Servicio objetado: CONSULTA DE CONTROL O DE SEGUIMIENTO POR
    ESPECIALISTA EN NEUROCIRUGIA».
  - No debe salir el aviso falso de que no contestó.
  - Si el escrito afirma lo que dice la orden sin haberla leído, debe quedar
    frenado.
- Las glosas del lote que ya tienen escrito conservan lo que se generó antes.
  Para que les llegue el arreglo hay que rehacerlas, con el botón «Rehacer la
  IA (sin correo)».
- **Sin comprobar:** si el `HUS555686.pdf` del expediente trae la historia
  clínica. El motor lo clasificó como «OTRO» y por eso dijo «NO RADICAR
  TODAVÍA: falta la historia clínica». Yesid lo puede abrir y decir qué es.
- **Decisión de Yesid, no del motor:** si una consulta de control por
  especialista necesita orden médica aparte, o si basta el plan de manejo de la
  consulta anterior. Es un argumento clínico y legal.
- En la misma pantalla, el encabezado decía «2477 pendientes» y el recuadro «Lo
  urgente de hoy» decía «3151 glosa(s) críticas». No se revisó de dónde sale
  cada número.

#### LO QUE SIGUE

- La R2 de la radicación (correo), cuando Yesid decida el buzón, la primera
  entidad y si cada envío se confirma.

#### CHANGELOG

- `app/utils/parsers_glosa.py`:
  - nuevo `_RENGLON_DEL_LOTE` («Servicio/CUPS: X — servicio» en su línea), que
    `_servicio_del_renglon_del_concepto` lee junto al de la pantalla;
  - nuevo `_CENTRO_DE_COSTO_DEL_LOTE`, con el filtro (f) de `_es_cups_valido`.
- `app/services/lo_que_pide_la_entidad.py`:
  - `_OBSERVACION` acepta «Valor objetado: $ N\nObservación EPS: …»;
  - con otro «CONCEPTO n:» detrás, no hay una sola observación;
  - la fórmula «ausencia o inconsistencia» acepta «TOTAL O PARCIAL,
    INCONSISTENCIA, ENMENDADURAS O ILEGIBILIDAD EN».
- `app/services/glosa_service.py`:
  - `_VERBOS_DE_LECTURA` suma SE ENCUENTRA INCORPORADA y FUE SUSCRITA;
  - `_neutralizar_cups_sin_respaldo` no avisa del código SOAT del renglón.
- `app/services/cups_soat_service.py`: nuevo `descripcion_soat`, un índice
  inverso de la misma tabla.
- `tests/test_services/test_la_glosa_del_lote_se_lee_entera.py`: 17 pruebas.
  Las 10 que fallaban ahora pasan, y las 7 de control siguen pasando.
