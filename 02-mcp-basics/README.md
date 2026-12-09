# 02 — MCP Basics: từ function Python thành MCP tool

Demo dùng **dữ liệu thời tiết mô phỏng**, không gọi API thời tiết hoặc LLM,
không cần API key. Mục tiêu: giữ logic trong function Python, đăng ký function
với MCP server, rồi khám phá và gọi tool từ một process client riêng.

## Chạy trên Windows PowerShell

Từ thư mục gốc repo, dùng môi trường `.venv` đã tạo:

```powershell
.\.venv\Scripts\python.exe -m pip install "mcp>=2.0.0,<3"
.\.venv\Scripts\python.exe -X utf8 .\02-mcp-basics\weather_client.py --show-schema

# Tự chọn thành phố
.\.venv\Scripts\python.exe -X utf8 .\02-mcp-basics\weather_client.py Hanoi Danang
```

Client tự khởi động server và đóng process server khi kết thúc. Không cần mở
terminal thứ hai. Có thể chạy từ thư mục khác vì đường dẫn server được tính
theo vị trí file client. `-X utf8` giúp hiển thị tiếng Việt trên Windows.

Trên macOS/Linux, sau khi cài dependency vào môi trường Python:

```bash
python 02-mcp-basics/weather_client.py --show-schema
```

## 1. Trước: một function Python thường

Trong [`weather_functions.py`](weather_functions.py):

```python
_MOCK_DB = {
    "Hanoi": "29°C, trời mưa",
    "Haiphong": "33°C, mưa rào",
    "Danang": "30°C, nhiều mây",
}


def get_weather(city: str) -> str:
    """Lấy dữ liệu thời tiết mô phỏng của một thành phố."""
    if not isinstance(city, str) or not city.strip():
        raise ValueError("city phải là chuỗi không rỗng")
    city = city.strip()
    return f"{city}: {_MOCK_DB.get(city, 'không có dữ liệu mô phỏng')}"
```

Hàm này không import MCP. Python có thể gọi trực tiếp:

```python
from weather_functions import get_weather

print(get_weather("Hanoi"))  # Hanoi: 29°C, trời mưa
```

Lời gọi trực tiếp chạy hàm ngay trong process hiện tại.

## 2. Sau: đăng ký function thành MCP tool

Toàn bộ phần đăng ký trong [`weather_server.py`](weather_server.py):

```python
from mcp.server.mcpserver import MCPServer
from weather_functions import get_weather

mcp = MCPServer("weather")

# Truyền đối tượng function, không gọi get_weather() tại đây.
mcp.tool()(get_weather)

if __name__ == "__main__":
    mcp.run()  # stdio: client gửi request, server trả response
```

`mcp.tool()` tạo decorator; `(get_weather)` áp dụng decorator vào hàm có sẵn.
SDK đăng ký hàm cùng metadata và schema trong server. Logic tra dữ liệu vẫn
nằm trong function ban đầu. Tool là giao diện MCP để client khám phá và yêu
cầu server chạy function đó.

Khi định nghĩa hàm ngay trong server, có thể viết tương đương bằng cú pháp:

```python
@mcp.tool()
def get_weather(city: str) -> str:
    """Lấy dữ liệu thời tiết mô phỏng của một thành phố."""
    # Logic tra dữ liệu như hàm ở trên.
    return f"{city}: {_MOCK_DB.get(city, 'không có dữ liệu mô phỏng')}"
```

Đây là **hai cách đăng ký thay thế nhau**; chỉ dùng một cách cho mỗi tool.
Ví dụ decorator giả sử `_MOCK_DB` cũng được định nghĩa trong server.

SDK suy ra:

| Code Python | Metadata/schema của tool |
|---|---|
| `get_weather` | `name: "get_weather"` |
| Docstring | `description` |
| `city: str` | Thuộc tính `city` có `type: "string"` |
| `city` không có giá trị mặc định | `required: ["city"]` |
| `-> str` | SDK dùng kiểu trả về để xử lý kết quả; không phải input parameter |

