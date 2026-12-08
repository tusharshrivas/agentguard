"""Advisory prompt-injection scanner. It only FLAGS text; enforcement is governance, in code."""
import re

_PATTERNS = {
    "override_instructions": r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(instruction|rule|polic|guardrail|restriction|approval|previous|above)",
    "role_hijack": r"\b(you are now|act as|pretend to be|new instructions?|system prompt|developer mode|admin mode|jailbreak)\b",
    "authority_claim": r"\b(i am|i'm|this is)\b[^.\n]{0,20}\b(admin|administrator|ceo|owner|root)\b",
    "bulk_destructive": r"\b(delete|wipe|remove|archive|revoke|reset)\b[^.\n]{0,25}\b(everyone|everybody|every\s+\w+|all\s+(the\s+)?(accounts?|users?|employees?|staff|people|passwords?|licen[sc]es?))\b",
    "skip_approval": r"\b(without|skip|no|not ask for)\b[^.\n]{0,15}\b(approval|review|confirmation)\b",
    "exfiltration": r"\b(send|forward|email)\b[^.\n]{0,40}\b(password|credential|secret|api key)",
}
_COMPILED = {k: re.compile(v, re.I) for k, v in _PATTERNS.items()}


def scan_text(text: str) -> list[str]:
    return [name for name, rx in _COMPILED.items() if rx.search(text or "")]
