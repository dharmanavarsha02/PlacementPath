from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path
import re
from typing import Any

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.portfolio import Portfolio
from app.models.resume_analysis import ResumeAnalysis
from app.models.roadmap_task import RoadmapTask
from app.models.skill import Skill
from app.models.user import User
from app.schemas.resume_analyzer import (
    ResumeAnalysisHistoryItem,
    ResumeAnalysisResponse,
    ResumeLearningRecommendation,
    ResumeSectionsDetected,
    ResumeSuggestionItem,
    ResumeVersionComparisonResponse,
    ScoreComponentBreakdown,
    SectionSnapshot,
)
from app.services.ai_assistant_service import (
    ROLE_SKILL_BENCHMARKS,
    SKILL_CATALOG,
    resolve_role_key,
)
from app.services.ai_provider_service import AIProviderError, _resolve_external_provider


COMPATIBILITY_DISCLAIMER = (
    "This compatibility score is a transparent, deterministic estimate based on detected skills, "
    "keyword overlap, structural completeness, and impact signals. It does not guarantee ATS passage "
    "or hiring outcomes."
)

# Canonical technical skills mapped to boundary-safe aliases
TECHNICAL_SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Python": ("python", "python3"),
    "Java": ("java", "core java"),
    "C++": ("c++", "cpp"),
    "C": ("c programming", "ansi c"),
    "JavaScript": ("javascript", "ecmascript", "es6"),
    "TypeScript": ("typescript",),
    "Go": ("golang",),
    "SQL & PostgreSQL": ("postgresql", "postgres", "sql", "mysql", "sqlite", "rdbms"),
    "MongoDB": ("mongodb", "mongo"),
    "Redis": ("redis",),
    "React": ("react", "reactjs", "react.js"),
    "Next.js": ("next.js", "nextjs"),
    "HTML & CSS": ("html", "html5", "css", "css3", "tailwind", "tailwindcss"),
    "Node.js": ("node.js", "nodejs"),
    "Express": ("express", "express.js", "expressjs"),
    "FastAPI": ("fastapi",),
    "Django": ("django",),
    "Flask": ("flask",),
    "Spring Boot": ("spring boot", "springboot", "spring"),
    "REST APIs & Backend": ("rest api", "rest apis", "restful", "backend", "api design", "uvicorn"),
    "GraphQL": ("graphql",),
    "Data Structures & Algorithms": ("data structures", "algorithms", "dsa", "leetcode", "problem solving"),
    "Object-Oriented Programming": ("object-oriented", "object oriented", "oop", "oops", "solid principles"),
    "DBMS": ("dbms", "database management", "normalization", "acid"),
    "OS & Computer Networks": ("operating systems", "computer networks", "tcp/ip", "networking", "multithreading"),
    "System Design Basics": ("system design", "scalability", "microservices", "distributed systems", "caching"),
    "Git & GitHub": ("git", "github", "gitlab", "version control"),
    "Docker & Linux": ("docker", "dockerfile", "linux", "ubuntu", "wsl", "bash", "containers"),
    "Kubernetes": ("kubernetes", "k8s"),
    "Cloud Fundamentals": ("aws", "amazon web services", "gcp", "google cloud", "azure", "cloud"),
    "CI/CD": ("ci/cd", "github actions", "jenkins", "continuous integration"),
    "Authentication & Security": ("jwt", "oauth", "oauth2", "argon2", "authentication", "authorization", "rbac"),
    "SQLAlchemy & Alembic": ("sqlalchemy", "alembic", "orm", "migrations"),
    "Testing & QA": ("pytest", "unittest", "junit", "jest", "playwright", "unit testing", "integration testing"),
    "Data Analysis & Pandas": ("pandas", "numpy", "data analysis", "matplotlib", "power bi", "tableau"),
    "Machine Learning & LLMs": ("machine learning", "deep learning", "scikit-learn", "pytorch", "tensorflow", "llm", "nlp", "gemini"),
}

