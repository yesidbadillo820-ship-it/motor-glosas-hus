### Las pruebas que se vencen solas, y la vista previa de quemados en enero (14-12)

La batería final de la Fase 2b, parte 4, y de la 3.4 juntas salió el 14-12 con una sola
prueba en ROJO, que no era de esas ramas: la de la lista de la Papelera tenía escrita la
fecha del 12-11-2026, y la lista solo muestra lo borrado en los últimos 30 días. Desde el
12-12 a la 1:05 p. m. fallaba en todas las ramas, también en `motor-glosas`. Yesid fusionó
el #1521 y el #1522 a las 9:02 a. m. Era el mismo código que probó la batería: 40.526
pruebas pasan, y falla solo esa.

Lo que se hizo:

- **Se buscaron todas las que se vencen solas, no solo esa.** Se corrieron las 40.635
  pruebas con el reloj del equipo adelantado 60 días, al 12-02-2027. Se usó libfaketime,
  solo en el contenedor de Claude, y no va al repositorio. Una prueba que pasa hoy y falla
  con el reloj adelantado depende de la fecha. El rango incluye el cambio de año.
- **Salieron 3 casos de verdad:**
  1. **La Papelera.** La prueba borraba «ayer a las 6:05:09 p. m. (UTC)», no el 12-11-2026.
     El #1523 (chat de COOSALUD) la había arreglado ese mismo día de otra forma: fijó el
     «hoy» de la papelera en el 13-11-2026. Yesid fusionó el #1523 antes que este PR, y los
     dos arreglos quedaron juntos: el reloj en noviembre y el borrado «ayer», que para ese
     reloj quedaba en el futuro. La prueba pasaba, pero ya no comprobaba lo que decía. A
     las 5:40 p. m. se dejó uno solo, el del #1523, en la rama
     `opencode/papelera-una-sola-forma`. Además, la prueba ahora mira los días que le quedan
     a la glosa para restaurarse (30): si los dos relojes se vuelven a separar, falla. La
     batería completa de esa rama, con lo fusionado hasta el #1525, salió VERDE: 40.541
     pruebas pasan y 110 se saltan, en 24 min 35 s. La cobertura quedó en 88,62 %.
  2. **La página pública «Glosas a tiempo».** La prueba del simulador de plazos medía la
     alerta con el 4-12-2026 fijo. Desde el 26-12-2026 la página iba a decir «Ese plazo ya
     pasó», y la prueba se iba a caer sola. Ahora la alerta se mide con la fecha de hoy
     («Le quedan 15 días hábiles») y con una de 2020 («Ese plazo ya pasó»). La cuenta del
     4-12-2026 sigue igual, porque no depende del día.
  3. **La vista previa de quemados sin contrato.** Este caso no es una prueba, es el motor.
     Para saber si el recuadro «Lo que el motor leyó» dice la tarifa institucional de
     quemados, la vista previa miraba con el año de hoy. Del 1 de enero hasta que se cargue
     el salario mínimo de 2027, ese año no tiene salario. El recuadro iba a volver a decir
     «SOAT PLENO», lo que se arregló el 24-11-2026 con la HUS0000574344. Ahora mira con el
     último año que tiene su salario cargado. El escrito no cambia, porque lo arma el
     análisis con el año del servicio. *Lo propuso Claude.*
- **Lo demás no era del motor.** Los otros fallos con el reloj adelantado los causó la
  herramienta que lo adelanta: la hora de los archivos no se adelanta, las esperas con
  tiempo límite entre procesos se cuelgan, y hubo procesos colgados que hubo que detener. Se
  revisaron uno por uno: 43 en la primera corrida y 10 en la de las 2.359 que faltaban.
- **De paso, los festivos de 2027 y 2028.** Las tres listas escritas a mano coinciden día
  por día con la fórmula de `festivos_colombia`: la del motor (`glosa_service.FERIADOS_CO`),
  la del semáforo de vencimientos y la del extractor del detalle.
- **La batería completa salió VERDE.** Pasan 40.530 pruebas y 110 se saltan, en 29 min 23 s.
  El juego dorado pasa 347 de 347. La cobertura de `glosa_service.py` quedó en 88,63 %,
  con el piso en 88,30 %.

#### PENDIENTE

- **Cargar el salario mínimo y la UVB de 2027 cuando salgan** (P-326, decide Yesid). En
  `app/services/uvb.py` solo están 2025 y 2026. Mientras no estén, lo que pida 2027 usa las
  cifras de 2026 o no arma el escrito, según el caso. No se ponen cifras que no han salido.
- **La lista de festivos del motor llega hasta 2028.** Faltaría 2029 para
  `extemporaneidad_texto`, que la usa. No es urgente.
- **El simulador de la página pública no descuenta los festivos.** Cuenta de lunes a viernes:
  «4 de diciembre + 15 hábiles = 25 de diciembre», que es Navidad. Si se quiere que
  descuente los festivos de Colombia, lo decide Yesid (lo propuso Claude).
- Fusionar el PR de esta rama (lo fusiona Yesid).

#### LO QUE SIGUE

- Antes de cada fin de año, o cuando una prueba se caiga sola, repetir la corrida con el
  reloj adelantado. Es solo para el contenedor de Linux, porque en el PC no hay libfaketime:

  ```
  apt-get install -y faketime
  LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketimeMT.so.1 FAKETIME="+60d" \
    python3 -m pytest -v -n auto --dist worksteal --max-worker-restart=200 -p no:cacheprovider -rfE
  ```

  Hace falta un vigilante que detenga los procesos que pasan 3 minutos sin gastar CPU,
  porque son los que se cuelgan con las esperas. Un fallo es de verdad solo si no viene
  de un proceso detenido («node down»), no mira la hora de un archivo y no espera a otro
  proceso con tiempo límite.

#### CHANGELOG

- `tests/test_api/test_la_papelera_pregunta_antes_y_avisa.py`: la prueba de la lista borraba
  «ayer». Con el #1523 se juntaron los dos arreglos, y el 14-12 se dejó solo el del #1523,
  más la comprobación de los días que quedan para restaurar
  (`opencode/papelera-una-sola-forma`).
- `tests/test_frontend/test_la_landing_glosas_a_tiempo.py`: la alerta del simulador se mide
  con hoy y con 2020 (prueba nueva `test_la_alerta_se_mide_contra_el_dia_de_hoy`).
- `app/services/soat_pleno_reconocido.py`: `anio_para_la_vista_previa` (y `_hoy`).
- `app/api/routers/analizar.py`: la vista previa mira con `anio_para_la_vista_previa()`.
- `tests/test_api/test_preview_de_quemados_dice_la_tarifa_del_escrito.py`: dos pruebas
  nuevas, el año de la vista previa y el enero sin el salario del año nuevo. La segunda
  falla con la ruta de antes.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-326 en la sección 7 (Consulta Normativa y
  Liquidador de tarifas).
- La bitácora de la Fase 2b, parte 4, y la sección 3x de la guía de la auditoría cuentan la
  batería del 14-12 y el arreglo de la Papelera (commit traído de la rama de la parte 4).
