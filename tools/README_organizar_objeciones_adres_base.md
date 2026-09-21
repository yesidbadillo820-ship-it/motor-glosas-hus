# Guía: `organizar_objeciones_adres_base.py` — BASE codificada del ADRES → OBJECIONES de DGH

Toma la **BASE_PARA_GLOSAS_CODIFICADA** del ADRES (las glosas ya con el código
del Manual Único puesto por el área) y entrega los dos archivos del lote.

---

## 1) Cuál de los dos bots del ADRES usar

| Si el archivo que le pasaron es… | Use |
|---|---|
| El Excel **«ADRES DANIEL»** crudo: `Cod Elemento`, `CODIGO NUMERICO`, `Valor Glosado`, `VALOR ACEPTADO`, y el auditor clasificando renglón por renglón | `organizar_objeciones_adres.py` |
| La **BASE_PARA_GLOSAS_CODIFICADA**: cuatro columnas y el código ya en TA0201 / SO6101 / CL0801 | **este bot** |

Son la misma glosa en dos momentos distintos: la BASE es lo mismo, ya
codificado.

---

## 2) Qué archivos necesita

| Parámetro | Archivo | Para qué |
|---|---|---|
| `--base` | `BASE_PARA_GLOSAS_CODIFICADA.xlsx` | La fuente: una fila por glosa |
| `--dgh` | `SERVICIOS_FACTURADOS_DGH.xlsx` (hoja `DGDATATABLE`) | Los servicios que DGH tiene facturados en cada factura. **Sin esto no se puede llenar `SLNSERPRO`** |
| `--manual-soat` | `MANUAL_SOAT_UVB.xlsx` | Traduce el código del hospital al del tarifario SOAT (`SERVICIO IPS` ↔ `CODIGO_SOAT`) |
| `--valor-glosado` | `VALOR_GLOSADO_ADRES_POR_FACTURA.xlsx` | Cuánto debe sumar cada factura. **Sin esto el archivo no cuadra con lo que reporta el ADRES** |
| `--saldos` | `SALDOS_ADRES_DGH.xlsx` | Opcional. Para avisar si el ADRES objeta más de lo que la factura tiene de saldo |
| `--salida` | Carpeta destino | Ahí quedan los dos archivos |

La BASE trae cuatro columnas:

    FACTURA | CODIGO | VALOR GLOSA | OBSERVACION

---

## 3) De dónde sale el código del servicio (`SLNSERPRO`)

**Va el código SOAT que la glosa nombra** — 39145, 21102, 39143… La BASE no
trae columna de servicio: el código viene metido en el texto de la observación,
y de ahí lo saca el bot.

    4302- La reclamación presenta mayor valor en consulta
    -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
                     ╰──┬──╯
                  esto es lo que va en SLNSERPRO

**Ojo, que esto costó un cargue entero.** Para las cuentas del ADRES, DGH tiene
los servicios registrados por el **tarifario SOAT**, no por el CUPS del
hospital. Si en esa celda va el CUPS —`890793` la consulta de urgencias,
`873313` la radiografía de pierna—, DGH rechaza **todas** las filas con:

    cuenta por cobrar (HUS0000405315), servicio (890793):
    la cuenta por cobrar no tiene asociado el servicio.

Así se cayó el cargue del **02-09-2026**: las 41 filas, una por una. El
`MANUAL_SOAT_UVB` traduce entre los dos mundos (`SERVICIO IPS` ↔ `CODIGO_SOAT`)
y sirve para entender la equivalencia, pero **el archivo lleva el SOAT**.

### El ADRES manda la observación en DOS formas

Las dos hay que leerlas, porque los dos paquetes siguen llegando.

**Forma A** (paquete 31073): el servicio va en la mitad y el texto cierra con
el valor.

    … -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
       ╰────┬───────╯ ╰─┬─╯ ╰────────┬──────────╯
           tipo       código      descripción

**Forma B** (paquete del 21-09): al revés — el nombre primero y el código de
último, sin el valor al final.

    SE GLOSA--Terapia física, sesión-Procedimientos-29112
               ╰──────┬──────────╯ ╰────┬───────╯ ╰─┬─╯
                  descripción          tipo       código

La forma B se ancla en el **tipo de elemento**, que es un vocabulario cerrado
—`Procedimientos`, `Medicamentos`, `Dispositivos Médicos`, `Material de
Osteosíntesis`, `Insumo`, `No incluido manual tarifario`, `Reclamacion`— y no
en contar guiones: los códigos de medicamento son registros INVIMA con guión
adentro (`1982214-2`, `39007-02`) y contarlos de atrás para adelante los
partiría en dos.

