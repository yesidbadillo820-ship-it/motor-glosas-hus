### «Preparar paquete de radicación», para una factura o para varias (17-11)

Es la segunda parte del encargo de Yesid del 17-11 sobre «Radicación y plazos»
(RF-17): «Cuando seleccione una factura o un grupo de facturas, debe poder solicitar:
Preparar paquete de radicación». La primera parte (de la cifra a las facturas y a sus
soportes) está en la nota de las 10:42.

**Qué hace el botón.** Está dentro de «Revisar soportes» de cada factura y, para
varias, encima de la lista (se marcan con una casilla; hasta 100 de una vez).

1. Lee de Y: lo que hay en ese momento de la factura.
2. Arma una **copia organizada** en la carpeta de los paquetes, la misma del paso 2 de
   «Radicar facturas nuevas» (`<ENTIDAD>\<fecha>\HUS…`). Saca lo del ZIP de Facturación.
3. Deja por fuera lo que se comprobó que no va: el archivo repetido, el que por dentro
   dice ser de otra factura y el que trae en el nombre el número de otra factura.
4. Corrige, solo en la copia, lo que es seguro corregir: la forma del nombre de un
   soporte que ya trae su abreviatura, y lo que el instructivo de la entidad dice con
   todas las letras (cómo se llama el PDF de la factura, las extensiones en minúscula).
5. **Vuelve a revisar la copia.** El estado del paquete sale de lo que quedó en ella.
6. Deja la **validación** en Excel (con el **índice**: cada archivo, cómo se llamaba y
   en qué ruta está el original) y, si no le falta nada obligatorio, el **comprimido**.

**Lo que no hace.** No toca nada en Y: ni en net22. No envía nada a ninguna entidad.
No dice que estén todos los soportes médicos: eso lo mira quien radica.

**Cómo queda cada paquete.**

| Dice | Quiere decir |
|---|---|
| COMPLETO | Tiene el XML, el RIPS y el CUV de esa factura y nada quedó para revisar. |
| PARA REVISAR | Algo lo tiene que mirar o decidir una persona. Sale el comprimido, con el aviso. |
| INCOMPLETO | Le falta algo obligatorio. No sale comprimido. |
| SIN ARCHIVOS EN Y: / NO SE PREPARÓ | No había con qué, no está en el informe o ya se marcó radicada. |

**De dónde sale lo que pide cada entidad.** De los instructivos de las radicadoras
que mandó Yesid ese día. Quedaron pasados a reglas, cada una con el renglón del que
sale, **sin los usuarios, las claves ni los enlaces** que traían. Hay de nueve
entidades: ASMET SALUD, MUTUAL SER, COMPENSAR, CAPITAL SALUD, CAJACOPI / PROTEGER,
AIC, SUMIMEDICAL, SALUD TOTAL y la UIS. Por ejemplo, el de ASMET SALUD pide el
comprimido como `900006037_HUS….zip`, solo con los PDF. De las demás entidades el
paquete es la carpeta, con los nombres del Anexo Técnico 2.

**Se ve en el paso 3.** El paquete queda en la misma carpeta del paso 2, así que
aparece en el paso 3 de «Radicar facturas nuevas». Si le quedó algo pendiente, allá
sale con «REVISAR» y dice qué. La lista del día para el radicador también lo trae.

**Dos arreglos que salieron en el camino.**

- **La pantalla «Inicio».** Si uno salía de «Inicio» antes de que llegaran sus cifras,
  quedaba un error escondido en la página. Por eso una prueba de «Radicar facturas
  nuevas» fallaba a veces (4 de 16 corridas en la rama principal) y la batería salió
  una vez en ROJO. Se arregló la causa: ya no pinta en un cuadro que no existe.
- **«Revisar soportes» decía «COMPLETOS»** con un RIPS en TXT del formato viejo y sin
  CUV. Ahora queda PARA REVISAR y dice por qué.

**Cómo se comprobó.**

- 92 pruebas nuevas: 60 del trabajo en sí, 14 de lo que la pantalla le pide al motor y
  18 en un navegador de verdad contra el motor de verdad, con carpetas inventadas.
- Entre ellas: los originales quedan idénticos (se comparan uno por uno antes y
  después), lo incompleto no sale completo ni con comprimido, y un archivo abierto en
  Excel no tumba el trabajo.
- **Medido con el tamaño real** (125.373 facturas y 146 entidades, repitiendo lo que
  calcula el informe de un servidor inventado): guardar el detalle al final del informe
  tarda unos 10 segundos y ocupa 64 MB; la primera pantalla, 0,2 s; cada lista, menos
  de medio segundo; el Excel de una lista de 40.000 facturas, 8 s. No se midió el
  recorrido de Y: ni el informe mismo, que ya corrían antes en el PC.
