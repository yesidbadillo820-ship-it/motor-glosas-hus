### COOSALUD: paquete del 09-10 (399 facturas) y la extemporaneidad que se contaba mal (09-10)

**El pedido.** Yesid trajo `COOSALUD_2.zip`, con 4 zips del portal VCO
adentro, y pidió «hacerle todo como siempre».

**Qué trae el paquete:**
- 399 facturas, 48.801 glosas y $4.109.912.113 glosados.
- Glosas con fecha del 12-09 al 07-10-2026.
- Facturas radicadas del 01-09 al 30-09-2026. De ellas, 119 son de 2025 y se
  re-radicaron; las otras 280 son de 2026.
- Por tipo de glosa: 42.606 de tarifas, 2.243 de facturación, 1.975 de
  autorización, 986 de cobertura, 603 de soportes y 388 de calidad.

**Lo que no cuadraba, y se arregló.** La primera corrida del consolidado marcó
**37.054 glosas como extemporáneas (RE9502)**. Salía así porque el bot no
contaba los días hábiles hasta la fecha de cada glosa: los contaba hasta el
`--fecha`, el día en que se trabaja el paquete (09-10).
- Contando hasta la fecha que trae cada glosa del portal (`fecha_glosa`), no
  es extemporánea **ninguna**. Todas llegaron entre 2 y 18 días hábiles
  después de la radicación.
- En los paquetes anteriores no se notaba, porque se trabajaban a los pocos
  días de llegar.
- Contestar con RE9502 una glosa que llegó a tiempo deja sin defensa de fondo
  la glosa entera.
- Ahora el consolidado usa la fecha de cada glosa para la extemporaneidad y
  para el vencimiento del hospital. El `--fecha` solo se usa con la glosa que
  no trae fecha, y el consolidado avisa cuántas fueron. La fecha de las
  OBJECIONES de DGH (CDFECDOC y CROFECOBJ) no cambia.

**Los plazos (lo urgente).** El hospital tiene 15 días hábiles desde cada
glosa para responder. Por factura, según la glosa que vence primero:

| Grupo | Facturas | Glosas | Valor | Vence |
|---|---|---|---|---|
| Ya vencidas | 228 | 37.046 | $2.914.303.724 | 02-10 (glosas del 12 y 13-09) |
| Vencen hoy | 36 | 4.843 | $507.381.280 | 09-10 |
| Vencen el martes | 120 | 6.742 | $664.392.807 | 13-10 (el 12-10 es festivo) |
| Vencen después | 15 | 170 | $23.834.303 | del 14-10 en adelante |

Qué efecto tiene contestar tarde las vencidas lo decide el auditor. El portal
recibió respuestas tardías el 07-10 (HUS0000545287).

**Lo que se le entregó al auditor** (no va al repositorio: trae datos de
pacientes):
- **La planilla de VCO**, `RESPUESTAS GLOSAS COOSALUD 09-10-2026.xlsx`: los
  dos lotes en una sola hoja BASE. Cada glosa va con RE9901 y el texto del
  área según su tipo, y las 388 de calidad van en blanco para las médicas.
  - Se comprobó glosa por glosa contra los archivos del portal: las 48.801,
    ninguna repetida ni de más.
  - El lector del bot de VCO la lee completa: 399 facturas y 48.413 glosas
    para contestar, en 643 grupos (54 de soportes).
- **Las listas para correr 4 ventanas a la vez**, como el 22-07 y el 25-08:
  - el piloto, HUS349873 (2 glosas, vence hoy);
  - las que vencen hoy;
  - las que vencen el martes;
  - las vencidas, partidas en dos mitades parejas;
  - las que vencen después;
  - las 54 facturas con glosa de soportes, para revisar sus PDF en el índice.
- **`CALIDAD PARA AUDITORIA MEDICA COOSALUD 09-10-2026.xlsx`**: 388 glosas de
  83 facturas, $138.844.231. La primera vence el 14-10.
- **`FACTURAS_399_PARA_BASE_DGH.txt`** y el comando para recortar la base de
  DGH.
- **Un LEEME** con los plazos, los comandos de cada ventana y qué esperar.

**La revisión independiente (09-10, de 11:15 a 11:40).** La hicieron 4
revisores por separado: el código, los plazos y festivos, los datos y las
listas, y la compatibilidad con los bots. Cada hallazgo serio lo revisó otro
que intentó refutarlo. Fueron 9 agentes.
- **Lo que quedó confirmado:**
  - la planilla, glosa por glosa: 0 diferencias;
  - los 18 festivos de 2026, derivados aparte de la Ley 51 de 1983;
  - los vencimientos de las 48.801 glosas;
  - las listas: reparten las 399 facturas sin repetidas ni faltantes, con
    las cifras del LEEME;
  - que el lector del bot de VCO lee todo.
