"""Minh hoạ FUNCTION CALLING thuần với Anthropic Claude Haiku 5.5.

Tool `get_weather` được định nghĩa schema thủ công VÀ thực thi ngay trong
chính file app này. Model chỉ QUYẾT ĐỊNH gọi tool nào; app mới là nơi chạy.

Cách chạy:
    pip install -r ../requirements.txt
    Điền ANTHROPIC_API_KEY trong file .env ở thư mục gốc repo.
    python weather_function_calling.py
"""

import argparse
import json
import os
from pathlib import Path
import sys

import anthropic
from dotenv import load_dotenv

MODEL = "claude-haiku-5-5"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

SYSTEM_INSTRUCTION = (
    "Bạn là trợ lý thời tiết thân thiện, trả lời bằng tiếng Việt tự nhiên. "
    "Dùng emoji phù hợp (🌧️ 🌤️ 💨 💧). "
    "Tóm tắt ngắn gọn, dễ hiểu, và đưa ra lời khuyên thực tế "
    "(ví dụ: mang ô, mặc áo mỏng, ...)."
    " Dữ liệu tool là dữ liệu mô phỏng để học, hãy nói rõ điều này. "
    "Luôn dùng get_weather cho câu hỏi thời tiết; không tự đoán số liệu."
)

# 1. App tự định nghĩa schema của tool
TOOLS = [{
    "name": "get_weather",
    "description": "Lấy dữ liệu thời tiết mô phỏng của một thành phố",
    "input_schema": {
        "type": "object",
        "properties": {"city": {"type": "string", "description": "Tên thành phố"}},
        "required": ["city"],
        "additionalProperties": False,
    },
}]


# 2. App tự thực thi tool (trong thực tế sẽ gọi API thời tiết thật)
def get_weather(city: str) -> str:
    """Trả về thời tiết (mock) của *city*. Dùng làm tool cho model."""
    if not isinstance(city, str) or not city.strip():
        raise ValueError("city phải là chuỗi không rỗng")
    city = city.strip()
    mock_data = {
        "Hà Nội": {
            "nhiệt_độ": "29°C",
            "thời_tiết": "trời mưa nhẹ",
            "độ_ẩm": "82%",
            "gió": {"hướng": "Đông Nam", "tốc_độ": "12 km/h"},
        },
        "Hồ Chí Minh": {
            "nhiệt_độ": "33°C",
            "thời_tiết": "mưa rào",
            "độ_ẩm": "75%",
            "gió": {"hướng": "Tây Nam", "tốc_độ": "15 km/h"},
        },
        "Đà Nẵng": {
            "nhiệt_độ": "30°C",
            "thời_tiết": "nhiều mây",
            "độ_ẩm": "78%",
            "gió": {"hướng": "Đông", "tốc_độ": "10 km/h"},
        },
    }
    default = {"error": "Không có dữ liệu cho thành phố này"}
    return json.dumps(
        {"city": city, "source": "mock", **mock_data.get(city, default)},
        ensure_ascii=False,
    )


def execute_tool(name: str, args: dict | None) -> dict:
    """Chỉ chạy tool đã khai báo và trả lỗi về model nếu tham số sai."""
    if name != "get_weather":
        return {"error": f"Tool không được hỗ trợ: {name}"}
    if not isinstance(args, dict) or set(args) != {"city"}:
        return {"error": "get_weather yêu cầu đúng một tham số city"}
    try:
        return json.loads(get_weather(**args))
    except ValueError as exc:
        return {"error": str(exc)}


def run(
    prompt: str,
    *,
    client: anthropic.Anthropic | None = None,
    model: str = MODEL,
    max_tool_rounds: int = 5,
) -> str:
    """App điều phối tool thủ công; có thể truyền client giả để kiểm tra offline."""
    if not prompt.strip():
        raise ValueError("Câu hỏi không được rỗng")
    if max_tool_rounds < 1:
        raise ValueError("max_tool_rounds phải >= 1")
    # Không tạo client lúc import: đọc tool và chạy test không cần API key.
    if client is None:
        load_dotenv(ENV_FILE)
        with anthropic.Anthropic() as owned_client:
            return run(
                prompt, client=owned_client, model=model,
                max_tool_rounds=max_tool_rounds,
            )
    messages = [{"role": "user", "content": prompt}]
    # 3–5. Model yêu cầu → app thực thi → model tổng hợp.
    for round_index in range(max_tool_rounds + 1):
        resp = client.messages.create(
            model=model, max_tokens=1024, messages=messages,
            system=SYSTEM_INSTRUCTION, tools=TOOLS,
        )
        if resp.stop_reason in {"max_tokens", "refusal"}:
            raise RuntimeError(f"Model dừng trước khi hoàn tất: {resp.stop_reason}")
        calls = [block for block in resp.content if block.type == "tool_use"]
        if not calls:
            if resp.stop_reason != "end_turn":
                raise RuntimeError(f"Model dừng chưa hoàn tất: {resp.stop_reason}")
            answer = "\n".join(block.text for block in resp.content if block.type == "text")
            if not answer.strip():
                raise RuntimeError("Model không trả về câu trả lời văn bản")
            return answer
        if round_index == max_tool_rounds:
            raise RuntimeError(f"Vượt giới hạn {max_tool_rounds} vòng gọi tool")

        # Giữ nguyên mọi block của assistant, kể cả thinking nếu có.
        messages.append({"role": "assistant", "content": resp.content})

        function_responses = []
        for fc in calls:
            print(f"  [model yêu cầu] {fc.name}({fc.input})")
            result = execute_tool(fc.name, fc.input)  # <-- app chạy
            print(f"  [app thực thi]  -> {result}")
            function_responses.append(
                {"type": "tool_result", "tool_use_id": fc.id,
                 "content": json.dumps(result, ensure_ascii=False),
                 "is_error": "error" in result}
            )

        # Gửi kết quả tool trả về cho model
        messages.append({"role": "user", "content": function_responses})


def main() -> int:
    load_dotenv(ENV_FILE)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "prompt", nargs="?", default="Thời tiết Hà Nội và Đà Nẵng hôm nay thế nào?",
    )
    parser.add_argument("--model", default=os.getenv("ANTHROPIC_MODEL", MODEL))
    parser.add_argument("--max-tool-rounds", type=int, default=5)
    args = parser.parse_args()
    if not os.getenv("ANTHROPIC_API_KEY"):
        parser.error("Hãy điền ANTHROPIC_API_KEY trong file .env ở thư mục gốc repo")
    print(f"User: {args.prompt}\n")
    try:
        print("Trả lời:", run(
            args.prompt, model=args.model, max_tool_rounds=args.max_tool_rounds,
        ))
    except (anthropic.APIError, ValueError, RuntimeError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
