"""Статистический анализ матриц и истории вычислений."""

import numpy as np
import pandas as pd


def matrix_statistics(values):
    """Рассчитать основные показатели для квадратной матрицы."""
    data = np.asarray(values, dtype=float)
    return {
        "minimum": float(data.min()),
        "maximum": float(data.max()),
        "sum": float(data.sum()),
        "mean": float(data.mean()),
        "median": float(np.median(data)),
        "standard_deviation": float(data.std()),
        "main_diagonal_sum": float(np.trace(data)),
        "secondary_diagonal_sum": float(np.trace(np.fliplr(data))),
    }


def history_statistics(calculations):
    """Сформировать сводку по сохранённой истории операций."""
    rows = [
        {
            "method": item.method,
            "size": item.input_matrix.size,
            "created_at": item.created_at,
        }
        for item in calculations
    ]
    if not rows:
        return {
            "calculation_count": 0,
            "average_matrix_size": 0.0,
            "most_used_method": None,
            "methods": {},
        }

    frame = pd.DataFrame(rows)
    method_counts = frame["method"].value_counts()
    return {
        "calculation_count": int(len(frame)),
        "average_matrix_size": float(frame["size"].mean()),
        "most_used_method": str(method_counts.index[0]),
        "methods": {str(key): int(value) for key, value in method_counts.items()},
    }
