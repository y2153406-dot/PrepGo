"""Centralized source of truth for PrepGo target interview roles & categories."""

from __future__ import annotations

CUSTOM_ROLE_VALUE = "__custom__"
TARGET_ROLE_MAX_LENGTH = 150

ROLE_CATEGORIES: list[dict] = [
    {
        "key": "backend",
        "label": "Software & Backend Engineering",
        "short_label": "Backend & SDE",
        "icon": "bi-hdd-stack",
        "tag": "Engineering",
        "desc": "DSA, system design basics, REST APIs, ORM optimization, databases & backend architecture.",
        "roles": [
            "SDE-1 / Software Engineer",
            "Django Backend Intern",
            "Python Backend Developer",
            "Java / Spring Boot Developer",
            "Node.js Backend Developer",
            "Full-Stack Web Developer (MERN / Django)",
            "API & Microservices Engineer",
        ],
    },
    {
        "key": "frontend",
        "label": "Frontend & Mobile",
        "short_label": "Frontend & Mobile",
        "icon": "bi-window-stack",
        "tag": "Web & Mobile",
        "desc": "Browser rendering, React/JS state, responsive UI/UX, Kotlin/Android & cross-platform apps.",
        "roles": [
            "Frontend Developer Intern (React / JS)",
            "UI/UX Designer Intern",
            "Android Developer (Kotlin / Java)",
            "Flutter / React Native Developer",
        ],
    },
    {
        "key": "data",
        "label": "Data, AI & Analytics",
        "short_label": "Data & AI",
        "icon": "bi-graph-up-arrow",
        "tag": "Analytics & ML",
        "desc": "SQL window functions, metrics, statistics, ML modeling, RAG/LLM evaluation & business insight.",
        "roles": [
            "Data Analyst Intern",
            "Data Scientist / ML Intern",
            "Generative AI / LLM Engineer Intern",
            "Business Analyst",
        ],
    },
    {
        "key": "cloud",
        "label": "Cloud, DevOps & Security",
        "short_label": "Cloud & Security",
        "icon": "bi-shield-check",
        "tag": "Infra & QA",
        "desc": "Docker, CI/CD, AWS cloud basics, OWASP security, threat modeling & automated QA testing.",
        "roles": [
            "DevOps / Cloud Engineer Intern (AWS / Docker)",
            "Cybersecurity Analyst Intern",
            "QA / Software Testing Engineer",
        ],
    },
    {
        "key": "campus",
        "label": "Campus Placements & Service-Based (India)",
        "short_label": "Campus Drives",
        "icon": "bi-mortarboard",
        "tag": "India Placements",
        "desc": "OOPs, SQL joins, DSA complexity, DBMS/OS/CN fundamentals & situational HR questions.",
        "roles": [
            "TCS Digital / Prime",
            "TCS Ninja",
            "Infosys SP / DSE",
            "Wipro NLTH / Turbo",
            "Accenture ASE / Packaged App Dev",
            "Cognizant GenC Next",
            "Capgemini Analyst",
        ],
    },
    {
        "key": "general",
        "label": "General & Core",
        "short_label": "Core & HR",
        "icon": "bi-people",
        "tag": "Product & Core",
        "desc": "Product thinking, behavioral STAR stories, leadership & Core CS (DSA, DBMS, OS, CN).",
        "roles": [
            "Product Management Intern",
            "HR & Behavioral Round (General)",
            "Core CS Fundamentals (DSA, DBMS, OS, CN)",
        ],
    },
]

# Flat list of all canonical role names
INTERVIEW_ROLES: list[str] = [
    role for category in ROLE_CATEGORIES for role in category["roles"]
]

# Compact popular quick-pick chips for the dashboard
POPULAR_ROLE_CHIPS: list[dict[str, str]] = [
    {"label": "SDE-1", "value": "SDE-1 / Software Engineer"},
    {"label": "Django Backend Intern", "value": "Django Backend Intern"},
    {"label": "TCS Digital / Prime", "value": "TCS Digital / Prime"},
    {"label": "Infosys SP / DSE", "value": "Infosys SP / DSE"},
    {"label": "Frontend Intern", "value": "Frontend Developer Intern (React / JS)"},
    {"label": "Data Analyst", "value": "Data Analyst Intern"},
    {"label": "GenAI / LLM Intern", "value": "Generative AI / LLM Engineer Intern"},
    {"label": "HR Round", "value": "HR & Behavioral Round (General)"},
]

