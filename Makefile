PYTHON ?= python
.PHONY: verify reproduce sources analyze amendments
verify:
	$(PYTHON) -m comparisons.next_quarter
	$(PYTHON) -m comparisons.explorer
	$(PYTHON) -m comparisons.prior_days
	$(PYTHON) -m unittest tools.test_source tools.test_amendments tools.test_prior_days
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
