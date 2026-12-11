from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    begin: int
    end: int

    @property
    def length(self):
        return self.end - self.begin

    @property
    def datum(self):
        return self.begin == 0

    @classmethod
    def read(cls, args, width):
        begin, end = args.get('begin'), args.get('end')
        if type(begin) is not int or type(end) is not int or not 0 <= begin < end <= width:
            raise ValueError('cut window outside stock')
        return cls(begin, end)

    def wire(self):
        return {'begin': self.begin, 'end': self.end, 'length': self.length, 'datum': self.datum}
