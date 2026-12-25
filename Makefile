raugen-pdf/install: ## PDF: install
	@python3 -m venv $(PWD)/modules/raugen-pdf/.venv
	@$(PWD)/modules/raugen-pdf/.venv/bin/pip install -r $(PWD)/modules/raugen-pdf/requirements.txt
	@$(PWD)/modules/raugen-pdf/.venv/bin/pip install -e $(PWD)/modules/raugen-pdf

raugen-pdf/test: ## PDF: test
	@cd $(PWD)/modules/raugen-pdf && QT_QPA_PLATFORM=offscreen .venv/bin/pytest

raugen-pdf/run: ## PDF: run
	@cd $(PWD)/modules/raugen-pdf && .venv/bin/python -m raugen_pdf

raugen-pdf/package: ## PDF: build the package for this system
	@cd $(PWD)/modules/raugen-pdf && .venv/bin/pip install -e ".[pack]" && .venv/bin/python packaging/build.py
