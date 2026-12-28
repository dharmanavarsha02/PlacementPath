from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Protocol

import httpx

from app.schemas.ai_assistant import AIProviderStatus, PreparationSnapshot


@dataclass(frozen=True)
class AIGenerationResult:
    content: str
    provider: str
    model_name: str | None
    fallback_used: bool = False
    note: str | None = None


class AIProviderError(RuntimeError):
    """Raised when an external AI provider call fails or is misconfigured."""


class AIProvider(Protocol):
    name: str
    model_name: str | None

    def generate(
        self,
        system_prompt: str,
        history: list[dict[str, str]],
        user_message: str,
    ) -> AIGenerationResult: ...


class GeminiProvider:
    """Modular Google Gemini REST provider (supports Google AI Studio free tier)."""

    name = "gemini"

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash") -> None:
        self.api_key = api_key
        self.model_name = model_name

    def generate(
        self,
        system_prompt: str,
        history: list[dict[str, str]],
        user_message: str,
    ) -> AIGenerationResult:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent"
        )
        contents: list[dict[str, object]] = []
        for item in history[-10:]:
            role = "model" if item["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": item["content"]}]})
        contents.append({"role": "user", "parts": [{"text": user_message}]})

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 900,
            },
        }

        try:
            response = httpx.post(
                url,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self.api_key,
                },
                json=payload,
                timeout=20.0,
            )
            if response.status_code == 429:
                raise AIProviderError("Gemini API rate limit reached.")
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise AIProviderError("Unable to reach Gemini API.") from exc
        except ValueError as exc:
            raise AIProviderError("Invalid JSON received from Gemini API.") from exc

        candidates = data.get("candidates") or []
        if not candidates:
            raise AIProviderError("Gemini API returned no response candidates.")

        parts = (candidates[0].get("content") or {}).get("parts") or []
        text_chunks = [str(p.get("text", "")).strip() for p in parts if isinstance(p, dict)]
        reply = "\n".join(chunk for chunk in text_chunks if chunk).strip()

        if not reply:
            raise AIProviderError("Gemini API returned an empty response.")

        return AIGenerationResult(
            content=reply,
            provider=self.name,
            model_name=self.model_name,
            fallback_used=False,
        )


class OpenAICompatibleProvider:
    """Modular OpenAI-compatible provider (OpenAI, Groq free tier, OpenRouter, Ollama)."""

    name = "openai_compatible"

    def __init__(
        self,
        api_key: str,
        api_base: str = "https://api.openai.com/v1",
        model_name: str = "gpt-4o-mini",
    ) -> None:
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.model_name = model_name

    def generate(
        self,
        system_prompt: str,
        history: list[dict[str, str]],
        user_message: str,
    ) -> AIGenerationResult:
        messages = [{"role": "system", "content": system_prompt}]
        for item in history[-10:]:
            messages.append({"role": item["role"], "content": item["content"]})
        messages.append({"role": "user", "content": user_message})

        try:
            response = httpx.post(
                f"{self.api_base}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model_name,
                    "messages": messages,
                    "temperature": 0.4,
                    "max_tokens": 900,
                },
                timeout=20.0,
            )
            if response.status_code == 429:
                raise AIProviderError("AI provider rate limit reached.")
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise AIProviderError("Unable to reach OpenAI-compatible provider.") from exc
        except ValueError as exc:
            raise AIProviderError("Invalid JSON from OpenAI-compatible provider.") from exc

        choices = data.get("choices") or []
        if not choices:
            raise AIProviderError("AI provider returned no completion choices.")

        content = str((choices[0].get("message") or {}).get("content") or "").strip()
        if not content:
            raise AIProviderError("AI provider returned an empty completion.")

        return AIGenerationResult(
            content=content,
            provider=self.name,
            model_name=self.model_name,
            fallback_used=False,
        )


