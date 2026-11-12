### La batería ya no gasta en IA de pago, y lo que mostró la consola de Anthropic (12-11)

**De dónde sale.** Yesid vio en la página que el motor había usado a Sonnet y preguntó:
«aca me salio que la IA uso a sonnet eso es reciente o antiguo?». Después mandó la pantalla
de la consola de Anthropic.

**Lo que dice la consola (visto en su pantalla):**
- USD 38,38 en los últimos 30 días, todo en Claude Sonnet 5.
- USD 27,40 el 11 de noviembre. Unos 8 el 10, y entre 1 y 2 el 9 y el 12. Antes, casi nada.
  Salvo el del 11, los valores se leyeron de la altura de las barras. La consola cuenta los
  días en hora UTC.
- Saldo ese día: USD 173,47.

**Es reciente, y buena parte es de las baterías que Claude le dio a correr.**
- La página de verdad explica USD 12,99: son las 127 llamadas que guarda la base del motor.
  Otro chat ya lo había anotado como pregunta (punto 7 de P-199).
- Lo demás, unos USD 25, no está en la base del motor. Lo más probable es que sean las
  baterías, que trabajan sobre una copia de la base. **No se pudo comprobar del todo.**
- En los Excel de las tandas 1 a 4, Sonnet escribió 17 análisis, y en otros 10 de la tanda 1
  se le llamó y contestó vacío.

**Por qué gastaban.** Aunque el principal sea Groq, el motor manda a Claude Sonnet los casos
«complejos»: tres o más códigos de glosa, valor objetado desde $ 10 millones, texto muy
largo o una palabra crítica (trasplante, tutela, recobro…). Es una regla del motor de junio.
La batería corría con las mismas claves de la página. Con esa regla van a Claude 4 casos de
la tanda 2 y 6 de la tanda 3, y es justo lo que salió en el PC.

**La falta fue de Claude.** Con cada comando dio el tiempo y nunca el costo. G-24 lo pedía, y
Yesid había dicho el 30-09 que no le metía un peso más a Anthropic hasta que el motor
funcionara al 100 %. Se le dijo así.

#### Lo que se cambió

**La batería no usa IA de pago si no se le ordena.**
- Antes de cargar el motor deja vacías, en su proceso, las claves de Anthropic y de Gemini.
  El archivo de claves del PC y el motor de la página no se tocan.
- Si aun así el motor queda con un proveedor de pago a la mano, no corre nada.
- A los casos que el motor mandaría a Claude los escribe Groq. La batería dice cuáles son
  antes de correr y en el Excel, en el renglón «IA de pago».
- Con `--con-ia-de-pago` vuelve a correr como la página. Antes de empezar dice cuántos casos
  van a Claude y la cuenta gruesa: de USD 0,30 a USD 1 por caso y por vuelta. Ese resultado
  va aparte, en una carpeta que termina en `_pago`.

Cuántos casos manda el motor a Claude, contados con su propia regla:

| Batería | Casos que van a Claude |
|---|---|
| «Al límite» (L001 a L100) | 8: L068, L086 a L089 y L092 a L094 |
| Masiva, tanda 1 | 11 |
| Masiva, tanda 2 | 4 |
| Masiva, tanda 3 | 6 |
| Masiva, tanda 4 | 8 |
| Masiva, tanda 5 | 6 |

Se probó con el motor completo, sin IA: con una clave de mentira en el entorno, la batería
arranca con la IA de pago apagada y lo dice.

#### Lo demás de esa mañana

- **El ensayo de la batería «al límite» en el PC salió completo:** 300 análisis sin IA en 32
  minutos, con el código anterior al arreglo del L097.
  - Confirmó allá lo que se había visto fuera del PC: L020 a L022 quedan NO LISTO las tres
    veces; el L097 salía con el texto de la glosa informativa; el L061, el L070 y el L071 se
    leen mal; y los defectos ya conocidos (L027, L029, L066, L067 y L092 a L094).
  - Una diferencia: en el PC le llegan a la IA 87 casos, no 83. El L015, el L017 y el L019
    (el día después de vencido el contrato) y el L061 allá van a la IA; fuera del PC salían
    con texto fijo. Falta ver qué escribe la IA.
  - **Un error de Claude:** la guía decía que el ensayo tardaba «uno o dos minutos». Sin
    `--vueltas 1` corre cada caso tres veces. Ya está corregido.
