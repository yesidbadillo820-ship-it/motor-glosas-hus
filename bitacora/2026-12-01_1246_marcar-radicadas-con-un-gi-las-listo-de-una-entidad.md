### «La 3»: marcar radicadas, con un GI, las LISTO de una entidad (01-12)

**01-12-2026.** Yesid pegó la propuesta de procesar la cartera por EPS. Se le mostró lo
que el motor ya hacía y lo que faltaba. La tercera pieza era: «"Marcar radicada" se hace
glosa por glosa; solo el correo junta varias facturas en un envío por GI (PN-87). Falta
hacer lo mismo con todo lo LISTO de una entidad, en un solo paso». Él contestó: «dale,
hágalo primero y después la 3». Primero salió el MASIVO para el Ing.; esta es la 3.

**Lo que se encontró antes de escribir.**
- En «Radicar respuestas por entidad», las entidades que se contestan por correo ya lo
  hacían en un paso: el correo de PN-87 lleva todas las LISTO, cada factura queda
  radicada con el GI y se arma la carpeta del GI una vez.
- Las que se radican a mano no tenían nada parecido: el portal sin robot, el físico o el
  correo que manda el gestor mismo. Después de subirlas había que hacer «Marcar
  radicada» factura por factura, cada una con su GI y su carpeta.

**Lo que se hizo.**
- **«Ya las radiqué: marcarlas con un GI»**, en el detalle de cada entidad de «Radicar
  respuestas por entidad». Es para quien trabaja las glosas, no para consulta. La
  ventana trae:
  - las facturas LISTO, cada una con su casilla. Se marcan solo las que el gestor
    escoge, hasta 30 por vez, las mismas que lleva un correo;
  - el GI (sale escrito el que ya usó hoy con esa entidad), la fecha y una observación;
  - la evidencia: el pantallazo del portal o del correo, o el recibido;
  - la casilla «Confirmo que ya radiqué ante <entidad> las facturas escogidas».
- **Lo que hace el motor:**
  - marca cada factura radicada con el GI, igual que «Marcar radicada»;
  - arma la carpeta del GI una sola vez, como el correo de PN-87. En SOPORTES va el
    PDF radicable de cada factura con su número, y la evidencia con la primera. El
    `<GI>.pdf` lleva la carátula y el pie;
  - baja la carpeta en un ZIP;
  - deja en la observación de cada radicación que se marcó en este paso, con cuántas
    facturas y el GI.
- **Todo o nada.** Si una factura está NO LISTO, ya está radicada, es de otra entidad
  o no tiene respuesta, no se marca ninguna, y la ventana dice cuál y por qué. Son los
  mismos frenos del correo (`lo_que_frena_el_escrito`). El gestor marca solo sus
  facturas (PN-65).
- **Si la carpeta no se arma** (por ejemplo, sin espacio en el disco), las facturas
  quedan radicadas, y el aviso y un LEAME en el ZIP dicen qué faltó: armarla con
  «Carpeta del GI» desde la Bandeja.
- **No envía nada.** Solo anota lo que el gestor ya hizo, con el GI y la evidencia.

**Lo propuso Claude** (no es una decisión de Yesid): el tope de 30 por vez, las
facturas con casilla en vez de todas las LISTO de un golpe, y que el PDF radicable de
cada factura vaya a la carpeta del GI como en el correo.

**La batería local** (`bash scripts/verificar.sh`, Python 3.11.18, sobre la base 11168928)
salió **VERDE**: 35.026 pruebas pasan, 59 saltadas y 0 fallas, más las 297 del juego
dorado. Tardó 18 minutos. Después se le unió `motor-glosas` al día (b624fac6: el masivo,
«Historial», el robot de SIAIS y las fotos de la entrada), y la batería otra vez salió
**VERDE**: 35.158 pasan, 59 saltadas y 0 fallas, más las 347 del juego dorado.

#### PENDIENTE
- **Yesid:** fusionar el PR y correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (PowerShell normal, sin administrador, sin bots corriendo).
- **El piloto (G-31):** la primera vez, con una sola factura ya radicada a mano en un
  portal sin robot. Revisar que quede radicada con su GI y que la carpeta
  `D:\USUARIO CARTERA\Documents\<GI>\` traiga el PDF de la factura y el pantallazo.

#### LO QUE SIGUE
- Lo que quedó del 01-12: el caso real del MASIVO, P-276 y P-273 (el nombre del
  archivo de Salud Total).

#### CHANGELOG
- `app/services/radicar_por_entidad.py` (nuevo): `marcar_radicadas` (los frenos, el
  marcado con `dejar_radicada` y la carpeta del GI) y `NoSeMarca`.
- `app/services/carpeta_del_gi.py`: la revisión de la evidencia pasó a
  `revisar_la_evidencia`, que también usa el paso de la entidad antes de marcar nada.
  «Carpeta del GI» hace lo mismo que antes.
- `app/api/routers/radicacion.py`: `POST /radicacion/entidades/marcar-radicadas`
  (formulario con los archivos), que devuelve la carpeta del GI en un ZIP con
  `X-Radicadas-*`.
- `static/v2/v2-radicacion.js`: el botón, la ventana con las casillas y el aviso.
  `static/v2/v2.css`: `.rd-marcar-lista`.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (4.13): el botón nuevo.
- Pruebas: `tests/test_services/test_radicar_por_entidad.py` (13) y
  `tests/test_frontend/test_marcar_radicadas_de_la_entidad.py` (3).
