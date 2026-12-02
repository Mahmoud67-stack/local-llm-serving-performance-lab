import unittest

from bench import endpoint, run
from fixture import serve


class BenchmarkTests(unittest.TestCase):
    def test_only_explicit_loopback(self):
        for url in ("https://example.com", "http://localhost", "http://user@127.0.0.1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                endpoint(url)

    def test_loopback_protocol_workloads(self):
        with serve() as url:
            for streaming in (True, False):
                report = run(url, "fixture", stream=streaming, concurrency=2, count=4)
                self.assertEqual(report["failures"], 0)
                self.assertEqual(len(report["samples"]), 4)
                if streaming:
                    self.assertIsNotNone(report["p95_first_text_seconds"])
                    self.assertTrue(all(item["text_chunks"] == 3 for item in report["samples"]))
                else:
                    self.assertIsNone(report["p95_first_text_seconds"])

    def test_failed_requests_are_counted(self):
        with serve() as url:
            report = run(url + "/missing", "fixture", stream=False, concurrency=1, count=2)
        self.assertEqual(report["failures"], 2)
        self.assertIsNone(report["p95_seconds"])