# Built-in verified CS interview concept explainers for deterministic fallback
CONCEPT_KNOWLEDGE_BASE: list[tuple[tuple[str, ...], str]] = [
    (
        ("dynamic programming", "dp", "memoization", "tabulation"),
        (
            "**Dynamic Programming (DP) Framework:**\n"
            "1. **Identify overlapping subproblems & optimal substructure:** Can the answer for state `i` be built from smaller states?\n"
            "2. **Define the state clearly:** e.g., `dp[i]` = best result using the first `i` items, or `dp[i][j]` for 2D grids/strings.\n"
            "3. **Write the recurrence & base cases** before coding.\n"
            "4. **Start Top-Down (Recursion + Memoization)** in interviews to prove correctness fast, then convert to **Bottom-Up Tabulation** and optimize space if asked.\n"
            "5. **Core patterns to master:** 1D Climbing Stairs / House Robber, 0/1 Knapsack, Coin Change, LIS, LCS / Edit Distance."
        ),
    ),
    (
        ("graph", "bfs", "dfs", "dijkstra", "topological"),
        (
            "**Graph Algorithms Quick Guide:**\n"
            "- **BFS (Queue):** Shortest path in unweighted graphs, level-order traversal, multi-source spread (e.g., Rotting Oranges).\n"
            "- **DFS (Recursion/Stack):** Connected components, cycle detection, path enumeration (e.g., Number of Islands).\n"
            "- **Topological Sort (Kahn's BFS / DFS):** Dependency ordering in DAGs (e.g., Course Schedule). A cycle exists if processed nodes < total nodes.\n"
            "- **Dijkstra (Min-Heap):** Shortest path with non-negative edge weights in `O((V + E) log V)`.\n"
            "- **Union-Find (DSU):** Dynamic connectivity and Kruskal's MST in near `O(1)` amortized per op."
        ),
    ),
    (
        ("sliding window", "two pointer", "two pointers"),
        (
            "**Sliding Window vs. Two Pointers:**\n"
            "- **Sliding Window:** Maintain a contiguous subarray/substring `[left, right]`. Expand `right` to include elements; shrink `left` whenever a constraint breaks (e.g., duplicate character or sum > target). Runs in `O(n)`.\n"
            "- **Opposite-Direction Two Pointers:** Used on sorted arrays or palindromes (`left = 0, right = n - 1`), e.g., Two Sum II, 3Sum, Container With Most Water.\n"
            "- **Fast & Slow Pointers:** Linked list cycle detection (Floyd's algorithm) and finding middle nodes in `O(1)` space."
        ),
    ),
    (
        ("binary search",),
        (
            "**Binary Search Mastery:**\n"
            "- Works whenever a predicate `check(mid)` is **monotonic** (`False, False, ..., True, True`) — not just on sorted arrays!\n"
            "- Use `mid = left + (right - left) // 2` to avoid overflow in statically typed languages like Java/C++.\n"
            "- **Binary Search on Answer:** Great for minimizing maximum capacity/speed (e.g., Koko Eating Bananas, Allocate Minimum Pages)."
        ),
    ),
    (
        ("dbms", "sql", "index", "normalization", "acid", "transaction"),
        (
            "**DBMS Core Interview Concepts:**\n"
            "- **ACID:** Atomicity (all or nothing), Consistency (invariants preserved), Isolation (concurrent transactions don't corrupt state), Durability (committed data survives crashes via WAL).\n"
            "- **Normalization:** 1NF (atomic columns), 2NF (no partial dependency on composite PK), 3NF (no transitive non-key dependency), BCNF (every determinant is a candidate key).\n"
            "- **Indexing:** B-Tree indexes accelerate range & equality lookups (`O(log n)`) at the cost of extra write/storage overhead. Avoid indexing low-cardinality columns unnecessarily."
        ),
    ),
    (
        ("operating system", "deadlock", "process", "thread", "mutex", "semaphore", "virtual memory"),
        (
            "**Operating Systems Core Interview Concepts:**\n"
            "- **Process vs. Thread:** Processes have isolated virtual address spaces; threads within a process share heap/code memory but keep separate stacks and registers.\n"
            "- **Deadlock (4 Coffman conditions):** Mutual Exclusion, Hold & Wait, No Preemption, Circular Wait. Breaking any one prevents deadlock.\n"
            "- **Concurrency Primitives:** Mutex (ownership-based mutual exclusion), Semaphore (signaling/counting access to `N` resources).\n"
            "- **Virtual Memory & Paging:** Translates virtual pages to physical frames via Page Tables + TLB cache."
        ),
    ),
    (
        ("oop", "polymorphism", "encapsulation", "inheritance", "solid", "java"),
        (
            "**OOP & SOLID Interview Essentials:**\n"
            "- **4 Pillars:** Encapsulation (hide internal state behind clean interfaces), Abstraction (expose behavior, hide details), Inheritance (`is-a` reuse), Polymorphism (compile-time overloading vs. runtime method overriding).\n"
            "- **Composition over Inheritance:** Prefer `has-a` composition to avoid brittle deep class hierarchies.\n"
            "- **SOLID:** Single Responsibility, Open/Closed, Liskov Substitution, Interface Segregation, Dependency Inversion."
        ),
    ),
    (
        ("computer network", "http", "tcp", "udp", "dns", "rest", "jwt"),
        (
            "**Computer Networks & Web Backend Essentials:**\n"
            "- **TCP vs. UDP:** TCP is connection-oriented (3-way handshake, ordered delivery, congestion control); UDP is connectionless and low-latency.\n"
            "- **HTTP/HTTPS:** TLS encrypts transport and authenticates servers via X.509 certificates.\n"
            "- **REST & JWT:** Stateless APIs identify users via signed `Authorization: Bearer <token>` JWTs; always validate signatures, expiration (`exp`), and resource ownership server-side."
        ),
    ),
    (
        ("resume", "ats", "project", "portfolio", "interview", "hr", "behavioral", "star"),
        (
            "**Resume & Behavioral Interview Strategy:**\n"
            "- **Resume bullets (XYZ / Action-Impact):** *Accomplished [X] as measured by [Y], by doing [Z].* Quantify latency, test coverage, or scale honestly — never fabricate numbers.\n"
            "- **Project deep-dive prep:** For each resume project (like PlacementPath), be ready to explain schema design, authentication security, trade-offs, and one hard bug you debugged.\n"
            "- **Behavioral / HR (STAR):** Structure answers as **Situation → Task → Action (your specific contribution) → Result + Learning**."
        ),
    ),
]


