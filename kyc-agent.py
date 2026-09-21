import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

key = os.getenv("GEMINI_API_KEY")

print("KEY FOUND:", bool(key))
print("KEY LENGTH:", len(key) if key else 0)

client = genai.Client(api_key=key)

response = client.models.generate_content(
    model="gemini-3.5-flash",
    contents="Say hello in one sentence."
)

print(response.text)