def validate_compliance(row):
    violations = []

    if row["temperature"] > 100:
        violations.append("ISO: Temperature exceeds safe limit")
    if row["vibration_x"] > 0.5 or row["vibration_y"] > 0.5:
        violations.append("OSHA: Vibration exceeds safe limit")
    if row["lubrication_level"] < 50:
        violations.append("ISO: Low lubrication level")
    if row["hydraulic_pressure"] < 20:
        violations.append("ISO: Low hydraulic pressure")

    if violations:
        return {"status": "Violation", "messages": violations}
    else:
        return {"status": "Compliant", "messages": ["No violations detected"]}
