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

# ---- Triage agent (agents/triage) ----
.PHONY: test-triage eval-triage
test-triage:  ## triage unit tests (no model calls; DB tests skip if no DATABASE_URL is reachable)
	python3 -m pytest -q tests/triage
eval-triage:  ## score triage on golden_v1 (about 50 Haiku calls, under 1 cent); exits 1 if a release gate fails
	python3 -m agents.triage.evals.run_eval

# ---- Action agent + approval gate (agents/action, orchestrator/approval_gate.py) ----
TICKET ?= tkt_0007
.PHONY: test-action eval-action eval-action-dev propose
test-action:      ## verifier red-team, agent wiring, tracing, approval gate + DB triggers (no model calls)
	python3 -m pytest -q tests/action
eval-action:      ## golden_v1 expected actions, live (~50 calls, ~25 cents on Sonnet 5.5); exit 1 if a gate fails
	python3 -m agents.action.evals.run_eval --set golden
eval-action-dev:  ## dev set: the only set prompts are tuned on
	python3 -m agents.action.evals.run_eval --set dev
propose:          ## triage + action on one DB ticket; writes a pending proposal (make propose TICKET=tkt_0007)
	python3 -m agents.triage --ticket $(TICKET) && python3 -m agents.action --ticket $(TICKET)

# ---- Knowledge agent (RAG) ----
.PHONY: kb-ingest test-knowledge eval-knowledge eval-knowledge-stage1
kb-ingest:    ## chunk kb/ by section, embed (local WordLlama by default), load documents + doc_chunks; idempotent
	python3 -m agents.knowledge.ingest
test-knowledge:  ## knowledge unit tests (no model calls; DB tests skip if no DATABASE_URL is reachable)
	python3 -m pytest -q tests/knowledge
eval-knowledge-stage1: kb-ingest  ## hybrid search ablation on golden_v1 + dev set, no model calls ($0)
	python3 -m agents.knowledge.evals.run_eval --stage1-only
eval-knowledge: kb-ingest  ## full eval with the Haiku reranker (~77 calls, about 3 cents); exits 1 if a release gate fails
	python3 -m agents.knowledge.evals.run_eval

# ---- Orchestrator (orchestrator/): ticket -> triage -> knowledge || action -> route -> draft ----
.PHONY: run test-orchestrator eval-e2e
run:               ## whole pipeline on one DB ticket, persisted (make run TICKET=tkt_0007)
	python3 -m orchestrator --ticket $(TICKET)
test-orchestrator: ## routing table vs golden_v1 labels, fail-closed and flag guarantees, persistence (no model calls)
	python3 -m pytest -q tests/orchestrator
eval-e2e:          ## whole pipeline on golden_v1, live (~120 calls, about 17 cents); exit 1 if a release gate fails
	python3 -m orchestrator.evals.run_eval

# ---- Model gateway (shared/gateway.py): backup model, circuit breaker, cost ----
.PHONY: test-gateway gateway-report outage-drill
test-gateway:      ## when it switches and when it must not, breaker, backup evidence (no model calls)
	python3 -m pytest -q tests/gateway
gateway-report:    ## cost, latency and backup use per agent and model, from pipeline_runs ($0)
	python3 -m shared.gateway_report
outage-drill:      ## Haiku answers 529 to everything; whole pipeline on golden_v1 (~95 cents; exits 1: Investigation has no backup)
	python3 -m orchestrator.evals.run_eval --drafter real --outage claude-haiku-5-5 --label haiku_down_failover

# ---- Drafting agent (agents/drafting) ----
.PHONY: test-drafting eval-drafting eval-drafting-dev validate-drafting-judge drafting-upstream
test-drafting:     ## verifier red-team + agent wiring (no model calls)
	python3 -m pytest -q tests/drafting
eval-drafting-dev: ## dev set (34 tickets): the only set prompts are tuned on; ~20 cents with the judge
	python3 -m agents.drafting.evals.run_eval --set dev
eval-drafting:     ## golden_v1 once per prompt version (~30 cents with the judge); exit 1 if a release gate fails
	python3 -m agents.drafting.evals.run_eval --set golden
validate-drafting-judge: ## judge vs 22 drafts with known labels (12 planted errors); ~7 cents
	python3 -m agents.drafting.evals.validate_judge
drafting-upstream: ## rebuild the frozen eval inputs from recorded knowledge/action runs ($0 unless --live-knowledge)
	python3 -m agents.drafting.evals.build_upstream

# ---- Sam's console (console/, Streamlit) ----
.PHONY: console console-seed test-console console-snapshot
console:      ## Sam's review console at http://localhost:8501 (reads DATABASE_URL)
	python3 -m streamlit run console/app.py --server.headless true --browser.gatherUsageStats false
console-seed: kb-ingest ## real data for the console: the whole pipeline on every new seed ticket (~11 tickets, about 9 cents)
	python3 -m orchestrator --status new
