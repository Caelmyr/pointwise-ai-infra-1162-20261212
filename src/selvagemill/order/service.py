from base64 import b64decode, b64encode
from pathlib import Path
from tempfile import NamedTemporaryFile

from .contracts import MAX_FILE, Ticket
from .portable import decode, encode


def prepare(name, stock, source, span, previous=None, cursor=None):
    document = Ticket(name, stock.name, stock.width, source, span.begin, span.end, previous, cursor)
    data = encode(document)
    return record(data)


def record(data):
    document, receipt = decode(data)
    return {'order': document.wire(), 'sha256': receipt, 'data': b64encode(data).decode('ascii')}


def checked(bundle):
    text = bundle.get('data')
    if not isinstance(text, str) or len(text) > (MAX_FILE + 2)//3*4:
        raise ValueError('invalid cut envelope')
    raw = b64decode(text, validate=True)
    value = record(raw)
    if value != bundle:
        raise ValueError('cut file and receipt differ')
    return raw


def export(bundle, path):
    raw = checked(bundle)
    target = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def open_file(path):
    with Path(path).open('rb') as handle:
        info = record(handle.read(MAX_FILE + 1))
    return {'sha256': info['sha256'], **info['order']}


def compare(first, second):
    old, new = open_file(first), open_file(second)
    if (old['stock'], old['width']) != (new['stock'], new['width']):
        raise ValueError('cut files refer to different stock')
    common = max(0, min(old['end'],new['end']) - max(old['begin'],new['begin']))
    return {'original': old['ticket'], 'other': new['ticket'], 'same_bytes': old['sha256']==new['sha256'],
            'same_source': old['source']==new['source'], 'overlap': common,
            'handoff': new['previous']==old['sha256'], 'original_length': old['end']-old['begin'],
            'other_length': new['end']-new['begin']}


def manifest(orders):
    return [{'ticket': name, 'sha256': bundle['sha256'], 'source': bundle['order']['source'],
             'span': [bundle['order']['begin'],bundle['order']['end']], 'previous': bundle['order']['previous']}
            for name, bundle in sorted(orders.items())]


def ancestry(orders, name):
    if not isinstance(name,str) or name not in orders:
        raise ValueError('unknown descendant cut instruction')
    lineage = []
    seen = set()
    by_checksum = {value['sha256']:value for value in orders.values()}
    current = orders[name]
    while current is not None:
        ticket = current['order']
        receipt = current['sha256']
        if receipt in seen:
            raise ValueError('cycle in cut instructions')
        seen.add(receipt)
        lineage.append({'ticket':ticket['ticket'],'sha256':receipt,'source':ticket['source'],
                        'span':[ticket['begin'],ticket['end']]})
        if ticket['previous'] is None:
            break
        current = by_checksum.get(ticket['previous'])
        if current is None:
            return {'ticket':name,'chain':lineage,'missing':ticket['previous']}
    return {'ticket':name,'chain':lineage,'missing':None}


def cross_check(bundle, stock, expected):
    independent = record(checked(bundle))
    row = independent['order']
    return {'matches_stock':(row['stock'],row['width'])==(stock.name,stock.width),
            'matches_survey':row['source']==expected,'valid_file':True,
            'extent':[row['begin'],row['end']],'sha256':independent['sha256']}


def origin_index(orders):
    by_source = {}
    for order in manifest(orders):
        record = by_source.setdefault(order['source'],{'orders':[],'length':0,'continuations':0})
        record['orders'].append(order['ticket'])
        record['length'] += order['span'][1]-order['span'][0]
        record['continuations'] += order['previous'] is not None
    return [{'source':source, **details} for source,details in sorted(by_source.items())]
