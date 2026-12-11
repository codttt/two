"""Flask-приложение с веб-интерфейсом и REST API."""

from pathlib import Path
from uuid import uuid4

from flask import Flask, flash, make_response, render_template, request

from src.analysis import history_statistics, matrix_statistics
from src.api import api
from src.database import Calculation, UserPreference, db, perform_calculation
from src.matrix_operations import validate_square_matrix


def parse_matrix_text(text):
    """Преобразовать многострочный текст в квадратную матрицу."""
    rows = []
    for line in text.strip().splitlines():
        if line.strip():
            rows.append([float(value.replace(",", ".")) for value in line.split()])
    validate_square_matrix(rows)
    return rows


def get_preference(client_id):
    """Получить настройки или создать значения по умолчанию."""
    preference = db.session.execute(
        db.select(UserPreference).where(UserPreference.client_id == client_id)
    ).scalar_one_or_none()
    if preference is None:
        preference = UserPreference(client_id=client_id)
        db.session.add(preference)
        db.session.commit()
    return preference


def create_app(test_config=None):
    """Создать и настроить Flask-приложение."""
    project_root = Path(__file__).resolve().parent.parent
    app = Flask(
        __name__,
        template_folder=str(project_root / "templates"),
        static_folder=str(project_root / "static"),
    )
    app.config.from_mapping(
        SECRET_KEY="matrix-storage-local-key",
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{project_root / 'instance' / 'matrices.db'}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        AUTO_CREATE_DATABASE=True,
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    app.register_blueprint(api)

    with app.app_context():
        if app.config["AUTO_CREATE_DATABASE"]:
            db.create_all()

    @app.get("/health")
    def health():
        return {"status": "ok", "version": "1.3.0"}

    @app.route("/", methods=["GET", "POST"])
    def index():
        client_id = request.cookies.get("matrix_client_id") or uuid4().hex
        preference = get_preference(client_id)
        calculation = None
        statistics = None
        matrix_text = "1 2 3\n4 5 6\n7 8 9"

        calculation_id = request.args.get("calculation_id")
        if request.method == "GET" and calculation_id:
            try:
                calculation = db.session.get(Calculation, int(calculation_id))
            except ValueError:
                calculation = None
            if calculation is not None:
                matrix_text = "\n".join(
                    " ".join(f"{value:g}" for value in row)
                    for row in calculation.input_matrix.to_values()
                )
                statistics = matrix_statistics(calculation.input_matrix.to_values())

        if request.method == "POST":
            matrix_text = request.form.get("matrix", "")
            method = request.form.get("method", preference.default_method)
            try:
                precision = int(request.form.get("precision", preference.precision))
                if not 0 <= precision <= 8:
                    raise ValueError("точность должна быть от 0 до 8")
                values = parse_matrix_text(matrix_text)
                calculation = perform_calculation(
                    request.form.get("name", "Матрица"), values, method
                )
                preference.default_method = method
                preference.precision = precision
                db.session.commit()
                statistics = matrix_statistics(values)
                flash("Операция выполнена и сохранена в базе данных.", "success")
            except (TypeError, ValueError) as error:
                db.session.rollback()
                flash(f"Ошибка ввода: {error}", "error")

        history = db.session.execute(
            db.select(Calculation).order_by(Calculation.created_at.desc()).limit(10)
        ).scalars().all()
        summary = history_statistics(list(reversed(history)))
        response = make_response(
            render_template(
                "index.html",
                preference=preference,
                calculation=calculation,
                statistics=statistics,
                history=history,
                summary=summary,
                matrix_text=matrix_text,
            )
        )
        response.set_cookie("matrix_client_id", client_id, max_age=31536000, samesite="Lax")
        return response

    return app


def main():
    """Запустить локальный сервер разработки."""
    create_app().run(debug=False)


if __name__ == "__main__":
    main()
