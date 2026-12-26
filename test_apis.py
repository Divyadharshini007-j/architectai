import requests

# API Keys
import os
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
COHERE_API_KEY = os.getenv("COHERE_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

TEST_PROMPT = "Generate a PlantUML ER diagram for a hospital system with doctors and patients. Only output PlantUML code. Start with @startuml and end with @enduml. No explanation."

# Test 1 — Gemini
print("\n=== Testing Gemini ===")
try:
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent?key={GEMINI_API_KEY}",
        json={"contents": [{"parts": [{"text": TEST_PROMPT}]}]}
    )
    result = r.json()
    text = result["candidates"][0]["content"]["parts"][0]["text"]
    print("✅ Gemini PASS")
    print(text[:100])
except Exception as e:
    print(f"❌ Gemini FAIL: {e}")

# Test 2 — Groq Llama
print("\n=== Testing Groq Llama ===")
try:
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
        json={"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": TEST_PROMPT}]}
    )
    result = r.json()
    text = result["choices"][0]["message"]["content"]
    print("✅ Groq Llama PASS")
    print(text[:100])
except Exception as e:
    print(f"❌ Groq Llama FAIL: {e}")

# Test 3 — Mistral
print("\n=== Testing Mistral ===")
try:
    r = requests.post(
        "https://api.mistral.ai/v1/chat/completions",
        headers={"Authorization": f"Bearer {MISTRAL_API_KEY}", "Content-Type": "application/json"},
        json={"model": "mistral-small-latest", "messages": [{"role": "user", "content": TEST_PROMPT}]}
    )
    result = r.json()
    text = result["choices"][0]["message"]["content"]
    print("✅ Mistral PASS")
    print(text[:100])
except Exception as e:
    print(f"❌ Mistral FAIL: {e}")

# Test 4 — Cohere
print("\n=== Testing Cohere ===")
try:
    r = requests.post(
        "https://api.cohere.com/v2/chat",
        headers={"Authorization": f"Bearer {COHERE_API_KEY}", "Content-Type": "application/json"},
        json={"model": "command-r-08-2024", "messages": [{"role": "user", "content": TEST_PROMPT}]}
    )
    result = r.json()
    content = result["message"]["content"]
    if isinstance(content, list):
        text = content[0]["text"]
    else:
        text = content
    print("✅ Cohere PASS")
    print(text[:100])
except Exception as e:
    print(f"❌ Cohere FAIL: {e}")

# Test 5 — OpenRouter
print("\n=== Testing OpenRouter ===")
try:
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"},
        json={"model": "openai/gpt-oss-20b:free", "messages": [{"role": "user", "content": TEST_PROMPT}]}
    )
    result = r.json()
    text = result["choices"][0]["message"]["content"]
    print("✅ OpenRouter PASS")
    print(text[:100])
except Exception as e:
    print(f"❌ OpenRouter FAIL: {e}")

print("\n=== All Tests Done ===")