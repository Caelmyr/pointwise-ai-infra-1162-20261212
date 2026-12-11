from ..fixture.service import (Clamp, active_ticket, advance, batches, latch, ledger, position_record,
                               consumption, next_stop, portion, remaining, seat, status, verify_receipts)
from ..order.service import ancestry, cross_check, manifest, origin_index, prepare
from ..profile.service import bands, combined, compare, coverage, explain, fragment, profile_at, table, transitions, worst
from ..survey.contracts import Stock, identifier
from ..survey.service import accept, density, intake_readiness, inventory, revisions, trace, worker_report
from ..window.service import (Span, default_span, lost_stock, obstruction, partition,
                              head_clearance, meeting, parallel_options, placement, rail_capacity, recommendations, verify)
from .contracts import Absent, OPERATIONS, WRITE, new_book
from .storage import Store


def find(mapping, name, subject):
    if not isinstance(name, str) or name not in mapping:
        raise Absent(f'unknown {subject}')
    return mapping[name]


def source(book, stock, key=None):
    if key is None:
        return inventory(stock, book['scans'])
    return find(book['sources'], key, 'survey edition')


def issue(book, stock, args):
    name = identifier(args.get('ticket'), 'ticket')
    previous = book['orders'].get(name)
    if previous is not None:
        expected = previous['order']
        if (args.get('begin', expected['begin']),args.get('end', expected['end'])) != (expected['begin'],expected['end']):
            raise ValueError('ticket identifies a different cut window')
        return previous
    if book['clamp'] is not None:
        raise ValueError('stock is already mounted')
    origin = source(book,stock)
    current = combined(origin)
    if 'begin' in args or 'end' in args:
        span = Span.read(args,stock.width)
    else:
        span = default_span(current)
    if span is None:
        raise ValueError('there is no clear window')
    verify(current,span)
    result = prepare(name,stock,origin['key'],span)
    book['orders'][name] = result
    book['sources'].setdefault(origin['key'],origin)
    return result


def work(book, stock, action, args):
    active = Clamp.read(book['clamp']) if book['clamp'] else None
    actual = book['actual']
    orders = book['orders']
    if action == 'seat':
        result = seat(active, find(orders, args.get('ticket'), 'ticket'), args)
    elif action == 'feed':
        if active is None:
            raise ValueError('seat the stock before cutting')
        result, rows = advance(active, orders[active.ticket], actual, args)
        actual.update((str(row['position']),row) for row in rows)
        book['clamp'] = result.wire()
        return {'clamp': result.wire(), 'receipts': rows}
    else:
        result = latch(active,args)
    book['clamp'] = result.wire()
    return status(result,actual,stock.width)


def observe(book, stock, action, args):
    active = Clamp.read(book['clamp']) if book['clamp'] else None
    orders, actual, width = book['orders'], book['actual'], stock.width
    if action == 'retrieve':
        return find(orders,args.get('ticket'),'ticket')
    if action == 'orders':
        return {'orders': manifest(orders)}
    if action == 'clamp':
        return status(active,actual,width)
    if action == 'receipts':
        return ledger(actual,args.get('start',0),args.get('end',width),width)
    if action == 'segments':
        return batches(actual)
    if action == 'position':
        return position_record(actual,args.get('position'),width)
    if action == 'remaining':
        return remaining(active,args.get('start',0),args.get('end',width),width)
    if action == 'mounted':
        return {'mounted': active_ticket(active,orders)}
    if action == 'ancestry':
        return ancestry(orders,args.get('ticket'))
    if action == 'order-sources':
        return {'surveys':origin_index(orders)}
    if action == 'piece':
        return portion(actual,args.get('begin'),args.get('length'),width)
    if action == 'consumption':
        return consumption(active,actual)
    if action == 'receipt-audit':
        return verify_receipts(actual,orders)
    origin = source(book,stock,args.get('source'))
    if action == 'order-check':
        return cross_check(find(orders,args.get('ticket'),'ticket'),stock,origin['key'])
    if action == 'survey-density':
        return density(origin,args.get('pitch'))
    if action == 'readiness':
        return intake_readiness(origin)
    if action == 'profile-at':
        return profile_at(origin,args.get('positions'))
    if action == 'sources':
        return {'current': origin['key'], 'workers': origin['workers'], 'archived': sorted(book['sources'])}
    if action == 'survey-span':
        return trace(origin,args.get('start',0),args.get('end',width))
    if action == 'survey-diff':
        return revisions(source(book,stock,args.get('before')),origin)
    if action == 'worker':
        return worker_report(origin,args.get('worker'))
    if action == 'explain':
        return explain(origin,args.get('position'))
    current = combined(origin)
    if action == 'next-stop':
        return next_stop(active,current)
    if action == 'bands':
        return bands(current,args.get('limits'))
    if action == 'transitions':
        return transitions(current,args.get('start',0),args.get('end',width))
    if action == 'worst':
        return worst(current,args.get('start',0),args.get('end',width))
    if action == 'head-clearance':
        return head_clearance(current,args.get('position'))
    if action == 'parallel-options':
        return parallel_options(current,Span.read(args,width),args.get('distance'))
    if action == 'common-windows':
        older = combined(source(book,stock,args.get('before')))
        return meeting(older,current,args.get('minimum',1))
    if action == 'profile-span':
        return fragment(current,args.get('start',0),args.get('end',width))
    if action in ('profile-diff','window-diff'):
        old = combined(source(book,stock,args.get('before')))
        return compare(old,current) if action == 'profile-diff' else lost_stock(old,current)
    if action == 'blocks':
        return table(current,args.get('stride',width))
    if action == 'bins':
        return coverage(current)
    if action == 'windows':
        return recommendations(current,args.get('minimum',1))
    if action == 'obstruction':
        return obstruction(current,Span.read(args,width))
    if action == 'capacity':
        return rail_capacity(current,args.get('lengths'))
    if action == 'placement':
        return placement(current,args.get('length'))
    if action == 'partition':
        return partition(current,Span.read(args,width),args.get('unit'))
    return current.wire()


def apply(store, action, args):
    if not isinstance(args,dict) or action not in OPERATIONS:
        raise ValueError('unknown action or non-object request')
    if action == 'open':
        stock = Stock.read(args)
        return store.open(stock.name,lambda: new_book(stock))
    name = identifier(args.get('stock'), 'stock')

    def operation(book):
        stock = Stock.read(book['stock'])
        if action == 'scan':
            book['scans'], result = accept(stock,book['scans'],args)
            return result
        if action == 'issue':
            return issue(book,stock,args)
        if action in ('seat','feed','lock'):
            return work(book,stock,action,args)
        return observe(book,stock,action,args)

    return store.command(name,operation,action in WRITE)
