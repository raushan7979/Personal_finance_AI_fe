import os
import time
from groq import Groq

# Prefer environment variable for security; fallback to hardcoded for local tests
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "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")

client = None

# Global conversation history for chat
conversation_history = []

def get_groq_client():
    global client
    if client is None:
        if not GROQ_API_KEY:
            raise ValueError("Groq API key missing: set GROQ_API_KEY environment variable.")
        client = Groq(api_key=GROQ_API_KEY)
    return client


def ask_ai(prompt, system_message="You are a smart financial advisor."):
    """Simple AI response for dashboard advice"""
    try:
        groq = get_groq_client()
    except Exception as e:
        print("AI configuration error:", e)
        return "AI service configuration error. Please set your API key and try again."

    for attempt in range(3):
        try:
            response = groq.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=1000
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"AI Error attempt {attempt + 1}/3:", e)
            if attempt < 2:
                time.sleep(1 + attempt)
            else:
                break

    return "AI service temporarily unavailable. Please try again in a few minutes."


def chat_with_ai(user_message, language="English"):
    """Conversational AI - answers exactly what is asked, nothing extra."""
    global conversation_history

    language = (language or "English").strip() or "English"

    if not conversation_history:
        conversation_history = [{
            "role": "system",
            "content": (
                "You are a precise financial advisor AI. Rules you MUST follow:\n"
                "1. Answer ONLY what the user asks. Nothing more.\n"
                "2. Do NOT add unsolicited advice, disclaimers, or extra tips.\n"
                "3. Do NOT use numbered lists unless the user asks for steps or a list.\n"
                "4. Keep answers short and direct. If a one-sentence answer is enough, give one sentence.\n"
                "5. If the user asks a yes/no question, start with Yes or No, then a brief reason.\n"
                "6. Never say 'Great question!' or any filler phrases.\n"
                "7. Match the language the user writes in automatically."
            )
        }]

    # Detect language from message if not English, override instruction
    lang_note = f" Respond in {language}." if language != "English" else ""

    conversation_history.append({"role": "user", "content": user_message + lang_note})

    # Keep last 20 messages + system prompt
    if len(conversation_history) > 21:
        conversation_history = [conversation_history[0]] + conversation_history[-20:]

    try:
        groq = get_groq_client()
    except Exception as e:
        return "AI service error. Please check your API key."

    for attempt in range(3):
        try:
            response = groq.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=conversation_history,
                temperature=0.3,
                max_tokens=400
            )
            ai_response = response.choices[0].message.content.strip()
            conversation_history.append({"role": "assistant", "content": ai_response})
            return ai_response
        except Exception as e:
            print(f"Chat AI Error attempt {attempt + 1}/3:", e)
            if attempt < 2:
                time.sleep(1 + attempt)

    return "Sorry, I'm having trouble responding right now. Please try again."
