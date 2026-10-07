### «Radicar en portales» ya recibe el Excel de respuestas, con piloto de una factura (07-10)

Yesid vio en «Radicar en portales» el aviso «todo lo RESPONDIDA ya pasó por
el libro» y pidió: **«debería tener una opción donde se suba el Excel como se
hace y desde esas respuestas las suba al sistema»**.

**Lo que había:** la cola de «lotes» de COOSALUD y del SIMED del Dispensario
existe desde julio (con ella se hizo el piloto de COOSALUD del 17-07), y
también su agente en el PC. Pero **ninguna pantalla subía el Excel**: el botón
«Ir a Lotes» del Centro de Automatización llevaba a «Importación masiva», que
es otra cosa, y llamaba a una función que no existía.

**Lo que se hizo:**

- **«📤 Subir Excel de respuestas al portal»**, en «Radicar en portales», con
  una tarjeta para COOSALUD y otra para el SIMED del Dispensario:
  - se escoge el Excel (el mismo que se le pasa al robot) y, en COOSALUD, la
    hoja (BASE) y si van también las glosas de calidad;
  - **la casilla «Piloto» viene marcada:** el robot sube solo la factura más
    chica que tenga glosas por responder. Para subir todo sin piloto hay que
    quitarla y confirmar;
  - la tarjeta muestra el último lote: en cola, subiendo, terminado o con
    error, y **«Ver facturas»** dice cómo quedó cada una en el portal;
  - al terminar el piloto: «Ya revisé en el portal…» y **«▶▶ Subir el resto
    del Excel»**, sin volver a subir el archivo. La factura del piloto va
    incluida: el robot la encuentra ya respondida y sigue de largo.
- **Una sola ventana en el PC.** El agente de bots (`AGENTE_BOTS.cmd`, el que
  ya está abierto en PCSINAC07) también sube estos Excel; no hace falta abrir
  el Agente de Lotes. Uno a la vez: mientras sube un Excel no toma otros
  trabajos, y el letrero de la pantalla dice «▶ Ahora: Subiendo al portal…».
  Usa las opciones que ya estaban guardadas para el Agente de Lotes.
- **Un agente viejo nunca recibe un piloto.** Uno abierto antes de esta
  actualización no sabría que es un piloto y subiría TODAS las facturas. El
  motor no se lo entrega: el piloto espera a que se reabra la ventana.
- La lista vacía del libro ahora lleva directo al Excel.
- El aviso de «lotes a medias» del Centro de Inteligencia lleva a «Radicar en
  portales».

**Cosas que no cuadraban, encontradas al hacerlo:**

1. **El lote del SIMED nunca pudo correr.** El agente le mandaba al robot del
   Dispensario las opciones del de COOSALUD, y el robot paraba en el acto:
   «unrecognized arguments: --hoja» (se comprobó corriéndolo). Además, el
   robot reporta la factura con su número completo (HUS0000452150) y el lote
   la guardaba corta (452150): no casaban. Las dos cosas quedaron arregladas.
   **Ojo:** por esta vía el robot del SIMED carga **solo el texto y la fecha**
   de la respuesta, **sin adjuntar los PDF de trámite**, porque lo único que
   viaja es el Excel. La pantalla lo dice antes de subir. Si la respuesta
   tiene que llevar los PDF, se carga como siempre, con la carpeta de
   soportes. Eso lo decide el auditor en cada caso.
   (El código decía que los soportes del Dispensario se cargaban aparte con
   `cargar_soportes_simed`, pero ese robot es el de las notas crédito; se
   corrigió el comentario.)
2. **Los botones del Centro de Inteligencia no hacían nada.** Llamaban a
   `intelIrA`, una función que nunca se escribió; la prueba solo buscaba el
   nombre en la página. Ya existe.
3. **Cuando el robot de un lote fallaba, la pantalla no decía por qué.**
   Decía «El bot terminó con código 2 (ver bot.log)», y el bot.log quedaba
   vacío: el robot escribe el motivo en su salida de errores. Ahora la
   pantalla trae las últimas líneas del error, por ejemplo «ERROR: falta
   playwright. · py -m pip install playwright». Además, la ventana del
   agente decía «✓ terminado» aunque el robot hubiera fallado, y esperaba
   30 s de más antes de notar que había acabado. Las dos cosas, arregladas.
   Y si la cola de lotes del motor falla, la ventana del agente ahora lo
   dice (una vez cada 5 minutos) en vez de callarlo.
4. La hora de los lotes salía sin zona, como la de los bots: corregida igual
   (`+00:00`).

**Cómo se comprobó:**
- 39 pruebas nuevas, incluida la cadena completa. La pantalla sube el Excel
  con piloto. El agente de bots lo toma, baja el Excel y corre un robot con
  `--solo HUS100`. La pantalla ve la factura en verde y deja «Subir el
  resto». Mientras tanto, el letrero dice en qué está el agente.
