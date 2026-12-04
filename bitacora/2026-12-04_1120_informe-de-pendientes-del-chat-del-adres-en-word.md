### Informe de pendientes del chat del ADRES, en Word (04-12)

**Lo que pidió Yesid el 04-12-2026:** «generame un word con esta informacion de
lo que hace falta y pendiente de los pedidos que te e echo pero a la hora aun no
se realizan».

**Lo que se hizo.** Se le entregó `INFORME_PENDIENTES_PEDIDOS_ADRES_04122026.docx`,
con el membrete de SINAC (habilidad `oficios-sinac`): 7 páginas, en Bookman Old
Style. Antes de armarlo se miró qué habían hecho los otros chats desde el 20-11,
para no poner como pendiente algo ya hecho.
- **De dónde salió:**
  - las notas de `bitacora/` hasta el 04-12, y las ramas `opencode/` sin fusionar;
  - `BITACORA.md`: las entradas del 22 y el 24-09 y la del 05-10;
  - el registro de decisiones;
  - el código de `tools/respuesta_tramites_dgh_adres.py`.
- **Qué trae:** un resumen y una tabla por pedido, con lo que falta, quién lo
  hace y qué se necesita para cerrarlo. Al final, lo que Claude puede hacer ya
  y las 7 decisiones de Yesid, numeradas para contestarlas por número.
- **Lo marcado «(23-11)».** Ese día, en otro chat, Yesid sacó de la lista de la
  semana «lo de plata o plazo en el PC (ADRES 31112 y 31126…)», porque no hacía
  falta por ahora o ya lo había hecho. Esos puntos van con la marca, para que él
  los dé por cerrados.

**Los 7 pedidos del chat (desde el 24-09) y lo que les falta:**

| N.° | Pedido | Lo que falta |
|---|---|---|
| 1 | ADRES 31112, las 9 facturas de OBJECIONES que quedaron por fuera en DGH (24-09) | No hay constancia de que se subiera `OBJECIONES_ADRES_18092026_COMPLETO_9_FACTURAS.xlsx`. Siguen abiertas P-15, P-33 y P-34. |
| 2 | ADRES 31068, trámite de las 175 glosas faltantes (05-10) | Enseñarle al bot lo que se hizo a mano. No hay constancia del cargue. Sigue abierta P-38. |
| 3 | SIA ADRES, estado de las reclamaciones (08-10) | El primer caso real del bot contra el SIA. |
| 4 | ADRES 31112, detallados (12 y 13-11) | La bomba de la HUS466438 y el drenaje de la HUS465872. Falta confirmar AD-23 para los paquetes que vengan. |
| 5 | ADRES 31112, expedientes (17-11) | La corrida completa, la HUS461890 y las decisiones: las cuatro sin nota, el FACOSTE y la nota al final del folio. |
| 6 | ADRES 31112, trámite en DGH (18-11) | Subir el piloto y las otras 17, la HUS461861 y las 19 con aceptado. Falta decidir la propuesta de AD-06. |
| 7 | ADRES 31126 (20-11) | La hoja de gastos de la HUS474116, el folio 18 de la HUS474037 y el LEEME y el CUADRE desactualizados. Si lo pide, el trámite en DGH. |

**Lo que se comprobó en el código el 04-12.** Del pedido del 05-10 al bot del
trámite (`respuesta_tramites_dgh_adres.py`), todavía falta todo esto:
- leer la hoja cuando se llama «SEGUIMIENTO RECEPCION»;
- respetar la fecha que ya trae el archivo;
- la opción de una nota al final;
- casar una cirugía con las respuestas de sus partes.

Lo del 18-11 ya hace que la observación sea la respuesta del motor tal cual.

**De paso.** Al leer los archivos más nuevos, el comando
`git checkout origin/motor-glosas -- …` dejó dos archivos de la rama a medio
actualizar. Se devolvieron a como estaban y la rama se puso al día con un
`merge` normal, antes de escribir nada.

#### PENDIENTE

- **Las respuestas de Yesid** a las 7 decisiones del informe, y que confirme lo
  marcado «sin constancia» y «(23-11)». Lo que decida va al registro.
- **Lo que Claude podía hacer sin esperar a nadie:**
  - el arreglo del bot del trámite (punto 2);
  - corregir el LEEME y la hoja REVISAR del CUADRE del 31126 (punto 7).

  Se le preguntó si se hacían y contestó «no» (04-12). Quedan sin hacer hasta
  que él los pida.

#### LO QUE SIGUE

1. Con las respuestas de Yesid, cerrar en el registro lo que decida.
2. Lo que pida de la lista, empezando por lo que no depende de nadie.

#### CHANGELOG

- Sin cambios de código. El informe se entregó en el chat y no se guarda en el
  repositorio.
