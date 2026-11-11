### Prueba y error de Radicar facturas nuevas (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los nueve y siga con Radicar
facturas nuevas». Los nueve eran los de Pre-auditoría, que van en el PR #1128. Lo que
sigue en el menú es Radicar facturas nuevas (5 · Facturas nuevas), el duodécimo botón
de la prueba y error. **Lo que sigue es la evaluación del 10-11, hecha sin cambiar
nada del motor. Los arreglos, del 11-11, están al final («Arreglado el 11-11-2026»).**

**Cómo se probó, y su límite.**
- En la copia de prueba, como administración, como gestor y como usuario de solo
  consulta.
- Con carpetas **ficticias** de Y: y de net22, armadas con la misma forma de las
  reales:
  - el mes, «1. COMPARTIDA», la entidad, el envío y la factura;
  - «Con inconvenientes»;
  - la carpeta de la entidad, con quién radicó y el envío con «OK» y su pantallazo.
- Con el reporte de Radicación de Cuentas del DGH, también ficticio.
- **Diez facturas inventadas** (HUS950001 a HUS950010), sin pacientes, una por cada
  caso: completas, sin el XML, con más de 22 días hábiles, en «Con inconvenientes»,
  sin el ZIP de net22, expedida sin llegar a Y:, ya radicada y de una entidad que no
  está en la ficha.
- **El recorrido completo:** sin informe → el informe de Y: → el paso 1 con sus
  filtros → el paso 2 (armar, la lista y el piloto) → el paso 3 (por dónde se radica,
  marcar, lo que el motor no deja marcar y quitar la marca).
- **Los casos difíciles:**
  - marcar y volver al paso 1;
  - armar otro día;
  - dos personas armando a la vez;
  - el radicador pasa la factura a la carpeta de la entidad y se actualiza el informe;
  - el motor se reinicia;
  - el informe es viejo;
  - entra el usuario de solo consulta.
- **Después, con volumen ficticio:** 6.000 facturas por radicar (1.500 listas) y
  1.500 paquetes armados.
- **Lo que no se pudo probar:**
  - con las carpetas reales de Y: y de net22, que desde la nube no se ven;
  - cuánto tarda armar por la red del hospital: aquí todo está en el mismo disco.
- Al terminar, la copia quedó como estaba.

**Qué hace.** Es el flujo para radicar las facturas nuevas ante cada entidad (Res.
2284 de 2023), en cuatro pasos. Nada se envía a ninguna entidad.
- **1. Revisar.** De lo que el último informe de Y: tiene por radicar, dice de cada
  factura si está LISTA o NO LISTA, y por qué. LISTA quiere decir:
  - está en la carpeta de Facturación;
  - trae el XML, el RIPS y el CUV;
  - sus nombres cumplen el Anexo Técnico 2;
  - y no han pasado 22 días hábiles desde la factura.
- **2. Armar paquete.** Una carpeta por factura LISTA, con lo del ZIP de net22 y los
  soportes de Y:, y una lista en Excel para el radicador. Tiene un piloto con una
  factura falsa.
- **3. Radicar.** Muestra por dónde se radica ante la entidad (de la ficha, sin
  usuario ni clave), y el radicador marca lo que ya subió. La marca queda «según el
  radicador» hasta que el informe de Y: vea la factura radicada.
- **4. Seguimiento.** Todavía no está.

**Nota: 7 de 10. Se queda.** El recorrido funciona completo, sin un solo error en la
página, y cada paso dice qué hace y qué no. Pierde por tres cosas:
- **no recuerda su propio trabajo:** lo que ya se armó o se marcó radicado sigue
  saliendo «LISTA» y se vuelve a armar otro día;
- **trabaja con el informe que haya,** así sea viejo, sin avisar;
- **le falta la mitad de lo que Yesid pidió en RF-13:** la lista de lo que exige
  cada EPS, el robot que entra a la plataforma y el paso 4.

**La prueba:**
- **Abre en 0,2 s.** Sin informe lo dice claro: «Todavía no hay un informe de Y:.
  Abra Radicación y plazos y pulse "Actualizar el informe"».
