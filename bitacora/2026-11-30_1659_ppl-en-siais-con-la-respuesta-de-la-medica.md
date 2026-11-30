### PPL en SIAIS: la respuesta de la médica en lugar del escrito de la IA (30-11)

**Qué pidió Yesid.** Mandó las fotos del portal SIAIS de Fiduprevisora y la
HUS0000577048 (PPL 2024, glosa del libro #9458, 6 renglones): «vamos a cuadrar
el motor para que radique de PPL pero necesito que se cambie la respuesta del
motor por la respuesta que la medico dio en DGH en el motor esta y se echo 5
minutos por item». Mandó también el trámite de DGH de esa factura (export
`CRRPTRAMITEOBJECION`, trámite N.º 197774 del 20-11, confirmado, tipo Médico).

**Lo que trae el trámite.**
- Los 6 renglones vienen con RE9901 y $0 aceptado.
- El texto de la médica está en `ListadoConceptos.Observaciones`.
- La vitamina B12 y el ácido fólico llevan el mismo texto.
- Los textos terminan en el `_x000d_` de Excel, que no es parte del texto.

**Lo que se hizo.**
- Se armó `escritos_HUS0000577048.json` para `tools/pegar_escritos_en_el_motor.py`,
  la herramienta fusionada hoy en el #1330.
  - Lleva los 5 textos tal cual, sin el `_x000d_`.
  - Cada texto va a su grupo por el código y por un pedazo de la observación de
    la entidad.
  - Se le entregó por el chat, con el ensayo primero y `--aplicar` después.
  - Queda fuera del repositorio porque trae datos del paciente.
- Se anotó en `docs/DECISIONES_DEL_AUDITOR.md`, dentro de OT-13 (PPL), con su
  frase. También quedó ahí lo que se vio del formulario de SIAIS: una
  observación de máximo 2.000 caracteres y un adjunto por renglón.
- Se pasó al registro, dentro de PN-93 (SALUD MIA), la regla del JSON de SAGIS
  del 10-11. Estaba solo en una rama que se quedó vieja: la P-182 y la OT-13 de
  entonces chocaban con los números de hoy.

**Lo que no cuadra en los textos de la médica.** Según MG-26, se avisa y no se
corrige; lo decide Yesid con la médica.
- **Estancia en habitación:** dice «INICIO EL 29/11/2026», pero el esquema
  terminó el 06-10 y el trámite es del 20-11. Debe ser otro mes.
- **Tomografía:** dice «DADO QUE N CUENTA CON ORDEN MÉDICA» y después «VER ORDEN
  EN FOLIO 232». Se puede leer como «NO cuenta».
- **Errores de digitación menores:** «ESTANICA», «NPIPERACILINA», «26B»,
  «DIAGNSOTICA».

**Lo que se vio en el motor.** El radicado de esa glosa quedó como
`VCO-FIDUPREVISORA-2024-R1-18931_x000D_`, y así sale en el encabezado de los 6
dictámenes. Al importar el libro, el motor le quita el `_x000D_` a los textos,
pero no al radicado (`app/services/recepcion_service.py`, `radicado_info`).

**El ensayo y el guardado (30-11, 5:04 p. m.).** Yesid corrió primero el ensayo
y después `--aplicar`. Los 5 grupos pegaron el escrito y quedaron LISTO. El de
la hemoglobina glicosilada pasó de NO LISTO a LISTO, porque la IA había escrito
una ubicación que el motor no halló. Fue el primer caso real de
`pegar_escritos_en_el_motor.py` (lo que pedía la nota del #1330), y salió bien.

**El radicado sin el `_x000D_`.**
- La importación del libro ya le quita la marca al radicado y a la referencia.
- Al arrancar, el motor limpia los que ya quedaron guardados así, entre ellos
  el de la HUS0000577048.
- El PDF radicable toma el radicado de la glosa, así que sale limpio desde el
  próximo arranque.
- El recuadro del dictamen en pantalla (la fila «N° Factura | N° Radicado»)
  conserva lo que se escribió cuando se analizó: eso no se toca.

**SIAIS por dentro (30-11, 5:12 p. m.).**
- «Masiva (Glosas)» no deja entrar: «El usuario en sesión no está autorizado
  para acceder al módulo de gestión de respuesta masiva de glosa».
- «Reporte Glosas IPS» lista todas las glosas de la IPS (8.377 renglones), con
  factura, radicado, documento del paciente, código, observación y valor de la
  glosa, la respuesta, lo aceptado, lo sustentado y el estado («SIN
  RESPUESTA»). Se baja a Excel.
- Yesid escogió cómo trabaja el robot: solo «Individual»; lo que pase de 2.000
  caracteres se deja para revisar; el adjunto es el PDF del motor; el valor
  sustentado es la glosa menos lo aceptado. Quedó en OT-13.

#### PENDIENTE
- Resolver con la médica las dudas de los textos (la fecha y «N CUENTA»).
- Mirar un PDF de la HUS0000577048 después del arranque, para confirmar que el
  radicado sale limpio.
- El robot de SIAIS por «Individual», con piloto de una factura. Antes hace
  falta ver el formulario por dentro (el HTML de la página con «Responder
  glosa» abierto) y el Excel del «Reporte Glosas IPS».
- Completar MG-26: que el motor lea el trámite de DGH y no gaste la IA en las CL
  que ya tienen respuesta de la médica (los 5 minutos por renglón).

#### LO QUE SIGUE
- El HTML de «Responder glosa» y el Excel del «Reporte Glosas IPS».

#### CHANGELOG
- `app/services/recepcion_service.py`: `sin_marcas_de_excel()` quita el
  `_x000D_`/`_x000A_` (en mayúscula o minúscula) del radicado y de la referencia
  al importar. `limpiar_radicados_guardados(db)` limpia `numero_radicado`,
  `radicado_info` y `referencia` de las glosas ya guardadas, y es idempotente.
- `app/arranque/ciclo.py`: la limpieza corre al arrancar, con su aviso en el log.
- `tests/test_services/test_el_radicado_sin_la_marca_de_excel.py` (nuevo): 8
  pruebas (la marca, la importación, la limpieza al arrancar y que el arranque
  la llame).
