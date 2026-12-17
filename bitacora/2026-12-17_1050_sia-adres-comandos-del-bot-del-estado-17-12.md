### SIA ADRES: comandos del bot del estado (17-12)

**Qué pidió Yesid (17-12):** «dame los codigos para correr lo del SIA - adres».

**Lo que se le dio:** los mismos comandos del 23-11 y del 14-12 para el bot de solo consulta
(AD-20, `tools/estado_reclamaciones_adres.py`). Todo se corre con la sesión normal, sin
administrador, desde `C:\motor-glosas\repo`:
1. `tools\ABRIR_CHROME_ADRES.cmd`. En ese Chrome, Yesid entra al SIA (la clave y el captcha
   los pone él), abre «Consulte el estado de su reclamación» y oprime «Buscar», como se vio
   el 14-12.
2. **Piloto de 2 páginas** (`--max-paginas 2`), con la salida en
   `D:\USUARIO CARTERA\Documents\ESTADO_RECLAMACIONES_ADRES`.
3. Con el piloto bueno, la corrida entera, que sigue desde donde quedó el piloto.
- **Plan B:** el `.js` se copia al portapapeles con
  `Get-Content … -Raw -Encoding UTF8 | Set-Clipboard` y se pega en la consola (F12) del
  Chrome con la consulta abierta. Al final baja un CSV.

**Lo que se comprobó ese día, aquí en la nube:**
- el bot es igual al de la rama principal (99a96d92);
- sus opciones siguen siendo las mismas (`--max-paginas`, `--salida`);
- sus 37 pruebas contra la réplica del SIA pasan (113 s).

Contra el SIA real todavía no se ha corrido.

#### PENDIENTE

- **Falta el primer caso real del bot contra el SIA**, pendiente desde el 23-11. Yesid corre el
  piloto y sube lo que dice la ventana al final y un pantallazo de la hoja RESUMEN del Excel.
- El `INFORME_RADICACION_SIA_ADRES.js` del 14-12 sigue sin estar en el repositorio: se entregó
  solo por el chat.

#### LO QUE SIGUE

- Con el resultado del piloto: si salió bien, la corrida entera. Si salió mal, se ajusta el bot
  con un pantallazo de la consulta o, mejor, con la página guardada como HTML.
