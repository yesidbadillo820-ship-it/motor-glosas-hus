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

#### PENDIENTE
- Que Yesid corra el paso 1 y confirme los números antes de mover.
- Que confirme si las 29 facturas pagadas se quedan o se van.

#### LO QUE SIGUE
- Si quiere borrar del todo: el paso 3, después de revisar la carpeta.
