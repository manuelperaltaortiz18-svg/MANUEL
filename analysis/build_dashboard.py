"""Genera dashboard.html a partir de los CSV mensuales en mensual/.
Uso:  python3 build_dashboard.py      (desde analysis/)
Anade un mes nuevo como mensual/AAAA-MM.csv y vuelve a ejecutar."""
import glob, json, os, re, collections
from parse_br import load, parciales_vivos
from brands import brand, SUPPLIER, herencia, marca_de

SUPS = ['Arcos','Cuperinox','Hendi','Vinfer (grupo)','Otros']
MARGINS = {'Arcos':[15,25],'Cuperinox':[25,35],'Hendi':[20,35],'Vinfer (grupo)':[15,25],'Otros':[15,25]}
JAM = re.compile(r'JAMONER|SOPORTE JAMON|JAMONERA')

def zero(): return dict(ses=0.0, uds=0.0, v=0.0, bbw=0.0, n=0)

HER = {}   # child -> marca heredada del padre; se llena mas abajo

def read_month(path, pais='ES'):
    rows = load(path, iva=pais)          # neto de IVA
    by = collections.defaultdict(list)
    for r in rows: by[r['child']].append(r)
    out = []
    for child, rs in by.items():
        s = max(r['sessions'] for r in rs)
        out.append(dict(child=child, title=rs[0]['title'], brand=marca_de(rs[0], HER),
                        ses=s, uds=sum(r['units'] for r in rs),
                        v=sum(r['sales'] for r in rs), bb=max(r['bb'] for r in rs),
                        skus=len({r['sku'] for r in rs}),
                        skulist={r['sku'] for r in rs if r['sku']}))
    return out

files = sorted(glob.glob('mensual/*.csv'))
months = [os.path.basename(f)[:-4] for f in files]
# Amazon crea variantes sin la marca en el titulo: se heredan del ASIN padre,
# con TODOS los meses a la vista para tener el maximo de hermanos.
_todo = [r for f in files for r in load(f)]
HER.update(herencia(_todo))
data = {m: read_month(f) for m, f in zip(months, files)}

# El mes en curso entra en la serie como barra MARCADA, no como mes cerrado.
# Se dejaba fuera "porque un mes a medias rompe la ventana comparable", y eso
# es cierto para comparar, pero no para sumar: el resultado era que el total
# del panel ignoraba 390.000 EUR de noviembre y la cabecera decia que el
# periodo acababa en octubre. Se marca con parcial=True y dias, para que
# ninguna comparacion lo trate como un mes entero.
PATH_MES = dict(zip(months, files))
PARCIALES = parciales_vivos()
MES_PARCIAL, DIAS_PARCIAL = None, None
if PARCIALES:
    _b = os.path.basename(PARCIALES[-1])
    _mes, DIAS_PARCIAL = _b[:7], int(_b[8:10])
    if _mes not in months:                       # si ya cerro, manda el cerrado
        MES_PARCIAL = _mes
        months = months + [MES_PARCIAL]
        PATH_MES[MES_PARCIAL] = PARCIALES[-1]
        data[MES_PARCIAL] = read_month(PARCIALES[-1])

def bucket(items):
    a = zero()
    for x in items:
        a['ses'] += x['ses']; a['uds'] += x['uds']; a['v'] += x['v']
        a['bbw'] += x['bb'] * x['ses']; a['n'] += 1
    return a

series   = {s: [bucket([x for x in data[m] if SUPPLIER.get(x['brand'],'Otros') == s]) for m in months] for s in SUPS}
brands   = sorted({x['brand'] for m in months for x in data[m]},
                  key=lambda b: -sum(x['v'] for m in months for x in data[m] if x['brand'] == b))
bseries  = {b: [bucket([x for x in data[m] if x['brand'] == b]) for m in months] for b in brands}
total    = [bucket(data[m]) for m in months]
jamon    = [bucket([x for x in data[m] if JAM.search(x['title'].upper())]) for m in months]
asin_ct  = [len(data[m]) for m in months]

