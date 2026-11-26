### El motor envía la respuesta desde el buzón del hospital (26-11) (Claude Code)

Yesid, 26-11-2026: «si yo le dijera al motor de glosas que se conecte a una cuenta de
gmail en este caso la del hus glosasydevoluciones@hus.gov.co y que desde hay prepare el
correo lo envie y saque ella misma la evidencia de que se envio se podria hacer». Y,
después de ver lo del buzón: «pero por ahora solo nos vamos a enfocar en que envie la
respuesta de la glosa». Queda como PN-85 en el registro. La guía para el PC está en
`docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`.

**Lo que quedó hecho (rama `claude/fix-import-audit-issues-xRJw7`, PR #1289):**

- **En «Marcar radicada» de FAMISANAR**, si el motor tiene la clave del buzón, el paso
  2 trae dos botones:
  - **«Enviar una prueba al buzón»**: el mismo correo, con «[PRUEBA]» en el asunto, va
    solo a glosasydevoluciones@. La glosa no se toca y se descarga la constancia.
  - **«Enviar a FAMISANAR»**: aparece solo con la orden de Yesid
    (`GLOSAS_CORREO_MODO=real` en el `.env`). Pregunta antes de enviar.
- **Con el envío de verdad, el motor:**
  - envía el correo con el PDF;
  - guarda el correo tal cual salió (`.eml`) y una constancia en PDF con la fecha, los
    destinatarios, el identificador del mensaje, lo que contestó Gmail y la huella del
    PDF;
  - deja la glosa radicada con el GI y arma la carpeta del GI con esas tres cosas.
- **No sale a la entidad:** lo NO LISTO, un borrador del piloto sin liberar, ni lo que
  ya se envió o ya está radicado (a menos que se confirme el reenvío).
- **Todo o nada:** si Gmail no acepta una de las cuatro direcciones, no le llega a
  ninguna. Y la clave nunca viaja sin cifrar.
- **Si el correo ya salió y algo de lo que sigue falla** (la radicación o la carpeta),
  la pantalla lo dice y entrega la constancia igual.
- Copiar y pegar (PN-84) sigue igual para cuando el motor no tenga la clave.

**Lo que pasó en el PC hoy:**
- el buzón es de Google: lo confirmó Yesid con el DNS público y con el buzón abierto;
- la contraseña de aplicación no se pudo crear: la verificación en dos pasos del buzón
  está apagada. Al activarla, quien entre al buzón desde un equipo nuevo tendrá que poner
  el código del celular registrado. Lo deciden Yesid y sistemas;
- en el `.env` quedó guardado algo de 15 caracteres, que no es una contraseña de
  aplicación (tiene 16 letras). Se reemplaza cuando exista la buena.

**Cómo se probó sin Gmail:** un servidor de correo falso que habla como Gmail
(STARTTLS, clave, certificado propio). Se probó en el motor, con 41 pruebas, y en el
navegador, con 5. Lo que recibe el servidor falso es, byte por byte, el `.eml` que queda
en la carpeta. El molde del correo se comparó corriendo el JavaScript de la pantalla
contra el de Python.

#### PENDIENTE
- La contraseña de aplicación: activar la verificación en dos pasos del buzón (Yesid y
  sistemas deciden el celular), crearla y ponerla en `GLOSAS_CORREO_CLAVE`.
- El piloto con «Enviar una prueba al buzón» y una glosa de verdad.
- La orden de Yesid para `GLOSAS_CORREO_MODO=real`. Y que confirme el clic (P-258).

#### LO QUE SIGUE
- Con la clave puesta y el PR fusionado: el piloto, en el PC, con la HUS0000577566 u otra
  de FAMISANAR.

#### CHANGELOG
- `app/services/envio_de_la_respuesta.py` (nuevo): arma el correo, lo entrega a Gmail,
  hace la constancia y deja la glosa radicada con su carpeta del GI.
- `app/services/pdf_radicable.py` (nuevo): el PDF radicable, que antes vivía en el router
  de glosas como `_pdf_radicable`.
- `app/services/radicacion_eps.py`: `dejar_radicada`, que antes estaba dentro de la ruta
  `marcar-radicada`. La usan la ruta y el envío.
- `app/api/routers/glosas.py`: `POST /glosas/{id}/enviar-correo`.
- `app/core/config.py`: `GLOSAS_CORREO_USUARIO`, `GLOSAS_CORREO_CLAVE`, `GLOSAS_CORREO_MODO`,
  `GLOSAS_CORREO_SERVIDOR` y `GLOSAS_CORREO_PUERTO`.
- `app/services/bandeja_glosas.py` y `app/api/routers/bandeja_glosas.py`: la ficha dice
  si el motor envía, desde qué buzón y en qué modo (`motor`), nunca la clave.
- `static/v2/v2-bandeja.js` (`envioDelMotor`, `prenderElEnvioDelMotor`,
  `enviarDesdeElMotor`) y `static/v2/v2.css`.
- `app/data/correo_de_respuesta_de_glosas.json`: la descripción.
- Pruebas: `tests/correo_falso.py`, `tests/test_services/test_el_motor_envia_la_respuesta.py`,
  `tests/test_frontend/test_el_motor_envia_el_correo.py`, y la glosa de FAMISANAR
  respondida en `tests/test_frontend/navegador/motor_de_la_bandeja.py`
  (`BANDEJA_CON_CORREO`).
- Docs: `docs/ENVIO_DEL_CORREO_DESDE_EL_BUZON.md`; PN-85 y P-258 en el registro.
