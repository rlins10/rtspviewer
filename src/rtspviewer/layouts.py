"""Grades disponíveis (linhas, colunas) para cada quantidade de câmeras."""

from __future__ import annotations

# quantidade de câmeras -> (linhas, colunas)
LAYOUT_GRIDS: dict[int, tuple[int, int]] = {
    1: (1, 1),
    2: (1, 2),
    4: (2, 2),
    8: (2, 4),
    9: (3, 3),
    10: (2, 5),
    12: (3, 4),
}


def grid_for(count: int) -> tuple[int, int]:
    """Devolve (linhas, colunas) para a quantidade pedida."""
    try:
        return LAYOUT_GRIDS[count]
    except KeyError:
        raise ValueError(f"Layout não suportado: {count}") from None


def position_for(index: int, count: int) -> tuple[int, int]:
    """Posição (linha, coluna) do slot ``index`` no layout de ``count``."""
    _rows, cols = grid_for(count)
    return divmod(index, cols)
