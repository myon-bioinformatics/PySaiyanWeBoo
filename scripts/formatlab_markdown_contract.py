"""Refresh the offline preview fixtures from a local myon-bioinformatics/markdown checkout.

Run: python scripts/formatlab_markdown_contract.py ../markdown [--check]
Baseline: myon-bioinformatics/markdown@029feafac8719912778c32262f797cc1fe4f03d7.
Slide splitting: the provider's fixtures/contracts/slide-split.json (markdown-slide-split/1).
Only refresh for an intentional change to the upstream contract.
"""
import argparse
import json
import sys
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/formatlab-markdown.json"
SLIDES = FIXTURE.with_name("formatlab-slide-split.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.checkout.resolve(strict=True)
    sys.path.insert(0, str(root))
    import markdown as md
    from scripts.converter_contract_audit import MARKDOWN_CASES
    if Path(md.__file__).resolve() != root / "markdown.py":
        parser.error("expected markdown.py from the supplied checkout")
    cases = {name: MARKDOWN_CASES[name] for name in ("table", "links_images", "basic_blocks", "unicode", "empty")}
    cases.update({
        "ragged": "a | b\n:--- | ---:\n1\\|2 | **three** | extra\n|short|",
        "missing_separator": "a|b\n1|2",
        "references": '[a][id] ![b][pic]\n\n[id]: ./one\n[pic]: ./two',
        "code": '~~~~python flags\n[x](./hidden)\n~~~\n<raw>\n~~~~',
        "autolink": "<https://example.com/?a=1&b=2>",
        "reference_in_code": "~~~\n[guide]: /ignored\n~~~\n[read][guide]\n\n[guide]: ./manual",
        "unclosed": '```js\n<open>',
        "unsafe": '[x](JaVaScRiPt:1) [y](./safe "note") ![u](data:text/plain,x)',
        "table_refs": '| a | b |\n| --- | --- |\n| `[x](./a) ![p](./p) <tag>` | [ok](#here) |',
    })
    data = []
    for name, source in cases.items():
        # Mixed cases place the links before the images in source order.
        links = [{"url": x["url"], "img": False} for x in md.extract_links(source)]
        images = [{"url": x["url"], "img": True} for x in md.extract_images(source)]
        refs = links + images
        data.append(dict(name=name, source=source, body=md.markdown_to_html(source), refs=refs))
    expected = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fixtures = {FIXTURE: expected, SLIDES: (root / "fixtures/contracts/slide-split.json").read_text(encoding="utf-8")}
    for path, text in fixtures.items():
        if args.check:
            if path.read_text(encoding="utf-8") != text:
                raise SystemExit(f"{path.name} differs from supplied checkout")
        else:
            path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
