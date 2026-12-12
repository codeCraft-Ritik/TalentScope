"""Skill extraction, normalization dictionary, and once-per-posting counting."""

from __future__ import annotations

import re
from collections import Counter

from app.schemas.posting import BatchAnalysisOutput, JobPosting
from app.schemas.report import SkillStat

# Canonical skill name -> (category, compiled regex patterns)
# Careful boundaries prevent false merges (e.g., Java vs JavaScript, Go vs Google, R vs React).
SKILL_CATALOG: dict[str, tuple[str, list[str]]] = {
    "Python": ("Programming", [r"\bpython\b", r"\bpython3\b"]),
    "SQL": ("Data & Databases", [r"\bsql\b", r"\bt-sql\b", r"\bpl/sql\b"]),
    "PostgreSQL": ("Data & Databases", [r"\bpostgres(?:ql)?\b"]),
    "MySQL": ("Data & Databases", [r"\bmysql\b"]),
    "MongoDB": ("Data & Databases", [r"\bmongo(?:db)?\b"]),
    "Snowflake": ("Data & Databases", [r"\bsnowflake\b"]),
    "BigQuery": ("Data & Databases", [r"\bbigquery\b", r"\bgoogle bigquery\b"]),
    "Redshift": ("Data & Databases", [r"\bredshift\b"]),
    "Excel": ("Analytics & BI", [r"\b(?:ms\s+)?excel\b", r"\bmicrosoft excel\b"]),
    "Tableau": ("Analytics & BI", [r"\btableau\b"]),
    "Power BI": ("Analytics & BI", [r"\bpower\s*bi\b", r"\bpowerbi\b"]),
    "Looker": ("Analytics & BI", [r"\blooker(?:\s+studio)?\b"]),
    "dbt": ("Data Engineering", [r"\bdbt\b"]),
    "Apache Spark": ("Data Engineering", [r"\b(?:apache\s+)?spark\b", r"\bpyspark\b"]),
    "Apache Airflow": ("Data Engineering", [r"\b(?:apache\s+)?airflow\b"]),
    "Apache Kafka": ("Data Engineering", [r"\b(?:apache\s+)?kafka\b"]),
    "ETL / Data Pipelines": ("Data Engineering", [r"\betl\b", r"\belt\b", r"\bdata pipelines?\b"]),
    "Pandas": ("Data Science", [r"\bpandas\b"]),
    "NumPy": ("Data Science", [r"\bnumpy\b"]),
    "Scikit-learn": ("Data Science", [r"\bscikit-learn\b", r"\bsklearn\b"]),
    "TensorFlow": ("AI & ML", [r"\btensorflow\b"]),
    "PyTorch": ("AI & ML", [r"\bpytorch\b"]),
    "LLMs / GenAI": ("AI & ML", [r"\bllms?\b", r"\blarge language models?\b", r"\bgenerative ai\b", r"\bgenai\b"]),
    "LangChain": ("AI & ML", [r"\blangchain\b"]),
    "R": ("Data Science", [r"(?<![a-zA-Z0-9])r(?:\s+programming|\s+language|\s*,\s*python|/\s*python)(?![a-zA-Z0-9])"]),
    "JavaScript": ("Frontend & Web", [r"\bjavascript\b", r"(?<!\.)\bjs\b", r"\becmascript\b"]),
    "TypeScript": ("Frontend & Web", [r"\btypescript\b", r"\bts\b"]),
    "React": ("Frontend & Web", [r"\breact(?:\.js|js)?\b"]),
    "Next.js": ("Frontend & Web", [r"\bnext(?:\.js|js)\b"]),
    "Angular": ("Frontend & Web", [r"\bangular(?:js)?\b"]),
    "Node.js": ("Backend", [r"\bnode(?:\.js|js)?\b"]),
    "Java": ("Backend", [r"\bjava\b(?!\s*script)"]),
    "Spring Boot": ("Backend", [r"\bspring\s*boot\b"]),
    "Go": ("Backend", [r"\bgolang\b", r"\bgo\s+programming\b"]),
    "C#": ("Backend", [r"(?<![a-zA-Z0-9])c#(?![a-zA-Z0-9])", r"\b\.net\b", r"\bdotnet\b"]),
    "C++": ("Backend", [r"(?<![a-zA-Z0-9])c\+\+(?![a-zA-Z0-9])"]),
    "FastAPI": ("Backend", [r"\bfastapi\b"]),
    "Django": ("Backend", [r"\bdjango\b"]),
    "REST APIs": ("Backend", [r"\brest(?:ful)?\s+apis?\b"]),
    "GraphQL": ("Backend", [r"\bgraphql\b"]),
    "AWS": ("Cloud & DevOps", [r"\baws\b", r"\bamazon web services\b"]),
    "Azure": ("Cloud & DevOps", [r"\bazure\b", r"\bmicrosoft azure\b"]),
    "GCP": ("Cloud & DevOps", [r"\bgcp\b", r"\bgoogle cloud(?:\s+platform)?\b"]),
    "Docker": ("Cloud & DevOps", [r"\bdocker\b"]),
    "Kubernetes": ("Cloud & DevOps", [r"\bkubernetes\b", r"\bk8s\b"]),
    "Terraform": ("Cloud & DevOps", [r"\bterraform\b"]),
    "CI/CD": ("Cloud & DevOps", [r"\bci\s*/\s*cd\b", r"\bgithub actions\b", r"\bjenkins\b"]),
    "Git": ("Engineering Practices", [r"\bgit\b"]),
    "Agile / Scrum": ("Engineering Practices", [r"\bagile\b", r"\bscrum\b"]),
    "A/B Testing": ("Analytics & BI", [r"\ba\s*/\s*b\s+testing\b", r"\bexperimentation\b"]),
    "Data Modeling": ("Data & Databases", [r"\bdata model(?:ing|ling)\b"]),
    "Statistics": ("Data Science", [r"\bstatistics\b", r"\bstatistical analysis\b"]),
    "Machine Learning": ("AI & ML", [r"\bmachine learning\b", r"\bml\b"]),
}

