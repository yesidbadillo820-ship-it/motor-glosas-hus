### Cómo va cada entidad y el Excel de lo enviado (01-12)

**01-12-2026.** Yesid pegó una propuesta escrita por otra IA: «en lugar de analizar
factura por factura, subir un Excel organizado por EPS y que el sistema agrupe, arme el
plan de trabajo, redacte los argumentos […], junte los soportes en una carpeta, deje
todo listo para radicar y guarde el registro de qué se envió, cómo y cuándo». Venía
con la foto de «Subir Excel».

**Lo que se le contestó.** Casi todo eso ya está en el motor desde el 06-11 (G-47):
- «Subir Excel» lee y revisa el libro de Cartera y agrupa por entidad;
- «Importar a la bandeja» pone a la IA a redactar, con la autorización de Yesid;
- la carpeta del GI junta la evidencia;
- «Marcar radicada» y los robots dejan todo listo para radicar.

Arrancar un proyecto aparte, como decía la propuesta, era empezar de cero. Faltaban
tres cosas:
1. ver cómo va cada entidad, no solo qué sigue;
2. un solo Excel de lo enviado;
3. radicar por entidad, todo lo LISTO de una vez.

Se le señaló también lo que no cuadraba en la propuesta:
- citaba la «Ley 1581 de 2008», y la de datos personales es la 1581 de 2012;
- decía que radicar con robot «no se recomienda», y el motor ya lo hace, con piloto y
  con orden;
- pedía el escrito en cuatro bloques, y eso es un cambio grande (las 207 reglas
  encadenadas). Además, lo asistencial es criterio clínico.

Yesid: «dale, arranque con la 1 y la 2».

**1. «Cómo va cada entidad, hoy».** Va en el resultado de cada libro, debajo de «Por
entidad». Por cada entidad, el motor cuenta en la base, al abrir el proceso, cuántas
glosas del libro van en cada paso:
- sin importar y sin analizar;
- sin calificar, NO LISTO y LISTO;
- respondidas, radicadas y cerradas.

Cada entidad tiene un botón que abre la Bandeja con solo esa entidad, y los números
de LISTO y NO LISTO abren esa pestaña. Abajo dice cuántas glosas del libro ya están en
el motor. No cambia ninguna glosa. Los libros de antes también sirven: el motor lee
una vez el libro que guardó. Si ya no lo tiene (guarda los últimos 50), lo dice.

**2. El Excel de lo enviado.** Lo baja el botón «Control de envíos», arriba en «Subir
Excel». En cada libro, «Lo enviado de este libro» baja solo lo de sus facturas. Trae
tres hojas:
- ENVIOS, un renglón por envío:
  - la fecha, la entidad, la factura y la glosa;
  - los valores y el GI;
  - el canal (correo, FTP de Salud Total, robot del portal o a mano) y el radicado
    de la entidad;
  - quién, dónde está la evidencia y si el archivo está en el disco;
- POR ENTIDAD, con los totales por canal;
- COMO SE ARMO, que explica de dónde sale cada dato.

No trae el nombre del paciente. Cada descarga queda en la auditoría.

**Lo propuso Claude y falta que lo confirme Yesid:**
- la glosa RATIFICADA no cuenta como cerrada, porque falta radicar su respuesta;
- la factura que el robot de MUTUAL SER envió completa cuenta como radicada; la
  enviada a medias, no;
- si una glosa está repetida en la base, cuenta la más adelantada, y una copia
  cerrada no tapa la otra;
- el canal del Excel sale de la frase con que cada camino del motor empieza la
  observación de la radicación. Lo que no empieza con ninguna se toma «a mano».

Se probó con datos armados a propósito: un libro con la forma del real, glosas en
cada estado y un envío por cada camino. Falta verlo con el libro real del 30-11.

#### PENDIENTE
- **Yesid:** fusionar el PR y correr
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, en sesión normal y sin
  bots corriendo.
- **Yesid:** abrir en «Subir Excel» el proceso del 30-11 (PRC-20261130-c9cb72) y mirar
  si «Cómo va cada entidad» cuadra con la Bandeja. Bajar «Control de envíos» y revisar
  tres renglones contra su carpeta del GI.