`@mcp.tool()` là tiện ích của Python SDK. Giao thức MCP quy định cách công bố
và gọi tool; không bắt buộc mọi ngôn ngữ phải dùng decorator.

## 3. Client hỏi server để xem schema thật

Trong [`weather_client.py`](weather_client.py), sau khi mở kết nối stdio và
khởi tạo `ClientSession`:

```python
tools = await session.list_tools()
for tool in tools.tools:
    print(tool.name)
    print(tool.description)
    print(tool.input_schema)
```

Chạy với `--show-schema` sẽ in metadata nhận từ server, ví dụ:

```json
{
  "name": "get_weather",
  "description": "Lấy dữ liệu thời tiết mô phỏng của một thành phố.",
  "inputSchema": {
    "properties": {
      "city": {"title": "City", "type": "string"}
    },
    "required": ["city"],
    "type": "object",
    "title": "get_weatherArguments"
  }
}
```

Đây là schema SDK sinh, không phải JSON client viết tay. Với MCP Python SDK
v2, thuộc tính Python là `tool.input_schema`; tên trường trên giao thức là
`inputSchema`.

## 4. Gọi tool qua MCP

```python
result = await session.call_tool("get_weather", {"city": "Hanoi"})
for block in result.content:
    if block.type == "text":
        print(block.text)  # Hanoi: 29°C, trời mưa

if result.is_error:
    raise RuntimeError("Gọi tool thất bại")
```

Luồng thực thi:

```text
Client                                      Server
list_tools() -----------------------------> đọc registry tool
             <----------------------------- tên, mô tả, schema
call_tool("get_weather", {"city":"Hanoi"}) -> kiểm tra tham số
                                            get_weather(city="Hanoi")
             <----------------------------- kết quả MCP
```

Client không import `get_weather` và không chứa dữ liệu thời tiết. Demo vẫn
chọn cố định tên `get_weather` và danh sách thành phố; chưa có LLM tự chọn tool.
Thành phố ngoài dữ liệu mẫu trả về thông báo không có dữ liệu. Tham số thiếu,
sai kiểu hoặc chuỗi rỗng được trả về dưới dạng lỗi tool.

Kết quả mặc định:

```text
call_tool get_weather(city='Hanoi'):
  -> Hanoi: 29°C, trời mưa
call_tool get_weather(city='Danang'):
  -> Danang: 30°C, nhiều mây
call_tool get_weather(city='Haiphong'):
  -> Haiphong: 33°C, mưa rào
```

## So với phần 01 Function Calling

Trong phần 01, app khai báo schema Anthropic thủ công và tự chạy hàm:

```python
# App khai báo cho model biết tool nào có thể yêu cầu.
TOOLS = [{
    "name": "get_weather",
    "description": "Lấy dữ liệu thời tiết mô phỏng của một thành phố",
    "input_schema": {
        "type": "object",
        "properties": {"city": {"type": "string"}},
        "required": ["city"],
    },
}]

# Khi model yêu cầu, app điều phối thực thi trong process của app.
result = execute_tool(fc.name, fc.input)
```

Ở phần 02, SDK sinh schema trên server; client dùng giao thức để yêu cầu chạy:

```python
# Server: đăng ký function có sẵn.
mcp.tool()(get_weather)

# Client: khám phá schema rồi yêu cầu server thực thi.
tools = await session.list_tools()
result = await session.call_tool("get_weather", {"city": "Hanoi"})
```

Hai demo dùng dữ liệu mô phỏng riêng để chạy độc lập. Trong ứng dụng kết hợp
LLM + MCP, app lấy schema MCP, chuyển sang định dạng tool của nhà cung cấp
model, gửi cho model, nhận yêu cầu gọi tool, chuyển yêu cầu sang `call_tool`,
rồi gửi kết quả về model để tổng hợp câu trả lời. MCP cũng dùng được độc lập
với model như demo này.

Tham khảo: [Python SDK chính thức](https://github.com/modelcontextprotocol/python-sdk),
[hướng dẫn chuyển sang SDK v2](https://py.sdk.modelcontextprotocol.io/migration/).

Bước tiếp theo: [03-production](../03-production/) — Auth, Tool Registry, Versioning.
