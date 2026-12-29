"""Margen producto a producto de la marca Arcos, con costes reales de tarifa.

Por que existe este script, y por que separado de pl.py: pl.py se alimenta de
costes/margenes.tsv, que es la tabla de SKU propios de Cuperinox. Arcos nunca
estuvo ahi, y por eso su punto de equilibrio se venia calculando sobre un
margen ESTIMADO del 17,5 % que resulto estar muy lejos del real.

La tarifa de Arcos (PVP recomendado + precio de compra, 1.288 referencias)
llego el 24-12-2026 y permite medirlo. El dato que sale es un 10,6 % de margen
real, no un 17,5 %, lo que baja el equilibrio publicitario de un ACOS del
28,1 % a uno del 10,6 %.

OJO con el supuesto de FBA: se aplica una tarifa plana por defecto porque no
tenemos la tarifa FBA referencia a referencia. En producto barato ese supuesto
DOMINA el resultado (en un articulo de 3,49 EUR la tarifa se come el producto
entero), asi que la pestaña deja cambiarlo por fila.
"""
import json, csv, re, collections, os
import parse_br
from brands import marca_de

FEE   = 0.1545     # 15 % de referencia + 3 % de tasa digital
IVA   = 1.21
FBA   = 3.39       # supuesto; editable en el panel
RAPPEL_EUR = 30000 # rappel del pedido grande del año

TARIFA = 'costes/arcos_tarifa.json'
MESES_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
            'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

def tarifa():
    """PVP recomendado y precio de compra por referencia.

    Se descartan las filas en las que PVP == compra: en la tarifa hay 16 y no
    son precios, son filas sin cumplimentar. Si se dejaran, saldria margen
    negativo del 100 % en productos que no lo tienen.
    """
    T = json.load(open(TARIFA, encoding='utf-8'))
    compra, pvp = {}, {}
    for k, (p, c) in T['general'].items():
        if p: pvp[k] = p
        if p and c and abs(p - c) > 0.01: compra[k] = c
    for k, (p, c) in T['exclusivos'].items():
        if p: pvp[k] = p
        if c: compra[k] = c
    return compra, pvp, set(T['exclusivos'])

def asin2ref():
    """La referencia Arcos son los 6 primeros digitos del SKU.

    Solo los export anuales traen columna SKU, asi que el mapa se construye de
    ahi y se aplica por ASIN hijo al resto de meses.
    """
    m = {}
    for f in ('data_BusinessReport_2026ytd.csv', 'data_BusinessReport_2025.csv'):
        if not os.path.exists(f): continue
        rd = csv.reader(open(f, encoding='utf-8-sig')); h = next(rd)
        ic = h.index('ASIN (child)')
        for r in rd:
            if len(r) > 3:
                g = re.match(r'(\d{6})', (r[3] or '').strip())
                if g: m.setdefault(r[ic], g.group(1))
    return m

def main():
    compra, pvprec, exc = tarifa()
    a2r = asin2ref()
    # Meses cerrados MAS el parcial en curso. Estaba clavado en los mensuales,
    # o sea enero-noviembre, y la pestaña publicaba margenes sin diciembre: el
    # mes mas grande del año entero se quedaba fuera sin que nadie lo viera.
    # Registre ademas en actualizar.py que este paso no podia usar el parcial
    # "porque la referencia Arcos sale del SKU y el export por ASIN no lo trae",
    # y es falso: asin2ref() ya resuelve la referencia desde el ASIN, que es
    # justo como entran los propios ficheros mensuales, que tampoco traen SKU.
    import glob as _g
    meses = sorted(os.path.basename(f)[:-4] for f in _g.glob('mensual/2026-*.csv'))
    _par = sorted(_g.glob('parcial/2026-*.csv'))
    fuentes = [f'mensual/{m}.csv' for m in meses] + \
              [f for f in _par[-1:] if os.path.basename(f)[:7] not in set(meses)]
    U = collections.defaultdict(int); V = collections.defaultdict(float)
    TI = {}; BB = collections.defaultdict(list)
    for _f in fuentes:
        for r in parse_br.load(_f):
            if marca_de(r) != 'Arcos': continue
            k = a2r.get(r['child']) or r['child']
            U[k] += int(r['units']); V[k] += r['sales']
            if r['title']: TI[k] = r['title']
            if r['bb'] is not None: BB[k].append(r['bb'])
    filas = []
    for k in U:
        if not U[k]: continue
        filas.append(dict(
            ref=k, t=(TI.get(k) or '')[:90], u=U[k], v=round(V[k], 2),
            pvp=round(V[k] / U[k], 2),
            c=round(compra[k], 4) if k in compra else None,
            rec=round(pvprec[k], 2) if k in pvprec else None,
            exc=1 if k in exc else 0,
            bb=round(sum(BB[k]) / len(BB[k]), 1) if BB.get(k) else None))
    filas.sort(key=lambda f: -f['v'])
    compra_cub = sum(f['c'] * f['u'] for f in filas if f['c'])
    venta_cub  = sum(f['v'] for f in filas if f['c'])
    venta_tot  = sum(f['v'] for f in filas)
    # El rappel es un importe fijo sobre la compra del año: repartirlo como un
    # porcentaje del 10 % sobre cada linea infla el margen, porque solo aplica
    # al pedido grande. Se convierte a porcentaje efectivo sobre la compra real.
    compra_año = compra_cub * venta_tot / venta_cub if venta_cub else 0
    rap = RAPPEL_EUR / compra_año if compra_año else 0
    out = dict(meta=dict(
        fee=FEE, iva=IVA, fba=FBA, rappel=round(rap, 4),
        rappelEur=RAPPEL_EUR, compraAnio=round(compra_año),
        ventana=(f"enero–{MESES_ES[int(os.path.basename(fuentes[-1])[5:7])-1]} 2026"
                 + (f" (al dia {os.path.basename(fuentes[-1])[8:10]})"
                    if fuentes[-1].startswith('parcial/') else "")),
        meses=len(fuentes),
        ventaTotal=round(venta_tot), ventaCubierta=round(venta_cub),
        cobertura=round(100 * venta_cub / venta_tot, 1) if venta_tot else 0,
        refs=len(filas), refsCoste=sum(1 for f in filas if f['c'])), filas=filas)
    json.dump(out, open('margen_arcos.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(f"margen_arcos.json · {len(filas)} refs · {out['meta']['refsCoste']} con coste "
          f"({out['meta']['cobertura']} % de la venta) · rappel efectivo {100*rap:.1f} %")

if __name__ == '__main__':
    main()
