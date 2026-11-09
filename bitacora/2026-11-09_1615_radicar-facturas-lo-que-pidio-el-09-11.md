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

#### PENDIENTE

- **De Yesid:** correr la medición de noviembre, que es un comando de solo
  lectura (puede tardar unos minutos), y subir al chat el archivo que deja,
  `D:\USUARIO CARTERA\Documents\SIIFA\evidencia_radicacion_NOVIEMBRE.txt`. El script
  está en la respuesta del chat del 09-11. Se probó aquí con un árbol de carpetas
  inventado que copia la forma real.
- **Más adelante, cuando se llegue ahí:**
  - con cuál entidad empieza el primer robot;
  - si las pestañas de «Subir Excel» se juntan en un solo «Recibir glosas».

#### LO QUE SIGUE

- **Con el listado a la vista:** la regla de la evidencia (pantallazos, imágenes o
  un PDF que no sea un soporte de la factura). Cada factura sale como una de estas:
  - radicada con evidencia;
  - radicada sin evidencia;
  - pendiente;
  - incompleta.
- **Lo que pide cada EPS, aprendido de los envíos con «OK»:** por EPS, qué tipos de
  soporte van en casi todos sus envíos. Se cruza con la norma y los perfiles de
  junio, y Yesid lo revisa y corrige en una tabla. Con eso, el motor revisa cada
  factura contra su EPS.
- **Un solo lugar en el menú para radicar facturas,** con el informe de Y: adentro y
  fuera de las pantallas de glosas.
- **El primer robot,** para una entidad, con la factura falsa primero.

#### CHANGELOG

- No se tocó código. Solo esta nota y RF-13 en el registro de decisiones.
