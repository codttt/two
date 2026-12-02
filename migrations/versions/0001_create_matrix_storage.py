"""Создание хранилища матриц.

Revision ID: 0001
Revises:
Create Date: 2026-12-02
"""

from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """Создать таблицы и индексы первой версии."""
    op.create_table(
        "matrices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "user_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.String(length=64), nullable=False),
        sa.Column("default_method", sa.String(length=20), nullable=False),
        sa.Column("precision", sa.Integer(), nullable=False),
        sa.Column("theme", sa.String(length=20), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_id"),
    )
    op.create_table(
        "matrix_elements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("matrix_id", sa.Integer(), nullable=False),
        sa.Column("row_index", sa.Integer(), nullable=False),
        sa.Column("column_index", sa.Integer(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["matrix_id"], ["matrices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "matrix_id",
            "row_index",
            "column_index",
            name="uq_matrix_element_position",
        ),
    )
    op.create_index(
        op.f("ix_matrix_elements_matrix_id"),
        "matrix_elements",
        ["matrix_id"],
        unique=False,
    )
    op.create_table(
        "calculations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("input_matrix_id", sa.Integer(), nullable=False),
        sa.Column("result_matrix_id", sa.Integer(), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["input_matrix_id"], ["matrices.id"]),
        sa.ForeignKeyConstraint(["result_matrix_id"], ["matrices.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_calculations_input_matrix_id"),
        "calculations",
        ["input_matrix_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_calculations_result_matrix_id"),
        "calculations",
        ["result_matrix_id"],
        unique=False,
    )


def downgrade():
    """Удалить таблицы первой версии."""
    op.drop_index(op.f("ix_calculations_result_matrix_id"), table_name="calculations")
    op.drop_index(op.f("ix_calculations_input_matrix_id"), table_name="calculations")
    op.drop_table("calculations")
    op.drop_index(op.f("ix_matrix_elements_matrix_id"), table_name="matrix_elements")
    op.drop_table("matrix_elements")
    op.drop_table("user_preferences")
    op.drop_table("matrices")