- **Paso 1, con las diez facturas:**
  - «Por radicar 9 · $ 4.842.500», «LISTAS 5 · $ 2.367.300» y «NO LISTAS 4». Las
    sumas se comprobaron a mano.
  - Cada NO LISTA dice por qué:
    - «LE FALTA: XML de la factura»;
    - «PASARON 48 DÍAS HÁBILES DESDE LA FACTURA: la entidad la puede devolver por
      DE56»;
    - «LE FALTA UN SOPORTE MÉDICO (está en "Con inconvenientes")»;
    - «FACTURACIÓN NO HA DEJADO SUS SOPORTES EN Y:».
  - **Los 48 días hábiles están bien contados:** del 1 de septiembre al 10 de
    noviembre, sin los festivos del 12 de octubre y del 2 de noviembre.
  - Los filtros de entidad, mes y «solo las LISTAS / solo las NO LISTAS» funcionan.
- **Paso 2:**
  - «ARMADAS 2 · YA ESTABAN 0 · REVISAR 1». La carpeta completa quedó con 7
    archivos: 5 del ZIP de net22 y 2 de Y:.
  - **Nunca un archivo tapa a otro.** Una factura traía `HUS950002.pdf` en net22 y
    otro distinto, con el mismo nombre, en Y:. Quedaron los dos, el de Y: como
    `HUS950002__de_Y.pdf`, y la factura salió con «REVISAR».
  - La factura sin el ZIP de net22 se armó con lo que había en Y: y lo dice: «no se
    encontró el ZIP de la factura en net22\pdf».
  - El mismo día, otra vez: «YA ESTABAN 2». No repite.
  - El piloto: «factura FALSA HUS9999999 de COOSALUD. No se radica», en la carpeta
    PILOTO, con su LÉAME.
- **Paso 3:**
  - Muestra el portal, el correo, el contacto y el teléfono de la ficha. **No
    muestra usuario ni clave** (RF-02).
  - La entidad que no está en la ficha: «El motor no sabe por dónde se radica:
    búsquelo en RADICAR FACTURAS ENTIDADES antes de radicar».
  - Marca con la fecha y el número de radicado. **No deja marcar:**
    - con fecha de después de hoy;
    - con fecha de antes de la factura;
    - una factura sin paquete armado;
    - una que ya tiene marca.
  - Quitar la marca pide el motivo y no borra: queda quién, cuándo y por qué.
  - **La confirmación funciona.** Se pasó la carpeta de la HUS950001 a la carpeta de
    la entidad, con su pantallazo, y se actualizó el informe:
    - en el paso 3 salió «Radicada y confirmada. El informe de Y: la ve radicada:
      está en la carpeta de la entidad»;
    - y dejó de salir en el paso 1.
- **Con volumen** (todo en el mismo disco):
  - el paso 1 contesta en menos de 0,1 s y pinta 3.000 renglones en 1 s;
  - armar 1.500 paquetes: 3 s, diciendo por cuál va («Armando 411 de 1500»);
  - el paso 3 con 1.500 paquetes: 0,6 s.

**Lo que no cuadra:**
1. **Lo que ya se armó, y lo que ya se marcó radicado, sigue saliendo «LISTA». Al
   armar otro día, se arma otra vez.**
   - En la prueba se marcaron radicadas la HUS950001 y la HUS950002. El paso 3
     decía «Por radicar 0 · Según el radicador 2».
   - El paso 1 seguía diciendo «LISTAS 2: se pueden radicar», y el botón, «Armar el
     paquete de las 2 facturas LISTAS de COOSALUD».
   - Se armó como si fuera otro día: «ARMADAS 2: carpetas nuevas». Quedaron dos
     carpetas de fecha con las mismas dos facturas.
   - La lista nueva las trae como «ARMADA». No dice que ya estaban armadas ni que
     ya estaban marcadas radicadas.
   - **El riesgo:** quien trabaje con la carpeta del día radica dos veces la misma
     factura.
   - **Por qué pasa:** el paso 1 solo mira el informe de Y:, y el informe no cambia
     hasta que la carpeta se mueve en Y: o el DGH trae la fecha. El paso 2 solo mira
     si la factura se armó **hoy**.
   - **Arreglo que propongo:**
     - que el paso 1 diga «ARMADA el dd/mm» o «RADICADA SEGÚN EL RADICADOR el
       dd/mm», y que esas no cuenten como listas por armar;
     - que el paso 2 arme solo las que no tienen paquete;
     - y una casilla «volver a armar también las que ya tienen paquete», para cuando
       Facturación corrigió algo.
