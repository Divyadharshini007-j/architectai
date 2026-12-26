import json
import os
import csv

# Load all datasets
datasets = {
    "Gemini": "dataset/dataset.json",
    "Groq_Llama": "dataset/dataset_groq.json",
    "Mistral": "dataset/dataset_mistral.json",
    "Cohere": "dataset/dataset_cohere.json",
    "OpenRouter": "dataset/dataset_openrouter.json"
}

output_types = [
    "er_diagram",
    "class_diagram",
    "sequence_diagram",
    "usecase_diagram",
    "db_schema",
    "tech_stack"
]

def check_plantuml(text):
    if not text or text == "ERROR":
        return False
    cleaned = text.strip()
    return "@startuml" in cleaned and "@enduml" in cleaned

def check_sql(text):
    if not text or text == "ERROR":
        return False
    cleaned = text.upper()
    return "CREATE TABLE" in cleaned

def check_techstack(text):
    if not text or text == "ERROR":
        return False
    keywords = ["backend", "frontend", "database"]
    cleaned = text.lower()
    return all(k in cleaned for k in keywords)

def check_output(output_type, text):
    if output_type in ["er_diagram", "class_diagram", "sequence_diagram", "usecase_diagram"]:
        return check_plantuml(text)
    elif output_type == "db_schema":
        return check_sql(text)
    elif output_type == "tech_stack":
        return check_techstack(text)
    return False

# Results storage
results = {}

for llm_name, filepath in datasets.items():
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        continue

    with open(filepath, "r") as f:
        data = json.load(f)

    results[llm_name] = {}
    for output_type in output_types:
        passed = 0
        total = len(data)
        for record in data:
            text = record.get(output_type, "ERROR")
            if check_output(output_type, text):
                passed += 1
        results[llm_name][output_type] = {
            "passed": passed,
            "total": total,
            "percentage": round((passed / total) * 100, 1)
        }

# Print comparison table
print("\n" + "="*80)
print("COMPARISON TABLE — Pass Count / Total (Pass %)")
print("="*80)

header = f"{'Output Type':<20}"
for llm in results:
    header += f"{llm:<20}"
print(header)
print("-"*80)

for output_type in output_types:
    row = f"{output_type:<20}"
    for llm in results:
        r = results[llm][output_type]
        cell = f"{r['passed']}/{r['total']} ({r['percentage']}%)"
        row += f"{cell:<20}"
    print(row)

print("="*80)

# Overall score per LLM
print("\nOVERALL SCORE PER LLM:")
print("-"*40)
for llm in results:
    total_passed = sum(results[llm][o]["passed"] for o in output_types)
    total_possible = sum(results[llm][o]["total"] for o in output_types)
    overall = round((total_passed / total_possible) * 100, 1)
    print(f"{llm:<20} → {total_passed}/{total_possible} ({overall}%)")

# Save to CSV
csv_file = "comparison_results.csv"
with open(csv_file, "w", newline="") as f:
    writer = csv.writer(f)

    # Header
    header_row = ["Output Type"] + list(results.keys())
    writer.writerow(header_row)

    # Data rows
    for output_type in output_types:
        row = [output_type]
        for llm in results:
            r = results[llm][output_type]
            row.append(f"{r['passed']}/{r['total']} ({r['percentage']}%)")
        writer.writerow(row)

    # Overall row
    overall_row = ["OVERALL"]
    for llm in results:
        total_passed = sum(results[llm][o]["passed"] for o in output_types)
        total_possible = sum(results[llm][o]["total"] for o in output_types)
        overall = round((total_passed / total_possible) * 100, 1)
        overall_row.append(f"{total_passed}/{total_possible} ({overall}%)")
    writer.writerow(overall_row)

print(f"\nResults saved to {csv_file}")
print("Use this table in your research paper!")