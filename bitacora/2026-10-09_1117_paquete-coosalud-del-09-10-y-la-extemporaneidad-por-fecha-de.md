### COOSALUD: paquete del 09-10 (399 facturas) y la extemporaneidad que se contaba mal (09-10)

**El pedido.** Yesid trajo `COOSALUD_2.zip`, con 4 zips del portal VCO
adentro, y pidió «hacerle todo como siempre».

**Qué trae el paquete:**
- 399 facturas, 48.801 glosas y $4.109.912.113 glosados.
- Glosas con fecha del 12-09 al 07-10-2026.
- Facturas radicadas del 01-09 al 30-09-2026. De ellas, 119 son de 2025 y se
  re-radicaron; las otras 280 son de 2026.
- Por tipo de glosa: 42.606 de tarifas, 2.243 de facturación, 1.975 de
  autorización, 986 de cobertura, 603 de soportes y 388 de calidad.

**Lo que no cuadraba, y se arregló.** La primera corrida del consolidado marcó
**37.054 glosas como extemporáneas (RE9502)**. Salía así porque el bot no
contaba los días hábiles hasta la fecha de cada glosa: los contaba hasta el
`--fecha`, el día en que se trabaja el paquete (09-10).
- Contando hasta la fecha que trae cada glosa del portal (`fecha_glosa`), no
  es extemporánea **ninguna**. Todas llegaron entre 2 y 18 días hábiles
  después de la radicación.
- En los paquetes anteriores no se notaba, porque se trabajaban a los pocos
  días de llegar.
- Contestar con RE9502 una glosa que llegó a tiempo deja sin defensa de fondo
  la glosa entera.
- Ahora el consolidado usa la fecha de cada glosa para la extemporaneidad y
  para el vencimiento del hospital. El `--fecha` solo se usa con la glosa que
  no trae fecha, y el consolidado avisa cuántas fueron. La fecha de las
  OBJECIONES de DGH (CDFECDOC y CROFECOBJ) no cambia.

**Los plazos (lo urgente).** El hospital tiene 15 días hábiles desde cada
glosa para responder. Por factura, según la glosa que vence primero:

| Grupo | Facturas | Glosas | Valor | Vence |
|---|---|---|---|---|
| Ya vencidas | 228 | 37.046 | $2.914.303.724 | 02-10 (glosas del 12 y 13-09) |
| Vencen hoy | 36 | 4.843 | $507.381.280 | 09-10 |
| Vencen el martes | 120 | 6.742 | $664.392.807 | 13-10 (el 12-10 es festivo) |
| Vencen después | 15 | 170 | $23.834.303 | del 14-10 en adelante |

Qué efecto tiene contestar tarde las vencidas lo decide el auditor. El portal
recibió respuestas tardías el 07-10 (HUS0000545287).

**Lo que se le entregó al auditor** (no va al repositorio: trae datos de
pacientes):
- **La planilla de VCO**, `RESPUESTAS GLOSAS COOSALUD 09-10-2026.xlsx`: los
  dos lotes en una sola hoja BASE. Cada glosa va con RE9901 y el texto del
  área según su tipo, y las 388 de calidad van en blanco para las médicas.
  - Se comprobó glosa por glosa contra los archivos del portal: las 48.801,
    ninguna repetida ni de más.
  - El lector del bot de VCO la lee completa: 399 facturas y 48.413 glosas
    para contestar, en 643 grupos (54 de soportes).
- **Las listas para correr 4 ventanas a la vez**, como el 22-07 y el 25-08:
  - el piloto, HUS349873 (2 glosas, vence hoy);
  - las que vencen hoy;
  - las que vencen el martes;
  - las vencidas, partidas en dos mitades parejas;
  - las que vencen después;
  - las 54 facturas con glosa de soportes, para revisar sus PDF en el índice.
- **`CALIDAD PARA AUDITORIA MEDICA COOSALUD 09-10-2026.xlsx`**: 388 glosas de
  83 facturas, $138.844.231. La primera vence el 14-10.
- **`FACTURAS_399_PARA_BASE_DGH.txt`** y el comando para recortar la base de
  DGH.
- **Un LEEME** con los plazos, los comandos de cada ventana y qué esperar.

#### PENDIENTE

- **Correr VCO**: primero el paso 0 (revisar los PDF de soportes) y el
  piloto, y después las 4 ventanas. Las que vencen hoy van primero.
- **DGH**: falta la base de SERVICIOS FACTURADOS de estas 399 facturas,
  facturadas del 03-02-2025 al 31-08-2026. Sin esa base no se arman las
  OBJECIONES, porque el código de servicio no se inventa. Ya hay un
  OBJECIONES de prueba sin la base, pero ese no se sube.
- **Calidad**: el área reparte las 388 glosas entre las médicas.
- **El texto de cobertura** (986 glosas de este paquete) dice «SMLV - 20 %»,
  y el de tarifas dice «menos el 15 %». Desde el 14-09 sigue sin confirmar
  con el área cuál vale. Las 986 salen con el texto de cobertura tal como
  está.

#### LO QUE SIGUE

Con los reportes `vco_0910_*.csv`, revisar los estados. Con la base de DGH,
armar los OBJECIONES de los 2 lotes y verificarlos contra las 7 reglas fijas.

#### CHANGELOG

- `tools/consolidar_coosalud.py`, en `generar_respuestas_glosas`:
  - la extemporaneidad (20 días hábiles de la EPS) y la FECHA DE VENCIMIENTO
    (15 días hábiles del hospital) se cuentan desde la `fecha_glosa` de cada
    renglón;
  - la columna FECHA GLOSA muestra esa fecha;
  - el `--fecha` queda solo para la glosa sin fecha, el resumen trae
    `sin_fecha_glosa` y el log avisa cuántas fueron.
- `tests/test_tools/test_coosalud_extemporanea_por_fecha_de_glosa.py`: 9
  casos. Cubren:
  - el caso real de la glosa a tiempo trabajada semanas después;
  - la extemporánea de verdad;
  - glosas de dos fechas en la misma factura;
  - el archivo sin la columna;
  - la fecha vacía o ilegible;
  - la factura sin radicación;
  - la calidad a tiempo, que sigue en blanco.

  Con el código anterior fallan 8.
