### Radicar facturas: lo que pidió Yesid el 09-11 y por dónde se empieza

**Lo que pidió Yesid el 09-11-2026**, en la prueba y error del menú, después de ver
«Subir Excel». Quedó como **RF-13** en `docs/DECISIONES_DEL_AUDITOR.md`, con sus
palabras:
- **Dos apartados que funcionen:** uno para radicar ante las entidades las
  respuestas a las glosas, y otro para radicar los servicios (las facturas).
- **El de facturas, sobre las carpetas de `\\Prime\radicacion_2026`.** Ahí las
  radicadoras dejan, por mes, entidad y persona, los soportes que se envían y la
  evidencia de lo que se subió. Ejemplo:
  `11. NOVIEMBRE 2026 - SOPORTES RADICACION\ALIANZA MEDELLIN\KARIN\ENV-237885-OK-C`.
- **Lo que quiere que haga el motor:**
  1. revisar esas carpetas;
  2. revisar que los soportes estén bien tipificados y completos, como los pide cada
     EPS;
  3. armar, entrar a las plataformas y radicar, con el motor como tercero que lleva
     el registro de todo.
- **Sobre «Subir Excel»:** sigue sin entender qué hace, y le parece que repite lo
  de otros botones.

**Lo que se le explicó: qué ya hace el motor y qué falta.**
- **Revisar las carpetas: ya lo hace.**
  - Cada noche lee todo `\\Prime\radicacion_2026`. En el PC son 124.949 facturas y
    1.055.860 archivos (Diagnóstico del 09-11).
  - De la ruta saca el mes, la entidad, quién radicó y el envío.
  - Con eso arma el «Informe de lo radicado en Y:»: qué está radicado, qué falta, qué
    está en «Con inconvenientes» y qué no cruza con el DGH.
  - Con la regla de RF-07, el envío que dice «OK» está radicado.
  - **Falta:** comprobar que dentro de cada envío esté la evidencia de que se subió.
    Hoy el motor se fía del «OK» del nombre. No se sabe qué archivo es esa evidencia,
    ni qué quieren decir «-C» y «-DGH» después del «OK».
- **Revisar los soportes: la mitad.**
  - Ya revisa lo que pide la norma (Res. 2284 de 2023):
    - los nombres del Anexo Técnico 2, que tiene 16 tipos (FEV, HEV, EPI, PDX…);
    - que estén el XML, el RIPS y el CUV;
    - los 22 días hábiles de la causal DE56.
  - Con eso, cada factura sale LISTA o NO LISTA, con el porqué.
  - **Falta:** lo que pide cada EPS además de la norma. No está escrito en ninguna
    parte del motor: la ficha de entidades solo trae el portal, el correo y el
    contacto.
- **Armar y radicar: armar sí, entrar a las plataformas no.**
  - Ya arma una carpeta por factura LISTA, con los nombres del Anexo 2, en
    `D:\USUARIO CARTERA\Documents\SIIFA\RADICACION\<ENTIDAD>\<fecha>`. Tiene el piloto
    con la factura falsa de COOSALUD (RF-04).
  - Ya lleva el registro de lo que marca la radicadora: fecha, número de radicado y
    nota. Sale «Radicada según el radicador» hasta que el motor la ve en Y:, y
    entonces «Radicada y confirmada» (RF-12).
  - **Falta:** los robots que entran a cada plataforma y radican. El 04-11 quedó «a
    mano por ahora» (RF-10). Lo de hoy lo cambia.
- **Por qué no se ve claro:** lo de facturas está repartido en tres lugares:
  - «5 · Facturas nuevas → Radicar facturas nuevas», con los cuatro pasos de RF-10.
    Los pasos 1 a 3 están hechos; el 4, Seguimiento, no;
  - «4 · Cerrar → Radicación y plazos», donde se actualiza el informe de Y:;
  - «3 · Enviar → Radicar respuestas en portales», donde sale otra vez el mismo
    informe, mezclado con las glosas.
- **Lo que es «Subir Excel»:** recibir las glosas que devuelven las EPS, no radicar
  facturas. Dos de sus pestañas hacen casi lo mismo con el mismo libro.

**Las respuestas de Yesid (09-11, más tarde).** Quedaron en RF-13.
- **La «C»:** «la C es que aveces asi lo colocan sin mas». En el nombre del envío
  solo cuenta el «OK».
