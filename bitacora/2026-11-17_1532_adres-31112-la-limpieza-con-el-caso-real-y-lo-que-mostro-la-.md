### ADRES 31112: la limpieza con el caso real, y lo que mostró la HUS468465 (17-11)

**Lo que pasó el 17-11-2026 a las 3:28 p. m.** Yesid fusionó el PR #1181,
actualizó el PC y corrió la versión `17-11-2026-D` con una sola factura:
`--solo HUS462496 --aplicar --publicar --limpiar`. Subió la pantalla, el
`LEEME`, el control y el inventario de esa corrida.

**La limpieza ya está probada con un caso real.**
- La pantalla dijo lo que debía: «se armó y pasó la comprobación (244 + 17
  págs.)», «ya estaba en HUS462496» y «HUS462496 quedó limpia: 9 archivo(s)
  pasaron a 4. SOPORTES - ANTERIOR 17-11-2026».
- La hoja LIMPIEZA del control trae los 9: `HUS462496_DX 1`, `DX 2`, `DX 3`,
  `HC 1`, `HC 2`, `HC 3`, `INS`, `MED` y `OTROS`. Todos son soportes sueltos
  que ya están dentro del folio.
- El folio no cambió: 244 y 17 páginas, las mismas que quedaron comprobadas en
  la corrida anterior.
- Toda la corrida, con el inventario del paquete entero, tardó menos de dos
  minutos.

**Lo que se revisó en el inventario antes de correr todo el paquete.**
- Las otras 32 facturas ya publicadas: 31 salen «completas», con los dos folios
  para copiar tal cual, y las mismas páginas de la corrida anterior, una por
  una. Ninguna va a meter otra vez sus soportes sueltos.
- Ya no sale el aviso «entraron estos soportes que estaban sueltos y no venían
  en él»: el bot reconoce que están dentro del folio que él armó.

**La HUS468465 sale como «le faltaba la factura o el detallado».** No le falta
nada. Su detallado tiene tres hojas, y la tercera no trae la palabra con que el
bot reconoce un detallado. Al releer el folio que él mismo armó, cuenta dos
hojas de detallado y una «de más», y por eso lo vuelve a armar. Queda con las
mismas 13 páginas, en el mismo orden. Lo que sí pasaba: en cada corrida ese
folio se armaba otra vez, y el anterior se guardaba en la carpeta de lo
anterior.

**Se arregló** (versión `17-11-2026-E`). Se reprodujo aquí con un detallado de
tres hojas: la prueba falló igual que en el PC. Ahora el bot compara el PDF de
la carpeta con lo que armaría, hoja por hoja; si es exactamente eso, es el
folio y se copia tal cual. **Falta comprobarlo con la HUS468465 de verdad**:
con la versión E debe salir en «estado 1» y decir «ya estaba en HUS468465».

**«corregir y borrar las basura».** A las 3:34 p. m. Yesid mandó la foto de
cuatro carpetas: tres con el folio nuevo y los soportes sueltos todavía al lado
(HUS462742, HUS462678, HUS462319), y `HUS461890-OK` con la portada vieja. La
prueba había sido con una sola factura; faltaba correr todo el paquete. Se le
dio otra vez el comando, y dos cosas más:
- cerrar el Explorador o quitarle la «Vista previa» antes de correr: mientras
  muestra un PDF lo deja ocupado y el bot no lo puede reemplazar (en la foto
  estaba mostrando el EPICRIS de `HUS461890-OK`);
- el comando para borrar de una vez `4. SOPORTES - ANTERIOR 17-11-2026`, con
  el aviso de que en el servidor no hay papelera.

#### PENDIENTE

- **Correr todo el paquete** con `--aplicar --publicar --limpiar` (Yesid ya
  tiene el comando) y mirar la pantalla: ahí se sabe si pasan la HUS461969 y
  la HUS465872.
- **Comprobar en el PC el arreglo de la HUS468465** (versión E). Puede pasar lo
  mismo con la HUS465872, que también tiene un detallado de tres hojas.
- Siguen igual, de la nota anterior: la HUS461890 (su PDF trae una hoja de la
  HUS461980), la HUS464163 (la nota suelta `265326.pdf`), el FACOSTE aparte o
  adentro, y los cuatro folios de OSCAR con soportes de más.
- Yesid borra `4. SOPORTES - ANTERIOR 17-11-2026` cuando dé todo por bueno.

#### LO QUE SIGUE

1. Yesid pega la pantalla de la corrida completa.
2. Se comparan las páginas de cada folio con las de la corrida anterior.
3. Según lo que diga de la HUS461969 y la HUS465872, se arregla o se cierra.

#### CHANGELOG

- `tools/expedientes_adres.py` (`VERSION = "17-11-2026-E"`): en
  `planear_factura()`, el PDF de la carpeta cuyas páginas son exactamente las
  que se armarían (`planeado`) es el folio, antes de mirar `_es_el_folio()`.
- `tests/test_tools/test_expedientes_adres.py`: 179 pruebas (una nueva, con el
  detallado de tres hojas).
- `tools/README_expedientes_adres.md`.
