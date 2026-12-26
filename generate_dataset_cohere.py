import requests
import json
import time
import os

COHERE_API_KEY = os.getenv("COHERE_API_KEY")
COHERE_URL = "https://api.cohere.com/v2/chat"

def ask_cohere(prompt):
    try:
        headers = {"Authorization": f"Bearer {COHERE_API_KEY}", "Content-Type": "application/json"}
        body = {"model": "command-r-08-2024", "messages": [{"role": "user", "content": prompt}]}
        response = requests.post(COHERE_URL, json=body, headers=headers, timeout=60)  # changed 30 → 60
        response.raise_for_status()
        result = response.json()
        return result["message"]["content"][0]["text"]
    except Exception as e:
        return f"ERROR: {str(e)}"

def generate_all(description):
    outputs = {}

    print("  Generating ER Diagram...")
    outputs["er_diagram"] = ask_cohere(
        f"Generate a PlantUML ER diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Class Diagram...")
    outputs["class_diagram"] = ask_cohere(
        f"Generate a PlantUML class diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Sequence Diagram...")
    outputs["sequence_diagram"] = ask_cohere(
        f"Generate a PlantUML sequence diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Use Case Diagram...")
    outputs["usecase_diagram"] = ask_cohere(
        f"Generate a PlantUML use case diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Database Schema...")
    outputs["db_schema"] = ask_cohere(
        f"Generate a SQL database schema (CREATE TABLE statements) for: {description}. "
        f"Only output SQL code. No explanation."
    )
    time.sleep(5)

    print("  Generating Tech Stack...")
    outputs["tech_stack"] = ask_cohere(
        f"Recommend a simple tech stack for: {description}. "
        f"Output as JSON with keys: backend, frontend, database, auth, hosting. No explanation."
    )
    time.sleep(5)

    return outputs

with open("descriptions.txt", "r") as f:
    lines = f.readlines()

if os.path.exists("dataset/dataset_cohere.json"):
    with open("dataset/dataset_cohere.json", "r") as f:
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

    with open("dataset/dataset_cohere.json", "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"  Saved record {count}")

print("\nDone! Cohere dataset saved in dataset/dataset_cohere.json")