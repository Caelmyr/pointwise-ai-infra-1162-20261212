from .contracts import Stock
from .identity import consolidate, digest, scan


def accept(stock, current, request):
    packet = scan(request, stock.width)
    normalized = packet.wire()
    old = current.get(packet.worker)
    if old is None or old['revision'] < packet.revision:
        updated = {**current, packet.worker: normalized}
        consolidate(updated, stock.width)
        return updated, {'status': 'revised' if old else 'entered', **normalized}
    if old['revision'] > packet.revision:
        return current, {'status': 'stale', **old}
    if old != normalized:
        raise ValueError('same scan revision has different observations')
    return current, {'status': 'retry', **old}


def inventory(stock: Stock, current):
    defects, claims = consolidate(current, stock.width)
    body = {'stock': stock.wire(), 'defects': [row.wire() for row in defects], 'scanned': bool(current)}
    workers = [current[name] for name in sorted(current)]
    return {**body, 'key': digest(body), 'workers': workers, 'claims': claims}


def trace(book, start, stop):
    size = book['stock']['width']
    if type(start) is not int or type(stop) is not int or not 0 <= start <= stop <= size:
        raise ValueError('survey interval outside stock')
    rows = [{'id': name, 'position': x, 'penalty': penalty, 'workers': book['claims'][name]}
            for name, x, penalty in book['defects'] if start <= x < stop]
    return {'source': book['key'], 'span': [start, stop], 'observations': rows,
            'shared': [row['id'] for row in rows if len(row['workers']) > 1]}


def revisions(previous, current):
    before = {name: (x, penalty) for name, x, penalty in previous['defects']}
    after = {name: (x, penalty) for name, x, penalty in current['defects']}
    changes = []
    for name in sorted(before.keys() | after.keys()):
        a, b = before.get(name), after.get(name)
        if a != b:
            changes.append({'id': name, 'previous': a, 'current': b})
    return {'previous': previous['key'], 'current': current['key'], 'changes': changes}


def worker_report(book, name):
    workers = {packet['worker']: packet for packet in book['workers']}
    if name not in workers:
        raise ValueError('worker has no scan')
    packet = workers[name]
    rows = packet['rows']
    return {'worker': name, 'revision': packet['revision'], 'count': len(rows),
            'observations': rows, 'shared_count': sum(len(book['claims'][r[0]]) > 1 for r in rows),
            'positions': sorted({r[1] for r in rows})}


def density(book, pitch):
    width = book['stock']['width']
    if type(pitch) is not int or not 1 <= pitch <= width:
        raise ValueError('survey pitch outside stock')
    count = (width+pitch-1)//pitch
    bins = [set() for _ in range(count)]
    for name,position,_ in book['defects']:
        bins[position//pitch].add(name)
    result = []
    for i, names in enumerate(bins):
        result.append({'begin':i*pitch,'end':min(width,(i+1)*pitch),
                       'count':len(names),'workers':sorted({w for name in names for w in book['claims'][name]})})
    return {'source':book['key'],'sections':result}


def intake_readiness(book):
    active = [row['worker'] for row in book['workers'] if row['rows']]
    blank = [row['worker'] for row in book['workers'] if not row['rows']]
    positions = {x for _, x, _ in book['defects']}
    return {'source':book['key'],'submitted':len(active)+len(blank),'occupied':len(positions),
            'empty_surveys':blank,'marked_surveys':active,
            'min_position':min(positions,default=None),'max_position':max(positions,default=None)}
