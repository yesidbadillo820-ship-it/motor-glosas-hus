### Excel ya no debe pedir «recuperar contenido» al abrir el acta (06-10)

**Qué reportó Yesid:** «siempre que descargo me sale eso de arreglar». Lo
mostró con una captura de ACTA_SINAC_10_OPTIMIZADA.xlsx, donde Excel decía:
«Hemos encontrado un problema con contenido… ¿Desea que intentemos recuperar
el máximo de contenido posible?».

**La causa, comprobada en el archivo:** el arreglo del 06-10 (#874) quitaba
los paneles inmovilizados que el modelo viejo tenía en la fila 268. La
librería que escribe el Excel borra el panel, pero deja la «selección»
apuntando a ese panel («bottomLeft»), que ya no existe. Excel no acepta eso
sin reparar el archivo. Pasaba en **todas** las actas descargadas desde ese
día, la normal y la optimizada.

**El arreglo:** antes de guardar, el motor revisa todas las hojas y quita
las selecciones que apuntan a un panel que no existe
(`sin_selecciones_huerfanas`). Lo hace en el acta, en el Excel optimizado y
también en los Excel que sube el auditor. El revisor de la prueba
`TestElActaNoSaleReparada` ahora busca justo eso. Con el arreglo, los 3
casos reales (S.O.S., NUEVA_1 y FAMISANAR) salen sin esa falla.

**Lo que no está comprobado:** acá no hay Excel para abrir el archivo. Se
corrigió la causa que se encontró, y no hay otra visible en el paquete, pero
lo confirma Yesid abriendo un acta descargada después de desplegar.

#### PENDIENTE

- Que Yesid abra en Excel un acta descargada después de desplegar y diga si
  todavía aparece el aviso. Si aparece, mandar el archivo para buscar la
  siguiente causa.

#### LO QUE SIGUE

- Desplegar: `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`
  (sesión normal, sin «Ejecutar como administrador»).

#### CHANGELOG

## Sesión 06-oct-2026 — El acta ya no pide «recuperar contenido»

- `acta_conciliacion_excel.sin_selecciones_huerfanas(wb)`: se llama al final
  de `escribir_en_modelo` y de `optimizar`.
- `_problemas_del_paquete` (en las pruebas) también avisa de las selecciones
  en un panel inexistente. Pruebas nuevas:
  `test_el_acta_que_pedia_recuperar_contenido_si_tenia_la_seleccion_huerfana`,
  `test_el_excel_optimizado_tampoco_tiene_nada_que_reparar` y
  `test_ninguna_fila_del_acta_vuelve_a_la_fila_268`.
- La columna «RESULTADO DE LA MESA (auto)» del Excel optimizado caía en la
  columna de margen, de ancho 4, y no se leía: ahora tiene ancho 26 y ajuste
  de texto.
