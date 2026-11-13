### Qué se ha subido al SIA del ADRES (29-10, anotado el 13-11)

Se anota el 13-11 porque el 29-10 quedó sin anotar.

**Qué pidió Yesid (29-10):** «dame los código para mirar que se ha subido al
SIA de ADRES».

**Lo que se le dio:** los pasos para correr el bot de solo consulta que ya
existe (AD-20, `tools/estado_reclamaciones_adres.py`). Recorre «Consulte el
estado de su reclamación» y deja un Excel. No radica ni cambia nada en el
portal. Todo en sesión normal:
1. Abrir el Chrome de los robots, `tools\ABRIR_CHROME_ADRES.cmd`. Ahí Yesid
   entra al SIA (la clave y el captcha los pone él) y abre la consulta.
2. **Piloto de 2 páginas**, porque nunca se había corrido contra el SIA real:
   `--max-paginas 2 --salida "D:\USUARIO CARTERA\Documents\ESTADO_RECLAMACIONES_ADRES"`.
3. Si el piloto sale bien, la consulta completa, que sigue desde donde quedó.
- El Excel trae tres hojas: RECLAMACIONES, ULTIMO_ESTADO (una fila por
  factura) y RESUMEN (con «¿Completo?»).
- Plan B sin instalar nada: `tools\estado_reclamaciones_adres.js`, que se pega
  en la consola del Chrome (F12) y descarga un CSV.

#### PENDIENTE

- No se sabe si Yesid corrió el piloto. **Falta el primer caso real** del bot
  contra el SIA.

#### LO QUE SIGUE

- Cuando corra el piloto: revisar con él el Excel y, si algo sale mal,
  ajustar el bot con el pantallazo de la consulta.