- **Revisión en contra, hecha por Claude solo.** Salieron estos ajustes:
  - un paquete tocado a mano se nota también si le cambiaron un archivo por dentro
    sin cambiarle el peso, o si le crearon una subcarpeta (antes se habría vuelto a
    armar encima); lo que deja Windows en cualquier carpeta (`Thumbs.db`) no cuenta;
  - si lo que el motor anotó del paquete no se puede leer, no se arma encima;
  - si la preparación se corta, ya no queda «preparando» para siempre;
  - un comprimido viejo que alguien tenga abierto no tumba la preparación: se avisa
    que ya no vale, y el motor deja de ofrecerlo;
  - las rutas se comparan sin depender de las barras (el aviso de «está en la
    carpeta de otra factura» no se pierde por eso);
  - se comprobó que el motor lee bien el número de la factura dentro del documento
    adjunto de la DIAN (con la factura metida en CDATA o escapada).
- **Sin comprobar con lo real:** el contenedor no ve Y: ni la carpeta de los paquetes
  del PC. Falta la primera factura de verdad, con su XML de verdad.

#### PENDIENTE

- **En el PC, cuando esté fusionado:** «Actualizar el informe», abrir una factura de
  ASMET SALUD o de MUTUAL SER y oprimir «Preparar paquete de radicación». Mirar la
  carpeta que deja, el comprimido y la validación. Es el caso real que falta.
- **Que Yesid decida:**
  - P-216: tres cosas que los instructivos no dicen con todas las letras («#factura»
    con o sin prefijo, cuál NIT en «nit_#factura», el nombre completo del PDF);
  - P-217: si el instructivo «SUMIMEDICAL - MAISFEN» vale para MAISFEN;
  - P-218: cuál de lo que hoy «se hace a mano» se automatiza primero (los JSON de la
    AIC, el PDF único de SUMIMEDICAL, el envío de SALUD TOTAL).
- **Que Yesid confirme** lo que propuso Claude en RF-17: qué es seguro corregir, qué
  se deja por fuera y que PARA REVISAR lleve comprimido.
- El Word de la guía de uso no se volvió a armar: lo cambian varios chats a la vez y
  choca. La figura 7 sigue siendo de la pantalla de antes.
- **Los flujos de varios agentes.** El 17-11 Yesid encendió en este chat el modo de
  varios agentes y pasó la guía de flujos, después de decir «van dos horas y media y
  no hemos ni salido del primer paso». El sistema de permisos del chat no dejó lanzar
  el flujo, y Claude siguió solo. G-38 («sin agentes ni flujos») sigue igual en el
  registro: no hubo una frase suya que lo cambie. Si los quiere, hay que permitir la
  herramienta «Workflow» en la configuración del chat.

#### LO QUE SIGUE

- Seguir el recorrido paso a paso: el paso 3 (radicar ante la entidad y marcar).
- Fase 3 de «Radicación y plazos»: reconocer más documentos por su contenido, y la IA
  solo donde la regla no alcance, avisando antes lo que cuesta.

#### CHANGELOG

- `app/services/paquete_radicacion.py` (nuevo): `preparar_factura`, `preparar`,
  `iniciar` / `estado_actual` (segundo plano), `ubicar`, `informe_del_lote`,
  `todo_del_lote`, `regla_de`, `aplicar_regla`, `corregir_nombres`, `hacer_zip`,
  `_tocado_a_mano`.
- `app/data/instructivos_radicacion.json` (nuevo): las reglas de nueve entidades.
- `app/services/armar_paquete.py`: cada archivo anotado dice de dónde salió (`de`);
  `anotar` (lo que cambió «Preparar paquete» y cómo salió la validación); `TURNO` y
  `ocupado`, para que el paso 2 y «Preparar paquete» no escriban a la vez.
- `app/services/asistente_radicacion.py`: `detalle` acepta `nombres_validos` y
  `es_una_copia`; cada documento dice `en_carpeta_de` y `nombre_de_otra`;
  `entidad_y_nit`; «ver la nota» en un obligatorio ya no es «completo».
- `app/api/routers/informe_radicacion_y.py`: `POST /radicacion-y/asistente/paquete`,
  `GET …/paquete/estado`, `…/paquete/de/{numero}`, `…/paquete/zip`,
  `…/paquete/validacion`, `…/paquete/informe` y `…/paquete/todo`.
- `static/v2/v2-asistente-radicacion.js` y `static/v2/v2.css`: el bloque «Paquete de
  radicación» en la ventana de la factura, las casillas y el resultado de varias.
- `static/v2/v2-inicio.js`: `cargarResumenYMesas` no pinta si ya se salió del Inicio.
- Pruebas: `tests/test_services/test_paquete_radicacion.py`,
  `tests/test_api/test_paquete_radicacion_api.py`,
  `tests/test_frontend/test_preparar_paquete_en_la_pantalla.py` (con
  `navegador/motor_de_los_paquetes.py`); en
  `tests/test_frontend/test_radicar_facturas_pantalla.py`, la espera al botón prendido.
