import requests
import json
import time
import os

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent?key={GEMINI_API_KEY}"

def ask_gemini(prompt):
    body = {
        "contents": [
            {"parts": [{"text": prompt}]}
        ]
    }
    response = requests.post(GEMINI_URL, json=body)
    result = response.json()
    try:
        return result["candidates"][0]["content"]["parts"][0]["text"]
    except:
        return "ERROR"

def generate_all(description):
    outputs = {}

    print("  Generating ER Diagram...")
    outputs["er_diagram"] = ask_gemini(
        f"Generate a PlantUML ER diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Class Diagram...")
    outputs["class_diagram"] = ask_gemini(
        f"Generate a PlantUML class diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Sequence Diagram...")
    outputs["sequence_diagram"] = ask_gemini(
        f"Generate a PlantUML sequence diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Use Case Diagram...")
    outputs["usecase_diagram"] = ask_gemini(
        f"Generate a PlantUML use case diagram for: {description}. "
        f"Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."
    )
    time.sleep(3)

    print("  Generating Database Schema...")
    outputs["db_schema"] = ask_gemini(
        f"Generate a SQL database schema (CREATE TABLE statements) for: {description}. "
        f"Only output SQL code. No explanation."
    )
    time.sleep(3)

    print("  Generating Tech Stack...")
    outputs["tech_stack"] = ask_gemini(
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

    # Remove the number at the start like "1. "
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

    # Save after every description so you don't lose progress
    with open("dataset/dataset.json", "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"  Saved record {record['id']}")

print("\nDone! Your dataset is saved in dataset/dataset.json")