PYTHON ?= python
.PHONY: verify reproduce sources analyze amendments
verify:
	$(PYTHON) -m comparisons.explorer
	$(PYTHON) -m unittest tools.test_source tools.test_amendments
	$(PYTHON) -m tools.audit
reproduce:
	$(PYTHON) -m tools.reproduce
sources:
	$(PYTHON) -m tools.source
analyze:
	$(PYTHON) -m tools.experiment
	$(PYTHON) -m tools.report
amendments:
	$(PYTHON) -m comparisons.amendments
	$(PYTHON) -m comparisons.check_amendments
