"""Logic Python thuần: không import MCP, không cần model hay API key."""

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
