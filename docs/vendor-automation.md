# Public vendor placement in CI

Ordinary push/PR CI verifies checked-in vendor bytes against `vendor.lock.json`,
recreates the allowlisted files from their pinned upstream commits, and runs the
existing Python suite. Checkout credentials are not persisted. There is no
scheduled upstream promotion, repository writeback, or legacy provenance projection.

`vendor.lock.json` (schema `vendor-lock/1`) is the only provenance record: each
entry carries `repository`, `ref` (`main` for the owner's repositories), the full
40-hex `commit` actually placed, `source`, `destination`,
`blob_sha`, and `sha256`. The parent repository's canonical `vendor_sync.py recreate` verifies
checked-in bytes, retrieves the fixed commit sources into an empty staging
directory, verifies the new bytes, and verifies the resulting checkout.

The sole `vendor-locked` job publishes that verified snapshot as
`vendor-snapshot` via the parent's `vendor_stage.py`. The `tooling` job does not
wait for it: it checks the checked-out `vendor/` against `vendor.lock.json` before
running the existing pytest suite once. Its
`vendor-lock-py3.15` artifact records the bytes actually used; both evidence
uploads retain failure evidence. No separate duplicate product suite or
metadata producer remains.

ALM agents can reproduce verification in a disposable checkout:

```bash
git clone https://github.com/myon-bioinformatics/myon-bioinformatics.git .vendor-sync-tools
python -S .vendor-sync-tools/tools/vendor_sync.py recreate --manifest vendor.lock.json
```

Run the existing Python suite with uv after verification: `uv run pytest -v`.
