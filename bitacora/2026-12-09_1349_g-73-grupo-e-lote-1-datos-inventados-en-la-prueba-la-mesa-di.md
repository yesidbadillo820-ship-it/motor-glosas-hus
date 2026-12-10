### G-73 grupo E, lote 1: datos inventados en la prueba, la mesa dice «revisar», la hoja de aceptadas y el PDF con iniciales (09-12)

Primer lote del grupo E del informe. Yesid escribió el 09-12-2026: «E: de acuerdo con la
propuesta de cada una, con estos ajustes», y para P-39: «Cambie ya por inventados los
datos del caso en la prueba. El historial no se reescribe: no hay push --force». Este lote
hace cuatro puntos. Rama `opencode/g73-grupo-e-lote-1`, PR en borrador contra
`motor-glosas`.

**P-39 · La prueba del bot de devoluciones de NUEVA EPS ya no tiene datos reales.**
`tests/test_tools/test_auditar_dev_eps.py` traía los datos del caso real HUS532392 de un
bebé del programa Madre Canguro: su nombre, su documento y el provisional del RIPS, el
teléfono, el nombre de quien liquidó, la autorización y la factura. Ahora son
inventados, y la prueba mira lo mismo: la forma del caso, con el documento provisional en
el JSON distinto al de los soportes. Las 105 pruebas del bot pasan igual. El README del
bot (`tools/README_AUDITAR_DEV_EPS.md`) tenía los dos documentos reales de ejemplo, y
también se cambiaron.

El historial de git no se reescribe, como dijo Yesid: los datos viejos siguen en los
commits de antes. Lo del español del OCR (`spa.traineddata`) queda para cuando haya
administrador en el PC.

**P-260 · La sugerencia de la mesa dice «Revisar» en vez de «Aceptar».** La mesa de
conciliación sugería «Aceptar» si en el trámite el hospital ya había aceptado la glosa, y
«Aceptar solo $ …» si había aceptado una parte. Ahora dice «Revisar: en el trámite ya se
aceptó» o «Revisar: en el trámite se aceptó una parte». En la tabla aparece como
«Revisar (ya se aceptó)». La razón cuenta cuánto se aceptó y con qué código, y termina con
«Lo que se acepte en la mesa lo escribe usted». Así el motor dice lo mismo en todas
partes, como la respuesta a la glosa (MG-25), y la cifra la pone el gestor. La razón de
la glosa de tarifas tampoco dice ya «se acepta la diferencia».

La radiografía de cartera contaba como «ya aceptadas» las que la mesa sugería aceptar.
Ahora cuenta lo que se aceptó en el trámite, que viaja aparte como dato
(`aceptado_en_el_tramite`), y sus cifras salen iguales.

**P-83 · El Formato DGH trae la hoja «ACEPTADAS».** El Excel del DGH traía solo las
RESPONDIDAS y LEVANTADAS. Las ACEPTADAS y PARCIALMENTE ACEPTADAS, que son las que llevan
RE9702 o RE9801 y el valor aceptado, no salían en ninguna parte. Ahora van en una hoja
aparte, «ACEPTADAS»:
- con las mismas 26 columnas, su código y su valor;
- con los mismos filtros de la hoja principal: entidad, fechas de entrada y fechas de
  respuesta;
- la cuenta de la hoja principal no cambia;
- si en el filtro se escoge un estado, esa hoja no sale, para que nada se repita.

**P-158 · El PDF radicable, con iniciales para quien no ve al paciente.**
`/glosas/{id}/dictamen.pdf` lo bajaba cualquier usuario con sesión, con el nombre
completo del paciente. Eso incluía al de consulta y al gestor de una glosa que no es
suya, aunque en las listas a ellos se les tapa con iniciales (E00, Ley 1581). Ahora:
- quien no ve al paciente lo baja con sus iniciales;
- cada descarga queda en el registro de actividad: «Descargó el PDF radicable», con la
  factura y si llevaba el nombre o las iniciales;
- el paquete .zip de PDF hace lo mismo, glosa por glosa;
- lo que el motor envía a la entidad (correo, robot, radicar por entidad) sigue con el
  nombre completo;
- el nombre guardado no cambia: las iniciales van solo en el PDF.

