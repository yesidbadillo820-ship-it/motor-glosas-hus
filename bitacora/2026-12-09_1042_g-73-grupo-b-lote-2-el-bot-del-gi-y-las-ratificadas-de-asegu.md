### G-73 grupo B, lote 2: el bot del GI y las ratificadas de aseguradora (09-12)

Del grupo B del informe, Yesid escribió el 09-12-2026: «B: confirmo todas». Este lote
hace cinco puntos, cada uno con su prueba. Rama `opencode/g73-grupo-b-lote-2`, PR en
borrador contra `motor-glosas`.

**P-11 · El bot del GI no pisa el paquete de otra entidad.** El 07-10, al ponerles a las
de COOSALUD el GI-33-5531-2026, `tools/armar_gi_notificacion.py` casi reemplaza el PDF del
Dispensario con ese mismo número. Ahora, antes de escribir nada, mira la carpeta de cada
GI. No arma si pasa una de estas dos cosas:
- su SOPORTES trae pantallazos de facturas que no son de estas filas;
- ya hay un `<GI>.pdf` sin pantallazos al lado, así que no se sabe de quién es.

En ese caso dice de qué facturas es la carpeta (y de qué entidad, por el nombre de los
pantallazos), da el comando para armarlo en otra carpeta sin dejar de buscar los
pantallazos (`--raiz` y `--buscar-tambien`), y no crea ni cambia nada. El mismo GI para
el Dispensario y para COOSALUD tampoco corre.

**P-242 · Los pantallazos de SOPORTES con el nombre corto.** El comando del GI los copia
ya como `HUS570247.png` (el prefijo y el número de la factura), y no
`HUS570247_20261123_102904.png`. Es así en todos los GI, de COOSALUD y del Dispensario:
- el pantallazo que el auditor puso a mano en SOPORTES toma ese nombre, sin duplicarse;
- si una factura trae dos pantallazos distintos, el segundo es `HUS570247 (2).png`;
- el original del robot no se toca, y correr el bot otra vez lo sigue hallando.

**P-12 · Por la Z:, o por la ruta larga.** Escrita `\\Prime\…`, la ruta de un pantallazo
dentro de SOPORTES de un GI de octubre llega a 261 letras; Windows no pasa de 259 y el bot
no lo ve. Ahora:
- `tools/carpeta_gi_gr.py` entra primero por `Z:\` y, si el PC no tiene esa letra, por
  `\\?\UNC\Prime\servidor_cartera_glosas`;
- una carpeta que se le escriba como `\\Prime\…` también se lee en su forma larga, y lo
  mismo hace el bot del GI;
- la ruta de la copia en Z: quedó escrita en `docs/CONTEXTO_COOSALUD.md`: el mes del
  cierre en VCO, COOSALUD, RESPUESTA GLOSA INICIAL y el GI con su SOPORTES, como el
  GI-33-5595-2026.

**P-275 · La ratificada de una aseguradora la contesta el motor.** La importación del
libro y «⚡ Preparar el día» le escribían la plantilla de ratificada sin mirar la entidad.
Ahora la de una aseguradora o una ARL entra RATIFICADA, sin escrito, y va al análisis
como las iniciales, igual que la extemporánea desde MG-30. Las de las EPS siguen con la
plantilla.

**P-254 · Sin motivo, la plantilla.** POSITIVA ratifica con una fórmula que no dice
ningún motivo («…ha sido ratificado… entra al PROCESO DE CONCILIACIÓN»). En el libro del
17-11 fueron 12 grupos ($ 4.687.471) que iban a la IA sin nada que refutar. Ahora:
- si la ratificación de una aseguradora es solo esa fórmula, va el texto fijo de
  ratificada, sin la IA, y en «Revisado» queda dicho;
- si dice algo más, o llegó recortada, la IA analiza el motivo, como antes.

#### PENDIENTE
- Las ratificadas de aseguradora que ya tenían la plantilla quedan como están. Para
  rehacer una, se usa «Re-analizar».
- La carpeta del GI que arma el motor al «Marcar radicada» (`app/services/carpeta_del_gi.py`)
  guarda lo que se subió con su sello de hora, porque una factura puede traer pantallazo,
  PDF y ZIP. No se le cambió el nombre: P-242 hablaba del comando del GI. Si también la
  quiere con el nombre corto, se hace.
- La fórmula sin motivo que se reconoce es la de POSITIVA. Si otra aseguradora ratifica
  con otra fórmula, se agrega a `FORMULAS_SIN_MOTIVO` (`app/services/glosa_ratificada.py`)
  con su texto real.
- Los otros 7 puntos de B que faltan:
  - P-182 y P-305, «Las mías / Todas» y la campana;
  - P-184, radicar por envío y las urgentes primero;
  - P-192, MUTUAL enviada completa;
  - P-198, «Registro de actividad»;
  - P-201, la papelera;
  - P-270, el Excel ordenado.

#### LO QUE SIGUE
- La primera ratificada de POSITIVA que llegue en el libro: mirar que entre sin la
  plantilla y que el motor le ponga el texto fijo («Revisado» lo dice).
- El primer GI que se arme con el bot: mirar en SOPORTES los nombres cortos.
- Grupo B, lote 3.

#### CHANGELOG
- `tools/armar_gi_notificacion.py`:
  - `paquete_ajeno` y el freno antes de escribir (P-11);
  - el mismo GI para las dos entidades no corre;
  - `nombre_en_soportes`, `RE_SOPORTE_GI` y `es_soportes_de_un_gi` (P-242);
  - `forma_larga` en `--raiz` y `--buscar-tambien` (P-12).
- `tools/carpeta_gi_gr.py`: `RAICES_Z` con la Z: primero y la red en su forma larga;
  `--raiz-z` también va larga. `app/services/bots_hus.py`: la ayuda de esa casilla.
- `app/services/texto_fijo_detector.py`: `la_ratificada_la_contesta_el_motor`, y
  `clasificar_texto_fijo` devuelve None para la ratificada de una aseguradora (P-275).
- `app/services/recepcion_service.py`: `ratificada_al_motor` y `con_texto_fijo`;
  `_nota_del_tecnico` sale del bloque que lo repetía.
- `app/services/glosa_ratificada.py`: `ratificacion_sin_motivo` y `FORMULAS_SIN_MOTIVO`.
  `app/services/glosa_service.py`: la ratificación sin motivo de una aseguradora va por la
  plantilla (P-254).
- Pruebas nuevas:
  - `tests/test_services/test_la_ratificada_de_aseguradora_sin_motivo.py` (12);
  - en `test_armar_gi_notificacion.py`: `TestElNombreCortoEnSoportes`,
    `TestNoPisaElPaqueteDeOtraEntidad` y `TestLaRedSeLeeLarga`;
  - en `test_carpeta_gi_gr.py`: la Z: primero y la forma larga;
  - en `test_recepcion_ratificada_sin_ia.py`: la de la aseguradora va al motor (la de la
    EPS sigue sin IA).
- Docs: `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y `docs/CONTEXTO_COOSALUD.md`.
