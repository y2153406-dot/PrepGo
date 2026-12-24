"""Modular multilingual AI interviewer service supporting mock, Gemini, and OpenAI."""

from __future__ import annotations

import json
import logging
import re

import requests
from django.conf import settings

from ..constants import get_role_style_instruction, resolve_role_key
from ..languages import get_prompt_instruction, normalize_language
from ..role_banks import ROLE_QUESTION_BANKS

logger = logging.getLogger(__name__)

KNOWN_SKILLS = [
    ("django", "Django"),
    ("python", "Python"),
    ("drf", "Django REST Framework"),
    ("rest api", "REST APIs"),
    ("postgresql", "PostgreSQL"),
    ("postgres", "PostgreSQL"),
    ("sql", "SQL"),
    ("mysql", "MySQL"),
    ("mongodb", "MongoDB"),
    ("react", "React"),
    ("javascript", "JavaScript"),
    ("typescript", "TypeScript"),
    ("node", "Node.js"),
    ("java", "Java"),
    ("spring", "Spring Boot"),
    ("c++", "C++"),
    ("docker", "Docker"),
    ("git", "Git"),
    ("aws", "AWS"),
    ("linux", "Linux"),
    ("redis", "Redis"),
    ("machine learning", "Machine Learning"),
    ("dsa", "Data Structures & Algorithms"),
    ("html", "HTML/CSS"),
    ("bootstrap", "Bootstrap"),
]


def _active_provider() -> str:
    provider = getattr(settings, "LLM_PROVIDER", "mock").strip().lower()
    if provider == "gemini" and getattr(settings, "GEMINI_API_KEY", "").strip():
        return "gemini"
    if provider == "openai" and getattr(settings, "OPENAI_API_KEY", "").strip():
        return "openai"
    return "mock"


def _extract_skills_from_resume(resume_text: str) -> list[str]:
    lowered = (resume_text or "").lower()
    found: list[str] = []
    for needle, label in KNOWN_SKILLS:
        if needle in lowered and label not in found:
            found.append(label)
    return found[:6]


def _parse_json_object(raw_text: str) -> dict | None:
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _call_gemini(prompt: str, system_prompt: str) -> str | None:
    api_key = settings.GEMINI_API_KEY
    model = settings.GEMINI_MODEL or "gemini-2.0-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    try:
        resp = requests.post(url, params={"key": api_key}, json=payload, timeout=25)
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as exc:  # pragma: no cover
        safe_msg = re.sub(r"key=[^&\s)]+", "key=***", str(exc))
        logger.warning("Gemini API call failed, falling back to mock provider: %s", safe_msg)
        return None


def _call_openai(prompt: str, system_prompt: str) -> str | None:
    api_key = settings.OPENAI_API_KEY
    model = settings.OPENAI_MODEL or "gpt-4o-mini"
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
    }
    try:
        resp = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=25,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except Exception as exc:  # pragma: no cover
        logger.warning("OpenAI API call failed, falling back to mock provider: %s", exc)
        return None


def _call_llm_json(prompt: str, system_prompt: str) -> dict | None:
    provider = _active_provider()
    if provider == "gemini":
        return _parse_json_object(_call_gemini(prompt, system_prompt) or "")
    if provider == "openai":
        return _parse_json_object(_call_openai(prompt, system_prompt) or "")
    return None


def _difficulty_prefix(difficulty: str, language: str) -> str:
    diff = (difficulty or "medium").lower()
    if language == "hi":
        if diff == "easy":
            return "शुरुआत fundamentals से करते हैं: "
        if diff == "hard":
            return "अब थोड़ा गहराई से trade-offs और edge cases पर बात करते हैं: "
        return ""
    if language == "hinglish":
        if diff == "easy":
            return "Basics se start karte hain: "
        if diff == "hard":
            return "Thoda deep dive karte hain trade-offs aur edge cases par: "
        return ""
    if diff == "easy":
        return "To keep things focused on fundamentals: "
    if diff == "hard":
        return "Let's go deep on trade-offs and edge cases: "
    return ""


