### COOSALUD radicación de noviembre: ¿están las facturas en \\prime? (18-12)

**18-12-2026.** Yesid volvió a la radicación de facturas de COOSALUD, la de facturas y no la de
glosas (sección 2.7 de `docs/DECISIONES_DEL_AUDITOR.md`). Subió `Radicacion_coosalud_noviembre.xlsx`
y pidió: «primero necesito identificar si todas esas facturas estan en
\\prime\RADICACION_2026\11. NOVIEMBRE 2026 - SOPORTES RADICACION\COOSALUD».

- **El Excel** es la radicación de DGH:
  - 2.914 facturas distintas, sin repetidas, de la HUS571446 a la HUS586054;
  - 304 consecutivos de radicación, todos «Radicado_Entidad» a COOSALUD;
  - radicadas del 06 al 10-11-2026, por $10.279.990.220;
  - 2.902 tienen la fecha de la cuenta por cobrar en octubre de 2026 y 12 en noviembre.
- **La nube no ve `\\prime`**, así que se le dio un programa que corre en el PC:
  `cruce_prime_coosalud_noviembre.py`, versión 2026-12-18. Se le mandó por el chat, y el comando
  lo copia a la carpeta de salida antes de correrlo.
  - **Solo lee `\\prime`.** Recorre la carpeta COOSALUD de noviembre, también las rutas de más de
    260 letras, y va diciendo cuántas carpetas lleva.
  - **Lo que dice de cada factura del Excel:**
    - si tiene su carpeta HUSnnn, en qué gestora y en qué ENV;
    - si está en la carpeta ENV de su consecutivo;
    - si está en dos o más carpetas;
    - qué archivos tiene: FEV, XML, RIPS, CUV y acuse;
    - si no tiene carpeta, si por lo menos está la carpeta del ENV de su consecutivo.
  - **También saca** las carpetas de factura que no están en el Excel y los consecutivos que no
    tienen carpeta ENV.
  - **Lo que deja**, en `D:\USUARIO CARTERA\Documents\RADICACION COOSALUD NOVIEMBRE 18-12-2026`
    (G-46):
    - `FACTURAS_EN_PRIME_COOSALUD_NOVIEMBRE_<fecha>.xlsx`, con las hojas RESUMEN, TODAS,
      NO_ESTAN, EN_DOS_O_MAS y SOLO_EN_PRIME;
    - el inventario de `\\prime` en CSV;
    - `RESUMEN_PARA_EL_CHAT_PRIME_COOSALUD_<fecha>.txt`.
  - **Que el ENV sea el consecutivo de DGH es una suposición de Claude**, sin comprobar: la
    columna lo mide, y la corrida de verdad lo dirá.
- **Se probó** con el Excel de verdad y unas carpetas inventadas: con su carpeta, en dos carpetas,
  con otro ENV, con solo el acuse en DESCARGAS DE ACUSE, sin nada y una carpeta que no está en el
  Excel. Todas salieron como debían. El programa es solo ASCII y se revisó con Python 3.11.
- **Privacidad:** el Excel de Yesid y el programa quedaron en el espacio de trabajo de la sesión.
  No van al repositorio, porque trabajan con datos reales de un solo auditor (ítem 10).

#### PENDIENTE

- **Yesid** (PowerShell, sesión normal, sin administrador): bajar
  `cruce_prime_coosalud_noviembre.py` a Descargas, correr el comando del chat y pegar el
  resumen. El comando busca el programa y el Excel en Descargas, Documentos y Escritorio.

#### LO QUE SIGUE

- Con el resumen de verdad: decir cuáles faltan y dónde buscarlas. Si faltan, mirar también las
  carpetas de octubre y de diciembre, porque casi todas las facturas son de octubre.
- Después, lo que Yesid pida para radicar las de noviembre con el robot de COOSALUD (CO-34 a
  CO-45).

#### CHANGELOG

- Sin cambios de código en el repositorio: solo esta nota.
