"""Синхронизация сегментов с учебным REST API SimpleOne."""

import json
import logging
import sqlite3
from pathlib import Path
from time import perf_counter

import requests

from src.expert_system import load_sets_from_database

ROOT = Path(__file__).resolve().parent
log = logging.getLogger("crm")


def segments(previous, current, vip):
    # Один клиент получает ровно один тег. VIP имеет приоритет.
    if any(n <= 0 or int(n) != n for n in previous | current | vip):
        raise ValueError("ID должен быть положительным целым числом")
    return {
        "VIP": current & vip,
        "Постоянный": (current & previous) - vip,
        "Новый": current - previous - vip,
    }


def exchange(method, url, **options):
    # В журнал попадают операция и статус без адреса и данных.
    try:
        response = requests.request(method, url, timeout=5, **options)
        log.info("%s HTTP %s", method, response.status_code)
        response.raise_for_status()
        return response.json()["data"]
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        log.error("%s %s", method, type(error).__name__)
        raise RuntimeError(f"{method}: ошибка обмена с CRM") from error


def sync_one(url, number, tag):
    # Внешний номер из проекта и sys_id карточки могут отличаться.
    query = {"sysparm_query": f"u_external_id={number}"}
    rows = exchange("GET", url, params=query)
    if not isinstance(rows, list) or len(rows) > 1:
        raise ValueError("Неоднозначный ответ CRM")
    if not rows:
        fields = {"u_external_id": number, "u_segment": tag}
        exchange("POST", url, json=fields)
        return "создано"

    card = rows[0]
    if card["u_segment"] == tag:
        return "без изменений"
    # Меняем только поле сегмента, сохраняя остальные поля.
    address = url + "/" + str(card["sys_id"])
    exchange("PATCH", address, json={"u_segment": tag})
    return "обновлено"


def sync(config):
    # Читаем исходные матрицы ЛР5 через функцию из ЛР6.
    path = ROOT / config["database"]
    a, b = load_sets_from_database(path, config["matrix_ids"])
    groups = segments(a["values"], b["values"], set(config["vip"]))
    totals = {"создано": 0, "обновлено": 0, "без изменений": 0}
    for tag, numbers in groups.items():
        print(tag, sorted(map(int, numbers)))
        for number in sorted(numbers):
            action = sync_one(config["url"], int(number), tag)
            totals[action] += 1
    return totals


if __name__ == "__main__":
    logging.basicConfig(filename=ROOT / "crm_sync.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = (ROOT / "config.json").read_text(encoding="utf-8")
        start = perf_counter()
        print(sync(json.loads(settings)))
        print(f"Время: {perf_counter() - start:.4f} с")
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError,
            RuntimeError) as exc:
        raise SystemExit(f"Синхронизация остановлена: {exc}")
