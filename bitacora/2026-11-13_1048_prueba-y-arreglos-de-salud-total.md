### Prueba y arreglos de «Salud Total» (13-11)

**Lo que pidió Yesid el 13-11-2026 (9:10 a. m.):** «arregla todo lo de sugerencias y
todo lo que salga en los botones que hacen falta». Este es el último de los tres que
faltaban. Aquí va la prueba, lo que se arregló y **una decisión que es de Yesid**.

**Qué es.** Se sube el TXT de la notificación de glosas de Salud Total y el motor arma
el archivo de respuesta que se carga en el portal de la entidad. Hay tres formas de
responder: «Extemporánea» (o de fondo, si la glosa llegó en términos), «Ratificada» y
«Analizar con IA».

**Cómo se probó, y su límite.**
- En la copia de prueba, con una notificación **ficticia** de 4 glosas (tarifas,
  soportes y facturación), a 1366, con las cuentas de gestor, coordinación y consulta.
- **No se usó «Analizar con IA»**: gasta cupo y la copia no tiene claves. Lo de la IA
  se probó con una IA de mentira que cuenta cuántas veces la llaman.
- **Lo que no se pudo ver aquí:** una notificación de verdad, ni si el portal de Salud
  Total recibe bien el archivo. Eso solo se sabe cargándolo.

**Nota (la pone Claude): 5 de 10, como estaba.**

| Parte | Nota | Por qué |
|---|---|---|
| Las cuentas del plazo | 7 | Cuenta bien los días hábiles y no alega extemporaneidad sin la fecha. |
| El archivo que entrega | 3 | Con extemporaneidad salía mal armado, y sin la petición de levantar la glosa. |
| La pantalla | 5 | El campo de la fecha oculto al abrir, avisos mal dichos y la IA sin avisar el costo. |

**Lo que sí estaba bien, para que conste.**
- Sin la fecha de recepción **no alega extemporaneidad**: responde de fondo, y lo avisa.
- El radicado sale como texto y los valores como los manda la entidad.
- El archivo va en la codificación que espera el portal (las tildes no se dañan).
- A quien solo consulta, el motor no le deja armar respuestas.

**Lo que no cuadraba, y cómo quedó.**

