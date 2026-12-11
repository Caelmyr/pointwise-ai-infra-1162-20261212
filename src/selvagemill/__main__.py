from argparse import ArgumentParser
import json
from pathlib import Path
import sqlite3

from .mill.contracts import OPERATIONS


def commands():
    parser = ArgumentParser(description='Manage a selvage clamping bench')
    parser.add_argument('--db', default='bench.sqlite')
    sub = parser.add_subparsers(dest='command',required=True)
    for verb in OPERATIONS:
        node = sub.add_parser(verb)
        node.add_argument('request', help='inline JSON or @file')
        if verb in ('issue','retrieve'):
            node.add_argument('--out',type=Path)
    sub.add_parser('demo')
    sub.add_parser('list')
    sub.add_parser('inspect').add_argument('path',type=Path)
    compare = sub.add_parser('compare-files')
    compare.add_argument('prior',type=Path)
    compare.add_argument('other',type=Path)
    sub.add_parser('bench').add_argument('--size',type=int,default=256)
    replay = sub.add_parser('fault-replay')
    replay.add_argument('--cases',type=int,default=12)
    replay.add_argument('--seed',type=int,default=307)
    listener = sub.add_parser('serve')
    listener.add_argument('--host',default='127.0.0.1')
    listener.add_argument('--port',type=int,default=8080)
    return parser


def execute(args):
    verb = args.command
    if verb in ('inspect','compare-files'):
        from .order.service import compare, open_file
        if verb == 'inspect':
            return open_file(args.path)
        return compare(args.prior,args.other)
    if verb in ('bench','demo','fault-replay'):
        from .desk.service import bench, demo, replay
        if verb == 'bench':
            return bench(args.size)
        if verb == 'demo':
            return demo()
        return replay(args.cases,args.seed)
    from .mill.service import Store, apply
    store = Store(args.db)
    if verb == 'serve':
        from .desk.http import serve
        serve(store,args.host,args.port)
        return None
    if verb == 'list':
        return {'series':store.series()}
    body = args.request
    if body.startswith('@'):
        body = Path(body[1:]).read_text(encoding='utf-8')
    info = apply(store,verb,json.loads(body))
    if getattr(args,'out',None) is not None:
        from .order.service import export
        export(info,args.out)
    return info


def main():
    parser = commands()
    try:
        result = execute(parser.parse_args())
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f'{exc}\n')
    if result is not None:
        print(json.dumps(result))


if __name__ == '__main__':
    main()
