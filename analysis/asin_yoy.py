"""YoY por ASIN a ventana identica, con descomposicion del movimiento.
   venta = sesiones x conversion x precio
   Descomposicion secuencial: efecto trafico, efecto conversion, efecto precio."""
import collections, sys
from parse_br import load, parciales_vivos
from brands import brand

def window(meses, parcial=None):
    acc = collections.defaultdict(lambda: dict(ses=0.0, uds=0.0, v=0.0, bbw=0.0,
                                               title='', brand='', n=0, skus=set()))
    for m in meses + ([parcial] if parcial else []):
        # un mes cerrado vive en mensual/, un parcial en parcial/; el parcial solo
        # entra si existe el equivalente del OTRO año con el mismo dia de corte,
        # porque si no se comparan ventanas de distinta longitud (regla 2)
        rows = load(m if '/' in m else f'mensual/{m}.csv', iva='ES')   # neto
        by = collections.defaultdict(list)
        for r in rows: by[r['child']].append(r)
        for c, rs in by.items():
            s = max(r['sessions'] for r in rs)
            a = acc[c]
            a['ses'] += s; a['uds'] += sum(r['units'] for r in rs)
            a['v'] += sum(r['sales'] for r in rs); a['bbw'] += max(r['bb'] for r in rs)*s
            a['title'] = rs[0]['title']; a['brand'] = brand(rs[0]); a['n'] += 1
            a['skus'].update(r['sku'] for r in rs if r['sku'])
    for a in acc.values():
        a['bb']   = a['bbw']/a['ses'] if a['ses'] else 0
        a['conv'] = a['uds']/a['ses'] if a['ses'] else 0
        a['p']    = a['v']/a['uds'] if a['uds'] else 0
    return acc

# --- la ventana se construye con lo que hay, no a mano ---
# Meses cerrados que existen en los DOS años, y despues el parcial mas largo de
# noviembre que tenga pareja exacta. Antes esto estaba fijo a range(1,11) y el
# subtitulo del panel decia "enero-agosto" mientras la tabla era enero-octubre:
# dos sitios que hay que acordarse de tocar, y nadie se acuerda.
import glob, os, re
MESES_ES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
            'septiembre','octubre','noviembre','diciembre']
def cerrados(anio):
    return {int(re.search(r'-(\d{2})\.csv$', f).group(1))
            for f in glob.glob(f'mensual/{anio}-*.csv')}
COMUNES = sorted(cerrados(2025) & cerrados(2026))
# el parcial mas largo de un mes posterior que exista en ambos años
PAR25 = PAR26 = None; PAR_TXT = ''
siguiente = (max(COMUNES) + 1) if COMUNES else 1
for d in range(31, 0, -1):
    a = f'parcial/2025-{siguiente:02d}-{d:02d}.csv'
    b = f'parcial/2026-{siguiente:02d}-{d:02d}.csv'
    if os.path.exists(a) and os.path.exists(b):
        PAR25, PAR26 = a, b
        PAR_TXT = f' + 1-{d} de {MESES_ES[siguiente-1]}'
        break

A = window([f'2025-{m:02d}' for m in COMUNES], PAR25)
B = window([f'2026-{m:02d}' for m in COMUNES], PAR26)
VENTANA = (f'{MESES_ES[COMUNES[0]-1]}–{MESES_ES[COMUNES[-1]-1]}' if COMUNES else '') + PAR_TXT

# --- 2026 hasta hoy, SIN comparacion ---
# El dueño cuenta las unidades de un ASIN en Seller Central y le salen mas que
# en el panel, con razon: la ventana comparable se para en el ultimo corte que
# tiene pareja de 2025, y los dias posteriores quedan fuera. Eso no se arregla
# recortando el rigor de la comparacion, se arregla pudiendo ver las dos cosas.
# Aqui va el acumulado de 2026 con TODOS los parciales cargados. No se compara
# contra nada, y la pestaña lo dice: es nivel, no interanual.
PAR_HOY = parciales_vivos('parcial/2026-*.csv')
HOY_TXT = ''
if PAR_HOY:
    mm = re.search(r'2026-(\d{2})-(\d{2})', os.path.basename(PAR_HOY[-1]))
    HOY_TXT = f' + 1-{int(mm.group(2))} de {MESES_ES[int(mm.group(1))-1]}'
