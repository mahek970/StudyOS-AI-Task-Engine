from app.gmail_service import get_messages
from app.processor import process_email
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def main():
    service, messages = get_messages()

    if not messages:
        logging.info("No new emails.")
        return

    for msg in messages:
        try:
            process_email(service, msg)

            # mark as read
            service.users().messages().modify(
                userId='me',
                id=msg['id'],
                body={'removeLabelIds': ['UNREAD']}
            ).execute()

        except Exception as e:
            logging.error(f"Error processing email: {e}")


if __name__ == "__main__":
    main()