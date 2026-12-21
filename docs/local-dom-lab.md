# Local Gradio DOM regression

The optional lab wraps an audited HTML fragment using `pysaiyanweboo.render_document`
and displays it in a sandboxed srcdoc iframe inside Gradio. The iframe isolates
fixture CSS. No scripts are enabled inside it. This is deterministic local
reproduction, not proof that an inaccessible upstream site rendered identically.
Do not pass unreviewed HTML containing external assets; sandboxing is not an HTML
sanitizer or a network firewall.

```sh
uv run --locked --group gradio python -m playwright install chromium
uv run --locked --group gradio python tools/dom_lab.py fixture.html --css fixture.css
```

The optional `gradio` dependency group and `tools/dom_lab.py` are kept because
[Aoi's actual Portfolio integration](https://github.com/myon-bioinformatics/Aoi/blob/main/tests/test_portfolio_gradio.py)
imports `build_demo` from the PSWB checkout. Aoi owns startup, failure/reload,
real manuscript and editor verification. PSWB no longer runs a Local Gradio DOM
workflow; ordinary browser CI uses only `world-test`.

The retired PSWB test reproduced saved Alpine, Deno, FFmpeg, Pillow, Tone.js,
Remotion and Japanese/code whitespace observations. The exact fixture reader
regressions are already in [BTK's test_page_text.py](https://github.com/myon-bioinformatics/BrowserTestKit/blob/8768bd7aef9e75c246c6adba48659c499845e240/tests/python/test_page_text.py).
Historical Gradio evidence remains in the original [CI run](https://github.com/myon-bioinformatics/PySaiyanWeBoo/actions/runs/41287053801)
and is not a current-run guarantee. No new CI or independent parser replaces it.

The separate six-case GHI HTML/Markdown probe now passes against markdown PR #95
commit `6f69bd59693c81d8796613cc4966b17f6c070d7c`, including this PSWB wrapper
and GHI #24's updated structural extractor. This does not update any consumer
vendor lock or claim arbitrary HTML is reversible.

Follow-up: markdown PR #95 commit `c1fe7aeb45dc059636f1df0d6d15bdfffb068332`
also fixes code inside details (code structure, literal blank lines and fenced
`:::` handling), with seven added regressions and successful same-head CI.
The no-terminal-LF normalization remains intentional; exact restoration of that
case is out of scope. The earlier observation above remains tied to its commit.
