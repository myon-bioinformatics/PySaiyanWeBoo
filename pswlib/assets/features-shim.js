
import argparse, json, runpy, sys
from pathlib import Path

class _Parsed(BaseException):
    pass

def _stop(self, args=None, namespace=None):
    raise _Parsed(self)

argparse.ArgumentParser.parse_known_args = _stop
argparse.ArgumentParser.parse_known_intermixed_args = _stop
path = Path(sys.argv[1]).resolve()
sys.argv = [str(path), *sys.argv[2:]]
sys.path.insert(0, str(path.parent))
parser = None
try:
    runpy.run_path(str(path), run_name="__main__")
except _Parsed as stopped:
    parser = stopped.args[0]
except SystemExit:
    pass

def options(p):
    fmt, out = p._get_formatter(), []
    for a in p._actions:
        if isinstance(a, (argparse._HelpAction, argparse._SubParsersAction)) or a.help == argparse.SUPPRESS:
            continue
        try:
            text = " ".join(fmt._expand_help(a).split()) if a.help else ""
        except (KeyError, TypeError, ValueError):
            text = " ".join(str(a.help).split())
        if a.option_strings:   # 🏷 the longest flag, with its choices: --format {text,json}
            short = max(a.option_strings, key=len) + (" {" + ",".join(map(str, a.choices)) + "}" if a.choices and a.nargs != 0 else "")
        else:
            short = fmt._format_action_invocation(a)
        out.append([fmt._format_action_invocation(a), text, short])
    return out

def walk(p, prefix, out):
    subs = [a for a in p._actions if isinstance(a, argparse._SubParsersAction)]
    if not subs:
        return
    helps = {c.dest: " ".join((c.help or "").split()) for c in subs[0]._choices_actions}
    by_parser = {}
    for name, sub in subs[0].choices.items():
        by_parser.setdefault(sub, []).append(name)
    for sub, (name, *aliases) in by_parser.items():
        text = helps.get(name) or " ".join((sub.description or "").strip().split("\n")[0].split())
        out.append([" ".join(prefix + [name]), text, options(sub), aliases])
        walk(sub, prefix + [name], out)

result = None
if parser is not None:
    found = []
    walk(parser, [], found)
    result = {"prog": Path(parser.prog).name, "options": options(parser), "commands": found}
print(json.dumps(result, ensure_ascii=False))
