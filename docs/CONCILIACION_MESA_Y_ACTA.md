# Conciliación con la EPS: la mesa y el acta

Pestaña **Conciliación** del Motor de Glosas. Actualizado el 06-10-2026.

## Qué es

Es el camino para conciliar glosas con una entidad (EPS, ARL, Dispensario),
desde la hoja de trabajo hasta el acta firmada. Tiene tres pasos:

1. **Armar el acta.** Se sube la hoja de trabajo que el área le pide al
   ingeniero (o un acta ya empezada). Basta con ese solo archivo.
2. **Trabajar la mesa en pantalla.** Se va renglón por renglón con la
   entidad. Cada cambio se guarda solo, así que si se cierra el navegador la
   mesa queda donde iba.
3. **Descargar el acta** en Excel, en el formato oficial
   (`plantillas/ACTA_SINAC_2026.xlsx`), o **en PDF para firmar**, con la cara
   del acta N° 868.

## El formato del acta

Es el **MODELO_ACTA_2026** que pasó Yesid el 06-10-2026, guardado en `.xlsx`
como él lo pidió («que no sea en xlsm sino en xlsx»). Al guardarlo se le
quitaron tres cosas: el renglón de ejemplo (10.000 / 1.000 / 9.000), el «º»
suelto del pie y el 0 escrito a mano en el total de VALOR ACEPTA IPS. Todo lo
demás está igual: los logos, las 21 columnas, las fórmulas y las cuatro
firmas.

Una prueba (`tests/test_services/test_la_plantilla_del_acta_esta_en_blanco.py`)
impide subir una plantilla que traiga datos de otra mesa.

## De dónde sale cada columna del acta

| Columna del acta | De dónde sale |
|---|---|
| ITEM, NUMERO FACTURA, FECHA FACTURA, COD GLOSA, TIPIFICACION, VALOR FACTURA | La hoja del ingeniero |
| TIPO DE GLOSA (ADM - MIX - MED) | La hoja («TIPO GLOSA ADM-MIX-MED»). Si viene vacía, se deduce de la tipificación; la pertinencia la decide el médico |
| DESCRIPCION GLOSA | La hoja: «MOTIVO GLOSA INICIAL», y si no viene, «CONCEPTO DE GLOSA INICIAL» |
| VALOR GLOSA INICIAL | La hoja: «VALOR DE LA GLOSA INICIAL» |
| VALOR ACEPTADO EN GLOSA INICIAL | La hoja: «VALOR ACEPTADO EN TRAMITE INICIAL» |
| VALOR PENDIENTE POR CONCILIAR | Glosa inicial − aceptado en trámite. Es lo que entra a la mesa |
| VALOR ACEPTA IPS, VALOR LEVANTA ENTIDAD | Lo que se escribe en la mesa |
| VALOR RATIFICADO | Fórmula del modelo: pendiente por conciliar − acepta − levanta |
| DESCRIPCION DE CONCILIACION | Lo que se escribe en la mesa |
| OBSERVACION NOTA CREDITO | El texto de la conciliación, solo cuando el hospital acepta algo (como en el acta N° 868) |
| ABOGADO ASIGNADO | La hoja: «ABOGADO ASIGNADO (ACTUALIZADO)» |
| CENTRO DE COSTO, CUENTA CONTABLE | El DGH que guarda el motor y el catálogo de contabilidad. Si no se sabe, se escribe **N/A** (no se inventa) |
| VALOR REFACTURAR | Lo que se escribe en la mesa |

La **ENTIDAD** y el **NIT** de la hoja llenan el encabezado del acta cuando
el auditor no los escribió en la pantalla. Lo que se escribe en la pantalla
manda sobre lo que trae la hoja.

**La hoja solo se lee en sus hojas visibles.** La plantilla del ingeniero
llegó con hojas ocultas que tenían glosas reales de Nueva EPS. Leerlas habría
abierto una mesa con las glosas de otra entidad.

## Reglas de la mesa

- **Los datos del acta** (NIT, razón social, número de acta, fecha y
  periodo) se escriben en la mesa, en «Datos del acta», también después de
  abrirla. Lo que falte sale en ámbar, y antes de descargar el Excel o el
  PDF el motor avisa qué casillas saldrán en blanco. Pasó con el acta 14
  (06-10-2026): la hoja de S.O.S. no trae esos datos y no había dónde
  escribirlos.
- **El ratificado se calcula solo.** En la mesa solo se escriben *Acepta IPS*
  y *Levanta EPS*; lo que queda es el ratificado. El botón «Ratifica todo»
  sigue existiendo.
