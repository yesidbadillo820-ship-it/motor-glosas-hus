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

#### PENDIENTE

- **De Yesid:**
  1. correr el comando de solo lectura que lista la carpeta de ejemplo
     (`ENV-237885-OK-C`) y pegar lo que salga;
  2. decir qué quiere decir «-C» en `ENV-237885-OK-C`, y «-DGH» en otros envíos;
  3. decir cuál archivo de esa carpeta es la evidencia de que se subió (pantallazo,
     PDF del portal o correo);
  4. pasar lo que pide cada EPS para radicar, si existe en algún documento o Excel;
  5. decir con cuál entidad empieza el primer robot;
  6. decir si se juntan las pestañas de «Subir Excel» en un solo «Recibir glosas».

#### LO QUE SIGUE

- **Con la carpeta real a la vista:** la regla de la evidencia de radicación.
  Cada factura sale como una de estas:
  - radicada con evidencia;
  - radicada sin evidencia;
  - pendiente;
  - incompleta.
- **Con la lista de cada EPS:** que el motor revise cada factura contra lo que pide
  su EPS, no solo contra la norma.
- **Un solo lugar en el menú para radicar facturas,** con el informe de Y: adentro y
  fuera de las pantallas de glosas.
- **El primer robot,** para una entidad, con la factura falsa primero.

#### CHANGELOG

- No se tocó código. Solo esta nota y RF-13 en el registro de decisiones.
