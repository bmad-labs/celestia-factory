#!/bin/sh
# Story 3.3 run paths. The case reads the checkout's skill, the installed BMAD script and the reader only.
# RUN_DIR defaults to this file's folder, so the case runs even when only the run folder is copied.
if [ -z "${RUN_DIR:-}" ]; then
  RUN_DIR="$(cd "$(dirname "$0")" && pwd)"
fi
export RUN_DIR
# A guest copy has no .git, so the checkout is the run folder's fourth parent when git cannot answer.
if [ -z "${PROJECT_ROOT:-}" ]; then
  PROJECT_ROOT="$(git -C "$RUN_DIR" rev-parse --show-toplevel 2>/dev/null)"
fi
if [ -z "${PROJECT_ROOT:-}" ]; then
  PROJECT_ROOT="$(cd "$RUN_DIR/../../../.." && pwd)"
fi
export PROJECT_ROOT
# A non-interactive SSH shell has a minimal PATH; uv lives in Homebrew on the guest.
PATH="/opt/homebrew/bin:$PATH"
export PATH
