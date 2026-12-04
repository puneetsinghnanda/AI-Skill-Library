"""Git.show_many: the batched read gives the same bytes as one `git show` per file."""

from __future__ import annotations

from pathlib import Path

from helpers import git
from tsl.context.repoview import RepoView
from tsl.gitops.git import Git


def _repo(tmp_path: Path) -> Git:
    git(tmp_path, "init", "-q")
    (tmp_path / "dir").mkdir()
    (tmp_path / "a.js").write_bytes(b"one\r\ntwo\n")
    (tmp_path / "dir" / "with space.js").write_bytes(b"no newline at end")
    (tmp_path / "empty.js").write_bytes(b"")
    (tmp_path / "bin.dat").write_bytes(bytes(range(256)))
    (tmp_path / ".env").write_bytes(b"SECRET=1\n")
    git(tmp_path, "add", "-A", "-f")
    git(tmp_path, "commit", "-q", "-m", "files")
    return Git(tmp_path)


def test_show_many_matches_show(tmp_path: Path) -> None:
    g = _repo(tmp_path)
    sha = g.head()
    files = ["a.js", "missing file.js", "dir/with space.js", "dir", "empty.js", "bin.dat"]
    got = g.show_many(sha, files)
    assert sorted(got) == ["a.js", "bin.dat", "dir/with space.js", "empty.js"]
    for path, data in got.items():
        assert data == g.show(sha, path)
    assert g.show_many("0" * 40, ["a.js"]) == {}


def test_prefetch_reads_like_read_text_and_skips_excluded(tmp_path: Path) -> None:
    g = _repo(tmp_path)
    sha = g.head()
    files = ["a.js", "dir/with space.js", "empty.js", "bin.dat", ".env", "gone.js"]
    plain = RepoView("r", sha, ".", tmp_path)
    batched = RepoView("r", sha, ".", tmp_path)
    batched.prefetch(files)
    assert ".env" not in batched._blobs
    for f in files:
        assert batched.read_text(f) == plain.read_text(f)
