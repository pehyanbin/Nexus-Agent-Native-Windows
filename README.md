# Nexus Agent

A local, single-user AI workspace. The React application and FastAPI backend run on your machine. SQLite stores conversations, task checkpoints, project data and file backups. The source archive includes a compiled web client in `dist/` so you can start without Node or Rust.

## Start locally

Extract the ZIP and open a terminal in the directory containing `launch.py`. Use Python 3.11 or 3.12 as a standard user.

**macOS or Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python launch.py
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe launch.py
```
<br>
<b>Windows Command Prompt</b>

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python launch.py
```
<br>

The launcher opens a private loopback URL. If no window opens, copy the full URL from your terminal. Keep it private. Stop with Ctrl+C. To reopen after a restart, use the new URL. The default data directory is `~/.nexus-agent`. Database tables and the first project are created automatically. Copy `.env.example` to `.env` to change the port, display name, data directory or browser launch preference.

## First five minutes

1. In **Agent** mode with **Local tools**, enter `/calc 17 * 13`. Expand the action card to inspect the result. This works without a model.
2. Open **Workspace files**, choose **File**, create `notes.md`, enter a line, view the diff and save. Enter `/read notes.md` or `/files` in the conversation.
3. Try `/remember Prefer short summaries`. Review the proposed memory before selecting **Allow once**. Inspect or delete it under **Settings → Memory**.
4. In **Settings → AI providers**, add a name, a trusted base URL, an optional key and a model ID. **Discover models** calls the models endpoint. **Test connection** sends a short chat request. Both actions save and select the profile. You can also enter a model ID manually. Switching base URLs clears stored authorization values.
5. Ask an instruction-following model to “Calculate 17 × 13 with the calculator, create result.txt with the result, then read it back and report what you observed.” Review each file request. Check the resulting file under **Artifacts**. If the model answers without calling tools, try the JSON protocol or another model.

Local tools use deterministic commands. They do not include an LLM. Other commands include `/search query`, `/open https://example.org` and `/run python -V`. Web requests need internet access. Terminal commands need the runner below.

## Provider configuration

Use a base ending at the API prefix, usually `/v1`. The adapter appends `/models` or `/chat/completions`. A bare origin gets `/v1` automatically. Loopback HTTP is permitted for local servers, including Ollama, LM Studio and vLLM. Hosted services such as OpenAI, DeepSeek and OpenRouter require HTTPS. Use the API prefix and model name supplied by your service. Model support varies.

Under **Generation and compatibility**, choose native tools, JSON object mode or text carrying validated JSON. Automatic mode starts with native calls and retries explicit compatibility errors using JSON, then text. Choose the token parameter your model accepts. Disable streaming for non-SSE servers. Optional headers are a JSON object of strings. Empty credential fields retain existing values unless you clear them. Usage reflects totals actually reported by the provider. Missing usage stays unreported. Context trimming estimates tokens from UTF-8 length, retains the objective, and compresses old tool groups. Increase the configured window or reduce the input if the server reports overflow.

**Chat** sends conversation context without tools. **Plan** permits read-only inspection and plan updates. **Agent** permits selected tools subject to confirmation. The sliders button controls available tool groups. Settings can further restrict execution. Inspector commands and research are separately initiated local actions. Approve only a request you understand. Pausing interrupts the current operation. Resume restarts the interrupted step and may require fresh approval. A stopped task can be resumed. After a crash check actual files before resuming an interrupted write.

## Offline terminal

Use a local Docker engine with Linux containers. From the application directory, build the trusted image once. This setup step downloads packages.

```sh
docker build -t nexus-runner:1 .
```

Use **Inspector → Terminal** to choose a relative working directory and enter a shell command. Approve the card in the conversation. Python, Node, Git, make and g++ are in the image. Use `/run node -e "console.log(6*7)"` to check. Exit zero applies staged workspace changes with backups. Other exits discard the staged changes. The runner has no network, so prepare dependencies in a reviewed Dockerfile before running a build. A missing runtime or image causes an error. No host shell fallback exists.

The workspace is deliberately small. Each file is limited to 4 MiB. Shell snapshots allow 64 MB across 6,000 entries. Links and special files are rejected. Document previews extract PDF text from up to 30 pages and DOCX paragraph text. The editor writes UTF-8 text. File history restores previous bytes for a selected file. To undo a creation delete the file, and to undo a move restore the source and remove the destination. Backups persist until local data is removed.

## Development and production

Use Node 22.12+ or Node 24 with npm. Activate the Python environment above.

```sh
npm ci
npm run build
python launch.py
```

For hot reload, run `npm run dev` in one terminal and `python launch.py --dev` in a second. Keep the default backend port 8765 in development. Open the URL from the Python process. Vite proxies the authenticated API. Production uses one FastAPI process with built assets. Avoid additional workers because task handles and the session token are process-local.

