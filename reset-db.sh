#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

read -r -p "This deletes local Supabase data. Type RESET to continue: " confirm
[[ "$confirm" == "RESET" ]] || exit 1
(cd "$ROOT" && npx --yes supabase start && npx --yes supabase db reset)
