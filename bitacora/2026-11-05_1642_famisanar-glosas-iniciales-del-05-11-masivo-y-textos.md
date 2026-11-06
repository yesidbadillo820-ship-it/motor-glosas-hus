### FAMISANAR: las respuestas de cinco glosas iniciales para cargar en DGH (05-11)

Yesid, 05-11-2026, con su libro `GLOSAS_Y_DEVOLUCIONES_26_OCTUBRE.xlsx` y la foto de su
lista (KAREN ORTIZ): «Y AUN FALTAN LAS DE FAMISANAR».

**Las facturas.** Son cinco, y están en la hoja «I» del libro, que es el export de
SEGUIMIENTO de DGH de las glosas iniciales. Se trabajó solo con esas.

| Factura | Plan | Glosas | Valor | Vence |
|---|---|---|---|---|
| HUS0000569027 | Subsidiado | AU0602 ×5, TA0801 ×1 | $2.056.200 | 05-11 |
| HUS0000567259 | Contributivo | CO0601 ×31, CO0701 ×4 | $865.900 | 06-11 |
| HUS0000568718 | Contributivo | CO0601, CO0701 ×2, TA0801 | $6.600 | 06-11 |
| HUS0000570553 | Contributivo | CO0601 ×5, CO0701 ×4, TA0201 | $75.852 | 06-11 |
| HUS0000571142 | Contributivo | CO0601 ×4, CO0701 ×3, TA0201 | $97.900 | 06-11 |

En total son 63 conceptos por $3.102.452. Cada factura cuadra al peso con el «VALOR
GLOSA» de la hoja INICIAL.

**Lo que se entregó** (en el chat; no va al repositorio):
- `MASIVO FAMISANAR 05112026.xlsx`:
  - las 34 columnas del export y las cuatro del cargue (CO-26);
  - RE9901, valor aceptado 0 y fecha de cargue 05-11;
  - se escribió y se comprobó con `escribir` y `comprobar` de
    `tools/masivo_tramites_dgh.py`, y salió OK.
- `RESPUESTAS FAMISANAR 05112026 - TEXTOS.xlsx`: un LEAME con dos decisiones en
  amarillo y la hoja «RESPUESTAS POR TIPO».
- El correo para el Ing. Nelson (CO-30).
- El script que lo arma: `armar_famisanar.py`, en la carpeta de trabajo de la sesión.

**Los textos, por tipo de glosa.** Todos llevan la frase fija de MG-07.
- **CO0601 y CO0701, «servicio sin cobertura»** (jeringas, catéteres, acetaminofén,
  diclofenaco, omeprazol, hioscina):
  - la glosa no identifica la exclusión del plan de beneficios (Resolución 2765 de
    2025) ni la norma, y probarla le toca a la entidad;
  - se ofrece la historia clínica.
  - **Ojo:** el motor no tiene la lista del PBS. No se afirmó que cada medicamento
    esté en ella, porque no se pudo comprobar.
- **AU0602, sin autorización** (electrodos, cánula de Guedel, cánula nasal y
  catéteres IV de la HUS569027): son insumos de la atención autorizada, que la
  entidad reconoce, y no una tecnología que pida autorización propia.
- **Tres diferencias de $100**, que son de redondeo. Se comprobó con
  `soat_uvb_2026.json.gz` y la homologación CUPS–SOAT del motor:
  - ecografía obstétrica (SOAT 31100, 9,93 UVB): $120.300 × 0,95 = $114.285, que a
    la centena da $114.300, lo facturado. FAMISANAR saca el 5 % antes de redondear y
    llega a $114.200;
  - sala de observación (SOAT 38935, 13,58 UVB): $164.500 × 0,95 = $156.275, que a la
    centena da $156.300, contra los $156.200 de FAMISANAR.
- **Colonoscopia de la HUS569027 ($2.033.000):**
  - FAMISANAR reconoce $166.800 de los $2.199.800 facturados;
  - en el SOAT es el código 18504, que se liquida por grupo quirúrgico 10;
  - con el liquidador del motor y el −5 %, el grupo da $3.157.500: sala $1.217.700,
    médico $681.300, ayudantía $185.400, anestesiólogo $391.100 y materiales
    $681.900;
  - el texto dice que se facturó por debajo de eso, y que los $166.800 no salen de
    la liquidación del grupo 10.

**Lo que no cuadra, y se le dijo:**
- **La colonoscopia:**
  - lo facturado no coincide con la tarifa propia del HUS, que es $1.760.000 (Res.
    283 de 2026), igual que en la de FAMISANAR del 03-11;
  - sin anestesiólogo ni ayudante, el grupo 10 da $2.580.900;
  - si en los $2.199.800 va el componente de materiales, los insumos de la AU0602
    podrían estar cobrados dos veces.
- **La HUS0000513550 de MUTUAL SER** (FA1305, glosa total de $6.745.100) sale en rojo
  en su lista y no se ha trabajado.

#### PENDIENTE

- **Decide Yesid, antes de cargar:**
  - el texto de la colonoscopia de la HUS569027;
  - si las tres diferencias de $100 se defienden, como van, o se aceptan, que serían
    $300 (RE9701 con aceptado 100).
- **Cargar en DGH**, él mismo o el Ing. Nelson. La HUS569027 vence hoy.
- **El correo a FAMISANAR**, a respuestaglosas@famisanar.com.co desde
  radicadevoluciones@sinacsc.com, con el oficio GI en PDF y SOPORTES.zip. Falta el
  número del GI, que lo da Yesid (G-19).
- **La HUS0000513550 de MUTUAL SER**, si va.

#### LO QUE SIGUE

- Con el cargue hecho, armar la carpeta de cada factura como la del 03-11 (OT-10):
  el GI y los trámites de DGH en SOPORTES.

#### CHANGELOG

- Sin cambios de código. Solo esta nota.
