PY ?= python

doctor:
	$(PY) -m delegatium doctor

simulate:
	$(PY) -m delegatium simulate

test:
	$(PY) -m unittest discover -s tests -q

examples:
	$(PY) scripts/run_examples.py

gates:
	$(PY) scripts/verify_all.py --fast

verify:
	$(PY) scripts/verify_all.py

claims:
	$(PY) scripts/bump_claims.py

serve:
	$(PY) -m delegatium serve --port 8080

.PHONY: doctor simulate test examples gates verify claims serve