- Confirmar las cuatro propuestas de arriba, o decir cuál cambia.
- La 3 del 01-12: radicar por entidad (todo lo LISTO de una entidad con un solo GI y
  en un solo paso). Esa sí radica: va con piloto y con orden.

#### LO QUE SIGUE
- Con el libro real abierto, corregir lo que no cuadre, con su prueba.
- Arrancar la 3 cuando Yesid diga.

#### CHANGELOG
- `app/services/entrada_unica.py`: `Analisis.glosas_del_libro` (por entidad:
  `[factura, consecutivo, valor]`), `glosas_del_libro()` y `leer_glosas_del_libro()`.
  La revisión las guarda en el resultado del proceso.
- `app/services/procesos_entrada.py`: `detalle()` no le manda esa lista a la pantalla.
- `app/services/avance_del_libro.py` (nuevo):
  - `grupo_de()` usa las reglas de la Bandeja y de «Mi día» (`mi_dia`,
    `veredicto_guardado`, `radicacion_eps`);
  - `es_escrito()` deja fuera el letrero;
  - `glosas_del_proceso()` lee una vez el libro guardado de los procesos viejos, y
    solo si el proceso terminó;
  - `avance()` hace una consulta por cada 500 facturas y otra para los escritos sin
    veredicto. Para las facturas del robot de MUTUAL usa `envios_factura`.
- `app/services/control_de_envios.py` (nuevo):
  - `armar()` junta las glosas en RADICADA_EN_EPS, la última radicación confirmada
    del libro de los robots (`RadicacionEpsRecord`) y los envíos de «Subir Excel»
    (`EnvioFacturaRecord`), sin repetir factura;
  - `FRASES_DEL_MOTOR`, `canal_de()` y `gi_del_texto()`, que usa
    `carpeta_del_gi.consecutivo_valido`;
  - `a_excel()` arma las hojas ENVIOS, POR ENTIDAD y COMO SE ARMO.
- `app/api/routers/entrada_unica.py`:
  - `GET /entrada-unica/procesos/{id}/avance` responde con `AvanceDelLibroOut`, y con
    409 si el proceso no terminó;
  - `GET /entrada-unica/control-de-envios.xlsx` recibe `desde`, `hasta`, `entidad` y
    `proceso`; con fechas al revés, 400. Deja la auditoría `CONTROL_DE_ENVIOS_EXCEL`;
  - las dos son solo de coordinación.
- `app/models/schemas.py`: `GrupoDelAvanceOut`, `AvanceDeLaEntidadOut` y
  `AvanceDelLibroOut`.
- `static/v2/v2-entrada.js`:
  - `comoVaHtml`, `celdaComoVa`, `enlaceBandeja`, `cargarComoVa` y `bajarControl`;
  - el botón «Control de envíos» arriba.

  `static/v2/v2.css`: `.eu-comova-pie`, `.eu-total` y `.eu-cero`.
- `docs/ENTRADA_UNICA.md`: la sección del 01-12 y «Dónde está».
- Pruebas nuevas:
  - `tests/test_services/test_avance_del_libro.py` (26);
  - `tests/test_services/test_control_de_envios.py` (10), que incluye
    `test_cada_frase_sigue_en_su_archivo`;
  - `tests/test_api/test_entrada_unica_avance_y_control_api.py` (6);
  - `tests/test_frontend/test_subir_excel_como_va_cada_entidad.py` (14, con la tabla
    pintada en node).
- Batería (`bash scripts/verificar.sh`):
  - sobre `7e13400e` dio ROJO: 1 falló, 34.921 pasaron y 59 se saltaron. Falló
    `test_matriz_permisos`, por `POST /glosas/respuestas-guardadas`, que este cambio no
    toca: fallaba igual en la rama principal de la que salió (`5542f11c`), y la de ese
    momento (`d988c0b7`) ya traía el arreglo;
  - se trajo la rama principal con un merge (`65c8afe3`). Sobre eso dio VERDE: 34.976
    pasaron, 59 se saltaron y ninguna falló.
