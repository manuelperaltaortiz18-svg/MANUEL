"""Margen por producto en los dos canales.
   FBM = tu coste de envio propio (columna 'AMZ. PRIME' del Excel, media 3,30).
   FBA = tarifa de Amazon, pendiente de cargar SKU a SKU.
   Precio = precio medio REALMENTE cobrado en 2026 (venta/uds)."""
import csv, re, collections, json
from parse_br import load
from brands import brand
from pl import COSTES, V, A, SKU2ASIN

RATE     = 0.1545   # comision observada
FBM_DEF  = 3.30     # media declarada de tu envio propio
IVA      = 1.21

# Filas de la hoja original cuyo COSTE esta en BRUTO: son las que llevan la
# columna K (= coste x 17,5%, el IVA soportado que se devuelve al margen).
# El resto de la hoja ya guarda el coste neto (coste x 1,21 da importe redondo).
BRUTO_HOJA = {'19301','19302','19303','19304','19305','20251','20271','20250_SC',
              '11012_24','11012_12','11012_6','28018','28001','28003','28005',
              '28007','28009'}
# Marcas que aun no tocamos: sus costes quedan como estan
FUERA = {'SARTEN 20CM','SARTEN 22CM','SARTEN 24CM','SARTEN26CM','SARTEN28CM',
         'SARTEN 24CM WOK','SARTEN 26CM WOK','SARTEN 28CM WOK',
         'PACK 20+24','PACK 24+28','PACK 20+24+28'}
# Tarifas FBA reales, a rellenar segun las vayas sacando:  {'SKU': 4.12, ...}
FBA_TARIFA = {}

def norm(s): return re.sub(r'[^A-Z0-9]', '', s.upper())

def ventas(base):
    """Venta del año de una referencia de coste.

    Antes sumaba de V, que esta indexado por SKU, y los exports mensuales que
    llegan sin columna SKU no entran ahi: octubre, noviembre y el parcial de
    diciembre se quedaban fuera y la pestaña publicaba una fraccion de las
    unidades reales (el 20251 salia con 40 unidades cuando lleva 692).
    Ahora la venta sale de A, que esta indexado por ASIN y si recoge todos los
    meses, y se reparte entre los SKU que viven en ese ASIN segun el peso que
    tienen en los meses que si traen SKU, para no contar dos veces una ficha
    con varias variantes de coste."""
    nb = norm(base); u = v = 0.0; hit = []
    for s in V:
        ns = norm(s)
        if (ns == nb
            or re.fullmatch(r'F?' + re.escape(nb) + r'(FBA|FBM|US|USS|CAJA|PP|PREMIUM|PACK|\d{0,3})?', ns)
            or (nb == '2210522106' and re.fullmatch(r'F?22105(Y|PACK)?22106(PACK)?', ns))):
            hit.append(s)
    for s in hit:
        asin = SKU2ASIN.get(s) or V[s].get('asin')
        if not asin or asin not in A:
            u += V[s]['u']; v += V[s]['v']; continue
        tot = sum(A[asin]['skus'].values())
        peso = (A[asin]['skus'].get(s, 0) / tot) if tot else 1.0
        u += A[asin]['u'] * peso; v += A[asin]['v'] * peso
    return u, v, hit

# --- catalogo de costes: hoja original + altas nuevas ---
CAT = {}
for cs, d in COSTES.items():
    bruto = cs in BRUTO_HOJA
    CAT[cs] = dict(sku=cs, coste=d['COSTE']/IVA if bruto else d['COSTE'],
                   coste_dado=d['COSTE'], neteado=bruto,
                   fbm=d['FBA'], fuente='hoja', fuera=cs in FUERA)
for r in csv.DictReader(open('costes/nuevos.tsv', encoding='utf-8'), delimiter='\t'):
    if r['COSTE'].strip() == '-':
        CAT[r['SKU_COSTE']] = dict(sku=r['SKU_COSTE'], baja=True, nota=r['NOTA']); continue
    her = r['FBA_HEREDADA_DE'].strip()
    fbm = COSTES[her]['FBA'] if her in COSTES else None
    # los costes que me pasas vienen en BRUTO: se netean aqui
    CAT[r['SKU_COSTE']] = dict(sku=r['SKU_COSTE'], coste=float(r['COSTE'])/IVA,
                               coste_dado=float(r['COSTE']), neteado=True,
                               fbm=fbm, fuente='alta', nota=r['NOTA'], fuera=False)

