### nueva eps version 6: la lista de chequeo del HUS no frena la radicación (16-12)

**16-12-2026, lo que dijo Yesid.** Mandó el Excel de la (5) de las 3:02 p. m. y la
hoja 2 del PDE de HUS600053, que es la lista de chequeo de la factura. Dijo: «me salio
mal pero ese archivo es algo interno del hus asi que no deberia afectar la radicacion».
Quedó como NE-20 en `docs/DECISIONES_DEL_AUDITOR.md`.

**Lo que mostró la (5) en el PC de cartera (ENV-241710, 3:02 p. m.):**

- 18 facturas: 16 LISTAS y 2 RETENIDAS.
  - HUS600046: la autorización del RIPS no está en el PDE. Sigue pendiente.
  - HUS600053: el tipo de documento de la lista de chequeo (hoja 2). Era su único rojo.
- Las 17 CRC salieron en la hoja MIRAR A OJO, cada una con su imagen. En 14 se ve el
  renglón del paciente, y en 3 la hoja entera.

**16-12-2026, versión «16-12-2026 (6)».** Lo que cambió:

- Si la hoja con el tipo distinto es la lista de chequeo de la factura del HUS
  (GFI-FAC-FO-04), el hallazgo sale en amarillo y la factura no se retiene.
  - El detalle lo dice: «La hoja 2 es la lista de chequeo del HUS (GFI-FAC-FO-04): es
    interna y no frena la radicación (NE-20). Conviene corregirla.»
  - El robot reconoce la lista por su código, GFI-FAC-FO-04, o por su título, «LISTA DE
    CHEQUEO DE FACTURA».
- *Lo propuso Claude:* que siga saliendo en amarillo, con la hoja, para que se corrija.
- Si otra hoja del mismo PDF, que no es la lista de chequeo, dice el otro tipo en la
  letra del PDF, sigue en rojo (P-332).
- **Comprobado con el PDE real**, en la misma copia aparte de la (5): el tipo sale en
  amarillo y ya no retiene.
  - En esa copia la factura sigue RETENIDA solo porque no lleva FEV ni CUV, ya que es de
    prueba.
  - En el Excel de las 3:02, el del tipo era el único rojo de HUS600053. Con la (6) debe
    quedar LISTA. Falta verlo en el PC de cartera.
- La (6) no vuelve a leer los PDF, porque usa lo que ya leyó la (5). La opción 1 tarda
  poco.

#### PENDIENTE

- Yesid tiene que hacer tres cosas, antes de las 5:00 p. m.:
  - instalar la (6) con el ZIP;
  - correr la opción 1 de ENV-241710 (HUS600053 debe salir LISTA);
  - después, el masivo (opción 3).
- En el masivo, HUS600029 se salta, porque ya se radicó en el piloto (lote 750099).
  HUS600046 queda retenida.
- HUS600046: revisar el PDE. La autorización es la 326948645 en el RIPS y la 320943845
  en el PDE.
- HUS600053: corregir la lista de chequeo. Dice cédula, y el RIPS y la autorización
  dicen TI. No frena la radicación.
- Decide Yesid: P-330, P-331 y P-332. P-332 ya trae lo de NE-20.
- [En qué PC corrió el piloto].
- Yesid fusionó el PR #1541 a las 15:46 del 16-12, antes de que terminara VERIFICAR.
  El resultado quedó abajo, en el CHANGELOG.

#### LO QUE SIGUE

1. El masivo de ENV-241710 y el certificado de su lote.
2. Con la hoja MIRAR A OJO, revisar las 17 CRC y anotar las que no traen el número del
   RIPS.
3. Los envíos que siguen: primero la opción 1, y después la 3.

#### CHANGELOG

- `tools/revision_previa_nueva_eps.py`, versión «16-12-2026 (6)»:
  - `_RE_LISTA_CHEQUEO`;
  - en `revisar_tipo_documento()`, las hojas de la lista de chequeo no retienen
    (NE-20);
  - el LEEME del Excel lo dice.
- `tools/radicar_nueva_eps.py` y `tools/LEEME_radicar_nueva_eps.txt` (CRLF): la versión
  (6) y la frase de NE-20.
- `tests/test_tools/test_revision_previa_nueva_eps.py`: 2 pruebas nuevas con datos
  inventados, y 1 puesta al día. Esa prueba usaba una lista de chequeo como la hoja en
  letra, y ahora usa una historia clínica.
  - Pasaron las 69 de la revisión.
  - También pasaron 78 más: las del robot, la de la bitácora y la de los errores
    callados.
- `docs/DECISIONES_DEL_AUDITOR.md`: NE-20, y P-332 al día.
- VERIFICAR (`bash scripts/verificar.sh`, sobre 71425fc1, en 28 minutos): ROJO por 2
  pruebas del navegador de la página del dictamen. Pasaron 41.035.
  - Las 2 que fallaron son de `tests/test_frontend/test_la_pagina_se_recarga_sola.py`,
    en `dictamen_escritorio`: el aviso no tapa botones, y la glosa ya analizada no
    vuelve a la caja.
  - Corridas solas, pasan las 2 (150 segundos).
  - Son las pruebas inestables del aviso de versión nueva, que Yesid mandó dejar
    quietas («Solo enfócate en el excel y coosalud el resto déjalo»).
  - Este cambio no las toca: no cambia nada de `app/` ni de `static/`.
  - La cobertura de `glosa_service.py` quedó en 88,59 %, con un piso de 88,30 %.