# BuyBox perdido: ultimos 8 meses agregados, ASINs con demanda y BB bajo.
# Incluye el parcial en curso: la BuyBox se pierde en campaña, que es justo
# cuando el mes todavia no esta cerrado, asi que dejarlo fuera era mirar el
# problema con dos meses de retraso.
last8 = months[-9:] if MES_PARCIAL else months[-8:]
agg = collections.defaultdict(lambda: dict(ses=0.0, uds=0.0, v=0.0, bbw=0.0, title='',
                                           brand='', skulist=set()))
for m in last8:
    for x in data[m]:
        a = agg[x['child']]
        a['ses'] += x['ses']; a['uds'] += x['uds']; a['v'] += x['v']
        a['bbw'] += x['bb'] * x['ses']; a['title'] = x['title']; a['brand'] = x['brand']
        a['skulist'] |= x['skulist']
bbloss = []
for c, a in agg.items():
    bb = a['bbw'] / a['ses'] if a['ses'] else 0
    if a['ses'] > 5000 and bb < 70 and a['v'] > 1000:
        bbloss.append(dict(title=a['title'], brand=a['brand'], v=round(a['v']),
                           sku=', '.join(sorted(a['skulist'])),
                           bb=round(bb, 1), ses=round(a['ses']),
                           conv=round(100 * a['uds'] / a['ses'], 2),
                           riesgo=round(min(a['v'] * (100 - bb) / bb, 3 * a['v']))))
bbloss.sort(key=lambda x: -x['riesgo'])

def clean(lst): return [{k: round(v, 2) for k, v in d.items()} for d in lst]

payload = dict(
    months=months, suppliers=SUPS, margins=MARGINS,
    series={k: clean(v) for k, v in series.items()},
    brands={k: clean(v) for k, v in bseries.items()},
    brandOrder=brands, total=clean(total), jamon=clean(jamon), asins=asin_ct,
    bbloss=bbloss[:20], periodo=f"{months[0]} → {months[-1]}",
    bb_periodo=f"{last8[0]} → {last8[-1]}",
    mesParcial=MES_PARCIAL, diasParcial=DIAS_PARCIAL,
)


# ---------- mercados exteriores ----------
# Cada export cubre un rango distinto; se normaliza a EUR/mes.
# España no lleva meses ni etiqueta a mano: se calculan de la serie, que crece
# cada vez que entra un mes. Estaban fijos en 8,0 y 'ene-ago 2026' mientras el
# importe era la serie entera hasta noviembre, asi que el EUR/mes salia dividido
# entre 8 en vez de entre 11: un 37% de mas. Los otros mercados si van a mano
# porque su export cubre un rango que solo sabe quien lo descarga.
_m26 = [m for m in months if m.startswith('2026')]
MESES_ES_N = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
              'septiembre','octubre','noviembre','diciembre']
_n_es = len(_m26) - (1 if MES_PARCIAL in _m26 else 0) + \
        ((DIAS_PARCIAL / 30.0) if MES_PARCIAL in _m26 else 0)
_et_es = (f"ene–{MESES_ES_N[int(_m26[-1][5:7])-1][:3]} 2026"
          + (f" (1-{DIAS_PARCIAL})" if MES_PARCIAL in _m26 else ''))

MERCADOS = [
    ('España',   None,                  _n_es,  _et_es,                   'ES', True),
    # Francia ya va con meses reales, sin bloques ni ajustes. El apaño anterior
    # (bloque ene-3 sep + sep + oct, descontando tres dias prorrateados) resulto
    # quedarse a 689 EUR del dato real, un 0,41%: el prorrateo era bueno, pero
    # ahora no hace falta.
]

