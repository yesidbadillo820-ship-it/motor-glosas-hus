### Los GI y GR de noviembre: a su carpeta de Z: y al control del mes (11-11)

**Lo que pidió Yesid.** Subió el control del mes (`11_NOVIEMBRE.xlsx`) y la entrega
del día (`GLOSAS_Y_DEVOLUCIONES_11_NOVIEMBRE.xlsx`) y pidió dos cosas:
1. dejar las respuestas que ya tienen GI en la carpeta de noviembre de Z:, cada una
   en su entidad: «todo eso se le hizo gi y demas y necesito dejarlas en la ruta»
   `Z:\SERVIDOR GLOSAS\F\COMPARTIDA_GLOSAS\0-INFORMACION COORDINACION\0. GESTION ENTIDADES\2. TRAMITE DE GLOSAS\2026\RESPUESTA GLOSAS (GI-GR-DEV)\11. NOVIEMBRE\<ENTIDAD>`;
2. «llenar el archivo de 11 de noviembre colocandole este gi a las facturas que
   correspondan solo con las mias no mas no de los otros gestores».

Lo trabajó Claude solo, desde el chat (G-38). Es del frente de respuestas por
correo (OT-10).

**Lo que se encontró** (comprobado en los dos Excel y en la bitácora):
- Los consecutivos de Yesid de noviembre anotados en la bitácora son siete, con 49
  facturas: GR-33-2275 (SANITAS, ratificada), GR-33-2276 (UIS, ratificada),
  GI-33-5663 (CLINICA CHICAMOCHA), GI-33-5664 (SANITAS), GI-33-5665 y GI-33-5678
  (FAMISANAR) y GI-33-5679 (MUTUAL SER). No hay otros en la rama principal ni en
  las 40 ramas sin fusionar más recientes.
- **Ninguna de esas facturas está en el `11_NOVIEMBRE.xlsx`.** Se buscaron las 19
  que la bitácora nombra y las 2 de Chicamocha que se conocen, en las tres hojas.
  En ese archivo, las de YESID PEREZ son las 808 de COOSALUD de la entrega del
  11-11, sin GI. Los renglones de FAMISANAR y MUTUAL que trae son de KAREN ORTIZ y
  MARICELA ROJAS. *Es deducción de Claude, sin comprobar:* los renglones de las 49
  deben estar en el control de octubre, porque esas glosas se entregaron en
  octubre.
- En ese control nadie ha puesto GI en la hoja INICIAL. En RATIFICADA hay un
  renglón lleno (`GR-25-2289-2026`, fecha, «CORREO», «OK DGH») y en DEVOLUCIONES
  tres («PLATAFORMA»): ese es el modelo de cómo se llena.
- MUTUAL SER no tiene carpeta entre las 15 de noviembre que escribió Yesid.
- El 06-11 el GI-33-5679 (MUTUAL) no se había enviado: tenía entre corchetes el
  destino y quién firma. El GI-33-5678 se entregó como
  `RESPUESTA GLOSAS FAMISANAR GI-33-5678-2026.zip`, sin el nombre de quien firma.