test-console: ## console read-side tests (DB test skips if no database)
	python3 -m pytest -q tests/console
console-snapshot: ## rebuild console/demo_snapshot.sql.gz from the local DB (run after make db-load console-seed)
	pg_dump "$(DATABASE_URL)" --no-owner --no-privileges --no-comments --inserts --rows-per-insert=200 --schema=public | gzip -9 > console/demo_snapshot.sql.gz

# ---- Side-by-side (SxS) evals (evals/sxs): same tickets, two variants ----
.PHONY: test-sxs sxs sxs-pairwise
LA ?= A
LB ?= B
test-sxs:      ## SxS statistics and pairing (no model calls)
	python3 -m pytest -q tests/sxs
sxs:           ## pair two saved runs: wins/losses/ties, exact McNemar, cost + latency ($0). make sxs A=... B=... LA=v3 LB=v4 [AA=second run of A]
	python3 -m evals.sxs.compare $(A) $(B) --a $(LA) --b $(LB) $(if $(AA),--aa $(AA))
sxs-pairwise:  ## pairwise draft judge, both orders (~1 cent on Haiku). make sxs-pairwise A=... B=... LA=haiku LB=sonnet [SET=dev]
	python3 -m evals.sxs.pairwise_judge $(A) $(B) --a $(LA) --b $(LB) --set $(or $(SET),dev)

# ---- Executor (executor/): carries out human-approved actions exactly once. Plain code, no model ----
.PHONY: execute executor-status test-executor
execute:          ## execute every approved action once (python -m executor --loop 5 runs it as a worker)
	python3 -m executor
executor-status:  ## kill switches + recent executions
	python3 -m executor status
test-executor:    ## kill -9 mid-run then resume (ledger shows the refund once), switches, re-checks (no model calls)
	python3 -m pytest -q tests/executor

# ---- Investigation agent (agents/investigation): the only loop ----
.PHONY: test-investigation eval-investigation eval-investigation-dev investigation-world
test-investigation:       ## loop termination, budgets, groundedness checks, read-only tools (no model calls)
	python3 -m pytest -q tests/investigation
eval-investigation-dev:   ## 8 dev tickets, the only set prompts are tuned on (under 1 cent on Haiku)
	python3 -m agents.investigation.evals.run_eval --set dev
eval-investigation:       ## 12 golden_v1 tickets, once per prompt version (about 1 cent); exit 1 if a gate fails
	python3 -m agents.investigation.evals.run_eval --set golden
investigation-world:      ## regenerate agents/investigation/evals/world_v1.json from build_world.py
	python3 -m agents.investigation.evals.build_world

# ---- MCP connector (mcp_server/): TicketPilot as tools in Claude Desktop, Claude Code, Cursor ----
.PHONY: mcp test-mcp
mcp:          ## run the MCP server on stdio (what Claude Desktop launches); identity from TICKETPILOT_MCP_CLIENT
	python3 -m mcp_server
test-mcp:     ## tool contract, identity + permissions, PII and injection withholding, audit rows (no model calls)
	python3 -m pytest -q tests/mcp_server

# ---- Realistic tickets: golden_v2, incoming stream, realism test, launch scorecards ----
.PHONY: lint-golden-v2 test-golden-v2 golden-v2 stream-v1 stream eval-e2e-v2 by-family label-queue realism-score
lint-golden-v2:  ## lint golden_v2 (same rules as golden_v1)
	python3 scripts/validate_golden.py data/golden_v2/golden_v2.jsonl
test-golden-v2:  ## golden_v2 invariants: actions match the ledger facts, generator checks, per-family scorer (no model calls)
	python3 -m pytest -q tests/golden_v2
golden-v2:       ## regenerate golden_v2 (~$0.03 on Haiku; downloads the voice sources once)
	python3 -m data.generation.golden_v2.generate golden
stream-v1:       ## regenerate the incoming stream (~$0.02)
	python3 -m data.generation.golden_v2.generate stream --n 120
stream:          ## replay the stream into DATABASE_URL + Langfuse (~$1 for 120): make stream LIMIT=40
	python3 -m orchestrator.stream --drafter real --concurrency 4 $(if $(LIMIT),--limit $(LIMIT),)
eval-e2e-v2:     ## whole pipeline on golden_v2 (~$1.70)
	python3 -m orchestrator.evals.run_eval --golden data/golden_v2/golden_v2.jsonl --world data/golden_v2/world_v2.json --drafter real
by-family:       ## per-launch-family scorecard of a saved run ($0): make by-family RUN=evals/results/e2e_<run>.jsonl
	python3 -m evals.launch.by_family $(RUN)
label-queue:     ## fill the Langfuse queue "golden_v2 label review" from a saved run: make label-queue RUN=...
	python3 -m evals.launch.label_queue $(RUN)
realism-score:   ## score the blind test: make realism-score A="1 R, 2 G, ..."
	python3 -m evals.realism.score "$(A)"
