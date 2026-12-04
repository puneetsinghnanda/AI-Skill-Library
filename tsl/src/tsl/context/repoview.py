"""Read-only view of one product repo at one commit (SDD-06 §5.1). Never the working tree."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from tsl.core.globs import any_match, match
from tsl.gitops.git import Git

EXCLUDE = [
    "**/.env",
    "**/.env.*",
    "**/*.pem",
    "**/*.key",
    "**/*.p12",
    "**/*.pfx",
    "**/id_rsa*",
    "**/id_ed25519*",
    "**/secrets/**",
    "**/*.kdbx",
    "**/*dump*.sql",
    "**/*.sqlite*",
    "**/*.db",
    "**/fixtures/**/*.csv",
    "**/seed*/**",
    "**/*.har",
    "**/*.log",
    "**/node_modules/**",
    # Answer keys of the sample system and eval fixtures: never read, never in a pack
    # (TST-01 §4.3, examples/sample-system/README.md). A system cannot remove these.
    "**/.answers/**",
    "**/.answers",
    "**/sample-system-key/**",
]
MAX_READ = 1_048_576


def excluded(path: str, extra: list[str]) -> bool:
    return any_match(path, [*EXCLUDE, *extra])


@dataclass
class RepoView:
    repo: str
    commit: str
    scope: str
    clone: Path
    extra_exclude: list[str] = field(default_factory=list)
    excluded_count: int = 0
    _files: list[str] | None = None
    _blobs: dict[str, bytes] = field(default_factory=dict)

    def list_files(self, pattern: str = "**") -> list[str]:
        if self._files is None:
            allf = Git(self.clone).ls_tree(self.commit, self.scope)
            keep = [f for f in allf if not excluded(f, self.extra_exclude)]
            self.excluded_count = len(allf) - len(keep)
            self._files = keep
        if pattern == "**":
            return list(self._files)
        return [f for f in self._files if match(f, pattern)]

    def prefetch(self, paths: list[str]) -> None:
        """Read the files an extractor is about to read with one git process (a process per
        file is slow, most of all on Windows). Excluded paths are never asked for."""
        new = [p for p in paths if p not in self._blobs and not excluded(p, self.extra_exclude)]
        self._blobs.update(Git(self.clone).show_many(self.commit, new))

    def read_text(self, path: str, max_bytes: int = MAX_READ) -> str | None:
        if excluded(path, self.extra_exclude):
            return None
        data = self._blobs.get(path)
        if data is None:
            data = Git(self.clone).show(self.commit, path)
        if data is None or len(data) > max_bytes or b"\0" in data[:8000]:
            return None
        return data.decode("utf-8", errors="replace")
