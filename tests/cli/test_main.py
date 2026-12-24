import contextlib
import io

import pytest

from cli import __main__ as cli_main
from shared import rich_cli


@pytest.mark.parametrize(
    ("level", "expected"),
    [("DEBUG", 0), ("INFO", 1), ("WARN", 2), ("ERROR", 3)],
)
def test_set_log_level(level, expected):
    rich_cli.set_log_level(level)

    assert rich_cli.log_level == expected


def test_version():
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout), pytest.raises(SystemExit) as exit_info:
        cli_main.main(["--version"])

    assert exit_info.value.code == 0
    assert stdout.getvalue() == "cumulus-genomics-etl 1!0.0.0\n"


def test_dispatch_sets_log_level_and_forwards_command_args(monkeypatch):
    calls = []

    monkeypatch.setattr("cli.variant_cli.main", lambda argv: calls.append(argv))

    cli_main.main(["variants", "--log-level", "DEBUG", "--vcf-path", "input.vcf"])

    assert rich_cli.log_level == 0
    assert calls == [["--log-level", "DEBUG", "--vcf-path", "input.vcf"]]


@pytest.mark.parametrize("command", ["headers", "variants", "combined"])
def test_log_progress_flag_is_forwarded(monkeypatch, command):
    calls = []
    target = {"headers": "header_cli", "variants": "variant_cli", "combined": "combined_cli"}[command]
    monkeypatch.setattr(f"cli.{target}.main", lambda argv: calls.append(argv))
    cli_main.main([command, "--no-progress-bars"])
    assert "--no-progress-bars" in calls[0]


@pytest.mark.parametrize(
    "command, target",
    [("headers", "cli.header_cli.main"), ("combined", "cli.combined_cli.main")],
)
def test_dispatch_defaults_to_warn(monkeypatch, command, target):
    monkeypatch.setattr(target, lambda argv: None)

    cli_main.main([command])

    assert rich_cli.log_level == 1