- **Correcciones al LEEME, ya entregadas:**
  - las listas 3a y 3b no están vencidas del todo. Tienen 33.409 glosas
    vencidas ($2.498.505.453) y 3.637 todavía en plazo ($415.798.271, en 118
    facturas; vencen del 13 al 21-10). Por eso se corren también hoy;
  - 4 facturas de la lista 4 solo tienen calidad y salen SOLO_CALIDAD, no
    OK_CALIDAD_ABIERTA: HUS349193, HUS543701, HUS547055 y HUS550287;
  - 20 de las que tienen calidad tienen también soportes: si les falta el
    PDF, salen PENDIENTE_PDX.
- **Segundo arreglo del consolidado, en un PR aparte.** Si el portal trae la
  columna `fecha_glosa` y una celda viene vacía o no se puede leer, esa glosa
  ya **no** cuenta hasta el `--fecha`.
  - Se contesta de fondo (RE9901 y el texto de su tipo) y nunca como
    extemporánea, porque sin fecha no se puede afirmar. Va con EXTEMPORANEA =
    SIN FECHA, y el aviso nombra las facturas.
  - La primera versión la dejaba en blanco «para revisar». Una revisión
    aparte (5 agentes) demostró que así el bot de VCO la ignora:
    - una factura con todas sus fechas ilegibles desaparecía de la corrida;
    - una con calidad salía SOLO_CALIDAD, con su glosa de cartera sin
      contestar.

    Hay una prueba que pasa la planilla por el lector del bot. El lector de fechas acepta también
  `2026-09-20T12:07:14`, `20/09/2026 12:07 p. m.`, `2026/09/20` y el número
  de serie de Excel. En este paquete no hubo ninguna celda así: el paquete
  vuelto a consolidar sale idéntico a la planilla entregada.
- **Lo que queda por decidir para DGH (alta).** Las OBJECIONES llevan el
  `--fecha` en CROFECOBJ, y en DGH esa fecha queda como FechaObjecion.
  - El bot de los trámites (`tools/respuesta_tramites_dgh.py`) cuenta la
    extemporaneidad hasta esa FechaObjecion.
  - Con los OBJECIONES de este paquete marcaría RE9502 en 33.164 de 43.023
    conceptos (232 facturas). También marcaría 289 ítems de calidad, que
    deberían esperar a las médicas.
  - Se comprobó corriendo el bot sobre un export armado con esos OBJECIONES.
    En el export real del 07-10, FechaObjecion es la fecha del cargue y no la
    de la glosa.
  - Hay dos caminos y los decide el auditor:
    1. poner en CROFECOBJ la fecha de la glosa (cambia lo que se sube a DGH);
    2. que el bot de los trámites tome la fecha de cada glosa del consolidado
       de respuestas.

  Mientras tanto, **no correr el bot de los trámites de DGH con este paquete**.

#### PENDIENTE

- **Correr VCO**: primero el paso 0 (revisar los PDF de soportes) y el
  piloto, y después las 4 ventanas. Las que vencen hoy van primero.
- **DGH, decidido por Yesid el 09-10: CROFECOBJ va con la fecha del cargue,
  como siempre.** Lo que falta es lo de este lado: ajustar
  `tools/respuesta_tramites_dgh.py` para que cuente la extemporaneidad con la
  fecha real de las glosas de cada factura, y no con la FechaObjecion. Hasta
  que esté hecho, nada de trámites de DGH con este paquete.
- **OBJECIONES de recepción ENTREGADOS (09-10, tarde).** Se armaron con la
  base de DGH que mandó Yesid (`BASE_DGH_COOSALUD_09OCT.xlsx`, recortada con
  `filtrar_base_dgh.py`; trae 387 de las 399 facturas).
  - LOTE 01: 280 facturas, 24.443 renglones, $2.170.056.745.
  - LOTE 02: 99 facturas, 17.995 renglones, $1.451.057.590.
  - Fecha 09/10/2026.
  - Se verificaron renglón por renglón: el formato del modelo OBJECIONES.xlsx
    que mandó Yesid, las reglas 1 a 4, el consecutivo 1..N, y que ningún
    valor pase del valor del servicio ni del saldo en DGH. Dieron **0
    errores**.
  - **Regla 3, puesta por primera vez en el consolidado de COOSALUD.** Los 50
    servicios que DGH no tiene en su factura se completaron con otro renglón
    de esa misma factura, y quedaron en la hoja COMPLETADOS para confirmarlos.
    Antes quedaban por fuera.
  - **Quedó por fuera:**
    - 12 facturas que no están en ninguna base del PC. Son de marzo y abril
      de 2025: 542 servicios, $76.680.863. Falta bajar esa base de DGH.
    - 8 facturas con saldo $0 en DGH, que no admiten objeción: HUS349873
      (la del piloto de VCO), 358726, 358730, 359780, 360053, 361778,
      361796 y 364011.
    - 31 objeciones de servicios que otra glosa ya cubre al 100 %.
  - **Lo que pidió Yesid, con razón:** que el trabajo «como siempre» no lo
    haga volver a pedir lo que ya se sabe hacer. La receta completa del
    paquete nuevo quedó en `docs/CONTEXTO_COOSALUD.md`, sección 3.1. Ahí
    están también las bases de DGH que ya hay en el PC, con sus rangos de
    facturas.
