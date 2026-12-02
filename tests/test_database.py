import tempfile
import unittest
from pathlib import Path

from src.analysis import matrix_statistics
from src.database import Calculation, Matrix, db
from src.webapp import create_app


class DatabaseApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self.temporary_directory.name) / "test.db"
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-key",
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path}",
                "AUTO_CREATE_DATABASE": True,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.temporary_directory.cleanup()

    def test_health_and_openapi_are_available(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["version"], "1.2.0")

        specification = self.client.get("/api/openapi.json")
        self.assertEqual(specification.status_code, 200)
        self.assertIn("/api/matrices", specification.get_json()["paths"])
        self.assertEqual(self.client.get("/api/docs").status_code, 200)

    def test_matrix_crud_lifecycle(self):
        created = self.client.post(
            "/api/matrices",
            json={"name": "Первая", "values": [[1, 2], [3, 4]]},
        )
        self.assertEqual(created.status_code, 201)
        matrix_id = created.get_json()["id"]

        loaded = self.client.get(f"/api/matrices/{matrix_id}")
        self.assertEqual(loaded.get_json()["values"], [[1.0, 2.0], [3.0, 4.0]])

        updated = self.client.put(
            f"/api/matrices/{matrix_id}",
            json={"name": "Обновлённая", "values": [[5, 6], [7, 8]]},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["name"], "Обновлённая")
        self.assertEqual(updated.get_json()["values"][0], [5.0, 6.0])

        listing = self.client.get("/api/matrices?name=Обнов&size=2&sort=name&order=asc")
        self.assertEqual(len(listing.get_json()["items"]), 1)

        deleted = self.client.delete(f"/api/matrices/{matrix_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"/api/matrices/{matrix_id}").status_code, 404)

    def test_invalid_matrix_is_rejected(self):
        response = self.client.post(
            "/api/matrices",
            json={"name": "Ошибка", "values": [[1, 2, 3], [4, 5, 6]]},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("квадратной", response.get_json()["error"])

        response = self.client.post("/api/matrices", data="not json")
        self.assertEqual(response.status_code, 400)

    def test_calculation_is_saved_with_result(self):
        response = self.client.post(
            "/api/calculations",
            json={
                "name": "Матрица 3x3",
                "method": "rows",
                "matrix": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
            },
        )
        self.assertEqual(response.status_code, 201)
        payload = response.get_json()
        self.assertEqual(
            payload["result_matrix"]["values"],
            [[3.0, 2.0, 1.0], [4.0, 5.0, 6.0], [9.0, 8.0, 7.0]],
        )
        self.assertEqual(payload["statistics"]["mean"], 5.0)

        history = self.client.get("/api/calculations?method=rows").get_json()["items"]
        self.assertEqual(len(history), 1)
        source_id = payload["input_matrix_id"]
        self.assertEqual(self.client.delete(f"/api/matrices/{source_id}").status_code, 409)

        with self.app.app_context():
            self.assertEqual(db.session.query(Calculation).count(), 1)
            self.assertEqual(db.session.query(Matrix).count(), 2)

    def test_column_calculation_and_history_analysis(self):
        self.client.post(
            "/api/calculations",
            json={"method": "columns", "matrix": [[1, 2], [3, 4]]},
        )
        self.client.post(
            "/api/calculations",
            json={"method": "columns", "matrix": [[5, 6], [7, 8]]},
        )
        analysis = self.client.get("/api/analysis").get_json()["history"]
        self.assertEqual(analysis["calculation_count"], 2)
        self.assertEqual(analysis["most_used_method"], "columns")
        self.assertEqual(analysis["average_matrix_size"], 2.0)

    def test_matrix_analysis_by_identifier(self):
        created = self.client.post(
            "/api/matrices",
            json={"name": "Для анализа", "values": [[1, 2], [3, 4]]},
        ).get_json()
        response = self.client.get(f"/api/analysis?matrix_id={created['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["matrix"]["sum"], 10.0)

    def test_preferences_are_created_and_updated(self):
        missing = self.client.get("/api/preferences/student")
        self.assertEqual(missing.status_code, 404)

        saved = self.client.put(
            "/api/preferences/student",
            json={"default_method": "columns", "precision": 4, "theme": "dark"},
        )
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.get_json()["precision"], 4)
        loaded = self.client.get("/api/preferences/student")
        self.assertEqual(loaded.get_json()["default_method"], "columns")

    def test_invalid_filter_and_preferences_are_rejected(self):
        self.assertEqual(self.client.get("/api/matrices?size=x").status_code, 400)
        self.assertEqual(self.client.get("/api/matrices?sort=wrong").status_code, 400)
        self.assertEqual(self.client.get("/api/calculations?method=wrong").status_code, 400)
        response = self.client.put(
            "/api/preferences/student",
            json={"default_method": "wrong", "precision": 20, "theme": "blue"},
        )
        self.assertEqual(response.status_code, 400)

    def test_web_interface_processes_form_and_remembers_settings(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Обмен элементов диагоналей", page.get_data(as_text=True))

        result = self.client.post(
            "/",
            data={
                "name": "Веб-матрица",
                "matrix": "1 2\n3 4",
                "method": "columns",
                "precision": "3",
            },
        )
        html = result.get_data(as_text=True)
        self.assertEqual(result.status_code, 200)
        self.assertIn("Операция выполнена", html)
        self.assertIn("Веб-матрица", html)

        reopened = self.client.get("/?calculation_id=1")
        self.assertIn("Результат вычисления №1", reopened.get_data(as_text=True))

    def test_web_interface_reports_input_error(self):
        result = self.client.post(
            "/",
            data={
                "name": "Ошибка",
                "matrix": "1 2 3\n4 5 6",
                "method": "rows",
                "precision": "2",
            },
        )
        self.assertIn("Ошибка ввода", result.get_data(as_text=True))

    def test_statistical_module_calculates_diagonals(self):
        result = matrix_statistics([[1, 2], [3, 4]])
        self.assertEqual(result["main_diagonal_sum"], 5.0)
        self.assertEqual(result["secondary_diagonal_sum"], 5.0)
        self.assertAlmostEqual(result["standard_deviation"], 1.1180339887)


if __name__ == "__main__":
    unittest.main()
