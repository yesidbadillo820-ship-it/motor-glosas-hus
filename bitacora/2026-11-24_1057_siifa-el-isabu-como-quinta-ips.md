### SIIFA — el ISABU entra como quinta IPS de los bots (24-11)

**Lo que pidió el auditor:** «tenemos un nuevo cliente y necesito mirar que
tiene pendiente es del isabu».

**Lo que se hizo.** Los bots de SIIFA solo conocían 4 IPS (HUS, Socorro, Girón
y Guane). Con cualquier otra contestan «No conozco la IPS», y la guarda de
identidad compara el NIT del usuario de SIIFA con el del perfil antes de bajar
o escribir nada. Por eso se agregó el ISABU como perfil nuevo:
- **Datos:** clave `ISABU` y NIT **800084206**. Lo dicen igual dos fuentes: el
  REPS (datos.gov.co, corte 12-03-2026) y la ficha de la Suite Cartera
  (`tools/suite_cartera_hus/config/entidades.json`).
- **Razón social:** la del REPS, «EMPRESA SOCIAL DEL ESTADO INSTITUTO DE SALUD
  DE BUCARAMANGA». Falta confirmarla con la columna `razon_social_emisor` de su
  primer informe de SIIFA, que es la que ve la EPS.
- **Carpeta:** `D:\USUARIO CARTERA\Documents\SIIFA\ISABU`.
- **El bot de doble clic** `CARGAR_SIIFA.cmd` trae la opción [5] ISABU.
- **Prueba nueva:** toda IPS que esté en `siifa_perfiles.py` tiene que salir en
  el menú del bot. Se comprobó que falla con el menú de antes, el que no tenía
  el ISABU.
- **Guías:** la tabla de IPS de `docs/CONTEXTO_SIIFA.md` y la de
  `tools/README_siifa.md` ya traen el ISABU.

Se le dieron al auditor los comandos de lo que sigue. Las claves de SIIFA del
ISABU las pone él en su PC (`setx SIIFA_USER_ISABU` y
`setx SIIFA_PASSWORD_ISABU`); nunca pasan por el chat ni por el repositorio.

#### PENDIENTE
- Fusionar el PR y correr el autodespliegue con `YA`.
- Que el auditor defina las dos variables con las claves del ISABU.
- Correr primero el diagnóstico y después el informe de lo pendiente
  (`PENDIENTES_24NOV.xlsx`) y el de ratificadas desde el 01-01-2026.
- Confirmar la razón social con el primer informe y ajustarla si es distinta.
- El correo y la dirección del ISABU, para la frase de contacto de sus
  respuestas. Hoy el campo `contacto` va vacío, como en las otras clínicas.

#### LO QUE SIGUE
- Con el primer informe, sacar lo pendiente del ISABU por EPS y por
  vencimiento, en el mismo formato de las otras IPS: un Excel con el motivo de
  la EPS y las columnas para responder.

#### CHANGELOG
- `tools/siifa_perfiles.py`: perfil `ISABU` (NIT 800084206). En la
  documentación, «CUATRO prestadores» pasa a «CINCO».
- `tools/CARGAR_SIIFA.cmd`: opción [5] ISABU, con los finales de línea CRLF de
  siempre.
- `tests/test_tools/test_siifa_perfiles.py`: el ISABU en el conjunto de IPS y
  con su NIT. Entra también en las dos pruebas que impiden que la respuesta o
  la subsanación de otra IPS diga que la firma el HUS.
- `tests/test_tools/test_cargar_siifa_cmd.py`: nueva
  `test_el_menu_ofrece_todas_las_ips_configuradas`.
- `docs/CONTEXTO_SIIFA.md` y `tools/README_siifa.md`: la tabla con el ISABU.
