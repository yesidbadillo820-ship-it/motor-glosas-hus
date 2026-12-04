### Cinco pendientes del motor que no esperaban a nadie (03-12)

**03-12-2026.** Yesid desplegó el #1405 y dijo «ya desplegué, sigue con lo pendiente».
Se tomaron los defectos del motor anotados entre el 24-11 y el 01-12 que no necesitaban
el PC ni una decisión suya, y se comprobó cada uno contra el código de hoy. Cinco seguían
vivos y se arreglaron, cada uno con su prueba. Otros ya estaban arreglados, y los que
necesitan el caso real quedaron anotados abajo con el motivo.

**Lo que se arregló:**

1. **El acta de SINAC ya no dice «$ 14» facturas.** La casilla «CANTIDAD FACTURAS» del
   modelo trae formato de plata. Salió así en el acta de FAMISANAR del 27-11 y en la de
   EMSSANAR de hoy («$ 10»). Ahora el motor la escribe como número.

2. **El revisor de citas lee las normas como de verdad se escriben.** Es el freno que
   deja NO LISTO un escrito con una norma inventada. Solo contaba «Resolución 3047 de
   2008». No leía tres formas corrientes:
   - con «del»: «Resolución 3047 del 2008» (visto el 25-11);
   - en plural: «las Resoluciones 4331 de 2012 y 3047 de 2008» (visto el 25-11);
   - con «No.» delante: «Resolución No. 3047 de 2008». Esta apareció al escribir las
     pruebas, y es la más común. También «Nro.», «Núm.» y «Número».

   Escrita así, una norma inventada pasaba con «0 hallazgos», y también un artículo que
   no existe («el artículo 999 de la Ley 1438 del 2011»). Ahora el revisor encuentra lo
   mismo con cualquiera de las formas, en todas sus revisiones: la norma, el artículo y
   lo que se le atribuye. El aviso de «cláusula con norma derogada» y la validación de
   «🛡️ Validar» heredaban el hueco y quedaron corregidos de paso.

3. **La «versión corta» de Salud Total ya no deja frases cojas ni pierde la petición.**
   Es el resumen de 500 letras que va en el archivo que se sube a Salud Total. El 30-11,
   con la HUS0000566818 y la HUS0000568783, hubo que escribir a mano la de 7 grupos:
   - quitaba la plata también cuando era lo facturado, y quedaba «FACTURADA POR.» o
     «GLOSA CO0601 POR.». Ahora la cifra que el escrito presenta como facturada se queda,
     y la objetada se va junto con su «por» o su «por la suma de»;
   - sacaba la oración que decía por cuánto se facturó, que era la razón principal;
   - si el escrito era largo, no cabía «se solicita el levantamiento». Ahora a la
     petición se le aparta su espacio, y la posición («ESE HUS NO ACEPTA…») va siempre.

4. **«Mis glosas» de la página de siempre no cuenta como pendiente lo ya radicado.**
   Decidía con tres estados propios (respondida, conciliada, levantada). Una glosa ya
   radicada en la entidad, aceptada o anulada seguía en «Pendientes», salía de primera
   con «VENCIDA» y, con el tope de 200, le quitaba el cupo a una sin contestar. Ahora usa
   la misma regla del reloj que el resto del motor. La ratificada sigue pendiente,
   porque hay que contestarle otra vez.

5. **«Servicio objetado» ya no dice «código 1065».** En el concepto 189 de la
   HUS0000566818 el recuadro decía «QUIRÚRGICA (DQX) – código 1065». El 1065 era la
   cantidad de renglones del grupo: la IA lo tomó por un código y lo escribió en el
   nombre del servicio. El motor ya tenía la regla de que el código lo pone él y no la
   IA; faltaba aplicarla al nombre que da la IA. El CUPS que el motor sí comprueba sigue
   saliendo.

**Lo que se revisó y ya estaba arreglado:**
- el aviso falso «LA GLOSA SUPERA EL VALOR FACTURADO» (desde el 30-11);
- el «Contrato vigente» de SALUD MIA (desde el 01-12);
- el Formato DGH, que limpia el escrito de cada concepto (desde el 01-12);
- los artículos del Decreto 780 con puntos, que el revisor no leía (desde el 01-12);
- el «Vence en 9 días» del Asistente en una glosa ya radicada (P-305, hoy).

