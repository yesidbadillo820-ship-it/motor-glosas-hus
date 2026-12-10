### Auditoría Guane–Comparta: el informe ejecutivo, versión 5 (10-12)

Yesid preguntó qué cambió de la auditoría de la vez pasada (19 y 20-11) a esta (9 y
10-12). Pidió la versión 5 del informe («si hazlo») y precisó: «hazme un informe mas
completo pero mas corto y que se entienda super bien osea que todo este muy bien explicado
con todo lo que se encontro y se evidencio».

**Se le entregó** `INFORME_EJECUTIVO_AUDITORIA_COMPARTA_20261210_v5.docx`. Va sin el
membrete de SINAC (GC-09), en Bookman y en hoja carta. Se guarda en
`D:\AUDITORIA_GUANE_COMPARTA_2026\11_INFORMES_CONSOLIDADOS\`, junto a las versiones 1 a 4,
sin reemplazarlas. No está en el repositorio porque trae las cifras del caso, y su programa
tampoco, por la misma razón. En la vista previa del contenedor ocupa 5 páginas; la versión
4 pasaba de 11. En Word, con la Bookman de verdad, puede correrse un poco.

**Cómo quedó, en 10 partes y un anexo:**
1. Lo esencial, en una caja de 7 puntos.
2. La plata, por separado: lo reclamado ($585.828.601) es lo que no tiene la 8.1
   ($238.075.202) más lo que sí la tiene ($347.753.399).
3. Lo que pasó, en orden, de 2019 a hoy.
4. Cómo se hizo.
5. Lo que se encontró, con lo nuevo marcado «Nuevo»:
   - el archivo de la Clínica;
   - los sellos;
   - el libro de conciliación.
6. Qué se puede salvar, grupo por grupo.
7. Lo que puede hacer perder plata.
8. El plan, en orden.
9. Las preguntas para la apoderada.
10. Lo que el informe no dice.

El anexo A dice de dónde sale cada cifra.

**Lo nuevo frente a la versión 4:**
- **El archivo de facturación de la Clínica (09-12).** Tiene PDF de 1.650 de las 1.741
  facturas. De las 1.344 que hay que buscar:
  - trae soportes de la atención en 127 ($20.509.607);
  - trae solo la factura en 1.038.

  Como el archivo es de 2026, no prueba qué se envió en 2021 (GC-07), y los grupos A a D
  no cambian.
- **Los sellos de recibido (10-12).** 336 de las 1.741 muestran un sello con fecha
  ($83.835.005): 173 con el nombre de Comparta y 163 sin el nombre. Pero las fechas casi
  nunca coinciden con la hoja ESCANER de la Clínica: de 830 facturas que se pueden
  comparar, solo 62. Hasta aclararlo, ni el sello ni el registro se usan como prueba de la
  fecha.
- **El libro de conciliación de la Clínica**, con lo que no cuadra:
  - 36 facturas del expediente ejecutivo no están en la acreencia;
  - hay 36 diferencias entre el recurso y el expediente;
  - 121 datos de la hoja ESCANER están por corregir.
- **El plan empieza** por revisar a mano las 127 y por aclarar la fecha de radicación.

**Lo que se corrigió al revisar cada cifra contra su fuente**, antes de entregarlo:
- Las 36 del recurso contra el expediente son 36 **diferencias** en las mismas 54 facturas
  de cápita, no 36 facturas.
- La hoja `Archivo_de_la_Clinica` del Excel de las glosadas no trae «primero las 127».
  Trae primero **todas** las que tienen soportes en ese archivo, también las del grupo A.
  Las 127 son las de los grupos B, C y D (columna «grupo»). La nota del 09-12 dice «están
  primero»: se lee con esa precisión.
- El sello «posible» es una palabra de recibido con una fecha cerca, pero sin el nombre de
  Comparta. Por eso el informe no lo llama sello de radicación a secas.
- Las 29 fechas del registro de la Clínica se contaron de nuevo con la copia del libro:
  3.606 renglones con fecha.
  - 28 de esas fechas van del 01-02-2019 al 15-07-2021.
  - La otra es el 10-03-2023, en 2 renglones.
- Las demás cifras salen de los resúmenes que subió Yesid y de esta guía. Las sumas se
  comprobaron:
  - los grupos dan 1.741 y $325.304.839;
  - lo que hay que buscar da 1.344 y $298.296.348;
  - los sellos dan 4.395 y 1.741.

#### PENDIENTE

- Poner en la portada del Word quién lo prepara y para quién: quedaron `[nombre]` y
  `[destinatario]`.
- Lo mismo que antes, y el informe lo dice en su plan:
  - revisar a mano las 127;
  - aclarar la fecha de los sellos: mirar 2 o 3 sellos del lote del 13-05-2021 y correr el
    diagnóstico del #1498;
  - conseguir el CD (P-230) y compararlo con la descarga;
  - pedir a la Clínica la lista factura → paciente → fechas de atención;
  - corregir el libro de conciliación con la Clínica.

#### LO QUE SIGUE

- Cuando corra el diagnóstico de las fechas (#1498), sacar la versión 6 si cambia lo de
  la radicación. Lo demás del informe se queda igual.

#### CHANGELOG

- Sin cambios de código. El informe se armó con un programa en la carpeta temporal de la
  sesión (docx de Node), que no va al repositorio porque trae las cifras del caso.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: el párrafo de la versión 5, en «El informe ejecutivo
  preliminar».