**Hay elementos que el ADRES manda SIN código**, y no es un error del bot: el
tarifario SOAT no codifica dispositivos médicos, insumos ni material de
osteosíntesis. En el paquete del 21-09 fueron **547 de 1.650 glosas**. El
nombre sí se rescata, que es con lo que el auditor los ubica.

### Qué pasa entonces con el cruce contra el DGH

El bot sigue cruzando la glosa contra el export de servicios facturados, pero
ya **no** para llenar la celda: para mostrarle al auditor **a qué renglón
facturado apunta cada glosa** en el archivo de cruce, y para los avisos. Por eso
`--dgh` sigue valiendo la pena aunque no decida nada.

### Los cuatro escalones: ninguna celda sale vacía

DGH rechaza el archivo entero si `SLNSERPRO` viene en blanco, así que el bot
baja escalón por escalón hasta llenarla. **Ninguno inventa un código: todos
salen de esa misma factura.**

| # | De dónde sale el código | A quién le toca |
|---|---|---|
| 1 | **El código SOAT que la propia glosa nombra** | Las glosas de tarifa y de ayuda diagnóstica: `39145`, `21102` |
| 2 | **El renglón que el cruce encontró en el DGH de esa factura**, traducido al SOAT si el manual lo traduce | Los dispositivos, insumos y osteosíntesis que el ADRES manda sin código, pero con nombre |
| 3 | **El único código SOAT que nombran las otras glosas de esa factura** | Las causales de la reclamación entera, cuando la factura nombra uno solo |
| 4 | **El renglón de esa factura que mejor encaja**: palabras compartidas (2 puntos) y valor exacto (1 punto); si nada puntea, el de más peso | Lo que ningún escalón resolvió |

El escalón 4 es el que cierra el archivo. Ahí caen dos cosas de verdad:

- **El dispositivo que cada uno llama distinto.** El ADRES lo escribe con el
  nombre del proveedor —«CAUCHO SUCCION 3M X 6.4 MM. REF LM-86-300»— y el
  hospital con el suyo —«TUBO SILICONADO PARA SUCCION SIN CANULA DE YANKAUER»—.
  El nombre no cruza, pero el valor sí: los dos renglones son de **$37.800**.
- **La causal que va por la reclamación entera** («formulario incompleto»,
  «inconsistencia entre el formulario y los soportes»), que es por el total de
  la cuenta y no por un servicio. Ahí manda el renglón de más peso.

Dos glosas no se amontonan en el mismo renglón mientras quede otro libre.
**Todo lo que llena el escalón 4 queda marcado en `REVISAR`** para que el
auditor lo confirme antes de subir.

---

## 3.bis) El cuadre contra lo que el ADRES reporta glosado

El detalle que manda el ADRES **cuenta la misma plata más de una vez**: encima
del renglón por renglón mete una fila por cada causal de reclamación con el
**total del FURIPS**, y varias causales cargan el mismo dinero. En el lote del
21-09 el detalle sumaba **$445.185.555** contra los **$261.806.946** que el
propio ADRES reporta como glosado.

Con `--valor-glosado` el bot deja cada factura sumando **exactamente** lo que
el ADRES reporta. Quita de menos invasivo a más:

1. **Las causales de la reclamación entera**, que repiten el total.
2. **Un grupo de causal completo**, cuando lo que queda da la cifra exacta
   (prueba combinaciones de hasta cuatro códigos de glosa).
3. **El subconjunto más ajustado por encima de la meta** y, de último recurso,
   **ajustar el renglón mayor** para cerrar la diferencia.

Nada se pierde: lo quitado y lo ajustado va al archivo de cruce, en `REVISAR`,
con el motivo. Y como `CROTIPOBJ` es de la factura entera, se vuelve a decidir
con los renglones que quedaron: si el cuadre se llevó los clínicos, la factura
dejó de ser MIXTA.

## 4) Las cuatro reglas fijas del área

Se comprueban con `verificar_reglas()` **sobre el archivo terminado**, en cada
corrida, no de memoria:

1. **`CTNCENCOS` va vacía siempre.** El export del DGH trae el *nombre* del
   centro de costo y la columna es de código. El dato sí se muestra en el
   archivo de cruce, como pista.
