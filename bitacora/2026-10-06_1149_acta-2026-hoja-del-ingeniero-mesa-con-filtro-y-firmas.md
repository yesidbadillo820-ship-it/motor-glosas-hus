### Conciliación, parte 2: el acta sale en el modelo 2026, con la hoja del ingeniero, la mesa nueva, el filtro y las firmas (06-10)

**Qué pidió Yesid:** en el modelo 2026, en .xlsx y no en .xlsm («la pasé el
modelo del acta que necesitamos, pero que no sea en xlsm»). Que la hoja de
trabajo que el área le pide al ingeniero llene todas las columnas:
«observación nota crédito, abogado asignado, valor aceptado en trámite glosa
inicial, centro de costo, cuenta contable, valor refacturar… también deben
ir llenos». Ya con la mesa abierta pidió un **filtro** «por si llegara más de
una factura». Con el acta descargada en la mano: «no me sale como el modelo
que le pasé» y «en el Excel deben salir ajustadas las letras para que todo se
pueda ver bien».

**Lo que se hizo:**
- **El acta sale en el modelo 2026** (`plantillas/ACTA_SINAC_2026.xlsx`): 21
  columnas, logos y cuatro firmas, como el acta N° 868 de COLMENA ARL. Al
  modelo se le quitaron el renglón de ejemplo (10.000 / 1.000 / 9.000), un
  «º» suelto y el 0 escrito a mano en un total. La plantilla vieja .xlsm se
  borró.
- **La hoja del ingeniero se lee completa:** aceptado en trámite, abogado,
  tipo de glosa (ADM / MIX / MED), motivo, fechas, entidad y NIT. A la mesa
  entra lo **por conciliar** (lo glosado menos lo ya aceptado en trámite).
- **Las hojas ocultas no se leen.** La plantilla del ingeniero que llegó
  traía la hoja visible vacía y, escondidas, glosas reales de **Nueva EPS**.
  Si se subía sin llenar, el motor habría abierto la mesa con las glosas de
  otra entidad.
- **El ratificado se calcula solo,** como en el modelo: por conciliar −
  acepta − levanta. En la pantalla solo se escriben Acepta IPS y Levanta EPS.
  Se agregó la casilla **Refacturar**.
- **Las columnas que deben ir llenas, se llenan:**
  - la observación de la nota crédito lleva el texto de la conciliación
    cuando el hospital acepta algo;
  - el abogado sale de la hoja;
  - el centro de costo y la cuenta salen del DGH, o dicen N/A cuando no se
    saben;
  - el valor a refacturar sale de la mesa.

  La tabla de dónde sale cada columna está en `docs/CONCILIACION_MESA_Y_ACTA.md`.
- **Firmas:** debajo de la tabla hay cuatro casillas: técnico de glosas,
  auditor médico y dos por la entidad. Quien ya firmó antes se escoge de una
  lista. Si nadie de la entidad firma, el acta termina en las firmas del
  hospital, como la 868.
- **Filtro de la mesa:** por factura (cada una con cuántos renglones tiene y
  cuánto suma), búsqueda por código o servicio, y «solo los sin decidir». Al
  filtrar, la pantalla dice cuánto glosado y cuánto por conciliar está a la
  vista.
- **Letras ajustadas:** cada renglón del Excel queda del alto que pide su
  texto. Si ni así cabe, la letra de esa celda baja, hasta un mínimo de 8.
- Los títulos de la tabla de la mesa casi no se leían (letra clara sobre
  fondo claro). Ya se leen.

**Cuidado con esto (decisión del modelo, no del motor):** como el ratificado
es una fórmula, un renglón que nadie decidió sale en el Excel **ratificado
entero**. Por eso ahora un renglón sin nada aceptado, nada levantado y sin
texto se trata como «sin decidir»:
- al volver a subir el acta, entra a la mesa sin repartir;
- la hoja REVISION lo cuenta como pendiente;
- al cerrar la mesa, el motor avisa cuántos quedan así.

**Comprobado con casos reales:**
- **Hoja de S.O.S. (9 renglones):** sale sin hallazgos.
- **Acta NUEVA_1 (146 renglones):** sale sin hallazgos, con los mismos
  conteos que el acta original.
- **Acta de FAMISANAR (125 renglones):** sale sin hallazgos, con los mismos
  conteos que el original y **la misma plata, peso por peso**. El ratificado
  por fórmula da los $36.999.771 que el área escribió a mano.

