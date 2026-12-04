### La HUS0000568991 y cómo vamos de radicación desde el motor (04-12)

**04-12-2026.** Yesid preguntó, en medio de otro trabajo: «antes de seguir nosotros
teniamos esta factura HUS0000568991 mira si la radicamos con el bot». Y después: «de
paso digame como estamos de facturas a proximas a vencer y como esta en el motor para
radicarlas desde alla».

Se le contestó con lo que hay en la bitácora y en el código. Desde la nube no se ve el
SIMED, el motor del PC ni la hoja de Cartera, y así se le dijo.

**1. La HUS0000568991 (Dispensario, $ 1.700, TA0801): sí quedó radicada en el SIMED.**

- Fue el 01-12-2026, con el robot de respuestas del SIMED y el Excel.
- El portal contestó «Registro de respuesta a glosa completado» (OK: 1, sin confirmar: 0).
- El pantallazo está en
  `D:\USUARIO CARTERA\Documents\SIMED 01-12-2026\HUS568991_20261201_162947.png`.
- Sale de la nota del 03-12 a las 10:00. No se comprobó en el portal.
- Falta marcarla radicada en la Bandeja. El 03-12 seguía sin marcar.

**2. Las próximas a vencer.** El último libro de Cartera que tiene la bitácora es el del
17-11: 15 facturas que vencían entre el 26-11 y el 01-12.

- Diez tienen su radicación anotada: PROTEGER HUS0000574344, SURA ARL HUS0000574652,
  FOMAG HUS0000580849, FAMISANAR HUS0000577566 y HUS0000576192, PPL HUS0000577048, SALUD
  MIA HUS0000577180, SALUD TOTAL HUS0000566818 y HUS0000568783, y DISPENSARIO
  HUS0000568991.
- Cinco no tienen constancia de radicación en la bitácora. Puede que Yesid las haya
  radicado y no quedó anotado:
  - SEGUROS DEL ESTADO HUS0000570942, $ 12.654.362 (vencía el 01-12);
  - POSITIVA HUS0000573099, $ 66.792.617 (01-12);
  - SANITAS HUS0000570465, $ 21.488.164 (30-11);
  - MUNDIAL HUS0000570786, $ 1.727.390 (30-11);
  - BOLÍVAR HUS0000220099, $ 54.825 (30-11).
- Lo que vence de hoy en adelante no está en la bitácora: está en el motor del PC y en la
  hoja de Cartera.

**3. Cómo radica hoy el motor desde «Marcar radicada»** (según el código y las notas):

| Entidad | Desde la Bandeja | Estado |
|---|---|---|
| Por correo (FAMISANAR, SALUD MIA, SANITAS con su Excel y las demás «por correo») | «Enviar a la entidad», desde el buzón del hospital | En real desde el 26-11 |
| Salud Total | «⬆ Subir a Salud Total» | El piloto del 01-12 quedó; falta la primera subida completa con el botón |
| Dispensario (SIMED) | «🤖 Radicar en SIMED» y «🧪 Ensayo sin guardar» | Fusionado el 03-12; falta el ensayo y el piloto en el PC |
| FOMAG (Horus) | «🤖 Radicar en Horus» | Falta el piloto con otra factura; la HUS0000580849 la radicó Yesid |
| PROTEGER (GENESIS) | Todavía no sale desde la ventana (P-263) | El robot guardó su primer caso el 25-11, corrido aparte |
| COOSALUD y MUTUAL SER | Sus robots trabajan con el Excel de respuestas, no desde la ventana | Sin conectar |
| NUEVA EPS, DGH, POSITIVA, SEGUROS DEL ESTADO, SURA ARL, MUNDIAL, BOLÍVAR y PPL | Se radica en el portal, y en la ventana se deja el número y la evidencia | A mano |

#### PENDIENTE
- **Yesid:**
  - marcar radicada la HUS0000568991 en la Bandeja: «Marcar radicada» → «¿La radicó usted
    a mano en el portal?», con el GI y el pantallazo. Sin oprimir «Radicar en SIMED»: en
    el SIMED ya está contestada;
  - decir si las cinco facturas sin constancia ya se radicaron, y con qué;
  - mandar un pantallazo de la Bandeja (salen primero las abiertas con menos días) o la
    hoja de Cartera de esta semana, para ver las que vencen.
- **No hay un comando que saque del motor las próximas a vencer.** Hoy solo están las
  pantallas (la Bandeja, «Mi día», Vencimientos). Lo propuso Claude: un comando de solo
  lectura que las liste con su estado y con el canal por el que se radican, para no
  depender de pantallazos.

#### LO QUE SIGUE
- Con la lista de las que vencen, revisar una por una si su escrito está LISTO y por qué
  canal sale desde la Bandeja.
