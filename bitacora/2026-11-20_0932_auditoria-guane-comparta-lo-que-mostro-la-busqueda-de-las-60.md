### Auditoría Guane / Comparta: lo que mostró la búsqueda de las 609 (20-11)

**La corrida.** Yesid corrió `BUSCAR_PENDIENTES_AUDITORIA.cmd` en el PC el 20-11 a las
09:08, con el programa ya fusionado. Las copias del programa que guarda la corrida tienen la
misma huella que el código de la rama principal. Subió el resumen y la bitácora del caso.

**La respuesta a su pregunta: en las rutas que señaló no hay nada de las 609.**
- Las partes `SOPORTES.1` a `.5` traen 2.764 PDF, de enero de 2022. Son 2.763 de facturas
  de la demanda que ya tenían su PDF contado y 1 de un número que no está en la demanda.
- El «`D07_804006936_161171.pdf`» no es un PDF: es un ZIP, y Windows le esconde el `.zip`.
  Trae los 262 PDF que llegaron por el FTP, de noviembre de 2021: 260 de facturas de la
  demanda, 2 de números que no están en ella y 20 vacíos.
- Ninguno de esos archivos es de una de las 609: ni con su número, ni con otro nombre, ni en
  una carpeta de adentro.

**Lo que dejó la búsqueda** (preliminar):

| Lo que se halló | Facturas | En juego |
|---|---:|---:|
| Solo salen en listas (la resolución o los listados): no es un soporte | 602 | $224.503.432 |
| Su PDF está en la descarga del recurso (origen 1) | 2 | $1.938.250 |
| Su número sale en otro documento: abrir y revisar | 4 | $111.400 |
| Un PDF con un número casi igual: posible error al nombrarlo | 1 | $3.400 |
| **Total** | **609** | **$226.556.482** |

Se revisaron 31.038 nombres y 11.983 páginas con texto. Quedan 3.551 páginas sin texto, de
1.812 documentos, donde no se pudo buscar.

**Yesid preguntó: «es que tenemos alrededor de 3.000 facturas imposible que solo hubieramos
encontrado 200».** Mandó un pantallazo de la búsqueda de Windows en `SoportesDetalle`, con
3.028 elementos. Se le aclaró que sí se encontraron todas:
- el programa cuenta 3.026 PDF en `SoportesDetalle` (2.764 + 262). Los otros 2 elementos
  son el ZIP del 161171 y la carpeta donde se descomprimió;
- esos 3.026 PDF son de 2.744 facturas de la demanda, porque hay facturas en dos partes
  (`_1` y `_2`) y los del FTP repiten facturas de SOPORTES. Solo 3 llevan un número que no
  está en la demanda;
- de las 1.741 facturas con la 8.1, 1.132 tienen su PDF ahí. Las 609 son las que no.

**Por qué faltan, según los papeles del expediente.** Lo vio Claude en las cifras, y falta
comprobarlo archivo por archivo. La copia del CD que aportó la Clínica (023) trae 2.764 PDF,
tantos como SOPORTES.1 a .5, y por año casi cuadra:

| Año | Carpeta del CD | Facturas con PDF en la descarga de la acreencia | Facturas reclamadas |
|---|---:|---:|---:|
| 2019 | 520 | 519 | 622 |
| 2020 | 681 | 684 | 2.118 |
| 2021 | 1.563 | 1.541 | 1.655 |

Lo más probable es que SOPORTES.1 a .5 sea lo que traía el CD, y que el CD no llevara las 609.
De ellas, 470 son de 2020, y para ese año el CD traía 681 PDF y se reclaman 2.118 facturas.
Eso no prueba que no se atendieron ni que no tengan soportes (GC-06).

**Una cosa que no cuadró.** En el pantallazo de Yesid, todos los archivos de
`SoportesDetalle` tienen fecha de modificación 20-11-2026, 8:11 a. m. Parece que las partes se
descomprimieron dentro de la carpeta de la descarga original, y por eso las rutas que pasó no
llevan `.zip`.
- No cambia lo hecho, porque la base es del 19-11.
- Si se vuelve a correr el reconocimiento sobre el origen 2, esas copias se cuentan.
- La lectura de la etapa 5 abre los PDF dentro de los ZIP. Si alguno se movió o se borró al
  descomprimir, no lo encuentra.

**Una corrección.** La nota de las 08:31 calculó una hora y cuarto para
`LEER_SOPORTES_AUDITORIA.cmd --todas`, y era de más. Quedan a lo sumo unas 2.650 páginas sin
pasar por el OCR: las 3.551 sin texto, menos las 895 de la 8.1, que ya pasaron y siguen sin
texto. Al ritmo del 19-11 son unos 20 a 30 minutos.

#### PENDIENTE

- **Yesid:** abrir las 7 con pista ($2.053.050 en juego), en las hojas `Por_el_nombre`,
  `En_el_texto` y `Parecidos` del Excel `PENDIENTES_BUSQUEDA_20261120_090821.xlsx`.
- **La Clínica, por medio de Yesid o de la apoderada:** con la hoja `Pendientes`, hay que
  pedirle esto:
  - los soportes de las 609;
  - la constancia de cómo se radicaron ante Comparta, de 2019 a 2021;
  - lo que intentó subir por el FTP en septiembre de 2021.

  Lo que entregue se lee como origen 4.
- **Si Yesid quiere:** correr `LEER_SOPORTES_AUDITORIA.cmd --todas` (unos 20 a 30 minutos,
  sin internet ni IA) y otra vez la búsqueda. Antes se cuentan los ZIP de `SoportesDetalle`,
  que deben ser 6.
- **Lo propone Claude: buscar por paciente.** Si la Clínica entrega la lista factura →
  documento del paciente → fechas de atención, se busca si los soportes de alguna de las 609
  están en el PDF de otra factura del mismo paciente y de las mismas fechas. La lista se queda
  en el PC.
- **El informe ejecutivo:** el grupo D y la parte del CD cambian con esto. Claude ofreció
  actualizarlo.
- Lo de antes: el CD (P-230), la revisión a mano y el Anexo Técnico 5.

#### LO QUE SIGUE

Lo que escoja Yesid de estas tres cosas:
- el informe actualizado;
- el OCR de los PDF que faltan;
- la lista de la Clínica.

#### CHANGELOG

- `docs/AUDITORIA_GUANE_COMPARTA.md`:
  - el estado de la etapa 4;
  - la sección «Lo que mostró la búsqueda de las pendientes (20-11, 09:08)»;
  - las notas sobre el CD.
- `docs/DECISIONES_DEL_AUDITOR.md`: lo nuevo de la P-230.
- `bitacora/2026-11-20_0831_…`: el pendiente de correr la búsqueda queda hecho, y el cálculo
  de `--todas`, corregido.
