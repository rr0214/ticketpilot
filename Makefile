.PHONY: test eval verify kb
test:
	@echo "TODO: run deterministic tests in tests/"
eval:
	npx promptfoo eval -c evals/promptfooconfig.yaml
verify:
	./scripts/verify_golden.sh
kb:
	python3 scripts/validate_kb.py
