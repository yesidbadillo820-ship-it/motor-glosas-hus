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

#### PENDIENTE

- **Yesid:** correr el comando y pegar en el chat el resumen que sale en pantalla, para revisar
  que las cifras cuadren con el informe del 18-12.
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
