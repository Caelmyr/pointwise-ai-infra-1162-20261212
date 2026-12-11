from dataclasses import dataclass


@dataclass(frozen=True)
class Margin:
    source: str
    threshold: int
    values: tuple[int | None, ...]
    scanned: bool

    @property
    def width(self):
        return len(self.values)

    def allows(self, position):
        if not 0 <= position < self.width or not self.scanned:
            return False
        value = self.values[position]
        return value is None or value >= self.threshold

    def wire(self):
        return {'source': self.source, 'threshold': self.threshold, 'scanned': self.scanned,
                'width': self.width, 'margin': list(self.values)}
