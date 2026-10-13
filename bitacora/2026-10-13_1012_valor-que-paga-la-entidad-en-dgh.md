### DGH rechazó un renglón del LOTE 01 de COOSALUD por valor, y se entregó la versión 4 (13-10)

Yesid subió a DGH el LOTE 01 de la entrega 3 (OBJECIONES COOSALUD del 09-10) y
DGH contestó con **un solo error**: «me salio este error». En el archivo que
subió (`HUS0000362378.xlsx`) y en las dos pantallas venía:

- Documento 59 (HUS0000362378): «El VALOR OBJECION no puede ser mayor al valor
  del servicio (1.533.442,00)».

**La causa** (comprobada con la factura electrónica de DGH, `FCRPFacturaEntidad`):
- Era la glosa del catéter ($1.587.222). Como DGH no acepta el código del
  catéter (37915AV, con espacio duro), el bot la había completado en el
  030226B (EXPLORACIÓN Y DESCOMPRESIÓN…).
- En esa factura el 030226B tiene valor unitario $4.613.232, pero a COOSALUD
  solo se le cobran **$1.533.442** (columna VR ENT). Es el único renglón de
  esa factura donde los dos valores no coinciden.
- La base de DGH (SERVICIOS FACTURADOS) solo trae el valor unitario. Por eso
  el bot creyó que al 030226B le quedaban $3.079.790 libres.
- DGH valida contra lo que paga la entidad. Ese valor ya estaba objetado
  completo con la glosa del propio 030226B.

**Entrega 4** (solo cambia el LOTE 01):
- Cambia un solo renglón: la fila 2977 (HUS0000362378, AU0202, $1.587.222)
  pasa del 030226B al **110A01** (UCI adultos). A COOSALUD se le cobran
  $1.829.858 por ese renglón y no tenía ninguna objeción. Es el único renglón
  de la factura donde la glosa cabe completa.
- Todo lo demás queda igual a la entrega 3: 24.474 renglones, $2.173.753.911 y
  el mismo CDCONSEC en cada factura.
- El LOTE 02 no cambia.
- Se comprobó la HUS0000362378 código por código contra la factura de DGH. En
  ninguno de sus 108 códigos lo objetado pasa de lo que paga la entidad
  (030226B: $1.533.442 de $1.533.442; 110A01: $1.587.222 de $1.829.858).
  Objetado: $45.484.663 de $48.851.134.
- El verificador del repositorio dio VERDE, con 0 errores, contra la base, el
  modelo y los errores de DGH del 09-10.
- Se le entregó con su LEEME.

**Arreglo de la causa** (`tools/consolidar_coosalud.py`):
- El consolidado toma ahora, además, lo que el portal de COOSALUD dice que se
  le cobró a la EPS por cada servicio: el `valor_total` de **todo** el DETALLE,
  no solo de lo glosado.
- Cuando completa o reubica una glosa, el renglón de destino no recibe más que
  eso, aunque la base de DGH traiga un valor unitario mayor.
- Lo que cruza directo con su propio código sigue igual, porque DGH ya lo
  aceptó así.
- Si a un servicio del portal le falta el valor, ese código no se topa: se
  prefiere no topar a topar con una suma incompleta.
- Con este código, el paquete del 09-10 sale idéntico a la entrega 4.
- Se agregaron 4 pruebas. Tres de ellas fallan con el código anterior, entre
  ellas la del caso real de la HUS362378.

Ojo, límite que queda: el verificador **no** ve este tope, porque solo tiene
la base de DGH, y la base no trae lo que paga la entidad. El tope lo pone el
consolidado.

#### PENDIENTE

- **Que Yesid suba la entrega 4** (el LOTE 01 completo) y mande la respuesta de
  DGH.
- Decisiones de Yesid que siguen en el registro:
  - el LOTE 02, subirlo así (lo recomendado) o con un export nuevo (P-40);
  - las observaciones de 4.848 caracteres (P-14).
- El catéter (P-13) quedó resuelto por DGH: va en el 110A01. Solo cambia si
  Yesid lo ve en DGH con un código distinto del 37915AV.
- **LOTE 03** (11 facturas): falta que Yesid suba `BASE_DGH_12_FACTURAS.xlsx`.
  La HUS356346 hay que buscarla en DGH por número.

#### LO QUE SIGUE

- Con la respuesta de DGH a la entrega 4, cerrar el LOTE 01 y subir el LOTE 02.
- Si DGH devuelve otro error, pedirle el Excel del botón «Exportar» de la
  pantalla «Proceso de Grabación». Trae la factura y el código exacto de cada
  error.

#### CHANGELOG

- `tools/consolidar_coosalud.py`, funciones nuevas:
  - `_valor_renglon(cruces, fkey, cod, valor_entidad)`: el menor entre el
    valor de la base y lo cobrado a la EPS;
  - `valor_cobrado_a_la_eps(cruces, servicios)`: suma del `valor_total` del
    portal por (factura, código DGH); deja fuera los códigos con algún valor
    vacío;
  - `servicios_del_portal(headers, filas)`: todos los renglones del DETALLE.
- `tools/consolidar_coosalud.py`, cambios en lo que ya había:
  - `_completar_de_la_factura` y `_reubicar_en_la_factura` reciben
    `valor_entidad`;
  - `_cupos` lo usa en los renglones completados o reubicados;
  - `generar_objeciones(..., portal=...)`, y `main` le pasa el DETALLE
    completo.
- `tests/test_tools/test_coosalud_reubicar_y_cupos.py`:
  - caso real `_hus362378`;
  - lo completado no pasa de lo cobrado;
  - lo cobrado se toma de todo el DETALLE;
  - sin valor en el portal no se topa;
  - `servicios_del_portal`.
- Documentación:
  - `tools/README_consolidar_coosalud.md`;
  - `docs/ENTREGA_MODULO_COOSALUD.md`;
  - `docs/CONTEXTO_COOSALUD.md`.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - P-13 resuelta, el catéter va en el 110A01;
  - DGH-14 y CO-24: el error de valor se mide contra VR ENT.