2. **`CROTIPOBJ` se decide por FACTURA**, no por renglón: **0 = ADMINISTRATIVA**
   (sólo TA/FA/SO/AU/CO…), **1 = MEDICA** (sólo CL), **2 = MIXTA** (CL junto con
   administrativas).
3. **`SLNSERPRO`: prohibido inventar códigos, y ninguna celda vacía.** Para el
   ADRES la regla se lee así: todo código escrito **sale de esa misma
   factura** —el SOAT que nombra la glosa, el que nombran las otras glosas de
   su factura, o un renglón del export del DGH de esa factura—. Se comprueba
   sobre el archivo terminado.
4. **Los totales cuadran con lo que reportó el ADRES.** Con `--valor-glosado`
   manda la cifra del ADRES: lo que el detalle repite se quita y queda listado
   en `REVISAR`. Sin ese archivo el bot entrega el 100% de los renglones tal
   como vinieron, sin tocar un solo valor.

---

## 5) Los avisos (no cambian el archivo, sólo avisan)

| Aviso | Qué encontró |
|---|---|
| **objeta más que el saldo** | La factura tiene menos saldo que lo que el ADRES le glosó. Casi siempre es la misma glosa contada dos veces |
| **objeta más que lo facturado** | La suma de las objeciones de un servicio pasa lo que el hospital facturó en ese renglón |
| **dos objeciones sobre el mismo renglón** | Dos glosas quedaron sobre el mismo `SLNSERPRO`. Puede ser legítimo (una de tarifa y una clínica), pero también es la forma en que se ve un cruce que erró. Las glosas de cien pesos nunca se pasan de lo facturado, así que el aviso de valor no las ve |

Ninguno toca el archivo: la regla del 100% de los renglones manda. Los tres
salen en la consola para que el auditor los reclame.

---

## 6) Cómo se corre

**Se corre con la sesión normal de Windows, sin «ejecutar como administrador».**
Cierre Excel antes (el bot escribe los dos .xlsx).

```powershell
cd C:\motor-glosas\repo
py tools\organizar_objeciones_adres_base.py ^
    --base          "D:\ADRES\BASE_PARA_GLOSAS_CODIFICADA.xlsx" ^
    --dgh           "D:\ADRES\SERVICIOS_FACTURADOS_DGH.xlsx" ^
    --manual-soat   "D:\ADRES\MANUAL_SOAT_UVB.xlsx" ^
    --valor-glosado "D:\ADRES\VALOR_GLOSADO_ADRES_POR_FACTURA.xlsx" ^
    --saldos        "D:\ADRES\SALDOS_ADRES_DGH.xlsx" ^
    --salida        "D:\ADRES\OBJECIONES"
```

Instalación, una sola vez:

```powershell
py -m pip install openpyxl
```

---

## 7) Qué entrega

| Archivo | Para qué |
|---|---|
| `OBJECIONES_ADRES_<DDMMAAAA>.xlsx` | **El que se sube a DGH.** Hoja `OBJECIONES`, 16 columnas |
| `CRUCE_ADRES_<DDMMAAAA>.xlsx` | El respaldo del auditor. Hojas `CRUCE` (renglón por renglón: qué decía el ADRES, con qué cruzó y con qué confianza), `REVISAR` (lo que quedó sin cruce, en BAJA o con alerta) y `RESUMEN` |

El bot **devuelve código de error si alguna regla falla**, así que si se
encadena en un `.cmd` la corrida se detiene sola.

**Antes del cargue masivo, el piloto de UNA factura** — y revise en la hoja
`REVISAR` los renglones que el bot completó o repartió: son los que necesitan
ojo humano antes de subir.

---

## 8) Lo que se vio en el lote del 17-09-2026

42 glosas, 28 facturas, **$147.000**. Casi todo son diferencias de cien pesos
(«mayor valor en consulta», «mayor valor en ayuda diagnóstica»).

- **Ninguna celda salió vacía.** 41 renglones llevan el código SOAT que su
  propia glosa nombra —`39145` la consulta de urgencias, `21102` la ayuda
  diagnóstica— y 1 se completó con el `39143` que nombra la otra glosa de su
  factura.
- **`HUS0000464331`**: $143.000 glosados contra $71.500 de saldo. Dos glosas
  `SO6101` por $71.500 cada una sobre una factura con **un solo servicio** de
  $71.500. El aviso de saldo lo marcó; es para reclamárselo al ADRES.
