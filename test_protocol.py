import unittest

from protocol import events


class ProtocolTests(unittest.TestCase):
    def test_multiline_and_done(self):
        lines = [
            b": keepalive\n",
            b"data: {\n",
            b'data: "choices": []}\n',
            b"\n",
            b"data: [DONE]\n",
            b"\n",
        ]
        self.assertEqual(list(events(lines)), [{"choices": []}])

    def test_incomplete_frame_fails(self):
        with self.assertRaisesRegex(ValueError, "unterminated"):
            list(events([b'data: {"choices": []}\n']))
