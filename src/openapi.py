"""Описание REST API в формате OpenAPI 3.0."""


MATRIX_SCHEMA = {
    "type": "array",
    "minItems": 1,
    "items": {
        "type": "array",
        "minItems": 1,
        "items": {"type": "number"},
    },
    "example": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
}


OPENAPI_DOCUMENT = {
    "openapi": "3.0.3",
    "info": {
        "title": "Matrix Storage API",
        "version": "1.2.0",
        "description": "Хранилище матриц и операций обмена диагональных элементов.",
    },
    "paths": {
        "/api/matrices": {
            "get": {
                "summary": "Список матриц",
                "parameters": [
                    {"name": "name", "in": "query", "schema": {"type": "string"}},
                    {"name": "size", "in": "query", "schema": {"type": "integer"}},
                    {
                        "name": "sort",
                        "in": "query",
                        "schema": {"enum": ["created_at", "name", "size"]},
                    },
                ],
                "responses": {"200": {"description": "Список найденных матриц"}},
            },
            "post": {
                "summary": "Создать матрицу",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["name", "values"],
                                "properties": {
                                    "name": {"type": "string"},
                                    "values": MATRIX_SCHEMA,
                                },
                            }
                        }
                    },
                },
                "responses": {"201": {"description": "Матрица создана"}},
            },
        },
        "/api/matrices/{matrix_id}": {
            "parameters": [
                {
                    "name": "matrix_id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "integer"},
                }
            ],
            "get": {
                "summary": "Получить матрицу",
                "responses": {"200": {"description": "Матрица найдена"}},
            },
            "put": {
                "summary": "Изменить матрицу",
                "responses": {"200": {"description": "Матрица изменена"}},
            },
            "delete": {
                "summary": "Удалить матрицу",
                "responses": {"204": {"description": "Матрица удалена"}},
            },
        },
        "/api/calculations": {
            "get": {
                "summary": "История вычислений",
                "responses": {"200": {"description": "История операций"}},
            },
            "post": {
                "summary": "Выполнить операцию",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["matrix", "method"],
                                "properties": {
                                    "name": {"type": "string"},
                                    "matrix": MATRIX_SCHEMA,
                                    "method": {"enum": ["rows", "columns"]},
                                },
                            }
                        }
                    },
                },
                "responses": {"201": {"description": "Операция выполнена"}},
            },
        },
        "/api/analysis": {
            "get": {
                "summary": "Статистический анализ",
                "responses": {"200": {"description": "Сводные показатели"}},
            }
        },
        "/api/preferences/{client_id}": {
            "parameters": [
                {
                    "name": "client_id",
                    "in": "path",
                    "required": True,
                    "schema": {"type": "string"},
                }
            ],
            "get": {
                "summary": "Получить настройки",
                "responses": {"200": {"description": "Настройки найдены"}},
            },
            "put": {
                "summary": "Сохранить настройки",
                "responses": {"200": {"description": "Настройки сохранены"}},
            },
        },
    },
}
