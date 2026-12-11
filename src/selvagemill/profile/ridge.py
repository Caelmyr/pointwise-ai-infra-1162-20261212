from .contracts import Margin


def lower_line(width, observations):
    least_penalty = [None]*width
    occupied = 0
    for _, position, penalty in observations:
        prior = least_penalty[position]
        if prior is None:
            occupied += 1
        if prior is None or penalty < prior:
            least_penalty[position] = penalty
    if not occupied:
        return [None] * width
    hull = []
    starts = []
    for position, penalty in enumerate(least_penalty):
        if penalty is None:
            continue
        c = position * position + penalty
        left = 0
        while hull:
            prev, previous_c = hull[-1]
            span = 2 * (position - prev)
            left = -((previous_c - c) // span)
            if left > starts[-1]:
                break
            hull.pop()
            starts.pop()
        if not hull:
            left = 0
        if left < width:
            hull.append((position, c))
            starts.append(left)
    costs = []
    active = 0
    for x in range(width):
        if active + 1 < len(starts) and starts[active + 1] == x:
            active += 1
        position, c = hull[active]
        costs.append(x * (x - 2 * position) + c)
    return costs


def combined(book):
    width = book['stock']['width']
    lines = [lower_line(width, worker['rows']) for worker in book['workers'] if worker['rows']]
    totals = [sum(lane[x] for lane in lines) // len(lines) for x in range(width)] if lines else [None] * width
    return Margin(book['key'], book['stock']['threshold'], tuple(totals), bool(book['workers']))
