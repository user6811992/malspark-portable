"""Fixtures of the API tests."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path

import pytest

# The worker's private copies are built on POSIX directory handles (``dir_fd``),
# ``flock`` and symlinks the tests create. Windows has none of those, so these
# modules cannot run there; the Linux and macOS suites still collect them all.
collect_ignore: list[str] = []
if os.name != "posix":  # pragma: no cover - exercised on the Windows runner
    collect_ignore += [
        "test_a_bound_server_is_handed_the_sample_under_its_mount.py",
        "test_a_changed_sample_copy_is_recorded_not_failed.py",
        "test_a_job_package_is_verifiable.py",
        "test_a_job_scoped_mirror_is_held_released_and_probed_as_shared.py",
        "test_a_sample_copy_keeps_only_a_plain_suffix.py",
        "test_a_shared_sample_copy_outlives_the_other_job.py",
        "test_an_artefact_is_placed_under_a_server_s_mount_as_the_sample_is.py",
        "test_each_server_is_handed_the_sample_under_its_own_mount.py",
        "test_sample_files.py",
        "test_two_jobs_on_one_sample_get_two_program_names.py",
        "test_worker_mirror.py",
    ]

TABLE = Path(__file__).resolve().parents[2] / "fixtures" / "a_shipped_server_tool_table.json"


@pytest.fixture
def a_built_in_server_ships_a_tool_table() -> Iterator[None]:
    """The built-in ``virustotal`` block ships a table of its tools, as a release once did.

    No built-in server block ships a tool table now (the platform's own
    sidecars declare theirs, and a reputation service's tools are read from
    its listing), but a stored map of changes over one, and the migration that
    wrote such maps, still read against what a block ships. The tests of that
    mechanism give one block the table it shipped before
    (``tests/fixtures/a_shipped_server_tool_table.json``).
    """
    from malspark.core import builtin_declarations, declared_reading
    from malspark.core import settings_overrides as so
    from malspark.core.tool_declarations import bump_declaration_version

    def _clear() -> None:
        so._shipped_dump.cache_clear()
        declared_reading._shipped_tools_by_source.cache_clear()
        bump_declaration_version()

    blocks = builtin_declarations._SERVER_BLOCKS
    held = blocks.get("virustotal")
    blocks["virustotal"] = {"tool_facts": json.loads(TABLE.read_text("utf-8"))}
    _clear()
    yield
    if held is None:
        blocks.pop("virustotal", None)
    else:
        blocks["virustotal"] = held
    _clear()
