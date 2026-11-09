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

#### PENDIENTE

- **De Yesid:** subir al chat el archivo `listado_ENV-237885.txt`, o pegar lo que
  tiene.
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
