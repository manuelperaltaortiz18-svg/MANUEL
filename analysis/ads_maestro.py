#!/usr/bin/env python3
"""Pestaña de Publicidad, alimentada desde el informe maestro semanal.

   Sustituye al ads_summary.json que estaba hecho a mano y que ningun script
   sabia reconstruir: su ventana se habia quedado congelada en el 15 de octubre
   para el gasto y el 30 de septiembre para las ventas, asi que el panel
   publicaba numeros que no se podian volver a calcular. Era la deuda mas
   peligrosa del repo y esta anotada como tal en CLAUDE.md.

   Lee el maestro mas reciente de ads/maestro/ y lo cruza con la venta del
   mismo mes. Dos decisiones que no son obvias:

   - VA EN BRUTO, con IVA. Es la excepcion deliberada de la regla 1: el ACOS y
     el TACOS tienen que cuadrar con la consola de Amazon Ads y con lo que
     maneja la agencia. Si se netea, no cuadra con nada de lo que ellos ven.
   - SE LIMITA A ESPAÑA, porque la venta contra la que se compara es la del
     Business Report de España. Mezclar gasto de cinco mercados con venta de
     uno daria un TACOS inventado.
"""
import collections, csv, glob, json, os, re, sys
from parse_br import load
from brands import herencia, marca_de

f = lambda s: float(s) if (s or '').strip() else 0.0

MAESTRO = sorted(glob.glob('ads/maestro/*.csv'))
if not MAESTRO:
    sys.exit('no hay ningun informe maestro en ads/maestro/')

def _mes_de_ads(p):
    """El mes que cubre un informe maestro, leido de su columna Mes."""
    for r in csv.DictReader(open(p, encoding='utf-8-sig')):
        if r.get('Mes'): return int(r['Mes'])
    return None

def _hay_venta(mes):
    return bool(mes and (os.path.exists(f'mensual/2026-{mes:02d}.csv')
                         or glob.glob(f'parcial/2026-{mes:02d}-*.csv')))

# Se usa el informe mas reciente QUE TENGA venta con la que cruzarse. El gasto
# de un mes sin Business Report no se puede convertir en TACOS, y poner la
# pestaña a cero por eso seria peor que dejarla en el ultimo mes completo: el
# ACOS sigue siendo valido pero el peso sobre el negocio, no.
ULT = None
PENDIENTE = None
for p_ in reversed(MAESTRO):
    m_ = _mes_de_ads(p_)
    if _hay_venta(m_):
        ULT = p_; break
    if PENDIENTE is None: PENDIENTE = (os.path.basename(p_), m_)
if ULT is None: ULT = MAESTRO[-1]

# marca del informe de ads -> grupo del panel
GRUPO = {'ARCOS':'Arcos', 'CUPERINOX':'Cuperinox', 'HENDI':'Hendi',
         'VINFERMATON':'Vinfer (grupo)', 'WINS':'Vinfer (grupo)', 'VINFER':'Vinfer (grupo)',
         'BIOLEAF':'Vinfer (grupo)', 'VINCARE':'Vinfer (grupo)'}
# rango de margen por grupo, el mismo que usa el resto del panel
MARGEN = {'Arcos':(15,25), 'Cuperinox':(25,35), 'Hendi':(20,35),
          'Vinfer (grupo)':(15,25), 'Otros':(15,25)}

A = collections.defaultdict(lambda: dict(g=0., act=0., pau=0., vta=0., cl=0))
MESES = set()
for r in csv.DictReader(open(ULT, encoding='utf-8-sig')):
    if r.get('País del producto anunciado-Advertised product marketplace') not in ('AMAZON_ES', None, ''):
        continue
    MESES.add(r.get('Mes', ''))
    k = GRUPO.get((r['Marca del producto anunciado'] or '').upper(), 'Otros')
    d = A[k]
    c = f(r['Coste total'])
    d['g'] += c; d['vta'] += f(r['Ventas']); d['cl'] += int(f(r['Clics']))
    if r['Estado de entrega de la campaña'] == 'PAUSED': d['pau'] += c
    else: d['act'] += c

