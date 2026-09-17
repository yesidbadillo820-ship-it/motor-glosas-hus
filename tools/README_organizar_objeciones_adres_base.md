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

La BASE **no trae columna de servicio**. El servicio viene metido en el texto
de la observación:

    4302- La reclamación presenta mayor valor en consulta
    -Procedimientos-39145-Consulta de urgencias. . POR VALOR $100
                     ╰──┬──╯ ╰────────┬────────╯
                   código SOAT    descripción

El bot lo rescata de ahí y con eso **cruza contra el export del DGH de ESA
factura**, con el motor de puntaje común (`tools/_cruce_dgh.py`): el nombre
único manda, el valor ayuda a desempatar, y si varios servicios de la factura
empatan y el nombre no desempata, **no se adivina**: la celda queda vacía y el
renglón va a `REVISAR`.

**El código SOAT del texto NO se escribe en `SLNSERPRO`.** `39145` y `21102`
son del tarifario del SOAT, no de DGH: escribirlos sería inventar un código que
no existe en la factura. Sirven de pista para el cruce y nada más.

**Una glosa que no nombra ningún servicio no cruza.** Las causales de la
reclamación completa vienen así, sin código ni nombre:

    2103- Existe inconsistencia entre el formulario de reclamación
    y los soportes -Reclamacion--. . POR VALOR $71.500

Ahí lo único que quedaría para cruzar es el valor, y por ahí se cuela el error:
en el lote del 17-09 la factura `HUS0000464331` tenía un solo servicio por el
mismo monto de la glosa, así que cruzar por valor le ponía ese código a una
glosa que habla del formulario, y la factura quedaba objetada **dos veces sobre
el mismo renglón**. Sin servicio nombrado, celda vacía.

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
3. **`SLNSERPRO`: prohibido inventar códigos.** Todo código escrito existe en el
   export del DGH de esa factura.
4. **El archivo lleva el 100% de los renglones**, para que los totales cuadren
   con lo que reportó el ADRES. Los que no cruzaron van con `SLNSERPRO` vacío
   para completarlos a mano; nunca se borran filas.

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

**Antes del cargue masivo, el piloto de UNA factura** — y complete a mano los
`SLNSERPRO` vacíos con la hoja `REVISAR`: DGH no acepta esa celda en blanco.

---

## 8) Lo que se vio en el lote del 17-09-2026

42 glosas, 28 facturas, **$147.000**. Casi todo son diferencias de cien pesos
(«mayor valor en consulta», «mayor valor en ayuda diagnóstica»).

- **19 renglones** de «Consulta de urgencias» cruzaron contra
  `890793 CONSULTA DE URGENCIAS, POR ESPECIALISTA…` — el nombre del ADRES es el
  principio del de DGH.
- **21 renglones** de ayuda diagnóstica traen como nombre la **lista de partes
  del cuerpo** del tarifario SOAT («Brazo, pierna, rodilla, fémur, hombro,
  omoplato»). Eso no es el nombre de un servicio, es una enumeración: cuando la
  factura tiene más de una radiografía de la lista, el nombre no desempata y la
  celda queda vacía. Las que cruzaron lo hicieron en confianza **BAJA** y están
  todas en `REVISAR`.
- **`HUS0000464331`**: $143.000 glosados contra $71.500 de saldo. Dos glosas
  `SO6101` por $71.500 cada una sobre una factura con **un solo servicio** de
  $71.500. El aviso de saldo lo marcó.
