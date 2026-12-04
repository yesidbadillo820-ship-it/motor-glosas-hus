### oro: informe de pendientes del chat al 04-12 (04-12)

**Lo que pidió Yesid.** «generame un word con esta informacion de lo que hace falta y pendiente
de los pedidos que te e echo pero a la hora aun no se realizan». Se tomó como lo que falta de
los pedidos de este chat (el del oro), del 19-11 al 03-12-2026. Ese chat también tuvo la guía de
los consejos del video 6 y el diagnóstico de la red del PC de cartera.

**Lo que se entregó.** `INFORME_PENDIENTES_CHAT_ORO_04122026.docx`, con el membrete de SINAC
(habilidad oficios-sinac). Se le mandó por el chat y no se sube al repositorio. Trae nueve puntos:

1. La respuesta corta: de lo que dependía solo de Claude no quedó nada atrasado. Lo abierto
   necesita algo de él o una decisión suya.
2. Lo que necesita algo suyo: 23 cosas, de ellas 6 opcionales o que dependen de otra.
   - A. El robot OroBot en la demo: compilarlo, los avisos al celular, los cuatro archivos de la
     demo, si compró en la Noche del 2 al 3 de diciembre, y la entidad de Tickmill y quién la regula.
   - B. TradingView: la pestaña «Entradas» por la venta de las 10:00 del 01-12, la cruz gris de
     las 11:56, la etiqueta de los niveles, la ayuda de «Próxima hora», una captura nueva, la
     Ruptura en 1 hora, los círculos azules, y dos opcionales: el reloj del gráfico y el «OroPRO v2».
   - C. El bot en el PC: `py -m mercados.oro analizar` y la descarga de HistData con
     `py -m mercados.oro videos …`.
   - D. claude.ai: pegar las instrucciones completas, dónde sale la memoria, el proyecto «Oro
     (personal)», el perfil (opcional) y volver a armar la habilidad de contexto (G-37).
   - E. La red: de qué Wi-Fi hablaba y el comando del ajuste de velocidad de la tarjeta.
3. Sus cuatro decisiones: P-272, el salto de GC=F, la vela del día en los feriados y que el bot
   corra solo cada mañana (G-14).
4. Seis propuestas de Claude sin respuesta:
   - el planificador;
   - los escenarios como comando;
   - medir las Acciones de Gracias;
   - el régimen con otra ventana;
   - el diagnóstico de la red como bot;
   - la solicitud a Sistemas.
5. Cuatro límites de afuera: las alertas de TradingView (plan Basic), el Boom 1000, las tres
   series que faltan, y el spread y la hora de Tickmill, que no se ven desde la nube.
6. Lo de Claude: sumar el bot del oro al renglón 11 del mapa de `BITACORA.md` en la próxima
   juntada. También lo que hará con los archivos y las capturas cuando lleguen.
7. Lo que no cubre: los otros frentes, con dónde buscarlos (`PROYECTO.md`, sección 7 de
   `docs/DECISIONES_DEL_AUDITOR.md` y las notas de `bitacora/`).
8. Lo que ya se cerró de listas anteriores.
9. De qué nota sale cada punto (las 14 notas del chat) y las decisiones citadas.

**Cómo se comprobó.**

- Cada punto se sacó de las secciones PENDIENTE y LO QUE SIGUE de las 14 notas del chat, y de
  `docs/DECISIONES_DEL_AUDITOR.md` de la rama principal: G-14, G-36, G-37, G-47, G-65, G-66 y P-272.
- `BITACORA.md` no cambia desde el 13-11 (PR #1157), así que el renglón 11 del mapa todavía no
  nombra el bot del oro.
- De sus preferencias de claude.ai, a este chat solo le llega el renglón del membrete.
- Las 9 hojas se revisaron pasadas a PDF: el texto no tapa el logo ni el pie. El PDF salió con
  la letra Inter, porque aquí no está la Bookman Old Style. El Word sí la lleva.

**Lo que decidió Claude y por qué.**

- Va con membrete porque su preferencia dice que todo informe va con membrete. P-272 sigue
  abierta, y si lo quiere sin membrete se rearma.
- Lo propuso Claude, sin confirmar: no se pide reiniciar la cuenta de práctica en 100 USD. G-65
  dice que no se le vuelve a pedir cambiar el capital, aunque hablaba del Probador.

#### PENDIENTE

- Todo lo del Word (puntos 2 a 4). Lo que más destraba:
  - compilar OroBot (A1);
  - correr `py -m mercados.oro analizar` en el PC (C1);
  - pegar sus instrucciones completas en claude.ai (D1).
- No se sabe cuándo se armó por última vez la habilidad de contexto de claude.ai (D5).

#### LO QUE SIGUE

- Con lo que mande, por ejemplo el resultado de compilar, los archivos de la demo o una captura,
  seguir desde ahí. La lista de qué hacer con cada cosa está en el punto 6 del Word.
- Si pide el informe de pendientes de todos los frentes, se arma con `PROYECTO.md`, la sección 7
  de `docs/DECISIONES_DEL_AUDITOR.md` y las notas de `bitacora/`.

#### CHANGELOG

- Sin cambios de código.
