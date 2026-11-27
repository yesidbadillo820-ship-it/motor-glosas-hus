### FAMISANAR 23-NOV: los errores del copago al grabar (27-11)

**El pedido.** Yesid subió a DGH el OBJECIONES del 23-NOV que se le entregó el
26-11 (1.681 renglones) y mandó `errores2.xlsx`: «estos fueron los errores».

**Lo que dijo DGH.** Ya no hubo ningún «no tiene asociado el servicio»: los
códigos con su sufijo (897011S1, 5DSA01S1…) pasaron. Al grabar, la hoja
VALIDACIONIMPORTACION trae 10 «El VALOR OBJECION no puede ser mayor al valor
del servicio», todos de copago:
- documento 47, la HUS0000582773: 6 mensajes, copago del 10 %;
- documento 18, la HUS0000587914: 4 mensajes, copago del 11,5 % ($291.400).

**Lo que se encontró:**
- El botón entendía los 6 del documento 47: ajustaba 20 renglones a lo que paga
  FAMISANAR y completaba los $19.690 que no cabían en tres insumos.
- Los 4 del documento 18 no los usaba. Tres son exactos al 88,5 %: el CATETER
  (5.133 de 5.800), el SISTEMA CERRADO (33.099 de 37.400) y la BOMBA DE
  INFUSION (37.878 de 42.800). Pero el de la RESECCION TUMOR BENIGNO VULVA
  ($1.885.600) dice 1.668.718, y el 88,5 % da 1.668.756: $38 menos.
  - DGH redondea el copago de la factura a la centena. Las partes de la EPS
    suman $2.242.238, el saldo es $2.242.200, y los $38 los quita de la línea
    más grande.
  - El bot pedía que el mensaje fuera por lo menos lo mínimo de la EPS. Con
    uno solo que no cuadrara, no usaba ninguno de la factura.
- Con los 4 mensajes, la RESECCION baja $216.882. Los insumos de la factura que
  FAMISANAR no glosó solo reciben $16.195: faltaban $210.577.

**Lo que decidió Yesid.** Se le preguntó si completarlos en el COLGAJO DE PIEL
REGIONAL (867201S1, un procedimiento que FAMISANAR no glosó) o dejarlos por
fuera, y escribió: «acomodar todo para que cuadre con los servicios».

**Lo que se hizo en el motor:**
- La holgura del redondeo: un mensaje de copago puede estar hasta $100 por
  debajo de lo mínimo de la EPS (lo propuso Claude).
- Lo del copago se completa primero en insumos y medicamentos que FAMISANAR no
  glosó y, si no alcanzan, en los demás servicios de la factura que no glosó:
  procedimientos, laboratorios y estancias, el de más cupo primero (Yesid,
  27-11-2026). El renglón nuevo de un procedimiento lleva la glosa del renglón
  topado.
- Con los lotes del 11, 18, 19 y 20-NOV no cambia nada: salen iguales, con y
  sin el archivo de errores.

**Lo que se entregó** (en el chat):
- `OBJECIONES_FAMISANAR_23112026.xlsx`, completo para volver a subir (DGH-01):
  54 facturas, 1.687 renglones, $116.302.523, con fecha del 27/11/2026 (G-01).
  - VERDE en `verificar_objeciones_dgh`.
  - La HUS0000587914 da $1.971.600, lo mismo que glosó FAMISANAR: $210.577 en
    el COLGAJO (AU5802), $12.655 en el EQUIPO PARA IRRIGACION y $3.540 en los
    ELECTRODOS.
- `CRUCE_FAMISANAR_23112026.xlsx`, con 342 renglones en REVISAR.
- Lo que sigue en NO CUADRA no cambió: $2.196.419 de la HUS0000583743 (glosada
  por más que toda la factura) y $454.300 que FAMISANAR repitió con el mismo
  código.

#### PENDIENTE
- El resultado de este cargue en DGH.
- Que Yesid confirme la holgura de $100 del redondeo (la propuso Claude).

#### LO QUE SIGUE
- En el PC de cartera, el arreglo llega solo cuando se fusione el PR. Si se
  necesita ya: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin bots corriendo).

#### CHANGELOG
- `tools/_topes_dgh.py`:
  - `HOLGURA_COPAGO` en `topes_del_documento()`;
  - `completar()` sigue con los demás servicios que la entidad no glosó
    cuando los insumos y medicamentos no alcanzan;
  - `_renglon_completado()`: un procedimiento lleva la glosa del renglón
    topado;
  - `avisos_del_copago()` y la traza dicen «servicio(s)», no «insumo(s) o
    medicamento(s)».
- Pruebas:
  - `test_famisanar_el_lote_del_23_nov.py`: una nueva, la HUS0000587914 de
    punta a punta;
  - `test_topes_dgh.py`: la que decía «nunca un procedimiento» ahora dice
    que va al procedimiento cuando los insumos no alcanzan, y otra para cuando
    no cabe en ninguno.

  Con el bot de antes fallan las dos nuevas. `tests/test_api/test_objeciones_dgh.py`
  busca ahora «se completaron en 1 servicio(s)».
- Registro (`docs/DECISIONES_DEL_AUDITOR.md`): OT-11 y DGH-14.
