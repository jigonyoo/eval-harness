.PHONY: demo gate buggy test docker

demo: ## show the before/after the gate would catch
	@echo "\n### AFTER (fixed pipeline) — clears the gate ###"
	@python -m eval_harness.run --threshold 0.90 || true
	@echo "\n### BEFORE (shipped bug) — gate blocks the release ###"
	@python -m eval_harness.run --buggy --threshold 0.90 || true

gate: ## run the gate on the fixed pipeline (CI uses this)
	@python -m eval_harness.run --threshold 0.90

buggy: ## reproduce the shipped amount-parsing bug
	@python -m eval_harness.run --buggy --threshold 0.90

test: ## run the contract tests
	@pytest -q

docker: ## build + run the offline scorecard in a container
	@docker compose up --build
