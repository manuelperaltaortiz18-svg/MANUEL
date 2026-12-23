import csv, re, os, collections, sys
sys.path.insert(0,'/home/user/MANUEL/analysis')
import parse_br, brands
os.chdir('/home/user/MANUEL/analysis')

GRUPO = {'Vinfermaton','Wins','Bioleaf','Vincare','Vinfer','Maton'}
VINRE = re.compile(r'VINFERMAT|VINFER|WINS|BIOLEAF|VINCARE|MATON', re.I)

def marcas(path):
    rows = parse_br.load(path)
    her = brands.herencia(rows)
    out = []
    for r in rows:
        m = brands.brand({'title': r['title'], 'sku': r.get('sku') or ''})
        if m == 'Sin marca':
            m = her.get(r['child'], 'Sin marca')
        out.append((m, r))
    return out

# ---------- VENTAS ----------
VENTAS = [('2026-10','mensual/2026-10.csv','octubre completo'),
          ('2026-11','mensual/2026-11.csv','noviembre completo'),
          ('2026-12','parcial/2026-12-20.csv','diciembre, dias 1-20')]
filas_v = []
for mes, path, nota in VENTAS:
    agg = collections.defaultdict(lambda: [0.0,0,0])
    for m, r in marcas(path):
        if m in GRUPO:
            a = agg[m]
            a[0] += r['sales']; a[1] += int(r['units']); a[2] += 1
    for m in sorted(agg):
        v,u,n = agg[m]
        filas_v.append([mes, nota, m, f'{v:.2f}', f'{v/1.21:.2f}', u, n,
                        f'{v/u:.2f}' if u else ''])

# ---------- PUBLICIDAD ----------
def anum(x):
    x = (x or '').strip()
    return float(x.replace(',','')) if x else 0.0

ADS = [('2026-11','ads/maestro/ADS_2026-11_hasta_29.csv','noviembre, dias 1-29'),
       ('2026-12','ads/maestro/ADS_2026-12_hasta_13.csv','diciembre, dias 1-13')]
filas_a = []
for mes, path, nota in ADS:
    agg = collections.defaultdict(lambda: [0.0,0,0,0.0,0,0.0])
    for x in csv.DictReader(open(path, encoding='utf-8-sig')):
        marca = (x['Marca del producto anunciado'] or '')
        camp  = (x['Nombre de la campaña'] or '')
        if not VINRE.search(marca + ' ' + camp): continue
        k = marca.title() if marca else 'Sin marca en el informe'
        a = agg[k]
        a[0] += anum(x['Coste total']); a[1] += int(anum(x['Impresiones']))
        a[2] += int(anum(x['Clics']));  a[3] += anum(x['Ventas'])
        a[4] += int(anum(x['Unidades vendidas'])); a[5] += anum(x['Compras'])
    for k in sorted(agg):
        c,i,cl,v,u,p = agg[k]
        filas_a.append([mes, nota, k, f'{c:.2f}', i, cl, f'{v:.2f}', u, int(p),
                        f'{100*c/v:.1f}' if v else '', f'{c/cl:.3f}' if cl else ''])

out = '/home/user/MANUEL/analysis/VINFER_AUDITORIA_2026-12-21.csv'
with open(out,'w',newline='',encoding='utf-8-sig') as f:
    w = csv.writer(f, delimiter=';')
    w.writerow(['VENTAS · Amazon España · marcas del grupo Vinfer'])
    w.writerow(['Mes','Ventana','Marca','Venta con IVA','Venta neta','Unidades','Referencias con venta','Ticket medio con IVA'])
    for r in filas_v: w.writerow(r)
    tot = collections.defaultdict(lambda:[0.0,0])
    for r in filas_v:
        tot[r[0]][0] += float(r[3]); tot[r[0]][1] += int(r[5])
    for mes in sorted(tot):
        v,u = tot[mes]
        w.writerow([mes,'','TOTAL GRUPO',f'{v:.2f}',f'{v/1.21:.2f}',u,'',f'{v/u:.2f}' if u else ''])
    w.writerow([])
    w.writerow(['PUBLICIDAD · Amazon Ads · importes BRUTOS, como en la consola'])
    w.writerow(['Mes','Ventana','Marca','Coste','Impresiones','Clics','Ventas atribuidas','Unidades','Pedidos','ACOS %','CPC'])
    for r in filas_a: w.writerow(r)
    tota = collections.defaultdict(lambda:[0.0,0.0,0])
    for r in filas_a:
        tota[r[0]][0] += float(r[3]); tota[r[0]][1] += float(r[6]); tota[r[0]][2] += int(r[5])
    for mes in sorted(tota):
        c,v,cl = tota[mes]
        w.writerow([mes,'','TOTAL GRUPO',f'{c:.2f}','',cl,f'{v:.2f}','','',f'{100*c/v:.1f}' if v else '',''])
    w.writerow([])
    w.writerow(['NOTAS'])
    for n in [
      'Ventas: Business Report de Seller Central, Amazon España. Amazon reporta con IVA; la columna neta aplica el 21 %.',
      'Diciembre de ventas llega al día 20 incluido: es el último parcial cargado. NO es el mes cerrado.',
      'Publicidad: informe maestro de Amazon Ads, importes brutos para que el ACOS cuadre con la consola.',
      'Noviembre de publicidad llega al día 29; diciembre al día 13. No hay más descargado.',
      'OCTUBRE DE PUBLICIDAD NO ESTÁ. El único fichero mensual del año que cubre octubre no trae la marca del producto anunciado, solo el nombre de campaña, y eso capta el 51 % del gasto real de Vinfer (contrastado en noviembre: 88,14 € de 173,00 €). Se necesita el informe maestro del mes 10.',
      'ACOS = coste entre ventas atribuidas, ambos brutos.',
      'El desglose de publicidad usa el campo Marca del producto anunciado de Amazon, que no coincide marca a marca con nuestra clasificacion de ventas (Wins, por ejemplo, se anuncia dentro de campanas etiquetadas como Vinfermaton). Comparar publicidad contra ventas SOLO a nivel de grupo.',
      'Las ventas atribuidas a publicidad son un subconjunto de la venta total, no se suman a ella.']:
        w.writerow([n])
print(out)
for r in filas_v: print(r)
print('---')
for r in filas_a: print(r)
