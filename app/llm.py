"""Optional local LLM. Without OPSPILOT_MODEL the system uses the rule-based extractive drafter."""
import os


def get_llm():
    name = os.getenv("OPSPILOT_MODEL")
    if not name:
        return None
    from langchain_ollama import ChatOllama

    return ChatOllama(model=name, temperature=0, client_kwargs={"timeout": 60})
