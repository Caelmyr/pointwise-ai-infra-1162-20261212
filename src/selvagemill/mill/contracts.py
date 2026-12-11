READ = ('sources','survey-span','worker','survey-diff','profile','profile-span','profile-diff',
        'blocks','bins','explain','windows','cut-plan','obstruction','capacity','partition','window-diff',
        'orders','retrieve','clamp','receipts','segments','position','remaining','mounted','piece','consumption','receipt-audit','next-stop','ancestry','order-check','handoff',
        'order-sources','survey-density','readiness','bands','worst','transitions','profile-at',
        'head-clearance','parallel-options','common-windows','placement')
WRITE = ('open', 'scan', 'issue', 'seat', 'feed', 'lock')
OPERATIONS = WRITE + READ


class Absent(ValueError):
    """A stock series or one of its records does not exist."""


def new_book(stock):
    return {'stock': stock.wire(), 'scans': {}, 'sources': {}, 'orders': {}, 'clamp': None,
            'actual': {}, 'superseded': []}