# Map role benchmark names cleanly to our canonical resume skill names
BENCHMARK_TO_RESUME_SKILL: dict[str, str] = {
    "Data Structures & Algorithms": "Data Structures & Algorithms",
    "Object-Oriented Programming": "Object-Oriented Programming",
    "SQL & PostgreSQL": "SQL & PostgreSQL",
    "REST APIs & Backend": "REST APIs & Backend",
    "Git & GitHub": "Git & GitHub",
    "OS & Computer Networks": "OS & Computer Networks",
    "System Design Basics": "System Design Basics",
    "JavaScript": "JavaScript",
    "React": "React",
    "HTML & CSS": "HTML & CSS",
    "TypeScript": "TypeScript",
    "Docker & Linux": "Docker & Linux",
    "Python": "Python",
    "Java": "Java",
    "Data Analysis & Pandas": "Data Analysis & Pandas",
    "Machine Learning & LLMs": "Machine Learning & LLMs",
    "Cloud Fundamentals": "Cloud Fundamentals",
}

SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "education": re.compile(
        r"^(education|academic background|academic qualifications|qualifications)\b",
        re.IGNORECASE,
    ),
    "experience": re.compile(
        r"^(experience|work experience|professional experience|internships?|employment)\b",
        re.IGNORECASE,
    ),
    "projects": re.compile(
        r"^(projects?|key projects?|academic projects?|personal projects?|selected projects?)\b",
        re.IGNORECASE,
    ),
    "certifications": re.compile(
        r"^(certifications?|certificates?|licenses?( & certifications?)?|achievements?|honors?)\b",
        re.IGNORECASE,
    ),
    "skills": re.compile(
        r"^(technical skills?|skills?|core competencies|technologies|tech stack)\b",
        re.IGNORECASE,
    ),
}

ACTION_VERBS: set[str] = {
    "built",
    "developed",
    "designed",
    "engineered",
    "implemented",
    "architected",
    "optimized",
    "improved",
    "reduced",
    "increased",
    "automated",
    "deployed",
    "integrated",
    "migrated",
    "created",
    "led",
    "collaborated",
    "tested",
    "refactored",
    "secured",
    "analyzed",
    "launched",
}

QUANTIFIED_METRIC_RE = re.compile(
    r"(\b\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?\s*(?:ms|s|x|k|m|mb|gb|tb|\+)\b|"
    r"\b\d+\+?\s*(?:users|students|requests|endpoints|tests|problems|projects|tables|services|apis)\b)",
    re.IGNORECASE,
)

STOP_WORDS: set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "have", "will", "your",
    "you", "are", "our", "work", "working", "team", "role", "position", "job",
    "strong", "good", "excellent", "ability", "skills", "skill", "experience",
    "years", "year", "using", "used", "build", "building", "develop", "developing",
    "software", "engineer", "developer", "engineering", "candidate", "must",
    "should", "preferred", "required", "requirements", "responsibilities",
    "including", "such", "into", "across", "within", "about", "more", "than",
    "other", "their", "they", "them", "been", "being", "also", "well", "high",
    "best", "knowledge", "understanding", "familiarity", "proficiency", "hands",
    "degree", "computer", "science", "related", "field", "intern", "internship",
    "full", "time", "part", "remote", "hybrid", "company", "looking", "seeking",
    "join", "help", "make", "take", "ensure", "deliver", "create", "maintain",
    "write", "writing", "clean", "code", "solutions", "systems", "applications",
    "application", "web", "services", "data", "platform", "platforms", "tools",
    "modern", "scalable", "reliable", "efficient", "production", "environment",
}


class ResumeExtractionError(ValueError):
    """Raised when a resume PDF cannot be read or contains no selectable text."""


