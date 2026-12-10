### SIIFA — revisión del 23-11: SANITAS subió 349 devoluciones y las 2 de SURA de Socorro no habían entrado (23-11)

**Lo que pidió el auditor:** «dame los codigos para ejecutar lo pendiente en
siffa». Corrió lo sin responder de las 4 IPS (`PENDIENTES_23NOV.xlsx`) y la
verificación de las 2 de EPS SURA de Socorro, y los subió. Los nombres de los
archivos no dicen la IPS; se sacó del NIT del que factura:
- `PENDIENTES_23NOV.xlsx` es el HUS;
- `_1` es Guane;
- `_2` es Girón;
- `_3` es Socorro.

**Lo que mostraron:**
- **Las 2 de EPS SURA de Socorro no entraron el 17-11.** Son DHMB1049970 y
  DHMB1057270, por $1.997.046. La verificación dice «NO APARECE RESPONDIDA» en
  las dos, y siguen en lo pendiente. En el bot no hay ninguna regla que las
  saltara. Lo más probable, sin comprobar, es que el cargue no se corrió o que
  falló en el piloto. Se le dieron otra vez los comandos con el mismo archivo
  (`CARGAR_SOCORRO_SURA2_17NOV.xlsx`), que no trae fecha: se suben con la del
  día del cargue.
- **Las 763 de SANITAS que se subieron el 17-11 ya no salen.** Queda
  confirmado que entraron. Tampoco salen las 11 de Girón del 17-11, entre ellas
  las devoluciones FE108237 y FE96275.
- **SANITAS subió a SIIFA, el domingo 22-11, 349 devoluciones de las 4 IPS**,
  por $347.888.859:
  - Socorro: 299, por $215.284.963. Casi todas son DE5601: SANITAS dice que no
    le llegó el XML de la factura y pide radicar otra vez en su plataforma PRED.
  - Guane: 40, por $3.906.869 (DE5601 y DE1601).
  - HUS: 7, por $128.510.809.
  - Girón: 3, por $186.218.

  Las formuló entre enero y noviembre, y 91 las subió más de 20 días hábiles
  después. Contado como lo cuenta `siifa_estado_tramite.py` (5 días hábiles
  desde la formulación), todas están vencidas, menos 34 de Socorro que vencen
  el miércoles 25-11. Si se cuenta desde el 22-11, vencen el viernes 27-11.
  Una devolución sin respuesta se toma como aceptada (Res. 2284 de 2023,
  art. 6).
- **Lo demás de Socorro:** siguen las 9 devoluciones que la clínica no ha
  contestado, por $1.472.734.
- **Lo demás del HUS:** siguen las 65 glosas que ya se conocían, todas a la
  espera del auditor: las 61 sin respuesta en Dinámica, la 31330670 y las 3 de
  HUS465912.
- **El informe de ratificadas del 17-11 no alcanzó lo formulado antes de
  junio.** `--desde` filtra por la fecha de formulación, no por la fecha en
  que la EPS subió la glosa a SIIFA. Por eso no salieron las de SURA de marzo,
  aunque estaban sin responder. El 23-11 Claude le había dicho al auditor lo
  contrario; se le corrigió y se le dio un comando aparte para lo formulado de
  enero a mayo.

**Lo que decidió el auditor:** a la pregunta «¿Cómo van a SIIFA?», sobre las
349 devoluciones, escogió «Como diga la clínica»: cada clínica pone el código,
el texto y la fecha en que le contestó a SANITAS, y el HUS va como en
Dinámica. Quedó en OT-08.

**Lo que se entregó** (fuera del repositorio, en la carpeta de trabajo del
chat):
- `DEVOLUCIONES_SOCORRO_23NOV.xlsx` (308), `DEVOLUCIONES_GUANE_23NOV.xlsx`
  (40) y `DEVOLUCIONES_GIRON_23NOV.xlsx` (3), para mandar a cada clínica:
  - las mismas columnas del informe de SIIFA;
  - en amarillo, las tres que llena la clínica;
  - las urgentes arriba, en rojo;
  - una hoja LEEME con los códigos válidos para una devolución (RE9701,
    RE9601 y RE9501), el límite de 1.500 caracteres y los plazos.

  Los plazos que pide (24-11 para las urgentes y 25-11 para las demás) los
  propuso Claude. Se comprobó que el revisor del bot (`revisar()`) lee los tres
  archivos.

**24-11: lo pendiente en dos Excel.** El auditor mandó los
`RATIFICADAS_23NOV.xlsx` de las 4 IPS y un zip con los `INFORME_TODO_23NOV` y
el recargue de las 2 de SURA. Pidió «EL EXCEL DE LAS TRES ENTIDADES Y UNO
APARTE DE HUS CON LO PENDIENTE A RESPONDER DE GLOSA Y LO PENDIENTE QUE
RATIFICARON CORTO Y CONSISO».
- **Las 2 de EPS SURA de Socorro ya entraron:** REGISTRADAS el 23-11 con
  RE9901.
