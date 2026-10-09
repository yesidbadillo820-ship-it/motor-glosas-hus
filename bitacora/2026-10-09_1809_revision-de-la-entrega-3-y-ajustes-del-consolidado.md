### Revisión en contra de la entrega 3 y lo que se arregló (09-10, noche)

Mientras Yesid tenía la entrega 3 del OBJECIONES de COOSALUD (la corregida
con los errores de DGH), 14 agentes la revisaron en contra: los archivos, el
código y el LEEME. **Ningún hallazgo frena el cargue**: DGH no rechazaría nada
por ellos y no se registra plata mal. Lo que sí salió:

**Lo que el LEEME decía mal o a medias** (se corrigió y se le reenvió; los dos
OBJECIONES no cambiaron):
- El catéter de la HUS362378 ($1.587.222) **no** quedó en «el único renglón
  donde cabe completo». También cabe en el 110A01 (UCI adultos, $1.829.858),
  que nunca se le ha mandado a DGH; el 030226B ganó por tener más cupo, y DGH ya
  lo aceptó en esa cuenta. La decisión es de Yesid. Además, en DGH va a ver el
  catéter como 37915AV, que es justo el que DGH no acepta escrito normal: solo
  sirve que lo vea con un código distinto.
- «Todo lo demás ya lo validó DGH» era exagerado. DGH revisó los **códigos** de
  9.720 de las 9.743 combinaciones. Frente a la entrega 1, el LOTE 01 creció en
  31 renglones y $3.697.166 (la revisión de la mañana), en 14 facturas, y esos
  valores DGH no los ha visto.
- El **LOTE 02 nunca ha pasado por DGH**: el 99,4 % de su valor sale del export
  del 15-09. Trae 7 conceptos que DGH no ha visto en este paquete (CO4601 x486
  en una sola factura, $55.181.070). La HUS554877 tiene cuota moderadora solo en
  el encabezado. Hay dos observaciones de 4.848 caracteres, cuando lo más largo
  que DGH procesó fue 3.164. Queda como decisión de Yesid (P-40 del registro):
  subirlo así, que es lo recomendado, o bajar antes un export nuevo.

**La base limpia tenía un pareo equivocado.** En la HUS556816 se quitó una
jeringa en vez de una toalla FMQ5103 de $6.000 del mismo consecutivo. Se
rehízo con CAT_SERVICIOS en la clave: los 54 pares salen sin ambigüedad.
Corriendo el consolidado con la base bien armada, los OBJECIONES y los REVISAR
salen idénticos a la entrega 3, celda por celda.

**Código** (`tools/consolidar_coosalud.py`, `tools/verificar_objeciones_dgh.py`):
- El **verificador corrido a mano** daba VERDE al archivo que DGH rechazó.
  - Ahora el código con espacio duro no cuenta como válido.
  - Acepta `--rechazados`.
  - Con la entrega 1 y el archivo de errores da ROJO en exactamente los 9
    renglones que DGH rechazó; con la entrega 3 da VERDE.
- **Regla 6 con el cero del sufijo**: `20055559-01` y `20055559-1` son el mismo
  código también para decidir si el cruce fue exacto.
- **Espacio duro renglón por renglón**: si la factura trae el mismo código
  limpio, ese sí se usa.
- **Factura cuyo único servicio no acepta DGH**: el REVISAR ya no dice «no está
  en DGH» (la factura sí está), sino que DGH no acepta sus servicios.
- **Lector de errores de DGH**:
  - avisa si el archivo no trae ningún «no tiene asociado»;
  - avisa los errores de otro tipo que no corrige;
  - con un `.csv` o `.xls` dice qué archivo hace falta, en vez de reventar.
- **El resumen final** dice «NO SE VERIFICÓ» en el lote si falta el verificador.
- **Medicamentos en la base ya arreglada** (SERVICIO = CODIGO_MEDICAMENTO)
  siguen contando para «otra presentación».

**Pruebas que faltaban**: se agregaron 11 al consolidado y 2 al verificador, y
se fijaron las salidas exactas de T1 y T6. Para comprobar que sirven, se
metieron a propósito 5 defectos en el código y cada uno lo atrapa al menos una
prueba:
- no mudar la reserva de copago;
- no contar el copago propio;
- quitar el tope del copago tras reubicar;
- vaciar el filtro de medicamentos;
- volver a la regla 6 sin el cero.

#### PENDIENTE

- Decisiones de Yesid, anotadas en el registro:
  - el catéter: 030226B o 110A01 (P-13);
  - el LOTE 02: subirlo así o con un export nuevo (P-40);
  - las observaciones de 4.848 caracteres (P-14);
  - la glosa que solo cabe recortada en un hermano (P-41).
- Latentes, sin caso real en el paquete:
  - el cruce principal todavía une «misma base» para servicios que no son
    medicamento (`cruzar_codigo`);
  - los cruces directos no ven el copago reservado de otro servicio del mismo
    renglón.

  Se miran cuando aparezca un caso.

#### LO QUE SIGUE

- La respuesta de DGH a la entrega 3, y el LOTE 03 cuando llegue
  `BASE_DGH_12_FACTURAS.xlsx`.

#### CHANGELOG

- `tools/verificar_objeciones_dgh.py`:
  - `IndiceBase.no_aceptados`;
  - `indice_desde_base(path, rechazados)` deja fuera el espacio duro y lo
    rechazado;
  - error «SLNSERPRO que DGH no acepta en esa factura», que va antes de
    «factura no está»;
  - opción `--rechazados`.
- `tools/consolidar_coosalud.py`:
  - `exacto` compara con `_cod_sufijo_norm`;
  - `con_espacio_duro` se decide por renglón;
  - `meds` reconoce la base arreglada;
  - `cruces["facturas"]` y `MOTIVO_SOLO_NO_ACEPTADOS`, que se cuenta aparte;
  - `leer_rechazados_dgh(rutas, otros)` con error claro para archivos que no
    son `.xlsx`;
  - avisos de archivo sin rechazos y de otros errores;
  - «NO SE VERIFICÓ» en el resumen LISTO.
- Pruebas:
  - `tests/test_tools/test_coosalud_reubicar_y_cupos.py`: 39 en total;
  - `tests/test_tools/test_verificar_objeciones_dgh.py`: 24 en total.
- Documentación:
  - `docs/ENTREGA_MODULO_COOSALUD.md`: reubicación con `objetable`, regla 6,
    copago desde el principio, códigos que DGH no acepta y verificador a mano;
  - `tools/README_consolidar_coosalud.md` y `docs/CONTEXTO_COOSALUD.md`:
    `--rechazados` en el verificador.
- `docs/DECISIONES_DEL_AUDITOR.md`: se corrigió P-13 (el catéter cabe en dos
  renglones) y se agregaron P-40 y P-41.
- `bitacora/2026-10-09_1601_errores-…`: se corrigió la frase del «único
  renglón».
