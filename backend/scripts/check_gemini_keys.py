"""Probe configured Gemini credentials without printing secrets or provider bodies."""
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings
from app.services.ai.client import get_gemini_clients


def probe(item):
    index, client = item
    try:
        response = client.chat.completions.create(
            model=settings.GEMINI_MODEL,
            messages=[{'role': 'user', 'content': 'Reply with OK.'}],
            max_tokens=64,
            timeout=30,
        )
        return f'Key {index}: accepted (model={response.model})'
    except Exception as exc:
        return f'Key {index}: {type(exc).__name__}, HTTP {getattr(exc, "status_code", "n/a")}'


if __name__ == '__main__':
    clients = get_gemini_clients()
    with ThreadPoolExecutor(max_workers=4) as executor:
        for result in executor.map(probe, enumerate(clients, start=1)):
            print(result)
