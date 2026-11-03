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

#### PENDIENTE
- Cargar las 303 de Socorro (piloto 34449830 primero) y verificarlas.
- Las pantallas del cargue y de la verificación de lo que el informe todavía
  da como subido sin confirmar.

#### LO QUE SIGUE
- Cruzar los `PENDIENTES_30OCT.xlsx`, cuando lleguen, con todo lo recibido.
