### Radicables sin el letrero: lo que encontró la revisión en contra (14-10)

Una revisión hecha en contra del arreglo de la mañana («el letrero del
importador no se radica») encontró seis defectos. Los seis se comprobaron
antes de tocarlos y los seis se arreglaron, cada uno con su prueba, que falló
antes del arreglo.

1. **Más rápido.** El Excel radicable revisaba el mismo dictamen dos veces
   en cada renglón para saber si era el letrero. En el lote real 1 de Yesid
   ya contestado (COOSALUD, 379 glosas, 37.536 renglones, dictamen de 9 KB)
   eran 112.608 revisiones y 8,7 s. Ahora es una revisión por glosa: 37.915
   en 0,1 s.
2. **«Refinar» sobre el letrero.** El botón «🧠 Refinar» del detalle pegaba
   la respuesta al final del letrero. La glosa seguía contando como sin
   respuesta, y el PDF y el Excel decían «no tiene dictamen». Ahora, sobre el
   letrero, Refinar contesta igual que con el dictamen vacío: «use Analizar o
   Reanalizar». Tampoco gasta la IA. Los avisos ya no dicen que el dictamen
   «solo» tiene el letrero.
3. **Dos entidades con la misma sigla dentro del .zip.** «AXA COLPATRIA …
   SOAT - UVT» y «… SOAT UVB» daban el mismo nombre de archivo, y al
   descomprimir uno pisaba al otro. Ahora cada una lleva su razón social en
   el nombre. Caso real, Excel 2: 14 archivos y 14 nombres distintos; antes
   eran 13.
4. **«Radicar en portales».** Ofrecía como lista una glosa RESPONDIDA que
   solo tenía el letrero. Ya no la ofrece, y la cuenta en «sin dictamen».
5. **Auditoría del «Exportar Excel».** Se anota después de armar el archivo,
   con lo que de verdad va en él. Antes contaba como exportadas las glosas
   que quedaron por fuera, y decía «exportado» aunque no bajara nada.
6. **El aviso de la pantalla de importación.** Ya no se borra a los 3
   segundos. Si la descarga da error, se actualiza. Y en el .zip nombra las
   entidades que se quedaron sin archivo; en el Excel 2 son cinco, entre
   ellas el Dispensario y Sanitas.

#### PENDIENTE

- Preguntas para Yesid (siguen abiertas, no se decidieron):
  - si la entidad exige el lote completo, ¿qué lleva el renglón de una glosa
    sin contestar?
  - el «Formato DGH» sigue llevando el letrero en OBSERVACION de las glosas
    sin contestar (regla del 100 % de renglones): ¿qué debe ir ahí?

#### LO QUE SIGUE

- Para el frente de la descarga (#187), medido en el caso real 1 contestado:
  - Lo que más pesa en el radicable de COOSALUD es convertir el MISMO
    dictamen de HTML a texto en cada renglón (`_texto_para_la_entidad`,
    37.536 veces): un tercio del tiempo.
  - Cortar el dictamen por código (`extraer_seccion_por_codigo`) pesa otro
    poco.
  - Guardar el resultado por glosa bajaría mucho el tiempo de la descarga. No
    se tocó aquí porque es de ese frente.

#### CHANGELOG

- `app/services/excel_radicable.py`:
  - `_filas_del_lote` decide una vez por glosa si tiene respuesta y se lo
    pasa a `_respuesta_fila`.
  - `NombresDelZip` y `_distintivo_entidad`.
  - `ENCABEZADO_ENTIDADES_SIN_RESPUESTA` (`X-Entidades-Sin-Respuesta`) y
    `valor_encabezado_entidades`.
  - `RadicableGenerado.glosas_en_el_archivo`.
  - El mensaje del 409 dice «tiene el aviso», no «solo tiene el aviso».
- `app/api/routers/glosas.py`:
  - `/refinar`: 400 si `sin_dictamen_real`.
  - `/exportar-xlsx`: audita después de armar el archivo.
  - `/importar-recepcion/{id}/excel-radicable`: nombres sin choques y el
    encabezado de las entidades sin archivo.
  - El 404 del PDF nombra el aviso.
- `app/services/radicacion_eps.py`: `listas_para_radicar` filtra con
  `sin_dictamen_de_verdad()`, la misma condición SQL del rescate de las 6 a. m.
- `static/importar-recepcion.html`:
  - `_avisosRadicable` guarda el aviso de cada importación.
  - `textoAvisoRadicable`, `htmlAvisoRadicable` y `pintarAvisoRadicable`
    lo arman y lo pintan; `cargarHistorial` lo vuelve a pintar.
  - El 409 actualiza el aviso.
- Pruebas: 14 nuevas en `tests/test_api/test_el_letrero_no_se_radica.py`.
  Una corre en node las funciones de la pantalla.
