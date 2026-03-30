from googleapiclient.discovery import build
from .auth import authenticate_gmail
from config import GMAIL_QUERY, MAX_RESULTS

def get_messages():
    creds = authenticate_gmail()
    service = build('gmail', 'v1', credentials=creds)

    results = service.users().messages().list(
        userId='me',
        q=GMAIL_QUERY,
        maxResults=MAX_RESULTS
    ).execute()

    return service, results.get('messages', [])