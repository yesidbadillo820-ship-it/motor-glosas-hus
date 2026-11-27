### Plan del fin de semana: errores tragados (A1 y A2) y el boceto de DAN azul noche (27-11) (Claude Code)

Yesid mandó el 27-11-2026 el plan del fin de semana, para hacer «de corrido, tarea por
tarea, sin parar a preguntar». Se mide contra la rama motor-glosas del commit 3be6b9b5.
La rama del tema es `opencode/errores-tragados`, sacada de `origin/motor-glosas`.

**Hecho:**

- **A1 · El medidor de errores tragados** (`tools/radiografia_errores.py`). Lista cada
  sitio donde el código atrapa un error y no hace nada que se vea, con su archivo, su
  línea y su clase (radicación, estado, plata o adorno). Tarda unos 4 segundos y deja
  `artifacts/revisar/errores_tragados.csv`, que no se sube al repositorio.
  - En la base medida da 296 en `app/` (el número del diagnóstico) y 569 contando
    `tools/`. Hoy daba 593 antes de A2.
  - Las cifras por archivo del plan no salen con ninguna forma de contar: se usa la
    del medidor.
- **A2 · Los cuatro robots de respuesta ya no dan por enviada una factura que el portal
  no confirmó.** Son FOMAG (ratificadas), SIMED, COOSALUD y DGH. Lo que el portal no
  confirma queda **NO_CONFIRMADA**, con la línea «[RADICACION] factura X: no se pudo
  <paso>» en el registro, y el resumen del lote cuenta cuántas quedaron así.
  - **SIMED.** «OK_SIN_DIALOGO» (el portal no dijo nada después del botón verde)
    ahora es NO_CONFIRMADA. El radicador del SIMED la daba por RADICADA porque el
    estado llevaba la palabra «OK»; ahora solo cuenta el «OK» de verdad.
  - **SIMED, los soportes.** Si «Iniciar subida» no se deja oprimir, ya no se calla:
    la factura sale NO_CONFIRMADA y dice qué objeción quedó sin soportes. Le pasó a la
    HUS564583 el 19-10.
  - **COOSALUD.** «TERMINADA_SIN_CARTEL» (no salió el cartel de cierre) ahora es
    NO_CONFIRMADA. El motor la contaba como éxito del lote, y `--saltar-csv` la
    saltaba como si estuviera cerrada; ahora se vuelve a mirar.
  - **SIMED y COOSALUD, el lote cortado.** Si la sesión no volvía, el lote se cortaba
    callado: la factura que iba y las que faltaban desaparecían del reporte. Ahora
    quedan en el reporte, las que faltaban como **SIN_INTENTAR**, para volver a
    correrlas.
  - **FOMAG (ratificadas).** Un renglón sin su ✓ ya no cuenta como hecho, y después
    de GUARDAR RESPUESTA se mira que Horus vuelva a la lista. Antes daba OK sin mirar.
  - **DGH.** «GRABADO_SIN_DIALOGO» ahora es NO_CONFIRMADA, con el aviso de la factura.
  - **Los errores callados que quedan** en los cuatro robots (93) son de adorno, y
    cada uno lleva escrita su razón (`# adorno: …`).
  - **Pruebas.** 31 pruebas nuevas con el portal simulado caído; antes del arreglo,
    19 fallaban y 5 no arrancaban. En el área de los robots pasan 957. Ningún robot se
    corrió contra un portal.
- **El boceto de DAN azul noche.** A mitad de A2, Yesid preguntó si se podían poner
  temas como los de unas imágenes y pidió mejorar a DAN: «cambiarlo de color hacerlo
  mas bonito no como si fuera echo por powerpaint y de color azul oscuro blanco y
  negro». Se le hizo un boceto, sin tocar el motor: https://claude.ai/artifact/3Dg1qQRcubLUUp3uvewjpg.
  Trae los seis estados, el antes y el ahora, la barra, la caja de Analizar, el
  ingreso, el gorro de Navidad y ocho temas de muestra. Queda como P-265 en el
  registro.