- **La evidencia de que se subió:** «pantallazos, pdf y imagenes».
- **El listado:** corrió el comando y quedó en su PC, en
  `D:\USUARIO CARTERA\Documents\SIIFA\listado_ENV-237885.txt`. El archivo no llegó
  al chat, y esta sesión no ve su PC.
- **Lo que pide cada EPS:** con razón, recordó que ya había dado el Excel «RADICAR
  FACTURAS ENTIDADES» (RF-01, RF-06), y que se le vuelve a pedir lo que ya dio.
  - Fue un error de Claude: ese Excel está cargado en la ficha (146 entidades) y
    había que mirarlo antes de preguntar.
  - Mirado ahora: trae dónde y cómo se radica en cada entidad, y para devoluciones
    y glosas el medio, el manual (3 entidades) y observaciones. No trae la lista de
    soportes que exige cada EPS.
  - Para eso hay 12 perfiles de junio (`data/perfiles_radicacion.json`): todas
    piden el CUV menos ADRES y la Aseguradora Solidaria, que piden FURIPS y más.
- **Lo propuso Claude:** aprender lo que pide cada EPS de lo que las radicadoras
  de verdad le mandan, envío por envío. No hay que pedirle nada más a Yesid.

**Lo que trae el envío del ejemplo** (`listado_ENV-237885.txt`, que Yesid subió al
chat; ALIANZA MEDELLIN, KARIN, noviembre):
- **Una sola factura:** HUS576677.
- **Suelto en la carpeta del envío:** `Certificado_Carga_Soporte_20261105161338782_900006037.pdf`
  (236 KB, 05-11-2026, 4:14 p. m.). Es el certificado de la plataforma: el nombre
  lleva la fecha y la hora de la carga y el NIT del hospital. Es la evidencia.
- **En la carpeta de la factura:**
  - 11 soportes, todos con el nombre de la norma (`TIPO_900006037_HUS576677`):
    FEV, HEV, EPI, PDX, DQX, RAN, HAU, HAM, OPF, CRC y PDE. CRC y PDE van en
    `.PDF` con mayúscula, que el informe cuenta como observación menor;
  - `HUS576677.zip` (6,3 MB, 05-11, 4:13 p. m.): el paquete que se subió, un minuto
    antes del certificado.
- **No se ven sueltos el XML, el RIPS ni el CUV.** Deben de ir dentro del ZIP. El
  informe de Y: ya mira dentro de los ZIP, sin abrirlos
  (`informe_radicacion_y.py`, cerca de la línea 662).
- **Las fechas:** los soportes se guardaron el 15 y el 22 de octubre. El ZIP y el
  certificado son del 5 de noviembre.

**Lo que se encontró en el código:** hoy el motor no ve ese certificado. El índice
nocturno (`soportes_autodiscovery_service.py`, `rebuild`) solo guarda dos clases de
archivo:
- los que llevan el número de la factura en el nombre;
- unos pocos compartidos (FURIPS, XML, ResultadosMSPS), y solo si están en la misma
  carpeta que las facturas.

El certificado no lleva número y está en la carpeta del envío. Por eso hoy el motor
no puede decir «con evidencia» o «sin evidencia».

**La regla que se propone medir** (RF-13, con las palabras de Yesid). Un envío
tiene evidencia si trae alguno de estos:
- una imagen sin el número de la factura;
- un PDF que no lleve el número de la factura ni empiece con el código de un
  soporte (FEV, HEV…).

Las imágenes con el número de la factura se cuentan aparte, porque pueden ser un
pantallazo o un soporte escaneado.

**Lo que no cuadra (de paso):** dos partes del motor dicen distinto qué es el PDE.
- `informe_radicacion_y.py` lo trae de la norma (Anexo 2, hojas 16-17): «Evidencia
  del envío del trámite respectivo».
- `tools/radicar_facturacion.py`, de junio, dice «Resultado de procedimientos /
  evolución».
- Manda la norma. El de junio se corrige cuando se toque esa herramienta.

**La medición de noviembre (09-11).** Yesid la corrió en el PC: tardó 62 s y leyó
10.000 carpetas. Mandó `evidencia_radicacion_NOVIEMBRE.txt`.
- **Las cifras:**
  - 1.031 envíos, de los que 653 dicen «OK»;
  - de esos 653, 568 traen algo que parece evidencia y 85 no traen nada. Esos 85
    son 588 facturas.
