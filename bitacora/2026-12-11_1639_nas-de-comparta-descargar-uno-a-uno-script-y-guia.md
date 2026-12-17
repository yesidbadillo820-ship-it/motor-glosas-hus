### NAS de Comparta: descargar uno a uno (script y guía) (11-12)

Frente: auditoría Clínica Guane – Comparta (sección 5.12 de las decisiones).

**El pedido (10-12 y 11-12).** Yesid saca información de Comparta desde un enlace
compartido del NAS de ellos (un QNAP en la red, sin conexión segura). La página muestra
los archivos de a 100, cada uno con su ícono de descarga, y Chrome los bloquea como
«descarga no segura». Pidió un script que los baje uno a uno al disco E:, y que sirva en
otro PC. Después preguntó cuánto tardarían 7.000 archivos, y por último pidió «todos los
comandos, todo el paso a paso bien detallado» y una guía en Word.

**Lo que se entregó (por el chat, no está en el repositorio):**
- `DESCARGAR_UNO_A_UNO_NAS_v2.js`: se pega en la consola de Chrome, sobre la página del
  NAS. Da clic en el ícono de cada renglón, con 1,5 segundos de pausa, y pasa solo de
  página.
  - Si se corta, al pegarlo otra vez sigue donde iba sin repetir: guarda el avance en el
    propio Chrome, por enlace.
  - Sirve también con listas que solo dibujan los renglones que se ven, como las de los
    NAS QNAP.
  - Al final compara con lo que dice el NAS («Mostrar elemento : 1 - 100 Total: N»), avisa
    la página que no cuadra (una carpeta o un archivo sin extensión no se baja) y deja la
    lista `LISTA_DESCARGAS_NAS.tsv`, que se abre con Excel.
  - No envía nada fuera del equipo (GC-03).
  - La versión 1, del 10-12, solo bajaba la página que estaba a la vista.
- `GUIA_DESCARGA_NAS_COMPARTA_11122026.docx`: 13 páginas, en Bookman Old Style y sin el
  membrete de SINAC, como el informe de esta auditoría (GC-09). Lleva:
  - los 9 pasos;
  - los comandos de PowerShell, todos en sesión normal sin administrador: la carpeta en
    E:, que el PC no se duerma, revisar que todo llegó y ver el avance;
  - los avisos del script, con qué hacer en cada uno;
  - los problemas frecuentes, la seguridad y cómo se probó;
  - un anexo con el script completo.
  - La carpeta `E:\NAS_COMPARTA\ENLACE_01` (una por enlace) **la propuso Claude**.

**Tiempos que se le dieron.** Los clics toman unos 1,9 segundos por archivo: 7.000 son
unas 3 horas y 40 minutos. Lo que manda es el peso y la red. Si fueran unos 250 GB, con
1 Gbps es cerca de 1 hora; con 100 Mbps, unas 6 horas; por VPN, más de un día. La guía
dice que cronometre la primera página y multiplique.

**Cómo se probó.** En el contenedor, con Chrome automatizado, contra cuatro páginas
hechas para imitar el NAS:
- una de 36 archivos en 3 páginas;
- dos de 30 en una sola página (cuadrícula y tabla);
- una de 136 en 2 páginas de 100, que dibuja los renglones a medida que se baja, con una
  carpeta y dos renglones idénticos.

En las cuatro bajó todo, sin repetir ninguno, también cortándolo a la mitad y pegándolo
otra vez. Con la carpeta avisó «el NAS muestra 100 y se recorrieron 99».
- **No probado:** con el NAS de verdad (por eso la guía pide un piloto en el paso 5). Los
  comandos de PowerShell tampoco se corrieron aquí, porque no hay Windows.

**Aviso que se le dio (GC-01).** Antes de bajar, confirmar que no son los mismos archivos
de las descargas del 18-11 (`D:\download_2026-11-18_08-34-58` y `…_08-33-05`). La regla
dice «No dupliques los 250 GB».

**14-12: la primera corrida con el NAS de verdad, y la versión 3.** Yesid la corrió en el
otro PC (carpeta `E:\NAS_COMPARTA\ENLACE_01`; Chrome bien configurado, sin preguntar dónde
guardar). Mandó fotos: la consola decía «SIN ÍCONO» en todos los renglones, la carpeta seguía
vacía y el contador de PowerShell marcaba 0 archivos. El script no encontraba el ícono de
descarga del NAS real: buscaba solo ciertas etiquetas (a, button, img, span…), y en el NAS el
ícono debe ser otra cosa (lo más probable, un recuadro con dibujo de fondo). Además, el pie
del NAS dice «Mostrar elemento : 51 - 550 Total: 500» en la página 2 de 10: las páginas se
repiten, y la versión 2 habría bajado el mismo archivo en varias páginas.

