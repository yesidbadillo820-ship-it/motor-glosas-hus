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

### La glosa que no nombra servicio

Las causales de la reclamación entera vienen sin código:

    2103- Existe inconsistencia entre el formulario de reclamación
    y los soportes -Reclamacion--. . POR VALOR $71.500

Ésas se completan con el código SOAT que nombran **las otras glosas de esa misma
factura**, y sólo si es uno solo: la glosa habla de la reclamación, y la
reclamación es por ese servicio. Si la factura no nombra ninguno, o nombra
varios, la celda se queda para que el auditor la ponga. Todo lo completado queda
marcado en `REVISAR`.

---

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
   ADRES la regla se lee así: todo código escrito es un código SOAT que **sale
   de la propia BASE** —el que nombra esa glosa, o el único que nombran las
   otras glosas de su factura—. Se comprueba sobre el archivo terminado.
4. **El archivo lleva el 100% de los renglones**, para que los totales cuadren
   con lo que reportó el ADRES. Nunca se borran filas ni se cambian valores.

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
    --base   "D:\ADRES\BASE_PARA_GLOSAS_CODIFICADA.xlsx" ^
    --dgh    "D:\ADRES\SERVICIOS_FACTURADOS_DGH.xlsx" ^
    --saldos "D:\ADRES\SALDOS_ADRES_DGH.xlsx" ^
    --salida "D:\ADRES\OBJECIONES"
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
