import requests
import json
import time
import os

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

def ask_groq(prompt):
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    body = {
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    response = requests.post(GROQ_URL, headers=headers, json=body)
    result = response.json()
    try:
        return result["choices"][0]["message"]["content"]
    except:
        return "ERROR"

def generate_all(description):
    outputs = {}

    print("  Generating ER Diagram...")
    outputs["er_diagram"] = ask_groq(
        f"Generate a PlantUML ER diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Class Diagram...")
    outputs["class_diagram"] = ask_groq(
        f"Generate a PlantUML class diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Sequence Diagram...")
    outputs["sequence_diagram"] = ask_groq(
        f"Generate a PlantUML sequence diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Use Case Diagram...")
    outputs["usecase_diagram"] = ask_groq(
        f"Generate a PlantUML use case diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Database Schema...")
    outputs["db_schema"] = ask_groq(
        f"Generate a SQL database schema (CREATE TABLE statements) for: {description}. "
        f"Only output SQL code. No explanation."
    )
    time.sleep(3)

    print("  Generating Tech Stack...")
    outputs["tech_stack"] = ask_groq(
        f"Recommend a simple tech stack for: {description}. "
        f"Output as JSON with keys: backend, frontend, database, auth, hosting. No explanation."
    )
    time.sleep(3)

    return outputs

# Read descriptions
with open("descriptions.txt", "r") as f:
    lines = f.readlines()

dataset = []

for line in lines:
    line = line.strip()
    if not line:
        continue

    if ". " in line:
        description = line.split(". ", 1)[1]
    else:
        description = line

    print(f"\nProcessing: {description}")

    record = {
        "id": len(dataset) + 1,
        "description": description,
    }

    outputs = generate_all(description)
    record.update(outputs)
    dataset.append(record)

    with open("dataset/dataset_groq.json", "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"  Saved record {record['id']}")

print("\nDone! Groq dataset saved in dataset/dataset_groq.json")