from datetime import datetime, timedelta
import base64
import os
import re

from pdf_parser import extract_text_from_pdf

from .ai_extractor import extract_assignments_ai
from .notion_service import send_to_notion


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

    if match:
        day = int(match.group(1))
        month_str = match.group(3)
        month_map = {
            "jan": 1, "january": 1,
            "feb": 2, "february": 2,
            "mar": 3, "march": 3,
            "apr": 4, "april": 4,
            "may": 5,
            "jun": 6, "june": 6,
            "jul": 7, "july": 7,
            "aug": 8, "august": 8,
            "sep": 9, "september": 9,
            "oct": 10, "october": 10,
            "nov": 11, "november": 11,
            "dec": 12, "december": 12,
        }

        month = month_map[month_str]
        year = datetime.now().year
        return datetime(year, month, day).strftime("%Y-%m-%d")

    return None


def extract_time(text):
    text = (text or "").lower()
    match = re.search(r"(\d{1,2}:\d{2})\s*(am|pm)", text)

    if match:
        time_str = match.group(1)
        am_pm = match.group(2)
        hour, minute = map(int, time_str.split(":"))

        if am_pm == "pm" and hour != 12:
            hour += 12
        if am_pm == "am" and hour == 12:
            hour = 0

        return f"{hour:02d}:{minute:02d}:00"

    return "18:00:00"


def process_pdf(filepath, email_body=""):
    pdf_text = extract_text_from_pdf(filepath)
    combined_text = (email_body or "") + "\n\n" + pdf_text
    assignments = extract_assignments_ai(combined_text)

    if not isinstance(assignments, list):
        assignments = []

    for assignment in assignments:
        email_date = parse_natural_date(email_body)

        if email_date:
            due_date = email_date
        else:
            pdf_date = parse_natural_date(pdf_text)
            if pdf_date:
                due_date = pdf_date
            else:
                relative_date = resolve_relative_dates(email_body)
                if not relative_date:
                    relative_date = resolve_relative_dates(pdf_text)

                if relative_date:
                    due_date = relative_date
                else:
                    due_date = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")

        time = extract_time(email_body)
        if not time:
            time = extract_time(pdf_text)

        assignment["due_date"] = due_date
        assignment["time"] = time

    return assignments


def process_email(service, msg):
    print("\nProcessing email...\n")

    msg_data = service.users().messages().get(
        userId="me",
        id=msg["id"],
        format="full",
    ).execute()

    payload = msg_data["payload"]
    headers = payload.get("headers", [])

    subject = "No Subject"
    for header in headers:
        if header.get("name") == "Subject":
            subject = header.get("value", "No Subject")
            break

    def decode(data):
        return base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")

    def extract_body_from_part(part):
        body_chunks = []
        mime = part.get("mimeType", "")
        data = part.get("body", {}).get("data")

        if data:
            decoded = decode(data)
            if mime == "text/plain":
                body_chunks.append(decoded)
            elif mime == "text/html":
                clean = re.sub(r"<[^>]+>", " ", decoded)
                clean = re.sub(r"\s+", " ", clean).strip()
                if clean:
                    body_chunks.append(clean)

        for child in part.get("parts", []):
            child_text = extract_body_from_part(child)
            if child_text:
                body_chunks.append(child_text)

        return "\n".join(chunk for chunk in body_chunks if chunk).strip()

    email_body = extract_body_from_part(payload)
    os.makedirs("downloads", exist_ok=True)

    for part in payload.get("parts", []):
        filename = part.get("filename")
        body = part.get("body", {})

        if filename and filename.lower().endswith(".pdf"):
            attachment_id = body.get("attachmentId")
            if attachment_id:
                print(f"Email: {subject}")
                print(f"Attachment: {filename}\n")

                attachment = service.users().messages().attachments().get(
                    userId="me",
                    messageId=msg["id"],
                    id=attachment_id,
                ).execute()

                file_data = base64.urlsafe_b64decode(attachment["data"])
                filepath = os.path.join("downloads", filename)

                with open(filepath, "wb") as file_obj:
                    file_obj.write(file_data)

                assignments = process_pdf(filepath, email_body)
                send_to_notion(assignments)
