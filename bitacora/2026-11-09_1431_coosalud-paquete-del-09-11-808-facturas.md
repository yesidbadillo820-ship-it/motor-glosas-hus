### COOSALUD: paquete del 09-11-2026, 808 facturas (09-11)

Yesid subió `COOSALUD_9-11-2026.zip`, con dos carpetas de ZIP del portal VCO:
- «COOSALUD», con 457 facturas;
- «COOSALUD 2», con 351 facturas.

Los ZIP se llaman igual en las dos carpetas («COOSALUD 1.zip»…), pero no se
pisan: el organizador las ordena todas por número. Pidió trabajarlo sin agentes,
como dice G-38.

**Lo que trae:**
- 808 facturas, ninguna repetida, que quedan en 3 lotes de DGH: 300, 300 y 208.
- 36.732 glosas, con un valor glosado de $2.839.277.702 según las cabeceras de
  las facturas.
- Por tipo de glosa:
  - TARIFAS: 34.505;
  - FACTURACION: 1.046;
  - AUTORIZACION: 697;
  - CALIDAD: 261;
  - SOPORTES: 221;
  - COBERTURA: 2.
- Las glosas son del 04-10 al 04-11-2026; casi todas del 19 y el 20-10.
- Llegaron por fin las 3 que faltaban del LOTE 05: la HUS357770, la HUS364022 y
  la HUS364044.

**Plazos (CO-03), al 09-11:**
- **7 vencidas desde el 26-10**, con glosa del 04-10, por $154.562.514:
  - las 3 del LOTE 05;
  - la HUS549807, la HUS549859, la HUS549872 y la HUS554482.
- **488 vencen el 10-11**, por $1.746.749.239.
- **288 vencen el 11-11**, por $923.387.957.
- 25 vencen del 13 al 24-11.

**Lo que se le pidió al empezar (CO-01):**
- la hoja de Cartera GLOSAS_Y_DEVOLUCIONES que traiga estas facturas (CO-04).
  Con la radicación de VCO todas darían a tiempo (17 días hábiles como máximo),
  pero las 3 de 2025 están radicadas en VCO el 18-09-2026;
- la base de DGH, con `filtrar_base_dgh.py --buscar` y el TXT de las 808.

Se le entregó `PLAZOS COOSALUD 09-11-2026.xlsx` y `FACTURAS_808_PARA_BASE_DGH.txt`.

**La base de DGH (09-11, tarde).** Yesid corrió `filtrar_base_dgh.py --buscar`
y encontró 9 de las 808:
- las 3 del LOTE 05, en DGReport2025coosalud;
- la HUS423676;
- 5 en el DGReport del 15-09.

Las otras 799 (de la HUS558914 a la HUS571439, facturadas del 03-09 al
02-10-2026) no están en ninguna base del PC. Suman $2.678.917.122 glosados. Los
archivos «10-OCTUBRE … SERVICIOS FACTURADOS DGH» sí llegan a la HUS576013, pero
no traen la columna de código de servicio (SLNSERPRO_SERVICIO), así que no
sirven para el OBJECIONES.

**Lo que reclamó Yesid:** «porque no me esta sacando lo que me sacaba antes…
detalle de glosas la glosa masivos objecciones… desde cuando se pidio que se
trabajara de otra forma». Nadie cambió la forma de trabajar.
- **Lo que fue error de Claude:** el consolidado ya había sacado todo, pero en
  la primera respuesta solo se le mandaron los plazos y los pedidos, y no los
  consolidados de GLOSAS, DETALLE y FACTURAS, que no dependen de nada (CO-01:
  «lo demás se entrega igual»). Se le mandaron después, en
  `CONSOLIDADOS COOSALUD 09-11-2026.zip`.
- **Lo que sí espera, por dos reglas que él mismo pidió después de dos
  errores:**
  - la planilla de VCO espera la hoja de Cartera (CO-04, desde el 13-10, por
    el RE9901 que debió ser RE9502);
  - los OBJECIONES esperan la base de DGH (CO-16, desde el 22-09, por los
    1.124 renglones que DGH rechazó).

#### PENDIENTE

- La hoja GLOSAS_Y_DEVOLUCIONES de esta recepción. Con ella salen la planilla
  de VCO, las listas de 4 ventanas, el piloto, los SOPORTES y el Excel de
  CALIDAD.
- La base de DGH de las 799 que faltan: bajar de DGH el reporte SERVICIOS
  FACTURADOS de COOSALUD (el mismo del DGReport del 15-09, con
  SLNSERPRO_SERVICIO), con las facturas del 03-09 al 02-10-2026. Después hay
  que volver a correr el `--buscar`. Con ella salen los OBJECIONES de los 3
  lotes.

#### LO QUE SIGUE

- Apenas llegue la hoja: correr el consolidado con `--glosas-y-devoluciones` y
  entregar la planilla de VCO primero, porque 488 facturas vencen el 10-11.
