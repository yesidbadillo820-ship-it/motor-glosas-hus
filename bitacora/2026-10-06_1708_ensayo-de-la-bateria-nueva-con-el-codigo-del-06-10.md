### La batería nueva de la IA, ensayada con el código del 06-10 por la tarde (06-10)

Yesid pidió hacer las pruebas nuevas de la IA, es decir, la batería nueva
(`tools\PROBAR_IA_NUEVA.cmd`, casos N01 a N26). Antes de que él gaste la
corrida de verdad, se volvió a correr el ensayo sin IA con el código que
quedó después de los PR #902 y #903, porque la mañana se había ensayado con
el código anterior.

**Resultado del ensayo (en el contenedor, con una base vacía del motor):**
- Los 78 análisis corrieron completos, sin ningún error.
- Ningún freno nuevo del día se disparó por error: cero «la fila pegada es de
  otra factura» y cero «el concepto no trae la glosa».
- El N17 (valor con comas y punto decimal), que en el ensayo de la mañana
  fallaba en las 3 vueltas, ya no falla.
- Las dos «fallas» del resumen («No habla de lo que objeta la entidad» y «A una
  ARL no le contesta con el régimen de riesgos laborales») son propias del
  ensayo: el escrito es un texto fijo de prueba que no habla del caso. No
  cuentan.

#### PENDIENTE

- **La corrida de verdad en el PC**, con IA. Pasos:
  1. comprobar que el PC tiene el código del #903;
  2. correr `.\tools\PROBAR_IA_NUEVA.cmd --nueva` con la sesión normal. Tarda
     de 25 a 75 minutos, usa Groq (gratis, con límite por minuto) y conviene
     a una hora tranquila;
  3. mandar el Excel, que solo tiene casos inventados.
- **La batería no trae casos de los arreglos del día**: filas de Excel,
  COOSALUD con varios códigos, la parcial con su defensa y el concepto sin
  glosa. Esos se prueban con las corridas reales (GL-4961 a GL-4966 y el
  AU0601 de la HUS0000538275), o con casos inventados nuevos si Yesid quiere
  que se agreguen.

#### LO QUE SIGUE

- El Excel de la corrida de verdad y, con él, los arreglos que salgan.
