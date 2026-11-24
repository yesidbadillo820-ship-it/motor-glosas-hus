# Las capturas de la guía de uso

Aquí están las imágenes de `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` (carpeta `img/`).
Se tomaron el 09-11-2026 de **una copia del motor con datos ficticios**, nunca del
motor del PC.

## Cómo se tomaron

1. Se arrancó el motor en local, con una base SQLite nueva y una `SECRET_KEY` de
   prueba. Se usó `uvicorn app.main:app` con `DATABASE_URL` apuntando a esa base.
2. Se sembraron:
   - cuatro cuentas de prueba, una por rol, con correos `@ejemplo.test`;
   - seis glosas inventadas: pacientes «PACIENTE FICTICIO n» y facturas
     `HUS00009000nn`.
3. **Antes de cualquier captura, en la base de prueba:**
   - las cuentas que el motor crea solo al arrancar (`USUARIOS_CORPORATIVOS` en
     `app/main.py`) son las cuentas reales del equipo, con nombre y correo. Se
     cambiaron por «Gestor ficticio NN» y `gestorNN@ejemplo.test`.
   - los números de la tabla `contratos` se cambiaron por `CONTRATO-EJEMPLO-NNN`.
4. Con Playwright se entró como administración y se abrió cada pantalla, con
   `?festivo=off` para que no saliera el tema de temporada. La ventana era de
   1366 × 820 y la escala 1,25.
5. Para «Subir Excel» se usó un libro de Cartera ficticio, armado con las mismas
   funciones de `tests/test_services/test_entrada_unica.py`.
6. Para el resultado de «Analizar glosa» se analizó una glosa ratificada ficticia,
   que se responde con el texto fijo, sin IA.
7. Las imágenes se redujeron a 1366 px de ancho y 128 colores.

## Lo que se tapó o se dejó fuera

- **En `10-analizar-resultado.png` se tapó el contrato.** El número y la tarifa del
  contrato salen de los archivos de datos del código, no de la base.
- **Estas pantallas van en la guía solo con texto:**

  | Pantalla | Por qué |
  |---|---|
  | Contratos y tarifas, Malla contractual y Radicación ante entidades | Muestran contratos reales, una ruta del servidor y enlaces a los portales. |
  | Soportes y Mis glosas | Traen una ruta del servidor o un nombre real escritos en la propia pantalla. |
  | Diagnóstico y Radicar en portales | En la copia de prueba salen en rojo por falta de claves, y en el PC no. |

Si se vuelven a tomar las capturas, se repiten los pasos 3 y 7, y se revisa cada
imagen antes de subirla.

## El menú por etapas (09-11-2026)

Ese mismo día el menú pasó a ir por etapas (PN-26). Se volvieron a tomar dos capturas,
con la misma copia de prueba y los mismos pasos:
- `02-inicio.png`, Inicio con el menú nuevo;
- `03-menu-etapas.png`, el menú con «Administración» y «En prueba» abiertos, con la
  ventana más alta (1366 × 1400) para que quepa entero. Reemplaza a `03-menu-mas.png`.

**En las demás capturas el menú de la izquierda se ve como era antes.** Lo de cada
pantalla es igual, y la guía lo dice en su encabezado. Lo que falta es volver a tomarlas
con el menú nuevo. En las pantallas que tienen pestañas (la bandeja, Informes, Subir
Excel…) también va a salir la fila de pestañas de arriba.

## Validadores (11-11-2026)

Ese día cambiaron las dos pestañas de «Validadores» (los diez arreglos de la prueba y
error). Se volvió a tomar `24-validador-rips.png`, con la misma copia de prueba y los
mismos pasos: como administración, con un RIPS ficticio (`HUS970001`) ya revisado. Trae
el menú por etapas y la fila de pestañas.

## Informes (11-11-2026)

Ese día cambiaron «Gestión», el «Mando ejecutivo» y el «Tablero» (los arreglos de la
prueba y error de «7 · Informes»). Se volvieron a tomar dos capturas, como
administración, con el menú por etapas y la fila de pestañas:
- `23-informes.png`, la pestaña «Gestión»;
- `26-mando.png`, el Mando ejecutivo nuevo.

Se tomaron de otra copia de prueba, más grande: 7.910 glosas ficticias, con entidades
«ENTIDAD FICTICIA A…» y facturas `HUS00090…`. Antes de las capturas se repitió el paso
3, y además:
- las cuentas del equipo que el motor crea al arrancar pasaron a «Persona ficticia NN»;
- el nombre del gestor que traían las glosas desde el Excel pasó a «Gestor del Excel
  NN» (los «Gestor ficticio NN» ya eran cuentas de prueba);
- se comprobó, pidiéndole al motor la foto del Mando, que ningún nombre de los que
  salen en pantalla fuera real.

El Tablero sigue sin figura: la guía lo explica con texto.

## Configuración (12-11-2026)

Ese día «Configuración» se partió en dos pestañas (los arreglos de la prueba y error;
PN-33). Se tomaron dos capturas, como administración, con el menú por etapas y la
fila de pestañas, de la copia grande de datos ficticios:
- `27-configuracion.png`, ahora la pestaña «Usuarios» (reemplaza a la de antes);
- `30-mi-cuenta.png`, la pestaña «Mi cuenta» (nueva).

Antes de tomarlas se comprobó en la base de prueba que todos los correos fueran
`@ejemplo.test` y los nombres, «Gestor ficticio NN», «Cuenta ficticia NN» o «Persona
ficticia NN». Ya no hizo falta el paso 3 para las cuentas: desde ese día el motor no
vuelve a crear las cuentas del equipo al arrancar sobre una base que ya tiene
usuarios.

Las figuras de «Analizar glosa» (`07`, `08` y `10`) no se volvieron a tomar: lo que
cambió ahí son textos y qué botones ve cada rol, y la guía lo dice.


## La figura 6, con «Zona delicada» (23-11-2026)

Se volvió a tomar `06-bandeja-mas.png`, para que se vea el rótulo «Zona delicada» de
«Más acciones» (#1247).
- **De dónde:** del motor de prueba de la bandeja
  (`tests/test_frontend/navegador/motor_de_la_bandeja.py`), con sus cuentas y sus glosas
  inventadas: «COORDINADOR DE PRUEBA», «PACIENTE DE PRUEBA», facturas
  `HUS00009100nn`.
- **Cómo:** como coordinación, con `?festivo=off`, en una ventana de 1366 × 820 con
  escala 1,25. Se redujo a 1366 px de ancho y 128 colores, como las demás.
- **Revisada antes de subirla:** no trae nombres ni cuentas reales.

Esa glosa de prueba no tiene escrito, y por eso el menú no trae «Copiar el escrito»: la
tabla de la guía dice que sale «si hay escrito». El menú de la izquierda ya es el de las
etapas.
