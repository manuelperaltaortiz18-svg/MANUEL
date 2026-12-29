#!/usr/bin/env python3
"""Un solo comando para regenerar el panel entero: python3 actualizar.py

   Existe porque regenerar a mano se olvida. Ha pasado: pnl.json llego a ir un
   8,3% desfasado y hendi_total.json publicaba 68.795 EUR/mes cuando el dato
   real eran 62.995, de modo que el panel y los informes decian cosas
   distintas del mismo negocio.

   Hace tres cosas:
     1. Ejecuta cada script en orden de dependencia y para si uno falla.
     2. Comprueba frescura: si un JSON es mas viejo que cualquiera de sus
        ficheros de entrada, lo avisa en rojo. Es la red de seguridad.
     3. Construye dashboard.html al final y recuerda que falta por cargar.
"""
import glob, json, os, subprocess, sys, time

def _reciente():
    """El dia del parcial mas reciente, p.ej. '2026-12-28'."""
    p = sorted(glob.glob('parcial/*.csv'))
    return os.path.basename(p[-1])[:-4] if p else ''

# script -> (salidas, patrones de entrada)
PASOS = [
    ('asin_yoy.py',    ['asin_yoy.json','asin_yoy_fr.json'], ['mensual/*.csv','fr/*.csv','brands.py','parse_br.py']),
    ('ritmo.py',       ['ritmo.json'],        ['parcial/*.csv','mensual/*.csv','brands.py','parse_br.py']),
    ('asin_mes.py',    ['asin_mes.json'],     ['parcial/*.csv','mensual/*.csv','brands.py','parse_br.py']),
    ('inv.py',         ['inventario.json'],   ['mensual/*.csv','parcial/*.csv','inv/*.xlsx']),
    ('pl.py',          ['pnl.json'],          ['mensual/*.csv','costes/margenes.tsv']),
    ('canal.py',       ['canal.json'],        ['mensual/*.csv','parcial/*.csv','costes/nuevos.tsv','costes/margenes.tsv']),
    ('margen_arcos.py',['margen_arcos.json'],['mensual/*.csv','parcial/*.csv','costes/arcos_tarifa.json','brands.py','parse_br.py']),
    ('vinfer_pl.py',   ['vinfer_pl.json'],    ['mensual/*.csv','costes/vinfer_raw/*.xlsx']),
    ('hendi.py',       [],                    ['mensual/*.csv','costes/hendi_raw/*.xlsx']),
    ('hendi_total.py', ['hendi_total.json'],  ['mensual/*.csv','costes/hendi_raw/*.xlsx','makro_raw/*.xlsx']),
    # OJO: ads.py solo imprime, no escribe JSON. ads_summary.json esta a mano y
    # ningun script lo regenera, asi que no se le puede exigir frescura: se
    # declara aparte, en SIN_FUENTE.
    ('ads.py',         [],                    ['ads/*.csv','mensual/*.csv']),
    ('ads_maestro.py', ['ads_summary.json'],  ['ads/maestro/*.csv','mensual/*.csv','parcial/*.csv']),
    ('ads_pais.py',    ['ads_pais.json'],     ['ads/terminos/*.csv']),
    ('roi.py',         ['roi.json'],          ['ads/*.csv','mensual/*.csv']),
    ('b2b.py',         ['b2b.json'],          ['b2b_raw/*.xlsx']),
    ('makro.py',       ['makro.json'],        ['makro_raw/*.xlsx']),
    ('comparativa.py', ['comparativa.json'], ['mensual/*.csv','fr/mensual/*.csv','it/mensual/*.csv','de/mensual/*.csv','nl/mensual/*.csv']),
    ('paises.py',      ['paises.json'],       ['mensual/*.csv','fr/mensual/*.csv','it/mensual/*.csv','de/mensual/*.csv','nl/mensual/*.csv']),
    ('ritmo_pais.py',  ['ritmo_pais.json'],  ['parcial/*.csv','fr/parcial/*.csv','it/parcial/*.csv','de/parcial/*.csv','nl/parcial/*.csv','mensual/*.csv','fr/mensual/*.csv','it/mensual/*.csv']),
]

