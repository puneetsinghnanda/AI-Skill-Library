"""A companion sync after a step retry (issue #109, run HMS-48): attempt 1's files moved with git mv
into history/, attempt 2's new files untracked at the old paths. git rebase --autostash then
stopped before it started, and tsl called it a conflict ("both changed ?") and could not repair
it."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers import World, git
from test_run_recovery import _two_clones
from tsl.gitops.git import Git, GitError

RUN = "artifacts/T-1/run_x"


def _retried(work: Path, other: Path) -> dict[str, str]:
    """`work` as the HMS-48 resume found it: attempt 1 committed; a commit on GitHub and one of
    ours not pushed yet; attempt 1 archived with git mv; attempt 2 written at the old paths."""
    (work / RUN).mkdir(parents=True)
    (work / RUN / "plan.md").write_text("plan, attempt 1\n", encoding="utf-8")
    (work / RUN / "plan.checks.json").write_text('{"attempt": 1}\n', encoding="utf-8")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "plan a1")
    git(work, "push", "-q", "origin", "main")
    git(other, "pull", "-q", "origin", "main")
    (other / "theirs.txt").write_text("from GitHub\n", encoding="utf-8")
    git(other, "add", ".")
    git(other, "commit", "-q", "-m", "theirs")
    git(other, "push", "-q", "origin", "main")
    (work / "mine.txt").write_text("not pushed yet\n", encoding="utf-8")
    git(work, "add", "mine.txt")
    git(work, "commit", "-q", "-m", "mine")
    g = Git(work)
    for name in ("plan.md", "plan.checks.json"):  # as archive_attempt does
        g.mv(f"{RUN}/{name}", f"{RUN}/history/plan/a1/{name}")
    new = {"plan.md": "plan, attempt 2\n", "plan.checks.json": '{"attempt": 2}\n'}
    for name, text in new.items():
        (work / RUN / name).write_text(text, encoding="utf-8")
    git(work, "fetch", "-q", "origin")
    return new


def _files_kept(work: Path, new: dict[str, str]) -> None:
    for name, text in new.items():
        assert (work / RUN / name).read_text(encoding="utf-8") == text
    assert (work / RUN / "history/plan/a1/plan.md").read_text(encoding="utf-8") == (
        "plan, attempt 1\n"
    )


def test_the_untracked_files_are_the_ones_the_reset_would_refuse(tmp_path: Path) -> None:
    work, other = _two_clones(tmp_path)
    _retried(work, other)
    (work / "new-elsewhere.txt").write_text("x\n", encoding="utf-8")  # untracked, not shadowed
    assert sorted(Git(work).shadowed_untracked()) == [f"{RUN}/plan.checks.json", f"{RUN}/plan.md"]


def test_a_sync_after_a_retry_succeeds_and_keeps_every_file(tmp_path: Path) -> None:
    work, other = _two_clones(tmp_path)
    new = _retried(work, other)
    Git(work).rebase("origin/main")
    log = git(work, "log", "--format=%s")
    assert log.splitlines()[:3] == ["mine", "theirs", "plan a1"]  # ours replayed on GitHub's
    _files_kept(work, new)
    assert Git(work).leftovers()["rebase"] is None
    assert not git(work, "stash", "list")


def test_sync_push_after_a_retry_pushes(tmp_path: Path) -> None:
    work, other = _two_clones(tmp_path)
    new = _retried(work, other)
    g = Git(work)
    assert g.sync_push("main") is True, g.last_error
    assert git(work, "rev-parse", "HEAD") == git(work, "rev-parse", "origin/main")
    _files_kept(work, new)


def test_a_sync_that_could_not_start_is_not_called_a_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Without the staging, git stops the rebase before it starts: report git's reason, leave
    # no rebase behind, change nothing.
    work, other = _two_clones(tmp_path)
    new = _retried(work, other)
    tip = git(work, "rev-parse", "HEAD")
    monkeypatch.setattr(Git, "shadowed_untracked", lambda self: [])
    with pytest.raises(GitError) as e:
        Git(work).rebase("origin/main")
    assert "both changed" not in e.value.detail
    assert "could not start" in e.value.detail and f"{RUN}/plan" in e.value.detail
    assert "nothing was changed" in e.value.detail
    assert Git(work).leftovers()["rebase"] is None
    assert git(work, "rev-parse", "HEAD") == tip
    assert not git(work, "stash", "list")  # the autostash copy is dropped: the files are on disk
    _files_kept(work, new)


def test_repair_clears_a_sync_an_older_tsl_left_unstarted(tmp_path: Path) -> None:
    # The HMS-48 state: .git/rebase-merge with only the autostash; rebase --abort fails on it.
    work, other = _two_clones(tmp_path)
    new = _retried(work, other)
    Git(work).run("rebase", "-q", "--autostash", "origin/main", check=False)
    g = Git(work)
    assert g.leftovers()["rebase"] == "?" and g._unstarted_rebase() is not None
    assert g.run("rebase", "--abort", check=False).returncode != 0
    done = g.repair("main")
    # The files on disk still match git's autostash, so its copy is not kept in git stash.
    assert [d["what"] for d in done] == ["rebase"], done
    assert g.leftovers()["rebase"] is None and not git(work, "stash", "list")
    _files_kept(work, new)
    assert g.sync_push("main") is True, g.last_error  # and the next sync goes through
    _files_kept(work, new)


def test_the_autostash_copy_is_kept_when_files_changed_since(tmp_path: Path) -> None:
    # A file written after the sync stopped (or a reset that wrote some files before it failed)
    # no longer matches the autostash: its copy stays in git stash, never dropped.
    work, other = _two_clones(tmp_path)
    _retried(work, other)
    Git(work).run("rebase", "-q", "--autostash", "origin/main", check=False)
    (work / "runs" / "state.json").write_text('{"rev": "since"}\n', encoding="utf-8")
    done = Git(work).repair("main")
    assert [d["what"] for d in done] == ["rebase", "stash"], done
    assert len(git(work, "stash", "list").splitlines()) == 1
    assert (work / "runs" / "state.json").read_text(encoding="utf-8") == '{"rev": "since"}\n'


def test_a_sync_clears_an_unstarted_rebase_an_older_tsl_left(tmp_path: Path) -> None:
    # The approval commands rebase without repair() first: rebase() clears it itself.
    work, other = _two_clones(tmp_path)
    new = _retried(work, other)
    Git(work).run("rebase", "-q", "--autostash", "origin/main", check=False)
    assert Git(work).leftovers()["rebase"] == "?"
    Git(work).rebase("origin/main")
    assert Git(work).leftovers()["rebase"] is None
    assert git(work, "log", "--format=%s").splitlines()[:2] == ["mine", "theirs"]
    _files_kept(work, new)


def test_a_started_rebase_is_never_taken_for_an_unstarted_one(tmp_path: Path) -> None:
    from test_run_recovery import _half_sync

    work, other = _two_clones(tmp_path)
    _half_sync(work, other)
    assert Git(work)._unstarted_rebase() is None


def test_an_unstarted_rebase_is_found_in_either_folder_and_a_git_am_is_not(
    tmp_path: Path,
) -> None:
    work, _other = _two_clones(tmp_path)
    g = Git(work)
    d = g.git_dir() / "rebase-apply"
    d.mkdir()
    (d / "autostash").write_text("0" * 40 + "\n", encoding="utf-8")
    assert g._unstarted_rebase() == (d, "0" * 40)
    (d / "applying").write_text("", encoding="utf-8")  # a git am in progress: someone's work
    assert g._unstarted_rebase() is None


def test_only_the_run_folders_are_staged(tmp_path: Path) -> None:
    # A file untracked on purpose (git rm --cached) outside tsl's run folders stays untracked:
    # git then cannot sync over it, and says which file, with nothing changed.
    work, other = _two_clones(tmp_path)
    new = _retried(work, other)
    tip = git(work, "rev-parse", "HEAD")
    (work / "notes.env").write_text("x\n", encoding="utf-8")
    git(work, "add", "notes.env")
    git(work, "commit", "-q", "-m", "notes")
    git(work, "rm", "-q", "--cached", "notes.env")
    assert "notes.env" not in Git(work).shadowed_untracked()
    with pytest.raises(GitError) as e:
        Git(work).rebase("origin/main")
    assert e.value.detail == (
        "the sync could not start, nothing was changed: git would have overwritten notes.env"
    )
    assert "notes.env" in git(work, "ls-files", "--others")
    assert Git(work).leftovers()["rebase"] is None and git(work, "rev-parse", "HEAD~1") == tip
    _files_kept(work, new)


def test_the_hint_quotes_paths_with_spaces() -> None:
    from tsl.gitops.git import rebase_refused_error

    err = rebase_refused_error(
        "error: untracked files would be overwritten by reset:\n\truns/r/a b.md\nAborting\n",
        "C:/Users/First Last/companion",
        started=False,
    )
    assert err.detail.startswith("the sync could not start, nothing was changed:")
    assert err.next == (
        'move "runs/r/a b.md" aside, or commit its removal, then repeat '
        '(git -C "C:/Users/First Last/companion" status shows it)'
    )
    assert "git add" not in err.next  # never brings back a file removed on purpose


def test_an_unstarted_rebase_leaves_head_on_its_branch(tmp_path: Path) -> None:
    # What tsl relies on to tell its own leftover from another branch's (Ekjot, PR #114).
    work, other = _two_clones(tmp_path)
    _retried(work, other)
    Git(work).run("rebase", "-q", "--autostash", "origin/main", check=False)
    assert Git(work)._unstarted_rebase() is not None
    assert git(work, "symbolic-ref", "-q", "HEAD") == "refs/heads/main"


def test_an_unstarted_rebase_of_another_branch_is_left_alone(tmp_path: Path) -> None:
    work, other = _two_clones(tmp_path)
    _retried(work, other)
    git(work, "switch", "-q", "-c", "mine")
    Git(work).run("rebase", "-q", "--autostash", "origin/main", check=False)
    g = Git(work)
    state_dir = g.git_dir() / "rebase-merge"
    assert g._unstarted_rebase() is not None and state_dir.is_dir()
    with pytest.raises(GitError) as e:
        g.repair("main")
    assert "refs/heads/mine" in e.value.detail and "not tsl's" in (e.value.next or "")
    with pytest.raises(GitError) as e:
        g.rebase("origin/main")
    assert "refs/heads/mine" in e.value.detail
    assert state_dir.is_dir() and (state_dir / "autostash").is_file()  # untouched
    assert not git(work, "stash", "list")


def test_resume_after_a_retry_syncs(world: World, tmp_path: Path) -> None:
    # Done when (#109): a retry followed by a resume syncs without error. A major finding gives
    # a review retry; tsl next opens attempt 2 (attempt 1's files moved into history/ with git
    # mv) and the skill writes the new artifact; another laptop pushed meanwhile.
    from e2e_steps import SESSION, do_req_step, start_run

    run_id = start_run(world)
    major = {
        "id": "F-1",
        "severity": "major",
        "category": "completeness",
        "text": "Retention rule is not listed as a requirement",
        "cites": [
            {
                "ref": "context/intent-baseline.md#data-retention",
                "quote": "Order events are kept 24 hours",
            }
        ],
    }
    assert do_req_step(world, run_id, findings=[major])["code"] == 2  # retry
    art = do_req_step(world, run_id, until="written")["artifact"]
    written = (world.companion / art).read_text(encoding="utf-8")
    # attempt 1 was moved on disk only: no staged delete under the new attempt's files
    assert not git(world.companion, "diff", "--cached", "--diff-filter=D", "--name-only")
    assert (world.companion / art.replace("/req.md", "/history/req/a1/req.md")).is_file()
    other = tmp_path / "other-companion"
    git(tmp_path, "clone", "-q", str(world.companion_remote), str(other))
    git(other, "config", "user.email", "t@example.com")
    git(other, "config", "user.name", "t")
    (other / "theirs.txt").write_text("from another laptop\n", encoding="utf-8")
    git(other, "add", ".")
    git(other, "commit", "-q", "-m", "theirs")
    git(other, "push", "-q", "origin", "main")
    code, env, _, err = world.cli(["state", "resume", run_id, "--json"], session=SESSION)
    assert code == 0 and env is not None, (env, err)
    assert (world.companion / "theirs.txt").is_file()  # synced
    assert (world.companion / art).read_text(encoding="utf-8") == written
    assert Git(world.companion).leftovers()["rebase"] is None
