.PHONY: test eval verify lint-golden db-up db-down db-reset db-shell db-load seed-gen test-db kb

DATABASE_URL ?= postgresql://ticketpilot:ticketpilot@localhost:5432/ticketpilot

test: test-db
	@echo "TODO: run remaining deterministic tests in tests/"
eval:
	npx promptfoo eval -c evals/promptfooconfig.yaml
verify:
	./scripts/verify_golden.sh
lint-golden:
	python3 scripts/validate_golden.py data/golden_v1/golden_v1.jsonl

# ---- Database (Postgres 16 + pgvector) ----
db-up:        ## start local DB; loads schema + seed on first start
	docker compose up -d --wait db
db-down:
	docker compose down
db-reset:     ## wipe the volume and reload schema + seed
	docker compose down -v && docker compose up -d --wait db
db-shell:
	psql "$(DATABASE_URL)"
db-load:      ## apply migrations + seed to any DATABASE_URL (CI, Supabase, Neon)
	for f in supabase/migrations/*.sql; do psql "$(DATABASE_URL)" -v ON_ERROR_STOP=1 -q -f $$f || exit 1; done
	psql "$(DATABASE_URL)" -v ON_ERROR_STOP=1 -q -f supabase/seed.sql
seed-gen:     ## regenerate supabase/seed.sql (deterministic)
	python3 data/generation/seed_ledgerly.py
test-db:      ## planted scenarios + trust-layer guarantees
	psql "$(DATABASE_URL)" -q -f tests/db/test_schema_and_seed.sql
kb:           ## validate the Ledgerly knowledge base (IDs, citations, use-case coverage)
	python3 scripts/validate_kb.py