2. **Con un informe viejo no avisa, y los días hábiles quedan congelados.**
   - El informe de Y: no se actualiza solo: alguien tiene que oprimir «Actualizar el
     informe» en «Radicación y plazos».
   - Los días hábiles y el «LISTA» de cada factura son los del día del informe, no
     los de hoy.
   - En la prueba se dejó el informe con fecha del 26 de octubre, dos semanas
     atrás. La pantalla siguió diciendo «LISTA · Completa y a tiempo», con los
     mismos días, y la fecha del informe en letra gris, sin ningún aviso.
   - **El riesgo:** una factura que ya pasó los 22 días hábiles sale «a tiempo» y
     se arma.
   - **Arreglo que propongo:**
     - que los días hábiles se cuenten a hoy cada vez que se abre la pantalla;
     - que la que ya pasó de 22 salga NO LISTA, aunque el informe sea viejo;
     - un aviso amarillo cuando el informe no sea de hoy: «El informe es de hace N
       días: actualícelo antes de armar».
3. **Hay un solo armado para todo el motor, y «Bajar la lista» baja la del último
   que armó.**
   - Dos pedidos a la vez, de COOSALUD y de otra entidad: el motor contestó a los
     dos «Armando… COOSALUD». El segundo no arrancó y no lo dijo: esa persona ve el
     avance y el resultado del otro como si fueran suyos.
   - El gestor armó otra entidad. Administración, con COOSALUD escogida, vio en el
     paso 2 el resultado del gestor, y «Bajar la lista» le bajó la lista de la otra
     entidad.
   - El archivo baja siempre como `LISTA_PARA_RADICAR.xlsx`. En la carpeta sí queda
     con su nombre: `LISTA_PARA_RADICAR_COOSALUD_2026-11-10.xlsx`.
   - Cuando el motor se reinicia (pasa con cada versión nueva), el botón de la lista
     desaparece. La lista sigue en la carpeta.
   - **Arreglo que propongo:**
     - que el resultado diga de qué entidad y de qué mes es, y quién lo armó;
     - que al segundo le diga «está armando Fulano para tal entidad: espere»;
     - que la lista se baje por entidad, la última de esa entidad, leída de la
       carpeta y con su nombre.
4. **La misma entidad puede salir dos veces en el selector.**
   - En la prueba salieron «COOSALUD · 6» y «COOSALUD ENTIDAD PROMOTORA DE SALUD
     S.A. · 1».
   - **Por qué pasa:** la factura que está en Y: toma el nombre de la carpeta. La
     que todavía no ha llegado a Y: toma el nombre del DGH o el del NIT.
   - Al escoger «COOSALUD» no sale la factura que Facturación no ha dejado en Y:.
   - **Sin comprobar en el PC:** con las carpetas reales depende de cómo nombre
     Facturación cada carpeta. Se ve abriendo el selector de entidades.
   - **Arreglo que propongo:** un solo nombre por entidad, el del NIT de la factura,
     que es el que ya usa el «recorrido» de «Radicación y plazos». El de la carpeta,
     solo cuando no haya otro.
5. **Dos topes sin salida.**
   - **Más de 3.000 facturas de una entidad en un mes:** se ven 3.000 y dice
     «escoja una entidad o un mes para ver el resto», aunque ya estén escogidos. No
     hay cómo buscar una factura por su número ni cómo bajar la tabla.
   - **Marcar más de 500 de una vez:** «elegir todas» escoge las 1.500, la ventana
     dice «Marcar las 1500 radicadas» y contesta «"facturas" trae demasiados: máximo
     500». No marca ninguna y no hay cómo escoger solo 500.
   - **Arreglo que propongo:**
     - un buscador por número de factura en el paso 1, y «Bajar a Excel» lo que se
       está viendo;
     - que la pantalla marque de a 500 por su cuenta, y que el mensaje hable claro.
6. **La lista para el radicador esconde lo que hay que revisar.**
   - La columna «Qué mirar» trae tres renglones en **todas** las facturas que
     tienen su ZIP: «…(Y:): no se copió; el ZIP de net22 ya trae lo de la DIAN, el
     RIPS y el CUV». Eso no es para mirar: es lo normal. El aviso de verdad queda en
     la mitad.
   - Al armar otra vez el mismo día, el estado pasa de «REVISAR» a «YA ESTABA
     ARMADA», la celda pierde el color y el contador dice «REVISAR 0». En el paso 3
     el aviso sí se sigue viendo.
   - **Arreglo que propongo:** «Qué mirar» solo con lo que hay que mirar; lo demás
     ya está en la hoja ARCHIVOS. Y que la que ya estaba armada conserve su
     «REVISAR».
