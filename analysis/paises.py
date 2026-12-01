#!/usr/bin/env python3
"""Una pestaña por mercado: serie mensual propia e interanual en ventana identica.

   La pidio el dueño "para mayor control nuestro", y hacia falta: hasta ahora
   cada mercado exterior entraba como un bloque de 8 o de 20 meses, sin forma
   de ver su estacionalidad ni de compararlo consigo mismo. Eso me llevo a
   decir que Francia caia un 10% comparando diez meses SIN el pico contra doce
   CON el, y despues a suponer un +14% aplicandole la estacionalidad española.
   Las dos cifras eran basura. Con los meses sueltos sale -3,3%, medido.

   Y se ve por que no valia extrapolar: noviembre y diciembre son el 34,2% del
   año en España y solo el 22,4% en Francia. Cada mercado tiene su forma.

   Nuevos mercados: basta con dejar los CSV en it/mensual/, de/mensual/, etc.
   No hay nada que tocar aqui.
"""
import collections, glob, json, os, re
from parse_br import load
from brands import herencia, marca_de

MESES_ES = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']
# carpeta -> (nombre, codigo de IVA)
MERCADOS = [('mensual', 'España', 'ES'), ('fr/mensual', 'Francia', 'FR'),
            ('it/mensual', 'Italia', 'IT'), ('de/mensual', 'Alemania', 'DE'),
            ('nl/mensual', 'Países Bajos', 'NL')]

HER = herencia([r for f in sorted(glob.glob('mensual/*.csv')) for r in load(f)])

def mes_de(f):
    m = re.search(r'(\d{4})-(\d{2})', os.path.basename(f))
    return f'{m.group(1)}-{m.group(2)}' if m else None

def serie(carpeta, iva):
    """mes -> agregados. Las sesiones se toman con max() por ASIN hijo (regla 5)."""
    out = {}
    for f in sorted(glob.glob(f'{carpeta}/*.csv')):
        m = mes_de(f)
        if not m or len(os.path.basename(f)) > 15:   # salta parciales AAAA-MM-DD
            continue
        por = collections.defaultdict(list)
        for r in load(f, iva=iva): por[r['child']].append(r)
        v = u = s = 0.0; bbw = 0.0
        marcas = collections.Counter()
        for c, rs in por.items():
            ses = max(x['sessions'] for x in rs)
            v += sum(x['sales'] for x in rs); u += sum(x['units'] for x in rs)
            s += ses; bbw += max(x['bb'] for x in rs) * ses
            marcas[marca_de(rs[0], HER)] += sum(x['sales'] for x in rs)
        out[m] = dict(v=round(v, 2), u=round(u), ses=round(s),
                      bb=round(bbw/s, 1) if s else 0,
                      conv=round(100*u/s, 2) if s else 0,
                      ticket=round(v/u, 2) if u else 0,
                      asins=len(por),
                      mix={k: round(100*x/v, 1) for k, x in marcas.most_common(6)} if v else {})
    return out

paises = []
for carpeta, nombre, iva in MERCADOS:
    S = serie(carpeta, iva)
    if not S: continue
    meses = sorted(S)
    anios = sorted({m[:4] for m in meses})
    # ventana identica: los meses que existen en TODOS los años cargados
    comunes = sorted({m[5:] for m in meses if m.startswith(anios[-1])} &
                     {m[5:] for m in meses if m.startswith(anios[0])}) if len(anios) > 1 else []
    comp = None
    if comunes:
        a0, a1 = anios[0], anios[-1]
        v0 = sum(S[f'{a0}-{mm}']['v'] for mm in comunes)
        v1 = sum(S[f'{a1}-{mm}']['v'] for mm in comunes)
        u0 = sum(S[f'{a0}-{mm}']['u'] for mm in comunes)
        u1 = sum(S[f'{a1}-{mm}']['u'] for mm in comunes)
        comp = dict(a0=a0, a1=a1, v0=round(v0), v1=round(v1),
                    pct=round(100*(v1/v0-1), 1) if v0 else None,
                    u0=round(u0), u1=round(u1),
                    upct=round(100*(u1/u0-1), 1) if u0 else None,
                    ventana=f"{MESES_ES[int(comunes[0])-1]}–{MESES_ES[int(comunes[-1])-1]}",
                    n=len(comunes))
    # cuanto pesa el pico en este mercado: no es igual en todos
    pico = None
    cerrado = [a for a in anios if len([m for m in meses if m.startswith(a)]) == 12]
    if cerrado:
        a = cerrado[-1]
        tot = sum(S[m]['v'] for m in meses if m.startswith(a))
        nd = S.get(f'{a}-11', {}).get('v', 0) + S.get(f'{a}-12', {}).get('v', 0)
        pico = dict(anio=a, pct=round(100*nd/tot, 1) if tot else 0, v=round(nd), total=round(tot))
    paises.append(dict(pais=nombre, meses=meses, serie=S, anios=anios,
                       comp=comp, pico=pico,
                       vmes=round(sum(S[m]['v'] for m in meses)/len(meses))))
paises.sort(key=lambda p: -p['vmes'])
json.dump(paises, open('paises.json', 'w'), ensure_ascii=False)

if __name__ == '__main__':
    for p in paises:
        print(f"\n=== {p['pais'].upper()} · {len(p['meses'])} meses cargados ===")
        if p['pico']:
            print(f"  nov+dic de {p['pico']['anio']} = {p['pico']['pct']}% del año "
                  f"({p['pico']['v']:,.0f} € de {p['pico']['total']:,.0f})")
        if p['comp']:
            c = p['comp']
            print(f"  {c['ventana']} {c['a0']} -> {c['a1']}: {c['v0']:,.0f} € -> {c['v1']:,.0f} € "
                  f"({c['pct']:+.1f}%) · uds {c['upct']:+.1f}%")
        else:
            print("  sin interanual: falta el mismo mes del otro año")
        print(f"  {'mes':9s}{'venta':>10s}{'uds':>7s}{'ses':>9s}{'conv':>7s}{'BB':>6s}{'ticket':>8s}")
        for m in p['meses'][-14:]:
            x = p['serie'][m]
            print(f"  {m:9s}{x['v']:10,.0f}{x['u']:7,.0f}{x['ses']:9,.0f}{x['conv']:6.1f}%{x['bb']:5.0f}%{x['ticket']:8.2f}")
