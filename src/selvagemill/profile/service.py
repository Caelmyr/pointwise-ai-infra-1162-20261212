from collections import Counter

from .contracts import Margin
from .ridge import combined, lower_line


def fragment(margin: Margin, start, end):
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= margin.width:
        raise ValueError('profile window outside stock')
    values = [{'position': p, 'margin': margin.values[p], 'cuttable': margin.allows(p)} for p in range(start, end)]
    return {'source': margin.source, 'range': [start, end], 'values': values}


def compare(old, new):
    if old.width != new.width:
        raise ValueError('profiles use different stock widths')
    changed = []
    for position, (first, second) in enumerate(zip(old.values, new.values)):
        if first != second or old.allows(position) != new.allows(position):
            changed.append({'position': position, 'before': first, 'after': second,
                            'was_cuttable': old.allows(position), 'cuttable': new.allows(position)})
    return {'before': old.source, 'after': new.source, 'changes': changed}


def table(margin, stride):
    if type(stride) is not int or not 1 <= stride <= margin.width:
        raise ValueError('profile stride outside stock')
    blocks = []
    for start in range(0, margin.width, stride):
        end = min(start + stride, margin.width)
        observed = [v for v in margin.values[start:end] if v is not None]
        blocks.append({'start': start, 'end': end, 'minimum': min(observed, default=None),
                       'maximum': max(observed, default=None),
                       'clear': sum(margin.allows(p) for p in range(start, end))})
    return {'source': margin.source, 'blocks': blocks}


def coverage(margin):
    cuttable = sum(margin.allows(p) for p in range(margin.width))
    labels = Counter(value for value in margin.values if value is not None)
    return {'source': margin.source, 'cuttable': cuttable, 'protected': margin.width-cuttable,
            'bins': [{'value': key, 'count': labels[key]} for key in sorted(labels)], 'scanned': margin.scanned}


def explain(book, position):
    width = book['stock']['width']
    if type(position) is not int or not 0 <= position < width:
        raise ValueError('position outside stock')
    ranked = [{'id': name, 'distance': position-x, 'penalty': p, 'cost': (position-x)**2+p}
              for name, x, p in book['defects']]
    return {'source': book['key'], 'position': position, 'observations': sorted(ranked, key=lambda r: (r['cost'], r['id']))}


def bands(margin, upper):
    if not isinstance(upper,list) or len(upper)>24:
        raise ValueError('provide up to 24 ascending margin limits')
    prior = -1
    for limit in upper:
        if type(limit) is not int or limit <= prior:
            raise ValueError('margin limits must be ascending nonnegative integers')
        prior = limit
    from bisect import bisect_left

    bands = [0]*(len(upper)+1)
    absent = 0
    for value in margin.values:
        if value is None:
            absent += 1
        else:
            bands[bisect_left(upper,value)] += 1
    return {'source':margin.source,'limits':upper,'counts':bands,'unmeasured':absent}


def worst(margin, start, end):
    view = fragment(margin,start,end)
    blocked = [row for row in view['values'] if not row['cuttable']]
    known = [row for row in view['values'] if row['margin'] is not None]
    lowest = min((row['margin'] for row in known),default=None)
    return {'source':margin.source,'range':view['range'], 'minimum':lowest,
            'minimum_cells':[row['position'] for row in known if row['margin']==lowest],
            'protected_count':len(blocked), 'first_protected':blocked[0]['position'] if blocked else None}


def transitions(margin, start, end):
    view = fragment(margin,start,end)
    state = None
    edges = []
    for row in view['values']:
        if row['cuttable'] != state:
            edges.append({'position':row['position'],'clear':row['cuttable']})
            state = row['cuttable']
    return {'source':margin.source,'range':view['range'],'edges':edges}


def profile_at(book, requested):
    if not isinstance(requested,list) or len(requested)>128:
        raise ValueError('provide up to 128 coordinates')
    margin = combined(book)
    rows = []
    for x in requested:
        if type(x) is not int or not 0 <= x < margin.width:
            raise ValueError('requested coordinate outside stock')
        rows.append({'position':x, 'margin':margin.values[x], 'clear':margin.allows(x)})
    return {'source':margin.source, 'marks':rows, 'unscanned':not margin.scanned}
