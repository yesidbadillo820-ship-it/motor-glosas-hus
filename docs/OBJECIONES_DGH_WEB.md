# Objeciones DGH — armar el archivo de cargue desde la aplicación

Pantalla **Objeciones DGH** (barra lateral). El auditor sube dos Excel y baja
los dos archivos de siempre, sin consola y sin pedirle el cruce a nadie.

---

## 1) Qué hace

| Entra | Sale |
|---|---|
| El Excel de glosas que mandó la entidad | `OBJECIONES_<ENTIDAD>_<DDMMAAAA>.xlsx` — el que se sube al DGH |
| El export de servicios facturados del DGH | `CRUCE_<ENTIDAD>_<DDMMAAAA>.xlsx` — el respaldo, con la hoja `REVISAR` |

Antes de descargar nada, la pantalla muestra el resumen: cuántas objeciones
quedaron en ALTA, MEDIA, BAJA y sin cruce, la tabla de lo que hay que revisar y
el detalle por factura.

**Entidades que reconoce solo:**

| Entidad | Qué archivo se sube |
|---|---|
| **FAMISANAR** | Export DEVYGLOSAS de 4 columnas; el servicio va escondido en el texto de la glosa. Si DGH devolvió el cargue por el copago, se sube también su archivo de errores (ver la sección 4.1). |
| **Dispensario Médico** | Excel de glosa inicial de 5 columnas, con el servicio objetado en columna propia. |
| **SAVIA SALUD** | Export de 8 columnas, con código y nombre del servicio. |
| **SALUD TOTAL** | Export NotificacionGLS de 6 columnas. No manda código: el servicio se ubica por nombre y valor. |
| **SANITAS** | Hoja «Glosa» de 7 columnas. Ojo: la 2ª dice «NUMERO DE FACTURA» pero trae el código de glosa. |
| **VCO** (COOSALUD, Fiduprevisora, SAVIA…) | Consolidado del acta del portal VCO, 10 columnas, con el acta en la primera. |
| **EMSSANAR** | No manda Excel: son los **PDF** de ripslink («Objeción a Factura N° HUS…»), uno por factura. Se marcan varios de una vez (hasta 300, que es el tope del DGH). |
| **POSITIVA** (ARL) | Tampoco manda Excel: es el **PDF** de la «Notificación de glosa» («ESTADO_DE_GLOSA_INICIAL…»), con un cuadro por cada glosa: código de glosa, servicio con su código, observación y valor. Se pueden marcar varios. El servicio va con el código que nombra POSITIVA si la factura lo tiene en DGH; si no, por el nombre y el valor. Si la glosa trae el código viejo de tres cifras («208 - Tarifas - 08 Ayudas diagnósticas»), el botón lo pasa al de seis del Manual (TA0801) y avisa cuáles hay que confirmar. |
| **SEGUROS MUNDIAL** (SOAT) | El **PDF** de la liquidación de siniestros SOAT («LIQ-…»), con varias reclamaciones por PDF y todos los renglones de cada cuenta. Los procedimientos van con el código SOAT que nombra MUNDIAL (P-80). Los medicamentos e insumos que MUNDIAL trae con un código genérico («00000 MEDICAMENTO», «00010 INSUMOS MEDICOS») se ubican por el valor: el de la factura que vale lo que MUNDIAL dice que se cobró. Las **ratificaciones** («Valor Objetado Anterior» y «Actual», causal 9991) no van en el archivo: salen en el aviso y en «Para revisar» (OT-07, 25-11-2026). |
| **AXA COLPATRIA** (SOAT) | El **PDF** de la «Liquidación de reclamación SOAT», uno o varios (desde el 25-11-2026), o el Excel de la hoja GLOSA. Del PDF entran los renglones con Objetado, y el lector se para si no suman los totales del PDF. AXA no manda el código de glosa: sale de la causal, con la lista que aprobó Yesid (OT-05). Los procedimientos van con el código SOAT que nombra AXA, y los honorarios por grupo quirúrgico con el de su cirugía (P-80). |
| **POLICÍA NACIONAL** | La «Certificación de auditoría médica – glosa» en **Excel** (hoja CONTRATOS, desde el 14-12-2026). Arriba va el membrete y no los encabezados: la pantalla la reconoce por el membrete. Cada glosa del MOTIVO (TA0101, FA0602…) va en su renglón, y la hoja de gastos ítem por ítem, cada ítem con el código del DGH de su factura, **solo si las piezas suman al peso el VR. GLOSA**; si no, va un renglón con la columna, a REVISAR (P-324). El servicio va con el código que nombra la Policía si la factura lo tiene, también sin la H (129A02H = 129A02); si no, por el nombre y el valor (FMQ01114 = FMQ0114). El renglón de totales del pie no entra y se compara con la suma. |
| **SECRETARÍA DE SALUD** | El **Excel** de glosas de la Secretaría (desde el 17-12-2026): un renglón por factura, con bloques de OBJ. GENERAL, OBJ. ESPECIFICA y VALOR hacia la derecha, y el VALOR TOTAL GLOSA al final. Cada valor que nombra el texto («SE GLOSA… $8.000») va en su renglón, con el código de glosa de su concepto (01 estancia, 06 dispositivos, 08 apoyo diagnóstico…) y el servicio del DGH que nombra; si el valor es de varios servicios, se reparte por la cuenta que da el valor exacto. Cada factura suma su VALOR TOTAL GLOSA, sin los centavos, que DGH no recibe. Lo que no cruza por el nombre va en BAJA a REVISAR, con un servicio de la misma factura. |
| **ADRES** | Excel de glosas del ADRES. Tiene motor propio: homologa los códigos SOAT a los CUPS del hospital, aplica el tope de valor de cada servicio y decide el tipo por la columna `CLASIFICACION` (sus causales son de cuatro dígitos y no dicen el grupo). Se le puede agregar el **Homologador Gold Standard CUPS↔SOAT** como segundo archivo. |
| **MUTUAL SER** | Consolidado de 7 columnas. Ojo: su columna «SERVICIO» trae el **código**, no el nombre; el nombre del servicio viaja dentro del texto de la observación («La tecnología 903883 - GLUCOSA SEMIAUTOMATIZADA…») y de ahí se rescata para el cruce. |
| **CAPITAL SALUD** | Export de 6 columnas. No manda código de servicio —sólo el nombre, con guiones en vez de espacios— ni columna de código de glosa: ese va dentro de «DescripcionGlosa». |