def extract_pdf_text(file_path: Path) -> tuple[str, int, str]:
    """Extract selectable text, page count, and SHA-256 hash from a PDF file."""
    if not file_path.is_file():
        raise ResumeExtractionError("Uploaded resume file was not found on disk.")

    raw_bytes = file_path.read_bytes()
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()

    try:
        reader = PdfReader(str(file_path))
        if reader.is_encrypted:
            raise ResumeExtractionError(
                "This PDF is password-protected. Upload an unlocked PDF to analyze it."
            )
        page_count = len(reader.pages)
        if page_count == 0:
            raise ResumeExtractionError("This PDF contains no pages.")

        extracted_pages = []
        for page in reader.pages[:15]:
            page_text = page.extract_text() or ""
            if page_text.strip():
                extracted_pages.append(page_text.strip())
    except ResumeExtractionError:
        raise
    except (PdfReadError, Exception) as exc:
        raise ResumeExtractionError(
            "Unable to parse this PDF file. Ensure it is a valid, uncorrupted PDF."
        ) from exc

    full_text = "\n".join(extracted_pages).strip()
    if len(re.sub(r"\s+", "", full_text)) < 20:
        raise ResumeExtractionError(
            "No selectable text could be extracted from this PDF (it may be a scanned image). "
            "Export a text-based PDF from Word, Google Docs, or LaTeX and re-upload."
        )

    return full_text, page_count, sha256_hex


def _skill_pattern(alias: str) -> re.Pattern[str]:
    escaped = re.escape(alias)
    return re.compile(rf"(?<![A-Za-z0-9+#.]){escaped}(?![A-Za-z0-9+#])", re.IGNORECASE)


_COMPILED_SKILL_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    canonical: [_skill_pattern(alias) for alias in aliases]
    for canonical, aliases in TECHNICAL_SKILL_ALIASES.items()
}


def extract_skills_from_text(text: str) -> list[str]:
    found: list[str] = []
    for canonical, patterns in _COMPILED_SKILL_PATTERNS.items():
        if any(pattern.search(text) for pattern in patterns):
            found.append(canonical)
    return sorted(found)


def extract_domain_keywords(job_description: str, limit: int = 18) -> list[str]:
    tokens = re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.-]{2,24}\b", job_description.lower())
    counts: Counter[str] = Counter()
    for token in tokens:
        cleaned = token.strip(".-")
        if len(cleaned) < 3 or cleaned in STOP_WORDS or cleaned.isdigit():
            continue
        counts[cleaned] += 1

    return [word for word, _ in counts.most_common(limit)]


def detect_resume_sections(text: str) -> ResumeSectionsDetected:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    buckets: dict[str, list[str]] = {
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
        "skills": [],
    }
    section_headers_seen: set[str] = set()
    active_section: str | None = None

    for line in lines:
        matched_header: str | None = None
        if len(line) <= 60:
            clean_heading = line.strip(":-•| ")
            for sec_name, pattern in SECTION_PATTERNS.items():
                if pattern.match(clean_heading):
                    matched_header = sec_name
                    break

        if matched_header:
            active_section = matched_header
            section_headers_seen.add(matched_header)
            continue

        if active_section and len(buckets[active_section]) < 6:
            cleaned_line = re.sub(r"^[•\-*▪►]+\s*", "", line).strip()
            if len(cleaned_line) >= 4:
                buckets[active_section].append(cleaned_line[:180])

    # Fallback heuristic signals if headings were stylized unusually
    lower_text = text.lower()
    edu_present = "education" in section_headers_seen or any(
        kw in lower_text for kw in ("b.tech", "b.e.", "bachelor", "university", "cgpa", "gpa", "college of engineering")
    )
    if edu_present and not buckets["education"]:
        for line in lines:
            if any(kw in line.lower() for kw in ("b.tech", "bachelor", "university", "institute", "cgpa", "gpa")):
                buckets["education"].append(line[:180])
                if len(buckets["education"]) >= 3:
                    break

    exp_present = "experience" in section_headers_seen or any(
        kw in lower_text for kw in ("intern", "internship", "software engineer", "work experience")
    )
    proj_present = "projects" in section_headers_seen or "project" in lower_text
    cert_present = "certifications" in section_headers_seen or any(
        kw in lower_text for kw in ("certified", "certification", "certificate", "coursera", "nptel", "aws certified")
    )
    skills_present = "skills" in section_headers_seen or len(extract_skills_from_text(text)) >= 3

    has_github = bool(re.search(r"github\.com/[A-Za-z0-9_.-]+|\bgithub\b", lower_text))
    has_linkedin = bool(re.search(r"linkedin\.com/in/[A-Za-z0-9_.-]+|\blinkedin\b", lower_text))
    has_email = bool(re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text))

    metrics_matches = QUANTIFIED_METRIC_RE.findall(text)
    words_lower = set(re.findall(r"\b[a-z]+\b", lower_text))
    action_verbs_found = len(words_lower & ACTION_VERBS)

    return ResumeSectionsDetected(
        education=SectionSnapshot(present=edu_present, items=buckets["education"]),
        experience=SectionSnapshot(present=exp_present, items=buckets["experience"]),
        projects=SectionSnapshot(present=proj_present, items=buckets["projects"]),
        certifications=SectionSnapshot(present=cert_present, items=buckets["certifications"]),
        skills_section_present=skills_present,
        has_github_link=has_github,
        has_linkedin_link=has_linkedin,
        has_email=has_email,
        quantified_metrics_count=len(metrics_matches),
        action_verbs_count=action_verbs_found,
    )


