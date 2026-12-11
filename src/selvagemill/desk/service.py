from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from ..mill.service import Store, apply
from ..order.service import export, open_file
from ..profile.service import combined
from ..survey.contracts import Stock
from ..survey.service import accept, inventory


def demo():
    with TemporaryDirectory() as folder:
        store = Store(Path(folder)/'mill.sqlite')
        stock = {'stock':'heather'}

        def act(action, **data):
            return apply(store,action,{**stock,**data})

        act('open',width=14,threshold=4)
        act('scan',worker='whole',revision=1,rows=[['nick',4,0],['thin',8,0]])
        preview = act('windows')
        instruction = act('issue',ticket='front',begin=0,end=3)
        path = Path(folder)/'front.cut'
        export(instruction,path)
        file = open_file(path)
        match = {'bench':'tilt', 'ticket':file['ticket'], 'sha256':file['sha256']}
        act('seat',**match)
        outcome = act('feed',**match,count=file['end']-file['begin'])
        return {'windows':preview,'file':file,'run':outcome,'pieces':act('segments')}


def for_rows(width, packets):
    stock = Stock('bench-roll',width,35)
    scans = {}
    for worker, rows in enumerate(packets):
        scans, _ = accept(stock,scans,{'worker':f'station-{worker}', 'revision':1, 'rows':rows})
    return inventory(stock,scans)


def bench(size):
    if type(size) is not int or not 8 <= size <= 16384:
        raise ValueError('size outside 8..16384')
    book = for_rows(size,[[[f'probe-{i}',i,i%13] for i in range(0,size,2)]])
    timings = []
    tracemalloc.start()
    try:
        for _ in range(5):
            start = perf_counter()
            margin = combined(book)
            timings.append(perf_counter()-start)
        _, high = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {'cells':size,'observations':len(book['defects']),'evaluated':margin.width,
            'cells_per_second':5*size/sum(timings),'p95_ms':max(timings)*1000,'peak_bytes':high}


def replay(count, seed):
    """Replay each random survey as one batch, shards, shuffled rows and
    retransmissions; the derived margin and cuttable set must be identical
    in every delivery shape. Any divergence is reported as a fault.
    """
    if type(count) is not int or not 1 <= count <= 120:
        raise ValueError('replay cases outside 1..120')
    rng = Random(seed)
    differences = []
    for index in range(count):
        observations = [[f'probe-{i}',rng.randrange(37),rng.randrange(20)] for i in range(9)]
        reference = combined(for_rows(37,[observations])).values
        shuffled = observations[:]
        rng.shuffle(shuffled)
        pivot = rng.randrange(1,len(shuffled))
        # two shards with an overlapping row retransmitted by both workers
        overlap = [shuffled[0]]
        batched = combined(for_rows(37,[shuffled[:pivot]+overlap, shuffled[pivot:]+overlap])).values
        first = next((x for x,(old,new) in enumerate(zip(reference,batched)) if old!=new), None)
        if first is not None:
            differences.append({'case':index,'position':first,'one_worker':reference[first],'two_workers':batched[first]})
    return {'cases':count,'seed':seed,'different':len(differences),'first_differences':differences[:8]}


def shop_report(store):
    series = store.series()
    mounted = []
    for row in series:
        info = apply(store,'clamp',{'stock':row['stock']})
        if info['clamp'] is not None:
            mounted.append({'stock':row['stock'],'bench':info['clamp']['bench'],
                            'closed':info['clamp']['closed'],'worked':info['worked']})
    return {'stock_count':len(series),'mounts':mounted,'open_clamps':sum(not row['closed'] for row in mounted)}