#### PENDIENTE
- **P-265.** Lo decide Yesid:
  - ¿DAN queda así?
  - ¿Ojos azul hielo o ámbar?
  - ¿Qué temas entran?
  - ¿Va ahora o cuando se cierre el plan? El plan dejaba fuera «rediseñar la
    pantalla, la paleta o el gato de Navidad».

  Hay dos choques con lo que ya estaba decidido. El azul oscuro cambia PN-68, que
  pedía verde y azul del logo. Y el texto que pegó dice que la Navidad no repinte
  toda la aplicación, lo contrario de MP-12: mientras no diga otra cosa, sigue MP-12.
- **Los estados viejos en la lista de éxitos.** «OK_SIN_DIALOGO» y
  «TERMINADA_SIN_CARTEL» siguen en la lista de éxitos del motor
  (`FACTURA_LOTE_ESTADOS_EXITO` y la pantalla de Radicar) solo por los lotes viejos;
  ya nada nuevo los escribe. Quitarlos pintaría en rojo los lotes viejos que no se
  confirmaron. Lo decide Yesid.
- **La rama todavía no tiene PR.** Según el plan, el PR en borrador se abre al final
  (E3) y solo si la batería da VERDE.

#### LO QUE SIGUE
- A3 (el cerebro del dictamen), A4 (`app/main.py`) y A5 (la prueba de guardia). Luego
  la batería del bloque A, y los bloques B a E del plan, salvo que Yesid diga que DAN
  va primero.

#### CHANGELOG
- `tools/radiografia_errores.py` y `tests/test_tools/test_radiografia_errores.py`
  (nuevos); `.gitignore` con `artifacts/revisar/`.
- `tools/_sin_confirmar.py` (nuevo): `NO_CONFIRMADA`, `SIN_INTENTAR`,
  `aviso_radicacion()` y `resumen_sin_confirmar()`.
- `tools/responder_glosas_simed.py`:
  - `enviar_finalizar` devuelve NO_CONFIRMADA;
  - `subir_soportes_modal` devuelve el motivo;
  - `procesar_factura` lleva `sin_soportes`;
  - `main` anota la factura que tumba la sesión dos veces y el lote cortado.
- `tools/radicar_glosas_simed.py`: solo `resultado == "OK"` es radicada.
- `tools/responder_glosas_coosalud.py`:
  - `terminar_respuesta` devuelve NO_CONFIRMADA, con `SIN_CARTEL_DE_CIERRE`;
  - `--saltar-csv` sin TERMINADA_SIN_CARTEL;
  - el lote cortado.
- `tools/responder_glosas_fomag.py`:
  - `_guardar_fila` devuelve guardada, sin aviso o vacío;
  - `_horus_volvio_a_la_lista`, con `ESPERA_DEL_GUARDADO_S`;
  - `_set_page_size_max` devuelve el error;
  - `_filas_formulario` acepta `ilegibles`;
  - `_cargar_detalle_en_celda` devuelve False si el Guardar del cuadro no se deja
    oprimir;
  - `_esperar_adjunto` avisa cuando no ve «Adjunto cargado».
- `tools/responder_glosas_dgh.py`: `_responder_modal` devuelve NO_CONFIRMADA, y
  `procesar_factura` avisa con la factura.
- Las guías dicen NO_CONFIRMADA y SIN_INTENTAR:
  - `docs/CONTEXTO_DISPENSARIO_GLOSAS.md`;
  - `docs/CONTEXTO_COOSALUD.md`;
  - `tools/README_responder_glosas_fomag.md`, que además decía SIN_FORMULARIO donde
    el robot escribe NO_EN_PESTANA;
  - `tools/buscar_gi_facturas.py`.
- `tests/test_tools/test_robots_no_confirmada.py` (nuevo, 31 pruebas).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-265, pendiente.
