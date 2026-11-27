### FOMAG HUS0000580849: Yesid la radicó con la grabadora, y el robot aprendió el orden de Horus (27-11) (Claude Code)

**El segundo piloto (trabajo #51, de 14:56 a 14:59).** Ya con el robot que copia lo que dice
Horus, quedó escrito por qué se caía:
- al subir el PDF, Horus contestó **«Aun no existe una respuesta!»** y volvió a pintar el
  renglón: se perdió el código, la plata y el escrito que el robot había puesto;
- por eso el ✓ dijo **«Debe diligenciar los datos obligatorios!»** y no guardó nada;
- el robot subía el PDF antes del ✓, como en RATIFICADAS, donde la respuesta ya existe.

**Yesid la radicó él, con la grabadora abierta.** Primero propuso «primero subir el pdf darle
okay y luego la respuesta», y después: «dame el piloto y que mire como lo hago yo paso a paso
para que se le quede grabado como seria». Claude le dio el comando de la grabadora de Playwright
(`py -m playwright codegen`) sobre el perfil del robot. Sus pantallazos dicen el orden que sirve:
1. llenar el renglón y oprimir el ✓: **«Respuesta a glosa guardada con éxito!»**. El renglón
   queda bloqueado y el ✓ pasa a ser un botón **«Reiniciar glosa»**;
2. subir el PDF: **«Adjunto cargado con éxito!»**;
3. GUARDAR RESPUESTA: **«Respuesta guardada con éxito.»**. Horus vuelve a la lista, y la
   HUS580849 salió de PENDIENTES, que bajó de 117 a 116.

En la grabación se ve que la primera vez que subió el PDF le tocó volver a escribir el escrito:
lo mismo que le pasó al robot.

**Lo que no cuadró: la grabación trajo la clave de Horus.** El renglón de la contraseña llegó
al chat. Claude no la repitió ni la guardó en ninguna parte, y le recomendó cambiarla, guardar
la nueva en el PC (`setx FOMAG_PASSWORD`) y borrar el archivo de la grabación.

**Lo que se arregló:**
- **El robot va en el orden de Yesid:** el renglón, el ✓, el PDF y GUARDAR RESPUESTA. Si Horus
  no recibe el PDF después del ✓, para antes de GUARDAR RESPUESTA: la respuesta no sale sin
  su PDF.
- **Nunca oprime «Reiniciar glosa».** Solo oprime el ✓ si es el chulito. Si encuentra un
  renglón ya guardado, para sin tocarlo, porque ese botón borraría la respuesta.
- **Deja de esperar cuando Horus dice que no** («Aun no existe…», «Debe diligenciar…»), en vez
  de esperar los 15 o 30 segundos completos.
- **«Sí quedó» dice quién lo verificó.** Antes, al confirmar una dudosa, la glosa quedaba con
  «Radicada por el robot», aunque la hubiera radicado una persona. Ahora dice «lo verificó …».
  Si la persona ya la había marcado radicada y armado la carpeta de su GI, no la vuelve a
  marcar ni repite la carpeta.

**El ZIP del GI de la HUS0000580849.** Lo arma el motor, en la ventana de «Marcar radicada»,
por «¿La radicó usted a mano en el portal?»: el GI-33-5766-2026, el número FOMAG-17590465 y los
pantallazos con el PDF. Baja el GI-33-5766-2026.zip, y la carpeta queda en
`D:\USUARIO CARTERA\Documents\GI-33-5766-2026\`.

**Cómo se probó:**
- el Horus de mentira hace ahora lo del de verdad: el PDF antes del ✓ dice «Aun no existe una
  respuesta!» y borra el renglón, los avisos son los de los pantallazos, y el ✓ guardado pasa
  a «Reiniciar glosa», que si se oprime borra la respuesta;
- con el robot de antes, la prueba falla igual que en el PC («Debe diligenciar los datos
  obligatorios!»). Con el arreglo, la radica: el ✓, el PDF y GUARDAR RESPUESTA;
- 65 pruebas del robot y 42 de la ventana;
- la batería completa: **VERDE** sobre `90310a0e`: pasan 33.678 pruebas, 59 se saltan y ninguna falla, en 18 minutos y 45 segundos.

#### PENDIENTE
- En el motor, la HUS0000580849: el ZIP del GI por la ventana (arriba). La dudosa que queda en
  «Radicar respuestas a glosas» se cierra con «Sí quedó» después de fusionar este PR: así queda
  «lo verificó Yesid», sin repetir la carpeta.
- Que Yesid cambie la clave de Horus.
- Los botones «Sí quedó» y «No quedó» en la misma ventana de «Marcar radicada» (G-63), para no
  tener que ir a «Radicar respuestas».
- El próximo piloto del robot, con otra factura de FOMAG en PENDIENTES (quedan 116, P-262).

#### LO QUE SIGUE
- Fusionar el PR y poner el PC al día (sesión normal, sin administrador, sin bots corriendo):
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- Un piloto de 1 factura con «🤖 Radicar en Horus».

#### CHANGELOG
- `tools/radicar_glosas_fomag.py`: el orden ✓ → PDF → GUARDAR RESPUESTA; `_subir_el_pdf`
  devuelve CARGADO, NO_LO_RECIBIO o SIN_AVISO; `_NO_RECIBIO_EL_PDF`, `_NO_GUARDO` y el
  `para_si` de `_esperar_aviso`; `_REINICIAR` y el seguro de `_guardar_el_renglon`.
- `app/services/robot_desde_la_ventana.py`: `al_confirmar_el_portal` con `verificado_por` y
  la auditoría `CARPETA_GI_YA_ESTABA`.
- `tests/test_tools/test_radicar_glosas_fomag.py` (65) y
  `tests/test_services/test_el_robot_desde_la_ventana.py` (42).
- `tools/README_radicar_glosas_fomag.md` y `docs/DECISIONES_DEL_AUDITOR.md` (G-59 y G-63).
