#!/usr/bin/env python3
"""Comprueba ficheros recien descargados ANTES de meterlos en el panel.

   python3 comprobar.py fichero1.csv fichero2.csv ...

   Existe porque el constructor de informes de Amazon se queda pegado al
   ultimo rango guardado y devuelve el MISMO export aunque cambies el mes en
   el desplegable. Ha pasado dos veces en este proyecto: tres ficheros "de
   2025" que eran de 2026, y tres descargas seguidas de un mes de Italia que
   eran byte a byte el mismo fichero. Las dos veces se descubrio tarde, y la
   segunda despues de que el dueño los mandara tres veces.

   Para cada fichero dice: si duplica a otro (del lote o de los ya guardados),
   cuanto vale neto, y en que carpeta encaja. Cuesta dos segundos y evita
   meter un mes equivocado en una serie que luego nadie revisa.
"""
import collections, glob, hashlib, os, sys
from parse_br import load

IVA = {'mensual': 'ES', 'fr/mensual': 'FR', 'it/mensual': 'IT',
       'de/mensual': 'DE', 'nl/mensual': 'NL'}

def contenido(p):
    """Huella del CONTENIDO, no de los bytes. Las filas con venta cero se dejan
       fuera: las comparte casi todo el catalogo todos los meses y dispararian
       falsos positivos. Hace falta porque Amazon reempaqueta el mismo export
       con bytes distintos: un fichero llego con SHA nuevo y 160 de 160 filas
       identicas a un mes ya cargado. Comparar solo SHA no basta."""
    try:
        return frozenset((r['child'], round(r['sales'], 2), r['units'])
                         for r in load(p) if r['sales'] > 0)
    except Exception:
        return None

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''): h.update(b)
    return h.hexdigest()

# todo lo que ya esta guardado, por huella
GUARDADO = {}
CONTENIDOS = []
for carpeta in list(IVA) + ['parcial']:
    for f in glob.glob(f'{carpeta}/*.csv'):
        GUARDADO.setdefault(sha(f), []).append(f)
        c = contenido(f)
        if c: CONTENIDOS.append((f, c))

def igual_a(c):
    """Devuelve (fichero, solape) del mes guardado que mas se parece, si el
       solape pasa del 95%: por debajo de eso son meses distintos que comparten
       catalogo."""
    if not c: return None
    mejor, pct = None, 0.0
    for f, g in CONTENIDOS:
        if not g: continue
        p = len(c & g) / max(len(c), len(g))
        if p > pct: mejor, pct = f, p
    return (mejor, pct) if pct >= 0.95 else None

nuevos = sys.argv[1:]
if not nuevos:
    print(__doc__); sys.exit(1)

vistos = {}
print(f"{'fichero':34s}{'neto':>11s}{'uds':>8s}{'filas':>7s}  estado")
print('-' * 86)
dups = 0
for p in nuevos:
    s = sha(p)
    R = load(p)                      # bruto: el IVA depende del mercado
    v = sum(r['sales'] for r in R)
    base = os.path.basename(p)[:32]
    c = contenido(p)
    mismo = igual_a(c)
    if s in GUARDADO:
        est = f"DUPLICA (bytes) {', '.join(GUARDADO[s])}"; dups += 1
    elif mismo:
        est = f"MISMO MES que {mismo[0]} ({mismo[1]:.0%} de filas iguales, bytes distintos)"; dups += 1
    elif s in vistos:
        est = f"DUPLICA a {os.path.basename(vistos[s])} de este lote"; dups += 1
    else:
        est = 'nuevo'
        vistos[s] = p
        if c: CONTENIDOS.append((p, c))
    print(f"{base:34s}{v:11,.0f}{sum(r['units'] for r in R):8,.0f}{len(R):7d}  {est}")

print()
if dups:
    print(f"{dups} fichero(s) repetidos. Vuelve a generarlos CAMBIANDO EL RANGO A MANO:")
    print("  pon un rango muy distinto, aplica, y despues el mes que quieres.")
    print("  El constructor se queda pegado al ultimo rango guardado.")
else:
    print("Todos distintos. Se pueden cargar.")
