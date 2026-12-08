from dotenv import load_dotenv

from tools import search_places


load_dotenv()

result = search_places(
    "인사동 전통차 전문 찻집"
)

print(result)