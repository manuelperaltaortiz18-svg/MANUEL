"""Como va el mes en curso. Un mes parcial no entra en la serie mensual
   (rompería la ventana comparable), asi que se lee como ritmo diario.

   Regla 2 del proyecto: NUNCA comparar una ventana parcial contra la media
   de un mes completo. Los dias 1-16 de noviembre de 2025 fueron el 36% del
   mes, no el 53%: usar la media de 30 dias infla la referencia un 50%, y en
   jamoneros, donde esos dias fueron el 20% del mes, la infla un 160%.
   Asi que la referencia del ano anterior sale del parcial equivalente, con
   el mismo dia de corte. Si no existe, no hay interanual: se pide.

   Regla 3: tampoco se proyecta el mes en linea recta. La proyeccion sale de
   la forma real que tuvo el mes el ano pasado (que parte del mes llevaba a
   este mismo dia), y si falta ese dato no se proyecta.
"""
import collections, json, glob, os, re
from parse_br import load, parciales_vivos
from brands import brand, herencia, marca_de

# Un parcial de un mes YA CERRADO no es el mes en curso. Cuando llegue
# mensual/2026-11.csv, parcial/2026-11-29.csv sigue en disco, y sin este filtro
# el panel presentaria noviembre como "a medias" teniendolo entero.
def vivos(ficheros):
    import os as _os, glob as _g
    cerrados = {_os.path.basename(f)[:-4] for f in _g.glob('mensual/*.csv')}
    return [f for f in ficheros if _os.path.basename(f)[:7] not in cerrados]

_VIVOS = parciales_vivos()
if not _VIVOS:
    import json as _j
    _j.dump(dict(total=dict(vacio=True), filas=[]), open('ritmo.json','w'))
    print('No hay mes en curso: el ultimo parcial pertenece a un mes ya cerrado.')
    raise SystemExit(0)
PARCIAL = _VIVOS[-1]           # p.ej. parcial/2026-11-26.csv
m = re.search(r'(\d{4})-(\d{2})-(\d{2})', os.path.basename(PARCIAL))
ANIO, MES, DIAS = int(m.group(1)), int(m.group(2)), int(m.group(3))
LARGO = [31,28,31,30,31,30,31,31,30,31,30,31]
DIAS_MES = LARGO[MES-1]
MESES_ES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
            'septiembre','octubre','noviembre','diciembre']

# la herencia de marca se calcula sobre todo el historico, igual que en el panel
HER = herencia([r for f in sorted(glob.glob('mensual/*.csv')) for r in load(f)])

def por_marca(path):
    g = collections.Counter(); u = collections.Counter()
    for r in load(path, iva='ES'):   # neto
        b = marca_de(r, HER)
        g[b] += r['sales']; u[b] += r['units']
    return g, u

AC, AU = por_marca(PARCIAL)                                  # mes en curso, parcial

# --- referencia del ano anterior: el parcial equivalente, mismo dia de corte ---
REF = f'parcial/{ANIO-1}-{MES:02d}-{DIAS:02d}.csv'
HAY_REF = os.path.exists(REF)
PV = por_marca(REF)[0] if HAY_REF else collections.Counter()

# --- mes completo del ano anterior: solo para la forma del mes y el cierre ---
MES_ANT_ANIO = f'mensual/{ANIO-1}-{MES:02d}.csv'
PM = por_marca(MES_ANT_ANIO)[0] if os.path.exists(MES_ANT_ANIO) else collections.Counter()

# que fraccion del mes llevaba el ano pasado a este mismo dia
CUOTA = (sum(PV.values())/sum(PM.values())) if (HAY_REF and sum(PM.values())) else None

# --- mes anterior de este ano: comparacion de ritmo diario, no like-for-like ---
AN = por_marca(f'mensual/{ANIO}-{MES-1:02d}.csv')[0] if MES > 1 else collections.Counter()
DIAS_PRE = LARGO[MES-2] if MES > 1 else 30

def pct(a, b): return round(100*(a-b)/b, 1) if b else None

filas = []
for b in set(AC) | set(PV):
    if max(AC.get(b,0), PV.get(b,0)) < 500: continue
    d_act = AC.get(b,0)/DIAS
    d_ant = PV.get(b,0)/DIAS if HAY_REF else None          # misma ventana, mismos dias
    d_pre = AN.get(b,0)/DIAS_PRE
    # cuota propia de la marca: la estacionalidad intramensual no es igual en todas
    cu = (PV.get(b,0)/PM[b]) if (HAY_REF and PM.get(b)) else CUOTA
    filas.append(dict(marca=b, v=round(AC.get(b,0)), u=round(AU.get(b,0)),
        dia=round(d_act,1),
        dia_ant=round(d_ant,1) if d_ant is not None else None,
        dia_pre=round(d_pre,1),
        yoy=pct(d_act, d_ant) if d_ant else None,
        mom=pct(d_act, d_pre),
        proy=round(AC.get(b,0)/cu) if cu else None,
        v_ant=round(PM.get(b,0)) if PM else None))
filas.sort(key=lambda f: -f['v'])

v_act = sum(AC.values())
T = dict(dias=DIAS, dias_mes=DIAS_MES, mes=MESES_ES[MES-1], anio=ANIO,
         v=round(v_act), u=round(sum(AU.values())),
         dia=round(v_act/DIAS,1),
         dia_ant=round(sum(PV.values())/DIAS,1) if HAY_REF else None,
         dia_pre=round(sum(AN.values())/DIAS_PRE,1),
         yoy=pct(v_act/DIAS, sum(PV.values())/DIAS) if HAY_REF else None,
         cuota=round(100*CUOTA,1) if CUOTA else None,
         proy=round(v_act/CUOTA) if CUOTA else None,
         v_ant=round(sum(PM.values())) if PM else None,
         ref=os.path.basename(REF), hay_ref=HAY_REF,
         falta=None if HAY_REF else REF)

