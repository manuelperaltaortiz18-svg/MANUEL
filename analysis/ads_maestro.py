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
# El informe de ads y el Business Report casi nunca cortan el mismo dia. Si no
# coinciden hay que DECIRLO: con mas dias de venta que de gasto el TACOS sale
# bajo, y la nota que decia "misma ventana" paso a ser falsa en cuanto llego el
# parcial del dia 9 contra un maestro del dia 6.
_mads = re.search(r'hasta_(\d+)', os.path.basename(ULT))
DIA_ADS = int(_mads.group(1)) if _mads else None
DESCUADRE = (DIA_ADS is not None and DIA is not None and DIA_ADS != DIA)
periodo = (f"{nm} de {ANIO}"
           + (f", gasto días 1 a {DIA_ADS} y venta días 1 a {DIA}" if DESCUADRE
              else (f", días 1 a {DIA}" if DIA else ", mes cerrado"))
           + " · España · cifras BRUTAS, con IVA")
NOTA = ('En bruto a proposito, para que el ACOS cuadre con la consola de Amazon Ads. '
        + (f'OJO: el gasto llega al dia {DIA_ADS} y la venta al dia {DIA}, asi que el '
           f'TACOS esta SUBESTIMADO ({DIA-DIA_ADS} dia(s) de venta sin su gasto). El ACOS '
           'si es valido: gasto y venta atribuida salen del mismo informe.'
           if DESCUADRE and DIA > DIA_ADS else
           (f'OJO: el gasto llega al dia {DIA_ADS} y la venta solo al dia {DIA}: el TACOS '
            'esta SOBREESTIMADO.' if DESCUADRE else
            'Gasto y venta cubren la misma ventana y el mismo mercado.')))
MESES_ES2 = MESES_ES if 'MESES_ES' in dir() else None

# --- referencia del mismo mes del ano anterior ----------------------------
# El informe maestro solo existe desde noviembre de 2026, asi que no hay con
# que comparar el mes en curso. Lo que si hay es el informe de producto
# anunciado de 2025 en dos ventanas (ene-20oct y ano completo): la resta da el
# gasto MEDIDO del tramo 21oct-31dic por marca. De ahi a un mes concreto hay
# que repartir, y se reparte por venta bruta del tramo. Es una inferencia, no
# un dato: se apoya en que el ACOS del tramo es estable (12,2% Cuperinox).
# El dato directo exigiria el mismo informe con el desglose mensual marcado.
REF_FULL = 'ads/terminos/producto_anunciado_2025_full.csv'
REF_W    = 'ads/terminos/producto_anunciado_2025.csv'
MARCA_REF = {'BIOLEAF': 'Vinfer', 'VINFERMATON': 'Vinfer', 'VINFER': 'Vinfer',
             'VINCARE': 'Vinfer', 'WINS': 'Vinfer', 'ARCOS': 'Arcos',
             'CUPERINOX': 'Cuperinox', 'HENDI': 'Hendi'}
LARGO_M = [31,28,31,30,31,30,31,31,30,31,30,31]

def _gasto_ref(path):
    g = collections.Counter()
    if not os.path.exists(path): return None
    for x in csv.DictReader(open(path, encoding='utf-8-sig')):
        m = MARCA_REF.get((x['Marca del producto anunciado'] or '').upper())
        if m:
            try: g[m] += float(x['Coste total'] or 0)
            except ValueError: pass
    return g

REF25 = None
_fu, _w = _gasto_ref(REF_FULL), _gasto_ref(REF_W)
_MESN = int(str(MES).strip()[:2].rstrip('-')) if MES else None
if _fu and _w and _MESN in (11, 12):      # el tramo medido solo cubre 21oct-31dic
    def _vb(path):
        g = collections.Counter()
        if not os.path.exists(path): return g
        for r in load(path):              # BRUTO, como todo lo de publicidad
            g[marca_de(r, HER)] += r['sales']
        return g
    _oct, _nov, _dic = _vb('mensual/2025-10.csv'), _vb('mensual/2025-11.csv'), _vb('mensual/2025-12.csv')
    _mesv = {11: _nov, 12: _dic}[_MESN]
    _dias = LARGO_M[_MESN-1]
    filas_ref = []
    for m in ('Cuperinox', 'Arcos', 'Hendi', 'Vinfer'):
        gt = _fu[m] - _w[m]
        tramo = _oct[m]*11/31 + _nov[m] + _dic[m]
        if tramo <= 0: continue
        vm = _mesv[m]
        gm = gt * vm / tramo
        filas_ref.append(dict(marca=m, gasto_tramo=round(gt, 2), gasto=round(gm, 2),
                              dia=round(gm/_dias, 2), v=round(vm, 2),
                              tacos=round(100*gm/vm, 2) if vm else None))
    REF25 = dict(anio=2025, mes=_MESN, dias=_dias,
                 ventana='21 oct – 31 dic 2025 medido, repartido al mes por venta bruta',
                 filas=filas_ref)

json.dump(dict(periodo=periodo,
               pendiente=(dict(fichero=PENDIENTE[0], mes=PENDIENTE[1]) if PENDIENTE else None),
               nota=NOTA, dia_ads=DIA_ADS, dia_venta=DIA, descuadre=DESCUADRE,
               fuente=os.path.basename(ULT), venta_de=os.path.basename(FUENTE) if FUENTE else None,
               rows=rows, ref25=REF25),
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

    if REF25:
        print(f"\nREFERENCIA · mismo mes de {REF25['anio']} (inferido: {REF25['ventana']})")
        print(f"  {'marca':11s}{'gasto mes':>11s}{'EUR/dia':>9s}{'venta':>12s}{'TACOS':>8s}")
        for r in REF25['filas']:
            print(f"  {r['marca']:11s}{r['gasto']:11,.0f}{r['dia']:9,.0f}{r['v']:12,.0f}"
                  + f"{(('%.2f%%' % r['tacos']) if r['tacos'] is not None else '-'):>8s}")
