### LOTE 04 COOSALUD a mano: DGH no deja seleccionar los servicios (19-10)

Yesid mandó `ERRORES_3.xlsx`, sin texto. Es el archivo de errores de DGH de un
cargue con fecha 09-10, y trae las mismas 24 filas de las mismas 9 facturas del
LOTE 04 que se le había entregado esa mañana (HUS347999, 349203, 350346,
350375, 354673, 354850, 355428, 356176 y 356219). Las 24 dicen lo mismo:
«el servicio existe en la cuenta por cobrar, pero no se encontraron servicios
seleccionables para la factura».

Ya les había pasado el 22-09. Ningún código lo arregla, y el registro dice qué
se hace (DGH-14): se digitan a mano en la pantalla de DGH.

**El defecto del bot, que es lo que importa.** El consolidado no conocía ese
mensaje:
- con `--rechazados ERRORES_3.xlsx` volvía a armar el mismo OBJECIONES de 24
  filas;
- el verificador lo daba VERDE.

Así salió el LOTE 04 de la mañana, con la sugerencia de «intentar el cargue».
Se arregló la causa:
- el consolidado reconoce el mensaje, saca esas facturas del OBJECIONES (el
  CDCONSEC se vuelve a numerar) y las deja en la hoja `A_MANO_EN_DGH` del
  REVISAR, con lo que se digita;
- si todo el lote va a mano, no deja OBJECIONES para subir;
- el verificador da ROJO si una de esas facturas vuelve al archivo.

Se probó con el caso real (LOTE 04 + ERRORES_3): 0 filas para subir y 9
facturas, 24 renglones y $2.508.829 en la hoja, iguales renglón por renglón
al LOTE 04 de la mañana. El LOTE 03 sigue VERDE con el verificador nuevo.

**Lo que se le entregó:**
- el LEEME («LOTE 04 COOSALUD VA A MANO EN DGH»);
- el REVISAR con la hoja `A_MANO_EN_DGH` y las 9 facturas para ir tachando.

**Pista para digitarlas, sacada del export de SEGUIMIENTO del 13-10:** dos
facturas viejas de este mismo grupo entraron el 24-09 (consecutivos 193206 y
193207), y en DGH quedaron con un código distinto al de la glosa:
- la HUS0000347898, glosada como 890282, quedó como 39143A-18;
- la HUS0000355572, glosada como 882298, quedó como 31125H.

En la pantalla conviene buscar cada servicio por la descripción y el valor. Por
qué DGH no deja seleccionarlas por archivo no está comprobado: solo se ve
dentro de DGH.

**Lo que no cuadra:** el 22-09 cayó también la HUS0000350361. No está en el
CRUCE de las 58 ni en el export de SEGUIMIENTO del 13-10. Se le pidió mirarla
en DGH.

#### PENDIENTE

- **Que Yesid digite a mano las 9 facturas del LOTE 04**, con la hoja
  `A_MANO_EN_DGH`, y suba el LOTE 03.
- **Después, para el MASIVO del Ing. Nelson:**
  - el export de SEGUIMIENTO de esas 20 facturas;
  - la hoja GLOSAS_Y_DEVOLUCIONES del día que las traiga (ninguna está en la
    del 13-10).
- **La HUS0000350361:** ver en DGH qué pasó con ella.
- **El LOTE 05:** la HUS356346, que hay que bajar de DGH, y el ZIP de VCO de la
  HUS357770, la HUS364022 y la HUS364044.

#### LO QUE SIGUE

- Cuando llegue el SEGUIMIENTO, mirar con qué código quedó en DGH cada servicio
  digitado a mano y anotarlo. Eso dice si había un camino por archivo.

#### CHANGELOG

- `tools/consolidar_coosalud.py`:
  - `RE_NO_SELECCIONABLE`;
  - `leer_rechazados_dgh(..., a_mano=set)`;
  - `apartar_a_mano()`, que saca las facturas y vuelve a numerar el
    CDCONSEC;
  - la hoja `A_MANO_EN_DGH` del REVISAR;
  - el lote sin cargue no escribe OBJECIONES, y borra el viejo del mismo
    nombre;
  - la lectura de `--rechazados` ahora pasa aunque no se dé la base;
  - el resumen LISTO dice cuántas facturas van a mano.
- `tools/verificar_objeciones_dgh.py`: `verificar(..., a_mano=)` y
  `verificar_varios(..., a_mano=)` dan error con esas facturas, y `--rechazados`
  las lee, aun sin `--base`.
- `tests/test_tools/test_coosalud_no_seleccionables.py`: 9 pruebas nuevas. 8
  fallan con el código anterior; la novena comprueba que lo de antes sigue
  igual.
- Documentación:
  - `docs/DECISIONES_DEL_AUDITOR.md`, DGH-14: el caso y la aplicación
    automática, que lo propuso Claude;
  - `tools/README_consolidar_coosalud.md`;
  - `docs/CONTEXTO_COOSALUD.md`;
  - `docs/ENTREGA_MODULO_COOSALUD.md`.
