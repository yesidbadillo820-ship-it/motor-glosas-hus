### Recorrido paso a paso: los pasos 1 y 2 con las carpetas de verdad (17-11)

**Lo que pidió Yesid el 17-11-2026:** «bueno se llego el dia vamos a trabajar el paso
a paso como ya lo habiamos planeado». Es el recorrido de los 11 pasos del 13-11
(nota `2026-11-13_1501_…`). Se trabaja un paso a la vez, con lo real de su PC.

**Paso 1 · Llega la factura.** Yesid abrió «Radicar facturas nuevas» y mandó los
pantallazos (9:07 a 9:19 a. m.). Es la primera vez que esa pantalla se ve con las
carpetas de verdad: el 10-11 se había probado solo con carpetas inventadas.

Lo que mostró, con el informe de Y: del 13-11 (9:26 a. m.):

| Lo que dice la pantalla | Cuántas |
|---|---|
| Por radicar, todos los meses | 18.291 ($ 43.751.349.107) |
| De esas, LISTAS por armar | 2 |
| Por radicar de noviembre | 5.043 ($ 11.667.945.859) |
| De noviembre, LISTAS | 0 |

De dónde salen las 18.291, según «Radicación y plazos» (el mismo informe):
- **13.812** se expidieron y no tienen carpeta en Y: («Facturación no ha dejado los
  soportes»);
- **4.308** están fuera de las carpetas de mes y el DGH no las tiene radicadas. Las
  que se ven en el pantallazo son de «Radicacion Digital - Carpeta 2», con números
  viejos (HUS142500, HUS151766);
- **167** están en la carpeta de Facturación sin radicar. De esas, 152 ya pasaron
  los 22 días hábiles, a 94 les falta el XML, el RIPS o el CUV y 7 tienen nombres
  que no cumplen;
- suman 18.287: faltan 4 por explicar.

**Lo que no cuadra del paso 1** (sin arreglar todavía):
- **Las dos «LISTAS» no lo están.** Son la HUS465936 (FOMAG, carpeta de febrero) y
  la HUS4899382 (Dispensario, carpeta de marzo, con un número de siete cifras). Salen
  LISTAS solo porque el DGH no trae su fecha: «confirme que no pasaron 22 días
  hábiles». Llevan desde febrero y marzo en la carpeta.
- **«Por radicar 18.291» junta tres cosas distintas:** lo que Facturación no ha
  dejado, lo viejo de las carpetas de manejo interno y lo pendiente de verdad.
- **«12. MALLAS SSS» sale como entidad** y es el nombre de una carpeta.
- **El paso 1 mira factura por factura,** y en Y: el trabajo va por envío (P-184).

**Paso 2 · Alistamos soportes.** Yesid corrió el piloto, que armó la factura falsa
HUS9999999 de COOSALUD con 7 archivos. Y reescribió la tarjeta del paso 2:

> «Armar paquete - Una carpeta por factura LISTA, con lo del ZIP de: ("\\Prime\
> radicacion_2026\10. OCTUBRE 2026 - SOPORTES RADICACION" … [las diez carpetas de
> mes]) y los soportes de: [las mismas diez] en D:\USUARIO CARTERA\Documents\
> PRUEBAS PILOTOS\RADICACION\<ENTIDAD>\<fecha>. Primero, los pilotos con la facturas
> falsas de todas las entidades.»

Quedó anotado como RF-15, y así se hizo:
1. **El ZIP de la factura sale de su carpeta de Y:.** Ahí está, al lado de los
   soportes (el envío del ejemplo del 09-11 traía `HUS576677.zip`). Antes el motor
   lo buscaba solo en net22, el servidor de Facturación.
   - Si en Y: no está, se toma el de net22, y la lista dice de dónde salió.
   - Un ZIP cifrado o dañado no se abre: queda tal cual en la carpeta, con REVISAR.
   - Si dos ZIP traen el mismo archivo con distinto contenido, quedan los dos.
2. **La carpeta de los paquetes es la que escribió:**
   `D:\USUARIO CARTERA\Documents\PRUEBAS PILOTOS\RADICACION\<ENTIDAD>\<fecha>`.
   En la de antes (`…\SIIFA\RADICACION`) no había ningún paquete de verdad.
