### Informe consolidado de seguimientos de SIIFA (sep-oct, Clínica Girón) (22-10, OpenCode)

**Qué se pidió:** que en la carpeta `D:\USUARIO CARTERA\Documents\SIIFA\GIRON` había
muchos archivos sueltos y que se necesitaba **uno solo** con todo consolidado, con
los seguimientos de septiembre y octubre de 2026 y su resumen.

**Qué se entregó:** un solo archivo,
`D:\USUARIO CARTERA\Documents\SIIFA\GIRON\SEP_OCT_GIRON_22OCT.xlsx`, con tres
hojas:

- **SEP_OCT**: los 77 renglones, con las 25 columnas del seguimiento de SIIFA.
- **RESUMEN**: totales por mes, por tipo, con/sin respuesta y por EPS.
- **LEEME**: qué es, de dónde salió y cómo se rehace.

**Los números (y de dónde sale cada uno):**

| Concepto | Renglones | Valor |
|---|---|---|
| Septiembre 2026 (fecha_reporte) | 64 | $3.562.662 |
| Octubre 2026 (fecha_reporte) | 13 | $580.039 |
| **Total sep-oct** | **77** | **$4.142.701** |
| GLOSA | 75 | $3.828.912 |
| DEVOLUCIÓN | 2 | $313.789 |
| Con respuesta del HUS | 47 | $2.737.390 |
| Sin respuesta | 30 | $1.405.311 |

Por EPS: SEGUROS DE VIDA SURAMERICANA 8 / $2.197.092 · FUNDACION SALUD MIA 30 /
$1.063.622 · EPS SURAMERICANA 9 / $396.639 · FAMISANAR 25 / $356.570 ·
ASOCIACION INDIGENA DEL CAUCA 5 / $128.778. Las cifras salen de la hoja RESUMEN
del propio archivo.

**Cómo se armó (y por qué no se pudo a la antigua):**

1. **Los filtros de fecha de SIIFA no sirven.** El portal filtra por fecha de
   creación, no por la de reporte. Bajando «solo septiembre» trajo 6 renglones
   cuando hay 64; «solo octubre» trajo 1 a 4. Ahí no hay nada que arreglar:
   es el servidor del Ministerio.
2. **La descarga completa se cae.** Con 50 y con 200 registros por página dio
   `The read operation timed out` (3 intentos) y el modo mes por mes devolvió
   «página 1 vacía» en los 13 meses seguidos. Se cortó a las 13:34 con permiso
   de Yesid.
3. **Solución:** se juntaron los **16 informes de seguimientos** que ya había en
   la carpeta (`informe*.xlsx`, los que traen hoja SEGUIMIENTOS), quitando los
   repetidos por `id_seguimiento_factura_glosa` con el archivo más reciente
   mandando en cada ID, y **después** se filtró por `fecha_reporte` entre
   2026-09-01 y 2026-10-31.
4. **Script:** `D:\USUARIO CARTERA\Documents\SIIFA\GIRON\consolidar_giron.py`
   (fuera del repositorio, como se pidió). Para rehacerlo: `py consolidar_giron.py`.

**Comprobaciones que se hicieron antes de entregar:**

- El consolidado da **1.313 renglones únicos = el total exacto del portal**
  (1.313 en el `--diagnostico` del 21-10). O sea, no falta nada.
- Septiembre sale **igual que en `informe_COMPLETO_30SEP.xlsx`**: 64 renglones y
  $3.562.662, sin diferencias.
- Los 77 ID son todos distintos y **ninguno cae fuera del rango** de fechas;
  la fecha mínima es 2026-09-01 y la máxima 2026-10-12 (esa es la última fecha
  de reporte que existe en las fuentes; no hay nada después).
- Las 2 devoluciones (FE108237 y FE96275) no se repiten con ninguna glosa, así
  que los $4.142.701 no están inflados.

**Advertencia que se le deja a Yesid:** si algún día hace falta el universo
completo de Girón otra vez, hay que volver a bajar el informe completo cuando
SIIFA responda; hoy no pudo.

#### PENDIENTE

- La descarga completa de SIIFA (cualquier IPS) sigue sin poderse hacer con el
  servidor del Ministerio caído al paginar. No se probó con tanda más chica
  (p. ej. 10 o 25 por página) en corrida larga: solo se probaron 50, 200 y
  1.500.

#### LO QUE SIGUE

- Corroborar con Yesid si 77 renglones / $4.142.701 es lo que esperaba para
  sep-oct; si quiere, dejar el script como bot en `tools/` del repositorio
  (hoy solo vive en la carpeta de Girón).
- Cuando SIIFA vuelva a responder, bajar el informe completo de Girón y
  regenerar el consolidado con `py consolidar_giron.py` para confirmar que los
  1.313 siguen cuadrando.

#### CHANGELOG

- Sin cambios en el repositorio: solo esta bitácora.
- `consolidar_giron.py` vive en
  `D:\USUARIO CARTERA\Documents\SIIFA\GIRON\consolidar_giron.py`, fuera del
  repo (los archivos de esta tarea se dejan ahí por pedido de Yesid).
