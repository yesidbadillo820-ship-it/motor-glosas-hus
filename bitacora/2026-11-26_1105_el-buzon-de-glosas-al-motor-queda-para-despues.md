### El buzón de glosas al motor queda para después (26-11) (Claude Code)

Yesid preguntó si el motor podía entrar al buzón glosasydevoluciones@hus.gov.co,
buscar las glosas que llegan y llevarlas al motor, «es lo mismo que se hace desde el
chat archivo de objecciones porque lo que hace el gestor es que abre el correo mira lo
que llega descarga lo que envian». Ese mismo día lo dejó para después: «pero por ahora
solo nos vamos a enfocar en que envie la respuesta de la glosa». Queda en P-259 del
registro, con lo que se encontró, para que nadie lo vuelva a buscar desde cero.

**El buzón es de Google.** Lo confirmó Yesid el 26-11: el DNS público da
`ASPMX.L.GOOGLE.COM` y el buzón se abre en `mail.google.com`. El DNS interno del
hospital no muestra esos datos, y por eso la primera consulta desde el PC salió vacía.

**Lo que ya existe en el repositorio (revisado en el código):**
- `tools/organizar_correos_glosas.py` entra al buzón, clasifica cada correo y guarda el
  correo en PDF con sus adjuntos en la carpeta del día. No borra, no mueve y no marca
  como leído. Le pone la etiqueta «Archivado-Glosas», que se ve en el Gmail del buzón:
  ya corrió alguna vez.
- `tools/extraer_detalle_glosas.py` arma con esa carpeta el Excel de recepción (una
  fila por factura).
- «Importar recepción» del motor lee ese Excel. De sus columnas reconoce todas las
  que usa; tres informativas no las lee.

**Lo que salió en el PC (26-11, sin escribir nada):**
- el buzón rechazó la clave guardada en ese PC: «Invalid credentials». Hace falta una
  contraseña de aplicación nueva, y la misma sirve para que el motor envíe;
- ese PC tiene el robot apuntando a una carpeta de prueba,
  `D:\USUARIO CARTERA\Documents\PRUEBAS MAIL`, no al servidor;
- la carpeta del 2026 del servidor no existe en ese PC con la ruta que trae el robot.

#### PENDIENTE
- P-259 completo, cuando Yesid lo retome: la clave nueva, correr el lector contra una
  carpeta de día de verdad (pendiente desde el 04-11) y unir los tres pasos.

#### LO QUE SIGUE
- El envío de la respuesta desde el buzón (P-258), que es lo que pidió Yesid.

#### CHANGELOG
- `docs/DECISIONES_DEL_AUDITOR.md`: P-259 nuevo, y el renglón de la fuente de P-257
  vuelve a su sitio (había quedado debajo de P-258).