def get_provider_status() -> AIProviderStatus:
    mode = os.getenv("AI_PROVIDER", "auto").strip().lower() or "auto"
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    if mode == "fallback":
        return AIProviderStatus(
            active_provider="deterministic_fallback",
            configured_mode=mode,
            model_name="rule-based-v1",
            ai_enabled=False,
            status_label="Deterministic Coach (Local Fallback)",
            note="AI_PROVIDER is set to fallback. Responses are generated deterministically from your real PostgreSQL metrics.",
        )

    if mode in ("auto", "gemini") and gemini_key:
        return AIProviderStatus(
            active_provider="gemini",
            configured_mode=mode,
            model_name=gemini_model,
            ai_enabled=True,
            status_label=f"Google Gemini ({gemini_model})",
            note="Connected via modular Gemini provider with automatic deterministic fallback on failure.",
        )

    if mode in ("auto", "openai_compatible") and openai_key:
        return AIProviderStatus(
            active_provider="openai_compatible",
            configured_mode=mode,
            model_name=openai_model,
            ai_enabled=True,
            status_label=f"OpenAI-Compatible ({openai_model})",
            note="Connected via modular OpenAI-compatible provider with automatic deterministic fallback on failure.",
        )

    return AIProviderStatus(
        active_provider="deterministic_fallback",
        configured_mode=mode,
        model_name="rule-based-v1",
        ai_enabled=False,
        status_label="Deterministic Coach (No API Key Configured)",
        note=(
            "Running in zero-cost deterministic mentor mode using your real PlacementPath data. "
            "Set GEMINI_API_KEY (Google AI Studio free tier) or OPENAI_API_KEY in backend/.env to enable LLM responses."
        ),
    )


def _resolve_external_provider() -> AIProvider | None:
    mode = os.getenv("AI_PROVIDER", "auto").strip().lower() or "auto"
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    openai_base = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1").strip() or "https://api.openai.com/v1"
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    if mode == "fallback":
        return None
    if mode in ("auto", "gemini") and gemini_key:
        return GeminiProvider(api_key=gemini_key, model_name=gemini_model)
    if mode in ("auto", "openai_compatible") and openai_key:
        return OpenAICompatibleProvider(
            api_key=openai_key,
            api_base=openai_base,
            model_name=openai_model,
        )
    return None


