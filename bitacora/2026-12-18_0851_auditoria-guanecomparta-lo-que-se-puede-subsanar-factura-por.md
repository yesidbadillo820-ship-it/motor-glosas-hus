### Auditoría Guane–Comparta: lo que se puede subsanar, factura por factura (18-12)

Yesid preguntó si ya teníamos, por factura, lo que se encontró y lo que no frente a la resolución
de la acreencia, y de dónde sale. Se le dijo que sí:
`05_AUDITORIA_CLINICA\AUDITORIA_SERVICIOS_Y_SOPORTES_20261217_171449.xlsx`, con los puntos de la
resolución y lo que trae cada PDF por origen. Luego pidió: «quiero qur me saques un excel completo
donde con numero se diga que se puede subsanar y que no y de donde podemos sacar esa informacion
para subsanar con el nombre de su archivo». Quedó como GC-14.

**Lo que se le dio:** un comando de PowerShell, en sesión normal y sin administrador. Guarda en
`D:\AUDITORIA_GUANE_COMPARTA_2026\13_HERRAMIENTAS_Y_SCRIPTS\subsanar_factura_por_factura_20261218.py`
un programa y lo corre.
- El programa usa el cruce de las matrices del motor y escribe
  `SUBSANAR_FACTURA_POR_FACTURA_<fecha>.xlsx` en `10_INFORMES_POR_FACTURA`, con una copia en E:.
- El detalle está en la guía, en «Lo que se puede subsanar, factura por factura».
- Se probó con el caso inventado de las pruebas de las matrices:
  - salió con sus 3 hojas y sus fórmulas;
  - armó la frase con el nombre de cada archivo;
  - no sacó ningún nombre de paciente;
  - también corrió guardado con BOM, como lo deja PowerShell.
- En la prueba se arregló que el programa no corría en Python 3.11: tenía tildes dentro de las
  llaves de un texto con variables.

**Todas las reclamadas.** Yesid pidió enseguida: «y tambien quiero todas las facturas no solo las
que hablan de la glosa 18.1» (la 8.1). Se le dio otro comando, con el programa
`subsanar_todas_las_facturas_20261218.py`, que trae las 4.395.
- En las que no tienen la 8.1 la resolución no habla de soportes. Salen como «YA RECONOCIDA EN
  EL RECURSO», «DEPENDE DE LOS PAGOS» o «POR REVISAR SU GLOSA».
- Cada una va con lo que dicen las dos sábanas, su PDF, su radicación y sus archivos.
- Se probó con el caso inventado, que trae dos con la 8.1 y dos sin ella. No sacó ningún nombre
  de paciente.

#### PENDIENTE

- **Yesid:** correr el comando de las 4.395 (el de solo las glosadas ya no hace falta) y pegar en
  el chat el resumen que sale en pantalla. Con eso se revisa que las cifras cuadren con el informe
  del 18-12: 4.395 reclamadas por $585.828.601, 1.741 con la 8.1 ($325.304.839 en juego), 61
  aceptadas por $7.701.420 y $230.373.782 no aceptados en las que no tienen la 8.1.
- **Antes, de lo de ayer:** correr el comando que quita la copia de D: (en la guía) y pegar la
  última línea.

#### LO QUE SIGUE

- Con el resumen de verdad, revisar una muestra de cada respuesta a mano y, si hace falta,
  ajustar las razones.
- Pasar este programa y el del Excel por origen a `matrices_de_la_auditoria.py`, con su prueba
  (lo propone Claude).

#### CHANGELOG

- `docs/DECISIONES_DEL_AUDITOR.md`: GC-14.
- `docs/AUDITORIA_GUANE_COMPARTA.md`: la sección «Lo que se puede subsanar, factura por factura».