# Alias map for normalizing free-form skills emitted by LLM batch extraction
SKILL_ALIASES: dict[str, str] = {
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "psql": "PostgreSQL",
    "react.js": "React",
    "reactjs": "React",
    "react js": "React",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "powerbi": "Power BI",
    "power bi": "Power BI",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "amazon web services": "AWS",
    "google cloud": "GCP",
    "google cloud platform": "GCP",
    "k8s": "Kubernetes",
    "pyspark": "Apache Spark",
    "spark": "Apache Spark",
    "airflow": "Apache Airflow",
    "kafka": "Apache Kafka",
    "sklearn": "Scikit-learn",
    "scikit learn": "Scikit-learn",
    "genai": "LLMs / GenAI",
    "generative ai": "LLMs / GenAI",
    "llm": "LLMs / GenAI",
    "llms": "LLMs / GenAI",
    "golang": "Go",
    "dotnet": "C#",
    ".net": "C#",
    "c sharp": "C#",
    "t-sql": "SQL",
    "pl/sql": "SQL",
    "etl": "ETL / Data Pipelines",
    "elt": "ETL / Data Pipelines",
    "ci/cd": "CI/CD",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "restful apis": "REST APIs",
    "a/b testing": "A/B Testing",
    "ab testing": "A/B Testing",
    "ml": "Machine Learning",
}

SKILL_CATEGORIES: dict[str, str] = {
    canonical: cat for canonical, (cat, _) in SKILL_CATALOG.items()
}

_COMPILED_PATTERNS: list[tuple[str, list[re.Pattern[str]]]] = [
    (canonical, [re.compile(p, re.IGNORECASE) for p in patterns])
    for canonical, (_, patterns) in SKILL_CATALOG.items()
]


def normalize_skill_name(raw_skill: str) -> str:
    """Normalize known spelling variants while keeping distinct technologies separate."""
    cleaned = re.sub(r"\s+", " ", (raw_skill or "").strip())
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if lowered in SKILL_ALIASES:
        return SKILL_ALIASES[lowered]
    for canonical in SKILL_CATALOG:
        if lowered == canonical.lower():
            return canonical
    return cleaned


def extract_deterministic_skills(title: str, description: str) -> set[str]:
    """Extract canonical skills present in a single posting using regex dictionary."""
    text = f"{title}\n{description}"
    found: set[str] = set()
    for canonical, compiled_list in _COMPILED_PATTERNS:
        if any(pattern.search(text) for pattern in compiled_list):
            found.add(canonical)
    return found


def aggregate_skills(
    postings: list[JobPosting],
    batch_outputs: list[BatchAnalysisOutput] | None = None,
    top_n: int = 20,
) -> list[SkillStat]:
    """Count each skill at most once per posting, merging regex + LLM batch extractions."""
    total = len(postings)
    if total == 0:
        return []

    llm_skills_by_job: dict[str, set[str]] = {}
    for batch in batch_outputs or []:
        for item in batch.postings:
            normalized_set = {
                normalize_skill_name(s) for s in item.extracted_skills if normalize_skill_name(s)
            }
            if item.job_id in llm_skills_by_job:
                llm_skills_by_job[item.job_id].update(normalized_set)
            else:
                llm_skills_by_job[item.job_id] = normalized_set

    skill_counter: Counter[str] = Counter()
    for posting in postings:
        per_posting_skills = extract_deterministic_skills(posting.title, posting.description)
        per_posting_skills.update(llm_skills_by_job.get(posting.job_id, set()))
        # Counting each skill strictly once per posting
        for skill in per_posting_skills:
            skill_counter[skill] += 1

    ranked = skill_counter.most_common(top_n)
    return [
        SkillStat(
            skill=skill,
            category=SKILL_CATEGORIES.get(skill, "Domain / Tools"),
            posting_count=count,
            percentage=round((count / total) * 100.0, 1),
        )
        for skill, count in ranked
    ]
