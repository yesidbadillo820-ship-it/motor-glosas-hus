### Piloto del agente de bandeja (17-12-2026)

Se armó el primer piloto del agente de IA enfocado en salud. Toma una glosa
abierta de la bandeja, revisa los soportes de su factura y deja la respuesta
escrita lista para revisión humana.

El agente nunca envía correos, nunca radica y nunca deja la glosa como
`RESPONDIDA` ni `ENVIADA`. La deja en `PENDIENTE_APROBACION_HUMANA`, con una
nota clara y el registro en la bitácora del piloto. La preparación exitosa
también queda en la auditoría.

Las dos rutas del piloto corren siempre por detrás, sin depender de la
cabecera `X-Por-Detras`. Así el túnel no corta el análisis cuando la IA real
tarda más de 100 segundos.

En la revisión antes de commitear se corrigieron estos puntos:

- El agente ya no reemplaza una glosa que tiene un escrito real.
- Ya no toma ni prepara glosas marcadas `RESPONDIDA` o `ENVIADA`.
- La consulta filtra desde la base las glosas con escrito real, para que el
  límite de 80 filas no esconda pendientes.
- Dos trabajos no pueden preparar la misma glosa al mismo tiempo.
- Al dejar la glosa en aprobación humana se devuelve su estado abierto; el
  re-análisis del motor la marcaba como `RESPONDIDA`.
- Con alcance «mías», coordinación ve solo sus glosas; con «todas» ve las del
  equipo.

#### PENDIENTE

Nada para decidir en este tema.

#### LO QUE SIGUE

1. Probar el piloto con una glosa real en el PC de cartera, con IA real, y
   medir tiempos y calidad del escrito.
2. Agregar una pantalla sencilla para lanzar el piloto, consultar el trabajo
   por detrás y ver el resultado.
3. Seguir ampliando el agente a otros flujos, uno a la vez, midiendo cada uno
   contra el proceso manual.

#### CHANGELOG

- Nuevo servicio `app/services/agente_bandeja.py` con la selección, revisión
  de soportes y preparación de la glosa.
- Nuevo router `app/api/routers/agente_bandeja.py` con
  `POST /agente/bandeja/siguiente` y
  `POST /agente/bandeja/preparar/{glosa_id}`; registrado en
  `app/arranque/rutas.py`.
- `app/core/por_detras.py`: rutas que siempre corren por detrás.
- Plan en `docs/PLAN_AGENTE_BANDEJA.md`.
- Pruebas del servicio y de las rutas por detrás, incluyendo la selección con
  alcance «mías» para coordinación.