Si el formato cambió y no la reconoce, se elige a mano en el selector; si no la
reconoce **no procesa a ciegas**, avisa qué encabezados leyó.

El export del DGH tiene que traer la columna del código del DGH («SERVICIOS DGH»,
«SERVICIOS SGH»…). Si no la trae, **la pantalla se para** y dice qué encabezados
leyó (DGH-13, 26-11-2026): con el CUPS, DGH rechaza los procedimientos con «la
cuenta por cobrar no tiene asociado el servicio» (897011 por 897011S1).

Con esto la pantalla sirve para **todas** las entidades que el motor sabe
trabajar. Si un lote pasa de **300 facturas** —el tope que recibe el DGH en un
archivo— la pantalla lo avisa: ese lote hay que partirlo antes de subirlo (por
consola, el bot del ADRES ya lo parte solo en `_LOTE_01`, `_LOTE_02`…).

## 2) Por qué hacen falta los dos archivos

El archivo de la entidad dice *cuánto* se objeta y *por qué*, pero el código del
servicio o no viene, o viene en el catálogo de la entidad y no en el del
hospital. DGH sólo reconoce el suyo. El export de servicios facturados es lo que
permite traducirlo. Sin él, `SLNSERPRO` saldría vacío en todo el archivo.

El motor **no puede entrar al DGH por su cuenta**: ese export lo sigue sacando
el auditor.

## 3) Las reglas, que no cambian

Son las mismas de siempre (están en `CLAUDE.md`) y las aplica el mismo bot de
`tools/` que se usa por consola, así que **lo que baja de la pantalla es
idéntico a lo que sale por línea de comandos**:

- `CTNCENCOS` vacía siempre;
- `CROTIPOBJ` por factura (0 administrativa, 1 médica, 2 mixta);
- `SLNSERPRO` sin códigos inventados: sin cruce confiable, celda vacía;
- el archivo lleva **el 100% de los renglones**, para que los totales cuadren
  con lo que reportó la entidad. La excepción es el servicio glosado más veces
  de las que está facturado (DGH-19, en FAMISANAR desde el 23-11-2026): con la
  misma glosa, queda una vez por línea facturada; con otro código por el mismo
  valor (CL2301 y SO2301 sobre la misma rizotomía), queda la primera si entre
  las dos pasan lo facturado, porque DGH suma los códigos de un servicio
  (25-11-2026). La que queda lleva la nota en la observación, y la que sobra
  sale y va a la tabla de revisión como «NO VA EN EL OBJECIONES». Lo de la que
  sale con otro código se completa en la misma factura, para que el archivo dé
  lo que glosó la entidad: primero en el mismo servicio, hasta lo que vale, y
  después en los demás («COMPLETADO POR LA GLOSA REPETIDA», en BAJA).

