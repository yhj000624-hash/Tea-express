from validation import validate_criteria, validate_evaluation_values, CRITERIA

# Test 1: 모든 기준이 있는 경우
result1 = validate_criteria(CRITERIA)
print("Test 1:", result1)

# Test 2: 하나가 빠진 경우
result2 = validate_criteria(CRITERIA[:-1])
print("Test 2:", result2)

# Test 3: 하나가 중복된 경우
result3 = validate_criteria(CRITERIA + ["rest"])
print("Test 3:", result3)


# Test 4: valid evaluation values
evaluations1 = [
    {
        "criterion": "tea_walk",
        "status": "supported",
        "evidence_strength": "strong"
    },
    {
        "criterion": "rest",
        "status": "unknown",
        "evidence_strength": "none"
    }
]

print("Test 4:", validate_evaluation_values(evaluations1))


# Test 5: invalid evaluation values
evaluations2 = [
    {
        "criterion": "tea_walk",
        "status": "supported",
        "evidence_strength": "weak"
    },
    {
        "criterion": "rest",
        "status": "unknown",
        
        "evidence_strength": "strong"
    }
]

print("Test 5:", validate_evaluation_values(evaluations2))
