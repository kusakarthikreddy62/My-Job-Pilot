"""A modest vocabulary of skills used to detect skills in resumes and job descriptions.
Detection is keyword based: it shows what the text *mentions*, not how good someone is."""
import re

SKILLS: list[str] = [
    # languages
    "python", "java", "javascript", "typescript", "c++", "c#", "c", "go", "rust", "kotlin", "swift", "php", "ruby", "r", "scala", "sql", "bash",
    # web
    "html", "css", "react", "angular", "vue", "next.js", "node.js", "express", "django", "flask", "fastapi", "spring boot", "spring", "tailwind", "bootstrap", "rest api", "graphql",
    # data / ai
    "machine learning", "deep learning", "nlp", "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch", "data analysis", "data science", "power bi", "tableau", "excel", "statistics", "etl",
    # databases / cloud / devops
    "mysql", "postgresql", "mongodb", "sqlite", "redis", "firebase", "aws", "azure", "gcp", "docker", "kubernetes", "git", "github", "ci/cd", "jenkins", "linux", "terraform",
    # cs fundamentals
    "data structures", "algorithms", "dsa", "oop", "dbms", "operating systems", "computer networks", "system design", "microservices",
    # testing
    "selenium", "junit", "pytest", "jest", "playwright", "manual testing", "automation testing",
    # non-IT / general
    "communication", "teamwork", "leadership", "problem solving", "project management", "agile", "scrum", "jira", "customer service", "sales", "digital marketing", "seo", "content writing",
    "accounting", "tally", "financial analysis", "recruitment", "ms office", "figma", "ui/ux", "photoshop", "business analysis", "research",
]

_ALIASES = {"js": "javascript", "ts": "typescript", "reactjs": "react", "react.js": "react", "nodejs": "node.js",
            "node": "node.js", "postgres": "postgresql", "golang": "go", "ml": "machine learning",
            "k8s": "kubernetes", "oops": "oop", "springboot": "spring boot",
            "restful": "rest api", "rest apis": "rest api", "microsoft excel": "excel"}

_PATTERNS: dict[str, re.Pattern] = {}
for _name in SKILLS + list(_ALIASES):
    _PATTERNS[_name] = re.compile(r"(?<![a-z0-9+#.])" + re.escape(_name) + r"(?![a-z0-9+#]|\.[a-z0-9])", re.IGNORECASE)


def extract_skills(text: str) -> list[str]:
    """Return canonical skill names mentioned in the text (ordered, unique)."""
    found: list[str] = []
    for name, pat in _PATTERNS.items():
        if name == "ai":  # too ambiguous to count as a skill on its own
            continue
        if name in ("c", "r", "go"):
            # single-letter / ambiguous words only count in skill-ish contexts
            if not re.search(rf"(?:skills?|languages?|technologies|proficient|experience|knowledge)[^\n]{{0,120}}(?<![a-z]){re.escape(name)}(?![a-z+#])", text, re.IGNORECASE):
                continue
        elif not pat.search(text):
            continue
        canon = _ALIASES.get(name, name)
        if canon not in found:
            found.append(canon)
    return found
