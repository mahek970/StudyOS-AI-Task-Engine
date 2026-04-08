from datetime import datetime, timedelta
import base64
import os
import re

from .ai_extractor import extract_assignments_ai
from .notion_service import send_to_notion
from pdf_parser import extract_text_from_pdf


def decode_base64url(data):
    if not data:
        return ""

    padded = data + "=" * (-len(data) % 4)
    decoded = base64.urlsafe_b64decode(padded)
    return decoded.decode("utf-8", errors="replace")


def html_to_text(text):
    clean = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", clean).strip()


def iter_message_parts(part):
    yield part

    for child in part.get("parts", []) or []:
        yield from iter_message_parts(child)


def resolve_relative_dates(text):
    text = (text or "").lower()
    today = datetime.now()

    days_map = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    }

    for day_name, day_num in days_map.items():
        if day_name in text:
            today_num = today.weekday()
            diff = (day_num - today_num + 7) % 7
            if diff == 0:
                diff = 7

            target_date = today + timedelta(days=diff)
            return target_date.strftime("%Y-%m-%d")

    return None


def parse_natural_date(text):
    text = (text or "").lower()

    match = re.search(
        r"(\d{1,2})(st|nd|rd|th)?\s+"
        r"(jan|january|feb|february|mar|march|apr|april|may|jun|june|"
        r"jul|july|aug|august|sep|september|oct|october|nov|november|dec|december)",
        text,
    )

    if not match:
        return None

    day = int(match.group(1))
    month_str = match.group(3)

    month_map = {
        "jan": 1,
        "january": 1,
        "feb": 2,
        "february": 2,
        "mar": 3,
        "march": 3,
        "apr": 4,
        "april": 4,
        "may": 5,
        "jun": 6,
        "june": 6,
        "jul": 7,
        "july": 7,
        "aug": 8,
        "august": 8,
        "sep": 9,
        "september": 9,
        "oct": 10,
        "october": 10,
        "nov": 11,
        "november": 11,
        "dec": 12,
        "december": 12,
    }

    try:
        return datetime(datetime.now().year, month_map[month_str], day).strftime("%Y-%m-%d")
    except ValueError:
        return None


def extract_time(text):
    text = (text or "").lower()
    match = re.search(r"(\d{1,2}:\d{2})\s*(am|pm)", text)

    if not match:
        return None

    time_str = match.group(1)
    am_pm = match.group(2)
    hour, minute = map(int, time_str.split(":"))

    if am_pm == "pm" and hour != 12:
        hour += 12
    if am_pm == "am" and hour == 12:
        hour = 0

    return f"{hour:02d}:{minute:02d}:00"


def process_pdf(filepath, email_body=""):
    pdf_text = extract_text_from_pdf(filepath)
    combined_text = (email_body or "") + "\n\n" + pdf_text
    assignments = extract_assignments_ai(combined_text)

    if not isinstance(assignments, list):
        assignments = []

    for assignment in assignments:
        if not isinstance(assignment, dict):
            continue

        email_date = parse_natural_date(email_body)
        if email_date:
            due_date = email_date
        else:
            pdf_date = parse_natural_date(pdf_text)
            if pdf_date:
                due_date = pdf_date
            else:
                relative_date = resolve_relative_dates(email_body) or resolve_relative_dates(pdf_text)
                if relative_date:
                    due_date = relative_date
                else:
                    due_date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")

        time = extract_time(email_body) or extract_time(pdf_text) or "18:00:00"
        assignment["due_date"] = due_date
        assignment["time"] = time

    return assignments


def summarize_assignment(assignment):
    title = assignment.get("title", "Untitled Task")
    due_date = assignment.get("due_date", "Unknown date")
    time = assignment.get("time", "18:00:00")
    subject = assignment.get("subject", "General")
    return f"{title} | {subject} | {due_date} {time}"


def extract_email_body(payload, all_parts):
    plain_text = ""
    html_text = ""

    if payload.get("body", {}).get("data") and not payload.get("parts"):
        return decode_base64url(payload["body"]["data"])

    for part in all_parts:
        mime_type = part.get("mimeType")
        body_data = part.get("body", {}).get("data")
        if not body_data:
            continue

        decoded = decode_base64url(body_data)
        if mime_type == "text/plain" and not plain_text:
            plain_text = decoded.strip()
        elif mime_type == "text/html" and not html_text:
            html_text = html_to_text(decoded)

        if plain_text:
            break

    return plain_text or html_text


def process_email(service, msg):
    msg_data = service.users().messages().get(userId="me", id=msg["id"]).execute()

    payload = msg_data["payload"]
    headers = payload.get("headers", [])
    all_parts = list(iter_message_parts(payload))

    subject = "No Subject"

    for header in headers:
        if header.get("name") == "Subject":
            subject = header.get("value", "No Subject")
            break

    email_body = extract_email_body(payload, all_parts)

    os.makedirs("downloads", exist_ok=True)

    if "parts" in payload:
        for part in all_parts:
            filename = part.get("filename")
            body = part.get("body", {})

            if filename and filename.lower().endswith(".pdf"):
                attachment_id = body.get("attachmentId")
                if not attachment_id:
                    continue

                attachment = service.users().messages().attachments().get(
                    userId="me",
                    messageId=msg["id"],
                    id=attachment_id,
                ).execute()

                file_data = base64.urlsafe_b64decode(
                    attachment["data"] + "=" * (-len(attachment["data"]) % 4)
                )
                filepath = os.path.join("downloads", filename)

                with open(filepath, "wb") as file_obj:
                    file_obj.write(file_data)

                assignments = process_pdf(filepath, email_body)

                for assignment in assignments:
                    if isinstance(assignment, dict) and subject and not assignment.get("subject"):
                        assignment["subject"] = subject

                print(f"\nEmail: {subject}")
                print(f"Attachment: {filename}")
                print(f"Tasks found: {len(assignments)}")
                for assignment in assignments:
                    if isinstance(assignment, dict):
                        print(f"- {summarize_assignment(assignment)}")

                send_to_notion(assignments)
                return len(assignments)

    return 0