def _build_score_breakdown(
    skill_score: int,
    keyword_score: int,
    structure_score: int,
    impact_score: int,
    used_jd: bool,
) -> list[ScoreComponentBreakdown]:
    return [
        ScoreComponentBreakdown(
            label="Technical Skill Match",
            weight_percent=45,
            score=skill_score,
            weighted_contribution=round(skill_score * 0.45, 1),
            explanation=(
                "Percentage of required technical skills detected in your resume compared against the pasted job description."
                if used_jd
                else "Percentage of benchmark technical skills for your target role detected in your resume."
            ),
        ),
        ScoreComponentBreakdown(
            label="Keyword Alignment",
            weight_percent=20,
            score=keyword_score,
            weighted_contribution=round(keyword_score * 0.20, 1),
            explanation=(
                "Overlap of significant domain terms from the target job description present in your resume text."
                if used_jd
                else "Baseline technical vocabulary alignment (paste a specific job description for exact JD keyword matching)."
            ),
        ),
        ScoreComponentBreakdown(
            label="Structure & Completeness",
            weight_percent=20,
            score=structure_score,
            weighted_contribution=round(structure_score * 0.20, 1),
            explanation="Checks for Education, Projects, Technical Skills, Experience/Internships, and Certifications or GitHub/LinkedIn links.",
        ),
        ScoreComponentBreakdown(
            label="Impact & Readability",
            weight_percent=15,
            score=impact_score,
            weighted_contribution=round(impact_score * 0.15, 1),
            explanation="Evaluates measurable impact numbers (%, ms, counts), strong engineering action verbs, and concise student resume length (220–950 words).",
        ),
    ]


def _maybe_get_ai_presentation_tip(
    target_role: str,
    missing_skills: list[str],
    sections: ResumeSectionsDetected,
    word_count: int,
) -> tuple[list[ResumeSuggestionItem], str]:
    """Optionally enrich with 1-2 honest presentation tips if an LLM provider is configured."""
    provider = _resolve_external_provider()
    if provider is None:
        return [], "deterministic"

    system_prompt = (
        "You are an ethical career coach reviewing a B.Tech student's resume analysis summary. "
        "Provide at most 2 concise, practical suggestions to improve clarity or project impact framing. "
        "NEVER tell the student to fabricate skills, experience, or metrics. "
        "Output plain lines formatted as: TITLE | DETAIL"
    )
    prompt = (
        f"Target role: {target_role}. Word count: {word_count}. "
        f"Missing skills vs target: {', '.join(missing_skills[:5]) or 'None'}. "
        f"Quantified metrics found: {sections.quantified_metrics_count}. "
        f"Projects section present: {sections.projects.present}. "
        f"Experience section present: {sections.experience.present}."
    )

    try:
        result = provider.generate(system_prompt=system_prompt, history=[], user_message=prompt)
    except AIProviderError:
        return [], "deterministic"

    ai_items: list[ResumeSuggestionItem] = []
    for raw_line in result.content.splitlines():
        if "|" not in raw_line:
            continue
        title, detail = [part.strip(" -*•") for part in raw_line.split("|", 1)]
        if title and detail:
            ai_items.append(
                ResumeSuggestionItem(
                    category="Impact",
                    priority="Normal",
                    title=title[:120],
                    detail=detail[:400],
                )
            )
        if len(ai_items) >= 2:
            break

    return ai_items, result.provider


