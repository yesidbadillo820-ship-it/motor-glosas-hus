### El motor para otras IPS: qué hay hoy y qué falta (12-11)

**Lo que pidió Yesid el 12-11-2026 (4:22 p. m.):** «y tambien quisiera ver una version
global no solo para la ese hus si no por si quisiera venderla a otras IPS como
quedaria». **No se construyó nada.** Esta nota es la respuesta, con lo que hay en el
código y en el plan. Lo que sigue lo decide él (P-204).

**Ya estaba pensado.** No es una idea nueva en este repositorio:

- El plano maestro de SINAC OS (28-07) y su Contrato de Construcción tienen un hito
  para eso: **H7, «Una institución nueva queda instalada en una jornada»**. Son 13
  tareas (10 nuevas) y 26 jornadas, en la segunda entrega. Está en el Anexo I de
  `docs/CONTRATO_CONSTRUCCION_SINAC_OS.md`.
- En el motor hay una pieza de antes, `app/services/tenancy.py`, que se presenta así:
  «prepara el terreno para vender el mismo sistema … a múltiples hospitales». Trae
  dos instituciones escritas: el HUS y un «Hospital Demo».

**Pero hoy el motor es de un solo hospital.** Contado el 12-11 sobre el código:

| Qué se miró | Qué hay |
|---|---|
| Tablas que separan los datos por institución | 0 de 64 |
| Pantallas o rutas que usan la pieza de «varias instituciones» | Ninguna: está puesta y nadie la llama |
| Archivos del motor que nombran al HUS | 127 de 363 (878 renglones) |
| Archivos de las pantallas que nombran al HUS | 22 de 27 |
| Renglones del motor con la frase «… NO ACEPTA GLOSA» y el nombre del hospital | 94 |
| Archivos del motor que nombran a Dinámica Gerencial (DGH) | 50 |
| Archivos del motor con rutas del PC de cartera o del servidor del hospital | 16 |
| Nombre, NIT o logo de la institución que se puedan cambiar sin tocar el código | No hay |

«Nombrar al HUS» cuenta también los números de factura de ejemplo, que empiezan por
HUS: es un tope, no la cuenta exacta de lo que habría que cambiar.

**Cómo quedaría para otra IPS.**

- **Lo que le sirve igual:** las normas, que son nacionales; el menú por etapas; la
  bandeja y los plazos; la conciliación; los validadores de RIPS y de FURIPS; los
  informes; y los robots de los portales de las entidades, cada IPS con sus claves.
- **Lo que es de cada IPS, y hoy está escrito a mano para el HUS:** el nombre, el NIT
  y la ciudad que salen en los escritos; el membrete; sus entidades, contratos y
  tarifas; sus usuarios; el programa de facturación al que se le entregan las
  objeciones (en el HUS es DGH; otra IPS tiene otro); y las carpetas de los soportes.

**Dos maneras de venderlo.** *Lo propuso Claude; no está decidido.*

1. **Una instalación por IPS.** El mismo motor en un equipo de la IPS, con una «ficha
   de la institución». Es lo más parecido a lo que hoy funciona en el PC de cartera,
   y cada IPS guarda sus propios datos.
2. **Una sola plataforma para todas, por internet.** Es el H7 completo: los datos
   separados por institución, otra base de datos y cifrado por institución. Es más
   obra, y los datos de pacientes de varias IPS quedan en un mismo sitio.

Las dos empiezan por lo mismo: sacar el nombre del hospital del código y ponerlo en
una ficha. Es la primera tarea del H7 (`PLA-01`).

**Lo que decide Yesid, y no Claude** (P-204):

- cuál de las dos maneras, o las dos;
- **de quién es el programa y si se puede vender.** Se hizo para el HUS. Eso lo dice
  el contrato, y se mira con un abogado: en el código no está;
- cómo se tratan los datos de los pacientes (Ley 1581 de 2012) si queda por internet;
- el nombre con que se vendería.

#### PENDIENTE

- **P-204**, lo que decide Yesid.

#### LO QUE SIGUE

- Si Yesid lo ordena: la ficha de la institución (que el nombre, el NIT y el membrete
  salgan de un solo sitio) y una demostración con una IPS ficticia, para mostrarla.
  La copia de prueba ya tiene 7.613 glosas ficticias que servirían.

#### CHANGELOG

- Ninguno: no se cambió código.
