### Dispensario: acta 910, las notas siguen sin CUV (09-11)

Yesid pidió armar las carpetas, tipificar los nombres y subir al SIMED las
notas 337389, 337442, 337443, 337384 y 337388 (las cinco de octubre del acta
910). Antes de subir se volvió a correr `tools/notas_acta_dispensario.py`,
que es el que arma y tipifica, pero solo lo que tiene el CUV bueno.

**Resultado: 0 de 6 listas. No se subió nada, y no se armó ninguna carpeta.**

- Las cinco de octubre siguen **CUV_RECHAZADO** con RVG01 «Execution Timeout
  Expired»: la misma falla del validador del 30-10, no un error del RIPS
  (DS-24). Hay que volver a pedirle a SISTEMAS que las revalide, sin corregir
  nada.
- La **306287** (la 248222 de abril, HUS0000486731) sigue **SIN_RIPS**, y el
  acta dice que ese valor ya se aceptó en el trámite inicial N° 165334 del
  20-04-2026. Sigue pendiente que Yesid decida si va.

**Por qué no se armaron las carpetas «para adelantar»:** cuando SISTEMAS
revalide, el share tendrá un ResultadosDoker nuevo, con el CUV bueno. Una
carpeta armada hoy llevaría el CUV rechazado, y ese es justo el archivo que el
SIMED acepta y deja mal radicado (DS-23).

**Rutas reales** (para no volver a buscarlas):
- Carpeta del acta: `D:\USUARIO CARTERA\Documents\DISPENSARIO_ACTA_910\`
  (`NOTAS\` y `PDF_NC\`).
- El acta: `D:\USUARIO CARTERA\Downloads\ACTA Nº 910 ESE HUS-DISPENSARIO BGA.xlsx (NUMERO DE NOTA).xlsx`.
  Lleva «.xlsx» dos veces y una «º»: se busca con
  `Get-ChildItem "D:\USUARIO CARTERA\Downloads" -Filter "ACTA*910*DISPENSARIO*.xlsx"`.

#### PENDIENTE

- Que SISTEMAS revalide las 337384, 337388, 337389, 337442 y 337443. Se le
  dio a Yesid el correo y el comando para ver la fecha de la última
  validación de cada una.
- La 306287: decide Yesid si va en «Facturas Conciliadas» o si ya quedó con
  el trámite de abril.

#### LO QUE SIGUE

- Cuando SISTEMAS avise, el mismo comando del robot. Con las notas en LISTA:
  el piloto con la 337442 (la de menor valor, $443.987) en «Facturas
  Conciliadas», con `--con-cabeza`, `--reporte` y `--evidencias-dir`; luego
  las demás con la lista, nunca con `--todas`.