7. **Al usuario de solo consulta le sale en el menú y no le abre.**
   - Ve «No se pudo cargar. Se requiere rol AUDITOR o superior», con un botón
     «Reintentar» que no sirve, y debajo los pasos 2 y 3 con el botón del piloto,
     que tampoco le funciona.
   - La guía (3.4) dice «Quién la ve: todos los roles».
   - **Es decisión de Yesid.** Propongo quitarla del menú de ese rol y corregir la
     guía: es una pantalla de trabajo, y «Radicación y plazos» tampoco le abre el
     informe.
8. **Menores:**
   - el número del selector de mes no es el de la entidad escogida: con COOSALUD
     dice «NOVIEMBRE 2026 · 6» y la tarjeta, «Por radicar 3»;
   - con una sola factura, la pregunta dice «las 1 facturas LISTAS»;
   - la pregunta nombra siempre `D:\USUARIO CARTERA\Documents\SIIFA\RADICACION`,
     así la carpeta de los paquetes sea otra. El resultado sí dice la de verdad;
   - en el paso 3 los números van sin punto: «1500»;
   - «Completa y a tiempo» no dice qué miró: el XML, el RIPS, el CUV y los nombres.
     No mira los soportes médicos ni lo que pide cada entidad;
   - dentro de la carpeta de cada factura queda un archivo del motor,
     `_ARMADO.json`, y la lista dice «el radicador sube cada carpeta». Si la
     comprime o la sube entera, ese archivo se va con los soportes. Propongo
     guardarlo fuera de la carpeta de la factura.

**Lo que le falta para el trabajo diario** (no son errores; lo propone Claude):
- **El envío.** En Y: y en el DGH el trabajo va por envío, y el «OK» se le pone al
  envío. La pantalla y la lista van por factura y no dicen de qué envío es cada una.
  El informe ya lo sabe.
- **La urgencia.** Las LISTAS salen por número de factura. No hay nada que diga
  cuáles están a 2 o 3 días de pasar los 22: esas deberían ir primero y en amarillo.

**Lo que falta de lo que pidió Yesid en RF-13** (09-11-2026):
- «revisa todos los soportes que esten bien tipificados que vayan todos los archivos
  como lo piden las EPS»: la lista de lo que exige cada EPS todavía no existe;
- «entre a las plataformas y se radique»: el robot. Lo propuesto es empezar con una
  sola entidad y la factura falsa;
- el paso 4, Seguimiento.

### Arreglado el 11-11-2026

**Lo que pidió Yesid el 11-11-2026:** «Sigue con todos los arreglos». Son los ocho
de arriba. El 7 (el rol de consulta) era decisión suya y quedó anotado como RF-14.

**Los ocho, como quedaron:**
1. **Lo ya trabajado no vuelve a salir «LISTA», y no se arma dos veces.**
   - En el paso 1, la factura con paquete sale «ARMADA · Paquete del dd/mm» y la que
     el radicador marcó, «RADICADA SEGÚN EL RADICADOR · el dd/mm · N° …».
   - Las tarjetas son cuatro: «Por radicar», «LISTAS por armar», «Ya armadas o
     radicadas» y «NO LISTAS». Las cuatro suman el total.
   - El paso 2 arma solo las que no tienen paquete, de hoy o de otro día. Las
     marcadas radicadas no se arman nunca. Cuando no queda nada, el botón se apaga:
     «No hay facturas LISTAS por armar de …».
   - Hay una casilla, «Volver a armar también las que ya tienen paquete», para
     cuando Facturación corrigió algo. Las arma en la carpeta de hoy.
2. **Los días hábiles se cuentan a hoy, y el informe viejo se avisa.**
   - Cada vez que se abre la pantalla o se arma, los días hábiles se cuentan a ese
     día. La que ya pasó de 22 sale NO LISTA y no se arma.
   - Si el informe no es de hoy, sale un aviso amarillo: «El informe de Y: es de
     hace N días…». La pregunta de antes de armar también lo dice.
