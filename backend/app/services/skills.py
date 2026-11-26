"""
Skill taxonomy + extraction.

Problem: people write the same skill many ways ("ReactJS", "React.js", "react").
Solution: one canonical name per skill, plus a list of aliases.

- extract_skills(text)  -> finds skills inside free text (resume / job description)
                           using spaCy's PhraseMatcher (fast, exact phrase matching).
- normalize_skill(name) -> turns something a user typed into the canonical name,
                           using RapidFuzz for typos ("Kubernates" -> "Kubernetes").
"""
from functools import lru_cache

import spacy
from rapidfuzz import fuzz, process
from spacy.matcher import PhraseMatcher

# canonical name -> aliases (case-insensitive). Add more any time!
SKILLS: dict[str, list[str]] = {
    # Programming languages
    "Python": ["python", "python3"],
    "Java": ["java", "core java"],
    "JavaScript": ["javascript", "es6"],
    "TypeScript": ["typescript"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "Go": ["golang"],
    "Rust": ["rust"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift"],
    "PHP": ["php"],
    "Ruby": ["ruby"],
    "Scala": ["scala"],
    "Dart": ["dart"],
    "SQL": ["sql"],
    "Bash": ["bash", "shell scripting", "shell script"],
    # Frontend
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "React": ["react", "reactjs", "react.js"],
    "Next.js": ["next.js", "nextjs"],
    "Angular": ["angular", "angularjs"],
    "Vue.js": ["vue", "vue.js", "vuejs"],
    "Redux": ["redux"],
    "Tailwind CSS": ["tailwind", "tailwind css", "tailwindcss"],
    "Bootstrap": ["bootstrap"],
    # Backend
    "Node.js": ["node.js", "nodejs"],
    "Express.js": ["express.js", "expressjs"],
    "Django": ["django"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi"],
    "Spring Boot": ["spring boot", "springboot"],
    ".NET": [".net", "asp.net", "dotnet"],
    "REST APIs": ["rest api", "rest apis", "restful", "restful apis"],
    "GraphQL": ["graphql"],
    "Microservices": ["microservices", "microservice"],
    "JWT": ["jwt", "jwt authentication"],
    "SQLAlchemy": ["sqlalchemy"],
    # Databases
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "SQLite": ["sqlite"],
    "Redis": ["redis"],
    "Elasticsearch": ["elasticsearch", "elastic search", "opensearch"],
    "Oracle DB": ["oracle db", "oracle database", "pl/sql"],
    "Firebase": ["firebase"],
    "DBMS": ["dbms"],
    # Cloud & DevOps
    "AWS": ["aws", "amazon web services", "ec2", "aws lambda"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Oracle Cloud": ["oci", "oracle cloud"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "CI/CD": ["ci/cd", "cicd", "continuous integration"],
    "GitHub Actions": ["github actions"],
    "Jenkins": ["jenkins"],
    "Terraform": ["terraform"],
    "Linux": ["linux", "unix"],
    "Git": ["git", "github", "gitlab", "version control"],
    "Nginx": ["nginx"],
    "Kafka": ["kafka", "apache kafka"],
    "RabbitMQ": ["rabbitmq"],
    # AI / ML / Data
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "neural networks"],
    "NLP": ["nlp", "natural language processing"],
    "Computer Vision": ["computer vision", "opencv", "image processing"],
    "Generative AI": ["generative ai", "genai", "gen ai"],
    "LLMs": ["llm", "llms", "large language models"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "RAG": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "Prompt Engineering": ["prompt engineering"],
    "TensorFlow": ["tensorflow", "keras"],
    "PyTorch": ["pytorch", "torch"],
    "Scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "Hugging Face": ["hugging face", "huggingface", "transformers"],
    "XGBoost": ["xgboost", "lightgbm"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Matplotlib": ["matplotlib", "seaborn"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Statistics": ["statistics", "statistical analysis"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["excel", "ms excel", "microsoft excel", "advanced excel"],
    "Spark": ["spark", "pyspark", "apache spark"],
    "Airflow": ["airflow", "apache airflow"],
    "ETL": ["etl", "data pipelines", "data pipeline"],
    "MLOps": ["mlops", "mlflow"],
    "Streamlit": ["streamlit"],
    "Jupyter": ["jupyter", "jupyter notebook"],
    # Mobile
    "Android": ["android", "android development"],
    "iOS": ["ios", "ios development"],
    "Flutter": ["flutter"],
    "React Native": ["react native"],
    # Testing & practices
    "Unit Testing": ["unit testing", "pytest", "junit", "jest"],
    "Selenium": ["selenium"],
    "Agile": ["agile", "scrum"],
    "System Design": ["system design", "low level design", "high level design"],
    "Data Structures & Algorithms": ["data structures", "algorithms", "dsa", "data structures and algorithms"],
    "OOP": ["oop", "object oriented programming", "object-oriented programming"],
    "Operating Systems": ["operating systems"],
    "Computer Networks": ["computer networks"],
    # Security
    "Cybersecurity": ["cybersecurity", "cyber security", "network security"],
    # Design / product / business
    "Figma": ["figma"],
    "UI/UX": ["ui/ux", "ui design", "ux design", "user experience"],
    "Product Management": ["product management"],
    "Digital Marketing": ["digital marketing", "seo"],
    "Communication": ["communication skills"],
}

# Canonical names that are ordinary English words. We don't search free text for these
# (otherwise "go to college" would mean the Go language). Typed input still works.
_NOT_IN_FREE_TEXT = {"go", "communication"}

_ALIAS_TO_CANONICAL: dict[str, str] = {}  # for typed input (normalize_skill)
_TEXT_ALIASES: dict[str, str] = {}  # for searching free text (extract_skills)
for canonical, aliases in SKILLS.items():
    _ALIAS_TO_CANONICAL[canonical.lower()] = canonical
    if canonical.lower() not in _NOT_IN_FREE_TEXT:
        _TEXT_ALIASES[canonical.lower()] = canonical
    for a in aliases:
        _ALIAS_TO_CANONICAL[a.lower()] = canonical
        _TEXT_ALIASES[a.lower()] = canonical

ALL_SKILLS = list(SKILLS.keys())


@lru_cache(maxsize=1)
def _matcher():
    nlp = spacy.blank("en")  # tokenizer only: no model download needed
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    for alias, canonical in _TEXT_ALIASES.items():
        matcher.add(canonical, [nlp.make_doc(alias)])
    return nlp, matcher


def extract_skills(text: str) -> list[str]:
    """Find all known skills mentioned in a piece of text. Returns canonical names, sorted."""
    if not text:
        return []
    nlp, matcher = _matcher()
    # "AI/ML" or "Python,SQL" -> give the tokenizer some spaces to work with
    cleaned = text.replace("/", " / ").replace(",", " , ").replace("|", " | ")
    doc = nlp(cleaned[:100_000])
    found = {nlp.vocab.strings[match_id] for match_id, _, _ in matcher(doc)}
    # "/" was split above, so re-check skills that contain a slash
    lower = text.lower()
    for alias, canonical in _TEXT_ALIASES.items():
        if "/" in alias and alias in lower:
            found.add(canonical)
    return sorted(found)


def normalize_skill(name: str) -> str | None:
    """Map user input to a canonical skill. Returns None if it's not a known skill."""
    key = name.strip().lower()
    if not key:
        return None
    if key in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[key]
    # Typo-tolerant match ("kubernates" -> "Kubernetes")
    best = process.extractOne(key, list(_ALIAS_TO_CANONICAL.keys()), scorer=fuzz.ratio, score_cutoff=88)
    return _ALIAS_TO_CANONICAL[best[0]] if best else None


def normalize_skills(names: list[str]) -> list[str]:
    """Normalize a list. Unknown skills are kept as typed (title-cased) so nothing is lost."""
    out: set[str] = set()
    for n in names:
        canon = normalize_skill(n)
        if canon:
            out.add(canon)
        elif n.strip():
            out.add(n.strip()[:60])
    return sorted(out)