# --- venta del mismo mes, BRUTA, España ---
MES = sorted(MESES)[-1] if MESES else None
ANIO = 2026
HER = herencia([r for ff in sorted(glob.glob('mensual/*.csv')) for r in load(ff)])

def venta_mes(mes):
    """El mes cerrado si existe; si no, el parcial mas reciente de ese mes."""
    cer = f'mensual/{ANIO}-{int(mes):02d}.csv'
    if os.path.exists(cer): return cer, None
    par = sorted(glob.glob(f'parcial/{ANIO}-{int(mes):02d}-*.csv'))
    return (par[-1], int(re.search(r'-(\d{2})\.csv$', par[-1]).group(1))) if par else (None, None)

FUENTE, DIA = venta_mes(MES)
V = collections.defaultdict(float)
if FUENTE:
    for r in load(FUENTE):                       # BRUTO: sin iva=, es la excepcion
        b = marca_de(r, HER)
        V[GRUPO.get(b.upper(), 'Otros' if b not in ('Arcos','Cuperinox','Hendi') else b)] += r['sales']

rows = []
for k in sorted(set(A) | set(V), key=lambda x: -V.get(x, 0)):
    d = A.get(k, dict(g=0., act=0., pau=0., vta=0., cl=0))
    v = V.get(k, 0.0)
    lo, hi = MARGEN.get(k, (15, 25))
    rows.append(dict(marca=k, v=round(v), gasto=round(d['g']), gasto_bruto=round(d['g']),
        activo=round(d['act']), pausa=round(d['pau']), sin_pptto=0,
        pct_activo=round(100*d['act']/d['g']) if d['g'] else 0,
        vta=round(d['vta']), clics=d['cl'],
        cob=round(100*d['vta']/v) if v else 0,
        acos=round(100*d['g']/d['vta'], 1) if d['vta'] else 0,
        tacos=round(100*d['g']/v, 2) if v else 0,
        tacos_act=round(100*d['act']/v, 2) if v else 0,
        lo=lo, hi=hi,
        neto=round(v*lo/100 - d['g']), neto_act=round(v*lo/100 - d['act'])))

MESES_ES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
            'septiembre','octubre','noviembre','diciembre']
nm = MESES_ES[int(MES)-1] if MES else '?'
periodo = (f"{nm} de {ANIO}" + (f", días 1 a {DIA}" if DIA else ", mes cerrado")
           + " · España · cifras BRUTAS, con IVA")
MESES_ES2 = MESES_ES if 'MESES_ES' in dir() else None
json.dump(dict(periodo=periodo,
               pendiente=(dict(fichero=PENDIENTE[0], mes=PENDIENTE[1]) if PENDIENTE else None),
               nota=('En bruto a proposito, para que el ACOS cuadre con la consola de Amazon Ads. '
                     'Gasto y venta cubren la misma ventana y el mismo mercado.'),
               fuente=os.path.basename(ULT), venta_de=os.path.basename(FUENTE) if FUENTE else None,
               rows=rows),
          open('ads_summary.json','w'), ensure_ascii=False)

if __name__ == '__main__':
    print(f"PUBLICIDAD · {periodo}")
    print(f"  ads: {os.path.basename(ULT)}   venta: {os.path.basename(FUENTE) if FUENTE else '—'}\n")
    print(f"{'marca':16s}{'venta':>11s}{'gasto':>9s}{'vivo':>9s}{'pausa':>8s}"
          f"{'atribuida':>11s}{'ACOS':>7s}{'TACOS':>7s}{'margen-ads':>12s}")
    for r in rows:
        print(f"{r['marca']:16s}{r['v']:11,.0f}{r['gasto']:9,.0f}{r['activo']:9,.0f}{r['pausa']:8,.0f}"
              f"{r['vta']:11,.0f}{r['acos']:6.1f}%{r['tacos']:6.2f}%{r['neto_act']:12,.0f}")
    tg = sum(r['gasto'] for r in rows); tv = sum(r['v'] for r in rows)
    print(f"{'TOTAL':16s}{tv:11,.0f}{tg:9,.0f}" + ' '*28 + f"{100*tg/tv if tv else 0:6.2f}%")
