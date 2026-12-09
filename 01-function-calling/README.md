# 01 — Function Calling thuần (Anthropic SDK — Claude Haiku 5.5)

Tool `get_weather` được **định nghĩa schema thủ công** và **thực thi ngay trong app**.
Model chỉ quyết định gọi tool nào — app mới là nơi chạy.

```
User hỏi  →  Model quyết định gọi get_weather(city="Hà Nội")
                     │
                     ▼
              App TỰ THỰC THI hàm get_weather
                     │
                     ▼
              Model tổng hợp câu trả lời
```

## Cách chạy

Điền key trong file `.env` tại thư mục gốc repo:

```dotenv
ANTHROPIC_API_KEY=<API key của bạn>
ANTHROPIC_MODEL=claude-haiku-5-5
```

Chương trình tự đọc file này dù chạy từ thư mục nào. Nếu vừa clone repo,
copy `.env.example` thành `.env` rồi điền key. `.env` đã được Git bỏ qua.
Biến môi trường đã có sẵn được ưu tiên hơn giá trị trong file.

Từ thư mục gốc repo, trên **Windows PowerShell**:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install anthropic python-dotenv
.\.venv\Scripts\python.exe 01-function-calling/weather_function_calling.py

# Câu hỏi và model có thể truyền từ dòng lệnh
.\.venv\Scripts\python.exe 01-function-calling/weather_function_calling.py "Thời tiết Hồ Chí Minh?" --model claude-haiku-5-5
```

Trên **Linux/macOS**, từ thư mục `01-function-calling`:

```bash
pip install -r ../requirements.txt
python weather_function_calling.py
```

## Checkpoint 1 — Function Calling

Luồng cần quan sát khi chạy câu hỏi mặc định:

1. App gửi câu hỏi và schema `get_weather(city: string)` tới Claude.
2. Model trả yêu cầu gọi tool cho Hà Nội và Đà Nẵng.
3. Terminal in `[model yêu cầu]` và `[app thực thi]` cho mỗi lần gọi.
4. App gửi kết quả JSON về model, giữ lịch sử và ID của từng lời gọi.
5. Model trả câu trả lời tiếng Việt tổng hợp kết quả.

Model có thể yêu cầu hai thành phố trong cùng một lượt hoặc qua nhiều lượt.
App tự xử lý vòng lặp qua Messages API: nhận block `tool_use` và trả block
`tool_result` kèm `tool_use_id` tương ứng.
Tên tool lạ hoặc tham số sai được trả thành lỗi để model có thể hỏi lại.
Mặc định giới hạn 5 vòng gọi tool, có thể đổi bằng `--max-tool-rounds`.

**Dữ liệu là mock**, không phải thời tiết hiện tại. Thành phố chưa có dữ liệu
sẽ trả lỗi thiếu dữ liệu, không tạo nhiệt độ giả. Model mặc định là
`claude-haiku-5-5`; dùng `--model` hoặc biến `ANTHROPIC_MODEL` để chọn model
được tài khoản của bạn hỗ trợ. Key được đọc từ `ANTHROPIC_API_KEY` trong
file `.env` hoặc biến môi trường.

### Kiểm tra offline (không cần API key)

Từ thư mục gốc repo:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s 01-function-calling -p "test_*.py" -v
```

Test dùng phản hồi Claude giả lập với kiểu dữ liệu SDK thật để kiểm tra:
nhiều tool trong một lượt, nhiều vòng, lịch sử và ID, câu trả lời không cần
tool, tool/tham số sai, thành phố không có dữ liệu, phản hồi rỗng và giới hạn vòng.
Test offline không xác nhận kết nối API hay khả năng chọn tool của model thật.

Tham khảo: [Anthropic — Tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview).

## File

| File | Mô tả |
|---|---|
| `weather_function_calling.py` | Định nghĩa schema, thực thi tool, gọi model Claude, xử lý vòng lặp function calling |
| `test_weather_function_calling.py` | Kiểm tra luồng function calling offline bằng unittest |

---

## Function Calling là gì? Giải thích đơn giản

Hình dung bạn có một **trợ lý ảo** rất giỏi ngôn ngữ, nhưng **không biết gì về thế giới thật** — không biết thời tiết, không truy cập được database, không gọi được API.

Function Calling là cách bạn **dạy trợ lý ảo sử dụng công cụ**:

```
Không có Function Calling:                 Có Function Calling:

User: "Thời tiết HN?"                     User: "Thời tiết HN?"
       │                                         │
       ▼                                         ▼
   ┌────────┐                                ┌────────┐
   │ Model  │                                │ Model  │
   │        │                                │        │ ← biết có tool get_weather
   │ "Tôi   │                                │ "Hãy   │
   │ không  │                                │  gọi   │
   │ biết"  │                                │ get_   │
   │        │                                │ weather│
   └────────┘                                │("HN")  │
                                             └───┬────┘
   Model bó tay vì                               │
   không có dữ liệu                              ▼
                                             App chạy hàm
                                                  │
                                                  ▼
                                             ┌────────┐
                                             │ Model  │
                                             │ "HN:   │
                                             │ 29°C,  │
                                             │ mưa"   │
                                             └────────┘
```

**Điểm mấu chốt:** Model **KHÔNG chạy** hàm. Nó chỉ nói *"hãy gọi hàm X với tham số Y"*.