| # | Cómo estaba | Cómo quedó |
|---|---|---|
| 1 | **El archivo de extemporaneidad salía con 14 columnas en vez de 12.** El texto traía «20 DÍAS EPS FORMULAR \\| 15 DÍAS IPS RESPONDER \\| 10 DÍAS EPS DECIDIR», y esa barra es la que separa las columnas. La observación llegaba cortada en «(20 DÍAS EPS FORMULAR». Estaba así por lo menos desde el 13-10-2026: hasta ahí llega el historial que se pudo mirar aquí. | Las barras del texto pasaron a punto y coma, y el archivo ya no deja pasar una barra dentro de una casilla, la escriba una plantilla o la IA. Las 12 columnas, siempre. |
| 2 | **Con «Analizar con IA» se pagaba dos veces:** «Vista previa» pasaba cada glosa por la IA y «Descargar respuesta» las volvía a pasar todas. Y lo descargado podía no ser lo que se vio. | El motor guarda 30 minutos lo analizado. «Descargar» baja eso mismo, sin volver a la IA. |
| 3 | **La IA arrancaba sin avisar** lo que tarda ni lo que gasta. | Pregunta antes: «Tarda varios minutos y gasta cupo de la IA». |
| 4 | **La pantalla abre en «Extemporánea», pero el campo de la fecha nacía oculto.** Solo salía al cambiar de tipo y volver. La primera vista previa siempre decía «sin fecha». | El campo nace a la vista. |
| 5 | **Los avisos salían mal armados:** «Seleccione un archivo TXT primero error», «Vista previa cargada success», «Archivo descargado success». | «Falta el archivo — Escoja primero el TXT…», «Vista previa lista — 4 renglones…», «Archivo descargado — nombre · 4 renglones». |
| 6 | Con una **fecha posterior a la de la glosa** decía «ingrese la fecha», y la persona ya la había puesto. | «La fecha de recepción que puso no sirve para contar el plazo: es posterior a la fecha de la glosa (10/07/2026)». |
| 7 | **A «consulta» le salía en el menú**, pero cada botón le contestaba que no. | Ya no le sale: es una pantalla de trabajo. |
| 8 | En clave: «Procesar Glosas», «NumeroRad», «NUMREG», «Cod. Respuesta», «Extemporánea (Auto - fuera de términos)». | «Responder glosas», «Radicado», «N.º de registro», «Código de respuesta», y las tres formas explicadas. |
| 9 | Menores: la tabla mostraba 50 filas y callaba; lo que se avisaba se iba en segundos. | Dice «Aquí se ven las primeras 50 de N». Lo importante queda escrito debajo de los botones. |

**Lo que NO se arregló, porque lo decide Yesid (P-209 del registro).**

1. **La respuesta de extemporaneidad sale sin la petición de levantar la glosa.**
   - Salud Total admite 500 letras por observación. El texto de extemporaneidad mide
     578.
   - El motor lo corta en el último punto que cabe. Termina en «(HAN TRANSCURRIDO N DÍAS
     HÁBILES).» y se pierde el final:
     **«SE EXIGE EL LEVANTAMIENTO INMEDIATO Y DEFINITIVO DE LA TOTALIDAD DE LAS GLOSAS.
     CARTERA@HUS.GOV.CO.»**
   - Para las ratificadas ya existe un texto corto, hecho a propósito. Para las
     extemporáneas no.
   - **Cómo acortarlo es decisión suya**, porque es lo que se radica ante la entidad.
     *Lo propone Claude*, quitando dos pedazos y sin agregar nada (queda en 482 letras):

     > ESE HUS RECHAZA LA GLOSA COMO EXTEMPORÁNEA E IMPROCEDENTE. CONFORME AL MARCO
     > CONTRACTUAL VIGENTE, EL PLAZO APLICABLE PARA QUE LA EPS FORMULE GLOSAS ES DE 20
     > DÍAS HÁBILES DESDE LA RECEPCIÓN DE LA FACTURA. CONFORME AL ART. 57 LEY 1438/2011
     > OPERACIONALIZADO POR EL MANUAL ÚNICO RES. 2284/2023, LA GLOSA ES EXTEMPORÁNEA AL
     > HABERSE SUPERADO ESTE PLAZO (HAN TRANSCURRIDO N DÍAS HÁBILES). SE EXIGE EL
     > LEVANTAMIENTO INMEDIATO Y DEFINITIVO DE LA TOTALIDAD DE LAS GLOSAS.
     > CARTERA@HUS.GOV.CO.

     Se le quitan «(CRITERIO INSTITUCIONAL HUS)» y «(20 DÍAS EPS FORMULAR; 15 DÍAS IPS
     RESPONDER; 10 DÍAS EPS DECIDIR)».
   - **Mientras tanto**, la pantalla ya lo avisa: «a N respuesta(s) se les recortó el
     final para caber en las 500 letras».
2. **Ese mismo texto dice «CONFORME AL MARCO CONTRACTUAL VIGENTE».** El motor tiene
   anotado que con Salud Total **no hay contrato**, y por eso el texto de tarifas dice
   «SIN CONTRATO VIGENTE ENTRE LAS PARTES». Las dos frases pueden salir en el mismo
   archivo. Si la de extemporaneidad debe decir otra cosa, lo dice Yesid.

**Lo que se vio y no se tocó.**
- La pantalla no guarda nada: no queda registro de qué archivo se respondió ni cuándo.
- «Analizar con IA» recorta la respuesta de la IA en el último punto que cabe en las 500
  letras. Puede pasar lo mismo del punto 1.
- El archivo se llama `RTAGLOSA_900006037_<fecha>_1.txt` siempre con «_1»: dos archivos
  del mismo día se llaman igual.

**Cómo se comprobó.**
- **51 pruebas nuevas:** 30 del motor y 21 de la pantalla. Contra el código de antes
  fallan 39: prueban los defectos. Las otras 12 vigilan lo que ya estaba bien. Se
  ajustaron las pruebas del menú (consulta pasa de 27 pantallas a 26).
- **En vivo**, antes y después, con el mismo archivo:
  - el archivo descargado: columnas por renglón 12, 14, 14, 14, 14 → **12, 12, 12, 12,
    12**;
  - al abrir, el campo de la fecha no se veía → se ve;
  - con la fecha 04-05-2026 (50 días hábiles antes de la glosa): las cuatro salen
    RE9502;
  - con la fecha 01-09-2026 (posterior): dice que no sirve y cuál es la de la glosa;
  - a consulta ya no le sale en el menú.
- **La batería completa** se corre al cerrar la tanda. El resultado va en la nota de
  cierre.

#### PENDIENTE

- **Lo que decide Yesid (P-209):** el texto corto de extemporaneidad para Salud Total, y
  si debe seguir diciendo «conforme al marco contractual vigente».
- **Si se cargó en el portal un archivo de extemporaneidad hecho en esta pantalla**
  (por lo menos del 13-10 para acá), conviene revisar cómo lo recibió Salud Total: salió
  con dos columnas de más. El comando de la nota de «Pre-auditoría antes de facturar»
  dice cuántas veces se abrió la pantalla; no dice qué se descargó, porque eso no queda
  guardado.
- **Probar con una notificación de verdad** cuando esto esté desplegado: «Vista previa»,
  revisar, «Descargar» y cargar en el portal.
- Que Yesid confirme que consulta no tenga esta pantalla (PN-37).

#### LO QUE SIGUE

- Cerrar la tanda: batería completa, subir y abrir el PR.
- Después, «Analizar glosa» a fondo, que es lo que más interesa para cerrar la semana.

#### CHANGELOG

- `app/services/salud_total_service.py`:
  - `OBS_EXTEMPORANEA` y los dos textos de `OBS_TA_POR_TIPO` ya no llevan «|»;
  - `_una_linea()` cambia el separador del archivo (`SEPARADOR_DEL_ARCHIVO`) por «/»,
    y `generar_txt_respuesta()` la aplica a todas las casillas de texto;
  - cada respuesta trae `FechaGlosa` y `ObservacionRecortada` (no van al archivo).
- `app/api/routers/salud_total.py`:
  - la vista previa trae `fecha_recepcion_posterior`, `fecha_de_la_glosa` y
    `observaciones_recortadas`;
  - lo analizado con IA se guarda 30 minutos por persona, archivo y fecha
    (`_guardar_analisis`, `_analisis_guardado`); `POST /procesar` lo reúsa y lo dice en
    `X-Analisis-De-La-Vista-Previa`; también manda `X-Filas`.
- `app/models/schemas.py`: `SaludTotalPreviewOut` con los tres datos nuevos.
- `static/index.html`: el panel y todo el código de la pantalla (`stAviso`,
  `stLoQueSeSube`, `stSobreElPlazo`, `stNotaDelRecorte`, `previewSaludTotal`,
  `analizarSaludTotalConIA`, `procesarSaludTotal`).
- `static/v2/v2-base.js`: `salud-total` con `sinConsulta: true`.
- Pruebas: `tests/test_api/test_salud_total_despues_de_la_prueba.py` (30) y
  `tests/test_frontend/test_salud_total_los_arreglos_en_la_pantalla.py` (21);
  ajustadas `test_una_sola_pagina.py` y `test_salud_total_analizar_ia.py`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: 4.18 entera y la tabla de pantallas por rol.
