import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def generate_briefing(today_tasks, upcoming_tasks, overdue_tasks):
    prompt = f"""
You are an AI academic assistant.

Generate a clean morning briefing.

STRICT RULES:
- Separate sections clearly:
    1. Overdue Tasks
    2. Due Today
    3. Upcoming Tasks
- Do NOT mix categories
- Keep it concise and motivating
- Do NOT repeat tasks
- Ignore empty sections

DATA:

TODAY:
{today_tasks}

UPCOMING:
{upcoming_tasks}

OVERDUE:
{overdue_tasks}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a productivity assistant."},
            {"role": "user", "content": prompt},
        ],
    )

    return response.choices[0].message.content
