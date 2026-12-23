# Informes: de dónde sale cada dato

Catálogo de las fuentes del panel: ruta exacta, casillas, nombre del fichero y
la trampa que tiene cada una. Si un fichero llega sin seguir esto, el panel se
puede construir igual pero alguna conclusión saldrá mal — abajo está la lista de
los errores que ya hemos cometido por saltarnos esto.

---

## 1. Bulk file de publicidad

El fichero más importante de los que hay aquí, por dos razones: es lo único que
guarda la **estructura completa de campañas y las listas de negativos**, y es
una **puerta de doble sentido** — el mismo formato que se descarga sirve para
subir cambios en masa.

**Ruta:** Seller Central → Publicidad → **Operaciones masivas** → Descargar

**Ajustes:**
- Marcar **«Incluir métricas de rendimiento»**
- Periodo: **últimos 60 días**
- Todos los productos publicitarios (SP, SB, SD)

**Nombre:** `BULK_2026-11-17.xlsx` (fecha de descarga)

**Para qué sirve:**
- Juzgar la estructura de campañas, no solo su resultado
- Ver la puja de cada keyword y el estado de cada grupo
- Saber qué está ya negativizado (no está en ningún otro informe)
- **Devolverlo modificado**: pujas, presupuestos, estados y negativos nuevos se
  aplican subiendo la hoja editada. Cientos de cambios en una operación.

**Circuito de trabajo:**
1. Se descarga el bulk + el informe maestro (apartado 2)
2. Se devuelve el bulk con los cambios dentro
3. Se sube en Operaciones masivas → Cargar

---

## 2. Informe maestro de publicidad  ·  semanal

Sustituye a cuatro informes anteriores. Se genera en el **constructor de
informes personalizados** de Amazon Ads y se deja guardado.

**Dimensiones — 9:**

| | |
|---|---|
| `Mes` | la que fecha el informe; sin ella no se sabe qué ventana cubre |
| `ID de la campaña` | llave de unión con todo lo demás |
| `Nombre de la campaña` | de aquí sale la marca |
| `Nombre de la cartera` | desempata cuando el nombre no dice la marca |
| `Estado de entrega de la campaña` | separa gasto vivo de pausado |
| `País de la campaña` | |
| `Producto publicitario` | separa SP / SB / SD |
| `SKU del producto anunciado-Advertised product SKU` | ACOS por referencia |
| `Marca del producto anunciado` | |

> `Mes` y `Rango de fechas` no se pueden marcar a la vez. Manda `Mes`.

**Métricas — 12:**

`Impresiones` · `Clics` · `Coste total` · `CPC` · `Compras` · `Ventas` ·
`Unidades vendidas` · `ROAS` · `Ventas (promocionadas)` ·
`Unidades vendidas (producto promocionado)` · `Ventas (halo)`

> **`Porcentaje de impresiones del top de búsquedas` NO se puede marcar en este
> informe.** El constructor no lo ofrece con estas dimensiones. Llega aparte,
> desde el export de campañas (apartado 4 bis). Dejar de pedirlo aquí: se pidió
> cuatro veces y no existe.

**Rango:** `2026-01-01` → hoy. Si el constructor admite un rango relativo
(«año en curso»), usarlo: así el informe no se queda viejo.

**Nombre: `ADS_2026_nov_hasta_16.csv` — obligatorio con el DÍA DE CORTE, que
es el anterior al de la descarga.** El dueño genera los informes con la fecha
del día y ese día aún no tiene datos cargados: un fichero descargado el 30 son
datos hasta el 29. Vale para los Business Report y para estos. Equivocarse
desplaza todos los €/día y los tramos del mes.
Sin `Rango de fechas` dentro, el nombre es lo único que dice hasta qué día
llega el último mes.

**Control de calidad, diez segundos:**
1. Que exista la columna `Mes` y que incluya el mes en curso
2. Que la suma de `Coste total` cuadre con el gasto conocido del año
3. Entre 10.000 y 25.000 filas. **199 o 200 exactas = truncado**

**Mes cerrado para comparar interanual:** generarlo aparte con rango
`1 → último día del mes` y nombrarlo `ADS_2026_oct_cerrado.csv`.

---

## 3. Business Report mensual  ·  mensual

**Ruta:** Seller Central → Informes de negocio → **Ventas y tráfico por página
de producto secundaria**

**Hay que coger la variante que trae SKU, y eso NO es cuestión de idioma.**
Es el error que más veces se ha repetido en este proyecto: durante semanas se
pidió «en español» creyendo que el idioma traía el SKU, y no. Comprobado el 1
de diciembre de 2026 con dos ficheros, los dos en español:

| Fichero | Primeras columnas |
|---|---|
| El que **no** vale | `ASIN (parent) · ASIN (child) · Título · Sesiones…` |
| El que **sí** vale | `ASIN (parent) · ASIN (child) · Título · **SKU** · Sesiones…` |

Son dos informes distintos del menú de Informes de negocio. **Comprobación de
un segundo antes de mandarlo: abrir el CSV y mirar si la cuarta columna es
`SKU`.** Si no lo es, los márgenes, el inventario por SKU y el P&L por producto
se quedan fuera, y eso no se arregla con código.

El idioma sí importa para otra cosa: el export en inglés trae formato de número
anglosajón. `parse_br.py` lee los dos, así que no bloquea nada.

**Nombre:** `BR_2026-10.csv` para un mes cerrado,
`BR_2026-11-16.csv` para un parcial.

**Dónde va:** `mensual/AAAA-MM.csv` si es mes cerrado,
`parcial/AAAA-MM-DD.csv` si está a medias. `build_dashboard.py` lee
`mensual/*.csv` y `ritmo.py` el más reciente de `parcial/`.

**El día de hoy no está cargado.** Un informe descargado el 1 de diciembre
llega hasta el 29 de noviembre, no hasta el 30: Amazon cierra el día con más
de 24 horas de retraso. Comprobado — el fichero del 1 de diciembre salió byte
a byte igual que el del 30 de noviembre, mismas 2.766 filas. Para tener el mes
cerrado hay que esperar uno o dos días más.

**Para comparar un mes en curso hace falta el parcial equivalente del año
anterior**, con el mismo día de corte: `parcial/2025-11-16.csv`. Se saca con
rango personalizado. Sin él, la comparación no es medible.

---

## 4. Informes ocasionales de publicidad

Una o dos veces al año, no entran en la cadencia semanal.

**Términos de búsqueda** — para negativizar.
Dimensiones: `Término de búsqueda`, `Segmentación`, `Tipo de coincidencia de la
segmentación`, más las 9 comunes. Métricas: las 12 comunes.
*Aprendido por las malas: sin `Coste total` no sirve de nada. El 85 % de los
términos no tiene ninguna compra, y sin coste no se pueden ordenar por euros
desperdiciados.*

**Segmentación con pujas** — para tocar pujas una a una.
Añadir `Segmentación`, `Puja objetivo`, `Estado del segmento`,
`Porcentaje de impresiones`, `Porcentaje de impresiones del top de búsquedas`.
Es lo que dice si una campaña manual caras es defensiva de marca o trabajo mal
hecho.

**Producto convertido** — para separar arrastre real de canibalización.
Añadir `ID del producto convertido`, `Nombre del producto convertido`,
`Marca del producto convertido`.

---

## 4 ter. Mercados exteriores (Francia, Italia, Alemania, P. Bajos)

**Pedirlos SIEMPRE mes a mes, desde enero de 2025.** No «un export por año», que
es lo que se pidió durante semanas: cuesta lo mismo y vale mucho más.

Lo que desbloquea el mes a mes, y que un bloque anual no da nunca:

| | Con bloque anual | Con meses sueltos |
|---|---|---|
| Interanual en ventana idéntica | no | **sí** |
| Estacionalidad del mercado | no | **sí** |
| Ritmo del mes en curso | no | **sí** |
| Detectar un mes roto | no | **sí** |

**Por qué importa, con número:** en España, noviembre y diciembre son el
**34,2 %** del año. Comparar un ene–oct contra un año entero resta dos tercios
contra el total y da una caída que no existe. Pasó con Francia el 1 de
diciembre de 2026: salió −10 % y, aplicando la estacionalidad española, lo más
probable es que sea **positivo**. No se puede saber sin los meses.

**Dónde va:** `fr/mensual/AAAA-MM.csv`, `it/mensual/…`, `de/mensual/…`

**Ojo con los bloques antiguos.** Los de Francia excluyen los ASIN sin ventas:
168 filas frente a 339 de un solo mes. **No están truncados** — comprobado el 1
de diciembre de 2026 contra 2025 entero en formato nuevo: 274.258 € y 17.218
uds, idéntico al euro. En dinero son fiables; en recuento de ASIN del catálogo,
no.

**Solapes.** Un bloque que acaba el 3 de septiembre más el mes de septiembre
entero cuenta dos veces esos tres días. Si el solape es pequeño se descuenta
prorrateando y **se deja anotado en el código**; si es grande, se pide el
bloque que lo evita.

---

## 5. Makro / Metro