# Cada mercado usa sus meses sueltos de 2026 si los hay, y si no el bloque
# antiguo. Lo contrario era lo que pasaba hasta ahora: Francia ya tenia 22
# meses cargados y la pestaña de Mercados seguia enseñando un bloque de 20
# meses mezclados de 2025 y 2026, con un EUR/mes que no significaba nada.
def _mercado_auto(nombre, carpeta, bloque, meses_bloque, etq_bloque, pais):
    ms = sorted(glob.glob(f'{carpeta}/2026-*.csv'))
    # Los meses sueltos solo sirven para este cuadro si arrancan en enero. Si
    # no, el EUR/mes sale del tramo que haya, y multiplicarlo por doce da un
    # ritmo anual falso: los tres meses que llegaron primero de Alemania
    # (septiembre a noviembre) son el 45 % de su año en el 27 % del tiempo.
    # Cuando no cubren desde enero se usa el bloque, que si lleva su ventana.
    if ms and int(os.path.basename(ms[0])[5:7]) == 1:
        pri = int(os.path.basename(ms[0])[5:7])
        ult = int(os.path.basename(ms[-1])[5:7])
        # La etiqueta decia siempre "ene-<ultimo>" aunque la serie no empezara
        # en enero. Alemania entro con septiembre, octubre y noviembre y el
        # panel rotulaba "ene-nov 2026": tres meses de pico presentados como
        # once. El EUR/mes era correcto, lo que mentia era el rotulo, y con el
        # rotulo mentia el ritmo anual que sale de multiplicarlo por doce.
        etq = (f"ene–{MESES_ES_N[ult-1][:3]} 2026" if pri == 1
               else f"{MESES_ES_N[pri-1][:3]}–{MESES_ES_N[ult-1][:3]} 2026")
        return (nombre, ms, float(len(ms)), etq, pais, pri == 1)
    return (nombre, bloque, meses_bloque, etq_bloque, pais, False)

MERCADOS += [
    _mercado_auto('Francia',  'fr/mensual', 'fr/br_fr_2026ytd.csv', 8.1,
                  'ene–3 sep 2026', 'FR'),
    _mercado_auto('Italia',   'it/mensual', 'it/br_it.csv', 20.2,
                  '1 ene 2025 – 6 sep 2026', 'IT'),
    _mercado_auto('Alemania', 'de/mensual', 'de/br_de_2026.csv', 11.0,
                  'ene–nov 2026', 'DE'),
]

def mercado(items, meses):
    ses = sum(x['ses'] for x in items); v = sum(x['v'] for x in items)
    uds = sum(x['uds'] for x in items)
    quema = [x for x in items if x['ses'] > 3000 and x['bb'] < 25]
    qs = sum(x['ses'] for x in quema)
    mix = collections.Counter()
    for x in items: mix[x['brand']] += x['v']
    return dict(
        meses=meses, v=round(v), vmes=round(v/meses), ses=round(ses), sesmes=round(ses/meses),
        uds=round(uds), conv=round(100*uds/ses, 2) if ses else 0,
        eur=round(v/ses, 2) if ses else 0, ticket=round(v/uds, 1) if uds else 0,
        bb=round(sum(x['bb']*x['ses'] for x in items)/ses, 1) if ses else 0,
        asins=len(items),
        quema_n=len(quema), quema_ses=round(qs), quema_pct=round(100*qs/ses, 1) if ses else 0,
        quema_v=round(sum(x['v'] for x in quema)),
        quema_eur=round(sum(x['v'] for x in quema)/qs, 2) if qs else 0,
        mix={k: round(100*val/v, 1) for k, val in mix.most_common() if v and 100*val/v >= 0.3})

def flat(path, pais='ES'):
    out = []
    for x in read_month(path, pais):
        out.append(dict(brand=x['brand'], ses=x['ses'], uds=x['uds'], v=x['v'], bb=x['bb']))
    return out

# Espana: agregar los meses de 2026 a nivel ASIN
_es = collections.defaultdict(lambda: dict(ses=0.0, uds=0.0, v=0.0, bbw=0.0, brand=''))
for m in [x for x in months if x.startswith('2026')]:
    for x in read_month(PATH_MES[m]):
        a = _es[x['child']]
        a['ses'] += x['ses']; a['uds'] += x['uds']; a['v'] += x['v']
        a['bbw'] += x['bb']*x['ses']; a['brand'] = x['brand']
ES = [dict(brand=a['brand'], ses=a['ses'], uds=a['uds'], v=a['v'],
           bb=a['bbw']/a['ses'] if a['ses'] else 0) for a in _es.values()]

