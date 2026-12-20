## What this changes

<!-- One or two sentences: what a reader of the code or the output will see. -->

## Checklist

- [ ] `python -m pytest`, `python -m ruff check src tests` and `python -m mypy` pass
- [ ] There is a test that fails before this change and passes after it
- [ ] No new runtime dependency
- [ ] If the certificate format changed: `CERTIFICATE_VERSION` is bumped and `docs/certificates.md` is updated
- [ ] If the trusted base changed: `docs/trusted-base.md` is updated, and any growth is explained here
- [ ] The README still claims no more than the certificate proves
