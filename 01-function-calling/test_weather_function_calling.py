"""Kiểm tra checkpoint 1 offline bằng response đúng kiểu Anthropic SDK."""

from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from anthropic import types

from weather_function_calling import execute_tool, get_weather, run


def response(*parts, stop_reason=None):
    return types.Message(
        id="msg_test", type="message", role="assistant", model="claude-haiku-5-5",
        content=list(parts),
        stop_reason=stop_reason or ("tool_use" if any(p.type == "tool_use" for p in parts) else "end_turn"),
        usage=types.Usage(input_tokens=10, output_tokens=10),
    )


def call(city, call_id="weather-1"):
    return types.ToolUseBlock(
        type="tool_use", name="get_weather", input={"city": city}, id=call_id,
    )


class FunctionCallingTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.output = StringIO()
        self.quiet = redirect_stdout(self.output)
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)

    def client(self, *responses):
        replies = iter(responses)

        def generate(**kwargs):
            self.requests.append(deepcopy(kwargs))
            return next(replies)

        return SimpleNamespace(messages=SimpleNamespace(create=Mock(side_effect=generate)))

    def test_parallel_calls_and_conversation_history(self):
        model_reply = response(call("Hà Nội"), call("Đà Nẵng", "weather-2"))
        client = self.client(model_reply, response(types.TextBlock(type="text", text="Kết quả mô phỏng")))
        self.assertEqual(run("Thời tiết hai thành phố?", client=client), "Kết quả mô phỏng")
        self.assertEqual(len(self.requests), 2)
        first, second = self.requests
        self.assertEqual(len(first["messages"]), 1)
        self.assertEqual(first["model"], "claude-haiku-5-5")
        self.assertEqual(first["tools"][0]["name"], "get_weather")
        self.assertEqual(second["messages"][1]["content"], model_reply.content)
        results = second["messages"][2]["content"]
        self.assertEqual([p["tool_use_id"] for p in results], ["weather-1", "weather-2"])
        self.assertEqual([json.loads(p["content"])["city"] for p in results], ["Hà Nội", "Đà Nẵng"])
        self.assertEqual(json.loads(results[0]["content"])["nhiệt_độ"], "29°C")
        self.assertIn("[app thực thi]", self.output.getvalue())

    def test_multiple_tool_rounds(self):
        client = self.client(response(call("Hà Nội")), response(call("Đà Nẵng")), response(types.TextBlock(type="text", text="Xong")))
        self.assertEqual(run("So sánh", client=client), "Xong")
        self.assertEqual(len(self.requests[-1]["messages"]), 5)

    def test_no_tool_needed(self):
        client = self.client(response(types.TextBlock(type="text", text="Xin chào")))
        self.assertEqual(run("Chào bạn", client=client), "Xin chào")
        self.assertEqual(len(self.requests), 1)

    def test_unknown_tool_and_invalid_arguments(self):
        for name, args in [
            ("delete_file", {"city": "Hà Nội"}),
            ("get_weather", None), ("get_weather", {}),
            ("get_weather", {"city": 123}),
            ("get_weather", {"city": " "}),
            ("get_weather", {"city": "Hà Nội", "extra": True}),
        ]:
            with self.subTest(name=name, args=args):
                self.assertIn("error", execute_tool(name, args))

    def test_tool_error_is_sent_back_to_model(self):
        client = self.client(response(call(" ")), response(types.TextBlock(type="text", text="Bạn muốn hỏi thành phố nào?")))
        self.assertEqual(run("Thời tiết?", client=client), "Bạn muốn hỏi thành phố nào?")
        self.assertIn("error", json.loads(self.requests[1]["messages"][-1]["content"][0]["content"]))

    def test_unknown_city_has_no_invented_temperature(self):
        result = json.loads(get_weather("Unknown"))
        self.assertIn("error", result)
        self.assertNotIn("nhiệt_độ", result)
        self.assertEqual(json.loads(get_weather(" Hà Nội "))["city"], "Hà Nội")

    def test_round_limit_stops_repeated_calls(self):
        client = self.client(response(call("Hà Nội")), response(call("Hà Nội")))
        with self.assertRaisesRegex(RuntimeError, "Vượt giới hạn"):
            run("Thời tiết?", client=client, max_tool_rounds=1)
        self.assertEqual(len(self.requests), 2)

    def test_empty_or_blocked_response(self):
        for reply in [response(stop_reason="refusal"), response(), response(types.TextBlock(type="text", text="Dở dang"), stop_reason="max_tokens")]:
            with self.subTest(reply=reply), self.assertRaises(RuntimeError):
                run("Thời tiết?", client=self.client(reply))

    def test_invalid_input_before_api_request(self):
        client = self.client()
        for prompt, limit in [(" ", 5), ("Hi", 0)]:
            with self.assertRaises(ValueError):
                run(prompt, client=client, max_tool_rounds=limit)
        client.messages.create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
