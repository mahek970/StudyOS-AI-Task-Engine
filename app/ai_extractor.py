import json
import os
import re
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def extract_assignments_ai(text):
    text = text[:4000]
    today = datetime.now().strftime("%Y-%m-%d")

    prompt = f"""
Today's date is: {today}

Extract academic assignments from the following text.

IMPORTANT:
- Use BOTH email text and PDF content
- If multiple questions belong to ONE assignment, GROUP them into ONE task
- Convert relative dates like:
  "today", "tomorrow", "this Friday", "next Monday"
  into exact YYYY-MM-DD format using today's date
- Always try to find a due date if present

Return ONLY JSON list:
[
  {{
    "title": "...",
    "due_date": "YYYY-MM-DD or null",
    "subject": "...",
    "description": "Full assignment content"
  }}
]

TEXT:
{text}
"""

    try:
        response = client.chat.completions.create(
            model="gpt-5-mini",
            messages=[
                {"role": "system", "content": "Return ONLY valid JSON."},
                {"role": "user", "content": prompt},
            ],
        )

        content = response.choices[0].message.content

        if not content:
            return []

        content = content.strip()
        content = re.sub(r"```(?:json)?", "", content)
        content = content.replace("```", "").strip()

        match = re.search(r"\[.*\]", content, re.DOTALL)
        if not match:
            print("AI extraction failed: no JSON array found")
            return []

        json_text = match.group(0)
        data = json.loads(json_text)

        if isinstance(data, dict):
            data = [data]

        return data

    except Exception as error:
        print(f"AI extraction failed: {error}")
        return []
