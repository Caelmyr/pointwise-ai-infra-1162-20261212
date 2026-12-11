from dataclasses import dataclass
import re

HEADER = b'SELVAGE-CUT/1\n'
MAX_FILE = 8192
RECEIPT = re.compile(r'[0-9a-f]{64}\Z')


def checksum(value):
    if not isinstance(value, str) or not RECEIPT.fullmatch(value):
        raise ValueError('invalid order or survey checksum')
    return value


@dataclass(frozen=True)
class Ticket:
    name: str
    stock: str
    width: int
    source: str
    begin: int
    end: int
    previous: str | None
    cursor: int | None = None

    def wire(self):
        return {'ticket': self.name, 'stock': self.stock, 'width': self.width, 'source': self.source,
                'begin': self.begin, 'end': self.end, 'previous': self.previous, 'cursor': self.cursor}
