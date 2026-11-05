### Radicar facturas, fase 3: el paso «Radicar» (04-11)

Después de fusionar el #1078 (el paso 2, armar el paquete), Yesid dijo: «dale,
sigue con la fase 3». La fase 3 es el paso 3 del flujo de RF-10: «El radicador
a mano por ahora, que el motor arme la lista». Lo de esta fase lo propuso Claude
y quedó como RF-12 en el registro de decisiones.

**Lo que ve el radicador en «Radicar facturas» → «3. Radicar».** Escoge la
entidad en el paso 1 y abajo le sale:
- **Por dónde se radica ante esa entidad.** Sale de la ficha de entidades de la
  Suite Cartera (RADICAR FACTURAS ENTIDADES):
  - el portal, que se abre en otra pestaña;
  - el correo, el contacto y el teléfono;
  - el estado de la ficha, con las mismas palabras de la Suite: Operativa,
    Por armar (solo correo) o Sin datos.

  Nunca sale el usuario ni la clave.
- **Tres cifras:** cuántas están por radicar (y su valor), cuántas radicó según
  el radicador y cuántas ya confirmó el informe de Y:.
- **La tabla de los paquetes armados en el paso 2,** de cualquier mes:
  - la factura, su fecha y su valor;
  - cuándo se armó y cuántos archivos tiene;
  - si el paquete salió REVISAR, y por qué;
  - en qué va;
  - la radicación: fecha, número de radicado y quién la marcó.

**Cómo se marca.** El radicador sube la factura al portal (a mano) y en la tabla
elige las que ya subió. Con «Marcar como radicadas…» se abre una ventana que pide:
- la fecha de radicación (no deja una fecha de mañana);
- el número de radicado o comprobante del portal;
- una observación.

La ventana dice que eso solo queda en el motor y no envía nada. Al marcar,
muestra cuáles se marcaron y por qué no se marcó alguna.

**Lo que el motor no deja:**
- marcar una factura sin paquete armado de esa entidad;
- marcar con una fecha de antes de la factura o de mañana;
- marcar dos veces la misma factura. Tampoco si dos personas la marcan al
  mismo tiempo: la base de datos solo acepta una marca viva por factura.

**Quitar una marca no la borra.** Pide el porqué y deja quién y cuándo. La
factura deja de salir como radicada por el radicador, y se puede volver a
marcar.

**La marca es la palabra del radicador, no la del hospital.** No reemplaza al
DGH ni a la carpeta de la entidad en Y: (RF-07).
- Al marcarla sale «Radicada según el radicador».
- Cuando el informe de Y: la ve radicada (por la fecha del DGH, la carpeta de
  la entidad o el «OK» del envío), sale «Radicada y confirmada», con el porqué.
- Para eso, desde ahora el informe guarda también las facturas que ya ve
  radicadas.
- Un informe sacado antes de este cambio no las tiene, y la pantalla lo dice.

**Algo que no cuadraba y se arregló (mandamiento 8).** La pantalla R1
(«Radicación ante entidades») dice «nunca usuarios ni claves». Pero por
`/radicacion/entidades` salían las observaciones de la ficha con 6 renglones que
traen un usuario de portal y 9 con el aviso de la clave (las claves no: desde
RF-02 están en el archivo local).
- Ahora el motor quita esos renglones de todo lo que muestra de la ficha, y de
  una dirección web quita lo que pueda ser un usuario o una clave.
- La ficha no se cambió: los usuarios se quedan ahí (RF-02).
- Se revisaron las 146 entidades contando, sin mostrar ningún valor.