# JSON que alimentan el panel y que NINGUN script sabe reconstruir. Es la deuda
# mas peligrosa del repo: el panel publica un numero que nadie puede volver a
# calcular, y cuando la conversacion da otro, no hay forma de saber cual vale.
SIN_FUENTE = []   # ads_summary.json ya lo genera ads_maestro.py

# ficheros que el panel NO lee todavia, para que no se queden olvidados en el repo
HUERFANOS = [

    ('ads/estructura/*.csv', 'presupuestos, estado de entrega y top de busquedas',
     'no hay script que lo lea: presupuesto por campaña y top de busquedas quedan fuera del panel.'),
]

R, V, N = '\033[31m', '\033[33m', '\033[0m'
if not sys.stdout.isatty(): R = V = N = ''

def mtime(pats):
    t, f = 0, None
    for p in pats:
        for x in glob.glob(p):
            if os.path.getmtime(x) > t: t, f = os.path.getmtime(x), x
    return t, f

fallos, avisos = [], []
print("REGENERANDO EL PANEL\n")
for script, salidas, entradas in PASOS:
    if not os.path.exists(script):
        avisos.append(f"{script} no existe"); print(f"  {V}· {script:16s} no existe{N}"); continue
    r = subprocess.run([sys.executable, script], capture_output=True, text=True)
    if r.returncode:
        fallos.append(script)
        print(f"  {R}✗ {script:16s} FALLO{N}")
        print('    ' + (r.stderr.strip().splitlines() or ['sin stderr'])[-1][:150])
        continue
    print(f"  ✓ {script:16s} " + ', '.join(salidas or ['(solo imprime)']))

print("\nCOMPROBACION DE FRESCURA")
for script, salidas, entradas in PASOS:
    te, fe = mtime(entradas)
    for s in salidas:
        if not os.path.exists(s):
            print(f"  {R}✗ {s:22s} no se ha generado{N}"); fallos.append(s); continue
        ts = os.path.getmtime(s)
        if ts < te:
            print(f"  {R}✗ {s:22s} mas viejo que {fe}{N}"); fallos.append(s)
        else:
            print(f"  ✓ {s:22s} al dia ({time.strftime('%H:%M', time.localtime(ts))})")

# Por que un paso NO usa el Business Report parcial. Si la razon es el SKU, el
# arreglo no es de codigo: es pedir el export en español, que si lo trae.
NO_USAN = {
    'asin_yoy.py':    'solo si hay parcial equivalente del año anterior con el mismo dia de corte',
    'pl.py':          'necesita SKU y el export por ASIN padre/hijo no lo trae',
    'vinfer_pl.py':   'necesita SKU',
    'hendi.py':       'necesita SKU',
    'hendi_total.py': 'necesita SKU',
    'ads.py':         'solo imprime; la pestaña la alimenta ads_maestro.py',
    'paises.py':      'series por mercado con meses CERRADOS; un parcial rompe la comparacion',
    'ritmo_pais.py':  None,   # SI lo usa: es la pestaña del mes en curso por mercado
    'comparativa.py': 'solo meses cerrados: un mes a medias no se compara con uno entero',
    'ads_pais.py':    'no cruza con venta, solo con el informe de publicidad',
    'roi.py':         'compara años cerrados',
    'b2b.py':         'otro canal',
    'makro.py':       'otro canal',
}

