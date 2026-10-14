### Memoria: la hoja de Cartera va primero y no se inventan reglas del auditor (14-10)

Yesid lo pidió así: «DEJAR TODO ESTO EN LA MEMORIA Y A LA PROXIMA QUE PIDA UN
TRABAJO NO SE VUELVA A REPETIR ESTO». Habla de lo del 13-10: el paquete
COOSALUD del 09-10 se contestó en VCO con RE9901, cuando según su hoja de
Cartera GLOSAS_Y_DEVOLUCIONES todo era RE9502.

**Lo que ya estaba guardado** (PR #951, fusionado el 14-10):
- CO-04: la extemporaneidad sale de la hoja de Cartera, con la radicación del
  hospital y los días hasta la recepción, tal cual. Nunca sale de la
  radicación del portal VCO.
- Los dos bots (el consolidado de VCO y el MASIVO de DGH) cuentan con la hoja
  si se les da con `--glosas-y-devoluciones`.

**Lo que se agregó hoy, para que no se repita:**
- **La receta de cada paquete (CO-01) pide la hoja al empezar.** Sin la hoja
  GLOSAS_Y_DEVOLUCIONES no se entrega la planilla de VCO. Si no vino con el
  paquete, se pide en una línea al principio, no al final.
- **El consolidado lo avisa en el resumen final (LISTO)**, que es donde se lee:
  - sin la hoja: «RESPUESTAS SIN LA HOJA DE CARTERA… NO entregue la planilla
    de VCO así»;
  - si la hoja no trae alguna factura del paquete, dice cuáles se contaron con
    la radicación de VCO.
- **CO-06 (planilla de VCO):** si el LISTO trae ese aviso, la planilla no se
  entrega. Además, el bot de VCO no cambia lo que ya está RESPONDIDA.
- **La causa de fondo:** la regla equivocada la escribió Claude el 09-10 y la
  anotó como si fuera de Yesid. Ahora está prohibido en tres sitios:
  - en `CLAUDE.md`, que leen todos los chats;
  - en la regla 8 de cómo se anota una decisión;
  - en G-35, «Lo que nunca se hace».

  Lo que deduce Claude se marca «lo propuso Claude», o queda pendiente hasta
  que él lo confirme. Quedó también como el punto 14 de «Lo que más le ha
  molestado».

#### PENDIENTE

- Sigue igual que en la nota del 13-10 (`bitacora/2026-10-13_1742_…`):
  - VCO con la planilla RE9502 (piloto HUS349193 y 4 ventanas);
  - el MASIVO v2 al Ing. Nelson;
  - el LOTE 03 (falta `BASE_DGH_12_FACTURAS.xlsx`);
  - la radicación del hospital de las 20 facturas que no están en la hoja;
  - P-58: lo que ya quedó RESPONDIDA en VCO.

#### LO QUE SIGUE

- En el próximo paquete de COOSALUD, lo primero es pedir o encontrar la hoja
  GLOSAS_Y_DEVOLUCIONES del día, y consolidar con ella.

#### CHANGELOG

- `tools/consolidar_coosalud.py`: aviso al final del LISTO cuando falta la
  hoja de Cartera o cuando hay facturas del paquete que no están en ella.
- `tests/test_tools/test_coosalud_reubicar_y_cupos.py`: prueba
  `test_el_resumen_grita_si_falta_la_hoja_de_cartera`, con 3 casos.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - punto 14 de «Lo que más le ha molestado»;
  - regla 8 de cómo se anota;
  - CO-01 y CO-06;
  - G-35.
- `CLAUDE.md`: la regla de qué entra como decisión del auditor.
