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


def test_logging_progress_supports_both_progress_apis(monkeypatch):
    messages = []
    rich_cli.set_log_level("ERROR")
    rich_cli.set_progress_logging(True)
    monkeypatch.setattr(rich_cli.terminal, "print", lambda message, **kwargs: messages.append(message))
    try:
        task_id = rich_cli.add_progress_task("Parsing chr1", 10)
        rich_cli.update_progress(task_id, 4)
        display = rich_cli.init_progress("Samples", 2)
        samples_id = next(task.id for task in display.tasks if task.description == "Samples")
        display.advance(samples_id, 2)
        rich_cli.stop_progress()
        assert messages == ["Parsing chr1: 0/10", "Parsing chr1: 4/10", "Samples: 0/2", "Samples: 2/2"]
    finally:
        rich_cli.set_progress_logging(False)
