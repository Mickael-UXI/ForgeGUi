"""Small Rich building blocks shared by the commands.

Strings are always shown literally: object names, paths and error messages can come from
untrusted files, so they are never parsed as Rich markup. Styled text is passed as ``Text``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from rich import box
from rich.cells import cell_len
from rich.table import Table
from rich.text import Text

from forge_studio.cli.ui.icons import status_icon

if TYPE_CHECKING:
    from forge_studio.cli.runtime import CliState

_STATUS_STYLE = {"ok": "forge.ok", "warn": "forge.warn", "fail": "forge.error"}
Cell = str | Text


def literal(value: Cell, style: str = "") -> Text:
    return value if isinstance(value, Text) else Text(value, style=style)


MIN_REST_WIDTH = 24  # cells the other columns need to stay readable


def make_table(
    state: CliState, columns: Sequence[str], rows: Sequence[Sequence[Cell]], *, title: str = ""
) -> Table:
    """A table whose borders degrade to ASCII, or vanish in ``--plain``, with the terminal."""
    border = box.ROUNDED if state.caps.unicode else box.ASCII
    table = Table(
        title=Text(title, style="forge.heading") if title else None,
        title_justify="left",
        box=None if state.plain else border,
        border_style="forge.border",
        header_style="forge.heading",
    )
    # The first column holds the name people copy: keep it on one line whenever it can fit.
    longest = max((cell_len(str(row[0])) for row in rows), default=0)
    keep_names_whole = longest + MIN_REST_WIDTH <= state.console.width
    for index, column in enumerate(columns):
        table.add_column(column, overflow="fold", no_wrap=index == 0 and keep_names_whole)
    for row in rows:
        table.add_row(*(literal(cell) for cell in row))
    return table


def key_values(pairs: Sequence[tuple[str, Cell]]) -> Table:
    table = Table.grid(padding=(0, 2))
    table.add_column(style="forge.key", no_wrap=True)
    table.add_column(overflow="fold")
    for key, value in pairs:
        table.add_row(literal(key), literal(value))
    return table


def status_cell(state: CliState, status: str) -> Text:
    """Symbol plus word: the word is always there, so colour never carries meaning alone."""
    symbol = status_icon(status, unicode=state.caps.unicode)
    label = f"{symbol} {status}" if state.caps.unicode else symbol
    return Text(label, style=_STATUS_STYLE.get(status, "forge.muted"))
