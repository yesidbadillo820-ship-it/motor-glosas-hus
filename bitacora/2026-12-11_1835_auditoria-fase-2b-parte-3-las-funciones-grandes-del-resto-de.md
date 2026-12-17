### Auditoría, Fase 2b, parte 3: las funciones grandes del resto del motor, partidas por dentro (11-12)

Sigue las órdenes de Yesid del 10-12 («sigue y no te detengas, completa todo el plan»;
«completame todo a mas tarde el sabado a las 6: pm»). Sale de la rama de la parte 2.

Lo que se hizo:

- **22 funciones grandes del resto del motor, en tramos.** Son los informes en Excel y
  en PDF (el de lo radicado en Y:, el consolidado de la pre-auditoría, el paquete del ADRES, el
  acta, la respuesta radicable, el oficio de devolución), rutas de la página (el diagnóstico,
  guardar y responder, re-analizar, mis asignaciones) y revisiones del escrito (las citas, los
  defectos críticos, la sección de cada código adicional). Juntas pasan de 10.649 a 3.897
  renglones. Cada tramo tiene, tal cual, los renglones que estaban en la función.
- **No cambia nada de lo que hacen.** Cada función, con sus tramos puestos donde se los llama,
  quedó idéntica a la de antes. Se revisó también, con la tabla de símbolos de Python, que cada
  tramo reciba todo lo que lee y que ninguna función interna deje de ver un valor que otro tramo
  cambia. Esa revisión encontró un caso de verdad en la sección de cada código adicional, y el
  corte se hizo de otra manera. Las pruebas de cada módulo pasan.
- **Las pruebas:**
  - una nueva mira que cada función llame a sus tramos en orden y les pase justo lo que piden;
  - la del tope de 300 renglones mide ahora todo el motor;
  - dos que leían una función como texto ahora la leen con sus tramos en su sitio.
- **Una prueba que dependía del orden, arreglada.** La de la clave inicial fallaba si corría
  sola, porque leía los usuarios antes de que alguien arrancara el motor. Ahora lo arranca ella
  misma: sola pasa 14 de 14.
- **La batería completa:** VERDE: 39.810 pruebas pasan y 112 se saltan, en 24 min 24 s; el juego dorado, 347 de 347. La cobertura de `glosa_service.py` quedó en 88,60 % (el piso de la Fase 1.3 sigue en 88,30 %)

#### PENDIENTE

- Siete funciones siguen pasando de 300 renglones, cada una por una razón que el método todavía
  no cubre:
  - el arranque del motor;
  - la revisión del escrito de la IA y su función de adentro;
  - dos de la recepción de glosas;
  - `_analizar_impl`;
  - el paquete de COOSALUD.

  La lista está en la prueba del tope y ninguna puede crecer.
- Fusionar, en orden, los PR de las etapas 8 a 14 y después los de la Fase 2b (los fusiona
  Yesid).

#### LO QUE SIGUE

- La parte 4 de la Fase 2b: el arranque, los ciclos, los `try` y los métodos.

#### CHANGELOG

- 18 archivos de `app/` (servicios y rutas): 22 funciones partidas en tramos del
  mismo módulo, con sus tuplas de salidas e `from app.services.tramos import _NO_EXISTE`.
- `tests/el_analisis.py`: las 22 en `TRAMOS_DE_LAS_FUNCIONES`.
- `tests/test_services/test_las_funciones_partidas_con_llamadas_escritas.py`: nueva.
- `tests/test_services/test_las_funciones_del_motor_no_pasan_de_300.py`: mide todo `app/`.
- `tests/test_services/test_las_funciones_del_modulo_partidas_en_tramos.py`: solo las
  coordinadoras.
- `tests/test_api/test_la_clave_inicial_no_sirve_para_todo.py`: la fixture arranca el motor.
- `tests/test_core/test_si_falta_el_env_se_avisa.py`,
  `tests/test_tools/test_medir_tiempos_de_analizar.py` y
  `tests/test_api/test_se_puede_saber_que_version_esta_corriendo.py`: leen la función con sus
  tramos. La última la destapó la primera batería (ROJO, 1 de 39.810): buscaba en el texto del
  archivo el orden de las secciones del diagnóstico, y los tramos quedan escritos más arriba.
- `docs/AUDITORIA_DEL_MOTOR_07122026.md`: la sección 3w.
- `PROYECTO.md`: la Fase 2b.
