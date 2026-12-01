"""Cruza el Inventory Planning Forecast de FBA con la velocidad de venta real.
   OJO: el forecast NO trae stock disponible ni en transito, asi que esto es la
   MITAD de una recomendacion de reposicion: cubre la demanda, no la cobertura."""
import openpyxl, collections, json, warnings
from parse_br import load, parciales_vivos
from brands import brand
warnings.filterwarnings('ignore')

wb = openpyxl.load_workbook('inv/forecast_fba.xlsx', read_only=True, data_only=True)
ws = wb['Inventory Planning Forecast']
raw = list(ws.iter_rows(values_only=True))
semanas = [str(c).replace('\n', ' ').split('(')[1].split('-')[0] for c in raw[0][4:30]]
F = {}
for r in raw[1:]:
    F.setdefault(r[0], {})[r[2]] = [float(x or 0) for x in r[4:30]]

def porasin(f):
    rr = load(f, iva='ES'); by = collections.defaultdict(list); out = {}
    for r in rr: by[r['child']].append(r)
    for c, rs in by.items():
        out[c] = dict(title=rs[0]['title'], brand=brand(rs[0]),
                      sku=', '.join(sorted({r['sku'] for r in rs if r['sku']})),
                      v=sum(r['sales'] for r in rs), u=sum(r['units'] for r in rs))
    return out

# Las ventanas de velocidad salen de lo que hay cargado, no escritas a mano.
# Estaban fijas en 'sep 1-22', 'agosto' y 'jul+ago+sep', apuntando ademas a un
# export de septiembre: en plena campaña de Q4 la reposicion se calculaba con
# la velocidad del verano, que en jamoneros es cuatro veces menor. Un fichero
# nuevo tiene que entrar aqui sin que nadie se acuerde de tocar el script.
import glob, os, re, datetime
MESES_ES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
            'septiembre','octubre','noviembre','diciembre']
CERRADOS = sorted(glob.glob('mensual/2026-*.csv'))
PARCIALES = parciales_vivos('parcial/2026-*.csv')

def acum(ficheros):
    a = collections.defaultdict(lambda: dict(u=0.0, v=0.0, title='', brand='', sku=''))
    for f in ficheros:
        for c, x in porasin(f).items():
            d = a[c]; d['u'] += x['u']; d['v'] += x['v']
            d['title'] = d['title'] or x['title']; d['brand'] = d['brand'] or x['brand']
            if x['sku']: d['sku'] = x['sku']
    return a

# YTD = todos los meses cerrados + el parcial mas reciente
YTD = acum(CERRADOS + PARCIALES[-1:])

def dias_de(f):
    b = os.path.basename(f)
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})\.csv$', b)
    if m: return int(m.group(3))                       # parcial: dias transcurridos
    y, mm = int(b[:4]), int(b[5:7])
    return [31,28,31,30,31,30,31,31,30,31,30,31][mm-1]

def etiqueta(f):
    b = os.path.basename(f)
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})\.csv$', b)
    if m: return f'1-{int(m.group(3))} {MESES_ES[int(m.group(2))-1][:3]}'
    return MESES_ES[int(b[5:7])-1]

# Tres ventanas, de la mas reciente a la mas larga: lo que hay en curso, el
# ultimo mes cerrado, y los tres ultimos meses cerrados.
V1 = PARCIALES[-1:] or CERRADOS[-1:]      # mes en curso (o el ultimo cerrado)
V2 = CERRADOS[-1:]                        # ultimo mes cerrado
V3 = CERRADOS[-3:]                        # tres ultimos cerrados
VENT = [(etiqueta(V1[0]), sum(dias_de(f) for f in V1)),
        (etiqueta(V2[0]), sum(dias_de(f) for f in V2)),
        ('+'.join(etiqueta(f)[:3] for f in V3), sum(dias_de(f) for f in V3))]