3. **El armado dice de quién es, y la lista se baja por entidad.**
   - El resultado dice la entidad, el mes, quién lo pidió y a qué hora terminó. Solo
     sale con esa entidad escogida.
   - Sigue habiendo un solo armado a la vez. Al que llega segundo se le dice: «Ahora
     mismo se está armando el paquete de … que pidió … El de … no arrancó».
   - La lista se baja por entidad, con su nombre
     (`LISTA_PARA_RADICAR_<ENTIDAD>_<fecha>.xlsx`). También se puede bajar desde el
     paso 3, así el motor se haya reiniciado.
4. **Cada entidad sale una sola vez.**
   - El nombre es el de la ficha de entidades para el NIT de la factura. Sin NIT, el
     del DGH; al final, el de la carpeta de Y:.
   - Nunca se juntan dos entidades por el parecido del nombre.
   - Lo que se armó antes, en la carpeta del nombre viejo, se sigue viendo.
   - **Vale desde el próximo informe de Y:.** El que está guardado en el PC conserva
     los nombres de antes.
5. **Los dos topes ya tienen salida.**
   - Un buscador por número de factura, que busca en todas y no solo en las 3.000
     que se ven.
   - «Bajar a Excel», con todas las de lo escogido y una hoja LÉAME.
   - Al marcar más de 500, la pantalla las manda de a 500.
6. **La lista del radicador.**
   - «Qué mirar» trae solo lo que hay que mirar. Lo normal («no se copió; el ZIP ya
     lo trae») pasó a la hoja ARCHIVOS, archivo por archivo.
   - Trae todos los paquetes de la carpeta del día, así se armen en varias tandas.
   - La que ya estaba armada conserva su «REVISAR».
7. **El rol de consulta** ya no la tiene en el menú (RF-14). Si llega por la
   dirección, la pantalla le dice que es de trabajo, sin botones. La guía (3.4) quedó
   corregida.
8. **Los menores:**
   - las cuentas del selector son las de lo escogido;
   - el singular de la pregunta;
   - la carpeta de verdad en la pregunta y en el paso 2;
   - los miles con punto;
   - debajo de las tarjetas dice qué quiere decir «LISTA»;
   - lo que el motor anota de cada paquete va en `<fecha>\_MOTOR_NO_SUBIR`, fuera de
     la carpeta que se sube. Los paquetes de antes se siguen leyendo.

**Lo que no se hizo:** decir el envío de cada factura y poner primero las que están
por pasar los 22 días. No estaban entre los ocho: quedaron como P-184.

**Cómo queda la nota (la pone Claude): 8 de 10.** Ya no olvida su propio trabajo
ni trabaja a ciegas con un informe viejo. Lo que le falta no son errores: es lo que
falta construir de RF-13.

**Cómo se comprobó:**
- **Batería local VERDE:** 26.416 pruebas pasan y 55 se saltan, sobre la rama con
  la base ya traída (11-11-2026). Va en el **PR #1129**, en borrador. El #1128 ya
  estaba fusionado, así que este es un PR nuevo.
- **99 pruebas nuevas.** Corridas contra el código de antes, 96 no pasan. De las
  otras tres, dos vigilan cosas que ya estaban bien y una revisa la guía.
- **En vivo, en la copia de prueba, con las carpetas ficticias:**
  - las tres formas del nombre de COOSALUD (la carpeta, el DGH y el NIT) quedaron
    como una sola entidad, con 8 facturas;
  - se armó, se marcó una y se armó «otro día»: «No se armó nada nuevo: de las 3
    LISTAS, 2 ya tienen su paquete armado y 1 ya está marcada como radicada»;
  - dos pedidos a la vez: uno arrancó y al otro se le dijo quién estaba armando;
  - con el informe puesto dos semanas atrás: el aviso amarillo, y la factura que ya
    llevaba 24 días hábiles salió NO LISTA;
  - el rol de consulta: fuera del menú, y por la dirección ve el aviso;
  - sin errores en la página en ningún paso.
