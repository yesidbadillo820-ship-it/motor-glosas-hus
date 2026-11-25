### El robot de GENESIS (PROTEGER): todo se radica desde el motor (24-11) (Claude Code)

**Lo que dijo Yesid.** Claude le explicó que la respuesta de la HUS0000574344 se
radicaba a mano en GENESIS (NG-454-68001, «Gestionar»), porque el motor no tiene
ese robot. Su respuesta: «pues por eso le estoy diciendo que el motor debe tener
ese robot porque la idea es que todo absolutamente todo se radique desde hay sin
entrar a otras paginas». Quedó como G-59 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que ya se sabe del portal**, por las fotos que mandó el 24-11:
- `genesis.protegereps.com`;
- Cuentas Médicas → Notificación Glosa → «Ver detalle» → «Gestionar»;
- el formulario «Gestionar Glosa»:
  - valor aceptado IPS;
  - Observaciones;
  - CUV;
  - el .zip y el .json;
  - el botón GUARDAR;
- al guardar sale «¿Desea actualizar su correo de Notificación de Glosa?», con
  `glosasydevoluciones@hus.gov.co`, y se le da Cancelar;
- hay otras dos glosas de PROTEGER pendientes: la NG-456-68001 ($ 1.273.700) y la
  NG-457-68001 ($ 98.600).

Las fotos no traen lo que un robot necesita para no equivocarse: el nombre
interno de cada casilla y de cada botón. Ese dato sale del reconocimiento.

**Lo de hoy.** La NG-454-68001 vence el 26-11. Yesid la radica a mano con el
texto y los archivos que se le dieron en el chat, y la marca radicada en el
motor con el GI-33-5751-2026 (G-58).

**El reconocimiento ya está hecho (v0).** Yesid: «dale con el robot de GENESIS de
una vez». El patrón es el del robot de MUTUAL SER, que ya funciona.
- `tools/ABRIR_CHROME_GENESIS.cmd`, de doble clic, sesión normal:
  - abre un Chrome aparte, con su perfil en
    `D:\USUARIO CARTERA\Documents\GENESIS CHROME` y el puerto 9224;
  - no cierra los demás Chrome (el de Zona Ser sí, por el cortafuegos de MUTUAL
    SER).
- Yesid entra a GENESIS a mano en esa ventana. El robot nunca ve ni escribe la
  clave: no lee el archivo de credenciales.
- `tools/responder_glosas_genesis.py --explorar` se engancha a esa ventana y lo
  guía en tres pasos: la lista de Notificación Glosa, «Ver detalle» y «Gestionar».
  En cada uno guarda:
  - la foto;
  - la página de cada marco, sin lo escrito en las casillas ni la clave;
  - la lista de casillas y botones con su nombre interno y su etiqueta.
- Mientras corre, GUARDAR, ENVIAR, RADICAR y FINALIZAR quedan bloqueados, también
  en los marcos y con Enter, y una franja roja lo dice. Al terminar, el bloqueo se
  quita.
- Deja `GENESIS_RECONOCIMIENTO_<fecha>.zip` en
  `D:\USUARIO CARTERA\Documents\GENESIS_RECONOCIMIENTO`, para subirlo al chat.
- Sin `--explorar` no hace nada: radicar viene en la v1, con el piloto.
- Comprobado con un Chromium de verdad, sobre una página armada a propósito
  (`test_responder_glosas_genesis.py`, 12 pruebas):
  - el bloqueo, en la página, en el marco y con Enter;
  - lo demás sí funciona;
  - el bloqueo se quita al terminar;
  - el volcado, con los nombres y sin lo escrito;
  - el recorrido completo hasta el ZIP;
  - la orden;
  - el lanzador.

  La prueba en contra: sin el bloqueo fallan 2 pruebas, y sin limpiar lo escrito
  falla 1.
- No se probó contra GENESIS: eso es el reconocimiento mismo.

**El reconocimiento en el PC (24-11, 17:13) y la v1, que radica.** Yesid corrió el
reconocimiento y subió `GENESIS_RECONOCIMIENTO_20261124_171338.zip`. Lo que se vio:
- el portal es AngularJS, y cada cosa tiene su nombre fijo;
- la lista: las filas `X in listadoNotificacionesTemp` (NUMERO NG) y el ojo
  `verNotificacionesDetalle(X)`;