- **Ratificadas por subsanar: ninguna**, y tampoco devoluciones reiteradas,
  en lo formulado desde el 01-06. Se pasaron los 4 informes completos por
  `evaluar()` con corte del 24-11. Lo ya respondido sigue esperando la
  decisión de la EPS (25.392 glosas en Socorro, 636 en el HUS, 245 en Girón y
  105 en Guane). Lo formulado de enero a mayo no se ha revisado, porque el
  auditor no ha corrido ese comando.
- Se entregaron dos Excel (fuera del repositorio), cada uno con tres hojas:
  RESUMEN, POR_RESPONDER y RATIFICADAS.
  - `SIIFA_PENDIENTE_CLINICAS_24NOV.xlsx`: solo devoluciones, 351 por
    $220.850.784. Son 308 de Socorro, 40 de Guane y 3 de Girón, y 34 de
    Socorro vencen el 25-11.
  - `SIIFA_PENDIENTE_HUS_24NOV.xlsx`: 65 glosas por $11.165.095 y 7
    devoluciones por $128.510.809, con lo que le falta a cada grupo.

  Entre el pendiente del 23-11 en la mañana y el informe completo no se
  respondió nada ni llegó nada nuevo.
- Después pidió «SACAME LO PENDIENTE POR RESPONDER EN EXCEL APARTE DE CADA
  ENTIDAD». Se le entregó un Excel por clínica, con las hojas RESUMEN y
  POR_RESPONDER: `SIIFA_PENDIENTE_SOCORRO_24NOV.xlsx` (308),
  `SIIFA_PENDIENTE_GIRON_24NOV.xlsx` (3) y
  `SIIFA_PENDIENTE_GUANE_24NOV.xlsx` (40). Del HUS sigue sirviendo el
  anterior. «Entidad» se entendió como cada una de las tres clínicas, igual
  que en su pedido anterior.
- Después pidió que salieran «con el formato que me pasas que nos dice el
  motivo de la glosa y la devolucion para que sepan que responder». Se
  rehicieron los cuatro (Socorro, Girón, Guane y HUS) con el mismo nombre. A
  cada renglón se le agregó:
  - la causal y su descripción;
  - lo que escribió la EPS. Lo traen todos los renglones, y del texto se
    quitaron las marcas «_x000D_».

  Al final van tres columnas amarillas para responder: código, texto y fecha.
  El RESUMEN dice qué significa cada código de SIIFA (devolución: RE9701,
  RE9601 y RE9501; glosa: RE9901, RE9602, RE9702, RE9801 y RE9502). A las
  clínicas les dice que, si ya están llenando el archivo DEVOLUCIONES del
  23-11, sigan con ese. Los dos llevan el ID de SIIFA, así que cualquiera de
  los dos se puede cargar.

**Lo subido en noviembre a las tres clínicas (26-11).** El auditor preguntó:
«cuantas glosas hemos subido a el portal de siffa este mes de noviembre de las
entidades socorro guane y giron». Los archivos del 23-11 se borraron cuando se
reinició la máquina del chat, así que la cuenta sale de las notas de cada
cargue en la bitácora:

| Clínica | Día | Glosas | Valor | Comprobación |
|---|---|---|---|---|
| Socorro | 03-11 | 303 (SANITAS) | $7.190.224 | Ya no salían pendientes el 13-11 |
| Socorro | 17-11 | 1.016 | $66.981.101 | Verificación: 1.016 registradas |
| Socorro | 23-11 | 2 (EPS SURA) | $1.997.046 | Verificación: registradas |
| Guane | 03-11 | 29 (EPS SURA) | $350.768 | Ya no salen pendientes; no se vio la pantalla de la verificación |
| Girón | 17-11 | 11 (SANITAS) | $953.265 | Verificación: 11 registradas |
| **Total** | | **1.361** | **$77.472.404** | |

- Las 4 de Salud Mía de Guane del 03-11 no se sabe si entraron: SIIFA ya no
  las tenía el 13-10.
- En noviembre no se subió ninguna devolución de estas clínicas.
- Lo del 03-11 (303 de Socorro y 33 de Guane) ya iba en la cuenta de cobro de
  octubre, que se armó por archivo. Lo nuevo de noviembre son 1.029 glosas
  ($69.931.412), las del informe del 17-11.
- Para confirmarlo con SIIFA: en los `INFORME_TODO_25NOV`, contar por
  `fecha_respuesta` de noviembre.

#### PENDIENTE
- Que las clínicas devuelvan los tres archivos diligenciados, y armar el
  cargue de cada una.
- HUS: el archivo de Dinámica con las respuestas de las 7 devoluciones
  (HUS457095, HUS552699, HUS559542, HUS564958, HUS567353, HUS567695 y
  HUS568815). Sigue también lo que espera desde el 28-10: el texto de las 61,
  el de la 31330670 y la decisión sobre las 3 de HUS465912.
- Los `RATIFICADAS_23NOV.xlsx` (desde el 01-06) y los
  `RATIFICADAS_ENE_MAY_23NOV.xlsx` (enero a mayo) de las 4 IPS.

#### LO QUE SIGUE
- Con las ratificadas, ver si alguna de las tandas de SURA de marzo quedó
  ratificada. Esas tandas se respondieron el 27-10, el 28-10 y el 03-11, y
  sus 7 días hábiles de subsanación pueden estar corriendo ya.