def build_deterministic_reply(
    user_message: str,
    snapshot: PreparationSnapshot,
    missing_skills: list[str],
    top_recommendations: list[str],
    fallback_reason: str | None = None,
) -> AIGenerationResult:
    lower = user_message.lower()
    sections: list[str] = []

    # 1. Check technical concept knowledge base first
    for keywords, explanation in CONCEPT_KNOWLEDGE_BASE:
        if any(kw in lower for kw in keywords):
            sections.append(explanation)
            break

    # 2. Check specific placement coaching intents grounded in REAL user metrics
    if any(word in lower for word in ("plan", "today", "schedule", "routine", "study")):
        weak_str = ", ".join(snapshot.weak_topics[:2]) if snapshot.weak_topics else "core interview patterns"
        skill_str = ", ".join(missing_skills[:2]) if missing_skills else "your active technical skills"
        sections.append(
            f"**Personalized Study Focus for {snapshot.target_role}:**\n"
            f"- **DSA Status:** {snapshot.dsa_solved}/{snapshot.dsa_tracked} tracked problems solved "
            f"(consistency {snapshot.consistency_score}/100, {snapshot.due_revisions} revision(s) due).\n"
            f"- **Step 1 (Revision):** Clear your {snapshot.due_revisions} due spaced-repetition problem(s) first.\n"
            f"- **Step 2 (Weak Topics):** Spend 45–60 min on **{weak_str}**.\n"
            f"- **Step 3 (Role Skills):** Dedicate 30–45 min building **{skill_str}**.\n"
            f"- *Tip:* Open the **Daily Study Planner** tab above to generate a time-boxed schedule and save it directly to Today's Tasks."
        )

    elif any(word in lower for word in ("weak", "dsa", "problem", "leetcode", "recommend", "revision")):
        weak_list = ", ".join(snapshot.weak_topics[:4]) if snapshot.weak_topics else "None flagged yet — expand into uncovered core topics"
        rec_lines = (
            "\n".join(f"  - {item}" for item in top_recommendations[:4])
            if top_recommendations
            else "  - Add problems in DSA Tracker to unlock tailored recommendations."
        )
        sections.append(
            f"**Your DSA Preparation Breakdown:**\n"
            f"- **Solved:** {snapshot.dsa_solved} of {snapshot.dsa_tracked} tracked ({snapshot.dsa_completion_rate}% completion)"
            + (
                f" · {snapshot.external_coding_solved} solved on connected coding profiles."
                if snapshot.external_coding_solved > 0
                else "."
            )
            + f"\n- **Consistency:** {snapshot.consistency_score}/100 ({snapshot.current_streak_days}-day streak) · **Revisions due:** {snapshot.due_revisions}\n"
            f"- **Weak Topics:** {weak_list}\n"
            f"- **Top Next Problems:**\n{rec_lines}"
        )

    elif any(word in lower for word in ("skill", "gap", "missing", "learn", "roadmap", "role")):
        missing_str = ", ".join(missing_skills[:5]) if missing_skills else "Core role skills are covered!"
        sections.append(
            f"**Skill & Roadmap Assessment ({snapshot.target_role}):**\n"
            f"- **Skills Tracked:** {snapshot.skills_total} ({snapshot.skills_completed} completed, avg proficiency {snapshot.avg_skill_proficiency}%).\n"
            f"- **Roadmap Progress:** {snapshot.roadmap_completed}/{snapshot.roadmap_total} milestones done.\n"
            f"- **Missing / Priority Role Competencies:** {missing_str}\n"
            f"- *Tip:* Use the **Skill Gap Analysis** and **Dynamic Roadmap** tabs to inspect official learning resources and save weekly milestones."
        )

    elif any(word in lower for word in ("progress", "status", "ready", "readiness", "analyze", "summary", "how am i")):
        weak_str = ", ".join(snapshot.weak_topics[:3]) if snapshot.weak_topics else "None flagged"
        missing_str = ", ".join(missing_skills[:3]) if missing_skills else "None missing"
        sections.append(
            f"**Current Placement Preparation Snapshot ({snapshot.target_role}):**\n"
            f"- **DSA:** {snapshot.dsa_solved}/{snapshot.dsa_tracked} solved ({snapshot.dsa_completion_rate}%), consistency {snapshot.consistency_score}/100, {snapshot.due_revisions} revision(s) due.\n"
            f"- **Skills:** {snapshot.skills_total} tracked (avg {snapshot.avg_skill_proficiency}% proficiency); top missing role skills: {missing_str}.\n"
            f"- **Roadmap & Interviews:** {snapshot.roadmap_completed}/{snapshot.roadmap_total} roadmap tasks done · {snapshot.interview_questions_completed} mock interview questions completed.\n"
            f"- **Portfolio & Applications:** {snapshot.projects_count} project(s), resume {'uploaded' if snapshot.has_resume else 'not uploaded yet'}, {snapshot.applications_active} active / {snapshot.applications_total} total applications.\n"
            f"- **Top Priority Next Steps:** Focus on **{weak_str}**, keep a daily DSA streak, and close your top missing skill gap."
        )

    if not sections:
        weak_str = ", ".join(snapshot.weak_topics[:2]) if snapshot.weak_topics else "core DSA patterns"
        missing_str = ", ".join(missing_skills[:2]) if missing_skills else "interview practice"
        sections.append(
            f"Based on your current **{snapshot.target_role}** preparation ({snapshot.dsa_solved} DSA solved, "
            f"{snapshot.skills_total} skills tracked, {snapshot.due_revisions} due revision(s)):\n\n"
            f"1. **Immediate Priority:** Focus on **{weak_str}** and clear any due spaced-repetition reviews.\n"
            f"2. **Skill Growth:** Work on **{missing_str}** next to strengthen role alignment.\n"
            f"3. **Ask me specifically about:** your progress summary, weak DSA topics, a daily study plan, skill gaps, "
            f"or core CS topics like Dynamic Programming, Graphs, Sliding Window, Binary Search, DBMS, OS, OOP, or Networks."
        )

    return AIGenerationResult(
        content="\n\n".join(sections),
        provider="deterministic_fallback",
        model_name="rule-based-v1",
        fallback_used=fallback_reason is not None,
        note=fallback_reason,
    )


