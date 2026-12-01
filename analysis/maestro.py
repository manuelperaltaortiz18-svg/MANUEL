#!/usr/bin/env python3
"""NO CONECTADO TODAVIA. Esqueleto a la espera de los costes completos.

   El dueño pidio parar hasta tener todos los ficheros, asi que esto no esta
   en actualizar.py ni alimenta ninguna pestaña. Se monta de verdad cuando
   lleguen las compras de Arcos, las tarifas FBA y los costes de envio.

   Tabla maestra de margenes: por producto (ASIN) y por marca, todas las marcas
   en el mismo sitio y con el mismo modelo.

   Hasta ahora el margen vivia repartido en cuatro scripts que no se hablaban
   —pl.py, canal.py, hendi.py, vinfer_pl.py—, cada uno con su formato de coste,
   su regla de emparejamiento y su pestaña. Resultado: no habia forma de
   responder "cuanto gana la compañia por marca" sin sumar a mano cuatro
   tablas que ni siquiera cubren la misma ventana.

   EL EJE ES EL ASIN, no el SKU. Los ficheros de compra vienen por referencia
   de proveedor, que es lo normal: aqui se resuelve referencia -> SKU -> ASIN
   con la regla propia de cada marca, todas ya probadas en los scripts viejos.

     Cuperinox  la referencia ES el SKU, salvo sufijos FBA/FBM/US/_
     Arcos      igual: los SKU de Amazon son las referencias de Arcos
     Hendi      SKU sin la H inicial y sin sufijo _  ->  MPN de la hoja
     Vinfer     REF mas larga que prefija al SKU

   Lo que no empareja NO se inventa: sale en la lista de huerfanos con su
   venta, para saber cuanto negocio se queda sin margen y por que.
"""
import collections, csv, glob, json, os, re
from parse_br import load
from brands import herencia, marca_de

IVA = dict(ES=1.21, FR=1.20, IT=1.22, DE=1.19, NL=1.21, PT=1.23)
MERCADOS = [('mensual', 'ES'), ('fr/mensual', 'FR'), ('it/mensual', 'IT'),
            ('de/mensual', 'DE'), ('nl/mensual', 'NL')]
FEE = 0.1545          # comision de referencia observada; por categoria varia poco
FBA_SUPUESTO = 3.39   # se marca como supuesto en cada fila que lo use

norm = lambda s: re.sub(r'[^A-Z0-9]', '', (s or '').upper())

# ---------- universo de venta: ASIN x SKU, todos los mercados ----------
HER = herencia([r for f in sorted(glob.glob('mensual/*.csv')) for r in load(f)])
ASIN = collections.defaultdict(lambda: dict(u=0., v=0., title='', brand='', skus=collections.Counter(),
                                            mercados=collections.Counter()))
SKU2ASIN = {}
for carpeta, pais in MERCADOS:
    for f in sorted(glob.glob(f'{carpeta}/2026-*.csv')):
        for r in load(f):                         # BRUTO: el neto se calcula por mercado
            a = ASIN[r['child']]
            a['u'] += r['units']; a['v'] += r['sales'] / IVA[pais] * IVA['ES']  # normaliza a base ES
            a['title'] = a['title'] or r['title']
            a['brand'] = marca_de(r, HER)
            a['mercados'][pais] += r['sales']
            if r['sku']:
                a['skus'][r['sku']] += r['units']
                SKU2ASIN[r['sku']] = r['child']
# tambien el historico, para que un ASIN que hoy llega sin SKU siga resoluble
for f in sorted(glob.glob('mensual/*.csv')) + sorted(glob.glob('fr/mensual/*.csv')) \
       + sorted(glob.glob('it/mensual/*.csv')):
    for r in load(f):
        if r['sku']: SKU2ASIN.setdefault(r['sku'], r['child'])

# ---------- costes: una entrada por clave, venga de donde venga ----------
def num(x):
    if x is None: return 0.0
    s = str(x).replace('€', '').replace('\xa0', '').strip()
    if ',' in s and '.' in s: s = s.replace('.', '').replace(',', '.')
    elif ',' in s: s = s.replace(',', '.')
    try: return float(s)
    except: return 0.0

COSTES = {}   # clave normalizada -> dict(coste, envio, fuente, marca)

