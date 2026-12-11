from dataclasses import dataclass
import re

TOKEN = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}\Z')
MAX_WIDTH = 16384
MAX_PENALTY = 10**9


def identifier(value, label):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ValueError(f'invalid {label}')
    return value


def integer(value, minimum, maximum, label):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f'{label} outside {minimum}..{maximum}')
    return value


@dataclass(frozen=True)
class Stock:
    name: str
    width: int
    threshold: int

    @classmethod
    def read(cls, value):
        return cls(identifier(value.get('stock'), 'stock'),
                   integer(value.get('width'), 1, MAX_WIDTH, 'width'),
                   integer(value.get('threshold'), 1, MAX_PENALTY, 'threshold'))

    def wire(self):
        return {'stock': self.name, 'width': self.width, 'threshold': self.threshold}


@dataclass(frozen=True, order=True)
class Defect:
    name: str
    position: int
    penalty: int

    @classmethod
    def read(cls, record, width):
        if not isinstance(record, list) or len(record) != 3:
            raise ValueError('defect must carry name, position and penalty')
        name, position, penalty = record
        return cls(identifier(name, 'defect'), integer(position, 0, width - 1, 'position'),
                   integer(penalty, 0, MAX_PENALTY, 'penalty'))

    def wire(self):
        return [self.name, self.position, self.penalty]


@dataclass(frozen=True)
class Scan:
    worker: str
    revision: int
    defects: tuple[Defect, ...]

    def wire(self):
        return {'worker': self.worker, 'revision': self.revision, 'rows': [d.wire() for d in self.defects]}
