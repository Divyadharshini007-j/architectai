import requests
import json
import time
import os

TOGETHER_API_KEY = os.getenv("TOGETHER_API_KEY")
TOGETHER_URL = "https://api.together.xyz/v1/chat/completions"

def ask_together(prompt):
    headers = {
        "Authorization": f"Bearer {TOGETHER_API_KEY}",
        "Content-Type": "application/json"
    }
    body = {
        "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    try:
        response = requests.post(TOGETHER_URL, headers=headers, json=body)
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except:
        return "ERROR"

def generate_all(description):
    outputs = {}

    print("  Generating ER Diagram...")
    outputs["er_diagram"] = ask_together(
        f"Generate a PlantUML ER diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Class Diagram...")
    outputs["class_diagram"] = ask_together(
        f"Generate a PlantUML class diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Sequence Diagram...")
    outputs["sequence_diagram"] = ask_together(
        f"Generate a PlantUML sequence diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Use Case Diagram...")
    outputs["usecase_diagram"] = ask_together(
        f"Generate a PlantUML use case diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(5)

    print("  Generating Database Schema...")
    outputs["db_schema"] = ask_together(
        f"Generate a SQL database schema (CREATE TABLE statements) for: {description}. "
        f"Only output SQL code. No explanation."
    )
    time.sleep(5)

    print("  Generating Tech Stack...")
    outputs["tech_stack"] = ask_together(
        f"Recommend a simple tech stack for: {description}. "
        f"Output as JSON with keys: backend, frontend, database, auth, hosting. No explanation."
    )
    time.sleep(5)

    return outputs

with open("descriptions.txt", "r") as f:
    lines = f.readlines()

if os.path.exists("dataset/dataset_together.json"):
    with open("dataset/dataset_together.json", "r") as f:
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

    with open("dataset/dataset_together.json", "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"  Saved record {count}")

print("\nDone! Together AI dataset saved in dataset/dataset_together.json")