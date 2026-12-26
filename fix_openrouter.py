import requests
import json
import time

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

def ask_openrouter(prompt):
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    body = {
        "model": "openai/gpt-oss-20b:free",
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    try:
        response = requests.post(OPENROUTER_URL, headers=headers, json=body)
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except:
        return "ERROR"

def generate_all(description):
    outputs = {}

    print("  Generating ER Diagram...")
    outputs["er_diagram"] = ask_openrouter(
        f"Generate a PlantUML ER diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Class Diagram...")
    outputs["class_diagram"] = ask_openrouter(
        f"Generate a PlantUML class diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Sequence Diagram...")
    outputs["sequence_diagram"] = ask_openrouter(
        f"Generate a PlantUML sequence diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Use Case Diagram...")
    outputs["usecase_diagram"] = ask_openrouter(
        f"Generate a PlantUML use case diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Database Schema...")
    outputs["db_schema"] = ask_openrouter(
        f"Generate a SQL database schema (CREATE TABLE statements) for: {description}. "
        f"Only output SQL code. No explanation."
    )
    time.sleep(5)

    print("  Generating Tech Stack...")
    outputs["tech_stack"] = ask_openrouter(
        f"Recommend a simple tech stack for: {description}. "
        f"Output as JSON with keys: backend, frontend, database, auth, hosting. No explanation."
    )
    time.sleep(5)

    return outputs

# Load existing dataset
with open("dataset/dataset_openrouter.json", "r") as f:
    dataset = json.load(f)

# Find and fix ERROR records
for i, record in enumerate(dataset):
    has_error = any(v == "ERROR" for v in [
        record.get("er_diagram"),
        record.get("class_diagram"),
        record.get("sequence_diagram"),
        record.get("usecase_diagram"),
        record.get("db_schema"),
        record.get("tech_stack")
    ])

    if has_error:
        print(f"\nFixing record {record['id']}: {record['description']}")
        outputs = generate_all(record['description'])

        # Only update ERROR fields
        for key in outputs:
            if record.get(key) == "ERROR":
                record[key] = outputs[key]

        dataset[i] = record

        # Save after each fix
        with open("dataset/dataset_openrouter.json", "w") as f:
            json.dump(dataset, f, indent=2)

        print(f"  Fixed record {record['id']}")

print("\nDone! All ERROR records fixed.")