- **Dónde falta más:**
  - FAMISANAR: 18 de 19 envíos con «OK» no traen evidencia;
  - DISPENSARIO: 16 de 39;
  - NUEVA EPS: 15 de 252, que son 236 facturas;
  - LA PREVISORA: 10 de 19;
  - ADRES: 9 de 9;
  - FOMAG: 5 de 9;
  - «NUEVA»: 4 de 4, que son 69 facturas.
- **Cómo guardan la evidencia:**
  - sobre todo con capturas de pantalla (605);
  - certificados de la plataforma (`CertificadoRadicado.pdf`, 94; `Certificado_#_#_#.pdf`,
    30);
  - actas de radicación (`Acta Radicacion RAD-…`, 99);
  - correos guardados en PDF («Proceso en revisión Radicado No …», 31);
  - reportes de cargue.
- **Lo que la primera regla contó mal:**
  - **Soportes de la factura que no tienen el nombre de la norma**, como FURIPS.pdf
    (44), HISTORIA CLINICA.pdf (43), OTROS.pdf (43), FACTURA.pdf (36),
    «Certificado de Furips» y «Certificado de Rips» (36 cada uno), ORDEN MEDICA,
    CRC.PDF y `HUWS….pdf` (HUS mal escrito).
    - Pasa sobre todo en las de SOAT: MUNDIAL DE SEGUROS salió con 32 de 32 envíos
      con evidencia, y no debe de ser así.
    - Además es un hallazgo del punto 2: esos soportes están mal tipificados.
  - **217 PDF que solo tienen números en el nombre.** Pueden ser el número del
    envío, el de la factura sin «HUS» o el radicado de la plataforma.
  - **2 pantallazos que se llaman «ERROR».** Puede que esa carga haya fallado aunque
    la carpeta diga «OK».
  - **Los nombres de las entidades varían** según la carpeta: «NUEVA» y «NUEVA EPS»,
    «MUNDIAL» y «MUNDIAL DE SEGUROS», «PREVISORA» y «LA PREVISORA».
  - **Los 15 ejemplos de «OK» sin evidencia que salieron** están en «1. COMPARTIDA»,
    la carpeta de Facturación, y son de COOSALUD y del DISPENSARIO. Pueden ser
    más, porque solo se listaron los primeros 15.
- **La regla afinada** (lo propuso Claude). Cada archivo de imagen o PDF del envío
  cae en una de estas clases:
  - evidencia, por el nombre: captura, certificado, acta de radicación, radicado,
    cargue, comprobante, correo;
  - soporte sin el nombre de la norma: FURIPS, RIPS, historia, factura, otros, orden,
    validador…;
  - error: el nombre dice «ERROR»;
  - dudoso: un PDF solo con el número del envío o con otro número, una imagen con
    el número de la factura, o un nombre que no dice nada.

  Cada envío con «OK» sale: con evidencia, sin evidencia, dudoso o solo con error.

**La medición de todos los meses (09-11, regla afinada).** Yesid la corrió en el PC:
tardó 17,7 minutos y leyó 174.000 carpetas. Mandó `evidencia_radicacion_TODOS.txt`.
- **De febrero a noviembre hay 19.093 envíos.**
  - 13.020 dicen «OK».
  - 6.073 no lo dicen: según RF-07 no están radicados, salvo que el DGH diga otra
    cosa, y eso lo cruza el informe de Y:.
- **De los 13.020 con «OK»:**
  - 5.732 (44 %) traen evidencia clara;
  - 2.854 (22 %) no traen nada;
  - 4.418 (34 %) traen un archivo que no se sabe si es evidencia (por aclarar);
  - 16 solo traen un pantallazo de ERROR;
  - 48 en total tienen un archivo de ERROR adentro.
  - Las facturas de los envíos sin evidencia clara (sin, por aclarar y solo error)
    son 46.101.
- **Sin nada, juntando los nombres de carpeta de cada entidad:**
  - COOSALUD: 1.137 de 3.078;
  - NUEVA EPS: 476 de 4.480;
  - ADRES: 456 de 646;
  - AXA: 248 de 303;
  - LA PREVISORA: 158 de 330;
  - FOMAG: 62 de 363;
  - FAMISANAR: 61 de 63;
  - SALUD TOTAL: 39 de 45.
