### MASIVO de trámites COOSALUD del 09-10: todas extemporáneas, y la regla bien guardada (13-10)

Yesid mandó el export de SEGUIMIENTO de DGH (`RECEPCIONES_DE_OBJECIONES.xlsx`)
para sacar el MASIVO de trámites del paquete COOSALUD del 09-10.

**Lo que pasó, en orden:**
1. **El bot de trámites no servía así.**
   - Contaba la extemporaneidad con la FechaObjecion de DGH, que es la fecha
     del cargue.
   - Sacaba del archivo las facturas a tiempo con calidad.
   - Dejaba 499 facturas por archivo.
   
   Se rehízo con la cuenta del consolidado de VCO, que da todas a tiempo
   (RE9901). Ese primer MASIVO se le entregó, pero **no se manda**.
2. Yesid dijo que todas eran extemporáneas. Se le preguntó desde qué fecha se
   contaban. Contestó primero «desde la fecha de la factura», y en seguida vio
   el problema: en VCO ya se habían subido respuestas normales (RE9901).
3. **Mandó su hoja de control `GLOSAS_Y_DEVOLUCIONES_13_OCTUBRE.xlsx`.** Su
   hoja INICIAL trae la FECHA RADICACION del hospital y los DIAS RADICACION VS
   RECEPCION.
   - En 147 de las 379 facturas la radicación es de 2025, y en VCO dice
     septiembre de 2026, que es la fecha del cargue en el portal.
   - Con su columna de días, **las 379 pasan de 20 días hábiles (de 25 a 380)**.
   - Su reclamo: «ESTO YA LO SABIAS… GUARDA ESTO EN TU MEMORIA… DEBEN IR TODAS
     CON LA RESPUESTA RE9502».
4. **La causa:** la regla que estaba en el registro (CO-04 del 09-10, «contar
   con la radicación de VCO y la fecha de cada glosa») la escribió Claude, no
   él. Con esa regla el paquete se contestó en VCO con RE9901. Ahora el
   registro dice lo que él dijo, y la regla vieja pasó a «Ya no se hace».

**Lo que se entregó:**
- **MASIVO de trámites (versión 2):**
  - 379 facturas, 37.536 ítems, $3.624.811.501;
  - **todos RE9502**, aceptado en 0, incluida la calidad;
  - cada texto lleva los días y la radicación de su factura según la hoja;
  - va con el correo para el Ing. Nelson y su LEEME;
  - un verificador aparte del bot lo revisó fila por fila, sin errores.
- **VCO, planilla con RE9502:**
  - 379 facturas y 48.027 glosas, con 4 listas y los comandos (piloto
    HUS349193);
  - ojo: el bot de VCO se salta las glosas que ya están RESPONDIDA. Solo
    alcanza lo que sigue abierto, como la calidad de las 79 facturas que
    quedó para las médicas. Cambiar lo ya contestado depende del portal
    (P-58).
- **Cuántas facturas mandó (lo preguntó):** 399. Pasaron a DGH 379. Quedaron
  por fuera 20:
  - 12 sin base de DGH: es el LOTE 03, y falta que suba
    `BASE_DGH_12_FACTURAS.xlsx`;
  - 8 con saldo $0 en DGH, que no reciben objeción.

**Revisión en contra del bot** (un workflow de 23 agentes). No cambió nada del
MASIVO entregado: con la hoja, los 37.536 conceptos amarran con sus glosas.
Sí se arregló lo que encontró:
- el concepto de otra recepción ya no se lleva la respuesta del paquete; va a
  NO_VAN;
- la glosa sin fecha va al REVISAR;
- una re-corrida ya no duplica columnas;
- el TXT de calidad se puede guardar en ANSI;
- el formulario web ya no pisa el tope de 400;
- la prueba de la ventana que no se cierra quedó como estaba antes.

#### PENDIENTE

- **Que Yesid mande el MASIVO v2 al Ing. Nelson** (el correo va listo).
- **VCO:** correr el piloto y las 4 ventanas con la planilla RE9502, y mandar
  los CSV.
  - Decidir qué se hace con lo que ya quedó RESPONDIDA con RE9901 (P-58).
  - Las 20 facturas que no están en la hoja necesitan su fecha de radicación
    del hospital.
- **LOTE 03 en DGH:** subir `BASE_DGH_12_FACTURAS.xlsx` y el export de la
  HUS0000356346.
- **Del 09-10 siguen abiertos:** el LOTE 02 de OBJECIONES (P-40) y las
  observaciones de 4.848 caracteres (P-14).
- **Latente, sin caso real:** si DGH corta unas Observaciones, el amarre usa
  las glosas que sí se leen. Con la hoja de Cartera da igual, porque toda la
  factura tiene la misma cuenta.

#### LO QUE SIGUE

- Con cada paquete nuevo de COOSALUD, pedir la hoja GLOSAS_Y_DEVOLUCIONES del
  día si no vino, y correr el consolidado con `--glosas-y-devoluciones`. Así
  VCO y DGH salen con la misma cuenta desde el principio.
- Armar el LOTE 03 en cuanto llegue la base.

#### CHANGELOG

- `tools/respuesta_tramites_dgh.py`:
  - la respuesta de cada glosa se calcula con
    `consolidar_coosalud.generar_respuestas_glosas`
    (`respuestas_por_factura`);
  - `cargar_glosas_fuentes` / `leer_glosas_archivo` leen las glosas de
    `--carpeta` y `--radicaciones`;
  - `respuesta_concepto` amarra por la línea de Observaciones (`_plano`,
    `SIN_AMARRE`);
  - `--glosas-y-devoluciones` (la hoja de Cartera manda) y `--texto-calidad`
    (`leer_texto_auditor`, UTF-8/ANSI);
  - se quitó la pasada 2; `MAX_FACTURAS_LOTE = 400`;
  - REVISAR xlsx con las hojas REVISAR y NO_VAN_EN_EL_MASIVO;
  - salta las anuladas;
  - avisa las celdas de más de 32.767 caracteres;
  - en una re-corrida, las 4 columnas se comparan sin el espacio del final.
- `tools/consolidar_coosalud.py`:
  - `leer_hoja_control`;
  - `generar_respuestas_glosas(..., control)`;
  - `--glosas-y-devoluciones`, y aviso cuando falta.
- `app/services/bots_hus.py` (ficha `dgh-tramites`):
  - sugerido 400;
  - campos `glosas_y_devoluciones` y `texto_calidad`;
  - descripción corregida.
- Pruebas:
  - `tests/test_tools/test_respuesta_tramites_fecha_de_cada_glosa.py`, nueva,
    con 26 casos; 18 de los primeros 20 fallan con el bot anterior;
  - `test_los_bots_no_se_cierran_sin_avisar.py`: la fuente trae glosas.
- Documentación:
  - `docs/DECISIONES_DEL_AUDITOR.md`: CO-04 nuevo, CO-25 nuevo, G-01, «Ya no
    se hace», P-58 y sección 6;
  - `docs/CONTEXTO_COOSALUD.md`;
  - `docs/ENTREGA_MODULO_COOSALUD.md` §3.5;
  - `tools/README_consolidar_coosalud.md`.
