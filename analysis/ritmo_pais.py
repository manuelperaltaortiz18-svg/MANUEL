#!/usr/bin/env python3
"""Ritmo del mes en curso, mercado por mercado, en ventana identica.

   La pestaña «Por país» solo admite meses CERRADOS: un parcial dentro de
   esa serie haria que diciembre a medias se compare con diciembre entero.
   Pero entonces los cortes diarios de Francia e Italia no se veian en
   ninguna parte del panel, y diciembre de 2026 se estaba leyendo solo con
   España, que es justo el mercado con rotura de stock: España sola decia
   +13,5% en unidades y el grupo iba a +22,3%.

   De ahi esta pestaña: cada mercado con su parcial y el parcial PAREADO del
   año anterior al mismo dia de corte. Si falta el pareado, el mercado sale
   con ventana='sin pareado' y SIN variacion, nunca con una estimacion.

   Mercados nuevos: basta con dejar los CSV en de/parcial/, nl/parcial/, etc.
"""
import collections, glob, json, os, re
from parse_br import load, parciales_vivos
from brands import herencia, marca_de

MES_ES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
          'septiembre','octubre','noviembre','diciembre']
MERCADOS = [('', 'España', 'ES'), ('fr/', 'Francia', 'FR'), ('it/', 'Italia', 'IT'),
            ('de/', 'Alemania', 'DE'), ('nl/', 'Países Bajos', 'NL')]
GRUPO_VINFER = {'Vinfermaton', 'Wins', 'Bioleaf', 'Vincare', 'Vinfer', 'Maton'}

HER = herencia([r for f in sorted(glob.glob('mensual/*.csv')) for r in load(f)])


def marca(row):
    m = marca_de(row, HER)
    if m in GRUPO_VINFER: return 'Grupo Vinfer'
    return 'Sin clasificar' if m == 'Sin marca' else m


def agrega(path, iva):
    """Totales y desglose por marca de un corte. Sesiones con max() por hijo."""
    por = collections.defaultdict(list)
    for r in load(path, iva=iva): por[r['child']].append(r)
    v = u = s = 0.0
    marcas = collections.defaultdict(lambda: [0.0, 0.0])
    for c, rs in por.items():
        s += max(x['sessions'] for x in rs)
        vv = sum(x['sales'] for x in rs); uu = sum(x['units'] for x in rs)
        v += vv; u += uu
        m = marca(rs[0]); marcas[m][0] += vv; marcas[m][1] += uu
    return dict(v=v, u=u, ses=s, marcas={k: list(x) for k, x in marcas.items()})


def mes_cerrado(carpeta, mes, iva):
    f = f'{carpeta}mensual/{mes}.csv'
    if not os.path.exists(f): return None
    return sum(r['sales'] for r in load(f, iva=iva))


out = []
for carpeta, nombre, cod in MERCADOS:
    vivos = parciales_vivos(f'{carpeta}parcial/*.csv', f'{carpeta}mensual/*.csv')
    # el corte mas reciente de 2026 (o del año en curso que haya)
    act = [f for f in vivos if not os.path.basename(f).startswith('2025-')]
    if not act: continue
    cur = act[-1]
    dia = os.path.basename(cur)[:-4]            # AAAA-MM-DD
    ano, mes, dd = dia.split('-')
    prev_dia = f'{int(ano)-1}-{mes}-{dd}'
    prev = f'{carpeta}parcial/{prev_dia}.csv'

    a = agrega(cur, cod)
    tiene = os.path.exists(prev)
    b = agrega(prev, cod) if tiene else None
    mes25 = mes_cerrado(carpeta, f'{int(ano)-1}-{mes}', cod)

    # proyeccion: la forma del mes del año anterior aplicada al acumulado de hoy
    proy = None
    if tiene and mes25 and b['v']:
        forma = b['v'] / mes25                   # que parte del mes eran estos dias
        proy = a['v'] / forma if forma else None

    marcas = []
    todas = set(a['marcas']) | set(b['marcas'] if tiene else [])
    for m in sorted(todas, key=lambda k: -a['marcas'].get(k, [0, 0])[0]):
        x = a['marcas'].get(m, [0, 0]); y = b['marcas'].get(m, [0, 0]) if tiene else [0, 0]
        marcas.append(dict(
            marca=m, v26=round(x[0], 2), u26=round(x[1]), v25=round(y[0], 2), u25=round(y[1]),
            pct=round(100 * (x[0] / y[0] - 1), 1) if y[0] else None,
            pctu=round(100 * (x[1] / y[1] - 1), 1) if y[1] else None))

    out.append(dict(
        pais=nombre, cod=cod, corte=dia, dias=int(dd),
        ventana=f'1-{int(dd)} de {MES_ES[int(mes)-1]}' if tiene else 'sin pareado',
        pareado=tiene, prev=prev_dia if tiene else None,
        v26=round(a['v'], 2), u26=round(a['u']), ses26=round(a['ses']),
        v25=round(b['v'], 2) if tiene else None, u25=round(b['u']) if tiene else None,
        pct=round(100 * (a['v'] / b['v'] - 1), 1) if tiene and b['v'] else None,
        pctu=round(100 * (a['u'] / b['u'] - 1), 1) if tiene and b['u'] else None,
        ticket26=round(a['v'] / a['u'], 2) if a['u'] else None,
        ticket25=round(b['v'] / b['u'], 2) if tiene and b['u'] else None,
        mes25=round(mes25, 2) if mes25 else None,
        share25=round(100 * b['v'] / mes25, 1) if tiene and mes25 else None,
        proy=round(proy, 2) if proy else None,
        proypct=round(100 * (proy / mes25 - 1), 1) if proy and mes25 else None,
        marcas=marcas))

# el grupo: solo los mercados con pareado, porque sumar uno sin pareado al
# lado de su propio año anterior inventa crecimiento donde no hay dato
par = [m for m in out if m['pareado']]
grupo = None
if len(par) > 1:
    v26 = sum(m['v26'] for m in par); v25 = sum(m['v25'] for m in par)
    u26 = sum(m['u26'] for m in par); u25 = sum(m['u25'] for m in par)
    p26 = sum(m['proy'] for m in par if m['proy']); p25 = sum(m['mes25'] for m in par if m['proy'])
    grupo = dict(
        mercados=[m['pais'] for m in par], v25=round(v25, 2), v26=round(v26, 2),
        u25=u25, u26=u26,
        pct=round(100 * (v26 / v25 - 1), 1) if v25 else None,
        pctu=round(100 * (u26 / u25 - 1), 1) if u25 else None,
        proy=round(p26, 2) if p26 else None, mes25=round(p25, 2) if p25 else None,
        proypct=round(100 * (p26 / p25 - 1), 1) if p26 and p25 else None,
        ventana=par[0]['ventana'],
        cortes=sorted({m['corte'] for m in par}))
fuera = [dict(pais=m['pais'], motivo=f"falta el corte de {int(m['corte'][:4])-1} al mismo dia")
         for m in out if not m['pareado']]

json.dump(dict(mercados=out, grupo=grupo, fuera=fuera,
               nota='Cifras BRUTAS por mercado con su propio IVA al pasarlas a neto. '
                    'La proyeccion aplica la forma del mes del año anterior en cada '
                    'mercado, no una media del grupo.'),
          open('ritmo_pais.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"ritmo_pais.json · {len(out)} mercado(s), {len(par)} con ventana pareada"
      + (f" · grupo {grupo['pct']:+.1f}%" if grupo else ""))