- **El OBJECIONES de recepción (pedido el 09-10): «todos los códigos
  completos».** Ya están armados los 2 lotes: LOTE 01 con 300 facturas,
  25.028 renglones y $2.259.305.609, y LOTE 02 con 99 facturas, 17.995
  renglones y $1.451.057.590. Pero SLNSERPRO trae el código del portal y no
  el de DGH. Para completarlo con los códigos de DGH hace falta la base de
  SERVICIOS FACTURADOS. Se le pidió al auditor:
  1. buscar las bases que ya tiene en el PC;
  2. recortarlas a las 399 facturas con `filtrar_base_dgh.py`, que dice
     cuántas cubre;
  3. bajar de DGH las que falten.
- **DGH**: falta la base de SERVICIOS FACTURADOS de estas 399 facturas,
  facturadas del 03-02-2025 al 31-08-2026. Sin esa base no se arman las
  OBJECIONES, porque el código de servicio no se inventa. Ya hay un
  OBJECIONES de prueba sin la base, pero ese no se sube.
- **Calidad**: el área reparte las 388 glosas entre las médicas.
- **El texto de cobertura** (986 glosas de este paquete) dice «SMLV - 20 %»,
  y el de tarifas dice «menos el 15 %». Desde el 14-09 sigue sin confirmar
  con el área cuál vale. Las 986 salen con el texto de cobertura tal como
  está.

#### LO QUE SIGUE

Con los reportes `vco_0910_*.csv`, revisar los estados. Con la base de DGH,
armar los OBJECIONES de los 2 lotes y verificarlos contra las 7 reglas fijas.

#### CHANGELOG

- Tercer cambio (09-10, noche):
  - `tools/consolidar_coosalud.py` cumple la regla 3:
    - `_completar_de_la_factura` escoge un renglón de DGH de la misma
      factura que tenga cupo;
    - el cruce guarda las `lineas` de cada factura;
    - dentro de cada factura primero va lo que cruza;
    - hay hoja COMPLETADOS en el REVISAR, y aviso en pantalla.
  - `tests/test_tools/test_coosalud_completar_de_la_factura.py`: 7 casos. Con
    el código anterior fallan los 7.
  - `tools/README_consolidar_coosalud.md`, la nota de la regla 3 en
    `CLAUDE.md` y la receta del paquete nuevo en `docs/CONTEXTO_COOSALUD.md`.

- Segundo cambio (09-10, tarde), en `tools/consolidar_coosalud.py`:
  - `a_fecha` lee la fecha al comienzo del texto, con o sin hora («T»,
    «a. m.»/«p. m.», sin segundos, con barras), y el número de serie de
    Excel. Rechaza las fechas imposibles.
  - En `generar_respuestas_glosas`, el `--fecha` solo se usa cuando falta la
    columna `fecha_glosa`.
  - La ayuda de `--fecha`, el docstring y `tools/README_consolidar_coosalud.md`
    lo explican.
  - La glosa de fecha ilegible se contesta de fondo, nunca como
    extemporánea. Va con EXTEMPORANEA = SIN FECHA, y DEVOLUCIONES se sigue
    calculando. El resumen trae la factura y el id de cada una, y el aviso
    las nombra.
  - El número de serie de Excel solo vale entre 2000 y 2050.
  - La prueba quedó en 26 casos, entre ellos uno que pasa la planilla por el
    lector del bot de VCO. Con la primera versión de este cambio fallan 10.

- `tools/consolidar_coosalud.py`, en `generar_respuestas_glosas`:
  - la extemporaneidad (20 días hábiles de la EPS) y la FECHA DE VENCIMIENTO
    (15 días hábiles del hospital) se cuentan desde la `fecha_glosa` de cada
    renglón;
  - la columna FECHA GLOSA muestra esa fecha;
  - el `--fecha` queda solo para la glosa sin fecha, el resumen trae
    `sin_fecha_glosa` y el log avisa cuántas fueron.
- `tests/test_tools/test_coosalud_extemporanea_por_fecha_de_glosa.py`: 9
  casos. Cubren:
  - el caso real de la glosa a tiempo trabajada semanas después;
  - la extemporánea de verdad;
  - glosas de dos fechas en la misma factura;
  - el archivo sin la columna;
  - la fecha vacía o ilegible;
  - la factura sin radicación;
  - la calidad a tiempo, que sigue en blanco.

  Con el código anterior fallan 8.
