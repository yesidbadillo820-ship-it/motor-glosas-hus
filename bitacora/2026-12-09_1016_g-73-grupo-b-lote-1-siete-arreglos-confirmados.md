### G-73 grupo B, lote 1: siete arreglos confirmados (09-12)

Yesid contestó el 09-12-2026 el informe de decisiones pendientes (G-73), y del grupo B
dijo: «B: confirmo todas». En 19 de esos puntos lo propuesto todavía no estaba hecho.
Este lote hace siete, cada uno con su prueba. Rama `opencode/g73-grupo-b-lote-1`, PR en
borrador contra `motor-glosas`.

**P-252 · PROTEGER se contesta en GENESIS, y ahora la ficha lo dice.** La ficha de
entidades (NIT 901543211, «CAJACOPI EPS S.A.S.», y la fila «PROTEGER») dice
«PLATAFORMA», con el enlace de GENESIS. Antes decía «CORREO», con cinco direcciones de
`cajacopieps.com`, y el motor avisaba que la ficha decía otra cosa. Ese aviso queda para
una ficha que vuelva a decir otro medio.

**P-160 · UISALUD se contesta por correo, y la ficha ya lo dice.** La ficha «UIS» tenía
vacío el canal de glosas. Ahora dice «CORREO», con las dos direcciones de los envíos de
verdad (`salud@uis.edu.co` y `facturacion.uisalud@uis.edu.co`; GI-33-4728-2026 y
GI-30-5502-2026). Las glosas llegan como «UNIVERSIDAD INDUSTRIAL DE SANTANDER UISALUD», y
por el nombre no encontraban la ficha: quedaban por confirmar entre la Cruz Roja, Foscal
y el IDS de Norte de Santander. Ahora el motor sabe que «UISALUD» es la ficha «UIS».
- **Ojo (P-264):** ese correo sale de la ficha, así que no se envía de verdad hasta que
  Cartera revise las direcciones. Es lo del PR de G-73.

**P-266 · El renglón de OBJECIONES con un valor que no es un número también se aclara.**
Entra en la lista «Por aclarar con la entidad», como los de $0, con su texto tal cual
(«abc (no es un número)»). Antes se quedaba por fuera, callado. El aviso y la pantalla
dicen «con valor negativo, en cero o que no es un número» solo cuando hay alguno así.

**P-268 · La nota crédito de otro tamaño queda en CONFLICTO.**
`tools/renombrar_y_organizar_notas.py` reemplazaba el PDF que ya estaba en la carpeta, si
tenía otro tamaño: el de antes se perdía y el reporte decía «OK». Ahora hace como su
hermano: «CONFLICTO», sin tocar ninguno de los dos, para que el auditor mire cuál es el
bueno. Igual cuando no se pudo comparar.

**P-269 · El correo en singular cuando va una sola factura.** FAMISANAR: «a las glosas
iniciales de la factura HUS… (GI…), con su trámite de objeción». SALUD MIA: «de la
siguiente factura». Con dos facturas o más sale como siempre. Es un dato de la plantilla
(`texto_una_factura`), y el motor y las dos pantallas lo escogen igual: lo que ve el
gestor es lo que sale.

**P-271 · VANESSA OSPINA → VANESA OSPINA, con piloto.** La herramienta nueva
`tools/corregir_nombre_de_la_gestora.py` lo corrige en la pre-auditoría, solo en el
nombre de quien auditó:
- sin opciones, solo lee;
- `--piloto` cambia un registro;
- `--arreglar` los cambia todos;
- `--deshacer` los devuelve.

Cada cambio queda en «Auditoría». La importación del consolidado ya no vuelve a escribir
«VANESSA OSPINA».

**P-159 · El usuario de consulta no abre los soportes de la factura.** Son la historia
clínica y la epicrisis. `/soportes-auto/archivo` y `/soportes-auto/factura/{numero}` le
contestan al de consulta, en claro, que esos soportes los abren el gestor, coordinación y
administración. Ellos siguen igual, y cada apertura sigue en «Auditoría».

#### PENDIENTE
- **La ficha de entidades sale del Excel de Cartera.** Si se vuelve a cargar ese Excel,
  los canales de PROTEGER y de UIS hay que ponerlos también allá (o volver a hacer este
  cambio). Las direcciones viejas de PROTEGER quedaron en el historial de git.
- **P-271 en el PC:** correr la herramienta, primero el piloto. Los comandos están abajo.
- Los otros 12 puntos de B que faltan:
  - P-11 y P-12, de COOSALUD;
  - P-182, P-184, P-192 y P-305, de radicación y plazos;
  - P-198, de la auditoría;
  - P-201, de la papelera;
  - P-242, de los pantallazos del GI;
  - P-254, de POSITIVA ratificada;
  - P-270, del Excel ordenado;
  - P-275, de la ratificada de aseguradora.

  Van en los lotes que siguen.

#### LO QUE SIGUE
- En el PC, después de fusionar (PowerShell normal, sin administrador):
  ```
  cd C:\motor-glosas\repo
  venv\Scripts\python.exe tools\corregir_nombre_de_la_gestora.py
  venv\Scripts\python.exe tools\corregir_nombre_de_la_gestora.py --piloto
  venv\Scripts\python.exe tools\corregir_nombre_de_la_gestora.py --arreglar
  ```
  Entre el piloto y el `--arreglar`, mirar en el consolidado de la pre-auditoría que el
  registro del piloto diga «VANESA OSPINA».
- Grupo B, lote 2.

#### CHANGELOG
- `tools/suite_cartera_hus/config/entidades.json`: canal de glosas de 901543211 y
  «PROTEGER» → PLATAFORMA (GENESIS); «UIS» → CORREO. Solo esos 6 renglones.
- `app/services/radicacion_entidades.py`: el aviso de P-252 solo si la ficha no dice
  PLATAFORMA; `_TAMBIEN_SE_LLAMA = {"UISALUD": "UIS"}` en `_las_de_un_nombre`.
- `app/services/objeciones_dgh_service.py`: `renglones_por_aclarar` con el no numérico
  (`valor` None y `valor_texto`); el aviso lo dice; fuera el `import logging` que quedó
  sin uso. `static/index.html` (`objPorAclarar`).
- `tools/renombrar_y_organizar_notas.py`: CONFLICTO en vez de reemplazar.
- `app/data/correo_de_respuesta_de_glosas.json`: `texto_una_factura` de FAMISANAR y SALUD
  MIA. `app/services/envio_de_la_respuesta.py` (`el_texto`, `cuantas`),
  `static/v2/v2-base.js` (`V2.textoDelCorreo`), `static/v2/v2-bandeja.js` y
  `static/v2/v2-radicacion.js` (`cuantasFacturas`).
- `app/services/nombre_de_la_gestora.py` y `tools/corregir_nombre_de_la_gestora.py`
  (nuevos); `tools/preauditoria_importar_consolidado.py` (`VANESSA` → `VANESA OSPINA`).
- `app/api/routers/soportes.py`: `quien_abre_soportes` en las dos rutas.
- Pruebas nuevas:
  - `tests/test_services/test_nombre_de_la_gestora.py`;
  - `tests/test_api/test_el_de_consulta_no_abre_los_soportes.py`;
  - en `test_la_ficha_sale_por_el_nit.py`: `TestUisalud` y el aviso que vuelve.
- Pruebas ajustadas: las de la ficha del pagador, OBJECIONES, notas, el correo y el
  paquete.
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: «Por aclarar» y quién abre los soportes.
