### SIA ADRES: comandos para correr el bot del estado (23-11)

**Qué pidió Yesid (23-11):** «dame los codigos para ejecutar lo del SIA», y aclaró «SIA ADRES».

**Lo que se le dio:** los comandos de PowerShell para el bot de solo consulta que ya existe
(AD-20, `tools/estado_reclamaciones_adres.py`). Recorre «Consulte el estado de su reclamación»
y deja un Excel; no radica ni cambia nada en el portal. Todo en sesión normal, sin
administrador:
1. `tools\ABRIR_CHROME_ADRES.cmd`. En ese Chrome, Yesid entra al SIA (la clave y el captcha los
   pone él) y abre la consulta.
2. **Piloto de 2 páginas**, con la salida en `D:\USUARIO CARTERA\Documents\ESTADO_RECLAMACIONES_ADRES`,
   la misma carpeta del 29-10.
3. Con el piloto bueno, la corrida entera, que sigue desde donde quedó el piloto.
- **Plan B** si la consulta sale en blanco en el Chrome de los robots, como pasó el 14-10 con el
  bot viejo: el `.js` se copia al portapapeles con PowerShell y se pega en la consola (F12) del
  Chrome normal, que descarga un CSV.
- No hizo falta `autodeploy_motor_local.cmd YA`: el bot no cambia desde el 13-10.

#### PENDIENTE

- **Falta el primer caso real del bot contra el SIA.** Yesid corre el piloto y sube lo que dice
  la ventana al final y un pantallazo de la hoja RESUMEN del Excel.

#### LO QUE SIGUE

- Con el resultado del piloto: si salió bien, la corrida entera (279 páginas según la nota del
  08-10; en la réplica, unos 2 segundos por página). Si salió mal, se ajusta el bot con un
  pantallazo de la consulta o, mejor, con la página guardada como HTML.
