from .contracts import Span


def rail(margin):
    begin = None
    for index in range(margin.width):
        if margin.allows(index):
            if begin is None:
                begin = index
        elif begin is not None:
            yield Span(begin, index)
            begin = None
    if begin is not None:
        yield Span(begin, margin.width)


def verify(margin, span):
    blocked = next((i for i in range(span.begin, span.end) if not margin.allows(i)), None)
    if blocked is not None:
        raise ValueError('window contains a protected cell')
    return span


def repeatable_prefix(margin, span):
    end = next((i for i in range(span.begin, span.end) if not margin.allows(i)), span.end)
    return Span(span.begin, end) if end != span.begin else None


def shelves(margin, minimum):
    if type(minimum) is not int or not 1 <= minimum <= margin.width:
        raise ValueError('minimum window length outside stock')
    return [span for span in rail(margin) if span.length >= minimum]
