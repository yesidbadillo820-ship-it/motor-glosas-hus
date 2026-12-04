# Datos cifrados (F7 del plan único): preparado, sin ejecutar

> **Estado al 02-12-2026: preparado y documentado. NO se ejecuta.** Lo decidió Yesid el
> 01-12-2026 (PU-09): «Cifrado (F7): no se enciende ahora. CAMPOS_CIFRADOS se queda como
> está hasta que haya acompañamiento de Sistemas y respaldo verificado, porque toca datos
> de pacientes en la base viva. F7 en este plan cierra como frente preparado y
> documentado, no ejecutado; el día que Sistemas acompañe, se abre su rama y se hace con
> Yesid mirando.»

El plan dice: «Un campo a la vez, con respaldo probado antes de empezar, migración con
--piloto y --deshacer documentado. Si no hay respaldo probado, no empiezas.»

Esta guía es para ese día. Dice qué hay hoy, qué se cifra y en qué orden, qué deja de
funcionar, cómo se prueba el respaldo, cómo va la migración y quién hace qué.

## 1. Lo que hay hoy (revisado en el código el 02-12-2026)

- **Ningún dato está cifrado.** `CAMPOS_CIFRADOS = ()` en `app/services/cifrado.py`.
- **El nombre del paciente se guarda tal cual** en `historial.paciente`.
- **Hay dos frases del plan que ya no son exactas.** Se corrigen aquí, y el frente sigue
  igual:
  - «el sistema dice «cifrado: true»»: desde la épica E00 (28-07-2026),
    `/sistema/observabilidad` dice lo contrario. Dice que los datos del paciente no están
    cifrados, aunque la clave esté puesta.
  - «el módulo no tiene un solo importador»: hoy lo usan el reporte del sistema y la
    bóveda de claves de los portales (`app/services/credenciales_vault.py`). Ningún dato
    de pacientes pasa por él.
- **El respaldo ya se saca, pero nadie lo prueba.** El motor saca una copia cada
  madrugada (`app/services/backup_sqlite.py`) y otra tarea la pasa a otra carpeta
  (`tools/copiar_backup_motor_glosas.cmd`, deja 60 copias). Desde hoy existe
  `tools\PROBAR_RESPALDO.cmd` para probarla (sección 4).

## 2. Qué se cifra, y en qué orden (lo propone Claude)

Se cifra un campo a la vez, en este orden:

| Orden | Campo | Qué guarda |
|---|---|---|
| 1 | `historial.paciente` | El nombre del paciente. |
| Después, aparte | `historial.texto_glosa_original`, `historial.dictamen`, `conceptos_glosa.dictamen_html`, `dictamen_versiones.dictamen_html`, `comentarios_glosa.texto` | Textos libres que pueden traer el nombre adentro. |

- **Los textos libres no van en la primera ronda.** Hay búsquedas por texto
  (`app/repositories/glosa_repository.py:348-349`,
  `app/api/routers/busqueda_semantica.py:59`), y el motor los lee en cada análisis: cada
  lectura tendría que descifrar. Se deciden aparte.
- **Cédula del paciente:** buscando por el nombre de las columnas, no apareció ninguna.
  `tercero_nit` es el NIT del pagador, no del paciente. Ese día, Sistemas lo confirma con
  la base real.

## 3. Lo que deja de funcionar al cifrar el nombre (P-297)

El cifrado del motor (Fernet) da un resultado distinto cada vez, aunque el nombre sea el
mismo. Por eso, la base ya no puede buscar ni comparar por el nombre. Hoy hay 8 consultas
que lo hacen:

| Dónde | Qué hace |
|---|---|
| `app/services/bandeja_glosas.py:629` | Buscar por un pedazo del nombre en la Bandeja. |
| `app/repositories/glosa_repository.py:341` | Buscar por un pedazo del nombre. |
| `app/api/routers/busqueda_semantica.py:52` | Buscar por un pedazo del nombre. |
| `app/api/routers/glosas.py:1335` | Filtrar por paciente. |
| `app/api/routers/glosas.py:2305` | Filtrar por paciente. |
| `app/api/routers/glosas.py:9249` | Las otras glosas del mismo paciente. |
| `app/api/routers/glosas.py:9670` | Las otras glosas del mismo paciente. |
| `app/api/routers/glosas.py:11027` | Las otras glosas del mismo paciente. |

