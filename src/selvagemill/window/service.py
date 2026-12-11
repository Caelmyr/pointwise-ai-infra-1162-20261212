from .contracts import Span
from .rails import rail, repeatable_prefix, shelves, verify


def recommendations(margin, minimum=1):
    options = shelves(margin, minimum)
    longest = max(options, key=lambda s: s.length, default=None)
    head = next((s for s in options if s.datum), None)
    return {'source': margin.source, 'windows': [span.wire() for span in options],
            'datum': head.wire() if head else None, 'longest': longest.wire() if longest else None}


def default_span(margin):
    """Default bench output: the longest fully cuttable run, earliest wins.

    Longer generic pieces are the more useful stock item; a datum head run
    (beginning at cell 0) is reserved for rejoining the old roll and is issued
    explicitly via `datum_span` or an explicit range, because it only exists
    when the survey proves cell 0 itself is cuttable.
    """
    spans = list(rail(margin))
    return min(spans, key=lambda span: (-span.length, span.begin), default=None)


def datum_span(margin):
    return next((span for span in rail(margin) if span.datum), None)


def obstruction(margin, span):
    blocked = [i for i in range(span.begin, span.end) if not margin.allows(i)]
    start = repeatable_prefix(margin, span)
    return {'source': margin.source, 'window': span.wire(), 'blocked': blocked,
            'prefix': start.wire() if start else None}


def lost_stock(first, current):
    if first.width != current.width:
        raise ValueError('window comparison requires the same stock width')
    opened, blocked = [], []
    for i in range(first.width):
        before, after = first.allows(i), current.allows(i)
        if before and not after:
            blocked.append(i)
        if after and not before:
            opened.append(i)
    return {'opened': opened, 'blocked': blocked, 'before': first.source, 'after': current.source}


def rail_capacity(margin, widths):
    if not isinstance(widths, list) or len(widths) > 32:
        raise ValueError('provide up to 32 requested lengths')
    spans = list(rail(margin))
    rows = []
    for width in widths:
        if type(width) is not int or not 1 <= width <= margin.width:
            raise ValueError('requested length outside stock')
        usable = [s for s in spans if s.length >= width]
        rows.append({'length': width, 'clean_windows': len(usable),
                     'opportunities': sum(s.length-width+1 for s in usable),
                     'can_keep_datum': any(s.datum for s in usable)})
    return {'source': margin.source, 'requests': rows}


def partition(margin, span, unit):
    if type(unit) is not int or not 1 <= unit <= span.length:
        raise ValueError('invalid window reading unit')
    blocks = []
    for start in range(span.begin, span.end, unit):
        extent = Span(start, min(start + unit, span.end))
        rows = obstruction(margin, extent)
        blocks.append({'window': extent.wire(), 'protected': len(rows['blocked']),
                       'first_blocked': rows['blocked'][0] if rows['blocked'] else None})
    return {'source': margin.source, 'sections': blocks}


def head_clearance(margin, position):
    if type(position) is not int or not 0 <= position < margin.width:
        raise ValueError('head position outside stock')
    if not margin.allows(position):
        return {'position':position,'window':None,'before':0,'after':0}
    start, end = position,position+1
    while start > 0 and margin.allows(start-1):
        start -= 1
    while end < margin.width and margin.allows(end):
        end += 1
    return {'position':position,'window':Span(start,end).wire(),'before':position-start,'after':end-position-1}


def parallel_options(margin, extent, distance):
    if type(distance) is not int or not 0 <= distance < margin.width:
        raise ValueError('invalid reposition limits')
    start, stop = extent.begin, extent.end
    windows = []
    for row in rail(margin):
        if row.length < extent.length:
            continue
        begin = max(row.begin,start-distance)
        end = min(row.end-extent.length,start+distance)
        if begin <= end:
            nearest = max(begin,min(end,start))
            windows.append({'window':Span(nearest,nearest+extent.length).wire(),
                            'offset':nearest-start,'choices':end-begin+1})
    return {'source':margin.source,'desired':[start,stop], 'options':windows}


def meeting(first, second, minimum):
    if first.width != second.width:
        raise ValueError('stock widths do not match')
    if type(minimum) is not int or not 1 <= minimum <= first.width:
        raise ValueError('invalid common window length')
    both = []
    running = None
    for position in range(first.width):
        if first.allows(position) and second.allows(position):
            if running is None:
                running = position
        elif running is not None:
            if position-running >= minimum:
                both.append(Span(running,position).wire())
            running = None
    if running is not None and first.width-running >= minimum:
        both.append(Span(running,first.width).wire())
    return {'previous':first.source,'current':second.source,'common':both}



def placement(margin, length):
    if type(length) is not int or not 1 <= length <= margin.width:
        raise ValueError('required length outside stock')
    available = recommendations(margin,length)
    earliest = None
    shortest_fit = None
    for row in available['windows']:
        if earliest is None:
            earliest = Span(row['begin'],row['begin']+length).wire()
        if shortest_fit is None or row['length'] < shortest_fit['length']:
            shortest_fit = row
    return {'source':margin.source,'required':length,'first_fit':earliest,
            'least_waste':shortest_fit,'waste':shortest_fit['length']-length if shortest_fit else None}


def cut_plan(margin):
    """Report what the two physical uses can actually take from one strip.

    * rejoin: the datum run beginning at cell 0; pieces not starting at the
      physical datum cannot be spliced back onto the old roll.
    * generic: the longest fully cuttable run for the stock library, which
      accepts datum-free segments and values length.
    Everything cuttable outside the chosen piece, and every protected cell,
    is the material that use gives up.
    """
    spans = list(rail(margin))
    datum = datum_span(margin)
    generic = min(spans, key=lambda span: (-span.length, span.begin), default=None)
    cuttable_cells = [i for i in range(margin.width) if margin.allows(i)]
    protected_cells = [i for i in range(margin.width) if not margin.allows(i)]

    def pack(span):
        if span is None:
            return None
        inside = set(range(span.begin, span.end))
        return {'window': span.wire(),
                'abandoned_cuttable': sorted(set(cuttable_cells) - inside),
                'abandoned_protected': protected_cells}

    default = generic
    return {'source': margin.source, 'scanned': margin.scanned,
            'cuttable_cells': cuttable_cells, 'protected_cells': protected_cells,
            'rejoin': pack(datum), 'generic': pack(generic),
            'default': default.wire() if default else None,
            'policy': 'longest-cuttable-run; earliest run wins ties; '
                      'issue the datum run explicitly when rejoining the old roll'}
