"""MCP CLIENT minh hoạ — kết nối tới weather_server.py qua giao thức MCP.

Điểm mấu chốt: client không tự viết schema. Nó hỏi server "anh có tool gì?"
(list_tools) tại runtime, rồi gọi tool (call_tool) để SERVER thực thi và trả
kết quả về qua MCP.

Ví dụ này không cần ANTHROPIC_API_KEY — nó cho thấy lớp giao thức MCP hoạt
động độc lập với model. (Trong thực tế, một LLM sẽ dùng Function Calling để
quyết định khi nào gọi tool đã khám phá được.)

Cách chạy (cùng thư mục với weather_server.py, client tự khởi động server):
    pip install -r ../requirements.txt
    python weather_client.py
"""

import asyncio
import argparse
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(cities: list[str], *, show_schema: bool = False) -> None:
    # Dùng đúng interpreter đang chạy client (tránh lỗi "python" không tồn tại)
    server_path = Path(__file__).resolve().with_name("weather_server.py")
    params = StdioServerParameters(command=sys.executable, args=[str(server_path)])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 1. KHÁM PHÁ tool mà server công bố (không hard-code)
            tools = await session.list_tools()
            print("Tools server cung cấp:")
            for t in tools.tools:
                print(f"  - {t.name}: {t.description}")
                if show_schema:
                    print(json.dumps({
                        "name": t.name,
                        "description": t.description,
                        "inputSchema": t.input_schema,
                    }, ensure_ascii=False, indent=2))

            # 2. Gọi tool — SERVER thực thi rồi trả kết quả về qua MCP
            # Tên tool + city được chọn cố định cho demo; chưa có LLM chọn tool.
            for city in cities:
                result = await session.call_tool("get_weather", {"city": city})
                print(f"\ncall_tool get_weather(city={city!r}):")
                for block in result.content:
                    if block.type == "text":
                        print("  ->", block.text)
                if result.is_error:
                    raise RuntimeError(f"Server không thực thi được get_weather(city={city!r})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cities", nargs="*", default=["Hanoi", "Danang", "Haiphong"])
    parser.add_argument("--show-schema", action="store_true", help="In schema thật từ list_tools()")
    args = parser.parse_args()
    asyncio.run(main(args.cities, show_schema=args.show_schema))