filas = []
for cs, c in CAT.items():
    if c.get('baja'):
        u, v, _ = ventas(cs)
        filas.append(dict(sku=cs, baja=True, uds=round(u), venta=round(v), nota=c['nota']))
        continue
    u, v, hit = ventas(cs)
    if u == 0: continue
    p = v / u
    iva = p * 0.21 / 1.21
    fee = p * RATE
    neto = p - iva
    base = neto - fee - c['coste']            # margen ANTES de logistica
    fbm = c['fbm'] if c['fbm'] is not None else FBM_DEF
    fbm_sup = c['fbm'] is None
    m_fbm = base - fbm
    tfba = FBA_TARIFA.get(cs)
    m_fba = base - tfba if tfba is not None else None
    ref = V[hit[0]]
    filas.append(dict(
        sku=cs, skus=', '.join(sorted(hit)), title=ref['title'][:80], brand=ref['brand'],
        uds=round(u), venta=round(v, 2), precio=round(p, 2),
        coste=round(c['coste'], 3), coste_dado=round(c.get('coste_dado', c['coste']), 3),
        neteado=c.get('neteado', False), fuera=c.get('fuera', False),
        fee=round(fee, 3), iva=round(iva, 3), neto=round(neto, 3),
        base=round(base, 3),                              # margen antes de logistica
        envio_fbm=round(fbm, 2), fbm_supuesto=fbm_sup,
        m_fbm=round(m_fbm, 3), pct_fbm=round(100*m_fbm/neto, 1),
        contrib_fbm=round(m_fbm*u, 2),
        tarifa_fba=tfba,
        m_fba=round(m_fba, 3) if m_fba is not None else None,
        pct_fba=round(100*m_fba/neto, 1) if m_fba is not None else None,
        equilibrio=round(fbm, 2),     # tarifa FBA a la que empata con tu envio
        fuente=c['fuente'], baja=False))
# --- lo que vende y NO tiene coste declarado ---------------------------------
# Antes estos productos no salian en ninguna parte de la pestaña: el 20294, que
# es el segundo producto de Cuperinox del año con 131.453 EUR, simplemente no
# existia porque no esta en la hoja de costes. Omitir en silencio lo que mas
# vende es peor que mostrarlo sin margen, asi que entran con coste a null y el
# panel los marca como "sin coste" para que se vea que faltan por cargar.
_cubiertos = set()
for _c in CAT.values():
    for _s in ventas(_c['sku'])[2]:
        _a = SKU2ASIN.get(_s) or V.get(_s, {}).get('asin')
        if _a: _cubiertos.add(_a)
# El nombre de la fila tiene que ser el SKU, no el ASIN: buscando "20294" en la
# pestaña no salia nada porque la fila se llamaba "B0HPKNX59C". Los Business
# Report sin columna SKU no dicen de que SKU viene un ASIN, pero el informe de
# inventario de la cuenta si: ahi esta el SKU de cada ficha publicada.
try:
    _A2S = json.load(open('costes/asin_sku.json', encoding='utf-8'))
except Exception:
    _A2S = {}
for _a, _d in A.items():
    if _a in _cubiertos or _d['brand'] != 'Cuperinox' or not _d['u']:
        continue
    _p = _d['v'] / _d['u']
    filas.append(dict(
        sku=(', '.join(sorted(_d['skus'])) or _A2S.get(_a) or _a), skus=_a, title=_d['title'],
        brand=_d['brand'], uds=int(_d['u']), venta=round(_d['v'], 2),
        precio=round(_p, 2), coste=None, coste_dado=None, neteado=False,
        fuera=False, fee=round(RATE * _p, 3), iva=round(_p - _p / IVA, 3),
        neto=round(_p / IVA - RATE * _p, 3), base=None,
        envio_fbm=FBM_DEF, fbm_supuesto=True, m_fbm=None, pct_fbm=None,
        contrib_fbm=0, tarifa_fba=None, m_fba=None, pct_fba=None,
        equilibrio=None, fuente='sin coste', baja=False))

