import json
import logging
from urllib import error, request

from django.conf import settings

logger = logging.getLogger(__name__)


def _local_reply(message, role):
    """Provide useful development guidance when no external AI key is set."""
    normalized = message.lower()
    if 'attendance' in normalized:
        return 'Keep attendance above 75% where possible. Review missed topics with your teacher and make a short catch-up plan.'
    if 'marks' in normalized or 'grades' in normalized or 'result' in normalized:
        return 'Review your marks by subject, identify the lowest-scoring topic, and ask for targeted practice questions or feedback.'
    if 'predict' in normalized or 'model' in normalized:
        return 'Teachers can use the Predict page for the trained performance model. Predictions are guidance, not a substitute for teacher judgment.'
    if role == 'teacher':
        return 'I can help you plan revision, interpret class performance, draft feedback, or explain a subject topic. Tell me what you are working on.'
    return 'I can help with study planning, revision strategies, attendance, marks, or explaining a topic. Tell me what you are working on.'


def get_chatbot_reply(message, role):
    """Return an AI reply using an OpenAI-compatible endpoint when configured."""
    api_key = getattr(settings, 'AI_API_KEY', '')
    if not api_key:
        return _local_reply(message, role)

    payload = {
        'model': getattr(settings, 'AI_MODEL', 'gpt-4o-mini'),
        'temperature': 0.4,
        'messages': [
            {
                'role': 'system',
                'content': (
                    'You are a helpful education assistant in a student performance system. '
                    f'The current user is a {role}. Give concise, practical, age-appropriate guidance. '
                    'Do not invent student records, grades, or school policies.'
                ),
            },
            {'role': 'user', 'content': message},
        ],
    }
    endpoint = getattr(settings, 'AI_API_URL', 'https://api.openai.com/v1/chat/completions')
    http_request = request.Request(
        endpoint,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        method='POST',
    )

    try:
        with request.urlopen(http_request, timeout=30) as response:
            result = json.loads(response.read().decode('utf-8'))
        return result['choices'][0]['message']['content'].strip()
    except (error.URLError, error.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning('Chatbot provider request failed: %s', exc)
        return 'The AI service is temporarily unavailable. Please try again, or ask your teacher for help.'
