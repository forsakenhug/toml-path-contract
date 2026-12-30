"""Small independent oracle for typed TOML lookup paths."""
import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

_KEY = re.compile(r"""[A-Za-z0-9_-]+|'[^'\r\n]*'|"(?:[^"\\\r\n]|\\[^\r\n])*" """.strip())
_INDEX = re.compile(r"0|-?[1-9][0-9]*")
_DOTTED_INDEX = re.compile(r"0|[1-9][0-9]*")
_MISSING = object()


def parse_path(path):
    """Keep bracket indices typed; dotted decimal keys are context-dependent."""
    segments = []
    pos = 0

    def spaces():
        nonlocal pos
        while pos < len(path) and path[pos] in " \t":
            pos += 1

    while True:
        spaces()
        match = _KEY.match(path, pos)
        if not match:
            raise ValueError(f"expected a key at character {pos + 1}")
        token = match.group()
        if token[0] in "'\"":
            token = next(iter(tomllib.loads(token + " = false")))
        segments.append(token)
        pos = match.end()
        spaces()
        while pos < len(path) and path[pos] == "[":
            end = path.find("]", pos + 1)
            if end < 0:
                raise ValueError(f"unclosed array index at character {pos + 1}")
            index = path[pos + 1:end].strip(" \t")
            if not _INDEX.fullmatch(index):
                raise ValueError(f"expected a canonical integer at character {pos + 2}")
            segments.append(int(index))
            pos = end + 1
            spaces()
        if pos == len(path):
            return segments
        if path[pos] != ".":
            raise ValueError(f"expected a dot at character {pos + 1}")
        pos += 1


def resolve(document, segments):
    value = document
    for seg in segments:
        if isinstance(value, dict) and isinstance(seg, str):
            value = value.get(seg, _MISSING)
        elif isinstance(value, list):
            if isinstance(seg, str):
                if not _DOTTED_INDEX.fullmatch(seg):
                    return _MISSING
                seg = int(seg)
            if not -len(value) <= seg < len(value):
                return _MISSING
            value = value[seg]
        else:
            return _MISSING
    return value


def records(document, paths):
    result = {}
    for path in paths:
        value = resolve(document, parse_path(path))
        result[path] = {"found": False} if value is _MISSING else {"found": True, "value": value}
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("toml", type=Path)
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--against", type=Path, help="compare another implementation's JSON output")
    args = parser.parse_args(argv)
    try:
        with args.toml.open("rb") as source:
            expected = records(tomllib.load(source), args.paths)
        encoded = canonical(expected)
        if args.against is not None:
            actual = json.loads(args.against.read_text(encoding="utf-8"))
            if not isinstance(actual, dict):
                raise ValueError("--against must contain a JSON object indexed by path")
            failed = False
            for path in dict.fromkeys([*expected, *actual]):
                want = canonical(expected[path]) if path in expected else "<not requested>"
                got = canonical(actual[path]) if path in actual else "<not reported>"
                if want != got:
                    print(f"{path}: expected {want}; got {got}", file=sys.stderr)
                    failed = True
            return int(failed)
        print(encoded)
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"toml-path-contract: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