# --- forma intramensual del ano anterior ---------------------------------
# Para que el presupuesto de publicidad siga a la venta y no al calendario.
# Hasta ahora solo se sabia la cuota del dia de corte; con varios parciales del
# mismo mes del ano pasado se sabe COMO se reparte el mes por tramos. Importa:
# en diciembre de 2025 Cuperinox hizo el 40,9% del mes del 22 al 31, asi que
# replegar al final (que es lo que parecia sensato por el corte de entrega)
# habria apagado la publicidad en el tramo mayor.
FORMA = None
if PM:
    _cortes = []
    for _f in sorted(glob.glob(f'parcial/{ANIO-1}-{MES:02d}-*.csv')):
        _m = re.search(rf'{ANIO-1}-{MES:02d}-(\d\d)\.csv$', _f)
        if _m: _cortes.append((int(_m.group(1)), _f))
    _cortes.sort()
    if _cortes:
        _acum = [(d, por_marca(f)[0]) for d, f in _cortes] + [(DIAS_MES, PM)]
        _marcas = [m for m, v in PM.most_common() if v >= 500]
        tramos, _prev_d, _prev = [], 0, collections.Counter()
        for _d, _g in _acum:
            _dd = _d - _prev_d
            if _dd <= 0: continue          # un corte repetido no es un tramo
            tramos.append(dict(
                desde=_prev_d + 1, hasta=_d, dias=_dd,
                marcas={m: dict(v=round(_g[m] - _prev[m], 2),
                                dia=round((_g[m] - _prev[m]) / _dd, 2),
                                cuota=round(100 * (_g[m] - _prev[m]) / PM[m], 1) if PM[m] else None,
                                idx=round(((_g[m] - _prev[m]) / _dd) / (PM[m] / DIAS_MES), 2)
                                    if PM[m] else None)
                         for m in _marcas},
                v=round(sum(_g[m] - _prev[m] for m in _marcas), 2)))
            _prev_d, _prev = _d, _g
        FORMA = dict(anio=ANIO - 1, mes=MES, dias_mes=DIAS_MES,
                     cortes=[d for d, _ in _cortes], marcas=_marcas,
                     total={m: round(PM[m], 2) for m in _marcas}, tramos=tramos)

json.dump(dict(total=T, filas=filas, forma=FORMA),
          open('ritmo.json','w'), ensure_ascii=False)

if __name__ == '__main__':
    print(f"RITMO DE {MESES_ES[MES-1].upper()} {ANIO} — dias 1 a {DIAS} de {DIAS_MES}\n")
    print(f"  Vendido      : {T['v']:>10,.0f} EUR netos ({T['dia']:,.0f} EUR/dia)")
    if HAY_REF:
        print(f"  Misma ventana de {ANIO-1}: {sum(PV.values()):>10,.0f} EUR ({T['dia_ant']:,.0f} EUR/dia)  {T['yoy']:+.1f}%")
        print(f"  El ano pasado a este dia llevaba el {T['cuota']:.1f}% del mes")
        print(f"  Proyeccion   : {T['proy']:>10,.0f} EUR  frente a {T['v_ant']:,.0f} del ano pasado")
    else:
        print(f"  Interanual   : NO MEDIBLE. Falta {REF}")
        print(f"                 (comparar contra la media del mes completo infla la referencia)")
        print(f"  Proyeccion   : no se calcula sin la forma real del mes")
    print(f"  Mes anterior : {T['dia_pre']:,.0f} EUR/dia  ({T['dia']/T['dia_pre']-1:+.0%} de ritmo diario)\n")
    hd = f"{'Marca':14s}{'Vendido':>10s}{'EUR/dia':>9s}"
    hd += f"{'dia '+str(ANIO-1):>10s}{'YoY':>8s}" if HAY_REF else f"{'dia '+str(ANIO-1):>10s}{'YoY':>8s}"
    print(hd + f"{'vs mes ant.':>13s}{'Proyeccion':>12s}")
    print('-'*len(hd+' '*25))
    for f in filas:
        da = f"{f['dia_ant']:,.0f}" if f['dia_ant'] is not None else 'n/d'
        yy = f"{f['yoy']:+.0f}%" if f['yoy'] is not None else 'n/d'
        pr = f"{f['proy']:,.0f}" if f['proy'] is not None else 'n/d'
        print(f"{f['marca']:14s}{f['v']:>10,.0f}{f['dia']:>9,.0f}{da:>10s}{yy:>8s}{f['mom']:>+12.0f}%{pr:>12s}")

    if FORMA:
        print(f"\nFORMA DE {MESES_ES[MES-1].upper()} {FORMA['anio']} — como se reparte el mes (neto)")
        print("  El indice es EUR/dia del tramo entre EUR/dia medio del mes: >1 es tramo fuerte.")
        anc = f"  {'tramo':10s}{'dias':>5s}"
        for m in FORMA['marcas'][:5]: anc += f"{m[:11]:>13s}"
        print(anc)
        for t in FORMA['tramos']:
            tr = str(t['desde']) + '-' + str(t['hasta'])
            ln = f"  {tr:10s}{t['dias']:5d}"
            for m in FORMA['marcas'][:5]:
                d = t['marcas'][m]
                ln += f"{d['cuota']:>8.1f}% {d['idx']:>3.2f}" if d['cuota'] is not None else f"{'n/d':>13s}"
            print(ln)
