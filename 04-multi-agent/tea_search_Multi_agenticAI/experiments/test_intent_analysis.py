from intent_analysis import (
    SearchIntent,
    validate_search_intent,
)


intent = SearchIntent(
    location="Seoul",
    activities=["korean_tea_learning"],
    atmosphere=["peaceful"],
    companions=["friend"],
    preferences=["English-speaking staff"],
)

result = intent.to_dict()

errors = validate_search_intent(result)

assert errors == [], errors
assert result["location"] == "Seoul"
assert "peaceful" in result["atmosphere"]

print("[PASS] SearchIntent structure")
print("[PASS] Intent validation")
print("[INTENT RESULT]", result)