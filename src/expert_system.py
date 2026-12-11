"""Экспертная система для выбора операций над множествами."""

import json
import sqlite3
from pathlib import Path


DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "rules.json"
DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent.parent / "instance" / "matrices.db"

GOALS = {
    "1": ("all", "получить все элементы двух множеств"),
    "2": ("common", "получить только общие элементы"),
    "3": ("only_a", "получить элементы только первого множества"),
    "4": ("only_b", "получить элементы только второго множества"),
    "5": ("different", "получить элементы, которые входят только в одно множество"),
    "6": ("subset", "проверить, является ли первое множество подмножеством второго"),
    "7": ("equal", "проверить равенство множеств"),
    "8": ("disjoint", "проверить отсутствие общих элементов"),
}


def load_rules(path=DEFAULT_RULES_PATH):
    """Загрузить и проверить базу правил из JSON-файла."""
    rules_path = Path(path)
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    if not isinstance(rules, list) or not rules:
        raise ValueError("база знаний должна содержать список правил")

    required = {"id", "goal", "operation", "recommendation", "explanation"}
    identifiers = set()
    for rule in rules:
        if not isinstance(rule, dict) or not required.issubset(rule):
            raise ValueError("каждое правило должно содержать все обязательные поля")
        if rule["id"] in identifiers:
            raise ValueError(f"идентификатор правила {rule['id']} повторяется")
        identifiers.add(rule["id"])
    return rules