par = sorted(glob.glob('parcial/*.csv'))
if par:
    print(f"\nQUE HA HECHO CON {os.path.basename(par[-1])}")
    print("  (cuando llega un Business Report se actualiza TODO lo que pueda comerlo,")
    print("   no solo la primera pestaña)")
    for script, salidas, entradas in PASOS:
        if not os.path.exists(script): continue
        if any('parcial' in e for e in entradas):
            print(f"  ✓ {script:16s} {', '.join(salidas) or '(solo imprime)'}")
        else:
            print(f"  {V}· {script:16s} no lo usa — {NO_USAN.get(script,'revisar')}{N}")
    print(f"  ✓ {'build_dashboard':16s} serie mensual, BuyBox perdido (el parcial entra en el agregado)")

# Cobertura: hasta que fecha llega CADA pestaña. La comprobacion de frescura
# mira fechas de fichero; esta mira la VENTANA DE DATOS, que es distinta: un
# JSON puede estar recien generado y cubrir solo hasta septiembre. El dueño ha
# tenido que ir encontrando estas una a una, y eso es trabajo mio.
def _j(f):
    try: return json.load(open(f, encoding='utf-8'))
    except Exception: return None

def cobertura():
    out = []
    # Estas dos se apagan cuando el mes en curso cierra: no es un fallo, es lo
    # correcto, y el informe no puede reventar por leerlas vacias.
    d = _j('ritmo.json')
    out.append(('Resumen · ritmo',
                ('sin mes en curso: el ultimo parcial ya es mes cerrado'
                 if not d or d['total'].get('vacio') else f"1-{d['total']['dias']} del mes en curso"),
                True))
    d = _j('asin_yoy_meta.json'); out.append(('ASIN a ASIN', f"{d['ventana']} (comparable) · {d['ventana_hoy']} (hasta hoy)" if d else '?', True))
    d = _j('asin_mes.json')
    out.append(('ASIN del mes',
                ('sin mes en curso' if not d or d['total'].get('vacio')
                 else f"1-{d['total']['dias']}, cortes {d['total']['cortes']}"),
                True))
    d = _j('ads_summary.json');  out.append(('Publicidad', d['periodo'] if d else '?', True))
    # Estas dos comparan 2025 contra 2026 en ventana identica. No van retrasadas:
    # se paran donde se acaba el dato del año anterior. Extenderlas exige el
    # informe de publicidad de 2025 para el mismo tramo, no tocar el script.
    d = _j('ads_pais.json')
    _vh = (d or {}).get('ventana_hoy')
    out.append(('Publicidad por pais', (d.get('ventana','?') if d else '?')
                + ' — ventana identica 25/26'
                + (f' · 2026 hasta hoy: {_vh}' if _vh else ''), 'diseño'))
    d = _j('roi.json');          out.append(('ROI', (d.get('ventana','?') if d else '?')
                                             + ' — ventana identica 25/26', 'diseño'))
    d = _j('inventario.json');   out.append(('Inventario', ' · '.join(d['resumen']['ventanas']) if d else '?', True))
    # Estas se LEEN del propio JSON. Antes estaban escritas aqui a mano y decian
    # "hasta octubre" mientras pl.py iba clavado en enero-septiembre: el informe
    # que debia detectar los retrasos se los inventaba.
    d = _j('pnl.json')
    if d and d.get('ventana'):
        ss = d.get('sin_sku') or []
        out.append(('P&L por producto', d['ventana'].replace('.csv','')
                    + (f"  (sin columna SKU: {', '.join(x.replace('.csv','') for x in ss)}; entran por ASIN)" if ss else ''), True))
    else:
        out.append(('P&L por producto', 'sin ventana declarada en el JSON', False))
    d = _j('hendi_total.json')
    out.append(('Hendi consolidado', d.get('ventana','sin declarar') if d else '?', bool(d and d.get('ventana'))))
    # canal.py y vinfer_pl.py heredan la ventana de pl.py, porque la venta la
    # sacan de ahi. Antes se buscaba un campo 'ventana' que esos JSON no llevan
    # y la pestaña salia marcada como rezagada aunque estuviera al dia.
    try:
        import pl as _pl
        _vent = ', '.join(os.path.basename(x) for x in _pl.FUENTES)
    except Exception:
        _vent = None
    for lbl, f in (('Margenes Cuperinox','canal.json'), ('Margenes Vinfer','vinfer_pl.json')):
        d = _j(f)
        v = (d.get('ventana') if isinstance(d, dict) else None) or _vent
        # al dia si la ventana heredada de pl.py llega al dato mas reciente:
        # estos JSON son listas y nunca van a traer campo 'ventana' propio
        out.append((lbl, (v or 'sin ventana declarada en el JSON').replace('.csv',''),
                    bool(v and _reciente() in v)))
    out.append(('Red comercial', 'fichero interno de comerciales', True))
    out.append(('Makro', 'exports de Makro por año', True))
    d = _j('comparativa.json')
    if d: out.append(('Mes a mes', ' · '.join(f"{x['mercado']} {x['a0']}/{x['a1']}" for x in d), True))
    d = _j('paises.json')
    if d:
        out.append(('Por país', ' · '.join(f"{x['pais']} {len(x['meses'])}m" for x in d), True))
    d = _j('ritmo_pais.json')
    if d and d.get('mercados'):
        det = ' · '.join(f"{x['pais']} {x['ventana']}" + ('' if x['pareado'] else ' (SIN PAREADO)')
                         for x in d['mercados'])
        falta = [x['pais'] for x in d['mercados'] if not x['pareado']]
        out.append(('Ritmo por mercado', det, not falta))
    import parse_br as _pb
    viv = _pb.parciales_vivos()
    out.append(('Serie mensual y BuyBox',
                (f"meses cerrados + {os.path.basename(viv[-1])[:-4]} marcado como parcial"
                 if viv else 'solo meses cerrados'), True))
    return out

