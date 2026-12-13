IGC := python3 skills/igotchu/scripts/igc.py

.PHONY: test validate docs eval check

test:            ## deterministic test suite (stdlib only)
	python3 -m unittest discover -s tests

validate:        ## catalog schema + Claude Code plugin manifest
	$(IGC) validate --catalog
	@command -v claude >/dev/null && claude plugin validate . --strict || echo "claude CLI not found; skipped plugin validation"

docs:            ## regenerate docs/checklist.md from the catalog
	python3 tools/gen_checklist.py

eval:            ## behavioral evals (uses real model calls; costs money)
	claude plugin eval . --trust-plugin --runs 1 --max-cost-usd 5 --no-publish

check: validate test
