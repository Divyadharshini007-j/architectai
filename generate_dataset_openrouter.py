import requests
import json
import time
import os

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

with open("descriptions.txt", "r") as f:
    lines = f.readlines()

if os.path.exists("dataset/dataset_openrouter.json"):
    with open("dataset/dataset_openrouter.json", "r") as f:
        dataset = json.load(f)
    print(f"Resuming from record {len(dataset) + 1}")
else:
    dataset = []

already_done = len(dataset)
count = 0

for line in lines:
    count += 1
    if count <= already_done:
        continue

    line = line.strip()
    if not line:
        continue

    if ". " in line:
        description = line.split(". ", 1)[1]
    else:
        description = line

    print(f"\nProcessing record {count}: {description}")

    record = {
        "id": count,
        "description": description,
    }

    outputs = generate_all(description)
    record.update(outputs)
    dataset.append(record)

    with open("dataset/dataset_openrouter.json", "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"  Saved record {count}")

print("\nDone! OpenRouter dataset saved in dataset/dataset_openrouter.json")