filas.sort(key=lambda f: -(f.get('contrib_fbm') or 0))

if __name__ == '__main__':
    # el resumen solo puede sumar lo que tiene coste; las filas 'sin coste'
    # estan en el JSON para que se vean en el panel, pero no en los totales
    act = [f for f in filas if not f['baja'] and f['coste'] is not None]
    sup = [f for f in act if f['fbm_supuesto']]
    T = dict(u=sum(f['uds'] for f in act), v=sum(f['venta'] for f in act),
             neto=sum(f['neto']*f['uds'] for f in act),
             base=sum(f['base']*f['uds'] for f in act),
             log=sum(f['envio_fbm']*f['uds'] for f in act),
             c=sum(f['contrib_fbm'] for f in act))
    print("MARGEN POR PRODUCTO — escenario FBM (tu envio propio)\n")
    print(f"  SKUs con venta        : {len(act)}")
    print(f"  Unidades              : {T['u']:,.0f}")
    print(f"  Venta (con IVA)       : {T['v']:,.0f} EUR")
    print(f"  Venta neta            : {T['neto']:,.0f} EUR")
    print(f"  Margen antes logistica: {T['base']:,.0f} EUR ({100*T['base']/T['neto']:.1f}% s/neto)")
    print(f"  Coste de envio propio : {T['log']:,.0f} EUR ({100*T['log']/T['neto']:.1f}% s/neto)")
    print(f"  CONTRIBUCION FBM      : {T['c']:,.0f} EUR ({100*T['c']/T['neto']:.1f}% s/neto)")
    print(f"\n  La logistica se lleva el {100*T['log']/T['base']:.0f}% de tu margen antes de enviar nada.")
    print(f"  FBM supuesto en {len(sup)} SKUs ({sum(f['uds'] for f in sup):,.0f} uds).\n")
    h = (f"{'SKU':<13}{'Uds':>6}{'Precio':>8}{'Coste':>7}{'Comis':>7}{'Mg s/log':>9}"
         f"{'Envio':>7}{'Mg FBM':>8}{'%':>5}{'Contrib':>9}{'FBA empata si <':>16}")
    print(h); print('-'*len(h))
    for f in act[:16]:
        print(f"{f['sku']:<13}{f['uds']:>6,}{f['precio']:>8.2f}{f['coste']:>7.2f}{f['fee']:>7.2f}"
              f"{f['base']:>9.2f}{f['envio_fbm']:>7.2f}{f['m_fbm']:>8.2f}{f['pct_fbm']:>4.0f}%"
              f"{f['contrib_fbm']:>9,.0f}{f['equilibrio']:>15.2f} ")
    print('  ...')
    for f in act[-5:]:
        print(f"{f['sku']:<13}{f['uds']:>6,}{f['precio']:>8.2f}{f['coste']:>7.2f}{f['fee']:>7.2f}"
              f"{f['base']:>9.2f}{f['envio_fbm']:>7.2f}{f['m_fbm']:>8.2f}{f['pct_fbm']:>4.0f}%"
              f"{f['contrib_fbm']:>9,.0f}{f['equilibrio']:>15.2f} ")
    print("\nDONDE LA LOGISTICA SE COME MAS DE LA MITAD DEL MARGEN (candidatos a FBA o a subir precio)\n")
    peor = sorted([f for f in act if f['base'] > 0 and f['uds'] > 30],
                  key=lambda f: -f['envio_fbm']/f['base'])[:12]
    print(f"{'SKU':<13}{'Uds':>6}{'Precio':>8}{'Mg s/log':>9}{'Envio':>7}{'% del mg':>10}{'Mg FBM':>8}{'%neto':>7}")
    for f in peor:
        print(f"{f['sku']:<13}{f['uds']:>6,}{f['precio']:>8.2f}{f['base']:>9.2f}{f['envio_fbm']:>7.2f}"
              f"{100*f['envio_fbm']/f['base']:>9.0f}%{f['m_fbm']:>8.2f}{f['pct_fbm']:>6.0f}%")
    json.dump(filas, open('canal.json', 'w'), ensure_ascii=False)
    print(f"\n-> canal.json ({len(filas)} filas)")