C = window([f'2026-{m:02d}' for m in COMUNES], PAR_HOY[-1] if PAR_HOY else None)
VENTANA_HOY = (f'{MESES_ES[COMUNES[0]-1]}–{MESES_ES[COMUNES[-1]-1]}' if COMUNES else '') + HOY_TXT
Z = dict(ses=0.0, uds=0.0, v=0.0, bb=0.0, conv=0.0, p=0.0, title='', brand='', n=0, skus=set())

def descompon(a, b):
    """Efecto de cada factor sobre el delta de venta, en euros."""
    s0,c0,p0 = a['ses'], a['conv'], a['p']
    s1,c1,p1 = b['ses'], b['conv'], b['p']
    if p0 == 0: p0 = p1
    if p1 == 0: p1 = p0
    e_traf = (s1-s0)*c0*p0
    e_conv = s1*(c1-c0)*p0
    e_prec = s1*c1*(p1-p0)
    return e_traf, e_conv, e_prec

filas = []
for ch in set(A) | set(B):
    a, b = A.get(ch, Z), B.get(ch, Z)
    if max(a['v'], b['v']) < 300: continue
    et, ec, ep = descompon(a, b)
    causa = max([('tráfico',et),('conversión',ec),('precio',ep)], key=lambda x: abs(x[1]))[0]
    if a['v'] == 0: causa = 'ASIN nuevo'
    elif b['v'] == 0: causa = 'ASIN retirado'
    filas.append(dict(ch=ch, title=(b['title'] or a['title']), brand=(b['brand'] or a['brand']),
        sku=', '.join(sorted(a['skus'] | b['skus'])),
        v0=a['v'], v1=b['v'], d=b['v']-a['v'],
        u0=a['uds'], u1=b['uds'], du=b['uds']-a['uds'],
        s0=a['ses'], s1=b['ses'], bb0=a['bb'], bb1=b['bb'],
        c0=100*a['conv'], c1=100*b['conv'], p0=a['p'], p1=b['p'],
        et=et, ec=ec, ep=ep, causa=causa,
        meses0=a['n'], meses1=b['n'],
        # nivel de 2026 hasta hoy: no se compara con 2025, solo informa
        vh=C.get(ch, Z)['v'], uh=C.get(ch, Z)['uds'], sh=C.get(ch, Z)['ses'],
        bbh=C.get(ch, Z)['bb'], ch_=C.get(ch, Z)['conv']*100))

filas.sort(key=lambda f: f['d'])
TOT_D = sum(f['d'] for f in filas)
neg = [f for f in filas if f['d'] < 0]; pos = [f for f in filas if f['d'] > 0]

def tabla(fs, titulo):
    print(f"\n{titulo}\n")
    h = (f"{'Δ EUR':>9}{'2025':>9}{'2026':>9}{'Ses25':>8}{'Ses26':>8}{'BB25':>6}{'BB26':>6}"
         f"{'Cv25':>6}{'Cv26':>6}{'P25':>6}{'P26':>6}  {'Causa':<13}{'SKU':<24} Producto")
    print(h); print('-'*118)
    for f in fs:
        print(f"{f['d']:>+9,.0f}{f['v0']:>9,.0f}{f['v1']:>9,.0f}{f['s0']:>8,.0f}{f['s1']:>8,.0f}"
              f"{f['bb0']:>5.0f}%{f['bb1']:>5.0f}%{f['c0']:>5.1f}%{f['c1']:>5.1f}%"
              f"{f['p0']:>6.1f}{f['p1']:>6.1f}  {f['causa']:<13}{f['sku'][:23]:<24} {f['title'][:42]}")