**Cómo se probó:**
- 208 pruebas nuevas: 151 del revisor, 12 de la versión corta, 24 de «Mis glosas» más 1
  en la página, 19 del servicio objetado y 1 del acta.
- Se quitó cada arreglo y sus pruebas fallaron (123 de las 151 del revisor, las 12 de la
  versión corta, 27 de las 30 de «Mis glosas» y 14 de las 19 del servicio). Las demás comprueban lo
  que no debía cambiar, y por eso pasan con y sin el arreglo.
- Las pruebas vecinas de cada tema pasaron: 5.611 del revisor, 719 de Salud Total, 5.472
  de «Mis glosas» y 1.680 del servicio objetado. Dos pruebas viejas de la página se
  ajustaron, porque revisaban el texto exacto de una función que ahora son dos.
- La batería completa, al cierre.
- **Los casos son armados a propósito.** Los escritos reales de la 566818 y la cláusula
  de FAMISANAR están en la base del PC. Falta verlo allá con un caso de verdad.

#### PENDIENTE
- **En el PC, después de fusionar:**
  - la próxima notificación de Salud Total: «Revisar qué va», y leer la versión corta de
    dos o tres grupos antes de bajar el archivo;
  - abrir «Mis glosas» y ver que una glosa ya radicada no esté en «Pendientes».
- **Se dejaron sin tocar, y por qué:**
  - «Circular Externa 048 de 2025» sigue sin leerse como cita. El motor mismo la nombra
    en cada escrito de tarifa SOAT y el catálogo no la tiene: leerla hoy pondría un aviso
    en todos. Va con la ficha de esa circular, en el plan de normativa.
  - La red de los códigos, que cambia un código SOAT escrito por la IA por el de la
    glosa (24-11). Es de las reglas viejas que reescriben el escrito: para tocarla hace
    falta un caso real grabado.
  - «Analizar todos» partió en 8 grupos lo que eran 3 (566818). Hace falta el texto real
    de esas observaciones, que está en la base del PC.
  - El control que no vio el párrafo de otra causal en la HUS0000570465. Hay que grabar
    ese papel en el juego dorado desde el PC.
  - «CUPS 198351» con el consecutivo del DGH: falta saber en qué pantalla sale.
  - La línea del manual del HUS que se escoge para citar la tarifa (ambulatoria en un
    paciente de urgencias). Es plata, y hace falta el caso real.
- **Lo decide Yesid** (sigue igual): el texto fijo de tarifas para Salud Total sin
  contrato, y lo que propuso Claude en P-305, P-306 y P-308.

#### LO QUE SIGUE
- Fusionar el PR y desplegar.
- Con el caso real a la mano, grabar en el juego dorado la HUS0000570465 y un grupo de
  la HUS0000566818, y seguir con la red de los códigos y los grupos de «Analizar todos».

#### CHANGELOG
- `app/services/acta_conciliacion_armar.py`: «CANTIDAD FACTURAS» con formato de número.
- `app/services/citation_verifier.py`: `_ANTES_DEL_NUMERO` y `_DEL_ANIO`, compartidos por
  todos los patrones que leen «tipo, número y año»; `_NormasEnPlural` y
  `_PATRONES_DE_NORMA`, que usan `verificar_citas` y `normas_que_ya_no_regian`.
- `app/services/veredicto_guardado.py` y `app/services/normativa.py`: los mismos patrones
  y «del».
- `app/services/salud_total_desde_la_bandeja.py`: `_es_lo_facturado`, `_las_del_grupo`,
  la cifra objetada se va con lo que la trae de la mano, y el espacio apartado para la
  petición en `version_corta`.
- `app/repositories/glosa_repository.py`: `ESTADOS_YA_NO_PENDIENTES` y
  `le_falta_contestar`. `app/api/routers/glosas.py` (`/glosas/mis-asignaciones`): el
  dato `pendiente` en cada renglón. `static/index.html`: `_misPendiente`.
- `app/services/glosa_service.py`: `_CODIGO_QUE_LE_COLGO_EL_MODELO` en
  `_linea_servicio_determinista`.
- Pruebas: `test_el_revisor_lee_del_y_los_plurales.py`,
  `test_salud_total_desde_la_bandeja.py`, `test_mis_glosas_no_cuenta_las_radicadas.py`,
  `test_mis_glosas_inventario_24_10.py`,
  `test_el_servicio_objetado_no_lleva_el_codigo_del_modelo.py` y
  `test_acta_conciliacion_armar.py`.
