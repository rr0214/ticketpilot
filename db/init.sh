#!/bin/sh
# Runs once, on the container's first start: apply every migration in order, then the seed.
set -e
for f in /supabase/migrations/*.sql; do
  echo "migrate: $f"
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -q -f "$f"
done
echo "seed: /supabase/seed.sql"
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -q -f /supabase/seed.sql
