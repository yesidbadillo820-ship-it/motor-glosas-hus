### Trabajo social en las historias clínicas de la Dra. Yudy (29-10, anotado el 13-11)

Se anota el 13-11 porque el 29-10 quedó sin anotar.

**Qué pidió Yesid (29-10):** saber, «lo más rápido» posible, cuáles de las
facturas de `Z:\SERVIDOR GLOSAS\F\HCL DRA YUDY\` traen «CONSULTA POR TRABAJO
SOCIAL». Después pidió también las que traen «INFORME DE TRABAJO SOCIAL»,
luego un Excel y por último que el Excel fuera «más entendible».

**Lo que se hizo:**
- Comandos de PowerShell, en sesión normal, que **solo leen** los PDF de `Z:` y
  dejan el resultado en `D:\USUARIO CARTERA\Documents\TRABAJO_SOCIAL\`.
- Buscan las dos cosas aunque el título venga partido en dos renglones, sin
  importar tildes ni mayúsculas.
- Los scripts no se suben al repositorio: llevan la lista de facturas.

**Resultado (96 facturas):**
- **Ninguna dice «CONSULTA POR TRABAJO SOCIAL».** Lo que traen las historias es
  la hoja «INFORME TRABAJO SOCIAL».
- **10 con informe:** HUS0000440901, 450108, 456093, 462561, 462673, 495315,
  499280, 499944, 531210 y 571042, cada una con la página del PDF.
- **6 para revisar a mano:** HUS0000470815, 498434, 538765, 549775 (respuesta
  de trabajo social a la interconsulta), 482118 (nota de seguimiento) y 491998
  (solo la solicitud de valoración). Contarlas o no lo decide Yesid.
- **80 sin nada de trabajo social.**
- Se le entregó el Excel ordenado: `TRABAJO_SOCIAL_HCL_DRA_YUDY_INFORME.xlsx`.
- Ojo: la primera vez corrió el primer comando, que solo buscaba «CONSULTA»,
  y le salió «0 de 96».

#### PENDIENTE

- Nada del lado del motor. Las 6 para revisar las define Yesid.

#### LO QUE SIGUE

- Si se vuelve a pedir una búsqueda así en historias clínicas, buscar desde el
  principio todas las formas del título («consulta», «informe», «valoración»,
  «interconsulta»), no solo la que se nombró.
