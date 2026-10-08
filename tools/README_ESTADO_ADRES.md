# Estado de las reclamaciones en el SIA de la ADRES

El bot recorre todas las páginas de **«Consulte el estado de su reclamación»**
del portal SIA de la ADRES y deja un Excel. **Solo lee:** no radica, no
cambia ni escribe nada en el portal.

## Cómo se usa

En el PC del HUS donde está abierto el agente de bots (`AGENTE_BOTS.cmd`).
Todo se hace con la **sesión normal, sin administrador**.

1. **Doble clic en `tools\ABRIR_CHROME_ADRES.cmd`.**
   - Abre un Chrome aparte en el SIA, listo para que el bot se enganche.
   - Es un perfil distinto del Chrome de todos los días: la primera vez hay
     que escribir el usuario.
   - Si ya hay un Chrome de los robots abierto (el de Mutual Ser, por
     ejemplo), le abre el SIA en una pestaña nueva.
2. **En ese Chrome, inicie sesión en el SIA** (contraseña y captcha). El bot
   nunca ve ni pone la contraseña ni el captcha: el reCAPTCHA del SIA no
   deja entrar a un robot.
3. **Abra «Consulte el estado de su reclamación».** Si se le olvida, el bot
   la abre solo cuando ve el enlace en la portada.
4. **En el motor:** Centro de Automatización → «Estado de las reclamaciones
   (SIA ADRES)» → «Ejecutar…».
   - **La primera vez, piloto:** escriba 2 en «Piloto: cuántas páginas
     leer». Revise el Excel.
   - Después, ejecútelo con la casilla vacía: sigue desde donde quedó el
     piloto.

No cierre ese Chrome mientras el bot trabaja. La tarjeta del bot va diciendo
por qué página va.

## El Excel

Queda en `Documentos\ESTADO_RECLAMACIONES_ADRES\` del PC (o en la carpeta
que se escriba en el formulario), con el nombre
`ESTADO_RECLAMACIONES_ADRES_<fecha>_<hora>.xlsx`. Tiene tres hojas:

| Hoja | Qué tiene |
|---|---|
| **RECLAMACIONES** | Cada renglón de la consulta, con sus columnas tal como las muestra el portal, más la página de donde salió. |
| **ULTIMO_ESTADO** | Un renglón por factura: el de fecha más reciente. Sirve cuando una factura se radicó dos veces (por ejemplo, DEVUELTA y luego radicada otra vez). |
| **RESUMEN** | Páginas leídas, páginas que dice el portal, páginas que faltan, renglones, registros que dice el portal, **¿Completo?** y cuántas reclamaciones hay en cada estado. |

Si la ADRES registra radicaciones nuevas mientras el bot recorre, la lista
se corre y un renglón puede salir en dos páginas seguidas. En el Excel queda
una sola vez; el RESUMEN dice cuántos repetidos se quitaron.

## Si algo se corta

El bot guarda lo leído página por página (`avance_estado_adres.json`, en la
misma carpeta del Excel).

- **Se cayó la sesión a mitad del recorrido.** El bot espera a que usted
  vuelva a entrar y abra la consulta, y sigue donde quedó.
- **Se cerró Chrome, se canceló el bot o se fue la luz.** Vuelva a
  ejecutarlo: sigue donde quedó.
- **El avance guardado es de otro día.** El bot empieza de cero, porque los
  estados cambian. La casilla «Empezar de cero» lo fuerza el mismo día.
- **Al terminar, la tarjeta dice INCOMPLETO** y por qué. El Excel parcial
  queda escrito igual, y su RESUMEN dice qué páginas faltan.

| Lo que dice | Qué quiere decir |
|---|---|
| `LISTO: N páginas, M reclamaciones` | Leyó todo. |
| `PILOTO LISTO: N página(s)` | Paró donde se le pidió. La corrida entera sigue desde ahí. |
| `INCOMPLETO: …` | Faltaron páginas (dice cuáles o por qué). Vuelva a ejecutarlo. |
| `No encontré su Chrome en http://127.0.0.1:9222` | No está abierto el Chrome de `ABRIR_CHROME_ADRES.cmd`. |
| `No vi la consulta del SIA` | Pasaron los minutos de espera sin sesión iniciada o sin la consulta abierta. |
| `falta playwright en este PC` | `py -m pip install playwright` y `py -m playwright install chromium`. |

## Plan B, sin instalar nada

En el Chrome con la consulta abierta (en la página 1):

1. Pulse F12 y vaya a la pestaña «Console».
2. Pegue **todo** el contenido de `tools\estado_reclamaciones_adres.js` y
   pulse Enter.
3. Recorre las páginas solo y al final descarga un CSV.

Si se corta, escriba `__estadoAdres.descargar()` para bajar lo que lleva.

## Lo que todavía no está comprobado

Nadie ha visto todavía la página de la consulta por dentro. El bot no busca
botones con nombre fijo: busca la tabla con más renglones, su paginador y el
botón «siguiente» por su texto o su título.

Se probó contra réplicas del portal con las fallas que un portal real
puede tener:
- un clic que se pierde;
- una página que tarda;
- una respuesta vieja que llega tarde;
- radicaciones nuevas a mitad del recorrido;
- la sesión que se cae;
- un corte y la reanudación;
- un paginador sin marcador de página o con el marcador roto;
- una tabla de Angular.

**La primera corrida contra el SIA real dirá si encaja.** Si el piloto sale
mal, mande un pantallazo de la consulta y del Excel.

## Para quien mantiene esto

- **El bot:** `tools/estado_reclamaciones_adres.py`. Se engancha con
  `radicador_comun.conectar_cdp`.
- **Lo que lee la página:** `tools/estado_reclamaciones_adres.js`, el mismo
  archivo del plan B.
- **La ficha del motor:** `app/services/bots_hus.py`, `adres-estado-sia`.
- **La réplica para pruebas:** `tests/test_tools/replica_sia_adres.py`.
- **Las pruebas:** `tests/test_tools/test_estado_reclamaciones_adres.py`.
  Las que abren Chrome se saltan si el equipo no tiene playwright.
- **Historia:** el 05-10-2026 se entregó por chat un bot igual, que no quedó
  en el repositorio y se perdió. Este lo reemplaza.
