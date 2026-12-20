# P&L real de 2026 — qué falta y de dónde sale

**Decisión del dueño (20-dic-2026): se monta con enero cerrado**, es decir, a
primeros de febrero de 2027. Este documento existe para que ese día sea una
sesión y no tres, y para dejar escrito lo que *no* se arregla esperando.

## El problema no es el calendario

El panel ya calcula margen por producto. Lo que no tiene son **costes de
compra**. Hoy:

| | |
|---|---|
| Venta de Amazon España cubierta por un coste real | **614.948 € de 2.448.401 € — el 25,1 %** |
| SKU con coste cargado | **78 de 1.212** |

Y repartido por marca, es peor de lo que parece:

| Marca | Venta cubierta | SKU con coste | Peso de la marca |
|---|---|---|---|
| Cuperinox | 579.947 € | 46 | marca propia |
| **Arcos** | **22.233 €** | **1** | **~44 % de Amazon España** |
| Hendi | 0 € | 0 | ~8 % |
| Grupo Vinfer | 0 € | 0 | — |

**De la marca que es el 44 % del negocio hay un solo coste cargado.** Esperar a
que cierre enero no añade ni una línea a esa tabla: los costes salen de las
facturas de compra y de las tarifas de proveedor, no del calendario.

Consecuencia que ya está afectando a decisiones de hoy: el punto de equilibrio
publicitario de Arcos está calculado sobre un margen **estimado** del 17,5 %. Si
el real es del 15 %, hoy Arcos pierde dinero cada vez que se le mete publicidad,
y eso entra en la negociación de 2027 que está abierta ahora.

## Lo que hay que reunir

Por orden de impacto. Lo de arriba desbloquea tres cuartas partes del P&L.

### 1. Costes de compra de Arcos  — el 44 % de Amazon España
- Tarifa de compra vigente en 2026 **y** la de 2027 (para separar el efecto de
  la subida de precio del efecto de volumen).
- Formato mínimo: `referencia Arcos; descripción; coste neto; fecha de vigencia`.
- Hace falta la referencia **de Arcos**, no el ASIN: el cruce SKU→ASIN ya existe.

### 2. Costes de Hendi
- La tarifa ya está en el repo (`Tarifa_ES_08-26.xlsx`), pero no está cargada
  contra los SKU de Amazon. Es trabajo de cruce, no de pedir nada.

### 3. Costes de Grupo Vinfer
- Vinfermatón, Wins, Bioleaf, Vincare. Cero cobertura hoy.

### 4. Tarifas FBA reales de 12 SKU de Cuperinox
- Hoy se asume 3,30 €. Salen del **informe de tarifas de Logística de Amazon**
  en Seller Central. Afecta a referencias que sí venden.

### 5. Coste de envío FBM
- Se asume 3,30 € de media en 16 SKU (7.013 unidades). Es el coste propio de
  envío, el real por tramo de peso.

### 6. Gastos de estructura 2026
- Sin esto hay margen de contribución pero **no hay beneficio**: nóminas,
  alquiler, almacén, transporte de entrada, software, gestoría, financiación.
- Basta el sumario anual de la gestoría. No hace falta el detalle mensual.

### 7. Canales que faltan en el panel
- Miravia, Leroy Merlin, Carrefour, ecommerce propio.

## Lo que ya está y no hay que volver a pedir

- Venta por ASIN y por SKU de Amazon ES, FR, IT (y DE parcial), 2025 y 2026.
- Red comercial mes a mes, 2022-2026.
- Makro/Metro por plataforma, marca y referencia, 2025-2026.
- Publicidad: maestro semanal con coste, venta y ACOS por campaña y por ASIN.
- Inventario: solo el informe de *listings*. **Falta el de inventario FBA con
  entrada prevista y reservado**, que es lo que permitiría planificar la compra.

## Lo que el P&L va a contestar, y lo que no

Contesta: qué referencias dejan dinero y cuáles no; si Arcos aguanta su
publicidad; cuánto margen bruto en euros ha añadido el +42,5 % de 2026.

No contesta: si el crecimiento está financiado con circulante. Para eso hace
falta el stock inmovilizado a 31-dic-2025 y a 31-dic-2026. Son dos cifras, y
conviene pedirlas a la vez que lo demás.