**Lo que se entregó** (en el chat, no en el repositorio):
- `dejar_gi_noviembre_v2.py`, un programa que solo usa lo que trae Python. Se
  corre con la sesión normal, sin administrador:
  `cd C:\motor-glosas\repo` y
  `py "D:\USUARIO CARTERA\Downloads\dejar_gi_noviembre_v2.py"`.
  - Busca en Documentos, Descargas y el Escritorio las carpetas de los siete
    consecutivos, sueltas o dentro de un `.zip`.
  - Mira cómo está noviembre en Z: y decide dónde va cada una. Si la entidad usa
    «GLOSA RESPUESTA RATIFICADA» o «RESPUESTA GLOSA INICIAL», la pone ahí; si no
    lo dice noviembre, mira los meses anteriores. Para MUTUAL SER propone crear
    la carpeta con el nombre que tuvo el mes anterior.
  - Sin `--copiar` no copia nada: deja `PLAN E INVENTARIO.txt` y
    `PARA SUBIR AL CHAT.zip` en `D:\USUARIO CARTERA\Documents\GI NOVIEMBRE 11-11-2026\`.
    El ZIP trae también una copia de los Excel de control de los meses, leída de
    Z: sin tocarlos.
  - Con `--copiar` solo agrega: no borra ni reemplaza nada en Z:, no escribe por
    fuera de noviembre y vuelve a leer de Z: cada archivo para comprobar que
    quedó igual al del PC.
  - Si de un consecutivo hay copias distintas (las versiones v4 y v5 del ZIP del
    03-11, por ejemplo), no escoge: propone la más nueva y espera
    `--la-mas-nueva` o `--usar` (G-13).
  - No copia las carpetas «NO VA A Z», el LEEME ni el borrador del correo.
  - Avisa si un oficio en Word trae datos entre corchetes.
- La primera versión (`dejar_gi_noviembre.py`) se mandó unos minutos antes y se
  reemplazó: no encontraba un ZIP llamado como el consecutivo.

**Cómo se probó.** Con un PC y un Z: de ensayo, 22 situaciones, todas bien:
- el piloto no toca nada;
- nunca se toca el PC ni nada de Z: por fuera de noviembre;
- un archivo que ya está en Z: no se reemplaza, aunque esté distinto;
- dos oficios del mismo tamaño y distinto contenido se ven como distintos (la
  primera prueba mostró que no, y se corrigió comparando el contenido);
- una copia que se corta no deja un archivo a medias;
- dos carpetas de la misma entidad, el consecutivo ya puesto en otro sitio y una
  ruta demasiado larga se avisan y no se adivinan.

No se ha corrido en el PC real: falta el piloto de Yesid (mandamiento 12).

**Para la segunda parte** quedó listo, en el chat, el llenador del control. Se
probó sobre el `11_NOVIEMBRE.xlsx` real con un mapa de prueba: de 30.228 celdas
cambian solo las pedidas. Sigue DS-21: no toca el original, deja `_GI.xlsx` y
`_GI_CONTROL.xlsx`, no escribe sobre una celda que ya trae algo y no pone fecha
ni medio de notificación sin evidencia (G-48).

#### PENDIENTE

- Que Yesid corra el piloto y suba `PARA SUBIR AL CHAT.zip`. Con eso se sabe en
  cuál control están las 49 facturas y se saca la lista de las 30 de Chicamocha
  (de los nombres de SOPORTES).
- Llenar el control con el consecutivo, solo en esas facturas, y devolverle la
  copia con su control celda por celda. El control de Z: lo comparten los demás
  gestores: no se reemplaza; él pasa las celdas.
- La fecha y el medio de notificación de cada consecutivo: solo con el
  comprobante del envío.
- El GI-33-5679 de MUTUAL: saber si ya se terminó y se envió.
- Las 808 de COOSALUD del 11-11 no tienen GI: es el trabajo nuevo, y el número lo
  da Yesid (CO-31).
- Lo de la batería masiva sigue como estaba: falta la tanda 4 y las respuestas a
  P-185, P-186 y P-71.

#### LO QUE SIGUE

1. Piloto en el PC (no copia nada) y subir el ZIP.
2. Revisar el plan. Si está bien, la misma línea con `--copiar` (y
   `--la-mas-nueva` si las propuestas son las buenas).
3. Llenar el control y entregarle la copia.
4. Si este trabajo se repite cada mes, proponerle a Yesid volver el programa un
   bot del repositorio, con sus pruebas. Hoy vive solo en el chat.

#### CHANGELOG

- Sin cambios de código en el repositorio.
- `docs/DECISIONES_DEL_AUDITOR.md`: nota del 11-11 en OT-10 con la ruta real de
  las respuestas y la regla del control («solo con las mias»).
- Entregables en el chat, que no van al repositorio: `dejar_gi_noviembre_v2.py`.