---

## Minh hoạ từng bước chi tiết

User hỏi: **"Thời tiết Hà Nội và Đà Nẵng hôm nay thế nào?"**

```
Bước 1 — App chuẩn bị "hộp công cụ" cho model
═══════════════════════════════════════════════

    App định nghĩa schema THỦ CÔNG:
    ┌────────────────────────────────────────┐
    │  Tool: get_weather                     │
    │  Mô tả: "Lấy thời tiết thành phố"      │
    │  Tham số:                              │
    │    city: string (bắt buộc)             │
    │                                        │
    │   Schema viết TAY - 15 dòng code       │
    │     phải khớp với hàm thật             │
    └────────────────────────────────────────┘

Bước 2 — Gửi prompt + schema cho model
═══════════════════════════════════════

    App ──────────────────────────────────────────▶ Claude
    │  "Thời tiết HN và ĐN?"                      │
    │  + schema get_weather                       │
    │                                             │
    │  Model hiểu: "À, có tool get_weather,       │
    │   tôi cần gọi nó 2 lần cho HN và ĐN"        │

Bước 3 — Model TRẢ VỀ yêu cầu gọi tool (không tự chạy!)
═════════════════════════════════════════════════════════

    Claude ──────────────────────────────────────▶ App
    │  tool_use blocks:                            │
    │    [                                         │
    │      get_weather(city="Hà Nội"),             │
    │      get_weather(city="Đà Nẵng")             │
    │    ]                                         │
    │                                              │
    │    Model CHỈ sinh JSON — không hề chạy       │

Bước 4 — App TỰ THI HÀNH hàm get_weather
═════════════════════════════════════════

    App nhận yêu cầu → CHẠY hàm Python:
    ┌──────────────────────────────────────────┐
    │  get_weather("Hà Nội")   → "29°C, mưa"   │ ← App chạy
    │  get_weather("Đà Nẵng")  → "30°C, mây"   │ ← App chạy
    └──────────────────────────────────────────┘

Bước 5 — Gửi kết quả lại cho model tổng hợp
════════════════════════════════════════════

    App ──────────────────────────────────────────▶ Claude
    │  Kết quả: HN 29°C mưa, ĐN 30°C mây         │
    │                                            │
    │  Claude: "Hà Nội 29°C, mưa nhẹ 🌧️          │
    │           nhớ mang ô nhé!                  │
    │           Đà Nẵng 30°C, nhiều mây 🌤️       │
    │           thời tiết dễ chịu!"              │
```

---

## Nhìn vào code thật

3 phần quan trọng trong `weather_function_calling.py`:

**Phần 1 — Schema viết tay** (model cần biết tool trông như thế nào):

```python
# App phải TỰ MÔ TẢ tool cho model — viết tay, dễ sai
TOOLS = [{
    "name": "get_weather",
    "description": "Lấy dữ liệu thời tiết mô phỏng của một thành phố",
    "input_schema": {
        "type": "object",
        "properties": {"city": {"type": "string"}},
        "required": ["city"],
        "additionalProperties": False,
    },
}]
```

**Phần 2 — Hàm thực thi** (app tự chạy khi model yêu cầu):

```python
# App phải CÓ hàm thật để chạy — model không chạy hàm này
def get_weather(city: str) -> str:
    return json.dumps({"city": city, "nhiệt_độ": "29°C", ...})
```

**Phần 3 — Vòng lặp** (nhận yêu cầu → chạy → trả lại):

```python
# Sau mỗi client.messages.create(...):
for block in resp.content:
    if block.type == "tool_use":
        result = execute_tool(block.name, block.input)  # ← APP chạy
        # Gửi tool_result chứa tool_use_id=block.id ở lượt user tiếp theo
```

---

## Luồng hoạt động

1. App định nghĩa `input_schema` với schema viết tay (tên, tham số, kiểu)
2. App gửi prompt + danh sách tool tới Claude
3. Model trả về `tool_use` — yêu cầu gọi `get_weather`
4. App **tự chạy** hàm `get_weather()` và đưa kết quả trả lại model
5. Model tổng hợp câu trả lời cuối cho user

## Nhược điểm

```
┌─────────────────────────────────────────────────────────────┐
│  ❌ Schema viết tay                                         │
│     tools=[{"name": ..., "input_schema": ...}]              │
│     → 15+ dòng boilerplate, dễ lệch với hàm thật            │
│                                                             │
│  ❌ Tool gắn chặt trong app                                 │
│     App A có get_weather → App B muốn dùng?                 │
│     → Copy schema + hàm sang App B                          │
│     → Sửa hàm ở A? Phải nhớ sửa cả B                        │
│                                                             │
│  ❌ Mỗi provider 1 format                                   │
│     Google: FunctionDeclaration(...)                        │
│     OpenAI: {"type": "function", "function": {...}}         │
│     Anthropic: {"name": ..., "input_schema": {...}}         │
│     → Đổi model = viết lại schema                           │
└─────────────────────────────────────────────────────────────┘
```

**MCP giải quyết tất cả các vấn đề trên** → xem [02-mcp-basics/](../02-mcp-basics/)

Bước tiếp theo: [02-mcp-basics/](../02-mcp-basics/) — tách tool ra MCP server độc lập.
