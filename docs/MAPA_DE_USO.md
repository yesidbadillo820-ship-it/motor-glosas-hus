# El mapa de uso de las rutas del motor (F8 del plan único)

**Qué es.** Un informe de solo lectura que dice qué rutas del motor se usan y cuáles no.
Cuenta cuántas veces se llamó cada una en los últimos 30 días y en qué día se usó por
última vez. También muestra las que nadie llamó y las que tienen uso guardado pero el
motor ya no tiene. Lo saca `tools/mapa_de_uso.py`, y en el PC se corre con
`tools\MAPA_DE_USO.cmd`.

El plan dice: «las rutas ordenadas por uso real: cuántas veces se llamó en 30 días y cuáles
nunca. Nada se borra en este frente: se marca «se queda» o «se apaga».»

## Quién cuenta, y desde cuándo

Hasta el 02-12-2026, el motor no guardaba ese uso en ningún lado. El cronómetro de
«Diagnóstico → ¿Qué está lento?» vive en memoria y se borra al reiniciar. «¿Qué pantallas
se usan?» cuenta pantallas, no rutas.

Desde el cambio de F8, el motor cuenta solo:

- **Qué guarda:** el día, el método (GET, POST…), la plantilla de la ruta
  (`/notas-privadas/{glosa_id}`) y cuántas veces se llamó. Se guarda en la tabla
  `uso_rutas`.
- **Qué no guarda:** la dirección con el número, los datos de la glosa y quién la llamó.
  Tampoco cuenta lo que no es del API, como los archivos de la página o una dirección que
  no existe.
- **Cómo:** cada petición se suma en memoria, sin tocar la base. Un hilo aparte escribe
  la suma cada 5 minutos, y al cerrar el motor escribe lo que falte. Si la base falla, la
  cuenta vuelve a la memoria para la próxima vez, y el registro lo dice. El código está en
  `app/services/uso_rutas.py`.
- **Si el motor se cae sin cerrar** (se mata el proceso), se pierde a lo sumo lo de los
  últimos 5 minutos. Para saber qué se usa en 30 días, eso no cambia nada.

El conteo empieza el día en que el motor arranca con este cambio. Antes de completar 30
días, el informe avisa cuántos días lleva contando. En ese caso, «nunca» quiere decir «no
en los días que lleva contando».

## Cómo se corre

En el PC del motor, en PowerShell normal, sin administrador:

```
cd C:\motor-glosas\repo
.\tools\MAPA_DE_USO.cmd
```

Así sale el mapa de los últimos 30 días, y no se guarda nada. Para dejar el CSV fuera del
repositorio (separado por «;», listo para abrir en Excel):

```
.\tools\MAPA_DE_USO.cmd --guardar --salida "D:\USUARIO CARTERA\Documents\MAPA_DE_USO"
```

`--dias 60` cambia la ventana y `--corte AAAA-MM-DD` cambia el último día.

## Qué dice

- **En pantalla:**
  - las cuentas: rutas del motor, cuántas se usan, cuántas nunca y cuántas ya no están;
  - las 20 rutas más usadas;
  - los archivos del motor con más rutas sin uso;
  - las rutas que ya no están;
  - las rutas registradas dos veces.
- **En el CSV:** cada ruta, con su método, el archivo que la atiende, las veces, el último
  día de uso, el estado y una nota. La última columna, «decision», va vacía. Ahí se marca
  «se queda» o «se apaga».
- **Los tres estados:**
  - **se usa;**
  - **nunca en la ventana:** el motor la tiene, y nadie la llamó en esos días;
  - **ya no está en el motor:** tiene uso guardado, pero el motor ya no la tiene.
- **Registrada dos veces:** solo atiende la primera; la otra nunca contesta.

## Lo que no hace

- No apaga ni borra ninguna ruta. Apagar una es otro cambio, con su prueba, y solo después
  de que se marque «se apaga».
- No escribe en la base: la abre en modo de solo lectura.
- No lleva números de glosa, nombres ni datos de nadie.

## Las pruebas que lo cuidan

`tests/test_services/test_uso_rutas.py` falla si:
- se cuenta la dirección con el número en vez de la plantilla, o se cuenta una dirección
  que no es del API;
- alguna capa del motor deja de mostrarle la ruta al cronómetro (la prueba pasa por el
  motor completo);
- llamar otra vez crea otro renglón en vez de sumar;
- una falla de la base borra cuentas, o no se dice;
- el hilo no escribe, o el cierre no guarda lo que falta;
- el arranque del motor deja de encenderlo, o el cierre de apagarlo.

`tests/test_tools/test_mapa_de_uso.py` falla si:
- la ventana cuenta un día de más o de menos;
- un estado sale mal, o no se dice una ruta registrada dos veces;
- falta el aviso de los días que lleva contando;
- el CSV no trae todas las rutas, la columna «decision» vacía o el total exacto;
- la base cambia, o no se dice en claro que falta la tabla.