par = sorted(glob.glob('parcial/*.csv'))
if par:
    print(f"\nHASTA DONDE LLEGA CADA PESTAÑA   (dato mas reciente: {os.path.basename(par[-1])[:-4]})")
    print("  ✓ al dia · ⊘ limitado por diseño (falta el dato del año anterior) · ✗ rezagado")
    for lbl, ven, ok in cobertura():
        if ok is True:        print(f"  ✓ {lbl:24s}{ven}")
        elif ok == 'diseño':  print(f"  ⊘ {lbl:24s}{ven}")
        else:
            print(f"  {R}✗ {lbl:24s}{ven}  <- NO LLEGA AL DATO MAS RECIENTE{N}")
            avisos.append(lbl)

print("\nJSON DEL PANEL QUE NINGUN SCRIPT REGENERA")
for f, que, por in SIN_FUENTE:
    ed = time.strftime('%d-%b', time.localtime(os.path.getmtime(f))) if os.path.exists(f) else 'no existe'
    print(f"  {R}· {f}  ->  {que}{N}\n      ultimo cambio {ed}. {por}")
    avisos.append(f)

print("\nDATOS EN EL REPO QUE EL PANEL NO LEE")
for pat, que, por in HUERFANOS:
    fs = sorted(glob.glob(pat))
    if fs: print(f"  {V}· {que}{N}\n      {len(fs)} fichero(s), el ultimo {os.path.basename(fs[-1])}\n      {por}")

print("\nCONSTRUYENDO dashboard.html")
r = subprocess.run([sys.executable, 'build_dashboard.py'], capture_output=True, text=True)
print('  ' + (r.stdout.strip() or r.stderr.strip())[:200])
if r.returncode: fallos.append('build_dashboard.py')

print()
if fallos:
    print(f"{R}NO PUBLICAR. Han fallado: {', '.join(dict.fromkeys(fallos))}{N}"); sys.exit(1)
print("Scripts al dia. Publicar dashboard.html al artefacto de siempre.")
if avisos: print(f"{V}Con {len(avisos)} aviso(s) arriba: hay partes del panel que no se regeneran solas.{N}")
print("Recordatorio: el panel lleva costes y margenes, y esta compartido por enlace.")