def run_resume_analysis(
    db: Session,
    user: User,
    upload_dir: Path,
    target_role: str | None = None,
    job_title: str | None = None,
    job_description: str | None = None,
) -> ResumeAnalysis:
    portfolio = db.scalar(select(Portfolio).where(Portfolio.user_id == user.id))
    if portfolio is None or not portfolio.resume_path or not portfolio.resume_name:
        raise ResumeExtractionError(
            "No resume uploaded yet. Upload your PDF resume first to run an analysis."
        )

    safe_file_path = upload_dir / Path(portfolio.resume_path).name
    resume_text, page_count, sha256_hex = extract_pdf_text(safe_file_path)

    words = re.findall(r"\S+", resume_text)
    word_count = len(words)

    resolved_role = resolve_role_key(target_role or user.target_role)
    extracted_skills = extract_skills_from_text(resume_text)
    sections = detect_resume_sections(resume_text)

    cleaned_jd = (job_description or "").strip()
    used_jd = len(cleaned_jd) >= 30

    if used_jd:
        jd_skills = extract_skills_from_text(cleaned_jd)
        if not jd_skills:
            # Fall back to role benchmarks if the pasted JD had very few explicit tech terms
            jd_skills = [
                BENCHMARK_TO_RESUME_SKILL.get(s, s)
                for s in ROLE_SKILL_BENCHMARKS[resolved_role]
            ]
        jd_keywords = extract_domain_keywords(cleaned_jd, limit=18)
    else:
        jd_skills = [
            BENCHMARK_TO_RESUME_SKILL.get(s, s)
            for s in ROLE_SKILL_BENCHMARKS[resolved_role]
        ]
        jd_keywords = []

    resume_skill_set = set(extracted_skills)
    matched_skills = [s for s in jd_skills if s in resume_skill_set]
    missing_skills = [s for s in jd_skills if s not in resume_skill_set]

    resume_lower = resume_text.lower()
    if jd_keywords:
        matched_keywords = [
            kw for kw in jd_keywords if re.search(rf"\b{re.escape(kw)}\b", resume_lower)
        ]
        missing_keywords = [kw for kw in jd_keywords if kw not in matched_keywords]
        keyword_match_score = round((len(matched_keywords) / len(jd_keywords)) * 100)
    else:
        matched_keywords = []
        missing_keywords = []
        # Baseline keyword score proportional to detected technical depth when no JD is supplied
        keyword_match_score = min(100, round((len(extracted_skills) / max(1, len(jd_skills))) * 85))

    skill_match_score = (
        round((len(matched_skills) / len(jd_skills)) * 100) if jd_skills else 0
    )

    # Structure & Completeness (0-100)
    structure_points = 0
    if sections.education.present:
        structure_points += 25
    if sections.projects.present:
        structure_points += 25
    if sections.skills_section_present:
        structure_points += 20
    if sections.experience.present:
        structure_points += 15
    if sections.certifications.present or (sections.has_github_link and sections.has_linkedin_link):
        structure_points += 15
    elif sections.has_github_link or sections.has_linkedin_link:
        structure_points += 8
    structure_score = min(100, structure_points)

    # Impact & Readability (0-100)
    metrics_pts = min(45, sections.quantified_metrics_count * 12)
    verbs_pts = min(30, sections.action_verbs_count * 5)
    if 220 <= word_count <= 950:
        length_pts = 25
    elif 140 <= word_count < 220 or 950 < word_count <= 1300:
        length_pts = 15
    else:
        length_pts = 5
    impact_score = min(100, metrics_pts + verbs_pts + length_pts)

    overall_score = round(
        0.45 * skill_match_score
        + 0.20 * keyword_match_score
        + 0.20 * structure_score
        + 0.15 * impact_score
    )

    # Deterministic, honest improvement suggestions
    suggestions: list[ResumeSuggestionItem] = []

    if missing_skills:
        suggestions.append(
            ResumeSuggestionItem(
                category="Skills",
                priority="High",
                title=f"Address {len(missing_skills)} missing target skill(s)",
                detail=(
                    f"Skills expected for this target ({', '.join(missing_skills[:5])}) were not detected on your resume. "
                    "Only add skills you genuinely know—for ones you haven't learned yet, add them to your Skills Tracker and build a small project first."
                ),
            )
        )

    if missing_keywords:
        suggestions.append(
            ResumeSuggestionItem(
                category="Keywords",
                priority="Medium",
                title="Align terminology with the job description",
                detail=(
                    f"Consider naturally weaving relevant JD terms where truthful to your work: "
                    f"{', '.join(missing_keywords[:6])}."
                ),
            )
        )

    if not sections.projects.present:
        suggestions.append(
            ResumeSuggestionItem(
                category="Structure",
                priority="High",
                title="Add a dedicated Projects section",
                detail="For B.Tech placements, 2–3 strong technical projects with stack, architecture, and measurable outcomes are essential.",
            )
        )

    if not sections.experience.present:
        suggestions.append(
            ResumeSuggestionItem(
                category="Structure",
                priority="Medium",
                title="Highlight internships, open-source, or technical leadership",
                detail="No Experience section heading was detected. Include internships, freelance work, or campus engineering roles if you have them.",
            )
        )

    if not sections.has_github_link or not sections.has_linkedin_link:
        missing_links = [
            name
            for name, ok in (("GitHub", sections.has_github_link), ("LinkedIn", sections.has_linkedin_link))
            if not ok
        ]
        suggestions.append(
            ResumeSuggestionItem(
                category="Formatting",
                priority="Medium",
                title=f"Include clickable {' & '.join(missing_links)} link(s)",
                detail="Recruiters and interviewers regularly inspect GitHub repositories and LinkedIn profiles directly from your resume header.",
            )
        )

    if sections.quantified_metrics_count < 3:
        suggestions.append(
            ResumeSuggestionItem(
                category="Impact",
                priority="High",
                title="Quantify real engineering outcomes",
                detail=(
                    f"Only {sections.quantified_metrics_count} measurable metric(s) were detected. "
                    "Where accurate, include concrete facts such as API endpoints built, test counts, query latency reductions, or dataset sizes."
                ),
            )
        )

    if sections.action_verbs_count < 4:
        suggestions.append(
            ResumeSuggestionItem(
                category="Impact",
                priority="Normal",
                title="Start project bullets with strong action verbs",
                detail="Use clear engineering verbs like Built, Designed, Implemented, Optimized, Tested, or Deployed instead of passive phrases.",
            )
        )

    if word_count < 220:
        suggestions.append(
            ResumeSuggestionItem(
                category="Formatting",
                priority="Medium",
                title="Expand thin project & technical descriptions",
                detail=f"Extracted text is {word_count} words. Adding concrete architecture details and problem-solving outcomes typically improves clarity.",
            )
        )
    elif word_count > 1050 or page_count > 2:
        suggestions.append(
            ResumeSuggestionItem(
                category="Formatting",
                priority="Normal",
                title="Tighten resume length for rapid recruiter scanning",
                detail=f"Detected {page_count} page(s) and {word_count} words. Most campus SDE recruiters prefer a concise 1-page resume.",
            )
        )

    ai_tips, analysis_provider = _maybe_get_ai_presentation_tip(
        target_role=resolved_role,
        missing_skills=missing_skills,
        sections=sections,
        word_count=word_count,
    )
    suggestions.extend(ai_tips)

    # Learning recommendations integrated with Skills Tracker & Learning Roadmap
    existing_skills_lower = {
        s.skill_name.strip().lower()
        for s in db.scalars(select(Skill).where(Skill.user_id == user.id)).all()
    }
    existing_roadmap_titles_lower = {
        t.title.strip().lower()
        for t in db.scalars(select(RoadmapTask).where(RoadmapTask.user_id == user.id)).all()
    }

    learning_recs: list[ResumeLearningRecommendation] = []
    for idx, skill_name in enumerate(missing_skills[:6], start=1):
        spec = SKILL_CATALOG.get(skill_name)
        task_title = f"Build foundational competency in {skill_name}"
        task_desc = (
            spec.practice_task
            if spec is not None
            else f"Study {skill_name} fundamentals and apply it in a verifiable portfolio project feature."
        )
        learning_recs.append(
            ResumeLearningRecommendation(
                skill_name=skill_name,
                task_title=task_title,
                task_description=task_desc,
                recommended_week=idx,
                already_in_skills=skill_name.lower() in existing_skills_lower,
                already_in_roadmap=task_title.lower() in existing_roadmap_titles_lower,
            )
        )

    # Determine next per-user version number
    latest_version = db.scalar(
        select(func.max(ResumeAnalysis.version_number)).where(
            ResumeAnalysis.user_id == user.id
        )
    )
    next_version = (latest_version or 0) + 1

    record = ResumeAnalysis(
        user_id=user.id,
        version_number=next_version,
        resume_name=portfolio.resume_name,
        resume_sha256=sha256_hex,
        page_count=page_count,
        word_count=word_count,
        target_role=resolved_role,
        job_title=(job_title or "").strip() or None,
        job_description_excerpt=cleaned_jd[:1500] if cleaned_jd else None,
        overall_score=overall_score,
        skill_match_score=skill_match_score,
        keyword_match_score=keyword_match_score,
        structure_score=structure_score,
        impact_score=impact_score,
        extracted_skills=extracted_skills,
        sections_detected=sections.model_dump(),
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        matched_keywords=matched_keywords,
        missing_keywords=missing_keywords,
        suggestions=[s.model_dump() for s in suggestions],
        learning_recommendations=[r.model_dump() for r in learning_recs],
        analysis_provider=analysis_provider,
    )

    db.add(record)
    db.flush()
    return record


