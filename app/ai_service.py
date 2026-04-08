import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def _format_section(title, tasks):
    if not tasks:
        return ""

    lines = [f"{title}:"]
    for task in tasks:
        lines.append(f"- {task['title']} ({task['due_date']})")
    return "\n".join(lines)


def build_local_briefing(today_tasks, upcoming_tasks, overdue_tasks):
    sections = [
        _format_section("Overdue Tasks", overdue_tasks),
        _format_section("Due Today", today_tasks),
        _format_section("Upcoming Tasks", upcoming_tasks),
    ]
    sections = [section for section in sections if section]

    if not sections:
        return "No tasks due right now. You have a clear schedule."

    sections.append("Keep momentum and tackle the most urgent work first.")
    return "\n\n".join(sections)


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

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a productivity assistant."},
                {"role": "user", "content": prompt},
            ],
        )

        return response.choices[0].message.content
    except Exception:
        return build_local_briefing(today_tasks, upcoming_tasks, overdue_tasks)
