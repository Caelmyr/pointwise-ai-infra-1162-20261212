from itertools import groupby

from .contracts import Clamp
from .feed import advance, latch, seat


def status(clamp, actual, width):
    if clamp is None:
        return {'clamp': None, 'worked': 0, 'has_datum': False, 'remaining': None}
    return {'clamp': clamp.wire(), 'worked': len(actual), 'has_datum': '0' in actual,
            'remaining': 0 if clamp.closed else clamp.terminal-clamp.next_position, 'width': width}


def ledger(actual, start, end, width):
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= width:
        raise ValueError('receipt interval outside stock')
    work = [actual[str(p)] for p in range(start, end) if str(p) in actual]
    return {'range': [start, end], 'receipts': work, 'length': len(work), 'has_datum': any(r['position']==0 for r in work)}


def batches(actual):
    rows = sorted(actual.values(), key=lambda row: row['position'])
    segments = []
    for (ticket, source), records in groupby(rows, key=lambda row: (row['ticket'], row['source'])):
        block = list(records)
        start, end = block[0]['position'], block[-1]['position']+1
        segments.append({'ticket': ticket, 'source': source, 'span': [start,end], 'count': len(block),
                         'receipt': block[0]['sha256'], 'continuous': end-start==len(block)})
    return {'worked': len(rows), 'segments': segments}


def position_record(actual, position, width):
    if type(position) is not int or not 0 <= position < width:
        raise ValueError('position outside stock')
    return {'position': position, 'record': actual.get(str(position))}


def remaining(clamp, begin, end, width):
    if type(begin) is not int or type(end) is not int or not 0 <= begin <= end <= width:
        raise ValueError('invalid clamp inspection interval')
    if clamp is None or clamp.closed:
        return {'positions': [], 'past': begin==end, 'closed': clamp is not None}
    start, stop = max(begin,clamp.next_position), min(end,clamp.terminal)
    return {'positions': list(range(start,stop)), 'past': end<=clamp.next_position, 'closed': False}


def active_ticket(clamp, orders):
    if clamp is None:
        return None
    entry = orders[clamp.ticket]
    return {'clamp': clamp.wire(), 'source': entry['order']['source'], 'sha256': entry['sha256'],
            'anchor': entry['order']['begin'], 'extent': entry['order']['end']}


def portion(actual, anchor, count, width):
    if type(anchor) is not int or type(count) is not int or count <= 0:
        raise ValueError('piece requires an integer start and positive length')
    picked = ledger(actual,anchor,anchor+count,width)['receipts']
    gaps = []
    cursor = anchor
    for row in picked:
        if row['position'] != cursor:
            gaps.append([cursor,row['position']])
        cursor = row['position']+1
    if cursor < anchor+count:
        gaps.append([cursor,anchor+count])
    return {'begin':anchor,'end':anchor+count,'complete':not gaps,'gaps':gaps,
            'sources':sorted({row['source'] for row in picked}),'count':len(picked)}


def consumption(clamp, actual):
    used = sorted(row['position'] for row in actual.values())
    if clamp is None:
        return {'cells':[],'next':None,'span':None,'continuous':not used,'provenance':[]}
    extent = [used[0],used[-1]+1] if used else None
    all_sources = {}
    for row in actual.values():
        all_sources[row['source']] = all_sources.get(row['source'],0)+1
    return {'cells':used, 'next':clamp.next_position,'span':extent,
            'continuous':extent is None or extent[1]-extent[0]==len(used),
            'provenance':[{'source':name,'cells':count} for name,count in sorted(all_sources.items())]}


def verify_receipts(actual, orders):
    inconsistent = []
    counts = {}
    for row in actual.values():
        document = orders.get(row['ticket'])
        if document is None:
            inconsistent.append({'position':row['position'],'reason':'missing file'})
            continue
        instruction = document['order']
        if row['sha256'] != document['sha256'] or row['source'] != instruction['source']:
            inconsistent.append({'position':row['position'],'reason':'different file or edition'})
            continue
        if not instruction['begin'] <= row['position'] < instruction['end']:
            inconsistent.append({'position':row['position'],'reason':'outside signed extent'})
            continue
        counts[row['ticket']] = counts.get(row['ticket'],0)+1
    return {'total':len(actual),'verified':sum(counts.values()),'by_ticket':counts,
            'inconsistent':sorted(inconsistent,key=lambda r:r['position'])}


def next_stop(clamp, margin):
    if clamp is None or clamp.closed:
        return {'cursor':None if clamp is None else clamp.next_position,'stop':None,'workable':0}
    current = clamp.next_position
    terminal = clamp.terminal
    blocked = next((x for x in range(current,terminal) if not margin.allows(x)),None)
    stop = terminal if blocked is None else blocked
    return {'cursor':current,'stop':stop,'workable':stop-current,'protected':blocked,'source':margin.source}


def handoff(clamp, actual, orders, name):
    """Check a continuation ticket against the seated predecessor and cursor.

    The continuation's begin cell is the shoe position recorded at handoff;
    it must equal the predecessor ticket's end (the cell right after its last
    signed stroke), independent of how far the new sheet has since been fed.
    """
    if not isinstance(name, str) or name not in orders:
        raise ValueError('unknown ticket')
    document = orders[name]['order']
    if document['previous'] is None:
        raise ValueError('ticket is not a continuation')
    predecessor = next((row for row in orders.values()
                        if row['sha256'] == document['previous']), None)
    if predecessor is None:
        raise ValueError('predecessor cut sheet is not archived')
    handoff_cursor = document['cursor'] if document['cursor'] is not None else predecessor['order']['begin']
    terminal = clamp.terminal if clamp is not None else document['width']
    return {'ticket': name, 'predecessor': predecessor['order']['ticket'],
            'predecessor_sha256': document['previous'], 'source': document['source'],
            'predecessor_source': predecessor['order']['source'],
            'span': [document['begin'], document['end']],
            'begins_at_shoe': document['begin'] == handoff_cursor,
            'shoe': clamp.next_position if clamp is not None else None,
            'handoff_cursor': handoff_cursor,
            'within_terminal': document['end'] <= terminal,
            'already_cut': sorted(p for p in range(document['begin'], document['end']) if str(p) in actual)}
