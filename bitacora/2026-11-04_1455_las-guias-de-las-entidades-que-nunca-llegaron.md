### Las guías de MUTUAL SER, EMSSANAR, SAVIA y FOMAG, que nunca llegaron (04-11)

**De dónde salió esto.** Yesid corrió `REVISAR_RAMAS` en su PC —la segunda
corrida, ya con el bot arreglado— y el informe sacó **11 ramas con algo que la
rama principal no tiene**. Al revisarlas apareció un patrón que nadie había
visto: **de cuatro entidades el bot está funcionando, pero su guía nunca se
fusionó.**

| Guía que faltaba | Su bot, en la principal |
|---|---|
| `docs/CONTEXTO_MUTUAL_SER.md` y `docs/MODULO_GLOSAS_MUTUAL_SER.md` | `responder_glosas_mutual_ser.py` ✔ |
| `docs/ENTREGA_MODULO_OBJECIONES_EMSSANAR.md` | `organizar_objeciones_emssanar.py` ✔ |
| `docs/ENTREGA_MODULO_ORGANIZAR_OBJECIONES_VCO.md` | `organizar_objeciones_vco.py` ✔ |
| `docs/HANDOFF_MODULO_FOMAG_RATIFICADAS.md` | `responder_glosas_fomag.py` ✔ |
| `docs/ENTREGA_MODULO_KIT_AUDITORIA.md` | el kit completo ✔ |
| `docs/ENTREGA_TECNICA_HOSPIAI.md` | **no**, sigue en su rama |

Son 4.036 renglones: el portal de cada entidad, cómo se entra, qué formato
pide, qué se descartó por el camino y por qué. `CLAUDE.md` manda leer esos
`docs/CONTEXTO_*.md` al trabajar en cada frente, y de MUTUAL SER no había
ninguno.

#### Lo que se revisó antes de traerlos

Yesid escogió traerlos **revisados**, no a ciegas, y solo documentos (sin
código). Se comprobó uno por uno:

- **Claves: ninguna.** Lo único que aparece son *nombres* de variables de
  entorno (`MUTUALSER_PASSWORD`, `FOMAG_USER`), que es justo como debe estar.
- **Datos de pacientes: ninguno.** Ni cédulas ni nombres.
- **Código que nombran: todo sigue existiendo.** De los archivos que citan, no
  hay uno solo que haya desaparecido.
- **Normas derogadas: ninguna.** No citan la Res. 3047 de 2008, la 4331 de 2012
  ni la 2275 de 2023 (el problema de MG-14).
- **Dos rutas viejas**, y quedaron advertidas en el propio documento:
  `C:\temp-notas\zonaser-chrome` (la carpeta de Chrome de MUTUAL SER; esa
  carpeta desapareció el 14-10) y `C:\Users\cartera\motor-glosas-hus` (HOSPIAI).
  Hoy el repositorio vive en `C:\motor-glosas\repo` (G-09).

Cada documento entra con **una nota fechada debajo del título** que dice que es
de julio, qué se revisó y qué quedó viejo. El de HOSPIAI lleva un aviso más
fuerte: **describe un módulo que no está en la principal**, y se rescata para no
perder el conocimiento, no porque se pueda usar.

#### Lo que NO se trajo, a propósito

- **`openrouter_service.py`, `plantilla_service.py` y `excel_service.py`.**
  Faltan en la principal, sí, pero **cero archivos los mencionan hoy**: se
  quitaron a propósito. Traerlos sería resucitar código muerto.
- **`tools/extraer_detalle_glosas.py`** (1.241 renglones, 9 lectores de tabla y
  2 de PDF). Esta sí es pérdida de verdad: el propio
  `docs/MANUAL_ARQUITECTURA_SINAC_OS.md` del repositorio ya la tiene catalogada
  como huérfana del PR #157 y recomienda adoptarla —«es la única entrada real
  del proceso y hoy vive fuera del sistema»—. Es código: necesita su propio PR
  con su gate, y Yesid decide cuándo.
- **Las nueve ramas de SOLO VERSIONES VIEJAS.** Cambian archivos que la
  principal ya tiene todos. Fusionarlas devolvería el trabajo de hoy.

#### PENDIENTE
- **Decidir sobre `tools/extraer_detalle_glosas.py`**: entra con su propio PR y
  su gate, o se deja. El manual del repositorio pide adoptarla.
- **Agregar `docs/CONTEXTO_MUTUAL_SER.md` a `GUIAS` de
  `tools/empaquetar_skills_claude.py`**, para que viaje en el paquete de
  claude.ai como las de COOSALUD y el Dispensario. Eso es tocar código y Yesid
  pidió solo documentos, así que queda pedido.
- **Los tres proyectos aparte**, intactos en sus ramas: `hospiai` (50
  archivos), el libro *Hijos del Firmamento* (46) y la app de `delivery` (23).
- La rama `master` (19-06) es la única sin historia común de verdad.

#### LO QUE SIGUE
- Seguir con el ADRES: las 183 reclamaciones que no entraron al SIA
  ($1.176.659.867 las 151 con valor) y las 34 que se reenvían en vano.

#### CHANGELOG
- `docs/CONTEXTO_MUTUAL_SER.md`, `docs/MODULO_GLOSAS_MUTUAL_SER.md`,
  `docs/ENTREGA_MODULO_OBJECIONES_EMSSANAR.md`,
  `docs/ENTREGA_MODULO_ORGANIZAR_OBJECIONES_VCO.md`,
  `docs/HANDOFF_MODULO_FOMAG_RATIFICADAS.md`,
  `docs/ENTREGA_MODULO_KIT_AUDITORIA.md` y `docs/ENTREGA_TECNICA_HOSPIAI.md`
  (rescatados de sus ramas, cada uno con su nota de estado).
- `CLAUDE.md`: `docs/CONTEXTO_MUTUAL_SER.md` entra en la lista de contexto por
  flujo de trabajo, para que se encuentre.
