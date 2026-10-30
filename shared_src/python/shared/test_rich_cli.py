import pytest

from shared import rich_cli


def test_log_messages_respect_configured_level(monkeypatch):
    messages = []
    monkeypatch.setattr(rich_cli.terminal, "print", messages.append)
    rich_cli.set_log_level("INFO")

    rich_cli.debug("hidden")
    rich_cli.info("shown")
    rich_cli.warn("also shown")

    assert messages == ["shown", "also shown"]


def test_set_log_level_rejects_unknown_level():
    with pytest.raises(ValueError, match="Unsupported log level"):
        rich_cli.set_log_level("TRACE")


def test_rich_table_rejects_non_positive_width():
    with pytest.raises(ValueError, match="width must be positive"):
        rich_cli.rich_table({"item": 1}, width=0)