def mete(clave, coste, fuente, marca, envio=None):
    k = norm(clave)
    if not k or coste <= 0: return
    COSTES.setdefault(k, dict(coste=coste, envio=envio, fuente=fuente, marca=marca))

# Cuperinox: margenes.tsv, por SKU
if os.path.exists('costes/margenes.tsv'):
    for r in csv.DictReader(open('costes/margenes.tsv', encoding='utf-8'), delimiter='\t'):
        mete(r['SKU'], num(r['COSTE']), 'margenes.tsv', 'Cuperinox', num(r['FBA']) or None)

# Hendi: hoja por MPN, precio neto con el descuento del periodo
try:
    import openpyxl, warnings; warnings.filterwarnings('ignore')
    ws = openpyxl.load_workbook('costes/hendi_raw/hendi.xlsx', read_only=True, data_only=True).active
    for r in list(ws.iter_rows(values_only=True))[1:]:
        if r[3]: mete(r[3], num(r[4]) * 0.45, 'hendi.xlsx', 'Hendi')   # 55% de descuento
except Exception as e:
    print(f'  (hendi.xlsx no leido: {e})')

# Vinfer: hoja por REF, con su envio propio
try:
    wb = openpyxl.load_workbook('costes/vinfer_raw/vinfer.xlsx', read_only=True, data_only=True)
    for ws in wb:
        for r in list(ws.iter_rows(values_only=True))[1:]:
            if r and len(r) > 6 and r[3]: mete(r[3], num(r[4]), f'vinfer.xlsx/{ws.title}',
                                               'Vinfer', num(r[6]) or None)
except Exception as e:
    print(f'  (vinfer.xlsx no leido: {e})')

# Compras nuevas: cualquier CSV en costes/compras/ con cabecera
#   referencia,coste            -> coste directo
#   referencia,uds,precio[,fecha] -> coste medio ponderado por unidades
for f in sorted(glob.glob('costes/compras/*.csv')):
    marca = os.path.basename(f).split('_')[0].title()
    filas = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    if not filas: continue
    cols = {c.lower().strip(): c for c in filas[0]}
    ref = cols.get('referencia') or cols.get('ref') or cols.get('sku') or list(filas[0])[0]
    if 'precio' in cols and 'uds' in cols:
        ac = collections.defaultdict(lambda: [0., 0.])
        for r in filas:
            u, p = num(r[cols['uds']]), num(r[cols['precio']])
            if u <= 0 or p <= 0: continue
            ac[r[ref]][0] += u * p; ac[r[ref]][1] += u
        for k, (imp, u) in ac.items(): mete(k, imp / u, os.path.basename(f), marca)
    elif 'coste' in cols:
        for r in filas: mete(r[ref], num(r[cols['coste']]), os.path.basename(f), marca)

# ---------- resolver: SKU -> clave de coste, con la regla de cada marca ----------
def candidatos(sku, marca):
    n = norm(sku)
    out = [n]
    out.append(re.sub(r'(FBA|FBM|US|USS|CAJA|PP|B)$', '', n))        # sufijos de canal
    out.append(n.split('_')[0] if '_' in sku else n)
    if marca == 'Hendi': out.append(n.lstrip('H').split('_')[0])
    # prefijos: la clave de coste mas larga que empiece el SKU
    for k in COSTES:
        if len(k) >= 4 and n.startswith(k): out.append(k)
    return [c for c in dict.fromkeys(out) if c]

def coste_de(a):
    """Coste del ASIN: media ponderada por unidades de sus SKU que casan."""
    imp = u = 0.0; envios = []; fuentes = set(); casados = []
    for sku, uds in a['skus'].items():
        for c in candidatos(sku, a['brand']):
            if c in COSTES:
                d = COSTES[c]
                imp += d['coste'] * max(uds, 1); u += max(uds, 1)
                if d['envio']: envios.append(d['envio'])
                fuentes.add(d['fuente']); casados.append(sku)
                break
    if not u: return None
    return dict(coste=imp / u, envio=(sum(envios) / len(envios)) if envios else None,
                fuentes=sorted(fuentes), skus=sorted(set(casados)))

