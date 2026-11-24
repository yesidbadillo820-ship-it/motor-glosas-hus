### El motor ya no inventa un contrato con UISALUD, y avisa la diferencia con el SOAT en UVB (24-11)

**Qué pidió Yesid:** «Que el motor no invente contrato con UISALUD». Es la tarea que
salió de la conciliación de la factura HUS0000550157. La respuesta inicial
(GI-30-5502-2026) habló de un «ANEXO TARIFARIO ADJUNTO AL CONTRATO… VALIDADA POR EL
MINISTERIO DE SALUD», y con UISALUD no hay contrato. Además defendió lo facturado como
«SOAT pleno» de la Circular 047, que es justo la base con que glosó UISALUD.

**Lo que decidió Yesid** (cuadro de preguntas del chat, 24-11; quedó en MG-22 y MG-23
del registro de decisiones):
- **El párrafo de Cartera de las «adiciones presupuestales»:** «Solo si el motor conoce
  un contrato (Recomendado)». Sale cuando la malla o coordinación tienen un contrato con
  esa entidad. Si no tiene ninguno, no sale.
- **El SOAT en UVB sin contrato:** «Avisar y que decida el gestor (Recomendado)». El
  motor deja de defender lo facturado como SOAT pleno, y el papel trae un aviso con la
  norma y la cuenta.

**Lo que se hizo:**
- **Un freno nuevo.** Funciona cuando el motor no le conoce ningún contrato a la
  entidad, ni en la malla ni confirmado por coordinación. Revisado el 24-11: UISALUD,
  Sanitas, Salud Total, Mutual Ser, SURA, Comfenalco, Savia, Cajacopi y la ADRES.
  - Si la IA escribe que hay un contrato, un anexo tarifario o una tarifa pactada, el
    motor le pide un segundo intento y le dice qué frase quitar.
  - Si insiste, el escrito queda NO LISTO, con el recuadro «EL ESCRITO AFIRMA UN
    CONTRATO QUE EL MOTOR NO CONOCE CON ESTA ENTIDAD». Ese recuadro no llega al papel
    que se radica.
  - No cuentan lo negado («NO EXISTE CONTRATO…»), lo condicionado, lo que dice la
    entidad, lo que dice una norma ni lo citado.
  - «UISALUD AFIRMA QUE…» ahora se reconoce como dicho por la entidad.
- **El párrafo de Cartera** ya no sale con una entidad sin contrato: ni en el escrito
  de la IA, ni en el texto fijo de tarifa, ni en el de factura de compra. La frase «NO
  EXISTE CONTRATO PACTADO…», que en ese caso es cierta, se queda. Con el Dispensario,
  NUEVA EPS, COOSALUD, la Policía y el FOMAG sigue saliendo como antes.
- **El aviso del SOAT en UVB**, en amarillo: «DECIDA SI ACEPTA LA DIFERENCIA CON EL
  SOAT EN UVB». Trae:
  - la norma: Decreto 887 de 2001, art. 1. El SOAT es obligatorio en el accidente de
    tránsito, en los eventos catastróficos y en la atención inicial de urgencias sin
    acuerdo; fuera de eso, es solo de referencia;
  - la cuenta del código. Ejemplo: consulta 39145, 7,44 UVB × $12.110 = $90.100;
    facturado $114.900; diferencia $24.800;
  - lo que reconoce la entidad, y cuánto se aparta del SOAT.

  Es un dato que decide el gestor, no un NO LISTO. Si el escrito de la IA defiende lo
  facturado con el SOAT pleno, hay segundo intento, con la cuenta.

**Comprobado:**
- La cuenta, con la glosa real de UISALUD: da lo mismo que el informe de la
  conciliación. Con la troponina I no sale, porque no tiene SOAT, y tampoco con la Rx
  de tórax, que tiene dos códigos SOAT.
- El freno marca las tres frases reales de la respuesta GI-30-5502-2026.
- En el motor completo, con la IA de prueba: hay segundo intento, NO LISTO si insiste
  y nada si corrige. Con FAMISANAR, que tiene contrato, no pasa nada.