- **Lo que tiene ERROR** son pantallazos de CUV falso, error de la plataforma o
  «ERROR PLATAFORMA MINISTERIO».
  - Solo error, por ejemplo: FAMILIAR DE COLOMBIA (ENV-222659 y ENV-223090, «PASO A
    MARZO»), FOMAG (ENV-222924, ENV-223616), NUEVA EPS (ENV-222514), LA PREVISORA
    (ENV-226777, 226782, 228570, 228730) y SEGUROS DEL ESTADO (ENV-223967).
  - Hay además una carpeta que se llama `ENV-209542-OK-ERROR`, de COOSALUD.
- **Lo que deja el 34 % por aclarar:**
  - **5.058 PDF que se llaman con el número del envío** (`237561.pdf` dentro de
    `ENV-237561-OK`). Claude cree que es la relación del envío que sale del DGH,
    pero no está comprobado.
  - **Nombres que no dicen qué son:**
    - «Direccion de Sanidad Policia Nacional.pdf» (995): todos los de la Policía;
    - «CMVIQ#.pdf» (376);
    - «Acta.pdf» (101);
    - «reporte.html.pdf» (101);
    - «ACTIVA IT.pdf» (57);
    - «creandosoft__FCV.pdf» (47);
    - «PLATAFORMA.pdf» (33);
    - «ADRES.pdf» (46);
    - «Conexiones Savia.pdf» (18).
  - **Nombres que son soportes y no evidencia:** «Resultado Validación.pdf» (238),
    `fv#.pdf` (92), `#_HUS_#.pdf` (81), «SOPORTES.PDF», «PARAFISCALES.pdf» y
    «Formato de Devolucion.pdf». Se pasan a soporte sin preguntar.
- **El punto 2, la tipificación:** hay 5.304 soportes sin el nombre de la norma:
  - OTROS.pdf (1.237), FURIPS.pdf (1.235), HISTORIA CLINICA.pdf (1.228), FACTURA.pdf
    (771) y `#-recibido.pdf` (410);
  - casi todos son de SOAT: AXA, MUNDIAL y PREVISORA.
  - Puede ser que la plataforma de la aseguradora los pida con esos nombres. No se
    dice que están mal hasta que Yesid lo confirme.
- **Las entidades salen con varios nombres de carpeta.**
  - Por ejemplo: POLICIA, POLICIA NACIONAL y PONAL; MUNDIAL, COMPAÑIA MUNDIAL y
    MUNDIAL DE SEGUROS; «NUEVA EPS-OK»; y una carpeta «x» con 38 envíos.
  - En el motor se usa la entidad del DGH, como ya hace el informe de Y:.
- **Los 10 ejemplos que salieron sin evidencia** están en «1. COMPARTIDA», la carpeta
  de Facturación: dicen «OK», pero no pasaron a la carpeta de una radicadora.

**El paso 3, hecho (10-11-2026).** Yesid: «dale, arranca con el 1».
- **Lo que hace ahora el informe de lo radicado** (`app/services/informe_radicacion_y.py`):
  - lista una vez la carpeta de cada envío, con sus subcarpetas. Las de cada
    factura ya estaban listadas y no se repiten;
  - decide con la regla de `app/services/evidencia_radicacion.py`:
    - CON EVIDENCIA, si hay una captura o imagen, un certificado, un acta o
      constancia, un radicado, un cargue, un comprobante o un correo;
    - SOLO ERROR, si lo único es un archivo que dice «ERROR»;
    - POR ACLARAR, si hay algo que no dice qué es;
    - SIN EVIDENCIA, si no hay nada;
  - cada factura radicada lleva el estado de su envío y el archivo que lo decide.
- **Dónde se ve:**
  - **en la pantalla «Radicación y plazos»,** el bloque «La evidencia de que se
    subió»: las cuatro cuentas y dos tablas, por entidad y por quién radicó. Solo
    cuentas, sin rutas ni facturas;
  - **en el Excel:**
    - el RESUMEN, con «Ver cuáles →»;
    - la columna «Evidencia de que se subió» en RADICADAS;
    - dos hojas nuevas, ENVIOS_SIN_EVIDENCIA y ENVIOS_CON_ERROR;
    - la regla, en NORMA_Y_FUENTES.
