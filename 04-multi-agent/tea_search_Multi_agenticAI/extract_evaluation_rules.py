
from pathlib import Path

BASE_DIR = Path(__file__).parent

source = (BASE_DIR / "Principle.txt").read_text(
    encoding="utf-8"
)


def extract_section(start, end):
    start_index = source.index(start)
    end_index = source.index(end, start_index)

    return source[start_index:end_index].strip()


sections = [
    extract_section(
        "## 4. Evaluation Criteria",
        "## 7. Follow-up Investigation",
    ),
    extract_section(
        "## 11. Evidence Linking Rules",
        "## 12. Self-Review Before Final Curation",
    ),
    extract_section(
        "## 13. Evaluation Completeness Check",
        "## 14. Structured Final Output",
    ),
]

output = "\n\n\n".join(sections) + "\n"

destination = BASE_DIR / "principles" / "evaluation_criteria.txt"

destination.write_text(
    output,
    encoding="utf-8",
)

print("Evaluation criteria extracted successfully.")
print("Output:", destination)
print("Characters:", len(output))
