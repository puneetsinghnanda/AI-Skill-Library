# Team setup guide: set up your laptop and validate the Skill Library

| Field | Value |
| --- | --- |
| Status | Active |
| Owner | Puneet Singh Nanda |
| Approver | Puneet Singh Nanda |
| Audience | The six testers: Abhishek Verma, Ekjot Singh, Japman Singh, Yash Khorwal, Shubham Bansal, Gaurav Saini |
| Related | [TST-02 Team Validation Plan](TST-02-team-validation-plan.md) (the test scripts), [ADR 0006](../adr/0006-interim-github-sign-in-for-test-phase.md) (GitHub sign-in) |

This guide covers what each tester does on their own laptop. Commands are for **Windows PowerShell**. The test scripts themselves are in [TST-02 §5](TST-02-team-validation-plan.md#5-responsibilities-and-test-scripts-per-area).

**You do not set up any server or database.** Puneet runs the shared test environment. You get two things from him:

- the portal URL: `https://truminds-skills-test.onrender.com`
- the **GitHub OAuth Client ID** (not a secret)

## 1. The big picture

```text
 YOUR LAPTOP                                          SHARED (run by Puneet)
 ┌─────────────────────────────────────────┐         ┌──────────────────────────────┐
 │ Claude Code desktop app + truminds plugin│         │ Portal + insights service    │
 │ tsl  (gates, decide, signing, PRs)       │ ──────► │ https://truminds-skills-test │
 │ repo clone: code, tests, sample system   │  HTTPS  │        .onrender.com          │
 │ (optional) Docker: dev container, H3     │         │ sign-in with GitHub          │
 └─────────────────────────────────────────┘         └──────────────────────────────┘
```

Everything you test runs on your laptop. The shared service only signs you in, registers your signing key, and collects telemetry for the portal.

## 2. Do you need Docker?

**Not to start.** Install it only if your tests need it:

| You want to | Docker? |
| --- | --- |
| Install `tsl`, sign in, install the plugin, use the portal | **No** |
| Run skills and workflow steps that don't change code (requirement review, story split, impact analysis, design, threat model, estimate, test plan) | **No** |
| Run `tsl` tests, plugin tests, `tsl validate`, `tsl harness eval` | **No** (only uv) |
| Run portal tests | **No** (only Node.js) |
| Run **every** suite with one command (`make test-all`), including the insights service and sample-system tests that need PostgreSQL 16 | **Yes**, through the dev container (§4B) |
| Code steps of a workflow (`implement`, `unit-test`, `test-automation`): gate H3 runs lint and tests in a verifier container | **Yes**: Docker Desktop running; the first H3 run downloads the public verifier image (about 1 GB) |
| VAL-HAR-05 (verifier containers) | **Yes** |

By area:

| Area | Docker? |
| --- | --- |
| Abhishek, Ekjot (skills, workflows, roles) | Optional |
| Shubham (skill and hook execution, spikes) | Optional |
| Japman, Yash (harness) | **Yes**, for VAL-HAR-05 and H3 |
| Gaurav (telemetry, portal) | **Yes**, for the insights service tests (dev container) |

## 3. Install the basics (everyone, once)

| Tool | Install | Check |
| --- | --- | --- |
| Git 2.40+ | https://git-scm.com/download/win | `git --version` |
| uv | `powershell -c "irm https://astral.sh/uv/install.ps1 \| iex"` | `uv --version` |
| Node.js 22 LTS (portal and sample-system tests only) | https://nodejs.org | `node -v` |
| Claude Code desktop app | Company Claude seat; use a **local** session (not cloud, not Cowork) | The app opens and you are signed in |
| Docker Desktop (only if §2 says you need it) | https://www.docker.com/products/docker-desktop | Docker Desktop shows **Engine running** |

Clone the repo **outside OneDrive**:

```powershell
git clone https://github.com/puneetsinghnanda/AI-Skill-Library.git C:\dev\AI-Skill-Library
cd C:\dev\AI-Skill-Library
```

## 4. Run the test suites (phase A)

### 4A. Without Docker: run them directly

From `C:\dev\AI-Skill-Library`:

```powershell
cd tsl;                    uv run --python 3.12 pytest -q;  cd ..   # tsl, about 260 tests
cd schemas;                uv run --python 3.12 pytest -q;  cd ..   # schema fixtures
cd plugins\truminds\tests; uv run --python 3.12 pytest -q;  cd ..\..\..   # plugin, hooks
cd portal; npm ci; npm test; cd ..                                   # portal (Node), about 300 tests
```

The insights service and sample-system tests need PostgreSQL 16 binaries, so run those in the dev container (4B).

### 4B. With Docker: the dev container runs everything

1. Start **Docker Desktop** and wait until it shows **Engine running**.
2. In PowerShell, from the repo folder:
   ```powershell
   npx -y @devcontainers/cli up   --workspace-folder .        # first time 10–20 min; ends with "outcome":"success"
   npx -y @devcontainers/cli exec --workspace-folder . make test-all
   ```
   For a shell inside the container, use `npx -y @devcontainers/cli exec --workspace-folder . bash`.
3. Don't use VS Code's **Reopen in Container** button on Windows; use the commands above. Afterwards, VS Code can **Attach to Running Container**.

Every suite should pass. A failure is a finding (§8).

## 5. Install `tsl` connected to the test environment (everyone, once)

1. Create your settings file:
   ```powershell
   cd C:\dev\AI-Skill-Library
   Copy-Item deploy\render\tsl-org.github.toml.example deploy\render\tsl-org.github.toml
   notepad deploy\render\tsl-org.github.toml
   ```
   Change these two lines and save. The file is git-ignored, so it is never committed:
   ```toml
   github_client_id = "<Client ID from Puneet>"
   service_url = "https://truminds-skills-test.onrender.com"
   ```
2. Install, from the repo folder:
   ```powershell
   $env:TSL_ORG_FILE = "$PWD\deploy\render\tsl-org.github.toml"
   uv tool install --python 3.12 --reinstall --no-cache .\tsl
   Remove-Item Env:TSL_ORG_FILE
   tsl --version          # the version in tsl/src/tsl/__init__.py, for example tsl 0.1.8
   ```
   On macOS or Linux, the same in one line:
   ```bash
   TSL_ORG_FILE="$PWD/deploy/render/tsl-org.github.toml" uv tool install --python 3.12 --reinstall --no-cache ./tsl
   ```
   - Keep `--reinstall --no-cache`; without them, uv can reuse an old build that has no settings file.
   - Always set `TSL_ORG_FILE`. Without it, `tsl` has no sign-in settings and `tsl login` fails with E-AUTH-01.
   - Don't use `--editable`.
   - If `tsl` is "not recognized", run `uv tool update-shell` and reopen PowerShell.

## 6. Sign in (everyone, once)

1. Open https://truminds-skills-test.onrender.com in your browser. The first load can take up to a minute while the free service wakes up.
2. Click **Sign in with GitHub**, then **Authorize**. You see **"No Truminds role yet"** and your **pseudonym**, for example `eng-1a2b`. That's expected: your account now exists.
3. In PowerShell, run `tsl login`.
   - It prints a line like `To sign in, open https://github.com/login/device and enter the code ABCD-1234.`
   - Open that page and type the code. Check that GitHub shows *Signed in as* your own account, then click **Authorize**.
   - The first time, it stops with **E-AUTH-08** and names your pseudonym and GitHub login. That's expected.
4. **Send your pseudonym (`eng-xxxx`) to Puneet** in the team channel. The admin screens show pseudonyms only, never names or GitHub logins, so this is how the admin knows which row is you.
5. An admin grants your roles in **Admin → Role grants** (§6a). When they confirm, run `tsl login` again. It finishes with `Logged in as eng-xxxx, key key_…` and registers your signing key.
6. Check:
   ```powershell
   tsl whoami      # your pseudonym and roles
   tsl doctor      # login: provider github; service: https://truminds-skills-test.onrender.com
   ```
   - In `doctor`, `docker` shows **warn** if Docker isn't running. That's fine unless §2 says you need Docker.
   - Paste the `doctor` output into your verdict notes.
7. Refresh the portal. It shows the **TEST ENVIRONMENT** banner and your role.

## 6a. Roles (for the admins)

Roles are granted in the portal under **Admin → Role grants**, one grant per role and scope. **Nobody can grant or revoke their own roles** (E-ADM-01), so there are two admins (Puneet and one tester) who grant each other's roles. With GitHub sign-in there is no separate "app role" to set: it follows from the grants (`viewer` → Business, `engineer`/`skill_owner` → Engineer, `tech_lead`/`stage_approver`/`eng_lead` → TechLead, `admin` → Admin). The form's hints about "Entra app roles" don't apply in this test environment.

Every tester gets:

| Role | Applies to | Scope value |
| --- | --- | --- |
| `viewer` | Organisation | (none) |
| `engineer` | System | `SYS-SMP` |
| `tech_lead` | System | `SYS-SMP` |
| `stage_approver` | Stage | one grant each: `requirements`, `design`, `build`, `test`, `operate` |
| `eng_lead` | Organisation | (none) |
| `skill_owner` | Skill | a skill ID such as `implement` (only for the improvement-loop tests) |
| `admin` | Organisation | (none). Only the two admins |

`admin` alone does not let anyone run workflows: starting a run needs `engineer` or `tech_lead` on `SYS-SMP`, and approving a gate needs `tech_lead` or the stage's `stage_approver`. `tsl.yaml` sets `self_approval: false`, so **someone other than the run's owner** approves its gates.

## 7. Install the plugin and run a workflow (phases B and C)

**Install the plugin** (once):

```powershell
claude plugin marketplace add C:\dev\AI-Skill-Library
claude plugin install truminds@truminds-skill-library
```

Restart the Claude Code app. Typing `/truminds:` should list `run`, `status` and `resume`.

**Clone the sample system and its companion repo side by side, and point the companion at the sample** (once; `local.yaml` is git-ignored):

```powershell
cd C:\dev
git clone https://github.com/puneetsinghnanda/sample-health-mgmt-app.git
git clone https://github.com/puneetsinghnanda/cl-int-sys-smp2-companion.git
cd cl-int-sys-smp2-companion
New-Item -ItemType Directory -Force .tsl | Out-Null
Set-Content .tsl\local.yaml "schema: tsl-local.v1`nproduct_repos:`n  sample-system: ../sample-health-mgmt-app"
```

**Before every run or resume, check your laptop (about 30 seconds):**

```powershell
cd <your companion repo>
tsl doctor --run
```

Every line must be ✔ (⚠ is a warning). A ✖ line ends with the exact fix; do it, then run `tsl doctor --run` again.
Typical fixes: `tsl login` (your sign-in expired), opening the portal so the free service wakes up, starting Docker
Desktop, or `git pull` in the product clone.

**First time on a laptop, prove the whole chain once without AI (about 2 minutes):**

```powershell
tsl smoke
```

It starts a throwaway `SMOKE-<n>` run, writes canned content for the first step, runs every check, records a
review and a signed decision, cancels the run and confirms the portal received it. When it ends with
`✔ Smoke run passed`, the setup works and any later problem is about a skill's output, not your laptop.

**Run a workflow:**

1. In Claude Code, open a **local** session in `C:\dev\cl-int-sys-smp2-companion`, the folder with `tsl.yaml`. Not the AI-Skill-Library root.
2. Type `/truminds:run brownfield-change HMS-<n> <ticket-file>`.
   - The third argument is the ticket text. `tsl` copies it into the run as `artifacts/HMS-<n>/<run_id>/ticket.md`, and the first step reads it from there. Use forward slashes.
   - Skills run **only inside a run**. A skill that "refuses" outside one is correct behaviour.
   - Use a different ticket from your teammates (each `HMS-<n>` ticket has its own text file; pass the matching file) so you don't block each other with locks.
3. Follow the run:
   - **Questions:** answer in `open-questions.md`, then type `/truminds:resume <run_id>`.
   - **Approval gate:** the approver runs `/tsl-gate <run_id> approve|changes|reject|abort [comment]` in Claude Code (elsewhere: `tsl gate <run_id> approve|changes|reject|abort --comment TEXT`). It writes the decision, signs and pushes in one step; never edit `approvals.md` by hand. The run owner then types `/truminds:resume <run_id>`. With no run id, `/tsl-gate` lists the gates waiting for your role.
   - **Progress:** type `/truminds:status`. With Mods on in Claude Code, the **Truminds run** pane shows the run's steps with their bands, what it waits on and the open questions, and updates as the run goes. It opens by itself in a terminal at least 144 columns wide; otherwise type `/tsl-panel`.
4. Check the portal: your run and its steps appear in the Engineer view.

**Docker for code steps:** the brownfield run's `implement` and `unit-test` steps run gate H3 in the `node-22` verifier container. Start Docker Desktop before the run. The first time, `tsl` downloads the image from `ghcr.io/puneetsinghnanda` (public, about 1 GB). Without Docker, those steps stop with **E-H3-07**; start Docker, then `/truminds:resume <run_id>`. Workflows without code steps (`estimate`, `security-review`, `ux-review`, `pipeline-check`) need no Docker.

## 7a. Update to a new version

There is **no GitHub release yet**. A new version means the version on `main` (see `tsl/src/tsl/__init__.py`): `tsl` and the plugin both come from your clone. Don't look for a release, a tag or a wheel URL.

`tsl` and the plugin must be the same version, so update both. The steps are the same on Windows, macOS and Linux. Run them from your clone folder:

1. In your clone (`C:\dev\AI-Skill-Library`): `git checkout main`, then `git pull`.
2. Reinstall `tsl` exactly as in §5 step 2, with `TSL_ORG_FILE` set. Your settings file from §5 step 1 is still there.
   Windows, if you use the §9a `tsl.exe` workaround: the reinstall puts `tsl.exe` back. If `tsl --version` is then blocked, run the §9a commands again.
3. Update the plugin:
   ```text
   claude plugin marketplace update truminds-skill-library
   claude plugin update truminds@truminds-skill-library
   ```
4. Restart the Claude Code app.
5. Check: `tsl --version` and `claude plugin list` both show the new version, and `tsl doctor` has no ✖ line.

**Updating while a run is open.** While `tsl` and the plugin differ, the policy hook blocks every tool in a run (E-VER-01) except the update commands, so you can finish the update from inside Claude Code. Run each with the Bash tool as its own command, exactly as the hook's message shows them, with your clone's absolute path (for example `C:/dev/AI-Skill-Library`):

```bash
cd "C:/dev/AI-Skill-Library" && git pull
cd "C:/dev/AI-Skill-Library" && TSL_ORG_FILE="C:/dev/AI-Skill-Library/deploy/render/tsl-org.github.toml" uv tool install --python 3.12 --reinstall --no-cache --no-config ./tsl
claude plugin marketplace update truminds-skill-library
claude plugin update truminds@truminds-skill-library
```

Then run `/reload-plugins` or restart Claude Code, and resume the run. The progress panel refreshes by itself once the update command has finished. The `TSL_ORG_FILE` path must be absolute (the build reads a relative one from `./tsl`). These are refused when the run's companion or a product repo is inside the clone or contains it: then update from a terminal outside Claude Code. With a plugin added from GitHub instead of your clone, the two `claude plugin ... update` lines still run here, but `git pull` and the `tsl` reinstall need a terminal; with a plugin loaded any other way (for example `--plugin-dir`), or a `tsl` older than this rule, use a terminal for all of it. If the reinstall fails (network, build error), `uv` keeps the installed `tsl`, so run it again.

If `claude plugin marketplace list` shows `truminds-skill-library` coming from GitHub instead of your clone folder, remove it (`claude plugin marketplace remove truminds-skill-library`) and repeat the plugin install in §7. Otherwise the plugin and `tsl` can come from different commits.

A run you started before the update can usually be resumed after it (same major version). If resume stops with E-RUN-10, a skill changed in the update; ask a tech lead to run `tsl state repin <run_id>`.

## 8. Validate and report

- **What to test:** your area's table in TST-02 §5 (VAL-SKL, VAL-HAR, VAL-EXE, VAL-TEL), in phase order A → B → C.
- **One finding = one GitHub issue**, using the **Validation finding** template. Severity is S1 Blocker, S2 Major, S3 Minor or S4 Idea. Include:
  - the test ID
  - the exact command
  - the error code
  - what you expected (cite the doc)
  - what happened
- **Blocked?** Open an issue with the label `validation:blocked` straight away.
- **Verdict:** each area submits `docs/testing/validation/<area>-verdict.md` by pull request (TST-02 §8).
- **Rules:**
  - Sample system and invented data only.
  - No client names, client code, customer data, tokens or keys in issues or screenshots.
  - Never point anything at Jira, Confluence or a client system.

| Area | Who | Tests |
| --- | --- | --- |
| Skills, workflows, roles | Abhishek Verma, Ekjot Singh | TST-02 §5.1 |
| Harness, execution, `tsl verify` | Japman Singh, Yash Khorwal | TST-02 §5.2 |
| Skill and hook execution, spikes | Shubham Bansal | TST-02 §5.3 |
| Telemetry, portal statistics | Gaurav Saini | TST-02 §5.4 |

## 9. Troubleshooting

| Symptom | Fix |
| --- | --- |
| Portal or `tsl` hangs up to a minute, then works | The shared service was asleep. Open the portal first, then retry |
| `tsl doctor` shows provider `entra` or service `insights.example.invalid`, or `tsl login` fails with E-AUTH-01 "no identity configuration" | `tsl` was installed without the settings file. Repeat §5 exactly |
| Updating, Claude or a doc says release `vX.Y.Z` or its wheel isn't found | There are no releases yet. Update from your clone (§7a) |
| E-VER-01 "tsl … does not match plugin …" at session start, or every tool blocked in a run | `tsl` and the plugin are different versions. Do every step of §7a; the update commands still run from inside Claude Code (§7a, "Updating while a run is open") |
| `tsl login` says device flow is disabled, or GitHub says "redirect_uri is not associated" | Tell Puneet (OAuth App setting) |
| Still "No Truminds role yet" / E-AUTH-08 | Send your pseudonym to Puneet (§6.4); after the grants, run `tsl login` again |
| `E-AUTH-03` or `E-AUTH-04` when starting a run or approving | Missing `engineer` / `tech_lead` on `SYS-SMP` (§6a); `admin` is not enough |
| `E-ADM-01` when granting a role | You tried to grant yourself; the other admin must do it |
| `/truminds:` commands missing | Repeat the plugin install (§7) and restart the Claude Code app |
| A skill refuses to run | Start a run first: `/truminds:run <workflow> <ticket> <ticket-file>` |
| Claude can't find `tsl.yaml` | Wrong folder: open the session in your `cl-int-sys-smp2-companion` clone |
| `E-LOCK` when starting a run | Someone holds that ticket; pick another |
| `E-H3-07` at `implement` or `unit-test` | Docker isn't running, or the image couldn't download. Start Docker Desktop, check `docker pull ghcr.io/puneetsinghnanda/truminds/verifier-node-22:1` works, then `/truminds:resume <run_id>` |
| `devcontainers/cli` can't reach Docker | Start Docker Desktop and wait for **Engine running**; reopen VS Code if it was already open |
| `git commit` from Windows says `pre-commit not found` | Commit with `git commit --no-verify`, or commit inside the dev container |
| `git status` shows `.devcontainer/devcontainer-lock.json` | It's ignored on `main`; run `git pull` |
| Windows: every `tsl` command fails with `DLL load failed while importing _pydantic_core: An Application Control policy has blocked this file` | Your `tsl` was installed from a version without the pydantic pin and got a newer pydantic-core. `git pull`, then reinstall as in §5 step 2 (§9a). If the pinned DLL is blocked too, ask IT to allow it |
| Windows: `Program 'tsl.exe' failed to run: An Application Control policy has blocked this file` | App Control blocks the `tsl.exe` launcher; `tsl` itself still works. See §9a |

Still stuck? Open a `validation:blocked` issue with the command, the output (secrets removed) and your `tsl doctor` result.

### 9a. Windows App Control blocks `tsl`

Some Windows laptops run App Control (Smart App Control or a company policy). It can block a program file
it has not seen before, even one you installed yourself. Two `tsl` files have been blocked this way:

- **The pydantic-core DLL.** `uv tool install` doesn't use `tsl/uv.lock`, so before the pin it installed
  the newest pydantic, and a brand-new pydantic-core DLL was blocked. `tsl` now pins `pydantic` and
  `pydantic-core` to the tested versions. Pull `main` and reinstall (§5 step 2); `--reinstall --no-cache`
  replaces the blocked DLL.
- **The `tsl.exe` launcher** in `%USERPROFILE%\.local\bin`, which uv creates on every install. `uv.exe`
  and `claude.exe` in the same folder kept working. `tsl` still runs through its own Python, so replace
  the launcher with two small files that call it: `tsl.cmd` for PowerShell, and `tsl` for Git Bash (Claude
  Code runs `/truminds:run` and the plugin hooks in Git Bash). In PowerShell:
  ```powershell
  $bin = uv tool dir --bin
  $py  = Join-Path (uv tool dir) 'truminds-tsl\Scripts\python.exe'
  if (Test-Path "$bin\tsl.exe") { Move-Item -Force "$bin\tsl.exe" "$bin\tsl.exe.blocked" }
  [IO.File]::WriteAllText("$bin\tsl.cmd", "@`"$($py.Replace($env:APPDATA, '%APPDATA%'))`" -P -m tsl %*`r`n")
  [IO.File]::WriteAllText("$bin\tsl", "#!/bin/sh`nexec '$($py -replace '\\','/')' -P -m tsl `"`$@`"`n")
  tsl --version
  ```
  Keep `-P`: without it, Python looks in the current folder first, and the hooks run inside your
  repos, so a file or folder there with the name of a module `tsl` uses (even `tsl` itself) would run
  in its place. `tsl.cmd` names the Python path as `%APPDATA%\...`, because `cmd.exe` reads the file in
  the console's code page and a user folder with letters such as `é` would not match. The commands can
  be run again safely.

  Then restart Claude Code and run `tsl doctor`. Every reinstall (§7a) creates a new `tsl.exe`, which
  PowerShell, the progress panel and `/tsl-gate` pick before `tsl.cmd` (the hooks in Git Bash keep using
  the `tsl` file): if it is blocked too, run the commands above again. To undo, delete `tsl` and
  `tsl.cmd`; then, if a reinstall has already put a new `tsl.exe` there, delete `tsl.exe.blocked`,
  otherwise rename it back to `tsl.exe`.

  Limits of this workaround:
  - **The progress panel and `/tsl-gate` don't work.** They start `tsl` directly, without a shell, and on
    Windows that finds only `tsl.exe`: the panel stays empty and `/tsl-gate` can't run. `/truminds:run`,
    the plugin hooks and `tsl` commands in a terminal do work. If you need the panel, ask IT to allow
    `tsl.exe`.
  - `tsl.cmd` passes its arguments through `cmd.exe`: put an argument that holds `&`, `|`, `<`, `>` or `^`
    in quotes, and run a command whose argument holds `%` from Git Bash (`cmd.exe` expands `%NAME%` even
    inside quotes).
  - Each hook call starts one more process (the `tsl` script, then Python). On laptops with endpoint
    security that can add about 0.3-0.5 s per hook, and a tool call can run two or three hooks.

If your company manages App Control, you can also ask IT to allow these files instead.

## Done criteria

- Every tester has completed §3, §5, §6 and §7. `tsl doctor` shows `provider github` and the shared service, and the portal shows their roles.
- Every tester has run their phase A suites (§4) and started at least one run from `cl-int-sys-smp2-companion`.

## Open items

- **Verifier images** are published at `ghcr.io/puneetsinghnanda/truminds/verifier-*` (public) and pinned by digest in `plugins/truminds/verifiers/*/profile.yaml`. The images are amd64 only; an Apple-silicon Mac runs them under emulation, more slowly.
- CI and OTel ingest tokens are not yet created in the shared environment. They come with the end-to-end GitHub test.
- The test GitHub org and repos for real PRs (`tsl pr`, lead approval, `tsl ci-verify`): TBD by Puneet.
