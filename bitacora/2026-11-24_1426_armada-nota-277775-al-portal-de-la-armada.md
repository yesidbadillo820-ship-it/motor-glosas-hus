### ARMADA: la nota 277775 al portal de la Armada (24-11)

**El pedido (24-11-2026).** Yesid mandó el PDF de la nota crédito 277775 y
escribió:

> «necesito subir una nota a la pagina de la armada
> https://armada.tool.com.co/gamexamplelogin.aspx»

El usuario y la clave los mandó SINAC por WhatsApp. No se escriben en ningún
archivo del repositorio.

**La nota.** Es el reporte CRRPNota del DGH, confirmada y crédito:

- Nota Electrónica 338135; en el share es la NCDGH338135;
- tercero 901541021, HOSPITAL NAVAL NIVEL III DE CARTAGENA;
- acta de conciliación 920 del 19-11-2026: «LA ESE HUS ACEPTA GLOSA TOTAL POR
  VALOR DE $215.700, POR CONCEPTO DE MVC EN EL SERVICIO»;
- factura HUS0000551353, por $215.700.

**El portal de la Armada es el mismo programa del SIMED del Dispensario.** Se
comprobó desde aquí sin entrar, sin usar la clave:

- la página de entrada de los dos portales (`gamexamplelogin.aspx`, la entrada
  normal de GeneXus) es igual campo por campo. Las dos se compilaron el
  14-10-2026; solo cambia la hora de compilación;
- las pantallas que usa el robot, «Facturas Conciliadas» y «Respuesta Glosa»,
  existen con el mismo nombre en los dos portales: las dos piden entrar. Una
  página que no existe responde distinto.

Desde la nube no se entra al portal con la clave. La nota la sube el robot en el
PC de cartera, con su piloto, como las del Dispensario (AR-01, DS-23, G-31).

**Lo que se cambió:**

- **`cargar_soportes_simed.py --portal armada`** lleva el robot al portal de la
  Armada.
  - El usuario y la clave salen de `ARMADA_USER` y `ARMADA_PASSWORD`. Si no
    están, el robot los pregunta al arrancar: la clave no se ve al escribirla y
    no se guarda.
  - Sin `--portal`, todo sigue igual: el SIMED del Dispensario, con su clave
    solo en sus variables (DS-17).
- **`notas_acta_dispensario.py --tercero 901541021`**, con `--desde-los-pdf`,
  deja entrar las notas del Hospital Naval. Antes las dejaba por fuera con un
  «OJO», porque no eran del Dispensario (DS-01). Lo demás es igual: el XML y el
  CUV del share, el CUV validado y el valor comparado con el del PDF.

**Cómo se probó:**

- **Con el PDF real de la nota.** El bot la lee entera: la 338135, el
  consecutivo 277775, el tercero, la factura, el valor y el acta 920.
  - Con un share de prueba, deja la carpeta `NCDGH338135` con sus tres
    archivos.
  - El robot la halla con `--solo 338135`, y el valor del XML es $215.700.
- **15 pruebas nuevas:** 10 del robot y 5 del bot de la carpeta.
- **Cuatro sabotajes, uno por cada cambio quitado, los atajaron las pruebas:**
  - la pantalla que se queda en el SIMED;
  - el SIMED que pregunta la clave;
  - el `--tercero` que no se usa;
  - el `--portal` que no llega al robot.
- **Semáforo completo** (`bash scripts/verificar.sh`): VERDE, con 32.491 pruebas que
  pasaron y 151 saltadas. Ya incluía lo que otras sesiones fusionaron ese día en
  `motor-glosas`.

Entró con el PR #1273, que Yesid fusionó el 24-11 a las 14:45. El CI de GitHub se
cayó otra vez sin máquina; se dejó dicho una vez en el PR.

El PDF de la nota no estaba en el PC, ni en Descargas ni en Documentos: se le
devolvió por el chat la copia que había subido, idéntica (la misma huella
SHA-256).

**El primer piloto en el PC (24-11, 14:49).**

- La carpeta de la nota salió bien: la NCDGH338135 está en el share de
  202611, con el CUV aprobado, de la misma factura y por $215.700. Quedó
  «LISTAS PARA SUBIR: 1 de 1».
- El robot preguntó el usuario y la clave, pero se detuvo al entrar al portal.
  No tocó ninguna factura, así que no subió nada. Salió un error largo de
  Python.
- Yesid entró a mano, con la misma clave, y le salió el menú con «Procesos».
  La clave está bien: el defecto era del robot.

El robot entraba así desde que se hizo para el SIMED:

