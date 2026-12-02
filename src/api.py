"""REST API для работы с матрицами и историей вычислений."""

from flask import Blueprint, jsonify, render_template, request
from sqlalchemy import or_

from src.analysis import history_statistics, matrix_statistics
from src.database import (
    Calculation,
    Matrix,
    UserPreference,
    db,
    fill_matrix,
    make_matrix,
    perform_calculation,
)


api = Blueprint("api", __name__, url_prefix="/api")


def error_response(message, status=400):
    """Вернуть единообразное сообщение об ошибке."""
    return jsonify({"error": message}), status


def get_json_object():
    """Получить JSON-объект или сообщить об ошибке формата."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValueError("тело запроса должно быть JSON-объектом")
    return payload


def matrix_is_used(matrix_id):
    """Проверить, относится ли матрица к сохранённому вычислению."""
    statement = db.select(Calculation.id).where(
        or_(
            Calculation.input_matrix_id == matrix_id,
            Calculation.result_matrix_id == matrix_id,
        )
    )
    return db.session.execute(statement).first() is not None


@api.errorhandler(ValueError)
def handle_value_error(error):
    """Преобразовать ошибку входных данных в HTTP 400."""
    db.session.rollback()
    return error_response(str(error))


@api.get("/matrices")
def list_matrices():
    """Получить список матриц с поиском, фильтрацией и сортировкой."""
    statement = db.select(Matrix)
    name = request.args.get("name", "").strip()
    if name:
        statement = statement.where(Matrix.name.ilike(f"%{name}%"))

    size = request.args.get("size")
    if size:
        try:
            statement = statement.where(Matrix.size == int(size))
        except ValueError as error:
            raise ValueError("size должен быть целым числом") from error

    sort_fields = {
        "created_at": Matrix.created_at,
        "name": Matrix.name,
        "size": Matrix.size,
    }
    sort_field = sort_fields.get(request.args.get("sort", "created_at"))
    if sort_field is None:
        raise ValueError("допустимая сортировка: created_at, name или size")
    if request.args.get("order", "desc") == "asc":
        statement = statement.order_by(sort_field.asc())
    else:
        statement = statement.order_by(sort_field.desc())

    matrices = db.session.execute(statement).scalars().all()
    return jsonify({"items": [item.to_dict(False) for item in matrices]})


@api.post("/matrices")
def create_matrix():
    """Создать матрицу."""
    payload = get_json_object()
    matrix = make_matrix(payload.get("name", "Матрица"), payload.get("values"))
    db.session.add(matrix)
    db.session.commit()
    return jsonify(matrix.to_dict()), 201


@api.get("/matrices/<int:matrix_id>")
def get_matrix(matrix_id):
    """Получить одну матрицу."""
    matrix = db.get_or_404(Matrix, matrix_id)
    return jsonify(matrix.to_dict())


@api.put("/matrices/<int:matrix_id>")
def update_matrix(matrix_id):
    """Изменить название или элементы самостоятельной матрицы."""
    matrix = db.get_or_404(Matrix, matrix_id)
    if matrix_is_used(matrix_id):
        return error_response("матрица входит в историю вычислений", 409)
    payload = get_json_object()
    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise ValueError("название матрицы не должно быть пустым")
        matrix.name = name
    if "values" in payload:
        fill_matrix(matrix, payload["values"])
    db.session.commit()
    return jsonify(matrix.to_dict())


@api.delete("/matrices/<int:matrix_id>")
def delete_matrix(matrix_id):
    """Удалить самостоятельную матрицу."""
    matrix = db.get_or_404(Matrix, matrix_id)
    if matrix_is_used(matrix_id):
        return error_response("матрица входит в историю вычислений", 409)
    db.session.delete(matrix)
    db.session.commit()
    return "", 204


@api.get("/calculations")
def list_calculations():
    """Получить историю операций."""
    statement = db.select(Calculation).order_by(Calculation.created_at.desc())
    method = request.args.get("method")
    if method:
        if method not in {"rows", "columns"}:
            raise ValueError("method должен быть rows или columns")
        statement = statement.where(Calculation.method == method)
    calculations = db.session.execute(statement).scalars().all()
    return jsonify({"items": [item.to_dict() for item in calculations]})


@api.post("/calculations")
def create_calculation():
    """Выполнить операцию и сохранить результат."""
    payload = get_json_object()
    calculation = perform_calculation(
        payload.get("name", "Входная матрица"),
        payload.get("matrix"),
        payload.get("method", "rows"),
    )
    response = calculation.to_dict()
    response["statistics"] = matrix_statistics(calculation.input_matrix.to_values())
    return jsonify(response), 201


@api.get("/analysis")
def get_analysis():
    """Получить статистику всей истории и выбранной матрицы."""
    calculations = db.session.execute(
        db.select(Calculation).order_by(Calculation.created_at)
    ).scalars().all()
    result = {"history": history_statistics(calculations)}
    matrix_id = request.args.get("matrix_id")
    if matrix_id:
        try:
            matrix = db.get_or_404(Matrix, int(matrix_id))
        except ValueError as error:
            raise ValueError("matrix_id должен быть целым числом") from error
        result["matrix"] = matrix_statistics(matrix.to_values())
    return jsonify(result)


@api.get("/preferences/<client_id>")
def get_preferences(client_id):
    """Получить настройки интерфейса."""
    preference = db.session.execute(
        db.select(UserPreference).where(UserPreference.client_id == client_id)
    ).scalar_one_or_none()
    if preference is None:
        return error_response("настройки не найдены", 404)
    return jsonify(preference.to_dict())


@api.put("/preferences/<client_id>")
def update_preferences(client_id):
    """Создать или изменить настройки интерфейса."""
    payload = get_json_object()
    preference = db.session.execute(
        db.select(UserPreference).where(UserPreference.client_id == client_id)
    ).scalar_one_or_none()
    if preference is None:
        preference = UserPreference(client_id=client_id)
        db.session.add(preference)

    method = payload.get("default_method", preference.default_method)
    precision = payload.get("precision", preference.precision)
    theme = payload.get("theme", preference.theme)
    if method not in {"rows", "columns"}:
        raise ValueError("default_method должен быть rows или columns")
    if not isinstance(precision, int) or not 0 <= precision <= 8:
        raise ValueError("precision должен быть целым числом от 0 до 8")
    if theme not in {"light", "dark"}:
        raise ValueError("theme должен быть light или dark")

    preference.default_method = method
    preference.precision = precision
    preference.theme = theme
    db.session.commit()
    return jsonify(preference.to_dict())


@api.get("/openapi.json")
def openapi_document():
    """Вернуть машиночитаемое описание REST API."""
    from src.openapi import OPENAPI_DOCUMENT

    return jsonify(OPENAPI_DOCUMENT)


@api.get("/docs")
def api_documentation():
    """Показать Swagger UI."""
    return render_template("swagger.html")
