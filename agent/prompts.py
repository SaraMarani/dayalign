from agent.config import ROOT

PROMPT_NAME = "system"

def system_prompt():    
    text = (ROOT / "prompts" / f"{PROMPT_NAME}.md").read_text(encoding="utf-8")
    return text