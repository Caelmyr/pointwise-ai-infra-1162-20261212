from hashlib import sha256
import json

from ..survey.contracts import MAX_WIDTH, identifier, integer
from ..window.contracts import Span
from .contracts import HEADER, MAX_FILE, Ticket, checksum


def parse(payload):
    fields = {'ticket', 'stock', 'width', 'source', 'begin', 'end', 'previous', 'cursor'}
    if not isinstance(payload, dict) or set(payload) != fields:
        raise ValueError('invalid cut instruction fields')
    name = identifier(payload['ticket'], 'ticket')
    stock = identifier(payload['stock'], 'stock')
    width = integer(payload['width'], 1, MAX_WIDTH, 'width')
    span = Span.read(payload, width)
    previous = payload['previous']
    if previous is not None:
        checksum(previous)
    cursor = payload['cursor']
    if cursor is not None:
        if type(cursor) is not int or not span.begin <= cursor <= span.end:
            raise ValueError('continuation cursor outside its stroke')
    return Ticket(name, stock, width, checksum(payload['source']),
                  span.begin, span.end, previous, cursor)


def encode(ticket):
    clean = parse(ticket.wire())
    raw = json.dumps(clean.wire(), sort_keys=True, separators=(',', ':')).encode('ascii')
    return HEADER + sha256(raw).hexdigest().encode('ascii') + b'\n' + raw + b'\n'


def decode(data):
    if not isinstance(data, bytes) or len(data) > MAX_FILE or not data.startswith(HEADER):
        raise ValueError('unrecognized or oversized cut file')
    digest, sep, line = data[len(HEADER):].partition(b'\n')
    if not sep or not line.endswith(b'\n') or digest != sha256(line[:-1]).hexdigest().encode('ascii'):
        raise ValueError('cut file integrity check failed')
    try:
        record = parse(json.loads(line))
    except (ValueError, UnicodeError) as exc:
        raise ValueError('invalid cut instruction record') from exc
    if data != encode(record):
        raise ValueError('cut file is not canonical')
    return record, sha256(data).hexdigest()
