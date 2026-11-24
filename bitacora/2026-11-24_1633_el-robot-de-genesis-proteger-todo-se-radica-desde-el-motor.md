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

#### PENDIENTE
- El robot que radica (v1): se arma con el ZIP del reconocimiento.
- P-252 (la ficha de PROTEGER dice correo): se cambia cuando exista el robot.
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
