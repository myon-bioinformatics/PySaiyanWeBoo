# Markdown slide contract

`formatlab-slide-split.json` is an unchanged copy of the provider-owned
[`markdown.split_slides` fixture](https://github.com/myon-bioinformatics/markdown/blob/002831e81e6f96121829993a956e7b24fe4ee9a7/fixtures/contracts/slide-split.json).

- Provider commit: `002831e81e6f96121829993a956e7b24fe4ee9a7`
- Schema: `markdown-slide-split/1`
- SHA-256: `16b4f7c65a87289b5f8887c1cafe53019e4b5ffae41e3d98b93f967b1492fa46`

The same corpus checks Ironmate's slide importer. The browser's `markdownSlides`
function and Format Lab follow the provider's front matter, thematic breaks,
setext underline protection, empty middle slides, and lexical fenced-code rules.

To verify the copy and the existing HTML-preview fixture against that checkout:

```sh
python scripts/formatlab_markdown_contract.py ../markdown --check
```

Omit `--check` only when intentionally adopting a new provider contract, then
update this provenance and run the Format Lab contract tests with Node 26.
