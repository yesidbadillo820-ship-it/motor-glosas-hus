### paquete 31142: solo las facturas del Excel (19-11)

**Qué pidió Yesid.** Pasó `RELACION_DE_FACTURAS_PAQUETE_31142.xlsx` y la
lista de archivos de `X:\SERVIDOR GLOSAS\F\SOPORTES PAQUETE 31142 -BRAYAN`:
«necesito que me elimine y solo me deje las que le paso del excel pero rapido».

**Lo que se encontró.**
- La carpeta tiene 2.083 archivos de 374 facturas (según la lista pegada).
- El Excel tiene dos hojas, sin facturas repetidas entre ellas:
  - «BASE TRABAJAR»: 197 facturas, todas con archivos en la carpeta;
  - «FACT.PAGADAS»: 30 facturas con glosa en $0. 29 tienen archivos y la
    HUS428892 no tiene ninguno.
- Otras 148 facturas de la carpeta no están en ninguna de las dos hojas.

**Lo que se hizo.** Se le dieron los comandos de PowerShell (sesión normal):
1. uno que solo cuenta;
2. uno que aparta lo que sobra en
   `X:\SERVIDOR GLOSAS\F\SOPORTES PAQUETE 31142 -BRAYAN - NO VAN 19-11-2026`,
   con la lista de lo apartado en CSV;
3. uno que borra esa carpeta para siempre, cuando él lo decida.

Con la lista pegada se quedan 1.176 archivos de 197 facturas y se apartan 907
de 177.
- *Lo propuso Claude:* quedarse con la hoja «BASE TRABAJAR», y dejar fuera las
  pagadas porque su glosa está en cero. Se le avisó en el chat; si las pagadas
  también van, se cambia la lista.
- *Lo propuso Claude:* apartar en vez de borrar de una vez, como en el paquete
  31112 (AD-24 y G-11). El borrado lo hace él con el paso 3.

**Lo que salió en el PC (19-11).** Yesid corrió los tres pasos:
- El paso 1 dio lo mismo que la lista pegada: 2.083 archivos; se quedan 1.176
  de 197 facturas; se apartan 907 de 177; 0 sin número de factura; 0 facturas
  del Excel sin archivos.
- El paso 2 dejó 1.176 en la carpeta y apartó 907.
- Después corrió el paso 3 y borró la carpeta «NO VAN 19-11-2026». Con eso se
  borraron también los archivos de las 29 facturas pagadas que tenían
  archivos. No contestó la pregunta de las pagadas: la dio por resuelta al
  borrar.
- En la carpeta del paquete quedan solo las 197 facturas de «BASE TRABAJAR».

En la misma ventana venía la salida de otro trabajo: el masivo COOSALUD de 25
facturas del 19-11. El bot decía que no encontró en Descargas el export de
seguimiento de DGH (hoja CRRPSEGUIMIENTORECEPCIONOBJECIO). Eso se sigue en su
propio chat.

#### PENDIENTE
- **Si el ADRES exige RIPS y CUV a todas las facturas.** De las 197 que
  quedaron, 40 no tienen RIPS (`_RIP.json`) y 68 no tienen CUV (`_CUV.json`).
  Se le dijo a Yesid en el chat el 19-11, cuando preguntó por qué quedaron
  1.176 archivos, y no contestó. Si los exige, Claude saca la lista de las
  incompletas. (Agregado el 04-12: esta nota decía «Nada de este frente».)
- Si alguna de las 29 pagadas hace falta, sus soportes hay que sacarlos de
  nuevo de donde se radicaron.

#### LO QUE SIGUE
- La respuesta de Yesid sobre los RIPS y CUV.
