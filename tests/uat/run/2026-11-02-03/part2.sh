. "$RUN_DIR/env.sh"
cd "$PROJECT_ROOT"
uv run --no-project tools/render_agent_commands.py --check \
  > "$RUN_DIR/evidence/tc-3301-render.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3301-render.txt"
cat "$RUN_DIR/evidence/tc-3301-render.txt"
