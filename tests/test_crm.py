import unittest
from unittest.mock import Mock, patch

import requests

from crm_client import segments, sync_one


def reply(data):
    response = Mock(status_code=200)
    response.json.return_value = {"data": data}
    return response


@patch("crm_client.requests.request")
class CrmTests(unittest.TestCase):
    def test_create(self, send):
        send.side_effect = [reply([]), reply({"sys_id": 7})]
        self.assertEqual(sync_one("url", 4, "Новый"), "создано")
        send.assert_called_with("POST", "url", timeout=5,
                                json={"u_external_id": 4, "u_segment": "Новый"})

    def test_repeat(self, send):
        send.return_value = reply([{"sys_id": 7, "u_segment": "VIP"}])
        self.assertEqual(sync_one("url", 4, "VIP"), "без изменений")
        send.assert_called_once_with("GET", "url", timeout=5,
                                     params={"sysparm_query": "u_external_id=4"})

    def test_update(self, send):
        send.side_effect = [reply([{"sys_id": 7, "u_segment": "Новый"}]), reply({})]
        self.assertEqual(sync_one("url", 4, "VIP"), "обновлено")
        send.assert_called_with("PATCH", "url/7", timeout=5, json={"u_segment": "VIP"})

    def test_timeout(self, send):
        send.side_effect = requests.Timeout()
        with self.assertLogs("crm", level="ERROR"), self.assertRaises(RuntimeError):
            sync_one("url", 4, "VIP")
        self.assertEqual(send.call_count, 1)

    def test_duplicate(self, send):
        send.return_value = reply([{}, {}])
        with self.assertRaises(ValueError):
            sync_one("url", 4, "VIP")
        self.assertEqual(send.call_count, 1)


class SegmentTests(unittest.TestCase):
    def test_exclusive_groups(self):
        self.assertEqual(segments({1, 2, 3}, {2, 3, 4, 5}, {3, 5, 6}),
                         {"VIP": {3, 5}, "Постоянный": {2}, "Новый": {4}})

    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            segments(set(), {2.5}, set())
