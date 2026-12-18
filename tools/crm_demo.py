"""Подготовить отдельную БД ЛР5 или измерить импорт 100 клиентов."""

import json
import logging
import sys
import tempfile
from pathlib import Path
from threading import Thread
from time import perf_counter

from werkzeug.serving import make_server

from crm_client import ROOT, sync
from crm_mock_server import app, cards, route
from src.database import db, perform_calculation
from src.webapp import create_app


def prepare(path, size):
    if path.exists():
        raise FileExistsError(path)
    storage = create_app({"SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}"})
    with storage.app_context():
        for n in (3, size):
            values = [list(range(i * n + 1, i * n + n + 1)) for i in range(n)]
            perform_calculation(f"Клиенты {n}x{n}", values, "rows")
        db.session.remove()
        db.engine.dispose()


def benchmark():
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    server = make_server("127.0.0.1", 0, app)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bench.db"
            prepare(path, 10)
            logging.basicConfig(filename=path.with_suffix(".log"), level=logging.INFO)
            config = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
            config.update(database=str(path), url=f"http://127.0.0.1:{server.server_port}{route}")
            start = perf_counter()
            totals = sync(config)
            elapsed = perf_counter() - start
            assert totals["создано"] == len(cards) == 100
            print(f"100 карточек: {elapsed:.3f} с")
            logging.shutdown()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    if "--benchmark" in sys.argv:
        benchmark()
    else:
        prepare(ROOT / "instance/crm_demo.db", 4)
        print("Укажите в config.json базу instance/crm_demo.db и matrix_ids [1, 3].")