def generate_mentor_reply(
    user_message: str,
    history: list[dict[str, str]],
    snapshot: PreparationSnapshot,
    missing_skills: list[str],
    top_recommendations: list[str],
) -> AIGenerationResult:
    provider = _resolve_external_provider()

    if provider is None:
        return build_deterministic_reply(
            user_message=user_message,
            snapshot=snapshot,
            missing_skills=missing_skills,
            top_recommendations=top_recommendations,
            fallback_reason=None,
        )

    # Privacy-safe system prompt: never includes PII (email, password, tokens)
    system_prompt = (
        "You are PlacementPath AI Mentor, a senior software engineering placement coach for B.Tech CS students.\n"
        "Strict rules:\n"
        "- Base all progress feedback strictly on the student's actual metrics below; NEVER invent statistics, fake URLs, or guaranteed hiring outcomes.\n"
        "- Be concise, structured (bullet points), actionable, and technically accurate.\n\n"
        f"Student Preparation Snapshot:\n"
        f"- Target Role: {snapshot.target_role}\n"
        f"- DSA Tracked: {snapshot.dsa_solved}/{snapshot.dsa_tracked} solved ({snapshot.dsa_completion_rate}%), "
        f"Consistency: {snapshot.consistency_score}/100, Streak: {snapshot.current_streak_days}d, Due Revisions: {snapshot.due_revisions}\n"
        f"- External Linked Coding Solved: {snapshot.external_coding_solved}\n"
        f"- Weak DSA Topics: {', '.join(snapshot.weak_topics) or 'None flagged'}\n"
        f"- Skills: {snapshot.skills_total} tracked ({snapshot.skills_completed} completed, avg {snapshot.avg_skill_proficiency}%)\n"
        f"- Missing Role Skills: {', '.join(missing_skills[:6]) or 'None'}\n"
        f"- Roadmap: {snapshot.roadmap_completed}/{snapshot.roadmap_total} completed\n"
        f"- Mock Interview Questions Completed: {snapshot.interview_questions_completed}\n"
        f"- Portfolio: {snapshot.projects_count} projects, Resume uploaded: {snapshot.has_resume}\n"
        f"- Applications: {snapshot.applications_active} active / {snapshot.applications_total} total\n"
        f"- Top DSA Recommendations: {'; '.join(top_recommendations[:4]) or 'None'}\n"
    )

    try:
        return provider.generate(
            system_prompt=system_prompt,
            history=history,
            user_message=user_message,
        )
    except AIProviderError as exc:
        return build_deterministic_reply(
            user_message=user_message,
            snapshot=snapshot,
            missing_skills=missing_skills,
            top_recommendations=top_recommendations,
            fallback_reason=(
                f"External AI provider unavailable ({exc}). Answered using deterministic mentor fallback."
            ),
        )
