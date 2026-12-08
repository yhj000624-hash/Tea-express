import json
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

from .agent import read_page


def main():
    url = "https://www.diningcode.com/profile.php?rid=3F5Z7y9182f0"
    result = read_page(url)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output_path = BASE_DIR / f"page_result_{run_id}.json"

    output_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("조회 상태:", result["status"])
    print("저장 위치:", output_path)

    if result["status"] == "success":
        print("본문 글자 수:", len(result["content"]))
        print("본문 앞부분:", result["content"][:500])
    else:
        print("실패 이유:", result["error"])


if __name__ == "__main__":
    main()