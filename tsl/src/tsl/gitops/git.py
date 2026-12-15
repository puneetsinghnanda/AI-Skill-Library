"""Thin wrapper over the git command line (SDD-04 §2.2: no GitPython)."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from tsl.core import proc
from tsl.core.errors import TslError

# A git lock file older than this was left by a git command that died (D2).
STALE_GIT_LOCK_S = 120
# Left over from a sync that did not finish: not a network problem (D2).
REPAIR_HINT = (
    "A companion sync did not finish. /truminds:resume <run_id> (tsl state resume <run_id>) "
    "repairs it; tsl doctor --run shows what is left"
)
_LEFTOVER = ("index.lock", "rebase-merge", "rebase-apply", "rebase in progress", "middle of")
# Commands that take .git/index.lock: run again when another git process holds it right now.
_INDEX_WRITERS = ("add", "rm", "mv", "commit", "reset", "checkout")


def _hint(text: str) -> str | None:
    """A cause-specific next step: None keeps E-GIT-01's network hint (fetch, push)."""
    low = text.lower()
    return REPAIR_HINT if any(k in low for k in _LEFTOVER) else None


class GitError(Exception):
    def __init__(self, op: str, detail: str, next_: str | None = None) -> None:
        super().__init__(f"git {op}: {detail}")
        self.op = op
        self.detail = detail
        self.next = next_

    def tsl(self) -> TslError:
        return TslError("E-GIT-01", op=self.op, detail=self.detail[:120], next=self.next)


def commit_conflict_error(paths: list[str]) -> GitError:
    """A commit of ours and one on GitHub changed the same lines. The sync was undone, so
    nothing is lost; usually two sessions or laptops wrote the same run."""
    first = paths[0]
    return GitError(
        "rebase",
        f"your unpushed commits and GitHub both changed {first}; the sync was undone, "
        "nothing was lost",
        "Usually two sessions wrote this run: close the other one, then ask your tech lead "
        f"to merge {first} (git log origin/main..HEAD shows your commits)",
    )


def _quote(arg: str) -> str:
    """A path as one shell argument (spaces in a Windows profile name)."""
    return f'"{arg}"' if any(c in arg for c in " \t'&;()") else arg


def rebase_refused_error(stderr: str, repo: Path | str, started: bool) -> GitError:
    """A sync (git rebase --autostash) that git stopped with no conflicted file: git's own
    reason, never "both changed" (issue #109). `started` false: it stopped before it started,
    so nothing was changed; true: tsl aborted it, so the branch is as before the sync."""
    lines = [ln.rstrip() for ln in (stderr or "").splitlines()]
    files = [ln.strip() for ln in lines if ln.startswith("\t")]
    lead = "the sync stopped and was undone" if started else "the sync could not start"
    if files:
        first = files[0]
        more = f" and {len(files) - 1} more" if len(files) > 1 else ""
        return GitError(
            "rebase",
            f"{lead}, nothing was changed: git would have overwritten {first}{more}",
            # Never git add it: a file removed from git on purpose (git rm --cached) would be
            # recorded again by the next commit (Ekjot, PR #114).
            f"move {_quote(first)} aside, or commit its removal, then repeat "
            f"(git -C {_quote(str(repo))} status shows it)",
        )
    why = next(
        (ln for ln in lines if ln.startswith(("error:", "fatal:"))), lines[0] if lines else ""
    )
    return GitError(
        "rebase",
        f"{lead}, nothing was changed: {why[:120]}",
        f"git -C {_quote(str(repo))} status shows why; fix that, then repeat",
    )


def conflict_error(paths: list[str]) -> GitError:
    """Local edits that collide with what is on GitHub: say which file and how to keep GitHub's."""
    first = paths[0]
    return GitError(
        "pull",
        f"your local edits to {first} conflict with the version on GitHub",
        f"Keep GitHub's version: git checkout HEAD -- {first}; then git stash list and, if the "
        "entry is only that edit, git stash drop. Never edit runs/ files by hand",
    )