**Ruta:** panel de vendedor de Makro → Sold Products → Export

**Un fichero por año**, con el filtro de fecha puesto. Un export que abarque
dos años viene como **un único agregado sin fecha por línea** y no permite
medir crecimiento.

**Nombre:** `MAKRO_2025.xlsx`, `MAKRO_2026_hasta_29oct.xlsx`
**Dónde va:** `makro_raw/`

El fichero trae una fila `Total` al final que **no es un producto**: hay que
descartarla o duplica la mitad del canal. `makro.py` ya lo hace y cuadra el
total contra ella.

**Ojo con la base:** la columna se llama `Net Sales` y viene **neta**. Amazon
reporta con IVA. No son comparables sin netear Amazon.

---

## 6. Red comercial B2B

Fichero interno: `RENDIMIENTO_COMERCIALES_MES-TRIMESTRE.xlsx` → `b2b_raw/`

**Leer siempre la hoja `MENSUAL`, nunca la `ANUAL`.** La hoja anual tiene la
columna del año en curso desplazada una fila desde el primer comercial que
causa baja: atribuye a cada uno la cifra del siguiente, duplica un importe y
omite al último. Su total es incorrecto.

**Decir siempre hasta qué mes está cerrado.** Un export a medio cargar
comparado contra un año cerrado produjo una caída del 13 % que no existía: el
canal crecía un 1,6 %.

La web B2B y la red comercial **son lo mismo**: los pedidos web van dentro de
la cifra del comercial de la cartera. No se suman aparte.

---

## 7. Convenciones que no se negocian

**IVA.** Amazon reporta **con IVA**; Makro y la red comercial vienen **netos**.
El panel va **todo neto**, con el tipo de cada mercado (ES 21 %, FR 20 %,
IT 22 %, DE 19 %, NL 21 %, PT 23 %). `load(path, iva='ES')` lo hace.

Dos excepciones deliberadas:
- **La pestaña de Publicidad va en bruto**, para que el ACOS y el TACOS cuadren
  con la consola de Amazon Ads y con lo que maneja la agencia. Los puntos de
  equilibrio están en esa misma base.
- **Los scripts de margen** (`pl.py`, `canal.py`, `vinfer_pl.py`, `hendi.py`)
  necesitan el precio bruto para la comisión de referencia y netean por dentro.
  No se les pasa `iva=`.

**Al hablar del día a día de ventas, dar las cifras en bruto**, que es lo que se
ve en Seller Central. El neto, para comparar canales y calcular margen.

**Ventanas.** Nunca comparar una ventana parcial contra una media de mes
completo. Los días 1-16 de noviembre de 2025 fueron el **36 %** del mes, no el
53 %: usar la media de 30 días como referencia infla el dato un 50 %.
Black Friday y la segunda quincena se llevan el 64 % de noviembre.

**Estacionalidad.** Noviembre y diciembre son el 34 % del año y el 45 % de
Cuperinox. Enero es el mes más grande en cuchillería fuera de Q4. Vinfer es
marzo-julio con pico en junio y julio. No anualizar nunca de forma lineal.

**Sesiones: nunca sumar las filas.** Varios SKU comparten ASIN hijo y Amazon
repite las sesiones **enteras** en cada fila. Hay que tomar `max()` por ASIN
hijo dentro de cada mes y sumar eso entre meses. Ventas y unidades sí suman.
Y las sesiones **no suman entre meses** dentro de un mismo periodo: Amazon
deduplica visitantes, así que cualquier conversión de ventana larga sale de un
solo export.

En la marca Arcos, enero-noviembre de 2026, la diferencia es ésta:

| Cómo se cuenta | Visitas |
|---|---|
| Suma bruta de filas | 3.685.003 |
| `max()` por ASIN hijo | **2.828.212** |
| `max()` por ASIN padre | 2.054.653 |

Un **30 %** de diferencia. La presentación de Arcos llegó a publicar los
3.685.003 con una línea de fuente que decía «máximo por ASIN hijo»: el número
y el método declarado no eran el mismo. Arrastró además el ritmo de conversión
(37,0 en vez de 55,0 unidades por 1.000 visitas), y con él toda la estimación
de demanda y los escenarios.

**La comprobación, antes de publicar cualquier cifra de visitas:** contar las
filas de la marca y los ASIN hijo distintos. Si hay más filas que ASIN, la suma
bruta está inflada. Y comprobar que el número publicado **coincide con el
método que dice la línea de fuente** — es lo primero que mira quien quiere
desmontar el documento.