- Los comandos se probaron contra los robots de verdad de COOSALUD y SIMED:
  se corre su `main()` real y se detiene justo antes de abrir el navegador.
  Con el agente de antes, la prueba de SIMED falla, como debe.
- **En un navegador de verdad (Chromium), contra el motor corriendo:**
  - la base de datos de una prueba anterior recibió la columna nueva sola, al
    arrancar;
  - se subió el Excel con piloto y se vio el lote en cola;
  - el letrero mostró «▶ Ahora: Piloto: subiendo…»;
  - «Ver facturas» mostró la factura OK;
  - al refrescar, la casilla y el detalle siguieron ahí;
  - «Subir el resto» encoló las 2 facturas;
  - la hora salió en hora de Colombia;
  - el botón del Centro de Automatización llevó a esta pantalla.
- **El agente de verdad, como programa aparte y por HTTP**, con un piloto de
  COOSALUD y otro del Dispensario:
  - tomó cada piloto, bajó el Excel y corrió el robot de verdad;
  - los dos robots aceptaron las opciones;
  - como este equipo de pruebas no tiene playwright, pararon ahí, y la
    pantalla dijo exactamente eso.
- **No se ha corrido contra el portal de verdad**: eso lo hace el primer
  piloto en PCSINAC07.

#### PENDIENTE

- **Cerrar y abrir de nuevo `AGENTE_BOTS.cmd` en PCSINAC07** cuando llegue
  este cambio (sesión normal, sin administrador). Hasta entonces el letrero
  dice «versión anterior» y el agente no sube Excel.
- El robot necesita en ese PC las credenciales del portal (COOSALUD:
  `COOSALUD_USER` / `COOSALUD_PASSWORD`; SIMED: las suyas) y playwright, como
  siempre.
- Lo que el robot del SIMED reporta como «SIN_PENDIENTES» o «NO_PENDIENTE»
  (factura ya contestada o ya cerrada) cuenta como «por revisar», no como
  bien hecho: la lista de estados buenos es la del robot de COOSALUD. Se deja
  así hasta ver un lote real del Dispensario: no se cambia a ciegas.

#### LO QUE SIGUE

- Primer piloto real: subir el Excel de COOSALUD con la casilla de piloto,
  revisar esa factura en el portal y, si quedó bien, «Subir el resto».

#### CHANGELOG

- `app/models/db.py` + `app/main.py`: columna `lotes.solo_factura` (con su
  ALTER, como las demás).
- `app/services/lotes_service.py`:
  - `crear_lote(piloto=)` y `factura_del_piloto()`;
  - `crear_resto()`;
  - `reclamar_tarea(acepta_piloto=)`, que no entrega pilotos a un agente que
    no los entiende.
- `app/api/routers/lotes.py`:
  - `POST /lotes/` con `piloto`;
  - `POST /lotes/{id}/resto`;
  - el agente declara `piloto` al reclamar y recibe `solo`;
  - fechas con zona.
- `app/api/routers/bots.py`:
  - `POST /bots/agentes/latido` con `ocupado` (en memoria, 120 s);
  - `ocupado` en el letrero;
  - `resumen` y `solo_factura` en el lote de la tarjeta;
  - el mensaje de los bots de lotes apunta a «Radicar en portales».
- `app/services/perfiles_lote.py`:
  - la factura de SIMED va como la reporta su robot;
  - COOSALUD trae la hoja «BASE»;
  - la ayuda de SIMED dice que no van los PDF.
- `tools/agente_lotes.py`:
  - `--solo` en el piloto;
  - `_comando_simed()` con las opciones que acepta su robot;
  - `reclamar()` declara `piloto`;
  - `procesar_tarea()`:
    - guarda las últimas líneas de error del robot (`motivo_del_fallo()`);
    - no le da teclado al robot;
    - nota al instante cuándo termina;
    - devuelve si salió bien.
- `tools/agente_bots_hus.py`:
  - atiende la cola de lotes (`_reclamar_lote`, `_atender_lote` con latido);
  - `--sin-lotes`;
  - `VERSION = "2026-10-07.3"`.
- `tools/AGENTE_BOTS.cmd`: pasa las opciones (`%*`).
- `app/services/bots_hus.py`: `VERSION_AGENTE = "2026-10-07.3"`.
- `app/services/centro_inteligencia.py`: los lotes a medias llevan a «radicar».
- `static/index.html`:
  - sección «📤 Subir Excel de respuestas al portal»;
  - `ocupado` en el letrero;
  - el botón de los bots de lotes lleva a radicar;
  - `intelIrA` definida.
- `tools/README_AGENTE_BOTS.md`: cómo sube el agente los Excel.
- `tests/test_api/test_subir_excel_desde_radicar.py`: 39 pruebas.