print(f"ESPANA — {VENTANA} 2025 vs {VENTANA} 2026, {len(filas)} ASINs con >300 EUR en algun periodo")
print(f"Delta neto: {TOT_D:>+,.0f} EUR   |   {len(pos)} suben (+{sum(f['d'] for f in pos):,.0f})"
      f"   |   {len(neg)} bajan ({sum(f['d'] for f in neg):,.0f})")
tabla(filas[:20], "=== LOS 20 QUE MAS VENTA PIERDEN ===")
tabla(filas[-20:][::-1], "=== LOS 20 QUE MAS VENTA GANAN ===")

print("\n=== DE QUE VIENE EL CRECIMIENTO: descomposicion agregada ===\n")
for etiqueta, fs in [('Los que caen', neg), ('Los que suben', pos), ('TOTAL', filas)]:
    t = sum(f['et'] for f in fs); c = sum(f['ec'] for f in fs); p = sum(f['ep'] for f in fs)
    print(f"{etiqueta:<15} trafico {t:>+11,.0f}   conversion {c:>+11,.0f}   precio {p:>+11,.0f}"
          f"   suma {t+c+p:>+11,.0f}")

print("\n=== CAUSA DOMINANTE DE CADA MOVIMIENTO ===\n")
g = collections.defaultdict(lambda: [0,0.0])
for f in filas:
    k = (f['causa'], 'sube' if f['d']>0 else 'baja')
    g[k][0]+=1; g[k][1]+=f['d']
print(f"{'Causa':<15}{'Sentido':<8}{'ASINs':>7}{'Δ EUR':>13}")
for (c,s),(n,v) in sorted(g.items(), key=lambda x:-abs(x[1][1])):
    print(f"{c:<15}{s:<8}{n:>7}{v:>+13,.0f}")

print("\n=== POR MARCA ===\n")
gm = collections.defaultdict(lambda: dict(n=0,d=0.0,et=0.0,ec=0.0,ep=0.0,sube=0,baja=0))
for f in filas:
    a=gm[f['brand']]; a['n']+=1; a['d']+=f['d']; a['et']+=f['et']; a['ec']+=f['ec']; a['ep']+=f['ep']
    a['sube' if f['d']>0 else 'baja']+=1
print(f"{'Marca':<14}{'ASINs':>7}{'suben':>7}{'bajan':>7}{'Δ EUR':>12}{'ef.tráfico':>13}{'ef.conv':>12}{'ef.precio':>12}")
for k,a in sorted(gm.items(), key=lambda x:-x[1]['d']):
    print(f"{k:<14}{a['n']:>7}{a['sube']:>7}{a['baja']:>7}{a['d']:>+12,.0f}"
          f"{a['et']:>+13,.0f}{a['ec']:>+12,.0f}{a['ep']:>+12,.0f}")

import json
json.dump([{k:(round(v,2) if isinstance(v,float) else v)
            for k,v in f.items() if not isinstance(v,set)} for f in filas],
          open('asin_yoy.json','w'), ensure_ascii=False)
print(f"\n-> asin_yoy.json ({len(filas)} ASINs)")

# ---------- Francia: solo cuota (periodos distintos) ----------
def col(f, pais='FR'):
    rows = load(f, iva=pais); by = collections.defaultdict(list); out = {}
    for r in rows: by[r['child']].append(r)
    for c, rs in by.items():
        s = max(r['sessions'] for r in rs); u = sum(r['units'] for r in rs)
        out[c] = dict(title=rs[0]['title'], brand=brand(rs[0]), ses=s, uds=u,
                      skus={r['sku'] for r in rs if r['sku']},
                      v=sum(r['sales'] for r in rs), bb=max(r['bb'] for r in rs),
                      conv=100*u/s if s else 0)
    return out