- el detalle: las filas `X in listadoNotificacionesDetalle` (NG, NUMERO GLOSA,
  FACTURA en forma corta, `HUS574344`) y «Gestionar» `obtenerDetalleGlosas(X)`;
- el formulario `#modalGestion`, en la tabla `#tabla_detalleglosa`, con una fila por
  servicio (la NG-454 trae una, «999 - INDEFINIDO»):
  - el valor aceptado en `#Valor_Glosar_IPS_0`;
  - las Observaciones en `x.COMENTARIO`, que admite hasta 4.000 letras, y el
    escrito de quemados tiene 2.650;
  - el CUV en `modalGestion.cuv`;
  - el .zip en `#fileSoporte` y el .json en `#fileSoporte_JSON`, cada uno con un visto
    verde cuando el portal lo leyó (`soporteB64`);
  - y «Guardar», `guardarGestion()`.

Con eso, la v1 de `tools/responder_glosas_genesis.py --radicar` radica UNA glosa por
corrida:
- busca la NG y la factura;
- llena el valor (0 por defecto), el escrito y el CUV (o lo lee del
  `ResultadosDoker_….json` con `--cuv-de`);
- sube el .zip (o lo arma con `--adjuntos`) y el .json, y espera los dos vistos
  verdes;
- toma la foto y pregunta en la consola. Solo si se escribe GUARDAR, guarda;
- a la pregunta del correo le dice Cancelar;
- comprueba en la lista que la NG ya no esté pendiente;
- deja las fotos `HUS574344_AAAAMMDD_HHMMSS_<etapa>.png`, con el nombre del
  Dispensario.

Se frena sin guardar en estos casos:
- datos malos: la NG, la factura, el escrito vacío o de más de 4.000 letras, el CUV,
  o los archivos;
- la NG no está en la lista;
- hay dos glosas de la misma factura y no se dijo cuál;
- la glosa trae varios servicios: la v1 no los radica;
- el portal no mostró el visto verde de un archivo.

Si después de guardar la NG sigue pendiente, queda «POR VERIFICAR» y no se reintenta.

Comprobado sobre una copia de GENESIS armada con los nombres del reconocimiento
(`tests/test_tools/genesis_de_prueba.html`), con un Chromium de verdad:
- 34 pruebas, con la pregunta del correo en ventana de la página y en ventana del
  navegador;
- la prueba en contra: sin pedir GUARDAR, contestando «Aceptar» al correo o sin
  esperar el visto verde, falla su prueba.

No se sabe todavía cómo son de verdad la pregunta del correo ni el aviso de que
quedó: se ven en el piloto.

#### PENDIENTE
- El piloto de la v1: una glosa de un solo servicio. La NG-454 si no se radicó a
  mano; si no, la NG-456 o la NG-457.
- Que el robot tome las glosas de la cola del motor («Radicar respuestas»), y la
  ficha de PROTEGER (P-252): después del piloto.
- Las citas del escrito de quemados salen «sin verificar» en el control de citas,
  porque el corpus del motor no trae el Acuerdo 03 de 2018, las Resoluciones 054 y
  283 de 2026 ni el Decreto 887 de 2001. Por eso la confianza de la HUS0000574344
  salió en 57 % y el piloto automático pide intervenir. Se leyeron completas el
  24-11, así que se pueden cargar al corpus con su texto.

#### LO QUE SIGUE
1. Correr el reconocimiento en el PC, después de fusionar (sesión normal, sin
   administrador):
   - doble clic en `C:\motor-glosas\repo\tools\ABRIR_CHROME_GENESIS.cmd`;
   - entrar a GENESIS a mano en esa ventana;
   - `cd C:\motor-glosas\repo`, y después
     `venv\Scripts\python.exe tools\responder_glosas_genesis.py --explorar`;
   - subir el ZIP al chat.
2. Con eso, el robot, que corre desde «Radicar respuestas»:
   - pone el valor aceptado y pega el escrito;
   - sube el .zip y el .json, pone el CUV y guarda;
   - toma el pantallazo, marca la respuesta radicada y arma la carpeta del GI.
3. El piloto con 1 glosa (NG-456 o NG-457), y después las demás.
