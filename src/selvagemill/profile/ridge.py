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
    """Build the protection profile from the consolidated observations.

    Every accepted defect contributes once regardless of how many workers
    reported it, so batch, shard, out-of-order and replayed scans all derive
    the exact same lower envelope: min over defects of distance^2 + penalty.
    """
    width = book['stock']['width']
    observations = [[name, position, penalty] for name, position, penalty in book['defects']]
    values = lower_line(width, observations)
    return Margin(book['key'], book['stock']['threshold'], tuple(values), bool(book['workers']))