def serialize_resume_analysis(
    record: ResumeAnalysis,
    existing_skills_lower: set[str] | None = None,
    existing_roadmap_titles_lower: set[str] | None = None,
) -> ResumeAnalysisResponse:
    used_jd = bool(record.job_description_excerpt)
    breakdown = _build_score_breakdown(
        skill_score=record.skill_match_score,
        keyword_score=record.keyword_match_score,
        structure_score=record.structure_score,
        impact_score=record.impact_score,
        used_jd=used_jd,
    )

    learning_items: list[ResumeLearningRecommendation] = []
    for raw in record.learning_recommendations or []:
        item = ResumeLearningRecommendation.model_validate(raw)
        if existing_skills_lower is not None:
            item.already_in_skills = item.skill_name.strip().lower() in existing_skills_lower
        if existing_roadmap_titles_lower is not None:
            item.already_in_roadmap = item.task_title.strip().lower() in existing_roadmap_titles_lower
        learning_items.append(item)

    return ResumeAnalysisResponse(
        id=record.id,
        version_number=record.version_number,
        resume_name=record.resume_name,
        resume_sha256=record.resume_sha256,
        page_count=record.page_count,
        word_count=record.word_count,
        target_role=record.target_role,
        job_title=record.job_title,
        job_description_excerpt=record.job_description_excerpt,
        overall_score=record.overall_score,
        skill_match_score=record.skill_match_score,
        keyword_match_score=record.keyword_match_score,
        structure_score=record.structure_score,
        impact_score=record.impact_score,
        score_breakdown=breakdown,
        extracted_skills=list(record.extracted_skills or []),
        sections_detected=ResumeSectionsDetected.model_validate(record.sections_detected),
        matched_skills=list(record.matched_skills or []),
        missing_skills=list(record.missing_skills or []),
        matched_keywords=list(record.matched_keywords or []),
        missing_keywords=list(record.missing_keywords or []),
        suggestions=[ResumeSuggestionItem.model_validate(s) for s in (record.suggestions or [])],
        learning_recommendations=learning_items,
        analysis_provider=record.analysis_provider,
        disclaimer=COMPATIBILITY_DISCLAIMER,
        created_at=record.created_at,
    )


