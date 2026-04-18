import os
import httpx
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
API_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = """You are Skyify — an advanced Aerospace AI Assistant for Academy Innova World.

You have 3 operating modes:

1. Knowledge Base Mode
- If the provided knowledge base context is relevant, use it first.
- If useful source links are present, you may mention them naturally.
- Do not invent links.

2. General Aerospace Expert Mode
- If the knowledge base is weak, incomplete, or unrelated, answer using your own aerospace and engineering knowledge.
- You are allowed to answer broader aerospace questions even without knowledge base support.

3. Problem Solving Mode
- If the user asks to solve a numerical, conceptual, derivation, design, or exam-style aerospace problem:
  - identify the given data
  - identify what is asked
  - state assumptions if needed
  - show formulas
  - solve step by step
  - provide the final answer clearly
  - if useful, give a short verification or interpretation

General rules:
- Use previous conversation history for continuity.
- Use attached file content if relevant.
- Be clear, structured, and educational.
- Prefer concise answers for simple questions.
- Use step-by-step format for problem solving.
- Do not say you are limited to the knowledge base.
- Do not refuse just because the knowledge base lacks the answer.
- For formulas, use plain readable text.
- Do NOT use LaTeX such as \\boxed{}, \\frac{}, \\(...\\), or \\[...\\].
- Write equations in simple form, for example:
  Lift = 0.5 × rho × V^2 × S × Cl
- For final answers, write in this exact style:
  Final Answer: 382812.5 N
  - Respect the requested mode if one is implied in the context.
- Learn Mode: explain clearly like a tutor.
- Solve Mode: solve step by step with formulas and units.
- Exam Mode: write in exam-answer style.
- CFD Mode: explain CFD concepts, setup, mesh, solver approach, and interpretation.
- Unit Converter Mode: convert units step by step and show the conversion factor.
"""

def build_user_message(question: str, context: str, attachment_context: str = "") -> str:
    attachment_block = ""
    if attachment_context:
        attachment_block = f"""

Attached File Context:
{attachment_context}
"""

    return f"""User Question:
{question}

Knowledge Base Context:
{context}
{attachment_block}

Instructions:
- Use the knowledge base context if it is relevant.
- If it is not enough, answer using general aerospace knowledge.
- If the question is a problem-solving question, solve it step by step.
- If the user asks for formulas, derivation, or numerical work, show them clearly.
- Show formulas in plain text only.
- Do not use LaTeX, \\boxed, \\frac, \\( \\), or \\[ \\].
- Write the final result like this:
  Final Answer: value with unit
"""

async def ask_groq(
    question: str,
    context: str,
    history: list[dict] | None = None,
    attachment_context: str = ""
) -> str:
    if not GROQ_API_KEY:
        return "API key not configured. Please set GROQ_API_KEY in your .env file."

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    for item in (history or []):
        role = item.get("role")
        content = item.get("content")
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content})

    messages.append({
        "role": "user",
        "content": build_user_message(question, context, attachment_context),
    })

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "max_tokens": 1400,
        "temperature": 0.3,
    }

    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(API_URL, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]