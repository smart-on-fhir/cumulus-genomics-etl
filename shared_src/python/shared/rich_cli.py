import atexit
import re

from rich import console, panel, progress, table
from rich import text as rich_text

terminal = console.Console()
LOG_LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")
log_level = 2

_progress = progress.Progress(
    progress.TextColumn("{task.description}", markup=False),
    progress.BarColumn(),
    progress.MofNCompleteColumn(),
    console=terminal,
)

class _LoggingProgress(progress.Progress):
    """Track tasks without rendering a live display."""

    def __init__(self) -> None:
        super().__init__(console=terminal, disable=True)

    def _log_task(self, task_id: progress.TaskID) -> None:
        task = next(task for task in self.tasks if task.id == task_id)
        terminal.print(f"{task.description}: {task.completed:g}/{task.total:g}", markup=False)

    def add_task(self, description: str, *args, **kwargs) -> progress.TaskID:
        task_id = super().add_task(description, *args, **kwargs)
        self._log_task(task_id)
        return task_id

    def update(self, task_id: progress.TaskID, *args, **kwargs) -> None:
        super().update(task_id, *args, **kwargs)
        self._log_task(task_id)

    def advance(self, task_id: progress.TaskID, advance: float = 1) -> None:
        super().advance(task_id, advance)
        self._log_task(task_id)


def set_progress_logging(enabled: bool) -> None:
    """Select line-oriented progress logging or the default Rich display."""
    global _progress
    if enabled == isinstance(_progress, _LoggingProgress):
        return
    _progress.stop()
    _progress = (
        _LoggingProgress()
        if enabled
        else progress.Progress(
            progress.TextColumn("{task.description}", markup=False),
            progress.BarColumn(),
            progress.MofNCompleteColumn(),
            console=terminal,
        )
    )


atexit.register(lambda: _progress.stop())


def debug(message: str) -> None:
    _rich_print(message, 0)


def info(message: str) -> None:
    _rich_print(message, 1)


def warn(message: str) -> None:
    _rich_print(message, 2)


def error(message: str) -> None:
    _rich_print(message, 3)


def _rich_print(message: str, level: int) -> None:
    if level < log_level:
        return
    display = ""
    end = 0
    for match in re.finditer(r"\{([^{}]*)\}", message):
        display += f"[bold cyan]{message[end : match.start()]}[/bold cyan]"
        end = match.end()
    display += message[end:]
    terminal.print(display)


def set_log_level(level: str) -> None:
    global log_level

    try:
        log_level = LOG_LEVELS.index(level.upper())
    except ValueError:
        raise ValueError(
            f"Unsupported log level {level!r}; choose from {', '.join(LOG_LEVELS)}"
        ) from None


def _rich_table(x: int, y: int, content: list[list[str]], title="") -> None:
    if x < 0 or y < 0:
        raise ValueError("Table dimensions must be non-negative")
    if len(content) != y or any(len(row) != x for row in content):
        raise ValueError(f"Content must contain {y} rows of {x} cells each")

    display = table.Table(title=title, show_header=False)
    for _ in range(x):
        display.add_column()
    for row in content:
        display.add_row(*(rich_text.Text(cell) for cell in row))
    terminal.print(display)


def rich_table(content: dict[str, object], width: int, title="") -> None:
    """Print a dictionary as a table with specified width. Optionally add a title"""
    if width <= 0:
        raise ValueError("Table width must be positive")

    cells = [f"{key}: {value}" for key, value in sorted(content.items())]
    rows = [cells[start : start + width] for start in range(0, len(cells), width)]
    if rows:
        rows[-1].extend([""] * (width - len(rows[-1])))
    _rich_table(width, len(rows), rows, title=title)


def init_progress(description: str, total: int) -> progress.Progress:
    """Initialize a progress bar of length total and return the progress instance."""
    _progress.add_task(description, total=total)
    _progress.start()
    return _progress


def add_progress_task(description: str, total: int) -> progress.TaskID:
    """Create a progress bar of length total and return its task ID."""
    task_id = _progress.add_task(description, total=total)
    _progress.start()
    return task_id


def update_progress(task_id: progress.TaskID, completed: int) -> None:
    """Update the completed count of an existing progress bar."""
    _progress.update(task_id, completed=completed)


def stop_progress() -> None:
    """Stop rendering progress bars, leaving the final state on screen."""
    _progress.stop()


def print_panel(lines: str, title: str) -> None:
    """Print a panel with the given lines and title"""
    terminal.print(
        panel.Panel(
            lines,
            title=title,
            border_style="cyan",
            expand=False,
        )
    )
