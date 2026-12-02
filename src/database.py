"""Модели и операции хранилища матриц."""

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

from src.matrix_operations import (
    swap_diagonals_by_columns,
    swap_diagonals_by_rows,
    validate_square_matrix,
)


db = SQLAlchemy()


class Matrix(db.Model):
    """Квадратная матрица, сохранённая в базе данных."""

    __tablename__ = "matrices"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    elements = db.relationship(
        "MatrixElement",
        back_populates="matrix",
        cascade="all, delete-orphan",
        order_by="(MatrixElement.row_index, MatrixElement.column_index)",
    )

    def to_values(self):
        """Вернуть элементы матрицы как двумерный список."""
        values = [[0.0 for _ in range(self.size)] for _ in range(self.size)]
        for element in self.elements:
            values[element.row_index][element.column_index] = element.value
        return values

    def to_dict(self, include_values=True):
        """Подготовить матрицу для JSON-ответа."""
        result = {
            "id": self.id,
            "name": self.name,
            "size": self.size,
            "created_at": self.created_at.isoformat(),
        }
        if include_values:
            result["values"] = self.to_values()
        return result


class MatrixElement(db.Model):
    """Один элемент матрицы с координатами строки и столбца."""

    __tablename__ = "matrix_elements"
    __table_args__ = (
        db.UniqueConstraint(
            "matrix_id",
            "row_index",
            "column_index",
            name="uq_matrix_element_position",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    matrix_id = db.Column(
        db.Integer,
        db.ForeignKey("matrices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_index = db.Column(db.Integer, nullable=False)
    column_index = db.Column(db.Integer, nullable=False)
    value = db.Column(db.Float, nullable=False)
    matrix = db.relationship("Matrix", back_populates="elements")


class Calculation(db.Model):
    """Выполненная операция обмена диагональных элементов."""

    __tablename__ = "calculations"

    id = db.Column(db.Integer, primary_key=True)
    input_matrix_id = db.Column(
        db.Integer,
        db.ForeignKey("matrices.id"),
        nullable=False,
        index=True,
    )
    result_matrix_id = db.Column(
        db.Integer,
        db.ForeignKey("matrices.id"),
        nullable=False,
        index=True,
    )
    method = db.Column(db.String(20), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    input_matrix = db.relationship("Matrix", foreign_keys=[input_matrix_id])
    result_matrix = db.relationship("Matrix", foreign_keys=[result_matrix_id])

    def to_dict(self, include_matrices=True):
        """Подготовить вычисление для JSON-ответа."""
        result = {
            "id": self.id,
            "method": self.method,
            "input_matrix_id": self.input_matrix_id,
            "result_matrix_id": self.result_matrix_id,
            "created_at": self.created_at.isoformat(),
        }
        if include_matrices:
            result["input_matrix"] = self.input_matrix.to_dict()
            result["result_matrix"] = self.result_matrix.to_dict()
        return result


class UserPreference(db.Model):
    """Сохранённые настройки интерфейса для одного пользователя."""

    __tablename__ = "user_preferences"

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.String(64), nullable=False, unique=True)
    default_method = db.Column(db.String(20), nullable=False, default="rows")
    precision = db.Column(db.Integer, nullable=False, default=2)
    theme = db.Column(db.String(20), nullable=False, default="light")
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self):
        """Подготовить настройки для JSON-ответа."""
        return {
            "client_id": self.client_id,
            "default_method": self.default_method,
            "precision": self.precision,
            "theme": self.theme,
            "updated_at": self.updated_at.isoformat(),
        }


def fill_matrix(model, values):
    """Записать двумерный список в нормализованную таблицу элементов."""
    validate_square_matrix(values)
    model.size = len(values)
    model.elements.clear()
    if model.id is not None:
        db.session.flush()
    for row_index, row in enumerate(values):
        for column_index, value in enumerate(row):
            model.elements.append(
                MatrixElement(
                    row_index=row_index,
                    column_index=column_index,
                    value=float(value),
                )
            )


def make_matrix(name, values):
    """Создать объект матрицы без сохранения транзакции."""
    validate_square_matrix(values)
    clean_name = str(name).strip()
    if not clean_name:
        raise ValueError("название матрицы не должно быть пустым")
    matrix = Matrix(name=clean_name, size=len(values))
    fill_matrix(matrix, values)
    return matrix


def perform_calculation(name, values, method):
    """Выполнить операцию и сохранить исходную и результирующую матрицы."""
    operations = {
        "rows": swap_diagonals_by_rows,
        "columns": swap_diagonals_by_columns,
    }
    if method not in operations:
        raise ValueError("метод должен быть rows или columns")

    source = make_matrix(name, values)
    result_values = operations[method](values)
    result = make_matrix(f"{name} - результат", result_values)
    calculation = Calculation(
        method=method,
        input_matrix=source,
        result_matrix=result,
    )
    db.session.add(calculation)
    db.session.commit()
    return calculation
