#!/usr/bin/env python3
"""Mes a mes contra el año anterior, por mercado y por marca.

   Las pestañas que habia respondian "como va el año" (Por pais) o "que
   producto sube y cual baja" (ASIN a ASIN), pero ninguna respondia la
   pregunta de direccion mas simple: en que MES concreto se gano o se perdio,
   y con que MARCA. Eso es lo que hace falta para saber si una caida es un mes
   malo o una tendencia, y si viene de una marca o de todas.

   Todo neto de IVA, con el tipo de cada mercado (regla 1). Las sesiones se
   toman con max() por ASIN hijo dentro de cada mes (regla 5) y se suman entre
   meses, que si se puede porque cada export deduplica solo en su periodo.
"""
import collections, glob, json, os, re
from parse_br import load
from brands import herencia, marca_de

MESES = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic']
MERCADOS = [('mensual','España','ES'), ('fr/mensual','Francia','FR'),
            ('it/mensual','Italia','IT'), ('de/mensual','Alemania','DE'),
            ('nl/mensual','Países Bajos','NL')]

HER = herencia([r for f in sorted(glob.glob('mensual/*.csv')) for r in load(f)])

def serie(carpeta, iva):
    """(anio, mes, marca) -> agregados, y el total por mes con 'TODAS'."""
    D = collections.defaultdict(lambda: dict(v=0., u=0., ses=0., bbw=0.))
    for f in sorted(glob.glob(f'{carpeta}/*.csv')):
        b = os.path.basename(f)
        if not re.fullmatch(r'\d{4}-\d{2}\.csv', b): continue   # fuera parciales
        anio, mes = b[:4], int(b[5:7])
        por = collections.defaultdict(list)
        for r in load(f, iva=iva): por[r['child']].append(r)
        for c, rs in por.items():
            s = max(x['sessions'] for x in rs)
            v = sum(x['sales'] for x in rs); u = sum(x['units'] for x in rs)
            bb = max(x['bb'] for x in rs)
            mk = marca_de(rs[0], HER)
            for clave in ((anio, mes, mk), (anio, mes, 'TODAS')):
                d = D[clave]; d['v'] += v; d['u'] += u; d['ses'] += s; d['bbw'] += bb * s
    return D

salida = []
for carpeta, nombre, iva in MERCADOS:
    D = serie(carpeta, iva)
    if not D: continue
    anios = sorted({a for a, _, _ in D})
    if len(anios) < 2: continue
    a0, a1 = anios[0], anios[-1]
    # marcas ordenadas por venta en el año en curso
    marcas = sorted({m for _, _, m in D if m != 'TODAS'},
                    key=lambda m: -sum(D[(a1, i, m)]['v'] for i in range(1, 13) if (a1, i, m) in D))
    marcas = ['TODAS'] + [m for m in marcas
                          if sum(D[(a1, i, m)]['v'] for i in range(1, 13) if (a1, i, m) in D)
                             + sum(D[(a0, i, m)]['v'] for i in range(1, 13) if (a0, i, m) in D) > 1500]
    # Peso de cada marca dentro de SU mes. Lo pidio el dueño y falta en casi
    # cualquier comparativa: una marca puede crecer un 20% y aun asi perder
    # peso si el mes crece un 50%. El porcentaje de variacion solo no lo dice.
    TOT = {(a, i): D[(a, i, 'TODAS')]['v'] for a in anios for i in range(1, 13)
           if (a, i, 'TODAS') in D}
    datos = {}
    for m in marcas:
        fil = []
        for i in range(1, 13):
            x0, x1 = D.get((a0, i, m)), D.get((a1, i, m))
            if not x0 and not x1: fil.append(None); continue
            v0 = x0['v'] if x0 else 0.0; v1 = x1['v'] if x1 else 0.0
            fil.append(dict(mes=MESES[i-1], n=i,
                v0=round(v0), v1=round(v1),
                d=(round(v1 - v0) if (x0 and x1) else None),
                # Si falta uno de los dos años NO hay variacion que dar: diciembre
                # salia a -100% por no existir todavia, que es una caida inventada.
                pct=(round(100*(v1/v0-1), 1) if (v0 and x0 and x1) else None),
                u0=round(x0['u']) if x0 else 0, u1=round(x1['u']) if x1 else 0,
                s0=round(x0['ses']) if x0 else 0, s1=round(x1['ses']) if x1 else 0,
                bb0=round(x0['bbw']/x0['ses'], 1) if x0 and x0['ses'] else None,
                bb1=round(x1['bbw']/x1['ses'], 1) if x1 and x1['ses'] else None,
                # peso dentro del mes, y cuanto se mueve ese peso en puntos
                q0=round(100*v0/TOT[(a0, i)], 1) if TOT.get((a0, i)) else None,
                q1=round(100*v1/TOT[(a1, i)], 1) if TOT.get((a1, i)) else None,
                dq=(round(100*v1/TOT[(a1, i)] - 100*v0/TOT[(a0, i)], 1)
                    if TOT.get((a0, i)) and TOT.get((a1, i)) and x0 and x1 else None),
                # solo cuenta para el acumulado comparable si hay los DOS años
                par=bool(x0 and x1)))
        datos[m] = fil
    salida.append(dict(mercado=nombre, a0=a0, a1=a1, marcas=marcas, datos=datos))

salida.sort(key=lambda s: -sum(f['v1'] for f in s['datos']['TODAS'] if f))
json.dump(salida, open('comparativa.json', 'w'), ensure_ascii=False)

if __name__ == '__main__':
    for s in salida:
        T = [f for f in s['datos']['TODAS'] if f]
        p = [f for f in T if f['par']]
        v0, v1 = sum(f['v0'] for f in p), sum(f['v1'] for f in p)
        print(f"\n{'='*78}\n{s['mercado'].upper()} · {s['a0']} frente a {s['a1']} · neto")
        print(f"ventana comparable: {len(p)} meses · {v0:,.0f} -> {v1:,.0f}  ({v1/v0-1:+.1%})\n")
        print(f"{'mes':5s}{s['a0']:>11s}{s['a1']:>11s}{'Δ€':>11s}{'var':>8s}")
        for f in T:
            pc = f"{f['pct']:+7.0f}%" if f['pct'] is not None else '      —'
            dd = f"{f['d']:+11,.0f}" if f['d'] is not None else f"{'—':>11s}"
            print(f"{f['mes']:5s}{f['v0']:11,.0f}{f['v1']:11,.0f}{dd}{pc}")
        print(f"\n{'marca':16s}" + ''.join(f"{m:>7s}" for m in MESES))
        for m in s['marcas'][1:8]:
            celdas = []
            for f in s['datos'][m]:
                celdas.append(f"{f['pct']:+.0f}%" if f and f['pct'] is not None else '·')
            print(f"{m:16s}" + ''.join(c.rjust(7) for c in celdas))
