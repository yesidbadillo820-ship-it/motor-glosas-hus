# Librerías que el motor sirve él mismo

Hasta el 06-10-2026, la pantalla las bajaba de internet (`cdn.jsdelivr.net`)
cada vez que se abría. Si la red del hospital no alcanzaba ese sitio, el
tablero no cargaba y salía «No se pudo cargar: el tablero». Ahora las sirve el
propio motor, desde esta carpeta, y no hace falta salir a internet.

Plan de estética, etapa 8, aprobado por Yesid el 06-10-2026.

| Archivo | Qué es | Versión | Licencia | Dónde se usa |
|---|---|---|---|---|
| `chart.umd-4.4.0.js` | Chart.js, los gráficos del tablero | 4.4.0 | MIT | `static/index.html`, en el `<head>` |
| `xlsx.full.min-0.18.5.js` | SheetJS, para leer y armar Excel en la pantalla | 0.18.5 | Apache-2.0 | `static/index.html`, se carga solo cuando hace falta |

## De dónde salieron, para comprobarlo

Del registro oficial de npm, con `npm pack chart.js@4.4.0 xlsx@0.18.5`. Son
`package/dist/chart.umd.js` y `package/dist/xlsx.full.min.js`, sin tocar.

La huella del paquete coincide con la que publica el registro
(`npm view <paquete> dist.integrity`):

- `chart.js@4.4.0`:
  `sha512-vQEj6d+z0dcsKLlQvbKIMYFHd3t8W/7L2vfJIbYcfyPcRx92CsHqECpueN8qVGNlKyDcr5wBrYAYKnfu/9Q1hQ==`
- `xlsx@0.18.5`:
  `sha512-dmg3LCjBPHZnQp5/F/+nnTa+miPJxUXB6vtk42YjBBKayDNagxGEeIdWApkYPOf3Z3pm3k62Knjzp7lMeTEtFQ==`

La huella de cada archivo de esta carpeta (`sha256sum`):

- `chart.umd-4.4.0.js`:
  `321e3a3fa98da4aaa957d10be57cbb514de0989eed8f9d726b5d05902cd01904`
- `xlsx.full.min-0.18.5.js`:
  `c9506197caf809a075b6dee1da0d36fb19da7158ffe8a88e7b0c96c5d8623c99`

## Para cambiar de versión

1. Bajar el paquete nuevo con `npm pack` y comprobar su huella.
2. Copiar el archivo con la versión en el nombre (así el navegador no se queda
   con el viejo).
3. Cambiar la dirección en `static/index.html` y actualizar esta tabla.

La prueba `tests/test_frontend/test_el_motor_no_depende_de_internet.py`
comprueba que la pantalla no vuelva a cargar librerías de internet.
