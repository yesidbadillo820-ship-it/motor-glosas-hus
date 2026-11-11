### Prueba y error de Radicar facturas nuevas (10-11)

**Lo que pidió Yesid el 10-11-2026:** «dale, arregle los nueve y siga con Radicar
facturas nuevas». Los nueve eran los de Pre-auditoría, que van en el PR #1128. Lo que
sigue en el menú es Radicar facturas nuevas (5 · Facturas nuevas), el duodécimo botón
de la prueba y error. **Esta nota es solo la evaluación: no se cambió nada del motor.**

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

#### PENDIENTE

- **Yesid dice cuáles de los ocho se arreglan.**
- **Decisión de Yesid (punto 7):** si el usuario de solo consulta ve esta pantalla.
- **Para mirar en el PC:**
  - el selector de entidades de «Radicar facturas nuevas»: si una misma entidad sale
    dos veces, con el nombre corto y con el largo (punto 4);
  - cuántas facturas por radicar tiene la entidad más grande en un mes: si pasa de
    3.000, el punto 5 ya estorba;
  - cuánto tarda armar un paquete de verdad, por la red.
- Siguen sin contestar las tres preguntas de los nombres de la evidencia (RF-13) y
  la P-170 (el PDF que solo trae el número de la factura).

#### LO QUE SIGUE

- **Validadores** (5 · Facturas nuevas), con sus pestañas «RIPS» y «ADRES (FURIPS)».
- Después: 6 · Consultar (Normatividad, Contratos y tarifas y Soportes) y
  7 · Informes.

#### CHANGELOG

- Sin cambios de código: es la evaluación.
- De paso salió un arreglo de las pruebas de Pre-auditoría, que va en el PR #1128:
  dos pruebas viejas de la pantalla (`tests/test_frontend/test_vista_previa_del_envio.py`)
  no conocían la función nueva que refresca las tarjetas. La batería completa dio
  ROJO por una de ellas y, ya corregidas, VERDE (26.148 pruebas).
