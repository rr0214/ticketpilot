.PHONY: test eval verify lint-golden
test:
	@echo "TODO: run deterministic tests in tests/"
eval:
	npx promptfoo eval -c evals/promptfooconfig.yaml
verify:
	./scripts/verify_golden.sh
lint-golden:
	python3 scripts/validate_golden.py data/golden_v1/golden_v1.jsonl