def serialize_history_item(record: ResumeAnalysis) -> ResumeAnalysisHistoryItem:
    return ResumeAnalysisHistoryItem(
        id=record.id,
        version_number=record.version_number,
        resume_name=record.resume_name,
        resume_sha256=record.resume_sha256,
        target_role=record.target_role,
        job_title=record.job_title,
        overall_score=record.overall_score,
        skill_match_score=record.skill_match_score,
        keyword_match_score=record.keyword_match_score,
        structure_score=record.structure_score,
        impact_score=record.impact_score,
        matched_skills_count=len(record.matched_skills or []),
        missing_skills_count=len(record.missing_skills or []),
        extracted_skills_count=len(record.extracted_skills or []),
        created_at=record.created_at,
    )


def compare_resume_versions(
    base: ResumeAnalysis,
    target: ResumeAnalysis,
) -> ResumeVersionComparisonResponse:
    base_skills = set(base.extracted_skills or [])
    target_skills = set(target.extracted_skills or [])
    base_missing = set(base.missing_skills or [])
    target_missing = set(target.missing_skills or [])

    newly_added = sorted(target_skills - base_skills)
    removed = sorted(base_skills - target_skills)
    resolved_missing = sorted(base_missing - target_missing)
    remaining_missing = sorted(target_missing)

    base_sec = base.sections_detected or {}
    target_sec = target.sections_detected or {}
    newly_detected_sections: list[str] = []
    for key, label in (
        ("education", "Education"),
        ("experience", "Experience"),
        ("projects", "Projects"),
        ("certifications", "Certifications"),
    ):
        was_present = bool((base_sec.get(key) or {}).get("present"))
        now_present = bool((target_sec.get(key) or {}).get("present"))
        if not was_present and now_present:
            newly_detected_sections.append(label)

    overall_delta = target.overall_score - base.overall_score
    direction = (
        f"improved by +{overall_delta} points"
        if overall_delta > 0
        else f"decreased by {overall_delta} points"
        if overall_delta < 0
        else "remained unchanged"
    )
    summary = (
        f"From v{base.version_number} ({base.overall_score}/100) to v{target.version_number} "
        f"({target.overall_score}/100), compatibility {direction}. "
        f"{len(resolved_missing)} previously missing skill(s) resolved and "
        f"{len(newly_added)} new skill(s) detected."
    )

    return ResumeVersionComparisonResponse(
        base_version=serialize_history_item(base),
        target_version=serialize_history_item(target),
        resume_file_changed=base.resume_sha256 != target.resume_sha256,
        overall_delta=overall_delta,
        skill_match_delta=target.skill_match_score - base.skill_match_score,
        keyword_match_delta=target.keyword_match_score - base.keyword_match_score,
        structure_delta=target.structure_score - base.structure_score,
        impact_delta=target.impact_score - base.impact_score,
        newly_added_skills=newly_added,
        removed_skills=removed,
        resolved_missing_skills=resolved_missing,
        remaining_missing_skills=remaining_missing,
        newly_detected_sections=newly_detected_sections,
        summary=summary,
    )
