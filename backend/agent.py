
import os
import base64
import requests

from dotenv import load_dotenv
from .memory import Hindsight

load_dotenv()


class IncidentResponseAgent:

    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "qwen/qwen3.8-27b"
        self.memory = Hindsight()

        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY is missing")

    def handle_incident(
        self,
        incident_description,
        image_inputs=None,
        log_texts=None
    ):
        print("\n[Agent] Analyzing incident:", incident_description)

        image_inputs = image_inputs or []
        log_texts = log_texts or []

        try:
            # 1. Normalize input
            description = (incident_description or "").strip()

            evidence_text = "\n\n".join(
                f"Log evidence {index + 1}:\n{log}"
                for index, log in enumerate(log_texts)
            )

            # 2. Reject completely empty submissions
            if not description and not evidence_text and not image_inputs:
                return (
                    "## More information required\n\n"
                    "Please provide the affected application or service, "
                    "describe the problem, and include any error messages."
                )

            # 3. STRICT TRIAGE BEFORE MEMORY OR AI
            combined_input = (
                description + "\n" + evidence_text
            ).lower()

            incident_indicators = [
                "error", "exception", "failed", "failure",
                "crash", "crashed", "down", "unavailable",
                "timeout", "timed out", "503", "500", "502",
                "outage", "database", "connection refused",
                "connection pool", "high cpu", "high memory",
                "latency", "deployment", "server", "api",
                "service", "network", "disk", "incident",
                "alert", "warning", "traceback", "bug",
                "not responding", "unreachable", "deadlock",
                "permission denied", "refused", "exception"
            ]

            has_technical_evidence = any(
                term in combined_input
                for term in incident_indicators
            )

            # Text-only vague feedback must never reach Groq or Hindsight.
            if not has_technical_evidence and not image_inputs:
                print("[Agent] Input rejected by strict triage.")

                return (
                    "## More information required\n\n"
                    "I cannot identify a technical incident from "
                    "your description yet.\n\n"
                    "Please provide:\n"
                    "- **Affected application:** Which application or service?\n"
                    "- **Observed problem:** What exactly is happening?\n"
                    "- **Error evidence:** Any error message, log, or screenshot?\n\n"
                    "Once you provide these details, I can investigate "
                    "and generate an incident response plan."
                )

            # 4. Retrieve relevant historical memory only after triage
            past_memories = []

            try:
                recalled = self.memory.recall(
                    query=description or evidence_text,
                    limit=3,
                    tags=["incident_evidence", "resolution"]
                )

                if hasattr(recalled, "results"):
                    past_memories = [
                        item.text
                        for item in recalled.results
                        if getattr(item, "text", None)
                    ]

            except Exception as error:
                print("[Agent] Memory recall warning:", error)

            # 5. Build analysis prompt
            prompt = f"""
You are RunBook AI, a professional incident response assistant.

Analyze only the technical evidence supplied by the user.

INCIDENT DESCRIPTION:
{description or "No description provided."}

UPLOADED LOG EVIDENCE:
{evidence_text if evidence_text else "No logs uploaded."}

HISTORICAL INCIDENT EVIDENCE:
{past_memories if past_memories else "No relevant historical evidence."}

IMAGE INSTRUCTIONS:
Analyze attached images for actual technical errors, alerts,
service names, timestamps and metrics.
Do not invent information that is not visible.

MANDATORY RULES:

1. Separate confirmed facts from hypotheses.
2. Never invent services, logs, metrics or root causes.
3. If the root cause is unknown, explicitly state UNKNOWN.
4. Historical incidents are context, not proof.
5. Do not claim that commands have been executed.
6. Prefer read-only investigation.
7. Require human approval for production changes.
8. Do not recommend destructive commands.
9. Do not invent configuration values.
10. Do not recommend increasing resource limits without evidence.
11. Clearly explain missing information.
12. Never present an unverified hypothesis as a confirmed diagnosis.

OUTPUT EXACTLY THESE SIX SECTIONS:

## 1. Summary and impact
Describe the incident and known impact.

## 2. Confirmed evidence
List facts from the actual description, logs and images.

## 3. Root cause and hypotheses
State confirmed root cause or UNKNOWN.
Separate possible explanations from confirmed facts.

## 4. Immediate investigation
Suggest safe, read-only checks and explain their purpose.

## 5. Mitigation and permanent fix
Give evidence-based recommendations.
Mention risks and human approval requirements.

## 6. Verification and missing evidence
Explain how recovery should be verified and what information is missing.

STYLE:
- Professional, concise and readable.
- Use plain English.
- Avoid generic commands unrelated to the evidence.
- Avoid repeating the same warning.
- Maximum 650 tokens.
"""

            # 6. Construct multimodal message
            content = [
                {
                    "type": "text",
                    "text": prompt
                }
            ]

            for mime_type, image_bytes in image_inputs:
                encoded_image = base64.b64encode(
                    image_bytes
                ).decode("utf-8")

                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": (
                            f"data:{mime_type};base64,"
                            f"{encoded_image}"
                        )
                    }
                })

            message_content = content if image_inputs else prompt

            # 7. Groq API request
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json"
            }

            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": message_content
                    }
                ],
                "temperature": 0.2,
                "max_tokens": 750
            }

            response = requests.post(
                self.groq_url,
                json=payload,
                headers=headers,
                timeout=90
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"Groq API error {response.status_code}: "
                    f"{response.text[:1000]}"
                )

            result = response.json()

            remediation_plan = (
                result["choices"][0]["message"]["content"]
            )

            if not remediation_plan or not remediation_plan.strip():
                raise RuntimeError("Groq returned an empty response.")

            # 8. Store original evidence only.
            # Never store AI-generated conclusions as facts.
            original_evidence = (
                f"Incident description: {description}\n"
                f"Original log evidence: {evidence_text}"
            )

            try:
                self.memory.retain(
                    text=original_evidence,
                    metadata={"record_type": "incident_evidence"},
                    tags=["incident_evidence"]
                )
            except Exception as error:
                print("[Agent] Memory retain warning:", error)

            print("\n[Agent] Remediation plan generated.")

            return remediation_plan

        finally:
            self.memory.close()


if __name__ == "__main__":
    agent = IncidentResponseAgent()

    try:
        print(
            agent.handle_incident(
                "High CPU utilization spike detected on production server."
            )
        )
    finally:
        pass