def _mock_first_question(
    target_role: str,
    difficulty: str,
    resume_text: str,
    language: str,
) -> str:
    skills = _extract_skills_from_resume(resume_text)
    skill_phrase = ", ".join(skills[:2]) if skills else ""
    first_skill = skills[0] if skills else ""

    role_key = resolve_role_key(target_role)
    if role_key == "hr":
        if language == "hi":
            return (
                f"आपके {target_role} mock interview में स्वागत है! "
                "शुरुआत करने के लिए कृपया अपने बारे में बताइए और समझाएँ कि यह भूमिका आपके करियर लक्ष्यों से कैसे मेल खाती है?"
            )
        if language == "hinglish":
            return (
                f"Welcome to your {target_role} mock interview! "
                "Shuruat mein apna introduction dijiye aur batayiye ki yeh role aapke career goals se kaise align karta hai?"
            )
        return (
            f"Welcome to your {target_role} mock interview! "
            "To get started, tell me a bit about yourself and what excites you most about this role."
        )

    if language == "hi":
        if skills:
            return (
                f"आपके {target_role} mock interview में स्वागत है! मैंने आपके resume में {skill_phrase} देखा। "
                f"कृपया अपना संक्षिप्त परिचय दीजिए और अपने किसी ऐसे प्रोजेक्ट के बारे में बताइए जहाँ आपने "
                f"{first_skill} का उपयोग किया हो — उसमें सबसे बड़ी चुनौती क्या थी और आपने उसे कैसे हल किया?"
            )
        return (
            f"आपके {target_role} mock interview में स्वागत है! "
            f"{_difficulty_prefix(difficulty, language)}"
            f"शुरुआत करने के लिए अपना परिचय दीजिए और अपने अब तक के सबसे अच्छे तकनीकी प्रोजेक्ट के बारे में बताइए।"
        )

    if language == "hinglish":
        if skills:
            return (
                f"Welcome to your {target_role} mock interview! Maine aapke resume mein {skill_phrase} dekha. "
                f"Thoda apna introduction dijiye aur ek project walk-through karaiye jahan aapne {first_skill} "
                f"use kiya — sabse tough challenge kya tha aur aapne kaise solve kiya?"
            )
        return (
            f"Welcome to your {target_role} mock interview! "
            f"{_difficulty_prefix(difficulty, language)}"
            f"Shuruat mein apna short intro dijiye aur apna sabse interesting technical project explain kariye."
        )

    if skills:
        return (
            f"Welcome to your {target_role} mock interview! I noticed {skill_phrase} on your resume. "
            f"Can you briefly introduce yourself and walk me through one project where you applied {first_skill}, "
            f"including a challenge you ran into and how you solved it?"
        )
    return (
        f"Welcome to your {target_role} mock interview! "
        f"{_difficulty_prefix(difficulty, language)}"
        f"To kick us off, could you introduce yourself and describe the most technically interesting project "
        f"you have worked on so far?"
    )


def _mock_next_question(
    target_role: str,
    difficulty: str,
    resume_text: str,
    next_order: int,
    user_answer: str,
    language: str,
) -> str:
    role_key = resolve_role_key(target_role)
    bank = ROLE_QUESTION_BANKS[language].get(role_key, ROLE_QUESTION_BANKS[language]['default'])
    idx = (next_order - 2) % len(bank)
    base_question = bank[idx]

    answer_words = len((user_answer or "").split())
    if answer_words < 12 and next_order == 2:
        skills = _extract_skills_from_resume(resume_text)
        if language == "hi":
            focus = skills[0] if skills else "आपके मुख्य प्रोजेक्ट"
            return (
                f"आगे बढ़ने से पहले — आइए {focus} पर थोड़ा गहराई से बात करते हैं। "
                f"वहाँ आपका सबसे कठिन तकनीकी निर्णय या bug कौन सा था, और आपने कैसे पुष्टि की कि आपका fix काम कर रहा है?"
            )
        if language == "hinglish":
            focus = skills[0] if skills else "aapke main project"
            return (
                f"Aage badhne se pehle — {focus} par thoda aur deep chalte hain. "
                f"Wahan sabse tough bug ya decision kya tha, aur aapne kaise measure kiya ki aapka fix kaam kiya?"
            )
        focus = skills[0] if skills else "your main project"
        return (
            f"Before we move on — let's dig slightly deeper into {focus}. "
            f"What was the hardest decision or bug you faced there, and how did you measure that your fix worked?"
        )

    prefix = _difficulty_prefix(difficulty, language) if next_order in (3, 5) else ""
    return f"{prefix}{base_question}"


