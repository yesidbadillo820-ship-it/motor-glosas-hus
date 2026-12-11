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

#### PENDIENTE
- **Yesid:**
  - correr el piloto del paso 5 en el PC del disco E: y contar cómo le fue con el NAS
    real (si sale un aviso o un error rojo, mandar la captura);
  - confirmar si son los mismos archivos de las descargas del 18-11.
- **Lo propuso Claude, decide Yesid:** si el script se va a volver a usar, guardarlo en
  `tools/auditoria_documental/` con su prueba contra las páginas de práctica. Hoy solo
  existe en el chat del 11-12.

#### LO QUE SIGUE
- Con lo que salga del piloto, ajustar el script si el NAS real se porta distinto de las
  páginas de prueba. Por ejemplo, si la lista está en un marco aparte (la guía ya dice qué
  hacer) o si el ícono es otro.
- Luego, seguir con la lista A: radicar la 580254 y después FOMAG 585876.

#### CHANGELOG
- Sin cambios de código en el repositorio. Los dos archivos se entregaron por el chat.
