
import os
import json
import requests

from dotenv import load_dotenv

load_dotenv()


class IntentClassifier:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "qwen/qwen3.8-27b"

        if not self.api_key:
            raise ValueError("GROQ_API_KEY is missing")

    def classify(self, message):
        prompt = f"""
You are the intent router for RunBook AI, an AI SRE assistant.

Classify the user's message into exactly one category:

1. incident:
   The user reports an actual or suspected failure, outage, alert,
   abnormal system behaviour, service degradation, or operational issue.
   They may describe symptoms without using technical keywords.

2. technical_question:
   The user asks for an explanation, definition, comparison, or
   technical guidance without reporting a current incident.

3. clarification:
   The message is too vague, unrelated to software/IT operations,
   or lacks enough context to determine the intent.

Important:
- "What is a database connection pool?" is technical_question.
- "Our database connection pool is exhausted and API requests fail"
  is incident.
- "The text is not good" is clarification unless context establishes
  that this is a software incident.
- Do not invent a service, root cause, metrics, or incident.
- Do not claim to inspect or change a real system.
- If technical_question, answer the question clearly and concisely.
- If clarification, ask one or two useful questions.
- If incident, preserve the user's original meaning in incident_description.

Return ONLY valid JSON in this exact structure:
{{
  "intent": "incident",
  "incident_description": "A concise description, or empty string",
  "answer": "Answer for a technical question, or empty string",
  "clarification": "Clarifying question, or empty string"
}}

USER MESSAGE:
{message}
"""

        response = requests.post(
            self.url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": self.model,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 450,
                "response_format": {"type": "json_object"}
            },
            timeout=45
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"Intent classification failed ({response.status_code}): "
                f"{response.text[:500]}"
            )

        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)

        allowed = {"incident", "technical_question", "clarification"}
        intent = result.get("intent")

        if intent not in allowed:
            raise ValueError("Classifier returned an invalid intent.")

        return {
            "intent": intent,
            "incident_description": str(
                result.get("incident_description", "")
            ).strip(),
            "answer": str(result.get("answer", "")).strip(),
            "clarification": str(
                result.get("clarification", "")
            ).strip()
        }