A1, A2, A3 = acum(V1), acum(V2), acum(V3)
D1, D2, D3 = (sum(dias_de(f) for f in V) for V in (V1, V2, V3))
filas = []
for a, d in F.items():
    y = YTD.get(a); 
    if not y: y = dict(title='(sin ventas en 2026)', brand='?', sku='', u=0, v=0)
    vel = {VENT[0][0]: A1[a]['u']/D1, VENT[1][0]: A2[a]['u']/D2, VENT[2][0]: A3[a]['u']/D3}
    mean, p90 = d.get('MEAN', [0]*26), d.get('P90', [0]*26)
    filas.append(dict(asin=a, title=y['title'], brand=y['brand'], sku=y['sku'],
        u2026=round(y['u']), v2026=round(y['v']),
        vsep=round(vel[VENT[0][0]], 2), vago=round(vel[VENT[1][0]], 2),
        v84=round(vel[VENT[2][0]], 2),
        m4=round(sum(mean[:4])), m8=round(sum(mean[:8])), m13=round(sum(mean[:13])),
        p4=round(sum(p90[:4])), p8=round(sum(p90[:8])), p13=round(sum(p90[:13])),
        mean=[round(x) for x in mean[:13]], p90=[round(x) for x in p90[:13]],
        # cuanto se desvia el forecast de Amazon de tu propia velocidad reciente
        ratio=round((sum(mean[:4])/4/7) / vel[VENT[0][0]], 2) if vel[VENT[0][0]] > 0.01 else None))
filas.sort(key=lambda f: -f['m13'])

tot = dict(
    asins=len(filas),
    asins_catalogo=len(YTD),
    v_cubierta=round(sum(YTD[a]['v'] for a in F if a in YTD)),
    v_total=round(sum(x['v'] for x in YTD.values())),
    u_cubierta=round(sum(YTD[a]['u'] for a in F if a in YTD)),
    u_total=round(sum(x['u'] for x in YTD.values())),
    semanas=semanas[:13],
    ventanas=[v[0] for v in VENT], dias=[v[1] for v in VENT],
    fuente=os.path.basename(V1[0]),
    mean=[round(sum(F[a]['MEAN'][i] for a in F)) for i in range(13)],
    p90=[round(sum(F[a]['P90'][i] for a in F)) for i in range(13)],
    creado=raw[1][3])
json.dump(dict(resumen=tot, filas=filas), open('inventario.json', 'w'), ensure_ascii=False)

print(f"Forecast FBA creado {tot['creado']} | {tot['asins']} ASINs de {tot['asins_catalogo']} del catalogo")
print(f"Cubre {100*tot['v_cubierta']/tot['v_total']:.1f}% de la venta y "
      f"{100*tot['u_cubierta']/tot['u_total']:.1f}% de las unidades\n")
print("DEMANDA PREVISTA POR SEMANA (unidades, los 157 ASINs FBA)")
print(f"{'Semana':<12}{'MEAN':>8}{'P90':>8}{'P90/MEAN':>10}")
for i, s in enumerate(tot['semanas']):
    print(f"{s:<12}{tot['mean'][i]:>8,}{tot['p90'][i]:>8,}{tot['p90'][i]/max(tot['mean'][i],1):>9.1f}x")
print(f"{'13 semanas':<12}{sum(tot['mean']):>8,}{sum(tot['p90']):>8,}")

print("\nDONDE EL FORECAST DE AMAZON NO CUADRA CON TU VELOCIDAD REAL")
print("(ratio = uds/dia que prevé Amazon ÷ uds/dia reales de sep 1-22)\n")
print(f"{'ratio':>7}{'v.sep/dia':>10}{'prev/dia':>10}{'MEAN 13s':>10}  {'SKU':<24} Producto")
cand = [f for f in filas if f['ratio'] and f['u2026'] > 100]
for f in sorted(cand, key=lambda f: -f['ratio'])[:8]:
    print(f"{f['ratio']:>6.1f}x{f['vsep']:>10.2f}{f['m4']/28:>10.2f}{f['m13']:>10,}  {f['sku'][:23]:<24} {f['title'][:38]}")
print('  ...')
for f in sorted(cand, key=lambda f: f['ratio'])[:6]:
    print(f"{f['ratio']:>6.1f}x{f['vsep']:>10.2f}{f['m4']/28:>10.2f}{f['m13']:>10,}  {f['sku'][:23]:<24} {f['title'][:38]}")