Se le entregó `DESCARGAR_UNO_A_UNO_NAS_v3.js`:
- busca el ícono por su posición en pantalla, como un clic de verdad (lo que haya bajo la
  columna «Acción» en ese renglón y tenga la manito o un dibujo);
- si el NAS abre la descarga en ventana nueva, la baja por un marco escondido, porque Chrome
  bloquea las ventanas que abre un script;
- no repite un archivo que ya bajó, aunque salga en otra página;
- con el primer archivo pregunta si llegó a la carpeta; si no llegó, o si en los 3 primeros
  renglones no encuentra el ícono, para y muestra un DIAGNÓSTICO (sin nombres de archivos)
  para mandarle a Claude en foto;
- guarda su avance aparte del de la versión 2, que quedó marcado todo «sin ícono».

Probado contra páginas simuladas:
- una como la del NAS, con ícono de fondo, descarga en ventana nueva y páginas que se repiten:
  con 500 archivos bajó los 500 sin repetir, pero no supo pasar de página. Las páginas
  repetidas se ven iguales: se corrigió mirando también el «Mostrar elemento». Con 120
  archivos, después del arreglo: 120 de 120, sin repetir, con corte y «Listo»;
- la de 136 que se dibuja al bajar: 135 de 135, con corte. Avisó la carpeta;
- la de 36 en 3 páginas: 36 de 36, con corte;
- las dos paradas: sin ícono, y primer archivo que no llega.

La de 500 no se volvió a correr después del arreglo. **Falta el NAS real.**

**14-12, en la tarde: lo que funcionó con el NAS de verdad.** En ese PC no se pueden recibir
archivos, así que todo se escribió a mano en la consola. Con una foto del ícono por dentro
(«Inspeccionar») se vio cómo está hecha la página del NAS:
- la lista es una tabla de ExtJS 3 (`x-grid3-row`);
- en la columna «Acción», cada renglón trae su propio enlace de descarga,
  `<a href="/share.cgi?ssid=…&openfolder=forcedownload&…&fid=…">`, con un `div.actDownload-cls`
  adentro;
- el clic a mano sí bajó el archivo a `E:\NAS_COMPARTA\ENLACE_01`.

Ya no hizo falta dar clics. Bastó un script de 11 renglones, que se escribe a mano y solo
lleva comillas dobles:
- toma todos los `a[href*=forcedownload][href*=fid]` y los baja uno por uno, cada 1,5 s, por
  un marco escondido;
- pregunta desde cuál empezar, por si se corta;
- deja por fuera el botón «Descargar todo», que no trae `fid`.

Lo que pasó al correrlo:
- Probado antes contra una página simulada: 500 de 500, y desde el 451 bajó solo los últimos 50.
- En el NAS real arrancó bien: «1 de 478, 2 de 478…».
- El NAS dice «Total: 500». Los 22 que faltan son renglones sin enlace de descarga (quizá
  carpetas); falta verlos.
- Las versiones 2 y 3 (clic por posición) quedan de respaldo: la 2 editada a mano marcaba
  «pedido» sin bajar nada.

#### PENDIENTE
- **Yesid:**
  - al terminar, contar que lleguen los 478 a la carpeta y listar los 22 renglones sin
    enlace, para bajarlos a mano o ver si son carpetas;
  - confirmar si son los mismos archivos de las descargas del 18-11.
- **Lo propuso Claude, decide Yesid:** si el script se va a volver a usar, guardarlo en
  `tools/auditoria_documental/` con su prueba contra las páginas de práctica. Hoy solo
  existe en el chat del 11-12.

#### LO QUE SIGUE
- **Lo propuso Claude:** pasar la guía en Word al método de los enlaces, que es más corto
  y no depende de dónde queda el ícono.
- Con lo que salga del piloto, ajustar el script si el NAS real se porta distinto de las
  páginas de prueba. Por ejemplo, si la lista está en un marco aparte (la guía ya dice qué
  hacer) o si el ícono es otro.
- Luego, seguir con la lista A: radicar la 580254 y después FOMAG 585876.

#### CHANGELOG
- Sin cambios de código en el repositorio. Los dos archivos se entregaron por el chat.
