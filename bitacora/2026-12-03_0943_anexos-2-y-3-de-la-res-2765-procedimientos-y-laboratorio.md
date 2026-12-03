### Los anexos 2 y 3 de la Res. 2765 de 2025: procedimientos y laboratorio (03-12)

**03-12-2026 (tarea 54).** FAMISANAR objeta con CO0801 los apoyos diagnósticos «sin
cobertura». En el lote del 23-11 objetó «SERVICIO SIN COBERTURA MONITORIA FETAL ANTEPARTO
CÓDIGO 897011». El motor solo tenía el Anexo 1 de la resolución (medicamentos), así que la
IA escribía la cobertura de un procedimiento sin mirarla. Ahora el motor tiene también los
anexos 2 y 3.

**Lo que se hizo:**
- **Los dos anexos, como datos del motor.** Se leyeron del mismo escaneo firmado del
  Anexo 1 (normograma.com, 151 páginas):
  - **Anexo 2, procedimientos (páginas 76 a 122):** 2.576 categorías CUPS. Cada una cubre
    todos sus procedimientos, salvo los de su nota aclaratoria: son 113.
  - **Anexo 3, laboratorio clínico (páginas 122 a 149):** 1.275 exámenes, código por
    código.
- **Lo que el escaneo leyó mal, corregido y anotado en el archivo:**
  - doce códigos con un número mal leído (61.9.1 donde dice 51.9.1). Se corrigieron con el
    orden del anexo y la tabla CUPS;
  - tres categorías que no se habían leído:
    - la 49.2.1 (anoscopia), que tenía unas rayas pegadas;
    - la 77.6.1, que tenía una comilla;
    - la 83.9.9, leída como «B3.9.9».
  - Se revisó renglón por renglón: los 2.689 renglones con forma de código del Anexo 2 y
    los 1.275 del Anexo 3 quedaron leídos.
- **Una nota del documento oficial está mal copiada.** La nota de la anoscopia (49.2.1)
  nombra la categoría 45.6.5: es la nota de arriba, copiada. Lo que excluye es la
  «Anoscopia de alta resolución» (49.2.1.02). El motor la toma como no financiada, que es
  lo prudente. Queda un aviso en el archivo del anexo.
- **Un examen con condición.** En el Anexo 3, el 90.8.8.56 («identificación de otro virus
  por pruebas moleculares») solo está financiado «exclusivamente para SARS Cov2». El
  motor lo dice así: se puede afirmar solo con esa condición.
- **La IA recibe lo que el motor encontró** (como en P-253), ahora también en las
  consultas (CO02) y los apoyos diagnósticos (CO08). De cada servicio objetado le dice:
  - en qué anexo está, con su código o su categoría;
  - si la nota lo deja por fuera o lo condiciona;
  - o que no lo encontró: entonces no se puede afirmar la cobertura.
- **El código propio del hospital.** En la factura, la monitoría tiene el código del DGH,
  897011S1. Cuando el código de la factura no es un CUPS, el motor usa el CUPS que la
  misma glosa nombra («CÓDIGO 897011»). No deduce nada del código propio.
- **El artículo 6 de la resolución, en la biblioteca de normas.** Es el que dice que los
  anexos 2 y 3 están financiados con la UPC. Antes, el control de citas lo marcaba como
  «no verificable».
- El escrito fijo del motor (G-60) sigue solo para medicamentos y dispositivos: los
  procedimientos los escribe la IA, con este dato.

**Cómo se probó:**
- 65 pruebas nuevas:
  - 14 del lector, con renglones copiados del texto real del escaneo;
  - 51 de la cobertura, con la observación real de FAMISANAR del 23-11, sin datos de
    pacientes.
- Se metieron 21 daños a propósito en el código nuevo, y una prueba atrapó cada uno. Uno
  no se podía atrapar porque el cambio no hacía nada (quitar el código de la causal de la
  observación), y se quitó.
- La batería completa, en el commit del paquete.

#### PENDIENTE
- **En el PC:** analizar una glosa CO0801 real de 2026 (la monitoría fetal de FAMISANAR) y
  ver que el escrito diga que el 897011 está en el Anexo 2, sin la página.
- Grabar ese papel en el juego dorado (`tools/grabar_caso_real.py`, con `--salida` fuera
  del repositorio): es el caso real que prueba esto.
- El Anexo 4 de la resolución (medicamentos de los programas especiales de salud pública,
  que entrega el Ministerio) no está en el motor.

#### LO QUE SIGUE
- Con un caso real grabado, un escrito fijo del motor para CO0801 y CO0201, como el de
  medicamentos y dispositivos (G-60), cuando todo lo objetado está financiado sin
  condición.
- El freno de la fila que el escrito no nombra (tarea 55) hoy mira solo las filas del
  Anexo 1. Con el mismo caso real se ve si debe pedir también el código o la categoría de
  los anexos 2 y 3.
- La batería completa salió VERDE el 03-12 en el commit de este trabajo: 36.404 pruebas,
  59 omitidas y 347 casos del juego dorado.

#### CHANGELOG
- `tools/leer_anexos_res2765.py` (nuevo):
  - lee los anexos 2 y 3 del texto del escaneo;
  - corrige los dígitos con el orden del anexo y la tabla CUPS;
  - toma las notas: «salvo» por el código de cada subcategoría, y las condiciones;
  - lo que no puede leer lo deja en `para_revisar`.
- `app/data/pbs_res2765_2025_anexo2.json` y `pbs_res2765_2025_anexo3.json` (nuevos).
- `app/services/cobertura_pbs.py`:
  - `procedimiento_en_el_plan`, `codigo_cups`, `cups_del_renglon`;
  - la línea de procedimientos en `dato_para_la_ia` (CO02 y CO08);
  - la definición del manual para los apoyos diagnósticos y las consultas.
- `app/services/glosa_service.py`: el dato también con CO02 y CO08.
- `app/services/glosa_ia_prompts.py`: el argumento central nombra los anexos 1, 2 y 3.
- `app/services/normativa_completa.py`: el art. 6 de la Res. 2765 de 2025.
- `docs/PLAN_NORMATIVA_DEL_MOTOR.md`, `docs/DECISIONES_DEL_AUDITOR.md` (P-301) y
  `PROYECTO.md`.
- Pruebas:
  - `tests/test_tools/test_leer_anexos_res2765.py` (14);
  - `tests/test_services/test_la_cobertura_de_procedimientos_y_laboratorio.py` (51).
