import collections
import glob
import os
import re
BRAND_RULES = [
    ('Vinfermaton',  r'VINFERMAT[OÓ]N'),
    ('Bioleaf',      r'BIOLEAF'),
    ('Vincare',      r'VINCARE'),
    ('Wins',         r'\bWINS\b'),
    ('Vinfer',       r'\bVINFER\b'),
    ('Cuperinox',    r'CUPERINOX'),
    ('Arcos',        r'\bARCOS\b'),
    ('Hendi',        r'\bHENDI\b'),
    ('Xpartan',      r'XPARTAN'),
    ('Tradineur',    r'TRADINEUR'),
    ('La Garrafita', r'LA\s*GARRAFITA|LAGARRAFI[TR]A'),
    ('Maton',        r'\bMATON\b'),
]
# proveedor -> marcas
SUPPLIER = {
    'Arcos':'Arcos', 'Hendi':'Hendi', 'Cuperinox':'Cuperinox',
    'Vinfermaton':'Vinfer (grupo)', 'Wins':'Vinfer (grupo)', 'Vinfer':'Vinfer (grupo)',
    'Bioleaf':'Vinfer (grupo)', 'Vincare':'Vinfer (grupo)',
    'Xpartan':'Otros', 'Tradineur':'Otros', 'La Garrafita':'Otros',
    'Maton':'Otros', 'Sin marca':'Otros',
}
_MAPA = None
_DIR = os.path.dirname(os.path.abspath(__file__))


def _por_texto(row):
    """Solo las reglas de texto. Lo usa herencia(), que no puede llamar a
    brand() sin entrar en recursion infinita."""
    hay = (row['title'] + ' ' + row['sku']).upper()
    for name, pat in BRAND_RULES:
        if re.search(pat, hay):
            return name
    return 'Sin marca'


def _mapa_herencia():
    """Mapa child -> marca construido una sola vez con TODOS los informes
    del repo. Se carga perezosamente: un script que no clasifique nada no
    paga el coste."""
    global _MAPA
    if _MAPA is not None:
        return _MAPA
    _MAPA = {}                      # cortafuegos de reentrada
    import parse_br
    filas = []
    for pat in ('mensual/*.csv', 'parcial/*.csv'):
        for ruta in sorted(glob.glob(os.path.join(_DIR, pat))):
            try:
                filas += parse_br.load(ruta)
            except Exception:
                pass
    if filas:
        _MAPA = herencia(filas)
    return _MAPA


def brand(row):
    """Marca de una fila. Si el titulo no la dice, se hereda de los
    hermanos bajo el mismo ASIN padre.

    Amazon crea variantes nuevas sin la marca en el titulo y el parcial
    que llega no trae columna SKU, asi que el texto no basta. Sin esto,
    27 ASIN y 18.701 EUR del acumulado de diciembre de 2026 caian en
    'Sin marca' en los 18 scripts que llamaban a brand() directo
    (pl.py, canal.py, asin_yoy.py, inv.py entre ellos), mientras las
    pestanas que ya usaban marca_de() los clasificaban bien. El panel
    decia dos cosas distintas del mismo negocio."""
    b = _por_texto(row)
    if b != 'Sin marca':
        return b
    hijo = row.get('child') if hasattr(row, 'get') else None
    if hijo:
        return _mapa_herencia().get(hijo, 'Sin marca')
    return 'Sin marca'


def herencia(rows):
    """child -> marca, para los hijos que brand() no clasifica.
    Hereda la marca de sus hermanos bajo el mismo ASIN padre cuando todos
    coinciden. Amazon crea variantes nuevas sin la marca en el titulo, y
    sin esto caen en 'Sin marca' aunque su familia este clasificada.
    Pasa TODOS los meses disponibles: cuantos mas hermanos, mas cobertura."""
    por_padre = collections.defaultdict(set)
    for r in rows:
        b = _por_texto(r)
        if b != 'Sin marca' and r.get('parent'):
            por_padre[r['parent']].add(b)
    out = {}
    for r in rows:
        if _por_texto(r) != 'Sin marca': continue
        hs = por_padre.get(r.get('parent'), set())
        if len(hs) == 1:
            out[r['child']] = next(iter(hs))
    return out


def marca_de(row, mapa=None):
    """brand() con la herencia por padre aplicada."""
    b = brand(row)
    if b != 'Sin marca' or not mapa: return b
    return mapa.get(row.get('child'), b)