Además, todo lo que muestra el nombre tiene que descifrarlo antes: la Bandeja
(`bandeja_glosas.py:68`), las estadísticas (`glosas_stats.py:4606`, `7601` y `10014`),
los Excel y los PDF.

**Decidido (P-297, resuelta por Claude el 03-12-2026 con PU-35).** Junto al nombre cifrado
se guarda una «huella»: un código que sale igual para el mismo nombre y no deja leerlo.
- **Cómo se calcula:** HMAC-SHA256 del nombre normalizado (en mayúsculas, sin tildes y con
  un solo espacio), con una clave aparte de la del cifrado (`GLOSAS_HUELLA_KEY`). Esa
  clave también la guarda Sistemas.
- **Lo que sigue funcionando:** «las otras glosas del mismo paciente» y la búsqueda por
  el nombre completo.
- **Lo que se pierde:** la búsqueda por un pedazo del nombre. Para eso quedan la factura
  y la entidad.

Hoy no se toca nada: se hace el día de la migración (PU-09).

## 4. El respaldo probado (antes de empezar)

Sin este paso, no se empieza. Lo hace Sistemas, con Yesid mirando:

1. **Detener el motor**, para que nadie escriba mientras se saca la copia. Cómo se detiene
   en el PC lo dice Sistemas: esta guía no lo inventa.
2. **Sacar la copia** con la copia de SQLite. Es la misma que saca el motor cada
   madrugada (`crear_backup()` en `app/services/backup_sqlite.py`). Una copia de archivo
   hecha con el motor corriendo puede salir a medias.
3. **Probarla**, en PowerShell normal, sin administrador:

   ```
   cd C:\motor-glosas\repo
   .\tools\PROBAR_RESPALDO.cmd --copia "D:\...\motorglosas-AAAAMMDD-HHMMSS.db"
   ```

   El programa no escribe nada. Abre la copia y le pide a SQLite su revisión completa.
   Después cuenta los renglones de cada tabla en la copia y en la base, y los compara.
   Con el motor detenido tiene que decir **PROBADO** (sale con 0). Si dice otra cosa, no
   se empieza.
4. **Guardar la copia probada fuera del PC**, donde diga Sistemas. Esa copia tiene los
   nombres sin cifrar, así que se guarda con el mismo cuidado que la base.

## 5. La migración, ese día (el diseño; el código se escribe en su rama)

Un programa, `tools/cifrar_campo.py`, que todavía no existe. Se escribe ese día, en su
rama, con sus pruebas:

- **`--campo historial.paciente`**: un campo a la vez, nunca varios.
- **`--piloto N`**: cifra N renglones en una COPIA de la base, no en la viva. Después
  comprueba que cada uno se descifra igual al original, y lo dice renglón por renglón,
  sin mostrar nombres.
- **La corrida de verdad:** va por tandas, y cada tanda se guarda. Dice cuánto lleva
  mientras corre. Si se corta, sigue donde iba. Salta lo que ya está cifrado.
- **`--deshacer`**: descifra el campo y lo deja como estaba, por tandas. Necesita la
  misma clave. Se prueba en la copia antes de la corrida de verdad.
- **Después de la corrida:** se agrega el campo a `CAMPOS_CIFRADOS`, el modelo cifra al
  guardar y descifra al leer, y las 8 consultas de la sección 3 pasan a buscar por la
  huella (P-297). Todo con pruebas, y la batería VERDE.

## 6. Quién hace qué

- **Sistemas:**
  - crea la clave (`GLOSAS_ENCRYPTION_KEY`) y la guarda: una copia sellada fuera del PC;
  - detiene el motor, saca la copia y la prueba;
  - acompaña la corrida.
  Si la clave se pierde, los nombres cifrados no se recuperan nunca.
- **Yesid:** mira la corrida y da la orden de empezar.
- **Claude u OpenCode:** escriben `cifrar_campo.py` en su rama, con pruebas, y corren
  primero el piloto en la copia.

## 7. Lo que NO se hace hoy

- No se toca `CAMPOS_CIFRADOS` ni la base.
- No se crea ninguna clave.
- No se escribe el programa de la migración.
