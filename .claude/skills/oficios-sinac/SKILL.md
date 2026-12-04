---
name: oficios-sinac
description: Membrete oficial de SINAC SC SAS. Úsalo SIEMPRE que se pida un documento para entregar, imprimir, firmar o enviar —oficio, carta, respuesta a glosas, informe, acta, certificación, constancia, memorando, comunicado, solicitud, derecho de petición, cuenta de cobro o cualquier escrito formal— aunque no se mencione el formato. Entrega un Word (.docx) en hoja carta, en letra Bookman Old Style, con el logo de SINAC, la «S» de fondo y el pie con dirección, NIT, celulares y correo, y el PDF si se pide. No aplica a Excel, presentaciones, páginas web ni código, ni cuando se pide «sin membrete». Tampoco al acta de conciliación de glosas, que va en el Excel de actas de SINAC (plantillas/ACTA_SINAC_2026.xlsx, decisión MC-25).
---

# Oficios con el membrete de SINAC SC SAS

> **El acta de conciliación de glosas no se hace aquí.** Yesid, 27-11-2026:
> «DAMELA EN EL EXCEL DE ACTAS DE SINAC NO EL WORD». Va en
> `plantillas/ACTA_SINAC_2026.xlsx`, llenada con `escribir_en_modelo` de
> `app/services/acta_conciliacion_armar.py`, como la que descarga la mesa del
> motor (decisión MC-25 de `docs/DECISIONES_DEL_AUDITOR.md`).

Todo documento formal que se entregue sale en la plantilla
`plantilla/FORMATO_OFICIOS_SINAC.docx` (la mandó Yesid el 26-10-2026): hoja
carta, logo de SINAC arriba, la «S» gris de fondo y el pie con la dirección, el
NIT, los celulares y el correo. **La plantilla no se modifica**: el script copia
el membrete tal cual y solo pone el texto en el cuerpo.

## Cómo se arma

1. Escribe el contenido en un archivo de texto UTF-8 (`contenido.md`) con el
   formato de abajo.
2. Corre el script de esta carpeta (solo necesita Python 3, nada más):

   ```
   python scripts/armar_oficio.py contenido.md OFICIO_<tema>_<DDMMAAAA>.docx
   ```

   Con `--pdf` también deja el PDF, si el equipo tiene LibreOffice.
3. Revisa el resultado antes de entregarlo. Si se puede, pásalo a PDF y mira la
   primera hoja: el texto no debe tapar el logo ni el pie.
4. Entrega el `.docx`, y el PDF si lo pidieron.

## Lo que lleva un oficio (en este orden)

1. Ciudad y fecha: `Bucaramanga, 26 de octubre de 2026`.
2. El consecutivo, solo si lo dieron: `Oficio N.° …`.
3. El destinatario, un renglón debajo del otro: `Señores` / entidad / cargo o
   dependencia / dirección / ciudad.
4. `**Asunto:** …` (y `**Referencia:** …` si aplica).
5. El saludo: `Respetados señores:` o `Cordial saludo.`
6. El cuerpo: claro y directo, en párrafos cortos.
7. La despedida (`Atentamente,`), dos `<espacio>` para la firma, y el bloque de
   firma: nombre / cargo / SINAC SC SAS.
8. Si hay anexos: `**Anexos:** …`.

**No se inventa nada.** El nombre de quien firma, su cargo, el consecutivo, los
números de factura, los valores y las fechas salen de lo que dio el usuario o
de sus archivos. Lo que falte va entre corchetes (`[Nombre de quien firma]`)
y se avisa en la respuesta.

## El formato del contenido

| Se escribe | Sale en Word |
|---|---|
| Un renglón en blanco | Separa párrafos. |
| Renglones seguidos, sin blanco entre ellos | Quedan uno debajo del otro, sin espacio (destinatario y firma). |
| Un párrafo de un solo renglón largo | Justificado. |
| `# Título` | Centrado, en negrita. |
| `## Subtítulo` | En negrita. |
| `- texto` | Viñeta. |
| `1. texto` | Punto numerado (el número se escribe tal cual). |
| `\| a \| b \|` y debajo `\|---\|---\|` | Tabla; el primer renglón es el encabezado. |
| `**negrita**` y `*cursiva*` | Dentro de cualquier texto. |
| `> texto` | Cita con sangría y en cursiva (por ejemplo, un artículo de la norma). |
| `<espacio>` | Un renglón vacío (para firmar). |
| `---` | Lo que sigue empieza en una hoja nueva. |

Las tablas se arreglan solas:
- cada columna toma el ancho que pide su contenido, así que un número de factura o un
  valor en pesos no se parte en dos renglones;
- el encabezado se repite en cada hoja;
- un renglón de hasta 10 líneas no se parte entre dos hojas. Uno más largo sí puede
  partirse, para no dejar un hueco grande al pie de la hoja.

Los títulos (`#` y `##`) y los renglones que van enteros en negrita (`**Esta semana**`)
no se quedan solos al pie de una hoja: van pegados a lo que sigue.

## Ejemplo

```
Bucaramanga, 26 de octubre de 2026

Señores
[Entidad]
[Ciudad]

**Asunto:** Respuesta a las glosas del paquete [número]

Respetados señores:

Por medio del presente damos respuesta a las glosas notificadas…

| Factura | Valor glosado | Aceptado |
|---|---|---|
| HUS0000123456 | $ 1.200.000 | $ 0 |

Atentamente,

<espacio>
<espacio>

[Nombre de quien firma]
[Cargo]
SINAC SC SAS
```

## Detalles del membrete

- La plantilla trae un margen superior de 1,74 cm, y el logo va «detrás del
  texto». Por eso, en el documento armado el texto empieza a 4,2 cm. Es lo
  único que el script cambia, y la plantilla queda igual.
- La letra de todo el texto es **Bookman Old Style**: 11 puntos en el cuerpo y
  10 en las tablas. La pidió Yesid el 26-10-2026, y el script la pone en cada
  renglón. El pie del membrete sigue en la letra que trae la plantilla.
- Word en Windows trae Bookman Old Style. Si el PDF se saca con `--pdf` en un
  equipo que no la tiene (LibreOffice en Linux, por ejemplo), sale con otra
  letra parecida. Para un PDF con la letra exacta, se abre el `.docx` en Word y
  se guarda como PDF. Si se entrega un PDF hecho sin la letra, se avisa.
