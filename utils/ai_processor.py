import os, logging
from groq import Groq

logger = logging.getLogger(__name__)

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
MODEL  = "llama-3.3-70b-versatile"

def _ask(system: str, user: str) -> str:
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": user}
            ],
            max_tokens=2048,
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Groq API error: {e}")
        return f"Error: {str(e)}"


def simplify_legal_text(text: str) -> dict:
    system = """You are a legal expert who explains complex legal documents in simple, plain English.
Make legal text understandable for a common person with no legal background.
- Use simple words and short sentences
- Break down complex clauses one by one
- Explain what each section means in practice
- Highlight important obligations or rights
Format your response with clear headings and bullet points."""
    result = _ask(system, f"Simplify this legal text:\n\n{text[:8000]}")
    return {'simplified_text': result}


def summarize_document(text: str) -> dict:
    system = """You are a legal analyst. Summarize legal documents clearly with these sections:
1. **Key Points** — main points as bullet list
2. **Obligations** — what each party must do
3. **Rights** — what each party is entitled to
4. **⚠️ Risk Flags** — anything concerning or unfair
5. **Hidden Clauses** — easy-to-miss but important parts
Use plain English. Be specific."""
    result = _ask(system, f"Summarize this legal document:\n\n{text[:8000]}")
    return {'summary': result}


def answer_question(text: str, question: str) -> dict:
    system = """You are a legal assistant. Answer questions about legal documents accurately.
- Base your answer only on the document provided
- If the answer is not in the document, say so clearly
- Use simple, plain language
- Be specific and reference relevant parts of the document"""
    result = _ask(system, f"Document:\n{text[:7000]}\n\nQuestion: {question}")
    return {'answer': result}