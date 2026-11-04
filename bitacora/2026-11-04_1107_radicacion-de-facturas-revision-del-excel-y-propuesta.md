### Radicación de facturas: revisión del Excel de entidades y propuesta de las 4 fases (04-11)

Yesid pidió un ecosistema que haga cuatro cosas:
1. **revisar** la factura y sus soportes antes de radicar;
2. **armar y radicar** el paquete ante cada entidad;
3. **rastrear** el estado de cada factura, con un informe semanal;
4. **responder** glosas y devoluciones, como se hizo con Coosalud.

Todo por la **Res. 2284 de 2023**. Subió `RADICAR FACTURAS ENTIDADES.xlsx` y
pidió revisarlo, confirmar el flujo y proponer cómo arrancar las fases 1 y 2.

**Lo que trae el Excel** (hoja CONSOLIDADO, 146 entidades; la ficha del motor
tenía 143, del 10-07-2026). Tiene cuatro bloques: RADICACIÓN, CARTERA,
DEVOLUCIONES y GLOSAS.
- Canal para radicar facturas: solo **58 de 146**. Son 45 enlaces a portales,
  2 en físico y otros nombrados (SIE PRESTADORES, SIS, ACTIVA IT, CLAIM
  ONLINE, un servidor). **88 no tienen canal.**
- Canal de devoluciones: 53 (35 por plataforma, 9 por correo, 7 en físico, 2
  por enlace).
- Canal de glosas: 45 (34 por plataforma, 10 por correo, 1 en físico).
- Las columnas «manual de radicación» y «CUV» están casi vacías.
- La «Hoja1» trae el NIT del HUS y el NIT SOAT, y una nota con clave.
- Usuarios y claves: 59 filas, más 22 celdas con la clave escrita dentro del
  texto. El Excel no se sube al repositorio.

**Lo que el motor ya tiene para estas fases.** No se empieza de cero.
- **Fase 1:**
  - `tools/radicar_facturacion.py`, el radicador para varias entidades.
    Tipifica los soportes con los códigos del Anexo Técnico 2, lee el RIPS y la
    factura, revisa lo mínimo y el CUV, arma el paquete y el ZIP, y deja un
    reporte;
  - `tools/explorador_radicacion.py`;
  - la Pre-auditoría SINAC, con sus envíos, el oficio de devolución y el plazo
    de 3 días hábiles.
- **Fase 2:** los perfiles de `data/perfiles_radicacion.json`, que son solo 12
  y sin NIT, y los bots de COOSALUD (VCO), SIMED y Mutual Ser.
- **Fase 3:** el «Informe de lo radicado en Y:». Saca radicadas → glosadas →
  ratificadas → devueltas, por entidad, por quién y por mes, y los soportes mal
  nombrados. Se pide a mano; no sale cada semana.
- **Fase 4:** el motor de glosas, Importar recepción, los bots, OBJECIONES para
  DGH y la pantalla R1.

**Lo que se encontró de paso (grave).** La ficha de entidades del repositorio
(`tools/suite_cartera_hus/config/entidades.json`, desde el 09-10-2026) trae 44
usuarios de portal y 12 celdas con algo escrito después de «contraseña» o
«clave». No se mostró ningún valor. Quedó como P-161.

Además, en la revisión del Excel, una celda de SURA con usuario y clave escritos
en el texto salió en el registro de trabajo de esta sesión; no se copió a
ningún lado.

#### PENDIENTE

- Lo deciden Yesid (sección 7 de `docs/DECISIONES_DEL_AUDITOR.md`):
  - **P-161:** las claves de la ficha del repositorio;
  - **P-162:** dónde deja Facturación el lote antes de radicar;
  - **P-163:** con qué entidad arranca el piloto;
  - **P-164:** el PDF con el texto oficial de las causales de devolución.
- Prueba real, solo de lectura, con el radicador que ya existe (`--reporte`, sin
  `--armar`), en el PC de cartera. Es para ver qué dice con un lote de verdad
  antes de construir encima.

#### LO QUE SIGUE

- **Paso 1:** la ficha de entidades nueva desde este Excel (146), con las claves
  aparte, y conectada al radicador para que cada factura sepa por dónde se
  radica.
- **Paso 2:** el «revisor antes de radicar» dentro del motor, con un libro de
  radicación de facturas: una fila por factura, con su estado y su historia.
- **Paso 3:** el armado del paquete por entidad y el primer radicador por canal,
  con piloto de una factura.

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: P-161 a P-164 en la sección 7.
- Sin cambios de código.