- **La corrida de verdad se cortó en el primer análisis, a las 11:12.** A las 11:10 se
  había fusionado el PR #1139, de otro chat. **No se sabe qué aplicó el código**: el
  autodespliegue solo o uno pedido con `YA`. La evidencia quedó en
  `D:\USUARIO CARTERA\Documents\BATERIA IA 12-11-2026\corte_limite.txt`; Yesid no la ha
  subido.
- **Se volvió a lanzar a las 11:26**, con el código de las 11:10 (trae el #1138 y el #1139)
  y sin archivos cambiados. Esa corrida todavía usa IA de pago: arrancó antes de este cambio.
- **La página se cayó a las 10:37 con «Error 1033» de Cloudflare:** el túnel no estaba
  conectado. Fue antes de fusionar el #1138, así que ese PR no la tumbó. Se le dio a Yesid
  un comando que revisa, reinicia el túnel si hace falta y guarda los registros. No mandó
  la salida. A las 11:30 ya estaba viendo la página. **No se sabe por qué se cayó.**

#### PENDIENTE

- **Para Yesid (P-200):** si alguna batería se corre con `--con-ia-de-pago`, para ver cómo
  contesta Claude los casos complejos, que es lo que hace la página.
- **Para Yesid (punto 7 de P-199):** si la página debe seguir mandando a Claude los casos
  complejos. Hoy lo hace.
- **Leer `corte_limite.txt`** cuando lo suba: dice qué aplicó el código a las 11:12 y trae
  el registro del túnel.
- **El Excel de la corrida de las 11:26**, para calificar los escritos. Ojo al leerlo: 8
  casos los escribió Claude, porque esa corrida arrancó con IA de pago.
- Repetir la tanda 4 (M301 a M400) y correr la 5 (M401 a M500), ya sin IA de pago.
- Siguen esperando a Yesid: P-185, P-186, P-71, P-183 y P-179.

#### LO QUE SIGUE

1. Fusionar el PR de este cambio **cuando no haya una batería corriendo**.
2. Después, las baterías se corren igual que antes. Ya no gastan:
   `cd C:\motor-glosas\repo` y `.\tools\PROBAR_IA_500.cmd --casos M301-M400 --vueltas 1 --corrida masiva`
   (sesión normal, sin administrador; de 35 minutos a 1 hora y 40).
3. Con cualquier comando que gaste en IA de pago se da la cuenta en dólares, además del
   tiempo (quedó escrito en G-24).

#### CHANGELOG

- `tools/probar_ia.py`:
  - `CLAVES_DE_PAGO` y `apagar_ia_de_pago`: dejan vacías las variables de Anthropic y de
    Gemini en el proceso de la batería. Vacías y no borradas: una variable vacía del entorno
    le gana al `.env`; una borrada no;
  - `proveedores_de_pago_prendidos`: `_preparar_motor` lo comprueba con el servicio ya
    armado y, si quedó alguno, sale sin correr;
  - `casos_para_claude`: cuenta con la regla del motor
    (`routing_complejidad.detectar_complejidad_critica`), sin repetirla;
  - `aviso_de_la_ia_de_pago` y `renglon_de_la_ia_de_pago`: lo que se dice antes de correr y
    lo que queda en el Excel;
  - `--con-ia-de-pago`: la orden expresa. La carpeta de esa corrida termina en `_pago`;
  - `main` se partió en dos (`_correr_la_bateria`) para devolver el entorno como estaba al
    salir.
- `tests/test_tools/test_bateria_sin_ia_de_pago.py` (nuevo, 20 pruebas).
- `docs/BATERIA_PRUEBA_IA_LIMITE.md` y `docs/BATERIA_PRUEBA_IA_MASIVA.md`: cuánto cuesta y
  cuántos casos van a Claude. En la primera, además, el tiempo del ensayo.
- `docs/DECISIONES_DEL_AUDITOR.md`: cómo se aplicó G-24 y la pregunta P-200.
- No se tocó el motor (`app/`) ni ningún `.cmd`.