3. **Los pilotos son de todas las entidades de la ficha** (145 carpetas).
   - Cada entidad tiene su propia factura falsa: `HUS99` y cinco números.
   - Queda en la carpeta de su entidad, con un `LEAME_PILOTO.txt`.
   - Sale con la palabra PILOTO en la lista y en el paso 3. Se puede marcar como
     radicada, para probar el paso, y quitarle la marca. No se sube a nadie.
   - Antes era una sola, la de COOSALUD, en una carpeta aparte que el paso 3 no
     miraba: no servía para probar el paso 3.
4. **La tarjeta y el botón dicen lo mismo:** de dónde sale cada cosa y dónde queda.

**De paso:** con la carpeta nueva, la lista de la entidad de nombre más largo de la
ficha (79 letras) pasaba de las 260 letras que Windows acepta en una ruta. El nombre
de la lista lleva ahora solo las primeras 45 letras de la entidad.

**Cómo se comprobó:**
- **25 pruebas nuevas** (22 del motor y 3 de las rutas), con carpetas inventadas.
  Con el código de antes fallan 21 de las 22 del motor; la otra cuida que la carpeta
  `PILOTO` vieja se siga sin mirar. Los 145 pilotos se arman en 2 segundos aquí.
- **Pruebas viejas que pasaron a la regla nueva:** la del piloto único, la de la
  carpeta de RF-10 y las de la pantalla que nombraban esa carpeta y ese botón.
- **En el navegador** (pruebas de la pantalla): la tarjeta, la pregunta antes de
  armar los pilotos y el resultado.
- **Sin comprobar con lo real:** falta correrlo en el PC.

#### PENDIENTE

- **En el PC, cuando esté fusionado:** oprimir «Pilotos con las facturas falsas de
  todas las entidades», mirar la carpeta `PRUEBAS PILOTOS\RADICACION` y, con una
  entidad escogida, el paso 3.
- **Que Yesid confirme** lo que propuso Claude en RF-15: el ZIP de net22 cuando no
  está en Y:, que «todas las entidades» son las de la ficha y que el piloto salga
  en el paso 3.
- **El paso 1:** las cuatro cosas de «Lo que no cuadra». Van con el encargo de
  «Radicación y plazos» de este mismo día.
- La carpeta `…\SIIFA\RADICACION\PILOTO` del piloto de hoy quedó en el PC. No
  estorba: el motor ya no la mira.

#### LO QUE SIGUE

- El encargo del 17-11: «Radicación y plazos» como asistente de trabajo (de la cifra
  a las facturas, el detalle de los soportes de cada una y «Preparar paquete de
  radicación» con su ZIP).
- Después, el paso 3 del recorrido.

#### CHANGELOG

- `app/services/armar_paquete.py`: `RUTA_DEFECTO` (y `RUTA_RF10`); `armar_factura`
  saca primero el ZIP de Y: (`_zips_de_y`, `zip_origen`, `zips_de_y`);
  `armar_pilotos`, `entidades_de_la_ficha`, `numeros_de_piloto` y `es_piloto` en vez
  de `armar_piloto`; `escribir_lista` con «El ZIP salió de», la fila PILOTO y el
  nombre recortado; `carpeta_de_soportes`.
- `app/services/radicar_marcas.py`: cada paquete dice si es `piloto`; el total
  `pilotos`.
- `app/api/routers/radicar_facturas.py`: `/piloto` devuelve los pilotos de todas;
  `/opciones` trae `carpeta_soportes` y `entidades_ficha`.
- `static/v2/v2-radicar-facturas.js`: la tarjeta (`textoPaso2`), el botón y el
  resultado de los pilotos, la etiqueta PILOTO y el aviso al marcar.
- Guía (2.8 y 3.4) y registro (RF-15, G-10).
- Pruebas nuevas: `tests/test_services/test_el_paso_2_como_lo_escribio_yesid.py`
  (22) y tres en `tests/test_api/test_armar_paquete_api.py`.
