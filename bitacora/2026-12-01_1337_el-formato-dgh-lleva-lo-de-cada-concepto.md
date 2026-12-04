### El Formato DGH lleva lo de cada concepto, y avisa los renglones sin Oid (01-12)

**01-12-2026, 13:28.** Yesid corrió el autodespliegue y mandó la foto de «Historial» y
el Excel del «📥 Formato DGH» de lo respondido hoy: «asi sale el excel». Bajó en
segundos y ya no trae las copias ocultas (el arreglo del #1355). Tiene 43 renglones de
11 facturas, todos con FECHA DE CARGUE 01/12/2026.

**Lo que no cuadraba, comprobado renglón por renglón** (el Excel no queda en el
repositorio: trae datos reales).
1. **HUS0000577180 (SALUD MIA), CL0701, Oid 1604677.** El texto dice «ESE HUS ACEPTA
   GLOSA $ 12.940 HEPARINA…», pero el renglón lleva RE9901 y VALOR ACEPTADO 0. En DGH
   habría quedado como no aceptada.
   - Ese concepto se contestó en «Analizar» con RE9801 y $ 12.940, y así lo dice su PDF.
   - La causa: el Formato DGH le ponía a cada concepto el código y lo aceptado de la
     glosa entera.
2. **Cuatro renglones sin el Oid de DGH, que DGH no puede cargar (CO-26).**
   - Dos del Dispensario sin factura (TA5701 y TA0901, RE9502).
   - Uno de FAMISANAR con la factura escrita «hus» ($ 2.749.680), cuyo texto nombra la
     HUS0000580245.
   - La HUS0000578040, con «SIN DEFINIR» en la entidad.

   Son glosas que se crearon en «Analizar glosa» sin quedar unidas a un concepto del
   libro.
3. **HUS0000577048 (PPL), CL0101.** El texto de la médica dice que el tratamiento
   «inició el 29/11/2026» y terminó «el 06 de octubre»: una de las dos fechas está mal.
   Ese texto ya se subió a SIAIS. Se le avisó a Yesid.

**Lo que se hizo.**
- **Cada concepto contestado en «Analizar» lleva su escrito, su código y lo
  aceptado**, como el PDF radicable, el robot de los portales y el MASIVO del Ing.
  Usa la misma pieza de ellos (`escritos_de_los_renglones`).
  - El escrito de ese concepto se limpia con la glosa que lo contestó. Antes, si la
    glosa del libro había entrado ratificada, su texto fijo tapaba la respuesta del
    concepto (lo vio Claude en el código al hacer el masivo).
  - La glosa con el escrito de la factura sigue como antes.
- **Las glosas con renglones sin Oid se cuentan.** Al bajar el Excel, un aviso dice de
  qué facturas son. El renglón sigue en el archivo: no se borra nada (lo propuso Claude,
  como el aviso de las instrucciones del 19-11). DGH no lo puede cargar, así que se
  quita antes de subirlo. Para el Ing., el archivo es el de «⬇ MASIVO para el Ing.»,
  que ya los deja por fuera.
- Dos pruebas de antes tenían conceptos con escrito propio y sin la hora de la
  respuesta. «Analizar» siempre guarda las dos cosas juntas, así que se les puso la
  hora. Sin ella, manda el escrito de la glosa, como en el PDF.

**La batería local** (`bash scripts/verificar.sh`, Python 3.11.18, sobre la base b624fac6)
salió **VERDE**: 35.148 pruebas pasan, 59 saltadas y 0 fallas, más las 347 del juego
dorado. Antes, las 4.610 pruebas relacionadas pasaron sin fallas.

#### PENDIENTE
- **Yesid:** fusionar el PR y correr `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (PowerShell normal, sin administrador, sin bots corriendo).
- **El caso real (mandamiento 12):** volver a bajar el Formato DGH de hoy y mirar la
  HUS0000577180, CL0701. Debe salir con RE9801 y $ 12.940.
- **Las cuatro glosas sin Oid:**
  - la de factura «hus», corregirla a HUS0000580245;
  - las dos del Dispensario sin factura y la HUS0000578040 «SIN DEFINIR», unirlas a su
    glosa del libro o cerrarlas.
- **La fecha imposible del texto de la médica** en la HUS0000577048 (CL0101): que la
  médica la corrija en su trámite de DGH.
- **Lo aceptado de la glosa entera** sigue repetido en cada concepto cuando el escrito
  es el de la factura y acepta plata. Desde MG-25 el motor no propone aceptar, así que
  hoy no pasa. Si llega a pasar, el masivo ya lo deja en el REVISAR.

#### LO QUE SIGUE
- Los pendientes del 01-12: el caso real del MASIVO, P-276 y P-273.

#### CHANGELOG
- `app/services/exportar_dgh.py`:
  - `generar_filas_dgh` toma lo de cada concepto con
    `respuesta_del_concepto.escritos_de_los_renglones`, y las glosas que lo contestaron
    se cargan en pocas consultas;
  - nuevo `glosa_para_limpiar` (salió de `masivo_del_ing`);
  - nuevo parámetro `sin_oid` en `generar_filas_dgh` y `generar_excel_dgh`.
- `app/services/masivo_del_ing.py`: usa `exportar_dgh.glosa_para_limpiar`.
- `app/api/routers/exportar.py`: `X-Glosas-Sin-Oid` y `X-Facturas-Sin-Oid`.
- `static/index.html`: el aviso de los renglones sin Oid al bajar el Formato DGH.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: la fila del botón.
- Pruebas:
  - nuevas, en `tests/test_services/test_formato_dgh_por_concepto.py` (7);
  - con la hora de la respuesta, en `test_formato_dgh_de_hoy_y_sin_copias.py` y
    `test_la_marca_sin_fecha_no_llega_al_dgh.py`.
