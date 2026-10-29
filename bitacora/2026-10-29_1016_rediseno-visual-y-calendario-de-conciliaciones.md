### Rediseño visual de la página y calendario de conciliaciones: lo que Yesid trajo (29-10)

**El pedido.** Yesid subió `idea_para_mejorar_version.docx`, con 10 maquetas hechas en Google Stitch: ingreso, Inicio, bandeja de glosas con panel de detalle, pre-auditoría y RIPS, radicación y plazos, validador RIPS e informes. Frases suyas del 29-10-2026:
- «la idea no es solo colocar por colocar es el apartado visual todo como se ve […] la estructura es mas completa mas detallada trae todo y no deja nada»;
- sobre el calendario: «colocar un calendario en conciliaciones pero grande dinamico donde coloquen los datos de la conciliacion y hasta el link para no perder nada»;
- sobre la bandeja: «saca el concepto arma y de una vez deja el soporte listo para ver y descargar».

**Lo que propuso Claude (Yesid no lo ha aprobado):**
1. Rehacer el aspecto de toda la página como en las maquetas:
   - menú lateral y barra superior;
   - tarjetas con cifras;
   - tablas con etiquetas;
   - paneles de detalle.
2. Hacerlo en una página aparte (`/v2`), pantalla por pantalla, con fotos de antes y después. La página de hoy no se toca hasta que Yesid apruebe cada pantalla.
3. El orden:
   - armazón e Inicio;
   - bandeja con panel de detalle;
   - conciliaciones con calendario;
   - las demás pantallas.

**De las maquetas NO se copia** lo inventado:
- los sellos de SuperSalud y Minsalud;
- los porcentajes de éxito y de precisión;
- los códigos de la Res. 3047, que está derogada;
- los plazos atribuidos al Dec. 4747;
- «Firmar por lote», «Respuesta masiva con IA» y «Elevar a Supersalud»;
- el rol escogido al ingresar: el rol lo da la cuenta.

**El cronograma de hoy** (`CRONOGRAMA_DE_CONCILIACIONES_2026.xlsx`, subido por Yesid):
- **Forma.** Es un calendario de Excel con una hoja por mes. En cada día hay una línea por mesa, escrita a mano como «ENTIDAD - tipo - responsable».
- **Cuántas mesas.** Hay 145 de enero a octubre de 2026. Octubre tiene 1, y noviembre y diciembre están vacíos.
- **Tipos de mesa:**
  - glosas: 68;
  - SOAT: 17;
  - cartera: 15;
  - devoluciones: 8;
  - covid: 3;
  - circular 030: 1;
  - sin tipo escrito: 33.
- **Lo que no tiene ninguna:** hora, enlace, valor, estado ni acta. Eso es lo que hoy se pierde.
- **Cómo se lee:**
  - la fecha del lunes sale de una fórmula, y se lee con los valores guardados;
  - una celda no trae fecha;
  - hay un cuadro de «Notas» por mes.

**Cómo se arma el cronograma.** Yesid, 29-10-2026: «se van armando mes a mes cada vez que sale una concilicion no es como que se tenga toda la programacion a definida». Por eso octubre tiene una mesa y noviembre y diciembre ninguna. El calendario tiene que servir para agregar cada mesa cuando sale, no para planear el año.

**Lo que tiene el motor hoy.** La tabla de conciliaciones (`ConciliacionRecord`) va atada a UNA glosa y no tiene enlace. Hay una consulta de próximas audiencias (`app/api/routers/admin.py`), pero no hay calendario. Una mesa del cronograma es de una entidad y abarca muchas facturas: el calendario necesita su propia tabla de mesas, que después se pueda unir a sus glosas y a su acta.

#### PENDIENTE
- Que Yesid diga si arranca el plan, y en qué chat. Claude le dio el costo estimado; un chat nuevo sale más barato.

#### LO QUE SIGUE
- El plan de trabajo:
  - armazón `/v2` e Inicio;
  - calendario, con la tabla de mesas y la carga de las 145 del Excel, donde lo dudoso se marca para revisar;
  - bandeja;
  - las demás pantallas.