def _mock_evaluate_answer(
    target_role: str,
    current_question: str,
    user_answer: str,
    resume_text: str,
    language: str,
) -> tuple[float, str, str]:
    text = (user_answer or "").strip()
    words = [w for w in text.split() if w.strip()]
    word_count = len(words)
    lowered = text.lower()

    if word_count == 0:
        score = 1.0
    else:
        score = 4.0
        if word_count >= 22:
            score += 1.4
        if word_count >= 48:
            score += 1.0
        if word_count >= 85:
            score += 0.4

        signal_terms = [
            "because", "kyunki", "kyoki", "क्योंकि", "उदाहरण", "example", "project", "प्रोजेक्ट",
            "built", "designed", "implemented", "banaya", "बनाया", "trade-off", "tradeoff",
            "performance", "latency", "query", "index", "indexing", "api", "rest", "database",
            "sql", "join", "foreignkey", "jwt", "test", "testing", "security", "csrf", "oauth",
            "complexity", "scale", "cache", "result", "reduced", "improved", "error", "debug",
            "model", "serializer", "orm", "http", "https", "tls", "thread", "process",
            "algorithm", "hashmap", "log n", "star", "team",
        ]
        hits = sum(1 for term in signal_terms if term in lowered)
        score += min(2.4, hits * 0.45)

        has_metrics = bool(re.search(r"\b\d+%|\b\d+ms|\b\d+x|\bo\(", lowered))
        if has_metrics:
            score += 0.6

        score = round(max(1.0, min(9.8, score)), 1)

    skills = _extract_skills_from_resume(resume_text)
    skill_ref = skills[0] if skills else "Python / SQL"

    if language == "hi":
        if word_count == 0:
            feedback = (
                "कोई उत्तर दर्ज नहीं हुआ। यदि आप पूरी तरह सुनिश्चित न हों, तब भी अपनी सोच, assumptions "
                "और एक basic approach खुलकर बताइए।"
            )
        else:
            strengths = []
            gaps = []
            if word_count >= 30:
                strengths.append("अच्छा विस्तार और स्पष्टता")
            else:
                gaps.append("उत्तर को 45–90 सेकंड तक विस्तार दें और मुख्य steps बताएँ")
            if score >= 6.5:
                strengths.append("उपयुक्त तकनीकी शब्दावली का प्रयोग")
            else:
                gaps.append("REST API, complexity, indexing या trade-offs जैसे तकनीकी शब्दों का उपयोग करें")
            if word_count < 30 or score < 7.8:
                gaps.append("अंत में अपने समाधान का measurable impact (latency, query count, test results) जोड़ें")
            parts = []
            if strengths:
                parts.append(f"मजबूत पक्ष: {', '.join(strengths)}।")
            if gaps:
                parts.append(f"सुधार के लिए: {'; '.join(gaps)}।")
            feedback = " ".join(parts)

        improved = (
            f"एक प्रभावी {target_role} उत्तर तीन हिस्सों में होता है: "
            f"(1) सीधे मुख्य concept/जवाब की शुरुआत, (2) {skill_ref} से जुड़ा एक व्यावहारिक उदाहरण "
            f"जिसमें आपने design choice और trade-off समझाया हो, और (3) परिणाम का माप (जैसे query count कम हुआ, "
            f"p95 latency बेहतर हुई या unit tests पास हुए)।"
        )
        return score, feedback, improved

    if language == "hinglish":
        if word_count == 0:
            feedback = (
                "Koi answer record nahi hua. Agar 100% sure na bhi ho, toh think aloud kariye — "
                "assumptions aur ek basic approach explain karna hamesha better hota hai."
            )
        else:
            strengths = []
            gaps = []
            if word_count >= 30:
                strengths.append("achhi clarity aur detail")
            else:
                gaps.append("answer ko thoda aur expand kariye (45–90 seconds) with concrete steps")
            if score >= 6.5:
                strengths.append("strong technical terms ka natural use")
            else:
                gaps.append("REST API, indexing, complexity ya trade-offs jaise specific terms include kariye")
            if word_count < 30 or score < 7.8:
                gaps.append("end mein measurable impact mention kariye (e.g., latency kam hui ya query count ghata)")
            parts = []
            if strengths:
                parts.append(f"Achha laga: {', '.join(strengths)}.")
            if gaps:
                parts.append(f"Improve kar sakte ho: {'; '.join(gaps)}.")
            feedback = " ".join(parts)

        improved = (
            f"Ek strong {target_role} answer 3 simple parts mein hota hai: "
            f"(1) Direct concept ya answer starting mein, (2) {skill_ref} se ek real example "
            f"jahan aapne design choice aur trade-off bataya ho, aur (3) Measurable result "
            f"(jaise query count reduce hua, p95 latency improve hui, ya unit tests pass hue). "
            f"Naive approach aur production-ready approach ka short comparison zaroor add kariye."
        )
        return score, feedback, improved

    # Default: English
    if word_count == 0:
        feedback = (
            "No answer was recorded. Even if you are unsure, think aloud about how you would approach "
            "the problem, clarify assumptions, and outline a baseline solution."
        )
    else:
        strengths = []
        gaps = []
        hits = sum(
            1
            for term in [
                "because", "example", "project", "built", "designed", "implemented",
                "trade-off", "tradeoff", "performance", "latency", "query", "index",
                "api", "database", "test", "security", "csrf", "oauth", "complexity",
                "scale", "cache", "result", "reduced", "improved", "error", "debug",
                "model", "serializer", "orm", "http", "sql", "thread", "process",
                "algorithm", "hashmap", "log n", "star", "team",
            ]
            if term in lowered
        )
        has_metrics = bool(re.search(r"\b\d+%|\b\d+ms|\b\d+x|\bo\(", lowered))

        if word_count >= 35:
            strengths.append("good level of detail")
        else:
            gaps.append("expand your answer to 45–90 seconds with concrete steps")
        if hits >= 2:
            strengths.append("solid technical vocabulary")
        else:
            gaps.append("anchor your explanation with specific technical terms (APIs, complexity, data model, or trade-offs)")
        if has_metrics or "result" in lowered or "improved" in lowered:
            strengths.append("clear focus on outcomes")
        else:
            gaps.append("mention a measurable impact or how you verified your solution")

        parts = []
        if strengths:
            parts.append(f"Strengths: {', '.join(strengths)}.")
        if gaps:
            parts.append(f"To improve: {'; '.join(gaps)}.")
        feedback = " ".join(parts)

    improved = (
        f"A strong {target_role} answer uses a crisp 3-part structure: "
        f"(1) Direct concept/answer up front, (2) A concrete example from {skill_ref} explaining "
        f"the design choice and trade-off you considered, and (3) How you validated the result "
        f"(e.g., query count reduced, p95 latency improved, or unit tests passing). "
        f"Specifically for this question, briefly contrast the naive approach with the production-ready approach."
    )
    return score, feedback, improved


