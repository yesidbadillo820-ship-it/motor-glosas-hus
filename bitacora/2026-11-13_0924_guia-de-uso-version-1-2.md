### Guía de uso del motor, versión 1.2: el Word al día (13-11)

**Qué pidió Yesid:** «quisiera que me saques lo mismo que hiciste en el archivo
GUIA_DE_USO_MOTOR_DE_GLOSAS.docx pero con todo lo nuevo que le hemos hecho y
colocado».

**Cómo estaba:**
- El texto de la guía (`docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`) se fue poniendo al
  día en cada prueba en vivo, del 10 al 12-11.
- **El Word no se había vuelto a sacar desde el 09-11** (versión 1.1).
- Lo último fusionado (13-11, la batería «al límite») cambia la calidad de los
  escritos de la IA, no una pantalla, así que no toca la guía.

**Lo que se hizo:**
- **Versión 1.2, del 13-11-2026**, en el encabezado.
- **Sección nueva «Qué cambió en la versión 1.2»**, al principio. Es una tabla:
  pantalla, qué cambió y en qué sección de la guía está. Se armó con los
  commits del 10 al 12-11, y cada fila se comprobó contra lo que la guía ya
  explica de esa pantalla.
- **Pre-auditoría (3.9): las reglas de los envíos**, que no estaban explicadas:
  - cargar un envío con «Ver antes» y «Cargar envío»;
  - volver a cargarlo: máximo 3 oficios, salvo el envío del ADRES, que no
    tiene tope;
  - el tope de 3 devoluciones por factura;
  - quitar una factura o un envío (le devuelve su cupo de devoluciones);
  - qué hacer con la factura que sigue pendiente en otro oficio.
- El Word se volvió a sacar con el mismo membrete SINAC:
  `python docs/exposicion/md_a_docx_sinac.py --md docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md --salida docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.docx`.
  Lleva las 30 capturas.

**Comprobado:**
- Las 89 pruebas que leen la guía pasan.
- El Word abre y trae la sección nueva y las reglas de los envíos.

#### PENDIENTE

- Las capturas viejas: en la mayoría, el menú de la izquierda todavía es el de
  antes del 09-11 (la guía lo dice). Volverlas a tomar con el método de
  `docs/guia/README.md`.

#### LO QUE SIGUE

- Cada vez que cambie una pantalla, se actualiza su parte en el .md y se vuelve
  a sacar el Word con el mismo comando.
