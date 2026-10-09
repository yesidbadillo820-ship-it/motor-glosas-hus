### Las bases de DGH las recuerda el PC, no el chat (09-10, tarde)

Yesid, cansado de volver a subir las bases de DGH: «Cuando el contenedor se
reinicia, se borran — quiero ya mismo implementado una solución». Y: «también
en tu cerebro, para que no me ande preguntando la misma chingadera cada vez
que suba un trabajo».

La causa es real y no se puede cambiar desde aquí. Los archivos que se suben a
un chat viven en una máquina de la nube que se borra. Se comprobó en este
mismo chat: las bases que Yesid subió antes del 07-10 (la BASE_DGH_109, los
errores, el MASIVO del 08-09) ya no estaban. Lo que sí queda es lo que está en
el PC de cartera y lo que está escrito en el repositorio. La solución tiene
esas dos patas.

**1. El PC recuerda qué factura trae cada base.** `tools/filtrar_base_dgh.py`
tiene ahora `--buscar`. Busca solo los exports de DGH (`DGReport*`,
`*SERVICIOS*FACTURADOS*`) en Descargas, Escritorio y Documentos, con todas sus
subcarpetas y también los del OneDrive. Ya no hay que decirle cuál base usar
ni dónde está. El comando es siempre el mismo:

```
cd C:\motor-glosas\repo
py tools\filtrar_base_dgh.py --buscar --lista "<el TXT de facturas del paquete>"
```

- Guarda en el PC qué facturas trae cada base, en
  `%LOCALAPPDATA%\MotorGlosas\catalogo_bases_dgh.json`. La primera vez lee
  cada base entera (unos minutos por base) y avisa cada 250.000 filas que
  sigue vivo. Después solo relee las nuevas o cambiadas. La memoria se guarda
  base por base, así que si se corta, lo leído no se pierde.
- Cada factura sale de UNA sola base: la del archivo más nuevo que la trae
  completa. Si otra base la trae distinta (otros códigos u otros valores), lo
  avisa y la hoja ORIGEN la marca «NO: REVISAR». La fecha del archivo no
  siempre es la del export, así que eso lo decide el auditor.
- Para lo que no encuentra, dice por qué falta. Si cae en un hueco de la base
  («salta de HUS364738 a HUS377597»), hay que bajar ese tramo. Si cae donde la
  base sí trae facturas, hay que buscarla en DGH por el número. Si ninguna
  base llega a esa fecha, dice el rango que hay que bajar. Solo mira bases de
  la misma entidad (por el NIT).
- `--ver-catalogo` muestra qué bases hay en el PC y qué rango trae cada una.

**El caso que lo enseñó.** La base que se armó hoy juntando 5 exports a mano
traía 54 servicios dos veces: el export del 15-09 con el insumo FMQ0463 y el
del 22-09 con el mismo servicio como FMQ3370-1. Por eso DGH rechazó 7
renglones del LOTE 01. Ahora, también con las bases dadas a mano, cada factura
sale de una sola base.

**Otros arreglos que salieron de la revisión en contra (19 agentes):**
- un error de lectura (archivo abierto en Excel) se reintenta en la siguiente
  corrida;
- la memoria no olvida las bases que una corrida no miró;
- si la salida está abierta en Excel, lo dice y no la guarda en otra carpeta;
- los organizadores (`organizar_cargue_masivo_coosalud.py` y el de la Suite)
  ahora conservan la fecha que trae el ZIP, para que una base vieja recién
  sacada del ZIP no parezca la más nueva.

Probado con datos armados (29 + 2 pruebas) y con el caso real: la base del
09-10 puesta como si estuviera en el PC da las mismas 48.008 filas que el
filtro de siempre. El consolidado la lee igual. El diagnóstico dice
exactamente lo que pasaba: 11 facturas en el hueco de marzo y abril de 2025 y
la HUS356346 de verdad ausente. Gate VERDE (17.585 y luego más pruebas).

**2. El «cerebro».** La receta fija de COOSALUD
(`docs/CONTEXTO_COOSALUD.md`, sección 3.1) dice el comando de siempre, que no
se pregunta cuál base, y que nunca se juntan bases a mano. Además se está
armando `docs/DECISIONES_DEL_AUDITOR.md` con las decisiones que Yesid ya tomó,
para que ningún chat las vuelva a preguntar (va en su propio frente).

#### PENDIENTE

- El `--buscar` llega al PC cuando el PR se fusione y se corra
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal).
  Antes de eso, el PC no lo tiene.
- La primera corrida de `--buscar` en el PC lee todas las bases (las de 77 y
  86 MB tardan varios minutos cada una). Hay que avisarle a Yesid antes de
  darle el comando por primera vez.
- `coosalud_todo.py` y `verificar_base_dgh.py` todavía buscan la base a su
  manera (solo Descargas, sin memoria). Pasarlos a la memoria del PC cuando
  se toquen.

#### LO QUE SIGUE

- Darle a Yesid el comando con `--buscar` en el próximo paquete, con la ruta
  real del TXT de facturas.

#### CHANGELOG

- `tools/filtrar_base_dgh.py`: modo `--buscar` y `--ver-catalogo`, opciones
  `--raiz` y `--catalogo`. Funciones nuevas: `buscar_bases`,
  `actualizar_catalogo`, `elegir_bases`, `armar_salida`,
  `diagnosticar_faltantes`, `alinear` y `acomodar`. La memoria guarda las
  facturas de cada base con una firma de sus servicios y el NIT. Con bases a
  mano rige lo mismo: una factura, una sola base; columnas acomodadas por
  nombre; hoja ORIGEN.
- `tools/organizar_cargue_masivo_coosalud.py` y
  `tools/suite_cartera_hus/nucleo/archivos.py`: `os.utime` con la fecha del
  ZIP.
- Pruebas: `tests/test_tools/test_filtrar_base_dgh_buscar.py` (29) y
  `tests/test_tools/test_zip_conserva_fecha.py` (2).
- `docs/CONTEXTO_COOSALUD.md` §3.1: el comando fijo, las bases del PC con su
  rango, el hueco de marzo y abril de 2025, y la prohibición de juntar bases a
  mano.