mercados = []
for nombre, path, meses, etiqueta, pais, _desde_enero in MERCADOS:
    try:
        if path is None:
            items = ES
        elif isinstance(path, list):
            items = []
            for _p in path:
                items += flat(_p, pais)
        else:
            items = flat(path, pais)
    except FileNotFoundError:
        continue
    d = mercado(items, meses); d['nombre'] = nombre; d['etiqueta'] = etiqueta
    mercados.append(d)
mercados.sort(key=lambda d: -d['vmes'])
payload['mercados'] = mercados

# ---------- todos los canales ----------
# El acumulado de la cabecera es SOLO Amazon España, y da 4,7 M EUR de 23 meses.
# El grupo factura ~4,8 M al año: dos cifras casi iguales que significan cosas
# distintas, y nadie las distinguia porque el panel no consolidaba en ningun
# sitio. Aqui estan los canales con SU ventana al lado, que es lo unico honesto:
# cada fuente cubre un rango distinto y no se pueden sumar los acumulados.
def _jload(f):
    try: return json.load(open(f, encoding='utf-8'))
    except Exception: return None

canales = []
for m in mercados:
    canales.append(dict(canal=f"Amazon {m['nombre']}", tipo='marketplace',
                        v=m['v'], meses=m['meses'], vmes=m['vmes'], ventana=m['etiqueta']))
_b = _jload('b2b.json')
if _b:
    _a = str(max(int(x) for x in _b['total']))
    _mm = _b['cierre'][_a]
    canales.append(dict(canal='Red comercial + web B2B', tipo='venta directa',
                        v=_b['total'][_a], meses=_mm, vmes=_b['total'][_a]/_mm,
                        ventana=f"ene–{MESES_ES_N[_mm-1][:3]} {_a}"))
_mk = _jload('makro.json')
if _mk:
    _a = max(_mk['meta'], key=lambda x: int(x)); _me = _mk['meta'][_a]
    canales.append(dict(canal='Makro / Metro', tipo='marketplace',
                        v=_me['total'], meses=_me['meses'], vmes=_me['mes'],
                        ventana=f"{_me['desde']} – {_me['hasta']}"))
canales.sort(key=lambda c: -c['vmes'])
payload['canales'] = canales
payload['canalesMes'] = round(sum(c['vmes'] for c in canales))
payload['canalesFalta'] = ['Miravia', 'Leroy Merlin', 'Carrefour', 'Ecommerce propio']

# ---------- cifras de compañia, para la cabecera ----------
# La cabecera daba "Acumulado 4,7 M", que era Amazon España en 23 meses: un
# numero que no significa nada para dirigir. Lo que hace falta arriba es la
# facturacion del grupo y si crece o no. El crecimiento se calcula en VENTANA
# IDENTICA y solo con los canales que tienen los dos años mes a mes; los que
# no, se declaran fuera con su motivo en vez de colarse con una estimacion.
_IVA_M = dict(ES=1.21, FR=1.20, IT=1.22, DE=1.19, NL=1.21)

def _amz_hasta(carpeta, pais, anio, hasta):
    t, n = 0.0, 0
    for i in range(1, hasta + 1):
        f = f'{carpeta}/{anio}-{i:02d}.csv'
        if os.path.exists(f):
            t += sum(r['sales'] for r in load(f)) / _IVA_M[pais]; n += 1
    return t, n

# La ventana comun es el mes mas alto que TODOS los canales comparables tienen
# en los dos años. Estaba fijada por el cierre de B2B, y en cuanto B2B llego a
# noviembre mientras Francia e Italia iban por octubre, los dos mercados se
# habrian caido de la comparacion sin que nadie lo viera. Ahora se calcula.
_CANDIDATOS = [('Amazon España', 'mensual', 'ES'), ('Amazon Francia', 'fr/mensual', 'FR'),
               ('Amazon Italia', 'it/mensual', 'IT'), ('Amazon Alemania', 'de/mensual', 'DE')]
_b2b = _jload('b2b.json')

def _tope(carpeta):
    """Ultimo mes con los DOS años presentes, 0 si no hay serie."""
    n = 0
    for i in range(1, 13):
        if os.path.exists(f'{carpeta}/2025-{i:02d}.csv') and os.path.exists(f'{carpeta}/2026-{i:02d}.csv'):
            n = i
        else:
            break
    return n