def save_rules(rules, path=DEFAULT_RULES_PATH):
    """Сохранить базу правил в читаемом JSON-формате."""
    Path(path).write_text(
        json.dumps(rules, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def add_rule(rule, path=DEFAULT_RULES_PATH):
    """Добавить новое правило без изменения программного кода."""
    rules = load_rules(path)
    if any(item["id"] == rule.get("id") for item in rules):
        raise ValueError("правило с таким идентификатором уже существует")
    candidate = rules + [rule]
    temporary_path = Path(path).with_suffix(".check.json")
    try:
        save_rules(candidate, temporary_path)
        checked = load_rules(temporary_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    save_rules(checked, path)
    return rule


def parse_value(text):
    """Преобразовать текстовый элемент множества в число или строку."""
    value = text.strip()
    if not value:
        raise ValueError("пустой элемент множества")
    try:
        number = float(value.replace(",", "."))
        return int(number) if number.is_integer() else number
    except ValueError:
        return value


def parse_set(text):
    """Прочитать множество из строки с пробелами или точками с запятой."""
    normalized = text.replace(";", " ")
    return {parse_value(item) for item in normalized.split()}


def apply_operation(operation, set_a, set_b):
    """Выполнить операцию, выбранную экспертной системой."""
    operations = {
        "union": lambda: set_a | set_b,
        "intersection": lambda: set_a & set_b,
        "difference_a": lambda: set_a - set_b,
        "difference_b": lambda: set_b - set_a,
        "symmetric_difference": lambda: set_a ^ set_b,
        "subset": lambda: set_a <= set_b,
        "equal": lambda: set_a == set_b,
        "disjoint": lambda: set_a.isdisjoint(set_b),
    }
    if operation not in operations:
        raise ValueError(f"неизвестная операция: {operation}")
    return operations[operation]()


def run_expert_system(set_a, set_b, goal, rules=None):
    """Выбрать правило, выполнить операцию и вернуть объяснение решения."""
    knowledge_base = rules if rules is not None else load_rules()
    applied_rules = [rule for rule in knowledge_base if rule["goal"] == goal]
    if not applied_rules:
        raise ValueError(f"для цели {goal!r} правило не найдено")

    rule = applied_rules[0]
    result = apply_operation(rule["operation"], set(set_a), set(set_b))
    explanation = [
        f"Факт: пользователь хочет {goal}.",
        f"Сработало {rule['id']}: {rule['explanation']}",
        f"Выбрана операция: {rule['operation']}.",
    ]
    return {
        "rule": rule["id"],
        "operation": rule["operation"],
        "recommendation": rule["recommendation"],
        "result": result,
        "explanation": explanation,
    }


def load_sets_from_database(path=DEFAULT_DATABASE_PATH, matrix_ids=None):
    """Получить два множества из элементов матриц, сохранённых в ЛР №5."""
    database_path = Path(path)
    if not database_path.exists():
        raise ValueError(f"база данных не найдена: {database_path}")

    with sqlite3.connect(database_path) as connection:
        if matrix_ids is None:
            rows = connection.execute(
                """
                SELECT m.id, m.name
                FROM calculations AS c
                JOIN matrices AS m ON m.id = c.input_matrix_id
                ORDER BY c.id DESC
                LIMIT 2
                """
            ).fetchall()
            rows.reverse()
        else:
            identifiers = tuple(int(item) for item in matrix_ids)
            if len(identifiers) != 2:
                raise ValueError("нужно указать два идентификатора матриц")
            rows = []
            for identifier in identifiers:
                row = connection.execute(
                    "SELECT id, name FROM matrices WHERE id = ?", (identifier,)
                ).fetchone()
                if row is not None:
                    rows.append(row)

        if len(rows) < 2:
            raise ValueError("в базе ЛР №5 должно быть не менее двух исходных матриц")

        loaded = []
        for matrix_id, name in rows[:2]:
            values = connection.execute(
                """
                SELECT value
                FROM matrix_elements
                WHERE matrix_id = ?
                ORDER BY row_index, column_index
                """,
                (matrix_id,),
            ).fetchall()
            loaded.append(
                {
                    "id": matrix_id,
                    "name": name,
                    "values": {row[0] for row in values},
                }
            )
    return loaded[0], loaded[1]


def format_set(values):
    """Подготовить множество для понятного вывода в консоль."""
    ordered = sorted(values, key=lambda item: (type(item).__name__, str(item)))
    formatted = [
        f"{item:g}" if isinstance(item, float) else str(item)
        for item in ordered
    ]
    return "{" + ", ".join(formatted) + "}"


def print_result(result):
    """Показать рекомендацию, результат и цепочку объяснения."""
    print("\nРекомендация:", result["recommendation"])
    value = result["result"]
    print("Результат:", format_set(value) if isinstance(value, set) else value)
    print("\nОбъяснение решения:")
    for step in result["explanation"]:
        print("-", step)


def choose_goal(input_function=None):
    """Запросить у пользователя цель обработки множеств."""
    input_function = input_function or input
    print("\nКакой результат требуется?")
    for key, (_goal, description) in GOALS.items():
        print(f"{key}. {description}")
    choice = input_function("Выберите пункт: ").strip()
    if choice not in GOALS:
        raise ValueError("неизвестный пункт меню")
    return GOALS[choice][0]


def interactive_add_rule(path=DEFAULT_RULES_PATH, input_function=None):
    """Добавить правило через консольное меню."""
    input_function = input_function or input
    print("\nДобавление правила")
    rule = {
        "id": input_function("Идентификатор (например R9): ").strip(),
        "goal": input_function("Название цели: ").strip(),
        "operation": input_function("Операция: ").strip(),
        "recommendation": input_function("Рекомендация: ").strip(),
        "explanation": input_function("Объяснение: ").strip(),
    }
    if not all(rule.values()):
        raise ValueError("все поля правила должны быть заполнены")
    apply_operation(rule["operation"], set(), set())
    add_rule(rule, path)
    print(f"Правило {rule['id']} сохранено в {path}")


def main():
    """Запустить консольное меню экспертной системы."""
    print("=== Экспертная система: операции над множествами ===")
    while True:
        print("\n1. Ввести множества вручную")
        print("2. Загрузить множества из базы ЛР №5")
        print("3. Добавить правило в базу знаний")
        print("0. Завершить работу")
        choice = input("Выберите действие: ").strip()
        try:
            if choice == "0":
                break
            if choice == "3":
                interactive_add_rule()
                continue
            if choice == "1":
                set_a = parse_set(input("Элементы множества A через пробел: "))
                set_b = parse_set(input("Элементы множества B через пробел: "))
            elif choice == "2":
                first, second = load_sets_from_database()
                set_a, set_b = first["values"], second["values"]
                print(f"A: матрица {first['id']} - {first['name']}")
                print(f"B: матрица {second['id']} - {second['name']}")
                print("A =", format_set(set_a))
                print("B =", format_set(set_b))
            else:
                raise ValueError("неизвестное действие")

            goal = choose_goal()
            print_result(run_expert_system(set_a, set_b, goal))
        except (OSError, ValueError, json.JSONDecodeError, sqlite3.Error) as error:
            print("Ошибка:", error)


if __name__ == "__main__":
    main()
