### el bot que renombra el RIPS y el CUV (05-11)

Yesid pidió un bot que recorra carpetas y deje dos archivos de cada factura con
el nombre corto del paquete:

```
ResultadosDoker_HUS576137_141026084742091.json  ->  CUV_HUS576137.json
Rips_HUS576137.json                             ->  HUS576137.json
```

El número de la factura se conserva; lo que se quita es el pegote de fecha y
hora del final (el momento en que corrió el validador del Ministerio) y el
prefijo `Rips_`.

**El bot es `tools/renombrar_rips_cuv.py`**, con su doble clic
`tools/RENOMBRAR_RIPS_CUV.cmd` (sesión normal, sin administrador). No instala
nada: es puro Python de la librería estándar.

Tres cosas que se le pusieron a propósito:

- **Primero simula.** Sin `--aplicar` dice qué haría y no toca ni un archivo. El
  doble clic obliga a pasar por el simulacro antes de preguntar si se aplica.
- **Puede copiar en vez de renombrar** (`--copiar-a`). Es lo que hay que usar
  cuando el origen es el sistema de Facturación: ahí los originales se quedan
  quietos y la copia sale con el nombre nuevo.
- **No pisa nada y no borra nada.** Si el destino ya existe con otro contenido,
  lo reporta y sigue. Si de una misma factura hay dos validaciones, se queda con
  la más nueva y deja dicha la otra por su nombre. Correrlo dos veces no hace
  daño.

Deja un informe `.csv` con un renglón por archivo, para poder revisar sin fe
ciega: carpeta, nombre anterior, nombre nuevo, tipo y qué se hizo.

#### Lo que apareció al revisar y no estaba en el pedido

De los dos renombres, **uno arreglaba un problema real y el otro iba a causar
uno.** Se vio probando los nombres contra el armador de paquetes
(`tools/radicar_facturacion.py`), no suponiendo:

- **El CUV: arreglaba.** `ResultadosDoker_...json` no lo reconocía nadie. El
  armador lo dejaba «Sin clasificar» y la factura salía **SIN_CUV**, o sea que
  no se armaba. Con el nombre nuevo sí lo reconoce.
- **El RIPS: rompía.** `Rips_HUS576137.json` se reconocía; `HUS576137.json`, a
  secas, no. Las facturas iban a empezar a salir **SIN_RIPS**.

Y las carpetas de los envíos que el hospital **ya radicó con éxito**
(`ENV-225060-OK`, en el share) traen los nombres de otra forma:
`Rips_HUS487523.json` y `CUV_900006037_HUS487523.json`, con el NIT.

Se hizo lo que manda la regla del repositorio: **se aplica lo que pidió el
auditor** y se avisa en una línea. Pero además se arregló la causa, para que su
convención no rompa el resto: al armador se le enseñaron los dos nombres
nuevos, así que ahora reconoce `ResultadosDoker_...json` como CUV **sin
renombrar nada**, y un `HUS576137.json` pelado como RIPS. Un `HUS576137.zip` o
un `HUS576137.pdf` siguen sin contar como RIPS: la regla pide `.json`.

#### Las dos opciones quedaron marcables

Yesid lo pidió el mismo día: «que marque las dos opciones, que si va el NIT o
no va el ZIP». Así nadie tiene que tocar código si una entidad pide otra cosa:

| Opción | En `no` (por omisión) | En `si` |
|---|---|---|
| `--nit` | `CUV_HUS576137.json` | `CUV_900006037_HUS576137.json` |
| `--zip` | solo los archivos sueltos | además `HUS576137.zip` con los dos dentro |
| `--prefijo-rips` | `HUS576137.json` | `Rips_HUS576137.json` |

**El doble clic pregunta las dos primeras**, para marcarlas sin acordarse de
ningún comando. Y el bot dice en pantalla con qué se corrió, antes de empezar:
«CUV CON el NIT · RIPS sin el prefijo «Rips_» · CON ZIP por factura».

Las tres van en `no` por omisión, que es lo que pidió primero. El ZIP en `no`
es además lo que manda RF-10 («una carpeta, no un ZIP»); esto cierra el «si lo
pide, se agrega» que quedó abierto ahí para COOSALUD.

**Un defecto que cazó su propia prueba.** El ZIP se estaba llevando un
`HUS576137.json` que **no era el RIPS**, sino otro archivo que ya estaba en la
carpeta con ese nombre. Esa factura se habría radicado con el RIPS equivocado.
Se arregló en la causa: **una factura con algo por revisar no se empaqueta**, y
queda dicho en pantalla y en el informe. Las facturas sanas de al lado sí llevan
su ZIP.

#### PENDIENTE

- **Correrlo en el PC contra una carpeta de verdad** (mandamiento 12). Acá se
  probó con los dos archivos reales de la factura HUS576137 que Yesid subió al
  chat, y con casos armados a propósito; pero nunca contra una carpeta de mes
  completa de net22.
- **Decidir si se renombra en el sitio o se copia.** Los archivos viven en
  `\\172.16.32.83\factura_electronica_net22\...`, que es de Facturación, no de
  Cartera. Renombrar ahí les cambia los nombres a ellos. **Esto lo decide
  Yesid**, no el bot: mientras tanto el doble clic avisa y recomienda copiar.
- **Si alguna EPS exige el nombre con el NIT**, se corre con
  `--formato con-nit`. No se sabe todavía cuál lo exige y cuál no.

#### LO QUE SIGUE

- Meter este renombre dentro del paso 2 de «Radicar facturas» (armar paquete),
  para que el paquete salga ya con los nombres buenos y no haya que correr un
  bot aparte.

#### CHANGELOG

- `tools/renombrar_rips_cuv.py` (nuevo): recorre una carpeta y sus
  subcarpetas; `ResultadosDoker_HUS<n>_<marca>.json` → `CUV_HUS<n>.json` y
  `Rips_HUS<n>.json` → `HUS<n>.json`. Simulacro por omisión, `--aplicar` para
  hacerlo, `--copiar-a` para no tocar el origen, `--formato corto|con-nit`,
  informe `.csv`, aviso de avance cada 2.000 archivos. Código de salida 0 si
  todo bien, 1 si hay algo que revisar, 2 si la carpeta no existe. La carpeta
  del informe sigue G-42.
- `tools/RENOMBRAR_RIPS_CUV.cmd` (nuevo): doble clic, CRLF, obliga al
  simulacro antes de aplicar y avisa de net22.
- `tools/radicar_facturacion.py`: `clasificar_soporte()` reconoce
  `ResultadosDoker` / `ResultadosDocker` como `CUV` (prefijo nuevo) y un
  `HUS<número>.json` pelado como `RIP` (regla de forma, solo `.json`).
- `tools/README_radicar_facturacion.md`: tabla con los dos nombres nuevos y por
  qué antes salían `SIN_CUV` y `SIN_RIPS`.
- `tests/test_tools/test_renombrar_rips_cuv.py` (nuevo): 33 pruebas —los dos
  renombres, el recorrido de subcarpetas, el simulacro que no toca nada, el
  copiar sin tocar el origen, las dos validaciones de la misma factura, correrlo
  dos veces, el choque con un archivo distinto, el sobrante de una corrida
  anterior, las cuatro variantes del nombre del validador, los dos formatos, el
  informe, la carpeta de G-42 y los tres códigos de salida. Fixtures sintéticos:
  ningún dato de paciente entra al repositorio.