- esperaba 3 segundos después del Enter. La Armada es más lenta: su página de
  entrada tardó unos 6 segundos en cargar;
- después buscaba un `<button>` «Ingresar». En los dos portales ese botón es
  un `<input type="button" id="BTNENTER">`, así que nunca lo encontraba;
- al final enviaba el formulario por JS, sin el evento de GeneXus, y así no
  se entra.

En el SIMED no se notaba, porque el Enter entraba rápido.

**El arreglo de la entrada**, que vale para los dos portales:

- después del Enter, espera hasta 20 segundos;
- si sigue en la entrada, oprime «Ingresar» (`BTNENTER`);
- la señal de que entró es `index.aspx` o el menú «Procesos»;
- si no entra, no sube nada y dice por qué. Deja cada nota en `SIN_INTENTAR`
  con lo que mostró el portal, guarda un pantallazo en `debug_screenshots\`
  y termina con código 2, sin el error de Python.

Se probó con una página de entrada de prueba, con un reloj simulado:

- la que entra 6 segundos después del Enter, el caso real;
- la que solo entra con «Ingresar»;
- la que muestra un error;
- la que entra sin el menú.

Son 7 pruebas nuevas; el robot ya tiene 17. Cuatro sabotajes, uno por cada
cosa quitada, los atajaron:

- la espera de 3 segundos;
- el botón de antes;
- el aviso sin el mensaje del portal;
- el robot que no ataja la entrada fallida.

El del botón no lo atajaba la primera prueba, porque la página de prueba aceptaba
cualquier botón. Ahora solo entra con el `BTNENTER`, el botón que traen las dos
páginas reales.

El semáforo completo dio VERDE, con 32.498 pruebas que pasaron y 151 saltadas.

#### PENDIENTE

- **Repetir el piloto de la 277775** cuando se fusione el arreglo de la entrada
  y corra el autodespliegue. La carpeta de la nota ya está armada: solo se
  corre el robot.
- **Que la HUS0000551353 esté en «Facturas Conciliadas» del portal de la
  Armada.** La carga el Hospital Naval con el acta 920. Si no está, el robot
  dice YA_PROCESADA y no toca nada.
- La clave del SIMED sigue sin cambiarse (DS-17).

#### LO QUE SIGUE

- Con el reporte del piloto:
  - si salió OK, las demás notas del acta 920, si las hay, con `--lista`;
  - si el portal de la Armada tiene alguna pantalla distinta, ajustar el robot
    con el pantallazo y la lista de campos que deja en `debug_screenshots\`.

#### CHANGELOG

- `tools/cargar_soportes_simed.py`:
  - `PORTALES` (simed, armada) y `usar_portal()`, que apunta la entrada y las dos
    pantallas;
  - `cargar_credenciales(portal, preguntar)`: variables por portal. La Armada
    pregunta al arrancar si faltan; el SIMED no (DS-17);
  - la opción `--portal`, que por defecto es `simed`.
- `tools/notas_acta_dispensario.py`:
  - `NIT_HONAC` y `_DE_QUIEN`;
  - `--tercero`;
  - `_facturas_de_las_notas(..., tercero_esperado)` y
    `leer_notas_de_los_pdf(..., tercero)`.
- `tests/test_tools/test_simed_portal_armada.py`: nuevo, con 10 pruebas.
- `tests/test_tools/test_notas_acta_desde_los_pdf.py`: 5 pruebas nuevas. La
  hoja de prueba acepta el nombre del tercero.
- `tools/README_cargar_soportes_simed.md`: la sección «El portal de la Armada».
- `docs/CONTEXTO_DISPENSARIO_NOTAS.md`: una línea en «Plataforma».
- `docs/DECISIONES_DEL_AUDITOR.md`: la sección 5.16, con AR-01.

La entrada al portal, después del primer piloto:

- `tools/cargar_soportes_simed.py`:
  - `login()`: Enter, espera de `ESPERA_ENTRADA_MS` (20 s), clic en
    `SEL_INGRESAR` (`#BTNENTER`) y otra espera. Se quitó el envío por JS;
  - `LoginFallido` y `_por_que_no_entro()`: el mensaje del portal
    (`_SEL_MENSAJES_GX`) y el pantallazo `*_no_entro.png`;
  - `PORTAL_NOMBRE`, para el aviso;
  - `main()`: sin entrar, cada nota queda en `SIN_INTENTAR` con el porqué, y
    el robot devuelve 2.
- `tests/test_tools/test_simed_portal_armada.py`: 7 pruebas más, con 17 en
  total.
- `tools/README_cargar_soportes_simed.md`: «3.0 Login», al día.
