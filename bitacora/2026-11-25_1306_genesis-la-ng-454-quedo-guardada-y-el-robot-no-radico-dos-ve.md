### GENESIS: la NG-454 quedó guardada y el robot no radicó dos veces (25-11) (Claude Code)

**El primer caso real del robot de GENESIS** (PROTEGER, NG-454-68001, HUS0000574344,
GI-33-5751-2026, PRI-18) **quedó guardado en el portal el 25-11-2026 a las 12:01 p. m.**

**Lo que pasó, en orden:**
1. **11:06.** El robot llenó el formulario. GENESIS le borró el «$» al escrito, el robot
   lo vio y paró antes de pedir GUARDAR. A las 11:07 se oprimió GUARDAR a mano y salió la
   pregunta del correo. Ese intento no guardó: a las 12:00 la NG seguía pendiente.
2. **12:00.** Se corrió otra vez el robot, con el escrito sin signos («PESOS»). El
   formulario quedó con el texto completo, el CUV y los vistos verdes del .zip y del
   .json. Al guardar, GENESIS preguntó **«Confirmar ¿Guardar gestion realizada?»**
   (Continuar / Cancelar), mostró «Guardando Soporte…» y terminó en **«No existen glosas
   para mostrar»**. Lo muestran las tres fotos de Yesid.
3. **13:05.** Ya fusionado el PR #1283 y desplegado en el PC, se corrió el robot nuevo con
   el escrito original. Puso «PESOS» solo y dijo en una línea: «La NG-454-68001 no está en
   la lista de glosas pendientes de GENESIS». No abrió el formulario. **No hubo doble
   radicación.** El .zip de esa corrida (`…_130550.zip`) no se subió a ningún lado.

**Lo que se aprendió de GENESIS:**
- **No da número de radicado** al guardar. Para «Marcar radicada» se propuso la NG como
  identificador del portal (PRI-15), con una observación.
- **Antes de guardar hace una pregunta que el robot no conocía:** «¿Guardar gestion
  realizada?» (Continuar). El robot solo conocía la del correo («¿Desea actualizar su
  correo…?», a la que contesta Cancelar).
- **Después de guardar sale «No existen glosas para mostrar» (OK).** Es la señal de que
  la NG ya no tiene glosas pendientes.

**1:16 p. m.: «Marcar radicada» guardó el radicado, pero la carpeta del GI falló.**
- El radicado quedó: «Radicación registrada: Nº NG-454-68001», con el
  GI-33-5751-2026 y 3 archivos.
- La carpeta del GI no se armó. La pantalla solo dijo «El motor tuvo un problema al
  responder», porque con cualquier error 5xx tapaba el motivo que el motor sí mandaba.
- **La causa, comprobada en el PC:**
  - el motor arma el PDF del GI en la carpeta temporal de Windows (C:) y lo movía a la
    carpeta del GI (D:) con `Path.replace`, que no mueve entre unidades;
  - la carpeta `GI-33-5751-2026` se creó a la 1:16:37, con `SOPORTES` y los 3
    archivos (`…_131637_1_…`, `_2_`, `_3_`), pero sin su PDF;
  - en el registro del motor (`data\servidor.log`) está el 500 de
    `/glosas/9449/carpeta-gi`, sin Traceback cerca, porque el error de disco se atrapaba
    a propósito.
- No era un permiso. La carpeta deja modificar a «Usuarios autentificados». La tarea
  `MotorGlosas_Arranque` no existe en ese PC: el motor arranca de otra forma. Yesid es
  `esehus\cartera`.
- En las pruebas nunca falló porque todo quedaba en el mismo disco. Se reprodujo en el
  contenedor con la carpeta temporal en otro sistema de archivos («Invalid
  cross-device link»).

**Los arreglos** (PR con la batería VERDE):
- **la causa:** `shutil.move`, que copia cuando los discos son distintos. Los demás
  sitios que usan la carpeta temporal mueven dentro de la misma carpeta de destino;
- **la pantalla** muestra el motivo que da el motor ante un error 5xx, con la hora. El
  502, 503, 504 y 524 del túnel dicen que el motor no contestó a tiempo;
- **volver a subir lo mismo no lo repite:** se compara la huella con lo que ya está en
  SOPORTES. Si el PDF no se arma, lo guardado queda y se dice qué faltó;
- **el error del disco** va en una frase y dice qué hacer;
- **el ejemplo del campo del GI** es `GI-__-____-____`;
- **el robot de GENESIS** contesta «¿Guardar gestion realizada?» (Continuar) y «No
  existen glosas para mostrar» (OK).

#### PENDIENTE
- **Cerrar PRI-18 en el PC.** Cuando Yesid fusione el PR, corre el autodespliegue y usa
  «Carpeta del GI» en la HUS0000574344:
  - el GI: GI-33-5751-2026;
  - los mismos 3 archivos, que el motor reconoce y no repite;
  - sus 3 fotos de GENESIS;
  - el PDF consolidado.

  Después, revisar el `GI-33-5751-2026.pdf` contra G-53.

#### LO QUE SIGUE
- La parte 1 de /prime.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: PRI-18, con lo que pasó a las 12:01 y a la 1:05.
- `app/services/carpeta_del_gi.py`:
  - `shutil.move` en vez de `Path.replace`;
  - la huella para no repetir;
  - `NoSeArmoElPDF` y `explicar_error_de_disco`.
- `app/api/routers/glosas.py`: la ruta `carpeta-gi` dice el error en una frase y
  devuelve `X-Ya-Estaban-GI`.
- `static/v2/v2-base.js`: el motivo del motor en los errores 5xx.
- `static/v2/v2-bandeja.js`: el ejemplo `GI-__-____-____` y el aviso de lo que ya
  estaba.
- `tools/responder_glosas_genesis.py`: `contestar_ventanas` y `VENTANAS_AL_GUARDAR`.
- La copia de GENESIS de las pruebas hace lo mismo que el portal.
- Pruebas:
  - carpeta del GI: 12 nuevas y 1 ajustada, y pasan las 42;
  - robot: 2 nuevas, y pasan las 63;
  - pasan las 871 que leen las dos páginas.