# ==============================================================================
# Public Service API
# ==============================================================================
def generate_first_question(
    target_role: str,
    difficulty: str,
    resume_text: str = "",
    language: str = "en",
) -> str:
    """Generate the opening interview question tailored to role, resume, and language."""
    lang = normalize_language(language)
    lang_instruction = get_prompt_instruction(lang)
    role_style = get_role_style_instruction(target_role)

    system_prompt = (
        "You are PrepGo, an encouraging yet rigorous college placement AI interviewer. "
        f"{lang_instruction} "
        f"Interview focus: {role_style} "
        "Return ONLY a JSON object with key 'question' (string, 1-2 natural spoken sentences)."
    )
    prompt = (
        f"Target role: {target_role}\n"
        f"Difficulty: {difficulty}\n"
        f"Language code: {lang}\n"
        f"Role style guidance: {role_style}\n"
        f"Resume excerpt:\n{(resume_text or 'No resume provided.')[:2500]}\n\n"
        "Ask a warm, natural opening interview question aligned with the role focus and referencing the resume if available."
    )
    result = _call_llm_json(prompt, system_prompt)
    if result and isinstance(result.get("question"), str) and result["question"].strip():
        return result["question"].strip()
    return _mock_first_question(target_role, difficulty, resume_text, lang)