- **Con volumen ficticio** (6.000 facturas por radicar, 1.500 paquetes):
  - el paso 1 contesta en 0,15 s y encuentra una factura que no estaba entre las
    3.000 a la vista;
  - se marcaron las 1.500 desde la pantalla, en tres tandas de 500, en medio
    segundo;
  - con 36.000 paquetes armados de 60 entidades, el paso 1 contesta en 0,7 s la
    primera vez (recién arrancado el motor) y entre 0,2 y 0,3 s después. Medido
    otra vez el 11-11, antes de abrir el PR: la nota decía «menos de 0,2 s», que
    era solo la lectura de los paquetes, sin lo demás del paso.
- **Lo que no se pudo comprobar:** con las carpetas reales de Y: y net22 del PC.

#### PENDIENTE

- **Probar en el PC, con un informe de Y: nuevo:**
  - que cada entidad salga una sola vez en el selector;
  - armar el paquete de una entidad pequeña y mirar la carpeta del día: las carpetas
    de las facturas, la lista y `_MOTOR_NO_SUBIR`;
  - cuánto tarda armar por la red del hospital.
- **Falta que Yesid confirme** lo que propuso Claude junto a RF-14 (está en
  `docs/DECISIONES_DEL_AUDITOR.md`).
- **P-184:** el envío de cada factura y las urgentes primero.
- Siguen sin contestar las tres preguntas de los nombres de la evidencia (RF-13) y
  la P-170 (el PDF que solo trae el número de la factura).
- Lo que falta de RF-13: la lista de lo que exige cada EPS, el robot y el paso 4.

#### LO QUE SIGUE

- **Validadores** (5 · Facturas nuevas), con sus pestañas «RIPS» y «ADRES (FURIPS)».
- Después: 6 · Consultar (Normatividad, Contratos y tarifas y Soportes) y
  7 · Informes.

#### CHANGELOG

- **El motor:**
  - `app/services/radicar_facturas.py`: un solo nombre por entidad
    (`_un_solo_nombre`, `nombre_unico`), los días hábiles a hoy (`al_dia`), los
    cuatro grupos del paso 1 (`filas_vivas`), las cuentas de lo escogido
    (`opciones`), `ver` y `buscar` antes del tope (`revisar`) y el Excel (`excel`).
  - `app/services/armar_paquete.py`: no arma lo que ya tiene paquete ni lo marcado
    (`armar`, con `marcadas` y `de_nuevo`); lo anotado va en `_MOTOR_NO_SUBIR`; la
    lista se arma con todos los paquetes del día; `Ocupado` cuando otro está
    armando; la lista por entidad (`lista_de`); las carpetas de días pasados no se
    vuelven a listar (`Paquetes`).
  - `app/services/radicar_marcas.py`: lo ya trabajado de cada factura (`trabajo`,
    `marcadas`) y la lista de la entidad en el paso 3.
  - `app/services/informe_radicacion_y.py`: cada fila lleva el NIT que trae el DGH.
  - `app/api/routers/radicar_facturas.py`: `/opciones` y `/revisar` con lo escogido,
    `ver` y `buscar`; `/revisar/excel`; `/armar` contesta 409 si otro está armando;
    `/armar/lista?entidad=`.
- **La pantalla:** `static/v2/v2-radicar-facturas.js`, `static/v2/v2-base.js` (la
  marca `sinConsulta` del menú) y `static/v2/v2.css`.
- **Documentos:** la guía (2.8 y 3.4) y el registro (RF-14 y P-184).
- **Pruebas nuevas (99):**
  - `tests/test_services/test_lo_que_salio_en_la_prueba_de_radicar_facturas.py` (39);
  - `tests/test_services/test_lo_que_salio_en_la_prueba_de_radicar_facturas_armar.py`
    (35);
  - `tests/test_api/test_lo_que_salio_en_la_prueba_de_radicar_facturas_api.py` (17);
  - `tests/test_frontend/test_lo_que_salio_en_la_prueba_de_radicar_facturas.py` (8).
- **Pruebas de antes que se ajustaron** (cambiaron a propósito): las de
  `test_radicar_facturas*`, `test_armar_paquete*` y `test_una_sola_pagina.py`
  (consulta ve una pantalla menos).
- De paso, del PR #1128: dos pruebas viejas de la pantalla de Pre-auditoría
  (`tests/test_frontend/test_vista_previa_del_envio.py`) no conocían la función nueva
  que refresca las tarjetas. La batería completa dio ROJO por una de ellas y, ya
  corregidas, VERDE (26.148 pruebas).
