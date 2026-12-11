from hashlib import sha256
import json

from .contracts import Defect, Scan, identifier, integer


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return sha256(data).hexdigest()


def scan(request, width):
    worker = identifier(request.get('worker'), 'worker')
    revision = integer(request.get('revision'), 1, 10**9, 'revision')
    rows = request.get('rows')
    if not isinstance(rows, list) or len(rows) > 2 * width:
        raise ValueError('scan row count exceeds stock limit')
    found = {}
    for value in rows:
        item = Defect.read(value, width)
        if found.setdefault(item.name, item) != item:
            raise ValueError(f'conflict in scan for {item.name}')
    return Scan(worker, revision, tuple(sorted(found.values())))


def consolidate(scans, width):
    defects = {}
    claims = {}
    for name, raw in sorted(scans.items()):
        item = scan(raw, width)
        if item.worker != name:
            raise ValueError('scan worker identity mismatch')
        for defect in item.defects:
            if defects.setdefault(defect.name, defect) != defect:
                raise ValueError(f'workers disagree on defect {defect.name}')
            claims.setdefault(defect.name, []).append(name)
    return tuple(sorted(defects.values())), claims
