### Radicar facturas, fase 2: armar el paquete (04-11)

Después de fusionar el #1076, Yesid corrió el comando de solo lectura que lista
lo que traen los ZIP de net22. Revisó las 5 primeras facturas del 1 de octubre,
de HUS571114 a HUS571118, en `\\172.16.32.83\factura_electronica_net22\pdf\2026\10\01`.
El resultado lo subió en `contenido_zip_net22_octubre.txt`. Después dijo: «dale,
avísame cuando esté el PR».

**Lo que trae el ZIP.** Es un dato de su listado y quedó anotado en RF-09.
- **`HUS….zip` es el paquete electrónico de la factura,** y lo arma el sistema de
  Facturación. Trae:
  - el documento adjunto de la DIAN (`ad<…>.xml`);
  - la factura en PDF (`HUS….pdf`);
  - el RIPS (`RIPS_900006037_HUS….json`);
  - el CUV (`RIPS_CUV_900006037_HUS….json`).
- En 4 de las 5 facturas trae además un soporte `PDX_900006037_HUS….pdf`, ya con
  el nombre del Anexo Técnico 2. La HUS571117 no lo trae.
- **`ArchivosAdicionales.zip` estaba vacío (0 archivos) en las 5.**

**El paso 2, «Armar paquete», en la pantalla «Radicar facturas».**
- **El botón.** En el paso 1 se escoge una entidad y un mes; abajo sale «Armar el
  paquete de las N facturas LISTAS de <ENTIDAD>». Antes de armar, pregunta.
- **Qué se crea.** Una carpeta por factura LISTA, en
  `D:\USUARIO CARTERA\Documents\SIIFA\RADICACION\<ENTIDAD>\<fecha>\HUS…\`, con:
  - lo del ZIP de net22, con los nombres que le pone Facturación;
  - los archivos de esa factura en Y:, uno por uno. No se copian los de otra
    factura que comparta carpeta.
- **Las copias del XML, el RIPS y el CUV que haya en Y:** no se copian si el ZIP
  ya los trae, y la lista lo dice.
- **Si el ZIP y Y: traen un archivo con el mismo nombre y distinto contenido,**
  se guardan los dos (el de Y: con «__de_Y») y la factura sale REVISAR. Nunca un
  archivo tapa a otro.
- **La lista para el radicador.** En la misma carpeta queda
  `LISTA_PARA_RADICAR_<ENTIDAD>_<fecha>.xlsx`, con tres hojas:
  - LISTA: una fila por factura, con lo que hay que mirar;
  - ARCHIVOS: cada archivo y de dónde salió;
  - LEAME.

  También se baja desde la pantalla.
- **El avance se ve en pantalla** (mandamiento 6). Si se corta, se retoma: lo ya
  armado no se repite.
- **El piloto (RF-04).** Hay otro botón: «Piloto con la factura falsa
  (COOSALUD)».
  - Arma la HUS9999999, falsa, con el mismo código, en `…\RADICACION\PILOTO\COOSALUD\<fecha>`.
  - Deja un LEAME y una lista que dicen «FACTURA FALSA, NO SE RADICA».
- **Lo que nunca hace:**
  - escribir en Y:, en net22 ni en Z: (si la carpeta de los paquetes queda
    dentro de una de ellas, no arma nada);
  - salirse de la carpeta de la factura con un nombre raro dentro del ZIP;
  - enviar algo a una entidad.

**Algo que no cuadra, sin decidir (P-170).** En Y:, un PDF que se llama solo con
el número de factura:
- es la historia clínica para las glosas (MG-18);
- es «probablemente la factura» para el informe de Y:;
- en el ZIP de net22, ese nombre es la factura.

Mientras Yesid decide, el paquete guarda los dos y marca REVISAR.

#### PENDIENTE

- **Probar en el PC** después de fusionar (sesión normal):
  1. Primero, «Piloto con la factura falsa (COOSALUD)». Mirar la carpeta
     `D:\USUARIO CARTERA\Documents\SIIFA\RADICACION\PILOTO\COOSALUD\<fecha>`.
  2. Después, una entidad y un mes con pocas LISTAS: «Armar el paquete».
     Revisar las carpetas y la lista contra lo que se sabe (mandamiento 12).
- **P-170:** la factura o la historia en un PDF con solo el número.
- **Si COOSALUD pide un ZIP por factura y no una carpeta,** se agrega. Su perfil
  viejo de junio dice `ZIP_FACTURA`.

#### LO QUE SIGUE

- **Fase 3, Radicar.**
  - El radicador marca en la pantalla lo que ya subió.
  - La pantalla le dice qué falta.
- **Fase 4, Seguimiento:** en pantalla, sin correos (RF-10).

#### CHANGELOG

- `app/services/armar_paquete.py` (nuevo):
  - `armar`, `armar_factura`, `buscar_zip_net22` y `escribir_lista`;
  - `armar_piloto`, `carpeta_paquetes` y `destino_seguro`;
  - el trabajo en segundo plano: `iniciar`, `estado_actual` y `ultima_lista`.
- `app/api/routers/radicar_facturas.py`:
  - `POST /radicar-facturas/armar` y `GET /radicar-facturas/armar/estado`;
  - `GET /radicar-facturas/armar/lista` y `POST /radicar-facturas/piloto`;
  - todas con sus modelos Pydantic.
- `app/services/informe_radicacion_y.py`: la fila guarda `archivos`, los de la
  factura en Y:, solo de las que faltan por radicar.
- `app/services/radicar_facturas.py`: lleva esos `archivos` a `revisar.json`. No
  salen a la pantalla.
- Pantallas:
  - `static/v2/v2-radicar-facturas.js`: el paso 2 activo, con su botón, el
    avance, el resultado, la lista y el piloto;
  - `static/v2/v2.css`: `rf-resultado`.
- Pruebas:
  - `tests/test_services/test_armar_paquete.py`;
  - `tests/test_api/test_armar_paquete_api.py`;
  - `tests/test_frontend/test_radicar_facturas_pantalla.py`, con el paso 2 en el
    navegador.
- `docs/DECISIONES_DEL_AUDITOR.md`:
  - RF-09: lo que traen los ZIP;
  - RF-10: la fase 2, lo que propuso Claude;
  - P-170.