# ---------- margen por ASIN ----------
filas, huerfanos = [], []
for ch, a in ASIN.items():
    if a['u'] < 1 or a['v'] < 100: continue
    c = coste_de(a)
    pvp = a['v'] / a['u']                 # bruto medio realmente cobrado
    neto = pvp / IVA['ES']
    if not c:
        huerfanos.append(dict(ch=ch, title=a['title'][:70], brand=a['brand'],
                              uds=round(a['u']), venta=round(a['v']),
                              skus=', '.join(sorted(a['skus']))[:60]))
        continue
    envio = c['envio'] or FBA_SUPUESTO
    fee = pvp * FEE
    m = neto - fee - envio - c['coste']
    filas.append(dict(ch=ch, title=a['title'][:70], brand=a['brand'],
        skus=', '.join(c['skus'])[:50], fuente=', '.join(c['fuentes']),
        uds=round(a['u']), venta=round(a['v']), neto=round(a['v'] / IVA['ES']),
        pvp=round(pvp, 2), coste=round(c['coste'], 3), fee=round(fee, 3),
        envio=round(envio, 2), envio_sup=c['envio'] is None,
        margen=round(m, 3), pct=round(100 * m / neto, 1) if neto else 0,
        contrib=round(m * a['u']), equilibrio=round(100 * m / pvp, 1) if pvp else 0,
        mercados={k: round(v) for k, v in a['mercados'].items()}))
filas.sort(key=lambda f: -f['contrib'])
huerfanos.sort(key=lambda f: -f['venta'])

# ---------- por marca ----------
M = collections.defaultdict(lambda: dict(venta=0., neto=0., contrib=0., uds=0, n=0,
                                         sin_coste=0., n_sin=0))
for f in filas:
    d = M[f['brand']]; d['venta'] += f['venta']; d['neto'] += f['neto']
    d['contrib'] += f['contrib']; d['uds'] += f['uds']; d['n'] += 1
for h in huerfanos:
    d = M[h['brand']]; d['sin_coste'] += h['venta']; d['n_sin'] += 1
marcas = []
for k, d in sorted(M.items(), key=lambda x: -(x[1]['venta'] + x[1]['sin_coste'])):
    tot = d['venta'] + d['sin_coste']
    marcas.append(dict(marca=k, venta=round(d['venta']), neto=round(d['neto']),
        contrib=round(d['contrib']), uds=d['uds'], n=d['n'],
        pct=round(100 * d['contrib'] / d['neto'], 1) if d['neto'] else None,
        equilibrio=round(100 * d['contrib'] / d['venta'], 1) if d['venta'] else None,
        sin_coste=round(d['sin_coste']), n_sin=d['n_sin'],
        cobertura=round(100 * d['venta'] / tot, 1) if tot else 0))

json.dump(dict(filas=filas, marcas=marcas, huerfanos=huerfanos[:300],
               fee=FEE * 100, fba_supuesto=FBA_SUPUESTO,
               ventana='2026, todos los mercados, base bruta España'),
          open('maestro.json', 'w'), ensure_ascii=False)

if __name__ == '__main__':
    tv = sum(f['venta'] for f in filas) + sum(h['venta'] for h in huerfanos)
    print(f"\nTABLA MAESTRA DE MARGENES · 2026 · {len(ASIN):,} ASIN con venta\n")
    print(f"  con coste : {len(filas):4d} ASIN · {sum(f['venta'] for f in filas):11,.0f} € "
          f"({sum(f['venta'] for f in filas)/tv:.0%})")
    print(f"  sin coste : {len(huerfanos):4d} ASIN · {sum(h['venta'] for h in huerfanos):11,.0f} € "
          f"({sum(h['venta'] for h in huerfanos)/tv:.0%})\n")
    print(f"{'marca':16s}{'venta':>12s}{'cobert':>8s}{'contrib':>11s}{'margen':>8s}{'equil.':>8s}{'sin coste':>12s}")
    for m in marcas:
        pc = f"{m['pct']:.1f}%" if m['pct'] is not None else '—'
        eq = f"{m['equilibrio']:.1f}%" if m['equilibrio'] is not None else '—'
        print(f"{m['marca']:16s}{m['venta']+m['sin_coste']:12,.0f}{m['cobertura']:7.0f}%"
              f"{m['contrib']:11,.0f}{pc:>8s}{eq:>8s}{m['sin_coste']:12,.0f}")
    print(f"\nLOS 10 ASIN SIN COSTE QUE MAS VENDEN")
    for h in huerfanos[:10]:
        print(f"  {h['venta']:9,.0f} €  {h['brand']:12s}{h['skus'][:34]:36s}{h['title'][:40]}")
