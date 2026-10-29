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

**No es solo verse distinto: es otro esquema de trabajo.** Yesid, 29-10-2026, sobre la bandeja de la maqueta: «no es solo rediseño visual […] esto es un esquema totalmente diferente mas completo ya que trae hasta el nombre del usuario el tipo de procedimiento y hasta el pdf de soporte para volver a subirlo a la entidad». La bandeja de la maqueta trae, en una sola pantalla:
- a la izquierda, la lista de glosas con factura, radicado, entidad y su NIT, paciente, servicio, código y valor;
- a la derecha:
  - la ficha del caso: paciente, documento, entidad, procedimiento y fecha de la glosa;
  - lo facturado y lo glosado;
  - el motivo de la entidad, entre comillas;
  - el escrito ya armado, con sus normas;
  - el PDF del soporte, para verlo, bajarlo y volver a subirlo al portal de la entidad.

**Lo que el motor ya guarda de cada glosa (`GlosaRecord`):**
- la factura y el radicado;
- la entidad, el paciente y el código;
- lo objetado y lo aceptado;
- el estado y el escrito;
- los días que quedan y el vencimiento;
- el responsable y el gestor;
- la confianza;
- las fechas de radicación, recepción y entrega;
- la decisión de la entidad y lo recuperado.

Los servicios de cada glosa, con su CUPS y su descripción, están en la tabla de conceptos.

**Lo que habría que agregar:**
- lo facturado, si no viene en la glosa;
- una ruta que entregue el PDF del soporte que el índice encontró en Y:, con su archivo y su página, para verlo y bajarlo. Hoy solo se bajan los soportes subidos a una mesa (`conciliacion.py`). Debe ser solo de lectura, y solo dentro de la carpeta de soportes.

En lugar de la «probabilidad de éxito» inventada, la maqueta puede mostrar el LISTO o NO LISTO del motor, con sus motivos y su confianza.

**Prompts para Google Stitch.** Yesid pidió cómo pedirle a Stitch un diseño «mil veces premium». Claude escribió `docs/PROMPTS_STITCH_REDISENO.md`, con un prompt para el sistema de diseño y nueve para las pantallas, todos con las reglas del motor:
- sin sellos;
- sin porcentajes de éxito;
- códigos de la Res. 2284;
- pesos y fechas en el formato del motor.

**Lo que salió de Stitch (29-10).** Yesid subió el zip con las 10 pantallas. Quedaron en `docs/diseno_stitch_2026-10-29/` (con su README), así que no hay que volver a pedirlas.
- **Cumplen lo pedido:**
  - sin sellos ni porcentajes de éxito;
  - el rol lo da la cuenta;
  - los códigos son de la Res. 2284.
- **La bandeja** trae todo lo que pidió Yesid:
  - la ficha;
  - el motivo de la entidad;
  - el NO LISTO con sus motivos y lo que hay que completar;
  - las normas verificadas;
  - el escrito;
  - los soportes con su archivo, su página, Ver y Descargar.
- **El calendario** tiene los mismos tipos de mesa del Excel. Cada mesa tiene su enlace de Teams, y hay una lista de mesas sin acta.
- **Lo que no se toma como cierto:**
  - unas frases legales de ejemplo («Acuerdo 256 de 2001 derogado por la Res. 2284», «cobro ejecutivo según Ley 1438», «Dec. 4747 art. 14»);
  - «canal cifrado TLS 1.3»;
  - «hash SHA-256 verificado»;
  - funciones que el motor no tiene, como «auto-vincular soporte».

#### PENDIENTE
- Que Yesid diga si arranca el plan, y en qué chat. Claude le dio el costo estimado; un chat nuevo sale más barato.

#### LO QUE SIGUE
- El plan de trabajo:
  - armazón `/v2` e Inicio;
  - calendario, con la tabla de mesas y la carga de las 145 del Excel, donde lo dudoso se marca para revisar;
  - bandeja;
  - las demás pantallas.
