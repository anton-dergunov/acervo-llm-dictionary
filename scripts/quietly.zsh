# Sourced by the Mac build scripts.

# A build step says what stage it is in and what it produced; the tools' own chatter -- asset
# tables, generated plists, replaced signatures -- says neither, so it is kept until it is worth
# reading. On failure everything the step wrote is printed before the script stops.
run_quietly() {
  local label=$1
  shift
  # Not `status`: zsh reserves that name for the last exit code, and assigning it is an error.
  local log step_status=0
  log=$(mktemp "${TMPDIR:-/tmp}/acervo-step.XXXXXX")
  "$@" >"$log" 2>&1 || step_status=$?
  if (( step_status != 0 )); then
    print -u2 "$label failed (exit $step_status):"
    cat "$log" >&2
    rm -f "$log"
    exit $step_status
  fi
  rm -f "$log"
}
