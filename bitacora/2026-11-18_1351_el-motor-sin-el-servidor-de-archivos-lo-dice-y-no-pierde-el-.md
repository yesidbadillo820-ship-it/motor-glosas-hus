### El motor sin el servidor de archivos: lo dice y no pierde el índice (18-11)

Yesid, el 18-11-2026 a la 1:24 de la tarde, mandó tres fotos del PC, sin texto:

- **«Soportes»:** «El motor tuvo un error inesperado y no terminó lo que pidió…»
  (al consultar el estado del índice).
- **«Contratos y tarifas»:** «El motor no alcanza la carpeta de contratos del servidor
  de cartera. Windows contestó: El nombre de la cuenta destino es incorrecto».
- **La ficha de una glosa:** «No se pudo consultar el índice de soportes», con el
  error de Windows tal cual (código 1396) y la ruta del servidor entre comillas.

**Qué era.** Las tres eran lo mismo: el PC del motor perdió la entrada al servidor
`\\Prime`, donde están los soportes y los contratos. No vino de los cambios del día.

**Lo de la red no se ha resuelto aquí, y no se sabe la causa.** Eso es entre ese PC y
el servidor: es de sistemas. A Yesid se le pidió abrir la unidad Y: en ese PC y la
salida de cuatro comandos que solo miran. Con eso se sabe si es el servidor, el PC o
solo el motor.

**Lo que sí era del motor, y quedó arreglado:**

1. **«Soportes» y la ficha se caían.** El motor le preguntaba a Windows si la carpeta
   existe. Con ese error Windows no contesta «no»: lanza un error, y el motor no lo
   atajaba. Ahora las dos dicen que el motor no alcanza el servidor, con lo que
   contestó Windows.
2. **La ficha muestra los soportes que el motor ya conocía.** Antes no mostraba
   ninguno, aunque el índice sí los tenía (se guarda en el motor).
3. **Diagnóstico ya no queda en verde** con el servidor caído.
4. **Abrir un soporte** dice que no alcanza el servidor, y no «el archivo ya no está».
5. **El análisis de una glosa seguía saliendo sin leer los soportes, y no lo decía.**
   Solo quedaba un renglón en el registro del motor. Ahora lo dice en «Revisado»:
   cuántos soportes no pudo abrir y por qué.
6. **Un seguro general.** Si otra pantalla lee del servidor y se cae, el aviso dice que
   es el servidor y no «error inesperado».

**Un hallazgo aparte, más serio.** Si el servidor se caía a mitad del recorrido de la
madrugada, el motor **borraba de su índice lo que no pudo leer**, sin avisar, y lo
guardaba así. Al otro día cada escrito habría dicho «no se encontró el expediente».
Se comprobó aquí con un servidor de mentira: de 2 facturas quedaba 1, o ninguna.
Ahora conserva lo que sabía de esas carpetas y la pantalla dice cuántas fueron. Si no
pudo leer ninguna, el índice no se toca y no se da por puesto al día.

**Cómo se comprobó.**

- Con el código de antes y el mismo error de Windows, el estado del índice se cae con
  el mensaje de la foto. Con el de ahora contesta, y conserva las facturas.
- 101 pruebas nuevas, con un servidor de mentira al que se le quita la entrada.
- **Sin el caso real.** El error se simuló en Linux; en el PC es Windows. Falta verlo
  allá, con el servidor todavía caído o la próxima vez que pase.

#### PENDIENTE

- **Lo de la red:** la salida de los comandos de Yesid (`ping`, las dos carpetas de
  `\\Prime` y `net use`), para decirle el paso que sigue sin adivinar.
- **P-225, la decide Yesid:** si el motor debe frenar la IA de pago mientras no
  alcance el servidor. Hoy solo avisa después, en «Revisado».
- **Las demás pantallas que leen del servidor** («Radicación y plazos», «Radicar
  facturas nuevas», las carpetas GI y GR) no se revisaron una por una. Si se caen, el
  seguro general dice que es el servidor. Falta recorrerlas con calma.
- A la IA no se le dice que hubo soportes sin abrir: solo al gestor.

#### LO QUE SIGUE

- En el PC, después de fusionar:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin
  bots corriendo) y abrir «Soportes».
- Con el servidor de vuelta, oprimir «Volver a armar el índice» y revisar que el
  conteo de facturas no haya bajado.

#### CHANGELOG

- `app/core/carpetas_del_servidor.py` (nuevo): `mirar` (pregunta sin lanzar),
  `motivo` (lo que contestó Windows, en una frase), `es_del_servidor` y `aviso_de`.
- `app/services/soportes_autodiscovery_service.py`: `stats()` nunca lanza y trae
  `raiz_motivo` y `carpetas_no_leidas`; `rebuild()` usa `mirar`, conserva lo de las
  carpetas que no se dejaron listar (`_conservar_lo_de`) y, si no hubo recorrido,
  deja el índice y sus cuentas como estaban (`_sin_recorrer`).
- `app/core/errores_para_el_auditor.py`: `respuesta_de_error_no_previsto` y
  `CODIGO_SIN_SERVIDOR` (424). Lo usan `app/main.py` y `app/core/por_detras.py`.
- `app/services/bandeja_glosas.py`: `aviso_sin_servidor` y el campo `sin_servidor`.
- `app/api/routers/soportes.py` (abrir un soporte), `diagnostico.py` (la tarjeta del
  índice) y `analizar.py` (`_aviso_de_lo_que_no_se_alcanzo`).
- `app/services/contratos_share.py`: usa `motivo`; su aviso no cambió.
- `static/index.html` (`sopSinServidorTexto`, `sopCarpetasSinLeerTexto`) y
  `static/v2/v2-bandeja.js` (`avisoSinServidorHtml`).
- Guía (4.20 y capítulo 6) y registro (P-225).
- Pruebas: `tests/test_core/test_carpetas_del_servidor.py` (41),
  `tests/test_api/test_el_motor_sin_el_servidor_de_archivos.py` (45),
  `tests/test_frontend/test_las_pantallas_dicen_que_no_alcanzan_el_servidor.py` (15)
  y `tests/_servidor_caido.py` (el error de Windows, simulado).