class Git:
    def __init__(self, cwd: Path) -> None:
        self.cwd = cwd
        self.last_error: GitError | None = None  # why the last sync_push failed

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["LC_ALL"] = "C"
        return env

    def run(
        self, *args: str, check: bool = True, input_: str | None = None, timeout: float = 60
    ) -> subprocess.CompletedProcess[str]:
        for wait in (0.2, 0.5, 1.0, 2.0, None):
            try:
                p = proc.run(
                    ["git", *args], cwd=self.cwd, input_=input_, env=self._env(), timeout=timeout
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise GitError(args[0], type(exc).__name__) from exc
            # Another git process (a second tsl command, an IDE) holds the index right now:
            # the command did nothing, so wait and run it again.
            if (
                wait is None
                or p.returncode == 0
                or args[0] not in _INDEX_WRITERS
                or "index.lock" not in (p.stderr or "")
            ):
                break
            time.sleep(wait)
        if check and p.returncode != 0:
            text = (p.stderr or p.stdout).strip()
            lines = text.splitlines()
            raise GitError(args[0], lines[-1] if lines else f"exit {p.returncode}", _hint(text))
        return p

    def out(self, *args: str) -> str:
        return self.run(*args).stdout.strip()

    def ok(self, *args: str) -> bool:
        return self.run(*args, check=False).returncode == 0

    def raw(self, *args: str) -> bytes | None:
        try:
            p = proc.run(["git", *args], cwd=self.cwd, text=False, env=self._env(), timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return p.stdout if p.returncode == 0 else None

    # ---- queries
    def is_repo(self) -> bool:
        return self.ok("rev-parse", "--git-dir")

    def head(self) -> str:
        return self.out("rev-parse", "HEAD")

    def branch(self) -> str:
        return self.out("rev-parse", "--abbrev-ref", "HEAD")

    def has_remote(self, name: str = "origin") -> bool:
        return name in self.out("remote").split()

    def exists_at(self, ref: str, path: str) -> bool:
        return self.ok("cat-file", "-e", f"{ref}:{path}")

    def show(self, ref: str, path: str) -> bytes | None:
        return self.raw("show", f"{ref}:{path}")

    def show_many(self, ref: str, paths: list[str]) -> dict[str, bytes]:
        """The files at `ref`, read by one `git cat-file --batch` instead of a `git show` each.
        A path that is not a file there, or any failure, is left out: ask show() for it."""
        wanted = [p for p in paths if "\n" not in p and "\r" not in p]
        if not wanted:
            return {}
        names = "".join(f"{ref}:{p}\n" for p in wanted).encode("utf-8")
        try:
            p = proc.run(
                ["git", "cat-file", "--batch"],
                cwd=self.cwd,
                input_=names,
                text=False,
                env=self._env(),
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired):
            return {}
        if p.returncode != 0:
            return {}
        out, pos = p.stdout, 0
        found: dict[str, bytes] = {}
        for path in wanted:  # one answer per name, in order
            end = out.find(b"\n", pos)
            if end < 0:
                break
            head, pos = out[pos:end], end + 1
            if head.endswith((b" missing", b" ambiguous")):
                continue
            _oid, kind, size = head.rsplit(b" ", 2)
            n = int(size)
            if kind == b"blob":
                found[path] = out[pos : pos + n]
            pos += n + 1  # the content and its newline
        return found

    def resolve(self, ref: str) -> str | None:
        p = self.run("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
        return p.stdout.strip() if p.returncode == 0 else None

    def tree_of(self, ref: str) -> str:
        return self.out("rev-parse", f"{ref}^{{tree}}")

    def is_ancestor(self, a: str, b: str) -> bool:
        return self.ok("merge-base", "--is-ancestor", a, b)

    def ls_tree(self, commit: str, scope: str = ".") -> list[str]:
        args = ["ls-tree", "-r", "--name-only", "-z", commit]
        if scope not in (".", ""):
            args += ["--", scope]
        p = self.run(*args)
        return sorted(x for x in p.stdout.split("\0") if x)

    def rev_list_count(self, src: str, head: str, scope: str = ".") -> int:
        args = ["rev-list", "--count", "--first-parent", f"{src}..{head}"]
        if scope not in (".", ""):
            args += ["--", scope]
        return int(self.out(*args) or "0")

    def diff_names(self, a: str, b: str, scope: str = ".") -> list[str]:
        args = ["diff", "--name-only", a, b]
        if scope not in (".", ""):
            args += ["--", scope]
        return [x for x in self.out(*args).splitlines() if x]

    def diff_bytes(self, a: str, b: str) -> bytes:
        return self.raw("diff", "--binary", "--no-color", "--no-ext-diff", a, b) or b""

    def numstat(self, a: str, b: str) -> tuple[int, int, list[str]]:
        added = deleted = 0
        files: list[str] = []
        for line in self.out("diff", "--numstat", a, b).splitlines():
            parts = line.split("\t")
            if len(parts) != 3:
                continue
            files.append(parts[2])
            if parts[0] != "-":
                added += int(parts[0])
                deleted += int(parts[1])
        return added, deleted, files

    def is_tracked(self, rel: str) -> bool:
        return self.ok("ls-files", "--error-unmatch", "--", rel)

    def unpushed(self, branch: str, paths: list[str]) -> bool:
        if not self.has_remote():
            return True
        upstream = f"origin/{branch}"
        if self.resolve(upstream) is None:
            return True
        return bool(self.out("log", "--oneline", f"{upstream}..HEAD", "--", *paths))

    # ---- changes
    def mv(self, src: str, dst: str) -> None:
        (self.cwd / dst).parent.mkdir(parents=True, exist_ok=True)
        if self.is_tracked(src):
            self.run("mv", "-k", "--", src, dst)
        if (self.cwd / src).exists():
            shutil.move(str(self.cwd / src), str(self.cwd / dst))

    def commit(self, message: str, paths: list[str], trailer: str | None = None) -> str | None:
        if self.leftovers()["rebase"]:
            # A commit now would land on the half-finished rebase, and repairing it (rebase
            # --abort) would drop it. The files stay on disk; the repair commits them later.
            raise GitError("commit", "a companion sync did not finish", REPAIR_HINT)
        existing = [p for p in paths if (self.cwd / p).exists() or self.is_tracked(p)]
        if existing:
            self.run("add", "-A", "--", *existing)
            # machine-local files never enter history (SDD-02 §11.2, SDD-12 §3.1)
            self.run(
                "rm",
                "-q",
                "--cached",
                "--ignore-unmatch",
                "--",
                ":(glob)**/.local.lock",
                ":(glob).tsl/**",
                check=False,
            )
        if self.ok("diff", "--cached", "--quiet"):
            return None
        msg = message + (f"\n\n{trailer}" if trailer else "")
        self.run("commit", "-q", "-m", msg)
        return self.head()

    def fetch(self) -> None:
        self.run("fetch", "-q", "origin", timeout=60)

    def unmerged(self) -> list[str]:
        return self.run("diff", "--name-only", "--diff-filter=U", check=False).stdout.split()

    # tsl's own folders in the companion repo: the only places a sync stages files itself.
    RUN_DIRS = ("artifacts", "runs")

    def shadowed_untracked(self) -> list[str]:
        """Untracked files in tsl's run folders at paths the last commit tracks: a staged move or
        delete with a new file written at the old path. An older tsl archived a retried step's
        files with git mv (staged) and the new attempt wrote new ones in their place; a rebase's
        autostash leaves those out, and its reset --hard then refuses to overwrite them (#109).
        Files outside the run folders are never staged (a file untracked on purpose stays so)."""
        raw = self.raw("ls-files", "-z", "--others", "--exclude-standard", "--", *self.RUN_DIRS)
        others = [x for x in (raw or b"").decode("utf-8", "surrogateescape").split("\0") if x]
        if not others:
            return []
        head = self.raw("ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *self.RUN_DIRS)
        if head is None:
            return []
        tracked = set(head.decode("utf-8", "surrogateescape").split("\0"))
        return [x for x in others if x in tracked]

    # A rebase that git stopped before it started leaves only its autostash; any of these
    # means it started (rebase-merge or rebase-apply), or is a git am, and is never touched.
    _STARTED = ("head-name", "onto", "git-rebase-todo", "applying", "rebasing", "next", "last")

    def _unstarted_rebase(self, gd: Path | None = None) -> tuple[Path, str] | None:
        """(state folder, autostash commit) of a rebase that stopped before it started, the
        commit "" when it kept none; None when there is no such rebase. Git leaves
        .git/rebase-merge (or rebase-apply) with its autostash only: HEAD and the files are
        as they were, and git rebase --abort fails for want of head-name (run HMS-48, #109)."""
        gd = gd or self.git_dir()
        for name in ("rebase-merge", "rebase-apply"):
            d = gd / name
            if d.is_dir():
                if any((d / f).exists() for f in self._STARTED):
                    return None
                a = d / "autostash"
                return d, (a.read_text(encoding="utf-8").strip() if a.is_file() else "")
        return None

    def _stash_count(self) -> int:
        return len(self.run("stash", "list", check=False).stdout.splitlines())

    def _clear_unstarted_rebase(self, branch: str | None) -> dict[str, Any] | None:
        """Clear a rebase that stopped before it started: git rebase --quit, which keeps its
        autostash in git stash. That copy is dropped again only when the tracked files on disk
        still match it exactly; otherwise (a reset that wrote some files before it failed, or
        files written since) it stays. None when there is no such rebase; raises GitError when
        it cannot be cleared. Returns {"stash_kept": bool}.

        Only tsl's own: with `branch`, HEAD must still be that branch (an unstarted rebase never
        left it); a rebase of any other branch is its owner's, never touched, and reported
        (SDD-02 §11). `branch` None is for the one rebase() itself just left, in this call."""
        found = self._unstarted_rebase()
        if found is None:
            return None
        if branch is not None:
            here = self.run("symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
            if here != f"refs/heads/{branch}":
                raise GitError(
                    "rebase",
                    f"a rebase of {here or 'a detached HEAD'} stopped before it started in the "
                    "companion repo",
                    "It is not tsl's: clear it with git rebase --quit (or ask its owner), "
                    "then repeat",
                )
        d, stash = found
        before = self._stash_count()
        p = self.run("rebase", "--quit", check=False)
        if d.is_dir():
            lines = (p.stderr or p.stdout).strip().splitlines()
            raise GitError(
                "rebase",
                "could not clear a sync that stopped before it started: "
                + (lines[-1] if lines else "?"),
                f"git -C {_quote(str(self.cwd))} rebase --quit, then repeat",
            )
        kept = self._stash_count() > before
        if kept and stash:
            top = self.run("rev-parse", "-q", "--verify", "refs/stash", check=False).stdout.strip()
            if top == stash and self._on_disk(stash):
                self.run("stash", "drop", "-q", check=False)
                kept = False
        return {"stash_kept": kept}

    def _on_disk(self, commit: str) -> bool:
        """True when every file of `commit` that the index differs on is on disk with the same
        content. An autostash holds a shadowed file (untracked where the index has a staged
        delete) as present, so git diff lists it as deleted although it is on disk: its content
        is compared by hash. Any other difference, or a failing git call, is False."""
        p = self.run("diff", "--name-status", "-z", "--no-renames", commit, "--", check=False)
        if p.returncode != 0:  # without --exit-code, only a failing git call is non-zero
            return False
        parts = [x for x in p.stdout.split("\0") if x]
        for status, path in zip(parts[::2], parts[1::2], strict=False):
            if status != "D" or not (self.cwd / path).is_file():
                return False
            blob = self.run("rev-parse", "-q", "--verify", f"{commit}:{path}", check=False)
            here = self.run("hash-object", "--", path, check=False)
            if blob.returncode or here.returncode or blob.stdout.strip() != here.stdout.strip():
                return False
        return True

    def _stage(self, paths: list[str]) -> None:
        """git add -A for many paths, read from stdin: no command-line length limit."""
        self.run(
            "add", "-A", "--pathspec-from-file=-", "--pathspec-file-nul", input_="\0".join(paths)
        )

    def rebase(self, onto: str, branch: str | None = None) -> None:
        """Rebase the current branch onto `onto` with autostash. `branch` is the companion
        branch (default: `onto` without its origin/), whose leftover unstarted rebase is
        cleared first; one of another branch is left alone (GitError)."""
        if left := self.unmerged():
            raise conflict_error(left)
        if branch is None and onto.startswith("origin/"):
            branch = onto.removeprefix("origin/")
        if branch is not None:
            self._clear_unstarted_rebase(branch)  # one an older tsl left (#109)
        elif self._unstarted_rebase() is not None:
            raise GitError(
                "rebase",
                "a rebase that stopped before it started is in the companion repo",
                "Clear it with git rebase --quit, then repeat",
            )
        if shadowed := self.shadowed_untracked():
            # Staged, so the autostash keeps them and its reset --hard can put the old files
            # back under them; the run's next commit stages them anyway (#109).
            self._stage(shadowed)
        p = self.run("rebase", "-q", "--autostash", onto, check=False)
        if self.leftovers()["rebase"]:
            left = self.unmerged()
            text = p.stderr or p.stdout
            # The unstarted rebase this call just left is tsl's own, whatever the branch.
            if not left and self._clear_unstarted_rebase(None) is not None:
                raise rebase_refused_error(text, self.cwd, started=False)
            # A commit of ours and one on GitHub changed the same lines: undo the sync, so no
            # rebase is ever left half-finished by tsl itself (D2), and name the file. A rebase
            # that stopped with no conflicted file is not a conflict: git's reason is reported.
            self.run("rebase", "--abort", check=False)
            if left:
                raise commit_conflict_error(left)
            raise rebase_refused_error(text, self.cwd, started=True)
        if left := self.unmerged():  # the autostash did not re-apply cleanly
            raise conflict_error(left)
        if p.returncode != 0:
            text = (p.stderr or "conflict").strip()
            # A rebase is local: whatever stopped it, the network is not the cause.
            raise GitError("rebase", text[:120], _hint(text) or REPAIR_HINT)

    # ---- repair (D2)
    def git_dir(self) -> Path:
        return Path(self.out("rev-parse", "--absolute-git-dir"))

    def leftovers(self) -> dict[str, str | float | None]:
        """What a git command that died left in the repo: a rebase still in progress (its
        branch), and the age in seconds of the index lock. Reads files only."""
        gd = self.git_dir()
        head: str | None = None
        for name in ("rebase-merge", "rebase-apply"):
            d = gd / name
            if d.is_dir():
                hp = d / "head-name"
                head = hp.read_text(encoding="utf-8").strip() if hp.is_file() else "?"
                break
        lock = gd / "index.lock"
        age = time.time() - lock.stat().st_mtime if lock.is_file() else None
        return {"rebase": head, "index_lock_age_s": age}

    def _backup_dir(self) -> Path:
        return self.git_dir() / "tsl-repair"

    def _set_aside(self) -> dict[str, Any]:
        """Copy every file changed since the last commit into .git/tsl-repair (never committed)
        before a rebase --abort, which resets the working tree. Skipped: the run's .local.lock
        (held by a live process), and a file git left with conflict markers (its content is
        git's, not anyone's edit). Returns the manifest."""
        out = self.run("status", "--porcelain", "-z", "--untracked-files=all", check=False).stdout
        files: list[str] = []
        deleted: list[str] = []
        untracked: list[str] = []
        dropped: list[str] = []
        entries = out.split("\0")
        i = 0
        while i < len(entries):
            e = entries[i]
            i += 1
            if len(e) < 4:
                continue
            xy, rel = e[:2], e[3:]
            if xy[0] in "RC":  # a rename: the next entry is its old name
                i += 1
            if rel.endswith(".local.lock"):
                continue
            f = self.cwd / rel
            if not f.exists():
                deleted.append(rel)
                continue
            if "U" in xy or xy in ("AA", "DD"):
                data = f.read_bytes()
                if b"<<<<<<< " in data and b">>>>>>> " in data:
                    dropped.append(rel)
                    continue
            files.append(rel)
            if xy == "??":
                untracked.append(rel)
        bk = self._backup_dir()
        for rel in files:
            dst = bk / "files" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.cwd / rel, dst)
        # What the abort can put in a file: the branch's own version, or git's autostash. A
        # repair that finishes an interrupted one restores only files still like that.
        state = {}
        for name in ("rebase-merge", "rebase-apply"):
            d = self.git_dir() / name
            for key in ("orig-head", "autostash"):
                if (d / key).is_file():
                    state[key] = (d / key).read_text(encoding="utf-8").strip()
        manifest = {
            "files": files,
            "deleted": deleted,
            "untracked": untracked,
            "dropped": dropped,
            "orig_head": state.get("orig-head"),
            "autostash": state.get("autostash"),
        }
        bk.mkdir(parents=True, exist_ok=True)
        (bk / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    def _untouched(self, manifest: dict[str, Any], rel: str) -> bool:
        """The file is still what the abort left (the branch's version or the autostash's):
        nothing has written it since, so the set-aside copy is the newer one."""
        f = self.cwd / rel
        now = f.read_bytes() if f.is_file() else None
        for ref in (manifest.get("orig_head"), manifest.get("autostash")):
            if ref and self.raw("show", f"{ref}:{rel}") == now:
                return True
        return now is None and bool(manifest.get("orig_head"))  # not in the branch either

    def _put_back(self, only_untouched: bool = False) -> dict[str, Any] | None:
        """Copy the set-aside files back over what the abort restored (the newest version
        wins, also over an older autostashed copy), then remove the backup. None when there
        is no backup. only_untouched: finishing an interrupted repair, where tsl may have
        written a file since the abort; that newer file is kept (listed in "kept")."""
        bk = self._backup_dir()
        mp = bk / "manifest.json"
        if not mp.is_file():
            return None
        manifest: dict[str, Any] = json.loads(mp.read_text(encoding="utf-8"))
        kept: list[str] = []
        for rel in manifest["files"]:
            if only_untouched and not self._untouched(manifest, rel):
                kept.append(rel)
                continue
            dst = self.cwd / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bk / "files" / rel, dst)
        for rel in manifest["deleted"]:
            if only_untouched and not self._untouched(manifest, rel):
                kept.append(rel)
                continue
            with contextlib.suppress(OSError):
                (self.cwd / rel).unlink()
        shutil.rmtree(bk, ignore_errors=True)
        manifest["kept"] = kept
        return manifest

    def repair(self, branch: str) -> list[dict[str, str]]:
        """Undo what a killed sync left: a stale index lock, and tsl's own half-finished rebase
        of `branch` (git rebase --abort: the branch goes back to before the sync, local commits
        kept). Files changed since are copied aside first and put back after, so the newest
        version of each wins; the copy is in .git/tsl-repair until they are back, so a repair
        that is itself killed is finished by the next one. Returns what it repaired. A rebase
        of another branch is someone's own work: GitError, never touched."""
        done: list[dict[str, str]] = []
        left = self.leftovers()
        age = left["index_lock_age_s"]
        if isinstance(age, float) and age > STALE_GIT_LOCK_S:
            with contextlib.suppress(OSError):
                (self.git_dir() / "index.lock").unlink()
                done.append(
                    {
                        "what": "git-lock",
                        "detail": f"removed a git lock left {int(age)} s ago by a git "
                        "command that did not finish",
                    }
                )
        head = left["rebase"]
        if head and (cleared := self._clear_unstarted_rebase(branch)) is not None:
            # A sync that stopped before it started (an older tsl left it, #109): nothing to undo.
            done.append(
                {
                    "what": "rebase",
                    "detail": "cleared a companion sync that stopped before it started; commits "
                    "and files are as they were",
                }
            )
            if cleared["stash_kept"]:
                done.append(
                    {
                        "what": "stash",
                        "detail": "git kept a copy of the changes it had set aside in git stash; "
                        "the files on disk are the newer ones (tsl doctor --run shows it)",
                    }
                )
            return done
        if not head:
            # An earlier repair died after its abort: finish it, but never over a file
            # written since (Yash, #78).
            if (back := self._put_back(only_untouched=True)) is not None:
                detail = "put back files an interrupted repair kept"
                if back["kept"]:
                    detail += "; kept the newer " + ", ".join(back["kept"][:3])
                done.append({"what": "files", "detail": detail})
            return done
        if head != f"refs/heads/{branch}":
            raise GitError(
                "rebase",
                f"a rebase of {head} is in progress in the companion repo",
                "Finish it with git rebase --continue or stop it with git rebase --abort, "
                "then repeat",
            )
        manifest = self._set_aside()
        for rel in manifest["untracked"]:  # else the abort may refuse to overwrite them
            with contextlib.suppress(OSError):
                (self.cwd / rel).unlink()
        stashes = self._stash_count()
        p = self.run("rebase", "--abort", check=False)
        if p.returncode != 0:
            self._put_back()
            lines = (p.stderr or p.stdout).strip().splitlines()
            raise GitError(
                "rebase",
                "could not stop a half-finished sync: " + (lines[-1] if lines else "?"),
                f"git -C {self.cwd} status shows why; fix that, then repeat",
            )
        self._put_back()
        done.append(
            {
                "what": "rebase",
                "detail": "stopped a companion sync (git rebase) that did not finish; local "
                "commits are kept, and so are the files changed since",
            }
        )
        if manifest["dropped"]:
            done.append(
                {
                    "what": "conflict",
                    "detail": "the sync had stopped on a conflict in "
                    + ", ".join(manifest["dropped"][:3])
                    + "; that file is back to your last commit",
                }
            )
        if self._stash_count() > stashes:
            done.append(
                {
                    "what": "stash",
                    "detail": "changes that were waiting in git's autostash did not fit back; "
                    "they are in git stash (tsl doctor --run shows it)",
                }
            )
        return done

    def push(self, branch: str, remote_branch: str | None = None) -> bool:
        p = self.run(
            "push", "-q", "origin", f"{branch}:{remote_branch or branch}", check=False, timeout=60
        )
        return p.returncode == 0

    def drop_last_commit(self) -> None:
        self.run("reset", "-q", "--soft", "HEAD~1")
        self.run("reset", "-q")

    def sync_push(self, branch: str, retries: int = 3) -> bool:
        """Fetch, rebase, push; up to `retries` tries (SDD-12 §3.4). False when it still fails.
        A sync that a killed command left half-finished is repaired first (D2)."""
        self.last_error = None
        try:
            self.repair(branch)
        except GitError as exc:
            self.last_error = exc
            return False
        for _ in range(retries):
            try:
                self.fetch()
                if self.resolve(f"origin/{branch}") is not None:
                    self.rebase(f"origin/{branch}")
            except GitError as exc:
                self.last_error = exc  # why it was not pushed, for the warning (D2)
                return False
            if self.push(branch):
                return True
        self.last_error = GitError("push", "GitHub refused the push")
        return False


def worktree_tree(clone: Path) -> str:
    """Tree object of the working tree (tracked + untracked), built in a temp index."""
    import tempfile

    g = Git(clone)
    with tempfile.TemporaryDirectory() as d:
        env_index = str(Path(d) / "index")
        env = g._env()
        env["GIT_INDEX_FILE"] = env_index
        for args in (["read-tree", "HEAD"], ["add", "-A"], ["write-tree"]):
            p = proc.run(["git", *args], cwd=clone, env=env, timeout=60)
            if p.returncode != 0:
                raise GitError(args[0], p.stderr.strip()[:120])
        return p.stdout.strip()