def evaluate_and_generate_next(
    *,
    target_role: str,
    difficulty: str,
    resume_text: str,
    history: list[dict],
    current_question: str,
    user_answer: str,
    next_order: int,
    total_questions: int,
    language: str = "en",
) -> dict:
    """Evaluate the candidate's answer and optionally generate the next question."""
    lang = normalize_language(language)
    lang_instruction = get_prompt_instruction(lang)
    role_style = get_role_style_instruction(target_role)
    is_final = next_order > total_questions

    system_prompt = (
        "You are PrepGo, an expert interviewer for college students. "
        f"{lang_instruction} "
        f"Interview focus: {role_style} "
        "Evaluate the candidate's latest answer honestly and constructively against this role's expectations. "
        "Return ONLY JSON with keys: "
        "'score' (float 0.0-10.0), "
        "'feedback' (string, 2-3 actionable sentences in the requested language), "
        "'improved_answer' (string, concise model answer in the requested language), "
        "'next_question' (string in the requested language or null if interview complete)."
    )
    history_text = "\n".join(
        f"Q{item['order']}: {item['question']}\nA{item['order']}: {item['answer']}"
        for item in history[-4:]
    )
    prompt = (
        f"Target role: {target_role}\n"
        f"Difficulty: {difficulty}\n"
        f"Language code: {lang}\n"
        f"Question {next_order - 1} of {total_questions}: {current_question}\n"
        f"Candidate answer: {user_answer}\n"
        f"Resume excerpt: {(resume_text or 'None')[:1800]}\n"
        f"Recent context:\n{history_text}\n\n"
        f"{'This was the final question. Set next_question to null.' if is_final else f'Also generate question {next_order} as a realistic follow-up or next topic.'}"
    )

    result = _call_llm_json(prompt, system_prompt)
    if result and "score" in result and "feedback" in result:
        try:
            score = round(max(0.0, min(10.0, float(result["score"]))), 1)
        except (TypeError, ValueError):
            score = 6.0
        next_q = None if is_final else (result.get("next_question") or "").strip() or _mock_next_question(
            target_role, difficulty, resume_text, next_order, user_answer, lang
        )
        return {
            "score": score,
            "feedback": str(result.get("feedback", "")).strip(),
            "improved_answer": str(result.get("improved_answer", "")).strip(),
            "next_question": next_q,
            "provider": _active_provider(),
            "language": lang,
        }

    score, feedback, improved = _mock_evaluate_answer(
        target_role, current_question, user_answer, resume_text, lang
    )
    next_q = None if is_final else _mock_next_question(
        target_role, difficulty, resume_text, next_order, user_answer, lang
    )
    return {
        "score": score,
        "feedback": feedback,
        "improved_answer": improved,
        "next_question": next_q,
        "provider": "mock",
        "language": lang,
    }


