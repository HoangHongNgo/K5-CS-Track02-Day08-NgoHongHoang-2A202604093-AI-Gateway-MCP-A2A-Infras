"""MCP SERVER minh hoạ — công bố tool `get_weather` qua giao thức MCP.

Khác với function calling: tool nằm ở một server ĐỘC LẬP. Server tự "khai
báo" tool của mình; bất kỳ MCP client nào (Claude Code, Claude Desktop,
Cursor, hoặc weather_client.py) cũng cắm vào dùng được mà không cần biết
code bên trong.

Schema của tool được TỰ ĐỘNG sinh ra từ type hints + docstring.

Chạy trực tiếp:
    pip install -r ../requirements.txt
    python weather_server.py

Đăng ký với Claude Code (làm 1 lần, dùng mãi):
    claude mcp add weather -- python /đường/dẫn/tới/weather_server.py
"""

from mcp.server.mcpserver import MCPServer

from weather_functions import get_weather

mcp = MCPServer("weather")

# Đăng ký function có sẵn thành MCP tool. Không gọi hàm tại bước này.
# Tương đương đặt @mcp.tool() ngay trên định nghĩa def get_weather(...).
# SDK lấy tên hàm, docstring và type hints để sinh metadata + schema.
mcp.tool()(get_weather)


if __name__ == "__main__":
    mcp.run()  # mặc định chạy qua stdio
