import argparse
import sys
from pathlib import Path

from .ingest import InputError
from .pipeline import run


def main() -> int:
    parser = argparse.ArgumentParser(prog="clinical")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "answer", "serve", "attack"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--out", type=Path, required=True)
        if name == "run":
            cmd.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "run":
            run(args.data, args.out)
        elif args.command == "answer":
            from .query import answer

            print(answer(args.out))
        elif args.command == "serve":
            from .api import serve

            serve(args.out)
        else:
            from .bad_inputs import run as attack

            return attack(args.out)
    except InputError as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0
