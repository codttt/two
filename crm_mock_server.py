"""Локальный эмулятор. Данные живут до остановки."""

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
cards = {}
route = "/rest/v1/table/u_customer"
segments = {"VIP", "Постоянный", "Новый"}


@app.get("/")
def index():
    return render_template_string("""
    <!doctype html><meta charset="utf-8"><title>Учебная CRM</title>
    <style>body{font:18px sans-serif;margin:32px;color:#18324a}
    table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px 12px}
    th{background:#18324a;color:white}tr:nth-child(even){background:#edf3f7}</style>
    <h2>Учебная CRM · Клиенты ({{ rows|length }})</h2>
    <p>Локальный эмулятор SimpleOne / u_customer</p>
    <table><tr><th>sys_id</th><th>Номер клиента</th><th>Сегмент</th></tr>
    {% for row in rows|sort(attribute="u_external_id") %}
    <tr><td>{{row.sys_id}}</td><td>{{row.u_external_id}}</td>
    <td>{{row.u_segment}}</td></tr>{% endfor %}</table>""", rows=list(cards.values()))


@app.route(route, methods=["GET", "POST"])
def customers():
    if request.method == "GET":
        query = request.args.get("sysparm_query", "")
        field, _, value = query.partition("=")
        if field != "u_external_id" or not value.isdecimal():
            return jsonify(error="Invalid query"), 400
        return jsonify(data=[c for c in cards.values() if c[field] == int(value)])
    fields = request.get_json()
    number = fields.get("u_external_id")
    if type(number) is not int or number < 1 or fields.get("u_segment") not in segments:
        return jsonify(error="Invalid customer"), 400
    if any(c["u_external_id"] == number for c in cards.values()):
        return jsonify(error="Duplicate"), 409
    key = len(cards) + 1
    cards[key] = dict(sys_id=key, u_external_id=number, u_segment=fields["u_segment"])
    return jsonify(data=cards[key]), 201


@app.patch(route + "/<int:key>")
def update(key):
    if key not in cards:
        return jsonify(error="Missing record"), 404
    tag = request.get_json().get("u_segment")
    if tag not in segments:
        return jsonify(error="Invalid segment"), 400
    cards[key]["u_segment"] = tag
    return jsonify(data=cards[key])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, threaded=False)
