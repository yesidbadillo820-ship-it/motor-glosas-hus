### El P-200 quedó repetido en el registro: el de «Papelera» pasa a P-201 (12-11)

**Qué pasó.** El 12-11-2026 Yesid fusionó dos PR con 13 minutos de diferencia: el
#1140, de otro chat, a las 12:49, y el #1141, de este, a las 13:02. Los dos habían
anotado una pregunta nueva en el registro de decisiones
(`docs/DECISIONES_DEL_AUDITOR.md`) con el mismo número, **P-200**:

- la del otro chat: «Las baterías de prueba de la IA gastaron en Anthropic»;
- la de este: ««Papelera»: lo que hay que decidir».

Por separado, cada rama tenía un solo P-200, y por eso la batería de cada una dio
VERDE. Juntas en la rama principal, la prueba que cuida que ningún número se repita
quedó en ROJO. Mirando la rama principal, ninguno de los dos chats lo podía ver antes
de fusionar: este la miró a las 12:19, justo antes de subir, y el otro PR entró media
hora después.

**Cómo se vio.** Al llegar el aviso de que el #1141 se había fusionado, este chat
bajó la rama principal y corrió esa prueba sobre el árbol ya junto.

**Qué se hizo.** La regla del registro es que la más nueva pasa al siguiente número
libre.

- La pregunta de «Papelera» pasó a **P-201**, sin cambiarle el texto, con un renglón
  que dice que nació como P-200.
- Se corrigieron las citas de este chat: la de la entrada de «Auditoría» (P-198) y las
  de sus dos notas de bitácora de ese día.
- Lo del otro chat no se tocó: **P-200 sigue siendo la pregunta de las baterías.**

**Para Yesid:** lo que el informe del PR #1141 llamó «P-200» (lo que hay que decidir
de la Papelera) ahora es **P-201**. Las preguntas son las mismas.

**Cómo se comprobó.**
- La prueba del registro vuelve a pasar sobre el árbol fusionado.
- Hay una prueba nueva que fija cuál es P-200 y cuál es P-201, para que nadie lo
  devuelva sin darse cuenta.
- La batería completa (`bash scripts/verificar.sh`) se corrió sobre la rama principal
  ya con los dos PR juntos y con este arreglo: **VERDE**, 27.751 pruebas pasaron y 55
  se saltaron, en 12 min 14 s. El juego dorado, 297 de 297. Son las 27.730 del #1141,
  las 20 que trajo el #1140 y la nueva de aquí.
- **No toca al motor del PC:** es un número en un documento y una prueba. El PC recibe
  el #1141 igual.

#### PENDIENTE

- **Fusionar este arreglo.** Mientras no entre, la batería de cualquier chat que
  arranque de la rama principal sale en ROJO por esa prueba.
- **Es la segunda vez en el día que dos chats toman el mismo número.** En la mañana
  fue P-197, y se alcanzó a ver antes de fusionar. Mientras cada chat tome «el
  siguiente número libre» y haya varios trabajando a la vez, va a volver a pasar.
  *Lo propone Claude, sin hacerlo:* que cada chat anote sus preguntas nuevas en un
  archivo propio, como ya se hace con la bitácora, y que el número lo ponga la
  herramienta al juntarlas. Así dos chats no pueden tomar el mismo.

#### LO QUE SIGUE

- Lo mismo que ya estaba: lo que Yesid ordene de la prueba de «Papelera» (P-201) y,
  después, la prueba de «Expediente».

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: la entrada «P-200 · «Papelera»» pasa a P-201, con
  su renglón de historia; la cita dentro de P-198 la sigue.
- `bitacora/2026-11-12_1203_arreglos-de-auditoria-y-de-la-papelera.md` y
  `bitacora/2026-11-12_1203_prueba-y-error-de-papelera.md`: citan P-201.
- `tests/test_tools/test_el_registro_no_repite_numeros.py`: prueba nueva,
  `test_el_p_200_de_la_papelera_es_ahora_p_201`.
