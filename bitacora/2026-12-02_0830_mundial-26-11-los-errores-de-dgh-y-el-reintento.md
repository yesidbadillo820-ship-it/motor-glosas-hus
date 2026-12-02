### MUNDIAL 26-11: los errores de DGH y el reintento (02-12)

Yesid subió a DGH el OBJECIONES de MUNDIAL del 26-11 (`OBJECIONES_2.xlsx`).
Era el que se le entregó el 01-12, con los 15 servicios que faltaban llenos
por él. DGH lo devolvió con `ERRORES_1.xlsx`: 32 renglones con «la cuenta por
cobrar no tiene asociado el servicio». Como DGH no guarda nada si hay errores,
se arma otra vez el archivo completo (DGH-01).

- **Los 15 servicios que llenó Yesid pasaron todos.**
- **El código SOAT funciona en MUNDIAL.** DGH lo aceptó en 96 renglones (38
  códigos distintos) y lo rechazó en uno solo: la glucosa 19490. Era lo que
  faltaba confirmar en P-124.
- **28 rechazos son de las dos facturas «MED»** (27 en la HUS0000584292 y 1 en
  la HUS0000576100), en códigos que Claude había tomado de otras facturas del
  export.
  - La cuenta de DGH sí tiene los códigos reales, y aceptó 13 de los de
    Claude.
  - Pero en 11 productos la variante no era la de esa cuenta: dipirona,
    diclofenaco, paracetamol, solución salina de 500 y de 250, jeringas de 10
    y de 20, enoxaparina, metoclopramida, extensión de anestesia y el clavo de
    Kirschner.
  - El export no dice cuál es la buena: el código sale de DGH.
- **4 rechazos eran celdas que había puesto el bot**, no Yesid. Se
  corrigieron con el servicio de esa misma factura que tiene el mismo nombre y
  el mismo valor en el export:
  - el oxígeno, V03AN01;
  - los electrodos, FMQ0952;
  - la glucosa y unos «otros conceptos» de $5.800, la glucometría 903883.
- **Se entregó el reintento:** `OBJECIONES_SEGUROS MUNDIAL_26112026.xlsx`
  sobre el `OBJECIONES_2` de Yesid. Tiene 240 renglones y $25.949.602, y solo
  cambian esas 32 celdas de SLNSERPRO: 4 corregidas y 28 vacías y en
  amarillo.
  - El CRUCE trae la hoja FALTAN, con los 11 productos, sus filas y el código
    que DGH rechazó, y la hoja LO QUE SE CAMBIO.
  - Las fechas siguen en 26/11/2026, como en su archivo.

#### PENDIENTE

- Los 11 productos de las celdas amarillas necesitan el código que tiene DGH
  en esa cuenta. Yesid los llena en el archivo, o los manda y se le arma el
  archivo final.
- El paracetamol: el 20025495-3 que pasó en la fila 174 es el mismo producto,
  pero la factura trae 13 unidades ($336.700). Con la fila 174 ($187.200) y
  los 5 renglones de la 584292 ($310.800) se pasaría del tope. Hay que mirar
  en DGH cuánto tiene ese código en esa cuenta.
- Los 4 defectos del bot al completar (oxígeno, electrodos, glucosa SOAT y
  «otros conceptos») quedan por arreglar en `organizar_objeciones_mundial.py`,
  con prueba, cuando Yesid lo autorice.
- El bot sigue poniendo MED en las facturas «MED» (P-124). No se le enseña a
  homologarlas con otras facturas: el cargue mostró que la variante no se
  adivina.

#### LO QUE SIGUE

- Con los códigos de Yesid, llenar las 28 celdas y entregar el archivo
  completo para subir.