For native packaging, install the [Tauri 2 prerequisites](https://v2.tauri.app/start/prerequisites/) and Rust for your OS, activate the virtual environment and install `python -m pip install "pyinstaller>=6.12,<7"`. Run `npm ci` and `npm run desktop`. This builds the client, freezes Python and the web assets into a target-specific helper, and invokes the native bundler. Find local builds in `src-tauri/target/release/bundle`. Build on each target platform. Signing, notarization, distribution and a native installer are outside this source archive. The desktop wrapper uses a private local webview and shuts down the child through its stdin pipe.

For branding, edit `NEXUS_NAME` for the browser app. For packaged builds update the name in the Tauri config, Rust title and backend default, edit `icon.svg` and the mark in `src/Art.tsx`, then run `npm run tauri -- icon icon.svg`.

## Verification

```sh
python -m unittest discover -v
python -m pip install playwright
python -m playwright install chromium
python tests/browser.py
```

Set `CHROMIUM_BIN` to use an existing Chromium executable. The browser test needs a production build. After building the runner, set `NEXUS_TEST_DOCKER=1` and rerun the unit suite to enable the container check. The network contract tests start an isolated HTTP fixture that emits partial function calls and a final response based on a real file operation. No live model, secret, or external service is used in those tests.

## Code map

| Area | Entry points |
| --- | --- |
| App and streaming events | `launch.py`, `backend/api.py` |
| SQLite, encrypted provider secrets and backups | `backend/storage.py` |
| Provider transport, context and retries | `backend/providers.py` |
| Task checkpoints, tools and authorization | `backend/runtime.py`, `backend/registry.py`, `backend/permissions.py` |
| Execution handlers | `backend/files.py`, `backend/terminal.py`, `backend/research.py` |
| React, state, theme and panels | `src/main.tsx`, `src/store.ts`, `src/style.css`, `src/Inspector.tsx`, `src/Dialogs.tsx` |
| Desktop | `src-tauri/`, `scripts/sidecar.py` |

To add a tool, register a unique name, description, group, schema fields, handler, permission and timeout. The handler receives the task, an output callback and validated keyword arguments. Return a JSON object or raise a safe exception. For a new permission, explicitly extend the policy and preferences. Test denial and interruption before enabling the tool. An MCP adapter can register translated schemas and handlers here. No remote MCP bridge ships enabled.

Read [SECURITY.md](SECURITY.md) before connecting a model to private documents or running commands.

### Optional live checks

Run `python -m tests.live` with an existing model endpoint to test an actual model's use of the calculator. This sends a short arithmetic task and can incur provider charges. Enter the API key at the hidden prompt. The script uses a disposable project and reports failure if the model skips the tool or gives the wrong result.

Run `python tests/sidecar.py PATH_TO_FROZEN_HELPER` after freezing to check the helper's startup, static assets and authenticated API. Regenerate bundled client license notices after dependency changes with `python scripts/notices.py`.

### Context and output limits update

Under Settings → AI providers → Generation and compatibility, enter the model's maximum context window in tokens and select Unlimited (provider default) or Custom limit for maximum output tokens. Unlimited omits both output-limit API parameters; the provider still enforces its own limits. Existing profiles retain their saved numeric output limits. Context budgeting uses an approximate UTF-8 byte estimate and reserves up to 8192 tokens for generation in unlimited mode; this is not a generation cap. Existing history/attachment ingestion limits and timeouts remain unchanged.

To upgrade, stop the running application, back up its data directory and replace the application source and dist files, preserving your data and environment configuration. For a separately configured Docker Compose deployment, retain your compose file and volumes and run `docker compose up -d --build` from its directory. This archive itself does not include a Compose file.

## Windows command runner

Run the Python backend directly on Windows, not inside a Linux container. In Docker Desktop switch to Windows containers (requires a supported Windows edition and Hyper-V). Build the Windows runner:

```powershell
docker build --isolation=hyperv -f Dockerfile.windows -t nexus-runner-windows:1 .
python launch.py
```

`/run Get-ChildItem` uses PowerShell automatically on a Windows Docker engine. The model can select `shell: cmd` for CMD or `shell: powershell` for PowerShell. Linux engines continue to use the existing Linux image. The Windows image contains Windows system tools, not Python or Node. Windows container isolation, offline networking and bind mount permissions depend on the installed engine; if any required option is unsupported, execution fails rather than falling back to the host. Windows execution has not been integration-tested in this release.

### Native Windows diagnostics
Run the Python backend directly inside Windows (not inside a Linux container). The existing terminal approval applies. Exact commands `nvidia-smi`, `ver`, `dir`, `Get-Location`, and `Get-ChildItem` run using fixed native executable arguments; other commands retain Docker isolation. GPU access requires a compatible driver and VM GPU access. Native diagnostics are not a general Windows shell or an OS sandbox. Run Nexus as a standard user. Windows execution has not been tested in this build.


### Build it with Docker Compose 

Run docker compose : 
```
docker compose -f docker-compose.yml -f docker-compose.desktop.yml up -d
```

Stop Docker Compose : 
```
docker compose -f docker-compose.yml -f docker-compose.desktop.yml down
```

Build without previous cache : 
```
docker compose -f docker-compose.yml -f docker-compose.desktop.yml build --no-cache
```

Check logs : 
```
docker compose -f docker-compose.yml -f docker-compose.desktop.yml logs --tail=100
```

Check docker container status : 
- `docker ps`
- `docker ps -a`