def build_report_summary(session, qa_items: list) -> dict:
    """Derive localized strengths, improvement areas, and readiness summary."""
    lang = normalize_language(getattr(session, "language", "en"))
    scored = [qa for qa in qa_items if qa.score is not None]
    avg_score = round(sum(qa.score for qa in scored) / len(scored), 1) if scored else 0.0

    best = sorted(scored, key=lambda q: q.score, reverse=True)
    weakest = sorted(scored, key=lambda q: q.score)
    long_answers = [qa for qa in qa_items if len((qa.user_answer or "").split()) >= 35]
    short_answers = [qa for qa in qa_items if len((qa.user_answer or "").split()) < 22]

    strengths: list[str] = []
    areas_to_improve: list[str] = []

    if lang == "hi":
        if avg_score >= 7.5:
            strengths.append(f"{session.target_role} इंटरव्यू के लिए आपकी तैयारी मज़बूत है ({avg_score}/10)।")
        if best and best[0].score >= 7.0:
            strengths.append(f"प्रश्न {best[0].order} पर आपका उत्तर बहुत प्रभावी रहा ({best[0].score}/10)।")
        if long_answers:
            strengths.append(f"{len(long_answers)}/{len(qa_items)} प्रश्नों पर आपने विस्तृत और स्पष्ट उत्तर दिए।")
        if not strengths:
            strengths.append("आपने पूरा mock interview सफलतापूर्वक पूरा किया और बोलने का आत्मविश्वास बढ़ाया।")

        if weakest and weakest[0].score < 6.5:
            areas_to_improve.append(
                f"प्रश्न {weakest[0].order} ({weakest[0].score}/10) का बेहतर sample answer दोबारा देखें।"
            )
        if short_answers:
            areas_to_improve.append(
                f"{len(short_answers)} संक्षिप्त उत्तरों को थोड़ा और विस्तार दें — 45–90 सेकंड में उदाहरण सहित बोलें।"
            )
        areas_to_improve.append(
            "प्रोजेक्ट उत्तरों में measurable impact (latency, test coverage या query count) ज़रूर शामिल करें।"
        )

        if avg_score >= 8.0:
            readiness = "आप इंटरव्यू के लिए तैयार लग रहे हैं। अब timed practice करें और interviewer से पूछने के लिए 2–3 अच्छे प्रश्न तैयार रखें।"
        elif avg_score >= 6.0:
            readiness = "बढ़िया आधार है! अपने trade-off explanations को और सटीक बनाकर आप आसानी से 8+ स्कोर कर सकते हैं।"
        else:
            readiness = "अच्छी शुरुआत! नीचे दिए गए improved answers पढ़ें, मुख्य बिंदु बोलकर अभ्यास करें और एक और सत्र लें।"

    elif lang == "hinglish":
        if avg_score >= 7.5:
            strengths.append(f"{session.target_role} interviews ke liye aapki overall readiness kaafi strong hai ({avg_score}/10).")
        if best and best[0].score >= 7.0:
            strengths.append(f"Question {best[0].order} par aapka answer standout raha ({best[0].score}/10).")
        if long_answers:
            strengths.append(f"{len(long_answers)}/{len(qa_items)} questions par detailed aur structured jawab diye.")
        if not strengths:
            strengths.append("Aapne poora mock interview complete kiya aur speaking confidence build kiya.")

        if weakest and weakest[0].score < 6.5:
            areas_to_improve.append(
                f"Question {weakest[0].order} ({weakest[0].score}/10) ko improved sample answer ke saath revise kariye."
            )
        if short_answers:
            areas_to_improve.append(
                f"{len(short_answers)} short answers ko thoda elaborate kariye — 45–90 seconds mein concrete example ke saath bolna try kariye."
            )
        areas_to_improve.append(
            "Project stories mein measurable impact (latency, query count, test results) zaroor highlight kariye."
        )

        if avg_score >= 8.0:
            readiness = "Aap interview-ready sound kar rahe ho! Ab timed practice kariye aur interviewer ke liye 2–3 sharp questions ready rakhiye."
        elif avg_score >= 6.0:
            readiness = "Solid foundation hai! Trade-off explanations aur metrics add karke aap easily 8+ range mein aa jaoge."
        else:
            readiness = "Great first rep! Neeche diye improved answers review kariye, bullet points aloud practice kariye, aur ek aur mock interview dijiye."

    else:
        if avg_score >= 7.5:
            strengths.append(f"Strong overall readiness for {session.target_role} interviews ({avg_score}/10).")
        if best and best[0].score >= 7.0:
            strengths.append(f"Standout response on Question {best[0].order} ({best[0].score}/10).")
        if long_answers:
            strengths.append(f"Detailed, structured explanations on {len(long_answers)}/{len(qa_items)} questions.")
        if not strengths:
            strengths.append("Completed the full mock interview flow and built speaking confidence.")

        if weakest and weakest[0].score < 6.5:
            areas_to_improve.append(
                f"Revisit Question {weakest[0].order} ({weakest[0].score}/10) using the improved sample answer."
            )
        if short_answers:
            areas_to_improve.append(
                f"Elaborate more on {len(short_answers)} brief answer(s) — aim for 45–90 seconds with concrete examples."
            )
        areas_to_improve.append(
            "Highlight measurable impact (latency, test coverage, query counts, or user outcomes) in project stories."
        )

        if avg_score >= 8.0:
            readiness = "You sound interview-ready. Practice under timed pressure and prepare 2–3 sharp questions for the interviewer."
        elif avg_score >= 6.0:
            readiness = "Solid foundation! Tighten your trade-off explanations and quantify outcomes to move into the 8+ range."
        else:
            readiness = "Great first rep! Review each improved answer below, outline bullet points aloud, and run another session."

    return {
        "overall_score": avg_score,
        "language": lang,
        "readiness_summary": readiness,
        "strengths": strengths[:3],
        "areas_to_improve": areas_to_improve[:3],
    }
