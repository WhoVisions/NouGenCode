---
name: opencode-nougen
description: "Wire OpenCode to NouGen: provider, MCP servers, primary agent, rules, key sync, and verified limits. Recursed from a live OpenCode config."
---

# Opencode Nougen

Recursed from a live OpenCode config into NouGenCode. Secrets are never copied.

## Config summary

- default model: `nvidia/nvidia/nemotron-3-ultra-550b-a55b`
- default agent: `nougen`
- provider `ollama` (Ollama (local GPU, $0)), host `localhost`, key via none/other; models: `Yukiai:e4b`, `gemma4:e2b-qat`, `yuki-ai:31b`, `yukiai-opencode`
- provider `nvidia` (NVIDIA NIM), host `integrate.api.nvidia.com`, key via file reference; models: `nvidia/nemotron-3-ultra-550b-a55b`
- provider `nvidia-operator` (NVIDIA NIM (operator@example.com)), host `integrate.api.nvidia.com`, key via file reference; models: `nvidia/nemotron-3-ultra-550b-a55b`
- MCP `nougen-shards` (local): `python`
- MCP `nougen-ctx` (local): `node`

## Agents

- `agents/nougen-small.md`: NouGen small-model agent (no MCP tools, short prompt). Use with e2b / e4b local models.
- `agents/nougen.md`: NouGen-authority primary agent (Yukiai). Runs on every model.

## Scripts

- `scripts/new-worktree.py`: Create an isolated git worktree for an OpenCode agent so it never edits a live checkout.
- `scripts/sync-keys.py`: Rewrite OpenCode NVIDIA key files from the NouGen keymaker (source of truth). Run from ~/Outpost/NouGen. Prints fingerprints only.

## Wiring recipe (what makes OpenCode work like a NouGen lane)

1. **Provider.** Add an OpenAI-compatible provider to `opencode.json`
   (`npm: @ai-sdk/openai-compatible`, `options.baseURL`, `options.apiKey`).
   Read the key from a file or env reference, never inline.
2. **MCP.** Register the shard server and the context-mode server under `mcp`
   (type `local`, command array, absolute `PYTHONPATH` / vault paths in `environment`).
3. **Agents.** Put a primary agent in `agents/<name>.md` (frontmatter `description`,
   `mode: primary`; body = system prompt). The body replaces the provider base prompt.
4. **Rules.** Global `AGENTS.md` in the config dir loads in every session.
5. **Keys.** The keymaker is the source of truth. A sync script rewrites the key
   files from it and prints fingerprints only.
6. **Model choice.** Pick the model in the session; new sessions inherit the last
   one used. There is no stored default-model setting in the desktop app.

## Observed limits (verified on a live run)

- OpenCode sends its own system prompt plus built-in tools, about 40k tokens per
  request. A model with a 4k context window cannot run it at all; 8k to 16k local
  models lose the task after a tool call or a context compaction.
- Local small models answered the identity prompt correctly under the custom agent
  but did not complete real tasks. A large hosted model completed them and its
  output matched the repository ground truth.
- The desktop app bundles its own OpenCode version, newer than the npm CLI. Config
  keys differ between them (`mcp.servers`, `providers`, `agents` in the newer one),
  so test against the app, not only the CLI.
- Never point an app agent at a live shared checkout: it will run git commands
  there. Give it a worktree: a helper (`scripts/new-worktree.py`) cuts one from
  `origin/<default>` on an `opencode/<slug>` branch, and the agent rules forbid git
  writes in any live checkout. Verified: the agent used the helper, edited only the
  worktree, and the live checkout stayed clean.
- Put worktrees inside the OpenCode workspace. A directory outside it triggers an
  `external_directory` permission prompt that auto-rejects in headless runs and
  blocks the agent from reading its own worktree.