_topes = {n: _tope(c) for n, c, _ in _CANDIDATOS}
if _b2b:
    _topes['Red comercial + web B2B'] = min(_b2b['cierre']['2025'], _b2b['cierre']['2026'])
_vivos = {n: t for n, t in _topes.items() if t > 0}
_H = min(_vivos.values()) if _vivos else 0

_comp, _fuera = [], []
for _nom, _carp, _pa in _CANDIDATOS:
    if _topes.get(_nom, 0) < _H:
        _fuera.append((_nom, 'sin los dos años mes a mes')); continue
    a, _ = _amz_hasta(_carp, _pa, 2025, _H)
    c, _ = _amz_hasta(_carp, _pa, 2026, _H)
    _comp.append((_nom, a, c))
if _b2b:
    _comp.append(('Red comercial + web B2B',
                  sum(_b2b['mensual']['2025'][:_H]), sum(_b2b['mensual']['2026'][:_H])))
_mk = _jload('makro.json')
if _mk: _fuera.append(('Makro / Metro', 'solo totales anuales, sin desglose mensual'))

_v25 = sum(x[1] for x in _comp); _v26 = sum(x[2] for x in _comp)
_mesesn = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto',
           'septiembre','octubre','noviembre','diciembre']
_vm_comp = sum(c['vmes'] for c in canales
               if not any(f[0].split(' / ')[0].split('Amazon ')[-1] in c['canal'] for f in _fuera))
payload['grupo'] = dict(
    facturacion=round(sum(c['v'] for c in canales)),
    vmes=payload['canalesMes'],
    anual=round(payload['canalesMes'] * 12),
    crec=round(100 * (_v26 / _v25 - 1), 1) if _v25 else None,
    v25=round(_v25), v26=round(_v26),
    ventana=f"enero–{_mesesn[_H-1]}",
    canales=[dict(canal=n, v25=round(a), v26=round(c),
                  pct=round(100*(c/a-1), 1) if a else None) for n, a, c in _comp],
    fuera=[dict(canal=n, motivo=m) for n, m in _fuera],
    cobertura=round(100 * _vm_comp / payload['canalesMes'], 1) if payload['canalesMes'] else 0)

for _k, _f in (('asinYoY','asin_yoy.json'), ('asinYoyMeta','asin_yoy_meta.json'), ('asinFR','asin_yoy_fr.json'), ('inv','inventario.json'), ('pnl','pnl.json'), ('canal','canal.json'), ('vinfer','vinfer_pl.json'), ('adsYoY','ads_yoy.json'), ('adsAsin','ads_asin_2025.json'), ('roi','roi.json'), ('ritmo','ritmo.json'), ('asinMes','asin_mes.json'), ('adsPais','ads_pais.json'), ('b2b','b2b.json'), ('makro','makro.json'), ('paises','paises.json'), ('ritmoPais','ritmo_pais.json'), ('comparativa','comparativa.json'), ('margArcos','margen_arcos.json')):
    try:
        payload[_k] = json.load(open(_f, encoding='utf-8'))
    except FileNotFoundError:
        payload[_k] = None

try:
    payload['ads'] = json.load(open('ads_summary.json', encoding='utf-8'))
except FileNotFoundError:
    payload['ads'] = None

tpl = open('dashboard_template.html', encoding='utf-8').read()
out = tpl.replace('/*__DATA__*/null', json.dumps(payload, ensure_ascii=False))
# Sello de version visible en la cabecera. Esta aqui porque se perdieron casi
# dos horas discutiendo si el panel publicado estaba actualizado: el servidor
# tenia la version nueva y el navegador seguia sirviendo la vieja, y no habia
# forma de saberlo mirando la pagina. Ahora si.
import datetime as _dt
out = out.replace('__BUILD__', _dt.datetime.now().strftime('%d-%b-%Y %H:%M'))
open('dashboard.html', 'w', encoding='utf-8').write(out)
print(f"dashboard.html generado · {len(months)} meses ({months[0]} → {months[-1]}) · "
      f"{sum(t['v'] for t in total):,.0f} EUR · {len(bbloss)} ASINs con BuyBox bajo")
