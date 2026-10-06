### SIIFA — Guane: 91 respuestas cargadas, y 6 renglones que siguen pendientes (06-10)

**Lo que llegó:** `NUEVO_GUANE_15SEP.xlsx`, con la respuesta de la clínica a
93 renglones. Los 93 seguían sin responder en SIIFA el 30-09: son 92 glosas de
Salud Mía y 1 devolución de EPS SURA.

**Cómo se armó `CARGAR_GUANE_06OCT.xlsx`:** el código sale del texto de la
clínica.

| Texto de la clínica | Código | Renglones | Valor |
|---|---|---|---|
| «NO SE ACEPTA», glosa | RE9602 | 59 | $1.053.868 |
| «NO SE ACEPTA», devolución | RE9601 | 1 | $267.347 |
| «SE ACEPTA MVC», sin valor | RE9702 | 24 | $14.438 |
| «SE ACEPTA MVC POR $X», con X menor que la glosa | RE9801 (aceptación parcial) | 7 | $15.071 |

Dos renglones quedaron aparte, en la hoja REVISAR, porque el texto no deja
claro qué código lleva:
- **GUAN30764:** «acepta $4.180» sobre una glosa de $4.137, más de lo glosado.
- **GUAN31772:** «se acepta una consulta…» sobre una glosa de $90.607, sin
  decir si es toda la glosa o solo una parte.

**El cargue (06-10):** 90 OK y 1 «ya tiene registro previo». Ese uno es la
devolución GUAN30253, que es la primera fila del archivo. Casi seguro entró
en el piloto, pero no llegó la pantalla del piloto para confirmarlo.
Quedaron en SIIFA **91 respuestas por $1.350.724**. Se entregó el Word
`CARGUE_SIIFA_GUANE_06OCT.docx`.

#### PENDIENTE
- Los 2 renglones de REVISAR: el auditor decide el código.
- 4 glosas de Salud Mía que no venían en el archivo de la clínica:
  GUAN31580 (3 glosas) y GUAN31524 (1 glosa), por $1.843.
- En total le quedan a Guane 6 renglones por $96.587.

#### LO QUE SIGUE
- Cuando la clínica responda esos 6 renglones, armar el cargue.

#### CHANGELOG