ROLE_STYLE_INSTRUCTIONS: dict[str, str] = {
    "django": (
        "Focus on Python, Django request-response lifecycle, ORM optimization "
        "(select_related vs prefetch_related), DRF serializers, authentication, CSRF, migrations, and PostgreSQL."
    ),
    "sde": (
        "Focus on data structures & algorithms, time/space complexity, problem decomposition, "
        "API & system design fundamentals, indexing, concurrency, and debugging production latency."
    ),
    "frontend": (
        "Focus on HTML/CSS/JS fundamentals, browser rendering, React state & lifecycle, "
        "responsive layouts, accessibility, fetch() error handling, and frontend performance."
    ),
    "mobile": (
        "Focus on mobile app lifecycle, state management, offline caching, API integration, "
        "smooth 60fps UI rendering, memory management, and cross-platform/native trade-offs."
    ),
    "uiux": (
        "Focus on user research, wireframing vs prototyping, information architecture, "
        "usability heuristics, accessibility, design systems, and iterating on user feedback."
    ),
    "data": (
        "Focus on SQL queries and window functions, data cleaning, statistics, A/B testing, "
        "business metrics, and translating analytical findings into clear recommendations."
    ),
    "genai": (
        "Focus on LLM fundamentals, prompt engineering, RAG pipelines, embeddings & vector search, "
        "hallucination mitigation, evaluation metrics, latency/cost trade-offs, and ML basics."
    ),
    "cloud": (
        "Focus on Linux fundamentals, Docker containers, CI/CD pipelines, AWS core services, "
        "networking basics, observability/logging, rollback strategies, and reliability."
    ),
    "security": (
        "Focus on OWASP Top 10, authentication/authorization flaws, CSRF/XSS/SQLi prevention, "
        "network security, HTTPS/TLS, incident triage, and secure coding practices."
    ),
    "qa": (
        "Focus on test pyramids, boundary value analysis, unit vs integration vs E2E testing, "
        "API contract testing, bug triage/reproducibility, regression suites, and automation trade-offs."
    ),
    "campus": (
        "Focus on campus placement fundamentals for Indian IT/service-based drives: OOPs pillars, "
        "SQL joins & normalization, DSA complexity, core networking (HTTP/HTTPS), clean coding, "
        "and practical teamwork/adaptability scenarios."
    ),
    "product": (
        "Focus on user empathy, problem discovery, prioritization frameworks (RICE/MoSCoW), "
        "defining success metrics & north stars, PRD scoping, trade-offs, and stakeholder alignment."
    ),
    "hr": (
        "Focus strictly on behavioral and HR evaluation using the STAR framework (Situation, Task, Action, Result): "
        "conflict resolution, ownership, teamwork, strengths/weaknesses, motivation, and adaptability."
    ),
    "core_cs": (
        "Focus strictly on core Computer Science fundamentals: DSA, DBMS (ACID, indexing, normalization), "
        "Operating Systems (processes, threads, deadlocks, scheduling), and Computer Networks (TCP/UDP, HTTP, DNS, TLS)."
    ),
    "default": (
        "Adapt questions naturally to the candidate's target role and resume, blending role-specific "
        "practical fundamentals with clear problem-solving and behavioral depth."
    ),
}


def resolve_role_key(target_role: str) -> str:
    """Map any canonical or custom target role string to an interview style/bank key."""
    lowered = (target_role or "").lower()

    if any(k in lowered for k in ("hr ", "hr&", "hr &", "behavioral", "behavioural")):
        return "hr"
    if any(k in lowered for k in ("product manage", "product manager", "pm intern")):
        return "product"
    if any(k in lowered for k in ("core cs", "dbms", "operating system", "computer network")):
        return "core_cs"
    if any(k in lowered for k in ("ui/ux", "ui ux", "ux design", "ui design", "designer")):
        return "uiux"
    if any(k in lowered for k in ("android", "kotlin", "flutter", "react native", "mobile", "ios")):
        return "mobile"
    if any(k in lowered for k in ("generative ai", "gen ai", "genai", "llm", "rag")):
        return "genai"
    if any(k in lowered for k in ("cyber", "security", "soc ", "pentest", "infosec")):
        return "security"
    if any(k in lowered for k in ("devops", "cloud", "aws", "docker", "kubernetes", "sre", "ci/cd")):
        return "cloud"
    if any(k in lowered for k in ("qa", "testing", "test engineer", "sdet", "automation test")):
        return "qa"
    if any(k in lowered for k in ("django",)):
        return "django"
    if any(k in lowered for k in (
        "tcs", "infosys", "wipro", "accenture", "cognizant", "capgemini",
        "digital", "ninja", "nlth", "turbo", "genc", "dse", "ase",
    )):
        return "campus"
    if any(k in lowered for k in ("data", "ml", "machine learning", "analyst", "scientist", "analytics")):
        return "data"
    if any(k in lowered for k in ("front", "react", "javascript", "angular", "vue", "web design")):
        return "frontend"
    if any(k in lowered for k in ("sde", "software", "backend", "python", "java", "spring", "node", "full-stack", "fullstack", "api", "microservice")):
        return "sde"
    return "default"


def get_role_style_instruction(target_role: str) -> str:
    """Return a concise interview-focus directive for Gemini / OpenAI prompts."""
    return ROLE_STYLE_INSTRUCTIONS[resolve_role_key(target_role)]
