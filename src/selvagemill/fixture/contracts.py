from dataclasses import dataclass


@dataclass(frozen=True)
class Clamp:
    bench: str
    ticket: str
    next_position: int
    terminal: int
    closed: bool = False

    @classmethod
    def read(cls, state):
        return cls(state['bench'], state['ticket'], state['next'], state['terminal'], state['closed'])

    def wire(self):
        return {'bench': self.bench, 'ticket': self.ticket, 'next': self.next_position,
                'terminal': self.terminal, 'closed': self.closed}