FA, FB = col('fr/br_fr_2025.csv'), col('fr/br_fr_2026ytd.csv')
TA, TB = sum(x['v'] for x in FA.values()), sum(x['v'] for x in FB.values())
SA, SB = sum(x['ses'] for x in FA.values()), sum(x['ses'] for x in FB.values())
ZF = dict(title='', brand='', ses=0, uds=0, v=0, bb=0, conv=0, skus=set())
fr = []
for ch in set(FA) | set(FB):
    a, b = FA.get(ch, ZF), FB.get(ch, ZF)
    pa, pb = 100*a['v']/TA, 100*b['v']/TB
    qa, qb = 100*a['ses']/SA, 100*b['ses']/SB
    if max(a['v'], b['v']) < 300: continue
    fr.append(dict(ch=ch, title=(b['title'] or a['title']), brand=(b['brand'] or a['brand']),
        sku=', '.join(sorted(a['skus'] | b['skus'])),
        cuota0=round(pa,2), cuota1=round(pb,2), d=round(pb-pa,2),
        qses0=round(qa,2), qses1=round(qb,2), dses=round(qb-qa,2),
        v0=round(a['v']), v1=round(b['v']), s0=round(a['ses']), s1=round(b['ses']),
        u0=round(a['uds']), u1=round(b['uds']), du=round(b['uds']-a['uds']),
        bb0=round(a['bb'],1), bb1=round(b['bb'],1), c0=round(a['conv'],2), c1=round(b['conv'],2)))
fr.sort(key=lambda f: f['d'])
json.dump(fr, open('asin_yoy_fr.json','w'), ensure_ascii=False)

# La ventana se emite como dato, no se escribe a mano en la plantilla. El
# subtitulo del panel decia "enero-agosto" mientras la tabla era enero-octubre
# porque eran dos sitios distintos y solo se actualizaba uno.
json.dump(dict(ventana=VENTANA, ventana_hoy=VENTANA_HOY, meses=COMUNES,
               parcial=PAR_TXT.strip(' +') or None, n=len(filas)),
          open('asin_yoy_meta.json','w'), ensure_ascii=False)
print(f"ventana: {VENTANA}  ({len(filas)} ASIN)")

print(f"\n\nFRANCIA — cuota de la venta del pais (2025 completo vs 2026 YTD), {len(fr)} ASINs")
print("Los euros no son comparables (12m vs 8m); la cuota si.\n")
h=f"{'Δcuota':>8}{'%25':>7}{'%26':>7}{'Δ%ses':>8}{'Ses25':>8}{'Ses26':>8}{'BB25':>6}{'BB26':>6}{'Cv25':>6}{'Cv26':>6}  {'SKU':<24} Producto"
print("=== LOS 12 QUE MAS CUOTA PIERDEN ===\n"); print(h); print('-'*112)
for f in fr[:12]:
    print(f"{f['d']:>+7.1f}p{f['cuota0']:>6.1f}%{f['cuota1']:>6.1f}%{f['dses']:>+7.1f}p"
          f"{f['s0']:>8,.0f}{f['s1']:>8,.0f}{f['bb0']:>5.0f}%{f['bb1']:>5.0f}%"
          f"{f['c0']:>5.1f}%{f['c1']:>5.1f}%  {f['sku'][:23]:<24} {f['title'][:44]}")
print("\n=== LOS 12 QUE MAS CUOTA GANAN ===\n"); print(h); print('-'*112)
for f in fr[-12:][::-1]:
    print(f"{f['d']:>+7.1f}p{f['cuota0']:>6.1f}%{f['cuota1']:>6.1f}%{f['dses']:>+7.1f}p"
          f"{f['s0']:>8,.0f}{f['s1']:>8,.0f}{f['bb0']:>5.0f}%{f['bb1']:>5.0f}%"
          f"{f['c0']:>5.1f}%{f['c1']:>5.1f}%  {f['sku'][:23]:<24} {f['title'][:44]}")