#### PENDIENTE
- **P-50 (cada concepto con su propio aceptado en el Formato DGH)** va en el lote
  siguiente. Cuando una glosa de varios conceptos se contesta en un solo escrito, cada
  renglón repite lo aceptado de toda la glosa, y el DGH lo suma de más. Si no se aceptó
  nada, o se aceptó todo, se reparte solo. Si se aceptó una parte de toda la glosa, no hay
  de dónde saber cuánto le toca a cada concepto, y repartirlo sería inventar. Se propone
  avisarlo en la descarga para que el gestor conteste esos conceptos uno por uno en
  «Analizar» (PN-82).
- **Lo que sigue del grupo E con obra:**
  - en el motor: P-43 (NO LISTO si lo facturado pasa la tarifa institucional), P-48
    (los textos fijos y los cierres), P-60 (el código SOAT que usó la entidad) y P-50;
  - los bots: P-04, P-09, P-16, P-19, P-81, P-172 y P-197;
  - P-263, el robot de GENESIS desde «Marcar radicada».
- **Los del grupo E que esperan un dato del PC o de una persona:** P-34 (el export para
  IDRIPS), P-178 (el mapa de uso F8), P-185 y P-218 (medir en el PC), P-58 (que Yesid
  mire VCO) y P-210 (el conteo).

#### LO QUE SIGUE
- En el PC, después de fusionar:
  - bajar el Formato DGH de un día con glosas aceptadas y mirar la hoja «ACEPTADAS»;
  - entrar con un usuario de consulta, bajar un PDF radicable y mirar que lleve las
    iniciales; después, mirar la descarga en el registro de actividad de esa glosa.
- Grupo E, lote 2.

#### CHANGELOG
- **P-39.** `tests/test_tools/test_auditar_dev_eps.py` con datos inventados y
  `tools/README_AUDITAR_DEV_EPS.md` sin los documentos reales.
- **P-260.**
  - `app/services/sugerencia_mesa.py`: las ramas de lo ya aceptado devuelven `REVISAR`,
    con `TITULO_YA_ACEPTADA` y `TITULO_ACEPTADA_EN_PARTE`, `valor_aceptado = 0` y el dato
    en `aceptado_en_el_tramite`;
  - `app/services/radiografia_cartera.py` cuenta con ese dato;
  - `app/api/routers/conciliacion.py`: `SugerenciaOut.aceptado_en_el_tramite`;
  - `static/index.html`: la insignia «Revisar (ya se aceptó)».
- **P-83.**
  - `app/api/routers/exportar.py`: `_ESTADOS_ACEPTADAS` y
    `_aceptadas_con_los_mismos_filtros`. La cuenta de la hoja principal no resta las de
    la otra hoja.
  - `app/services/exportar_dgh.py`: `generar_excel_dgh(aceptadas=...)` y
    `_llenar_hoja_dgh`. Lo que queda por fuera de la hoja de aceptadas va marcado con
    `"hoja": "ACEPTADAS"`.
- **P-158.**
  - `app/services/dictamen_pdf.py`: `generar_pdf_dictamen(paciente_visible=...)`;
  - `app/services/pdf_radicable.py`: lo pasa;
  - `app/api/routers/glosas.py`: el PDF suelto y el .zip usan `_puede_ver_paciente` y
    `_paciente_visible`, y `_anotar_la_descarga_del_pdf`;
  - `app/services/registro_actividad.py`: «Descargó el PDF radicable».
- **Guía:** la fila «PDF radicable» de la Bandeja, la del «📥 Formato DGH» y un párrafo
  en 3.7 (la sugerencia de la mesa).
- **Pruebas nuevas:**
  - `tests/test_services/test_el_dgh_con_la_hoja_de_aceptadas.py` (6);
  - `tests/test_api/test_el_pdf_radicable_con_iniciales.py` (7);
  - en `test_sugerencia_mesa.py`, la parametrizada de P-260 (6) y la de la insignia.
- **Pruebas ajustadas a lo que decidió Yesid:** en `test_sugerencia_mesa.py`,
  `test_la_mesa_sabe_lo_que_contesto_el_motor.py` y `test_mesa_conciliacion.py`, las que
  esperaban «Aceptar».
