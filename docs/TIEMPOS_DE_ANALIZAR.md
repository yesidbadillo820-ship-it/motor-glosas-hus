# En qué se va el tiempo de «Analizar» y de «⚡ Analizar todos»

**Para qué sirve.** El 01-12-2026 «⚡ Analizar todos» iba a 1,6 minutos por análisis en la
factura de POSITIVA (163 análisis para 330 renglones) y no alcanzó a terminar antes de las
5. Para arreglarlo bien hay que saber en qué se va ese tiempo. Desde el 03-12-2026 el
motor lo anota, y un comando lo lee.

## Lo que el motor anota

Cada análisis deja un renglón en el registro del motor (`data\servidor.log`):

```
[TIEMPOS] total=96.2s revisar=0.1s indice=0.0s soportes=41.3s folios=20.1s tarifa=0.2s ia=33.9s guardar=0.8s
```

Son solo segundos. No lleva la factura, el paciente ni el texto de la glosa.

| Parte | Qué es |
|---|---|
| `revisar` | Las comprobaciones de antes de leer nada |
| `subidos` | Leer los PDF que subió el gestor |
| `indice` | Esperar el índice de los soportes del servidor |
| `soportes` | Leer los soportes de la factura en el servidor |
| `folios` | El mapa de folios (el «auditor forense»: otra llamada a la IA) |
| `tarifa` | Buscar el contrato, los ejemplos y la tarifa |
| `ia` | Escribir el escrito: las llamadas a la IA y los frenos del motor |
| `guardar` | Guardar la glosa y armar la respuesta |

## Cómo se lee

En el PC del motor, PowerShell normal, **sin administrador**:

```
cd C:\motor-glosas\repo
.\tools\MEDIR_TIEMPOS_DE_ANALIZAR.cmd
```

- Sin nada más, mira los últimos 7 días. Con `--dias 2`, los últimos 2.
- Con `--salida "D:\USUARIO CARTERA\Documents\tiempos.txt"` deja el informe en ese
  archivo, fuera del repositorio.
- **Solo lee el registro.** No abre la base, no llama a la IA y no cambia nada.
- No saca facturas, pacientes ni correos: segundos, cuentas y el número de la glosa
  (GL-…) de las más lentas.

El informe trae dos bloques:

- **A) Con el renglón de tiempos:** los análisis hechos desde este cambio, con cada parte
  exacta.
- **B) De antes:** los reconstruye con los renglones que el motor ya escribía. Les falta
  lo que tarda guardar, que no dejaba renglón.

Y al final, el antes y el después. Ojo: no son las mismas glosas, así que sirve de guía y
no de prueba. El arranque del motor borra el registro cuando pasa de 5 MB: si el bloque B
sale vacío, es por eso.

## Lo que ya se arregló (03-12-2026)

Cada glosa de una factura lee los mismos soportes del servidor, hasta cinco. El motor
sacaba el texto de **todas** las hojas de cada uno y se quedaba con unas 7.000 letras: las
dos primeras hojas, el comienzo de las del medio y las dos últimas.

- **Ahora lee solo las hojas que usa.** Con un PDF armado de 300 hojas, pasó de 24
  segundos a 0,4. El texto que sale es el mismo, letra por letra.
- **Lo que ya leyó de un archivo no lo vuelve a leer** mientras el motor esté prendido. La
  segunda glosa de la factura ya no paga esa lectura. Si el archivo cambia en el servidor,
  se lee el nuevo.
- **El OCR que ya respondió tampoco se repite.** Lo que salió vacío y el OCR que no
  respondió sí se vuelven a intentar.

Cuánto baja de verdad en el PC depende de los soportes de cada factura: lo dice la parte
`soportes` del informe.

## Lo que falta decidir, con el informe en la mano

- **Varios análisis a la vez.** No se hizo todavía. Si Groq contesta «límite de uso», el
  motor pasa al modelo siguiente de su lista y el escrito lo hace ese otro modelo: con
  varios a la vez eso pasaría más. El informe dice cuánto pesa la IA y qué modelos están
  contestando.
- **El mapa de folios** se pide una vez por cada glosa distinta de la factura (las de
  tarifas y de cobertura no lo piden). Si la parte `folios` pesa mucho, se puede pedir una
  sola vez por factura; eso cambia lo que recibe la IA y hay que probarlo con casos
  reales.
- **Escribir sin IA las glosas de tarifa que traen sus cifras.** El texto que va para la
  entidad lo decide Yesid.