- **Un renglón está «sin decidir»** mientras no tenga nada aceptado, nada
  levantado y ningún texto. En el Excel, la fórmula del modelo muestra esos
  renglones como ratificados enteros. Por eso, al cerrar la mesa, el motor
  avisa cuántos quedan sin decidir. En la hoja REVISION del Excel optimizado
  ese valor va aparte, como pendiente.
- **El filtro** que está encima de la tabla deja ver una factura a la vez,
  buscar por código o servicio, y mostrar solo lo que falta decidir. Solo
  esconde renglones en la pantalla: no cambia nada de lo guardado.
- **Las firmas** se escriben debajo de la tabla. Son cuatro: técnico de
  glosas y auditor médico (arriba, como en la 868) y dos por la entidad
  (abajo). Si nadie de la entidad firma, el acta impresa termina en las
  firmas del hospital. Los nombres de quienes ya han firmado se pueden
  escoger de una lista.
- **La sugerencia del motor** (aceptar o no) es solo eso, una sugerencia con
  sus razones. Quien decide es el gestor.
- **Ver los soportes ahí mismo.** En el panel «Gestionar», cada soporte de
  la factura tiene un botón «👁 Ver» que lo abre en un visor grande, sin
  salir de la mesa:
  - los PDF y las imágenes se ven en pantalla;
  - los JSON y XML se ven como texto ordenado;
  - los ZIP se descargan;
  - con las flechas se pasa al siguiente y con Esc se cierra.

  Usa la ruta `/soportes-auto/archivo`. Esa ruta solo sirve archivos que el
  índice conoce para **esa** factura, y cada apertura queda en la auditoría,
  porque es historia clínica. Lo que se sube en la mesa también se ve
  desde ahí.

## El Excel que sale

- Tiene el tamaño exacto del acta, sin filas vacías, con la fila TOTAL y las
  sumas en el encabezado.
- **Se abre al 75 %.** El modelo traía 40 % y todo se veía diminuto (acta 11,
  06-10-2026).
- Quedan fijas las filas de los títulos y las columnas hasta la factura, y
  la fecha va como día/mes/año.
- **Cada renglón tiene el alto que pide su texto** («que todo se pueda ver
  bien», 06-10-2026). Si un texto no cabe ni en el renglón más alto que
  permite Excel (409 puntos), la letra de esa celda baja, hasta un mínimo
  de 8.
- **Excel no debe pedir «recuperar contenido».** Pasaba en todas las actas
  descargadas desde el 06-10. La causa era que, al quitar los paneles
  inmovilizados del modelo viejo, quedaba una selección apuntando a un panel
  que ya no existía. Hoy, antes de guardar, `sin_selecciones_huerfanas()`
  revisa todas las hojas, y la prueba `TestElActaNoSaleReparada` lo
  comprueba sin necesidad de Excel.

## El PDF para firmar

Tiene la cara del acta N° 868:
- los dos logos del modelo;
- el título en la franja azul;
- el encabezado con NIT, razón social, fecha, número de acta, periodo,
  cantidad de facturas y los cinco valores;
- la tabla de 21 columnas, con los títulos repetidos en cada hoja;
- la fila TOTAL, las observaciones y el mérito ejecutivo;
- las firmas, con la entidad de cada una encima.

**Se arma leyendo el mismo Excel del acta**, así que los dos traen siempre
las mismas cifras.

En la 868 el texto largo se cortaba en la celda; en este PDF se ve
completo. Las columnas de texto se reparten el ancho según cuánto trae cada
una, y un renglón más alto que una hoja se parte en dos. Sale de la mesa
(«Descargar acta en PDF») y de «Acta de la mesa (Excel)» («Acta firmable
(PDF)»).

## Dónde está el código

- `app/services/acta_conciliacion_armar.py`: lee la hoja y escribe el acta
  sobre el modelo.
- `app/services/acta_conciliacion_excel.py`: lee un acta, la revisa y la
  optimiza.
- `app/services/mesa_conciliacion.py`: la mesa (guardar, ratificado
  automático, firmas, `a_pdf`).
- `app/services/acta_conciliacion_pdf.py`: el PDF con la cara del acta 868.
- `app/api/routers/conciliacion.py`: las rutas `/conciliaciones/mesa/…` y
  `/conciliaciones/acta-excel/…`.
- `static/index.html`: la pantalla (busque `mesaPintar` y `mesaVisorMostrar`).

## Lo que falta

- Probar con una **hoja del ingeniero ya llena**: la que llegó venía vacía.
