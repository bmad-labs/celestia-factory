# Sprint Change Proposal — Claude Code provider inheritance

- Date: 2026-11-01
- Status: Proposed by the Story 1.8 follow-up, 2026-11-01; accepted 2026-11-01 (batch, autonomous run)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

The Agents assume an authenticated `claude` in the Factory's own `CLAUDE_CONFIG_DIR`. A User who signs
in with an account gets no login there, and a User who points Claude Code at another endpoint (a local
proxy such as LiteLLM) gets neither the endpoint nor the key: `session_environment` drops every
secret-looking variable (AD-15), and the User's `~/.claude/settings.json` is never read.

The first real start showed both failures: every pane answered `Not logged in · Please run /login`,
and the Profiles' model ids did not exist on the proxy.

## 2. Impact Analysis

- **Epic 1, Story 1.8:** the launch path gains one read of the User's settings and one merge. No AC text
  changes; the story's AC only says the session gets the Profile flags.
- **Design:** `01-project-structure/configuration.md` (the inherited provider variables and the
  `apiKeyHelper` script), `04-egress-api/claude-cli.md` (the launch argv's model may be the User alias).
- **AD-15:** unchanged in spirit. No secret is copied: the key stays in the User's file and
  `apiKeyHelper` reads it at request time.
- **PRD:** no change.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `shared/domain/rules/claude_provider.py` (new)

`ClaudeProvider.from_settings(document)` reads the `env` of the User's `~/.claude/settings.json`:

| Key | Use |
| --- | --- |
| `ANTHROPIC_BASE_URL` | rendered into each Role settings file |
| `ANTHROPIC_AUTH_TOKEN`, then `ANTHROPIC_API_KEY` | names the variable `apiKeyHelper` prints; never copied |
| `ANTHROPIC_DEFAULT_OPUS_MODEL`, `…SONNET…`, `…HAIKU…` | maps a Profile model by family (`opus`, `sonnet`, `haiku`) |

`model_for()` leaves a Profile id alone when the User names no alias for its family.

### 4.2 `shared/files/repositories/user_claude_settings_repository.py` (new)

Reads that file; a missing or broken file means no inheritance, and the Agents keep the config
folder's own login.

### 4.3 `modules/sessions/commands/handlers/launch_session_handler.py`

- The launch model is `provider.model_for(profile.model)`, so the argv and `session.started` carry the
  model the User's endpoint knows.
- `_render_settings` merges the base URL into `env` and sets `apiKeyHelper` to
  `<home>/bin/claude-key`, a small script the handler writes (mode `0700`, no secret) that reads the
  key from the User's settings file.

### 4.4 `configuration.md`

Add the inherited variables and the helper script to the session environment table.

## 5. Implementation Handoff

- **Scope:** Minor. The User accepts or rejects; the design edits follow acceptance.
- **Success:** a session launched on a machine whose `~/.claude/settings.json` names a proxy carries
  that base URL, an `apiKeyHelper`, and the proxy's model ids, and the rendered settings hold no key.