**Lo que se vio en el repositorio y no se tocó (mandamiento 5).**
- En el registro de decisiones hay **dos G-42**:
  - la de esta tarde, «Un PR por fase»;
  - la de la otra sesión, «Lo que producen los bots va a
    `D:\USUARIO CARTERA\Documents\<FRENTE> <fecha>\`».

  La otra sesión está editando el registro justo al lado, en su rama
  `claude/bot-multifunctional-improvements-zhj4nw`. Por eso no se renumeró
  aquí: los dos PR habrían chocado. Hay que renumerar una de las dos, y la
  libre es G-46.
- Esa misma rama devuelve los usuarios de portal a la ficha y anula la G-43.
  Manda RF-02, como dice su nota. Con eso, los 13 renglones con un usuario
  escrito dentro del texto de la ficha **no** son un problema del archivo. Para
  la pantalla, ya no salen.
- La nota de esa sesión le deja la **limpieza del menú** al chat que está en
  `static/v2.html`, que es este. Esa nota la llama PN-25, pero en el registro
  quedó como G-45. Va con la fase 4: las dos tratan del camino de la página.

#### PENDIENTE

- **Probar en el PC** después de fusionar (sesión normal):
  1. Actualizar el informe de Y: en «Radicación y plazos», para que guarde
     también las radicadas.
  2. En «Radicar facturas», escoger la entidad de un paquete ya armado en el
     paso 2: revisar que el canal sea el de la ficha y que salgan sus paquetes.
  3. Marcar una factura que de verdad se haya radicado, con su número.
  4. Quitar la marca de prueba si no era real: queda el porqué.
  5. Cuando el informe la vea radicada, debe salir «Radicada y confirmada»
     (mandamiento 12: primera vez con datos reales).
- **Renumerar uno de los dos G-42** (la libre es G-46), cuando la otra sesión
  fusione su rama.
- Siguen abiertas:
  - **P-170:** la factura o la historia en un PDF con solo el número;
  - **COOSALUD:** si pide un ZIP por factura y no una carpeta.

#### LO QUE SIGUE

- **Fase 4, Seguimiento,** en pantalla y sin correos (RF-10):
  - lo marcado que el informe todavía no ve radicado;
  - lo que se devuelve o se glosa después de radicar.
- **El menú (G-45):** arriba, el recorrido de Yesid («Radicar, Glosas y
  Vencimientos»); lo demás baja a «Más herramientas», sin borrar nada.
- **Una entidad sin facturas por radicar no sale en el paso 1,** así que su
  paso 3 no se puede abrir. Hoy no estorba, porque lo que se radica sale de
  las LISTAS. Para el seguimiento sí hará falta escoger la entidad aunque ya
  no tenga pendientes.

#### CHANGELOG

- `app/services/radicar_marcas.py` (nuevo): `paquetes_armados`,
  `marcas_vivas`, `vista`, `marcar` y `quitar_marca`; `MarcaInvalida`.
- `app/models/db.py`: tabla `radicacion_facturas_marcas`
  (`RadicacionFacturaMarcaRecord`), con un índice único parcial: una sola marca
  viva por factura. Se crea sola al arrancar (`create_all`).
- `app/api/routers/radicar_facturas.py`, todas con sus modelos Pydantic y para
  AUDITOR o más:
  - `GET /radicar-facturas/radicar?entidad=`;
  - `POST /radicar-facturas/radicadas`;
  - `POST /radicar-facturas/radicadas/{id}/quitar`.
- `app/services/radicar_facturas.py`: `radicadas_del_informe`; `guardar` lo deja
  en `revisar.json` como `radicadas`.
- `app/services/radicacion_entidades.py`:
  - `canal_de_radicacion` (nuevo);
  - `_sin_credenciales`, `_limpiar_direccion` y `_solo_la_direccion`. Se
    aplican a la dirección, al correo, a las observaciones y a los datos de
    radicación de la ficha.
- Pantallas:
  - `static/v2/v2-radicar-facturas.js`: el paso 3 activo, con el canal, las
    cifras, la tabla con casillas y las ventanas para marcar y quitar la marca;
  - `static/v2/v2.css`: `rf-canal` y `rf-acciones`.
- Pruebas:
  - `tests/test_services/test_radicar_marcas.py` (22) y
    `tests/test_api/test_radicar_marcas_api.py` (3);
  - `tests/test_services/test_radicacion_entidades.py`: las 146 fichas sin
    usuario ni clave en pantalla, y una ficha inventada con usuario y clave en
    todos los campos;
  - `tests/test_frontend/test_radicar_facturas_pantalla.py`: el paso 3 en un
    navegador de verdad, en pantalla ancha y en celular. Se revisaron las fotos.
- `docs/DECISIONES_DEL_AUDITOR.md`: RF-12 (lo propuso Claude) y una nota en
  RF-02.
