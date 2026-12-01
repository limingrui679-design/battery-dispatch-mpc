PYTHON ?= python
.PHONY: verify reproduce sources analyze
verify:
	$(PYTHON) -m tools.audit
reproduce:
	$(PYTHON) -m tools.reproduce
sources:
	$(PYTHON) -m tools.source
analyze:
	$(PYTHON) -m tools.experiment
	$(PYTHON) -m tools.report
