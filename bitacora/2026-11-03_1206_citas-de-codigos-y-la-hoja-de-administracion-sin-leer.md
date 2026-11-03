### Citas de códigos y la hoja de administración sin leer (03-11)

Fase 2 del plan de mejora del 03-11. Yesid mostró dos escritos de la IA que no
decían dónde estaba la prueba.

**SO0601 (dispositivos de una cirugía).** El escrito cerraba con tres citas
entre comillas:
- La del Decreto 4747, art. 21, y la de la Res. 2284, art. 5, ya las frenaba
  la revisión final (la que bloquea). Ojo: con una prueba hecha sin los PDF
  leídos parecía que no; Claude lo corrigió en el chat.
- La tercera, «ARTÍCULO 1603 DEL CÓDIGO CIVIL: ‘LOS CONTRATOS DEBEN CUMPLIRSE
  DE BUENA FE’», no se revisaba: el patrón de la cita con la referencia
  delante solo conocía normas con número y año. El artículo dice «deben
  **ejecutarse** de buena fe». Ahora también reconoce el Código Civil, el de
  Comercio, el Sustantivo del Trabajo, el General del Proceso, el Penal, el
  CPACA y la Constitución.

**SO0701 (IOBITRIDOL).** La entidad dijo que la nota de radiología registra
60 cc de contraste y que se facturaron 200 ml. El escrito afirmó que «LA HOJA
DE ADMINISTRACIÓN DE MEDICAMENTOS… CONTIENE LA TRAZABILIDAD COMPLETA» y que
«LOS MEDICAMENTOS FACTURADOS COINCIDEN EXACTAMENTE CON LOS REGISTRADOS COMO
ADMINISTRADOS», sin haber leído la hoja. El control de «dice lo que contiene un
documento que no se leyó» no tenía la hoja de administración ni reconocía
«CONTIENE», «SE ENCUENTRA DILIGENCIADA» ni «COINCIDEN EXACTAMENTE CON». Se
agregaron a sus listas, sin un parche nuevo: el escrito pide un segundo
intento y, si la IA insiste, queda NO LISTO, como con los otros documentos.
Lo que el escrito repite de la entidad («LA NOTA DE RADIOLOGÍA REGISTRA 60
CC») no cuenta.

#### PENDIENTE

- **Que la IA escriba la fecha, el folio y quién lo hizo.** Esta fase solo
  frena el escrito que lo afirma sin leer. Para que lo diga bien, la IA tiene
  que leer la hoja de administración y la nota del procedimiento del
  expediente. En los lotes del Excel solo recibe los nombres de los PDF, no su
  texto.
- **Aceptar una parte (SO0701 del IOBITRIDOL)** lo decide el gestor: es plata.
  Si la hoja dice 60 cc, la defensa total no se sostiene.

#### LO QUE SIGUE

- Fase 3 (bandeja con glosas de muchos conceptos) y Fase 4 (resoluciones del
  HUS en la ficha). Para la 4, Yesid tiene que subir la Res. 100 de 2026 con
  su correo, la Res. 288 de 2025 y la Res. 283 de 2026.

#### CHANGELOG

- `app/services/citation_verifier.py`: `_CODIGO_O_CONSTITUCION` y
  `_NORMA_O_CODIGO` en `PAT_CITA_REFERIDA_DELANTE`.
- `app/services/glosa_service.py`:
  - nueva familia «hoja de administración de medicamentos» en
    `_FAMILIAS_DOCUMENTALES`;
  - `CONTIENEN?` y `SE ENCUENTRA DILIGENCIADA` en `_VERBOS_DE_LECTURA`;
  - `COINCIDEN (EXACTAMENTE) CON` en `_INTRODUCE_LECTURA`.
- `tests/test_services/test_lo_que_dejo_pasar_el_lote_del_03_11.py`: 11
  pruebas.
