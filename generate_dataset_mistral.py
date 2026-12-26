import requests
import json
import time
import os

MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"

def ask_mistral(prompt):
    headers = {
        "Authorization": f"Bearer {MISTRAL_API_KEY}",
        "Content-Type": "application/json"
    }
    body = {
        "model": "mistral-small-latest",
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    try:
        response = requests.post(MISTRAL_URL, headers=headers, json=body)
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except:
        return "ERROR"

def generate_all(description):
    outputs = {}

    print("  Generating ER Diagram...")
    outputs["er_diagram"] = ask_mistral(
        f"Generate a PlantUML ER diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Class Diagram...")
    outputs["class_diagram"] = ask_mistral(
        f"Generate a PlantUML class diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Sequence Diagram...")
    outputs["sequence_diagram"] = ask_mistral(
        f"Generate a PlantUML sequence diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Use Case Diagram...")
    outputs["usecase_diagram"] = ask_mistral(
        f"Generate a PlantUML use case diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Database Schema...")
    outputs["db_schema"] = ask_mistral(
        f"Generate a SQL database schema (CREATE TABLE statements) for: {description}. "
        f"Only output SQL code. No explanation."
    )
    time.sleep(5)

    print("  Generating Tech Stack...")
    outputs["tech_stack"] = ask_mistral(
        f"Recommend a simple tech stack for: {description}. "
        f"Output as JSON with keys: backend, frontend, database, auth, hosting. No explanation."
    )
    time.sleep(5)

    return outputs

# Read descriptions
with open("descriptions.txt", "r") as f:
    lines = f.readlines()

# Load existing progress
if os.path.exists("dataset/dataset_mistral.json"):
    with open("dataset/dataset_mistral.json", "r") as f:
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

    with open("dataset/dataset_mistral.json", "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"  Saved record {count}")

print("\nDone! Mistral dataset saved in dataset/dataset_mistral.json")