- Los 22 escritos reales del juego dorado son todos de FAMISANAR: con contrato, el
  freno no aplica.

**Con lo de PROTEGER, de otra sesión del mismo día** (`soat_pleno_reconocido`,
PR #1262 y #1266): ese recuadro sale en las glosas de tarifa (TA) en que la entidad
escribe «SOAT/UVB PLENO». La glosa SO4201 de UISALUD no lo dispara. Si una glosa
dispara los dos, los dos dicen que decide el gestor, y el de este cambio trae la
cuenta. Las pruebas de las dos sesiones pasan juntas.

#### PENDIENTE

- **Lo propuso Claude y falta que Yesid lo confirme** (está en MG-22 y MG-23):
  - el NO LISTO del contrato inventado;
  - que con la entidad «OTRA / SIN DEFINIR» el párrafo de Cartera siga saliendo,
    porque no se sabe si tiene contrato;
  - que el aviso del SOAT sea un dato y no un NO LISTO;
  - que el aviso salga solo con la fecha del RIPS.
- El texto fijo de tarifa sin contrato (glosas TA, que no pasan por la IA) sigue
  pidiendo lo facturado «conforme al manual tarifario SOAT». Lleva el aviso, pero el
  texto no se cambió.
- Probarlo con un caso real: la próxima glosa de UISALUD que se analice en el PC.
- Si con alguna de las entidades de la lista de arriba sí hay contrato, hay que
  cargarlo en el motor. Si no, el escrito que lo nombre quedará NO LISTO.

#### LO QUE SIGUE

- Con la próxima glosa de una entidad sin contrato: grabar el papel en el juego dorado
  (`tools/grabar_caso_real.py`).

#### CHANGELOG

- `app/services/contrato_sin_fecha.py`:
  - `es_ficha_sin_contrato`;
  - `_AFIRMA_QUE_HAY_CONTRATO` (el anexo tarifario del contrato, el contrato
    suscrito o institucional);
  - `afirmaciones_de_un_contrato`, sobre `_frases_que_afirman`, que comparte con
    `afirmaciones_del_contrato`, que sigue igual;
  - en `_lo_de_la_entidad`, la última palabra del nombre, con
    `_NO_SON_NOMBRE_AL_FINAL`.
- `app/services/glosa_service.py`:
  - `_entidad_sin_contrato`;
  - en `analizar`, el defecto `afirma_un_contrato_que_no_existe` y el freno del final;
  - el defecto `defiende_lo_facturado_con_el_soat` y el aviso del SOAT;
  - `_con_el_acuerdo_de_voluntades` recibe la entidad, y en
    `generar_texto_injustificada` la premisa se quita solo si hay contrato.
- `app/services/acuerdo_de_voluntades.py`: `la_entidad_tiene_contrato`.
- `app/services/factura_de_compra.py`: el párrafo de Cartera, con la misma regla.
- Nuevo `app/services/soat_sin_contrato.py`: `lo_que_dice_la_entidad`, `la_cuenta`,
  `defiende_con_el_soat`, `para_la_ia` y `aviso`.
- `app/services/marcas_de_bloqueo.py`: las dos marcas nuevas. La del SOAT va en
  `MOTIVOS_QUE_SON_DATOS`.
- Pruebas nuevas: `tests/test_services/test_no_se_inventa_contrato_sin_contrato.py` y
  `test_el_soat_en_uvb_sin_contrato.py`. Casos agregados en
  `test_sin_acuerdo_de_voluntades.py` y en `test_la_factura_de_compra_del_17_09.py`.
- `docs/DECISIONES_DEL_AUDITOR.md`: MG-22 y MG-23.
- La primera batería salió ROJA, con 2 fallas de este cambio, y se arreglaron:
  - `test_los_datos_que_faltan_no_son_no_listo.py` cuenta los motivos que son datos.
    Ahora son siete;
  - el aviso leía el CUPS con `locals()`, que una prueba prohíbe desde el 09-09
    (`test_no_se_abstiene_teniendo_el_servicio.py`). Ahora lee la variable.
