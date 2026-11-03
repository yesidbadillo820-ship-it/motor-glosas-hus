### SIIFA Socorro — el cargue de las 303 glosas nuevas de SANITAS, y el informe de las tres clínicas (03-11)

**Lo que pidió el auditor:** «llego este de socorro para cargar y de paso
verificar si estan en los informes de word que le pedi». Mandó
`NUEVO_SIFA_SOCORRO_27OCT.xlsx`. La hoja PENDIENTES se armó el 27-10 desde
`informe_PENDIENTES_22A27OCT.xlsx`, y trae las respuestas escritas por la
clínica.

**Lo que trae:**
- 303 glosas de SANITAS, por $7.190.224 en 107 facturas.
- Todas «NO SE ACEPTA», con RE9901 y el texto de la clínica.
- SANITAS las formuló del 22 al 26-10 y las subió a SIIFA del 23 al 27-10.

**¿Estaban en el informe?** No. El informe de las clínicas contaba los dos
archivos anteriores de Socorro, el del 13-10 y el del 22-10. Esos solo traen
glosas subidas a SIIFA hasta el 22-10, y las 303 se subieron del 23 al 27-10.
En SIIFA la fecha del reporte no cambia, así que una glosa reportada el 23-10
no puede estar en un archivo del 22-10. Ya no están en la carpeta del chat los
números de las glosas de los archivos anteriores; lo que prueba que no se
repiten son las fechas.

**El archivo**, `CARGAR_SOCORRO_03NOV.xlsx`, no va al repositorio; queda en la
carpeta de trabajo del chat.
- La hoja RESPUESTAS trae las 303, con el piloto 34449830 (DHMB1216269,
  TA0801, $135.700) en la primera fila.
- Se revisó con `revisar()` y no quedó nada por fuera.
- Se comparó con el archivo de la clínica: código, factura y texto iguales en
  las 303.
- Avisos, que se cargan tal cual: 10 glosas que no son de tarifa (CO2301 y
  FA2006) llevan el texto de tarifas, y 15 dicen «SE ADJUNTA SOPORTE», aunque
  el bot no adjunta nada.
- Vencen del 17 al 19-11.

**El informe de las tres clínicas** se sumó con las 303:

| | Antes | Ahora |
|---|---|---|
| Subido | 3.549 | 3.852 |
| Valor | $174.661.089 + las 3 de Girón | $181.851.313 + las 3 de Girón |
| Después del corte del 23-10 | 74 | 377 |
| Trabajado por archivo | 6.657 | 6.960 |
| Glosas distintas | 4.650 | 4.953 |

**El informe con el valor a cobrar (03-11).** El auditor mandó una copia del
informe que él había recortado, y pidió: «sacame el informe con estas nuevas
entonces y valores y previos sabiendo que el item se cobra a 20 pesos y vamos
a cobrar los 3.852». Se entregó
`INFORME_CARGUES_SIIFA_Y_COBRO_OCTUBRE_2026.docx`, con el membrete de SINAC y
8 páginas. Tiene una sección nueva, «Valor a cobrar»:

| Clínica | Ítems | Valor a cobrar |
|---|---|---|
| Socorro | 3.715 | $74.300 |
| Guane | 126 | $2.520 |
| Girón | 11 | $220 |
| **Total** | **3.852** | **$77.040** |

- **Lo previo:** 3.475 ítems ($69.500) ya iban en la cuenta de octubre del 23-10.
  El informe dice que esta lo reemplaza y que no se presentan las dos.
- **Lo nuevo desde el 23-10:** 377 ítems ($7.540).
- **617 ya iban en la cuenta de septiembre** (91 de Guane y 526 de Socorro).
  Van también aquí por decisión del auditor del 23-10, y el informe lo dice.
- **Las 377 nuevas se cobran sin verificación.** El informe también lo dice.

La copia del auditor traía cambios que no se pasaron, porque no cuadran con
los datos:
- en Guane, «29 + 60» glosas de EPS SURA, cuando el archivo trae 29;
- en el cargue del 06-10, «93 glosas», cuando son 92 glosas y 1 devolución;
- se quitaban la nota de que las 222 de SANITAS son las mismas en los dos
  archivos de Socorro y la columna de lo revisado otra vez.

**El mismo informe con el formato del auditor (03-11).** Pidió: «damelo como
el que le subi que eran como 6 mil y algo». Se entregó
`INFORME_SIIFA_OCTUBRE_2026_POR_ARCHIVO_Y_COBRO.docx`, de 5 páginas, con el
orden de su copia:
1. la tabla de los ítems revisados por archivo, que ahora incluye el archivo
   de Socorro del 27-10 y suma 6.960;
2. el detalle de cada archivo;
3. el valor a cobrar: 3.852 ítems a $20, que da $77.040, con los previos (3.475)
   y los nuevos (377) de cada clínica, y el valor de las glosas subidas.

En la sección del cobro se explica que de los 6.960 revisados se cobran los
3.852 subidos y por qué los otros 3.108 no se cobran.

Como en su copia, el informe ya no trae las secciones de lo pendiente ni de
cómo se comprobó, ni la columna de lo revisado otra vez. Sí se mantuvieron,
porque así son los datos:
- las 29 de SURA de Guane (no «29 + 60»);
- las 92 glosas y 1 devolución del 06-10;
- la nota de que las 222 de SANITAS son las mismas en los dos archivos.

#### PENDIENTE
- Cargar las 303 de Socorro (piloto 34449830 primero) y verificarlas.
- Las pantallas del cargue y de la verificación de lo que el informe todavía
  da como subido sin confirmar.

#### LO QUE SIGUE
- Cruzar los `PENDIENTES_30OCT.xlsx`, cuando lleguen, con todo lo recibido.
