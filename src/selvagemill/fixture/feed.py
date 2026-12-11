from dataclasses import replace

from ..order.contracts import checksum
from ..survey.contracts import identifier, integer
from .contracts import Clamp


def seat(active, bundle, args, orders):
    bench = identifier(args.get('bench'), 'bench')
    ticket = bundle['order']
    if bundle['sha256'] != checksum(args.get('sha256')):
        raise ValueError('clamp acknowledgement has a different cut sheet')
    if active is None:
        return Clamp(bench, ticket['ticket'], ticket['begin'], ticket['end'])
    if active.bench != bench:
        raise ValueError('stock already used its sole clamp placement')
    if active.ticket == ticket['ticket']:
        # Idempotent acknowledgement of the currently seated sheet.
        return active
    predecessor = orders.get(active.ticket)
    if predecessor is None:
        raise ValueError('seated cut instruction is missing from the shop log')
    if ticket['previous'] != predecessor['sha256']:
        raise ValueError('stock already used its sole clamp placement')
    # A continuation: the strip never leaves the clamp, the cursor does not
    # move, and the new stroke starts exactly where the shoe currently stands.
    if ticket['begin'] != active.next_position:
        raise ValueError('continuation must begin at the shoe next cell')
    if ticket['end'] > active.terminal:
        raise ValueError('continuation cannot pass the original stroke terminal')
    if active.closed:
        raise ValueError('clamp is locked')
    return replace(active, ticket=ticket['ticket'])


def advance(active, bundle, actual, args, margin):
    if active is None:
        raise ValueError('seat the stock before cutting')
    if args.get('bench') != active.bench:
        raise ValueError('cut is assigned to a different bench')
    if args.get('ticket') != active.ticket or checksum(args.get('sha256')) != bundle['sha256']:
        raise ValueError('cut instruction does not match seated clamp')
    count = integer(args.get('count',1), 1, bundle['order']['width'], 'feed count')
    if active.closed or active.next_position + count > active.terminal:
        raise ValueError('feed would exceed the mounted stroke')
    block = range(active.next_position, active.next_position + count)
    if any(str(pos) in actual for pos in block):
        raise ValueError('stroke overlaps work already cut')
    # Physical safety uses the current survey edition: a newly discovered
    # protection cell can never be crossed with any ticket. The receipts
    # written below still carry the seated sheet's own edition.
    blocked = next((pos for pos in block if not margin.allows(pos)), None)
    if blocked is not None:
        raise ValueError(f'cell {blocked} is protected under the current survey edition')
    proof = {'ticket': active.ticket, 'bench': active.bench, 'source': bundle['order']['source'],
             'sha256': bundle['sha256']}
    rows = [{'position': pos, **proof} for pos in block]
    cursor = active.next_position + count
    # The stroke closes when the seated sheet's end is reached; a shorter
    # continuation closes even though the original clamp terminal lies beyond.
    return replace(active, next_position=cursor,
                   closed=active.closed or cursor >= bundle['order']['end']), rows


def latch(active, args):
    if active is None or args.get('bench') != active.bench:
        raise ValueError('only the mounted bench can lock the clamp')
    return replace(active, closed=True)