La pantalla muestra el veredicto de esa verificación en verde o en rojo. Si sale
en rojo, **no se sube**: se avisa qué regla se incumplió.

## 4) Cómo se usa

1. Barra lateral → **Objeciones DGH**.
2. Arrastrar el Excel de la entidad y el export del DGH.
3. Dejar la entidad en «Reconocerla sola» (o elegirla) y confirmar la fecha.
4. **Armar el archivo**. Corre por detrás, como la mesa de conciliación: la
   pantalla dice cuánto lleva y el túnel ya no lo corta a los 100 segundos.
   Con un export grande puede tardar unos minutos: no cierre la página.
   - Si algo falla, lo dice con palabras. Por ejemplo: que el motor se estaba
     reiniciando (error 502) o que tardó más de lo que aguanta la conexión
     (error 524).
   - Antes del 30-11-2026 esos casos salían como «Unexpected token '<',
     "<!DOCTYPE "… is not valid JSON» (lote del Dispensario del 26-11).
5. Mirar el resumen y la tabla de revisión, y descargar.

Lo que quede en la tabla de revisión se completa a mano en el Excel antes de
subirlo: esas filas van con la celda del servicio vacía, nunca con un código
adivinado.

### 4.1) Cuando DGH devuelve el cargue por el copago (FAMISANAR)

Si la factura tiene copago, el saldo del export (`SALDO_FACT`) es menor que lo
facturado. DGH no deja objetar más de lo que paga la EPS por cada servicio y
contesta «El VALOR OBJECION no puede ser mayor al valor del servicio (V)». La
pantalla avisa desde el primer armado qué facturas tienen copago.

Si DGH lo devuelve:

1. Se vuelven a subir **los mismos dos archivos** del lote (el de FAMISANAR y el
   export del DGH) y, en la casilla **3. Errores de DGH**, el archivo de errores
   que devolvió DGH (la hoja `VALIDACIONIMPORTACION`).
2. El motor pone el tope con los mensajes de DGH (P-241): cada servicio queda
   con lo que paga la EPS por sus líneas. El porcentaje del copago lo sacan los
   mensajes; en los lotes de noviembre de 2026 fue el 11,5 %.
3. Lo que el tope baja se completa en insumos y medicamentos de la misma
   factura que FAMISANAR no glosó (OT-11, como en AXA), para que el archivo dé
   el total de FAMISANAR. Esos renglones nuevos van en BAJA a la tabla de
   revisión como «COMPLETADO POR EL COPAGO»: se confirman antes de subir.
4. Se sube el archivo **completo** que sale (DGH-01).

Si los mensajes no cuadran con los servicios del lote (por ejemplo, el archivo
de errores es de otro cargue), el motor no los usa y lo dice. Por consola es lo
mismo: `--errores-dgh "<ERRORES>.xlsx"`, con `--entrada`, `--servicios-dgh` y
`--consolidado`.

## 5) Cómo está hecho

| Pieza | Dónde |
|---|---|
| Pantalla | `static/index.html`, panel `p-objeciones-dgh` (funciones `obj*`) |
| Rutas | `app/api/routers/objeciones_dgh.py` — acceso AUDITOR o superior |
| Orquestación | `app/services/objeciones_dgh_service.py` |
| El trabajo de verdad | `tools/organizar_objeciones_*.py` sobre `tools/_cruce_dgh.py` |
| El copago y los dobles | `tools/_topes_dgh.py` (lo usa FAMISANAR; AXA, el lector del archivo de errores) |

El servicio **no reimplementa nada**: importa los bots y recoge lo que
producen. Si una regla cambia, cambia en el bot y la pantalla la hereda.

Los archivos armados quedan media hora en memoria esperando la descarga, y
sólo los ve quien los armó. Después se sueltan solos: no quedan datos de
pacientes guardados en el servidor.

Pruebas: `tests/test_services/test_objeciones_dgh_service.py`,
`tests/test_api/test_objeciones_dgh.py` y `tests/test_tools/test_topes_dgh.py`.
