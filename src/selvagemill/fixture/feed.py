from dataclasses import replace

from ..order.contracts import checksum
from ..survey.contracts import identifier, integer
from .contracts import Clamp


def seat(active, bundle, args):
    bench = identifier(args.get('bench'), 'bench')
    ticket = bundle['order']
    if bundle['sha256'] != checksum(args.get('sha256')):
        raise ValueError('clamp acknowledgement has a different cut sheet')
    if active is not None:
        if active.bench == bench and active.ticket == ticket['ticket']:
            return active
        raise ValueError('stock already used its sole clamp placement')
    return Clamp(bench, ticket['ticket'], ticket['begin'], ticket['end'])


def advance(active, bundle, actual, args):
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
    proof = {'ticket': active.ticket, 'bench': active.bench, 'source': bundle['order']['source'],
             'sha256': bundle['sha256']}
    rows = [{'position': pos, **proof} for pos in block]
    cursor = active.next_position + count
    return replace(active, next_position=cursor, closed=cursor == active.terminal), rows


def latch(active, args):
    if active is None or args.get('bench') != active.bench:
        raise ValueError('only the mounted bench can lock the clamp')
    return replace(active, closed=True)