**Acumulado frente a vivo.** Un informe de gasto de todo el año incluye
campañas hoy pausadas. Leer el acumulado como situación actual ha llevado tres
veces a conclusiones falsas (Vinfer, Bioleaf, Alemania): las tres estaban ya
corregidas cuando las señalé como problema. **Separar siempre por
`Estado de entrega` o por mes.**

---

## 7 bis. Descuentos de proveedor con fecha

Un descuento de compra no es una constante: cambia y hay que fecharlo, o el
margen histórico sale inflado.

| Proveedor | Periodo | Descuento |
|---|---|---|
| **Hendi** | hasta octubre de 2026 | **50 %** |
| **Hendi** | desde noviembre de 2026 | **55 %** |

El 55 % sale de la negociación de noviembre de 2026. Hendi lo aplica desde el
15 de octubre, pero en el modelo se toma **desde el 1 de noviembre** para no
partir un mes: infravalora un poco la segunda quincena de octubre, que es el
lado prudente. Vale **47.443 €/año** de margen recurrente sobre la compra
estimada.

`hendi.py` lo aplica con `dto(mes)` y pondera el coste por las unidades de cada
mes. Si cambia otra vez, se añade un tramo ahí y se anota en esta tabla.

---

## 7 ter. Costes: lo que hace falta para cerrar márgenes

Medido el 1 de diciembre de 2026. El panel cubre bien la **venta** y mal el
**margen**: hoy solo el 33 % de la venta de Amazon España tiene coste
declarado, y fuera de Amazon España casi nada.

| Canal | €/mes | % grupo | Coste disponible |
|---|---|---|---|
| Amazon España | 234.349 € | 60,9 % | 33 % |
| Red comercial + web B2B | 76.198 € | 19,8 % | **ninguno** |
| Makro / Metro | 37.755 € | 9,8 % | 74 %, solo Hendi |
| Amazon Francia | 20.660 € | 5,4 % | **ninguno** |
| Amazon Italia | 12.611 € | 3,3 % | **ninguno** |
| Amazon Alemania | 3.280 € | 0,9 % | **ninguno** |

Dentro de Amazon España, por marca:

| Marca | Venta 2026 | % canal | Cobertura |
|---|---|---|---|
| **Arcos** | 1.329.275 € | 51,7 % | **1 %** |
| Cuperinox | 695.921 € | 27,1 % | 54 % |
| Hendi | 282.389 € | 11,0 % | 97 % |
| Vinfer | 252.875 € | 9,8 % | 67 % |

**Qué hace falta, en este orden:**

1. **Compra de Arcos.** Es la mitad del negocio y está al 1 %. Formato ideal:
   export del ERP con `fecha · referencia · descripción · uds · precio
   unitario neto`, todo 2026 en un fichero. Si el precio ya lleva descontado
   rappel, pronto pago y portes, decirlo: cambia el margen varios puntos.
2. **Tarifas FBA reales** de los 12 SKU de Cuperinox donde se asume 3,30 €.
3. **Coste de envío FBM** por referencia o por tramo de peso. Hoy se asume
   3,39 € plano, que es el dato más grueso del modelo.
4. **Resto de Cuperinox y de Vinfer**, para subir del 54 % y del 67 %.
5. **Coste de los mercados exteriores.** Los productos son los mismos, pero no
   el coste de servirlos: la comisión de referencia y la tarifa FBA cambian por
   mercado. Basta una tabla de tarifas por país, no hay que repetir compras.
6. **B2B y Makro**, que hoy no tienen margen en ninguna parte.

**Lo que NO hace falta pedir:** el coste por SKU vía Business Report. El eje es
el ASIN y el coste se cuelga del ASIN heredando del histórico, como ya hace
`pl.py`.

---

## 8. Lo que hace falta y no está

- **Costes de Arcos.** Es el 44 % de la venta y el 24 % del gasto publicitario,
  y su punto de equilibrio está calculado sobre un margen estimado del 17,5 %.
  Si el real es del 15 %, hoy Arcos pierde dinero en publicidad.
- **Costes de Hendi por referencia** más allá de la hoja maestra actual
  (cubre el 86 % de la venta en Amazon y el 74 % en Makro).
- **Tarifas FBA** de 12 SKU de Cuperinox donde se asume 3,30 €.
- **Miravia, Leroy Merlin, Carrefour.** Juntos, menos del 5 % de la
  facturación, pero cierran el mapa de canales.
- **Stock disponible.** Sin él no hay plan de reposición real, solo velocidad
  de venta.
- **Origen del pedido en la red comercial** (web / teléfono / visita). Sin eso
  no se puede separar actividad comercial de reposición automática.
