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

**La corrida en el PC (18-12, 15:22).** Yesid la corrió y subió lo que salió.
- **No encontró el Excel.** En el PC se llama `Radicacion coosalud noviembre.xlsx`, con espacios,
  y está en la misma carpeta COOSALUD, no en Descargas. Así que sacó solo el inventario de
  `\\prime`: 3.844 carpetas, 31.028 archivos y 2.924 carpetas de factura, en 19 segundos y sin
  errores.
- **El cruce se hizo en la nube**, con ese inventario y el Excel que Yesid había subido. Se usó
  el mismo programa, con un lector del inventario. Del inventario salen 3.842 carpetas: las 2 que
  faltan están vacías. Las carpetas de factura son las mismas 2.924.
- **Resultado:**
  - **2.910 de las 2.914 tienen su carpeta**: KARIN 1.026, LILIANA 977 y SOFIA 907. Las 2.910 están
    en la carpeta ENV de su consecutivo, y los 304 consecutivos tienen su carpeta ENV. Queda
    comprobado que el número del ENV es el consecutivo de radicación de DGH.
  - **4 no tienen carpeta** ($8.848.272): HUS579214, HUS579398, HUS580286 y HUS581331, las 4 del
    consecutivo 238293. Su carpeta `SOFIA\ENV-238293-ok-c-dgh` solo trae `Thumbs.db` y
    `Vco - Cuentas Médicas.pdf`, sin IMG ni RIPS.
  - **14 están dos veces**, todas en `LILIANA\ENV-238594-OKDGH`. En `IMG\HUSnnn` solo está el XML,
    y en `Nueva carpeta\HUSnnn` están los 7 archivos. Esa carpeta del ENV trae además un
    `Acta Radicacion RAD-80_20241011_145952.pdf`, que es de 2024.
  - **3 tienen la FEV con el nombre mal escrito:**
    - `FEV _900006037_HUS573434.pdf`;
    - `FEV900006037_HUS577751.pdf`;
    - `FEV-900006037_HUS579475.pdf`.

    El robot lo corrige (CO-38).
  - **A la HUS581247 le falta el XML, y a la HUS581442 el CUV.**
  - Ninguna tiene acuse en `\\prime`, y no hay carpetas de factura que no estén en el Excel.
- **Lo que se entregó:** `FACTURAS_EN_PRIME_COOSALUD_NOVIEMBRE_20261218_152638.xlsx`, con la hoja
  ARREGLAR al principio (las 23, con qué pasa y qué hacer). Las demás hojas son RESUMEN, TODAS,
  NO_ESTAN, EN_DOS_O_MAS y SOLO_EN_PRIME.

**El Excel sencillo (18-12).** Yesid pidió «un resumen de las que si estan y de la que no estan y
de lo que se evidencio pero de forma mas sencilla». Se entregó
`RESUMEN_FACTURAS_PRIME_COOSALUD_NOVIEMBRE_18122026.xlsx`, armado con el mismo cruce y sin volver a
leer `\\prime`. Trae cuatro hojas:
- **RESUMEN:**
  - tres cifras grandes: el total, 2.914 por $10.279.990.220; las que sí están, 2.910 por
    $10.271.141.948; y las que no están, 4 por $8.848.272;
  - lo que se evidenció: 2.891 completas, 19 por arreglar y 4 que no están;
  - una tabla por gestora: KARIN 1.026, LILIANA 977 y SOFIA 911, con sus 4 que no están;
  - cómo se revisó.
- **NO_ESTAN**, **POR_ARREGLAR** y **SI_ESTAN**, con pocas columnas: factura, consecutivo (ENV),
  valor, gestora, lo que se evidenció y qué hacer.
- «Completa» quiere decir una sola carpeta, en su ENV, con FEV, XML, RIPS y CUV. Esa regla la
  propuso Claude, y no mira los archivos por dentro.

#### PENDIENTE

- **El equipo:**
  - armar las carpetas de las 4 del ENV-238293;
  - dejar una sola carpeta para cada una de las 14 del ENV-238594;
  - conseguir el XML de la HUS581247 y el CUV de la HUS581442.
- **Yesid:** decir qué sigue con las de noviembre.

#### LO QUE SIGUE

- Si Yesid lo pide, buscar las 4 en las demás carpetas de `\\prime\RADICACION_2026`, por si
  quedaron en otro mes.
- Lo que Yesid pida para radicar las de noviembre con el robot de COOSALUD (CO-34 a CO-45). El
  robot lee la carpeta de noviembre si se le da con `--carpeta`, porque su carpeta por defecto es
  la de diciembre.
- Si el programa se vuelve a correr, el Excel se le pasa desde la carpeta COOSALUD:
  `Radicacion coosalud noviembre.xlsx`.

#### CHANGELOG

- Sin cambios de código en el repositorio: solo esta nota.