- **Cómo se comprobó:**
  - **pruebas nuevas:** 90 de la regla, con los nombres reales de la medición, y 8
    del informe completo. Entre ellas, el envío de KARIN que mandó Yesid, un SOAT
    con FURIPS.pdf, un error solo, un error seguido del cargue bueno, el PDF con el
    número del envío, uno sin «OK» y uno de FAMISANAR sin carpeta de envío;
  - **las pruebas de siempre:** las 113 del informe, las de radicar facturas y las
    de las pantallas siguen pasando;
  - **en la copia de prueba, de punta a punta:**
    - se armaron 28 carpetas de envío inventadas y se generó el informe desde la
      página;
    - dio 26 envíos con «OK»: 13 con evidencia, 7 sin nada, 5 por aclarar y 1 solo
      con ERROR, que es lo que se armó;
    - el bloque sale bien en la pantalla, sin errores de la página;
    - el Excel trae las dos hojas nuevas.
- **De paso:** las cajas del bloque no llevan flechas entre ellas, porque son
  grupos y no pasos.
- **El PR:** #1108, en borrador. Yesid: «dale, cuando salga VERDE haz el PR».
  - La batería salió VERDE sobre el commit 2b3dfe9a: pasaron 25.633 y se saltaron
    55, en 11 minutos y 45 segundos.
  - El CI de GitHub volvió a caer en 3 segundos, sin registro: no tiene runners.
    Se relanzó una vez, como siempre.

#### PENDIENTE

- **En el PC, cuando se fusione:** «Radicación y plazos» → «Actualizar el informe».
  Tarda más que antes: un listado por cada envío, unos 19.000. Después, mirar el
  bloque nuevo y el Excel.
- **De Yesid, tres respuestas para cerrar el 34 %:**
  1. qué es el PDF que lleva solo el número del envío;
  2. cuáles de los nombres por aclarar son evidencia de que se subió;
  3. si en SOAT la aseguradora pide los soportes como FURIPS.pdf, HISTORIA
     CLINICA.pdf, FACTURA.pdf y OTROS.pdf.
- **Más adelante, cuando se llegue ahí:**
  - con cuál entidad empieza el primer robot;
  - si las pestañas de «Subir Excel» se juntan en un solo «Recibir glosas».

#### LO QUE SIGUE

- **Paso 3, meter la regla al motor** (con las tres respuestas, o antes con «por
  aclarar»):
  - el informe de Y: y la pantalla dicen, por envío y por factura: con evidencia,
    sin evidencia, por aclarar o con error;
  - todo eso por entidad (la del DGH), por mes y por radicadora;
  - con una hoja de los envíos sin evidencia y otra de los que tienen ERROR;
  - sin correr comandos.
- **Lo que pide cada EPS, aprendido de los envíos con «OK»:** por EPS, qué tipos de
  soporte van en casi todos sus envíos. Se cruza con la norma y los perfiles de
  junio, y Yesid lo revisa y corrige en una tabla. Con eso, el motor revisa cada
  factura contra su EPS.
- **Un solo lugar en el menú para radicar facturas,** con el informe de Y: adentro y
  fuera de las pantallas de glosas.
- **El primer robot,** para una entidad, con la factura falsa primero.

#### CHANGELOG

- **Nuevo:**
  - `app/services/evidencia_radicacion.py`: la regla, el veredicto del envío y la
    lista de cada envío;
  - `tests/test_services/test_evidencia_radicacion.py`.
- **Cambia:**
  - `app/services/informe_radicacion_y.py`:
    - `armar_informe` lista los envíos y pone la evidencia en cada factura;
    - `_envios_por_evidencia`, nuevo;
    - `para_la_pantalla`, con el bloque `evidencia`;
    - `escribir_excel`: el RESUMEN, la columna de RADICADAS (el rojo de los 22 días
      pasa a la columna 11), las dos hojas nuevas y NORMA_Y_FUENTES;
  - `static/v2/v2-pantallas.js`: `evidenciaDeLoRadicado`;
  - `static/v2/v2.css`: `.rd-clases`, sin flechas;
  - `tests/test_services/test_informe_radicacion_y.py`: la lista de hojas y la
    clase `TestLaEvidenciaDeQueSeSubio`;
  - `docs/INFORME_RADICACION_Y.md` y el registro de decisiones (RF-13).