Pruebas nuevas: 46 del acta 2026, 2 de la migración de la base y 17 de la
mesa, las firmas y el filtro.

**Gate local** (`scripts/verificar.sh`, terminó después de fusionado el
#886): 16.303 pruebas verdes. La única roja es la de siempre en este
contenedor, que no tiene LibreOffice (`test_entorno_de_pruebas`); no tiene
que ver con este cambio.

#### PENDIENTE

- **Una hoja del ingeniero ya llena** para probar con un caso real: la
  plantilla que llegó venía vacía (mandamiento 12). Se probó con una
  sintética con los mismos títulos.
- Confirmar el rótulo del encabezado: el modelo dice «VALOR A REFACTURAR» y
  esa casilla suma lo RATIFICADO; en el acta 868 dice «VALOR RATIFICADO». Se
  dejó como el modelo.
- Yesid debe abrir en Excel un acta descargada después de desplegar, para
  confirmar que ya no pide «recuperar contenido» (ver el otro archivo de
  hoy).

#### LO QUE SIGUE

- **Parte 3: el PDF del acta igual al N° 868.**
- Con la hoja del ingeniero ya se tienen las fechas de objeción y de
  radicación: la sugerencia de la mesa puede avisar la extemporaneidad.

#### CHANGELOG

## Sesión 06-oct-2026 — Conciliación parte 2: modelo 2026, hoja del ingeniero, mesa nueva

- **Plantilla:** `plantillas/ACTA_SINAC_2026.xlsx` (nueva) reemplaza a
  `ACTA_SINAC_modelo.xlsm` (borrada). La ruta va en
  `conciliacion.RUTA_MODELO_ACTA`.
- **`acta_conciliacion_excel.py`:**
  - `LineaActa` + `observacion_nc`, `abogado`, `valor_aceptado_tramite`,
    `centro_costo`, `cuenta_contable` y `valor_refacturar`, con sus prefijos
    en `_MAPA_COLUMNAS`;
  - propiedades `por_conciliar` y `sin_decidir`;
  - `_cuenta_sin_guardar`: resuelve las sumas y restas de celdas que todavía
    no tienen resultado guardado;
  - firmas leídas por columna (antes se cruzaba el cargo entre las dos de un
    mismo renglón);
  - `revisar()` usa lo por conciliar y devuelve `por_conciliar`,
    `aceptado_en_tramite`, `valor_refacturar` y `ratificado_sin_decidir`.
- **`acta_conciliacion_armar.py`:**
  - alias de la hoja del ingeniero en `_COLUMNAS_EPS`;
  - solo se leen las hojas visibles;
  - `tipo_escrito` normaliza ADM / MIX / MED;
  - `armar()` y `desde_acta()` llevan las columnas nuevas;
  - el escritor pone el pendiente por conciliar, el ratificado `=M−N−O`, la
    fecha como fecha y `VALOR A CONCILIAR = M{total}`;
  - no repite el rótulo TOTAL y respeta los paneles A12;
  - `_escribir_firmas` y `_ajustar_el_texto`.
- **Base de datos:**
  - `MesaLineaRecord` + `valor_aceptado_tramite`, `abogado`,
    `valor_refacturar`, con la propiedad `por_conciliar`;
  - `MesaConciliacionRecord` + `firmas` (JSON);
  - la migración en `app/main.py` sale de `COLUMNAS_NUEVAS_MESA`.
- **`mesa_conciliacion.py`:**
  - ratificado automático al escribir acepta, levanta o texto;
  - `guardar_firmas`, `firmas_de`, `firmantes_usados`;
  - `a_acta` llena la observación de la nota crédito y pone N/A.
- **Rutas:**
  - `PUT /conciliaciones/mesa/{id}/firmas`;
  - `GET /conciliaciones/mesa/firmantes?nit=`;
  - `valor_refacturar` en `LineaMesaIn`.
- **Pantalla:**
  - columnas Por conciliar, Ratificado (calculado) y Refacturar; el abogado
    va bajo la factura;
  - filtro (`mesaFiltrar`) y sección de firmas;
  - insignias por `data-celda` y no por número de columna;
  - títulos de la tabla legibles.
- **Pruebas y documentación:**
  - `tests/test_services/test_acta_modelo_2026.py` y
    `tests/test_models/test_migracion_mesa_2026.py`;
  - se adaptaron las de la plantilla, el armador y la mesa;
  - `docs/CONCILIACION_MESA_Y_ACTA.md` es nuevo.
