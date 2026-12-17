### auditoria guane comparta: carpetas de evidencia por factura (17-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones). Sigue a
`2026-12-17_0836_auditoria-guane-comparta-la-radicacion-de-comparta-segun-sus.md`.

**Lo que pidió Yesid (17-12-2026):** «lo que sigue es todo lo que evidenciamos lo saquemos en
carpetas, ejemplo si estan soportes de la factura xxxx enfonces se hace una carpeta con estas
para poder refutar lo que llego en la acreencias». Dio las rutas del recurso (origen 1), la
acreencia (origen 2) y el NAS (origen 5).

**Lo que se hizo:** la herramienta `tools/CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd`
(`carpetas_de_evidencia.py`, versión 2026-12-17). Es el `INFORME_POR_FACTURA` de GC-05.
- De cada glosada (con `--todas`, de cada reclamada) reúne lo que lleva su número en esos
  orígenes: sus PDF, otros archivos con su número, las páginas de otros PDF que la nombran y,
  del NAS, los renglones de las hojas de cálculo y los correos.
- Le arma una carpeta en `10_INFORMES_POR_FACTURA\EVIDENCIA_POR_FACTURA_<fecha>\<grupo>\<factura>`
  con la copia de cada archivo, una vez aunque esté repetido, y `00_FICHA_<factura>.txt`.
- La ficha dice de dónde sale cada archivo, con su huella y sus copias idénticas. Dice también
  qué trae cada PDF (factura, detalle de cargos, registros clínicos, autorización…), lo
  reclamado, lo que está en juego y lo que dijo Comparta.
- El grupo de la carpeta sale de los PDF de la carpeta. Por eso una glosada a la que el NAS le
  trae soportes queda en `A_Con_soportes`, y la ficha dice también el grupo sin el NAS.
- Una factura sin nada en esos orígenes no tiene carpeta: el índice la cuenta (GC-06).
- **Los originales no se tocan (GC-02).** Se copian, lo de adentro de un ZIP se saca sin tocar
  el ZIP, y cada copia se lee otra vez del disco para comprobar su huella. Cada corrida va en
  su propia carpeta, y nada se sobrescribe.
- Entrega el índice `INDICE_DE_EVIDENCIA_POR_FACTURA_<fecha>.xlsx` y el resumen para el chat,
  solo con cifras.

**Cómo se probó:**
- 15 pruebas, con carpetas inventadas: el mismo PDF en la acreencia, el recurso (en un ZIP de
  adentro) y el NAS; un PDF solo en el NAS; un acta que nombra la factura en su segunda página;
  una imagen y un PDF vacío.
- 18 daños a propósito. Primero las pruebas notaron 16: faltaba comprobar la copia leída otra
  vez del disco. Se sumó, y con eso notaron los 18.
- **No probado:** con los orígenes de verdad.

#### PENDIENTE

- **Yesid, cuando se fusione el PR:** el piloto con una glosada, después contar con
  `--sin-copiar`, y después armar todas. Los comandos están en `docs/AUDITORIA_GUANE_COMPARTA.md`,
  en «Las carpetas de evidencia por factura».
- Mandar el `RESUMEN_PARA_EL_CHAT_EVIDENCIA_…` de la corrida completa.

#### LO QUE SIGUE

- Con el resumen: cuántas glosadas tienen carpeta en cada grupo, y si el NAS subió alguna a
  `A_Con_soportes`.
- La revisión a mano de las carpetas de `A_Con_soportes`, para ver que el soporte sea el que
  pide el Anexo Técnico 5 para ese servicio. Lo decide Yesid, con el apoderado.

#### CHANGELOG

- `tools/auditoria_documental/carpetas_de_evidencia.py` (nuevo, versión 2026-12-17).
- `tools/CARPETAS_DE_EVIDENCIA_AUDITORIA.cmd` (nuevo; CRLF, solo ASCII).
- `tests/test_tools/test_carpetas_de_evidencia_auditoria.py` (nuevo, 15 pruebas).
- `docs/AUDITORIA_GUANE_COMPARTA.md`: «Las carpetas de evidencia por factura» y la fila «6 a 11»
  del estado.
