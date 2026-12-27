from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.mock_interview import MockInterviewAnswer, MockInterviewSession
from app.models.user import User
from app.schemas.mock_interview import (
    CategoryPerformanceItem,
    InterviewAnalyticsResponse,
    InterviewCatalogQuestionResponse,
    MockInterviewAnswerResponse,
    MockInterviewSessionResponse,
    MockInterviewSessionSummary,
    SessionTrendPoint,
)
from app.services.ai_assistant_service import ROLE_SKILL_BENCHMARKS, resolve_role_key
from app.services.ai_provider_service import AIProviderError, _resolve_external_provider


INTERVIEW_CATEGORIES: tuple[str, ...] = (
    "Mixed",
    "Java",
    "DSA",
    "OOP",
    "DBMS",
    "OS",
    "Computer Networks",
    "Software Development",
    "Project-Based",
    "HR",
    "Behavioral",
    "Behavioral & HR",
    "JAM & Communication",
)

RUBRIC_NOTE = (
    "Scores are evaluated deterministically using a 3-part placement rubric: "
    "55% Key Concept Coverage + 25% Clarity & Structure + 20% Technical Depth & Examples. "
    "Practice scores are for preparation feedback only."
)


@dataclass(frozen=True)
class ConceptSpec:
    label: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class QuestionTemplate:
    key: str
    category: str
    difficulty: str  # Beginner | Intermediate | Advanced
    roles: tuple[str, ...]  # Empty tuple means relevant to all roles
    question: str
    concepts: tuple[ConceptSpec, ...]
    reference_answer: str


# Comprehensive role-based technical & behavioral interview bank
INTERVIEW_QUESTION_BANK: tuple[QuestionTemplate, ...] = (
    # ---------------- JAVA ----------------
    QuestionTemplate(
        key="java-hashmap-internals",
        category="Java",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer", "Full Stack Developer"),
        question="How does HashMap work internally in Java 8+, and what happens during hash collisions?",
        concepts=(
            ConceptSpec("hashCode() & bucket index", ("hashcode", "bucket", "array", "index")),
            ConceptSpec("equals() key comparison", ("equals", "key comparison", "same key")),
            ConceptSpec("Collision chaining & Red-Black Tree (Java 8+)", ("collision", "linked list", "red-black", "treeify", "balanced tree")),
            ConceptSpec("Load factor & rehashing/resizing", ("load factor", "0.75", "resize", "rehash", "capacity")),
            ConceptSpec("O(1) average / O(log n) worst-case lookup", ("o(1)", "o(log n)", "constant time", "time complexity")),
        ),
        reference_answer=(
            "A Java HashMap stores entries in an array of buckets. On put(k, v), hashCode() is mixed and masked to compute a bucket index. "
            "If keys collide in the same bucket, Java uses equals() to check for an existing key and otherwise chains entries in a linked list. "
            "In Java 8+, when a bucket exceeds TREEIFY_THRESHOLD (8) and capacity >= 64, the list converts to a Red-Black tree, improving worst-case lookup from O(n) to O(log n). "
            "When size exceeds capacity * load factor (default 0.75), the table doubles and entries are rehashed."
        ),
    ),
    QuestionTemplate(
        key="java-jvm-memory-gc",
        category="Java",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer"),
        question="Explain JVM memory areas (Heap vs Stack) and how Garbage Collection works in Java.",
        concepts=(
            ConceptSpec("Stack memory (frames, local primitives/references)", ("stack", "stack frame", "local variable", "per thread")),
            ConceptSpec("Heap memory (objects, shared across threads)", ("heap", "object", "shared")),
            ConceptSpec("Generational GC (Young/Eden, Survivor, Old Gen)", ("young", "eden", "old generation", "generational", "survivor")),
            ConceptSpec("Reachability / GC Roots (mark-and-sweep)", ("gc root", "reachable", "unreachable", "mark", "sweep")),
            ConceptSpec("StackOverflowError vs OutOfMemoryError", ("stackoverflow", "outofmemory", "oom", "memory leak")),
        ),
        reference_answer=(
            "Each thread has its own JVM Stack storing call frames, local primitives, and object references; exhausting it causes StackOverflowError. "
            "All object instances live in the shared Heap; exhausting it causes OutOfMemoryError. "
            "Java's Garbage Collector reclaims objects unreachable from GC Roots (active stack references, static fields). "
            "Generational collectors like G1GC divide the heap into Young (Eden + Survivor) and Old generations because most objects die young."
        ),
    ),
    QuestionTemplate(
        key="java-strings-immutability",
        category="Java",
        difficulty="Beginner",
        roles=(),
        question="Why is String immutable in Java, and when should you use StringBuilder vs StringBuffer?",
        concepts=(
            ConceptSpec("String Constant Pool & memory sharing", ("string pool", "constant pool", "intern", "cache")),
            ConceptSpec("Thread safety & security / HashMap key caching", ("thread safe", "thread-safe", "security", "hashcode", "caching")),
            ConceptSpec("StringBuilder (mutable, fast, not thread-safe)", ("stringbuilder", "mutable", "faster", "single thread")),
            ConceptSpec("StringBuffer (synchronized, thread-safe)", ("stringbuffer", "synchronized", "thread-safe")),
        ),
        reference_answer=(
            "Java Strings are immutable so the JVM can safely share literals in the String Pool, cache hashCode() reliably for HashMap keys, "
            "ensure thread safety without locks, and protect security-sensitive strings like URLs/paths. "
            "For repeated string concatenation in loops, use StringBuilder (mutable, unsynchronized, fastest) in single-threaded code, "
            "or StringBuffer (synchronized) only when multiple threads mutate the same buffer."
        ),
    ),
    QuestionTemplate(
        key="java-concurrency-volatile-sync",
        category="Java",
        difficulty="Advanced",
        roles=("Software Developer", "Software Engineer", "Backend Developer"),
        question="What is the difference between synchronized, volatile, and ConcurrentHashMap in Java?",
        concepts=(
            ConceptSpec("volatile guarantees visibility & prevents reordering, not atomicity", ("volatile", "visibility", "main memory", "atomicity", "not atomic")),
            ConceptSpec("synchronized ensures mutual exclusion (monitor lock) & visibility", ("synchronized", "mutex", "monitor", "lock", "mutual exclusion")),
            ConceptSpec("ConcurrentHashMap fine-grained locking / CAS", ("concurrenthashmap", "cas", "bucket", "segment", "fine-grained")),
            ConceptSpec("Race condition / compound operations example", ("race condition", "i++", "atomicinteger", "compound")),
        ),
        reference_answer=(
            "volatile ensures reads/writes go straight to main memory (visibility + happens-before ordering) but does not make compound operations like count++ atomic. "
            "synchronized acquires an intrinsic monitor lock providing both mutual exclusion and visibility. "
            "ConcurrentHashMap achieves high concurrent throughput by using lock-free reads (volatile) and per-bucket CAS/synchronized updates instead of locking the whole map."
        ),
    ),
    # ---------------- DSA ----------------
    QuestionTemplate(
        key="dsa-sliding-window-vs-two-pointers",
        category="DSA",
        difficulty="Beginner",
        roles=(),
        question="When do you use Sliding Window vs Two Pointers, and how do both achieve O(n) time complexity?",
        concepts=(
            ConceptSpec("Contiguous subarray / substring constraint (Sliding Window)", ("contiguous", "subarray", "substring", "window")),
            ConceptSpec("Expand right & shrink left pointer monotonically", ("expand", "shrink", "left", "right", "monotonic")),
            ConceptSpec("Opposite-direction / fast-slow pointers on sorted arrays or lists", ("sorted", "opposite", "fast", "slow", "cycle")),
            ConceptSpec("Each element visited at most twice -> O(n)", ("o(n)", "at most twice", "linear", "amortized")),
        ),
        reference_answer=(
            "Sliding Window applies to contiguous subarrays or substrings: expand the right boundary to grow the window and shrink the left boundary whenever an invariant breaks. "
            "Two Pointers more broadly covers opposite-direction scans on sorted arrays (e.g., 2Sum/3Sum) or fast/slow pointers in linked lists. "
            "Both achieve O(n) time because each pointer only moves forward monotonically, touching each element at most twice."
        ),
    ),
    QuestionTemplate(
        key="dsa-bfs-vs-dfs-shortest-path",
        category="DSA",
        difficulty="Intermediate",
        roles=(),
        question="Compare BFS and DFS on graphs. When does BFS guarantee the shortest path, and when do you need Dijkstra?",
        concepts=(
            ConceptSpec("BFS uses Queue (level-by-level)", ("queue", "level", "fifo")),
            ConceptSpec("DFS uses Stack / Recursion (depth-first)", ("stack", "recursion", "backtrack", "depth")),
            ConceptSpec("BFS finds shortest path in unweighted graphs", ("unweighted", "shortest path", "equal weight")),
            ConceptSpec("Dijkstra (Min-Heap) for non-negative weighted edges", ("dijkstra", "weighted", "priority queue", "min-heap", "non-negative")),
            ConceptSpec("Visited tracking & O(V + E) complexity", ("visited", "o(v + e)", "o(v+e)", "cycle")),
        ),
        reference_answer=(
            "BFS explores level by level using a queue, guaranteeing the shortest path in unweighted graphs in O(V + E) time. "
            "DFS explores deeply using recursion or a stack (also O(V + E)) and excels at cycle detection, topological sorting, and connected components. "
            "When edges have non-negative weights, use Dijkstra's algorithm with a min-heap (O((V+E) log V)); for negative weights, use Bellman-Ford."
        ),
    ),
    QuestionTemplate(
        key="dsa-dp-memo-vs-tabulation",
        category="DSA",
        difficulty="Intermediate",
        roles=(),
        question="How do you recognize a Dynamic Programming problem, and how do Memoization and Tabulation compare?",
        concepts=(
            ConceptSpec("Overlapping subproblems", ("overlapping", "subproblem", "repeated")),
            ConceptSpec("Optimal substructure", ("optimal substructure", "recurrence", "state transition")),
            ConceptSpec("Top-down Memoization (recursion + cache)", ("top-down", "memoization", "recursion", "cache")),
            ConceptSpec("Bottom-up Tabulation (iterative table + space optimization)", ("bottom-up", "tabulation", "iterative", "space optimization")),
        ),
        reference_answer=(
            "A problem fits DP when it exhibits optimal substructure (optimal answer built from sub-answers) and overlapping subproblems. "
            "Top-down memoization writes natural recursion and caches results, computing only reachable states but risking stack overflow. "
            "Bottom-up tabulation fills a DP table iteratively in topological order, avoiding recursion overhead and often enabling O(1) or O(n) space optimization."
        ),
    ),
    QuestionTemplate(
        key="dsa-lru-cache-design",
        category="DSA",
        difficulty="Advanced",
        roles=("Software Developer", "Software Engineer", "Backend Developer", "Full Stack Developer"),
        question="How would you design an LRU Cache with O(1) get and put operations?",
        concepts=(
            ConceptSpec("HashMap mapping key to node reference", ("hashmap", "hash map", "dictionary", "key to node")),
            ConceptSpec("Doubly Linked List for O(1) move-to-front & eviction", ("doubly linked list", "dll", "prev", "next", "head", "tail")),
            ConceptSpec("Promote accessed node on get/put", ("most recently used", "move to front", "head", "promote")),
            ConceptSpec("Evict tail node when capacity exceeded", ("evict", "least recently used", "tail", "capacity")),
            ConceptSpec("O(1) time & O(capacity) space", ("o(1)", "constant time", "space")),
        ),
        reference_answer=(
            "Combine a HashMap (key -> Node) with a Doubly Linked List using dummy head and tail sentinels. "
            "get(key) looks up the node in O(1) via the map and moves it right after head (most recently used). "
            "put(key, value) updates or inserts at head; if size exceeds capacity, remove the node before tail (least recently used) and delete its key from the map. "
            "Both operations run in O(1) time and O(capacity) space."
        ),
    ),
    # ---------------- DBMS ----------------
    QuestionTemplate(
        key="dbms-acid-transactions",
        category="DBMS",
        difficulty="Beginner",
        roles=(),
        question="Explain the ACID properties of database transactions with a practical example.",
        concepts=(
            ConceptSpec("Atomicity (all-or-nothing rollback)", ("atomicity", "all or nothing", "rollback", "commit")),
            ConceptSpec("Consistency (constraints & invariants preserved)", ("consistency", "constraint", "invariant", "valid state")),
            ConceptSpec("Isolation (concurrent transactions don't corrupt each other)", ("isolation", "concurrent", "dirty read", "serializable", "lock")),
            ConceptSpec("Durability (committed data survives crash / WAL)", ("durability", "crash", "disk", "wal", "write-ahead")),
        ),
        reference_answer=(
            "In a bank transfer debiting A and crediting B: Atomicity ensures either both updates commit or both roll back. "
            "Consistency guarantees database rules (like non-negative balances and foreign keys) remain valid before and after the transaction. "
            "Isolation ensures concurrent transactions don't observe partial state (controlled via isolation levels / MVCC). "
            "Durability guarantees once committed, changes persist across power/crash failures via write-ahead logging (WAL)."
        ),
    ),
    QuestionTemplate(
        key="dbms-indexing-btree",
        category="DBMS",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer", "Full Stack Developer", "Data Engineer", "Data Analyst"),
        question="How do B-Tree database indexes speed up queries, and what are the trade-offs of over-indexing?",
        concepts=(
            ConceptSpec("Balanced tree O(log n) lookup & range scans", ("b-tree", "btree", "log n", "o(log n)", "range", "sorted")),
            ConceptSpec("Avoids full table scans", ("full table scan", "sequential scan", "seek")),
            ConceptSpec("Write overhead on INSERT/UPDATE/DELETE", ("write", "insert", "update", "delete", "slower writes", "overhead")),
            ConceptSpec("Extra disk/memory storage & composite index left-prefix rule", ("storage", "memory", "disk", "composite", "leftmost", "selectivity")),
        ),
        reference_answer=(
            "A B-Tree index keeps keys in sorted balanced pages so the database locates rows in O(log n) disk reads instead of scanning the entire table, supporting both equality and range queries. "
            "Over-indexing hurts INSERT/UPDATE/DELETE performance because every index must be maintained on writes, increases disk/buffer usage, and can confuse query planners. "
            "Composite indexes follow the leftmost prefix rule and work best on high-selectivity filter/join columns."
        ),
    ),
    QuestionTemplate(
        key="dbms-normalization-3nf",
        category="DBMS",
        difficulty="Intermediate",
        roles=("Software Developer", "Backend Developer", "Data Analyst", "Data Engineer"),
        question="What is database normalization (1NF, 2NF, 3NF), and when might you intentionally denormalize?",
        concepts=(
            ConceptSpec("Eliminates redundancy & update/insert/delete anomalies", ("redundancy", "anomaly", "anomalies", "duplicate")),
            ConceptSpec("1NF atomic values, 2NF no partial dependency, 3NF no transitive dependency", ("1nf", "2nf", "3nf", "atomic", "partial", "transitive")),
            ConceptSpec("Trade-off: extra JOINs on reads", ("join", "joins", "read performance")),
            ConceptSpec("Denormalization for read-heavy analytics/reporting", ("denormalize", "denormalization", "read-heavy", "analytics", "cache")),
        ),
        reference_answer=(
            "Normalization reduces data redundancy and prevents insert, update, and delete anomalies: 1NF enforces atomic columns, "
            "2NF removes partial dependencies on composite primary keys, and 3NF removes transitive dependencies between non-key columns. "
            "While normalized schemas simplify writes and integrity, read-heavy analytical workloads sometimes intentionally denormalize (or use materialized views) to avoid expensive multi-table JOINs."
        ),
    ),
    QuestionTemplate(
        key="dbms-sql-joins-window",
        category="DBMS",
        difficulty="Beginner",
        roles=("Data Analyst", "Data Engineer", "Backend Developer", "Full Stack Developer", "Software Developer"),
        question="Explain the difference between INNER JOIN, LEFT JOIN, and GROUP BY vs Window Functions in SQL.",
        concepts=(
            ConceptSpec("INNER JOIN returns only matching rows", ("inner join", "matching rows", "both tables")),
            ConceptSpec("LEFT JOIN keeps all left rows + NULLs when unmatched", ("left join", "null", "all rows from left", "unmatched")),
            ConceptSpec("GROUP BY collapses rows per group", ("group by", "collapse", "aggregate")),
            ConceptSpec("Window functions compute over partitions without collapsing rows", ("window", "over", "partition by", "row_number", "rank", "without collapsing")),
        ),
        reference_answer=(
            "INNER JOIN returns only rows with matching keys in both tables, while LEFT JOIN retains every row from the left table and fills unmatched right columns with NULL. "
            "GROUP BY collapses multiple rows into one summary row per group, whereas SQL Window Functions (e.g., ROW_NUMBER(), RANK() OVER (PARTITION BY ...)) compute running or ranked metrics while preserving individual row detail."
        ),
    ),
    # ---------------- OS ----------------
    QuestionTemplate(
        key="os-process-vs-thread",
        category="OS",
        difficulty="Beginner",
        roles=(),
        question="What is the difference between a Process and a Thread, and why is thread context switching cheaper?",
        concepts=(
            ConceptSpec("Process has isolated virtual address space", ("isolated", "address space", "memory space", "pcb")),
            ConceptSpec("Threads share heap/code/open files, separate stack & registers", ("share", "heap", "stack", "registers", "lightweight")),
            ConceptSpec("Context switch avoids TLB / page table flush for same-process threads", ("context switch", "tlb", "page table", "cheaper", "overhead")),
            ConceptSpec("IPC vs shared memory synchronization", ("ipc", "shared memory", "synchronization", "race")),
        ),
        reference_answer=(
            "A process is an executing program with its own isolated virtual address space, file descriptors, and PCB. "
            "Threads exist inside a process, sharing heap, code, and global data while keeping private stacks and CPU registers. "
            "Thread context switching is faster because the OS does not switch virtual address spaces or invalidate the TLB, though shared memory requires careful synchronization."
        ),
    ),
    QuestionTemplate(
        key="os-deadlock-coffman",
        category="OS",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer", "DevOps Engineer"),
        question="What are the four necessary conditions for a Deadlock, and how can systems prevent or resolve deadlocks?",
        concepts=(
            ConceptSpec("Mutual Exclusion", ("mutual exclusion",)),
            ConceptSpec("Hold and Wait", ("hold and wait", "hold & wait")),
            ConceptSpec("No Preemption", ("no preemption",)),
            ConceptSpec("Circular Wait", ("circular wait",)),
            ConceptSpec("Prevention (lock ordering / timeouts) or Detection/Banker's algorithm", ("lock ordering", "order", "timeout", "banker", "detect", "break")),
        ),
        reference_answer=(
            "Deadlock occurs when all four Coffman conditions hold simultaneously: Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait. "
            "In practice, systems prevent deadlocks most commonly by breaking Circular Wait via a strict global lock acquisition order, or by using lock timeouts / deadlock detectors that abort and retry a victim transaction."
        ),
    ),
    QuestionTemplate(
        key="os-virtual-memory-paging",
        category="OS",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer"),
        question="How do Virtual Memory, Paging, Page Faults, and the TLB work together?",
        concepts=(
            ConceptSpec("Virtual-to-physical address translation via Page Table", ("page table", "virtual", "physical", "frame", "translation")),
            ConceptSpec("TLB caches recent translations", ("tlb", "cache", "translation lookaside")),
            ConceptSpec("Page fault loads missing page from disk", ("page fault", "disk", "swap", "os")),
            ConceptSpec("Thrashing when working set exceeds RAM", ("thrashing", "ram", "working set", "isolation")),
        ),
        reference_answer=(
            "Virtual memory gives each process a private contiguous address space split into fixed-size pages mapped to physical RAM frames by Page Tables. "
            "The CPU's MMU checks the hardware TLB cache first for fast translation; on a page fault (page not in RAM), the OS traps, loads the page from disk, and updates the page table. "
            "Excessive page faults when active pages exceed RAM cause thrashing."
        ),
    ),
    # ---------------- COMPUTER NETWORKS ----------------
    QuestionTemplate(
        key="cn-tcp-vs-udp",
        category="Computer Networks",
        difficulty="Beginner",
        roles=(),
        question="Compare TCP and UDP. Explain the TCP 3-way handshake and give real use cases for each.",
        concepts=(
            ConceptSpec("TCP is connection-oriented & reliable (ordering, retransmission)", ("connection-oriented", "reliable", "ordered", "retransmission", "acknowledgment")),
            ConceptSpec("3-way handshake (SYN, SYN-ACK, ACK)", ("syn", "syn-ack", "ack", "3-way", "three-way")),
            ConceptSpec("Flow & congestion control", ("flow control", "congestion", "window")),
            ConceptSpec("UDP is connectionless, low-latency (video streaming, DNS, gaming)", ("udp", "connectionless", "low latency", "dns", "streaming", "gaming")),
        ),
        reference_answer=(
            "TCP is connection-oriented and establishes state via a 3-way handshake (SYN → SYN-ACK → ACK). It guarantees ordered, reliable delivery via ACKs, retransmissions, flow control, and congestion control—ideal for HTTP/HTTPS, databases, and file transfers. "
            "UDP is connectionless with minimal header overhead and no retransmission guarantees—ideal for latency-sensitive traffic like DNS lookups, VoIP, live video, and multiplayer gaming."
        ),
    ),
    QuestionTemplate(
        key="cn-http-https-tls",
        category="Computer Networks",
        difficulty="Intermediate",
        roles=("Software Developer", "Backend Developer", "Full Stack Developer", "Frontend Developer", "Cloud Engineer"),
        question="What happens step-by-step when you enter an HTTPS URL in a browser (DNS, TCP, TLS, HTTP)?",
        concepts=(
            ConceptSpec("DNS resolution to IP address", ("dns", "ip address", "resolve")),
            ConceptSpec("TCP 3-way handshake", ("tcp", "handshake", "syn")),
            ConceptSpec("TLS handshake (certificate verification + symmetric session key)", ("tls", "ssl", "certificate", "asymmetric", "symmetric", "session key")),
            ConceptSpec("Encrypted HTTP request/response & status codes", ("http", "encrypted", "get", "200", "response", "render")),
        ),
        reference_answer=(
            "First, the browser resolves the domain to an IP via DNS (checking browser/OS caches first). "
            "Next, it opens a TCP connection via the 3-way handshake, followed by a TLS handshake where the server presents its CA-signed X.509 certificate and both sides negotiate a fast symmetric session key using asymmetric cryptography. "
            "Finally, the browser sends an encrypted HTTP GET request, receives the status code/headers/body, and renders the DOM."
        ),
    ),
    QuestionTemplate(
        key="cn-rest-jwt-auth",
        category="Computer Networks",
        difficulty="Intermediate",
        roles=("Backend Developer", "Full Stack Developer", "Software Developer", "Frontend Developer"),
        question="Explain REST API design principles and how JWT authentication differs from server-side sessions.",
        concepts=(
            ConceptSpec("Stateless client-server, resource URIs & HTTP methods/status codes", ("stateless", "get", "post", "put", "delete", "idempotent", "status code")),
            ConceptSpec("JWT structure (Header.Payload.Signature) & stateless verification", ("header", "payload", "signature", "signed", "stateless")),
            ConceptSpec("Sessions store state on server/Redis via cookie ID", ("session", "cookie", "server-side", "redis", "revoke")),
            ConceptSpec("Security concerns (expiration, HTTPS, revocation, HttpOnly)", ("exp", "expiration", "revocation", "httponly", "xss", "csrf")),
        ),
        reference_answer=(
            "REST APIs model resources with clean nouns, standard HTTP verbs (GET/POST/PUT/PATCH/DELETE), proper status codes, and stateless requests. "
            "Session auth stores session state server-side and sends an opaque HttpOnly cookie ID, making instant revocation easy. "
            "JWT auth sends a cryptographically signed token (Header.Payload.Signature) verified without DB lookup, scaling horizontally well but requiring short expiry/refresh rotation for revocation."
        ),
    ),
    # ---------------- OOP ----------------
    QuestionTemplate(
        key="oop-four-pillars-polymorphism",
        category="OOP",
        difficulty="Beginner",
        roles=(),
        question="Explain the four pillars of OOP with emphasis on compile-time vs runtime polymorphism.",
        concepts=(
            ConceptSpec("Encapsulation (hiding state behind methods)", ("encapsulation", "private", "state", "getter")),
            ConceptSpec("Abstraction (exposing interface, hiding implementation)", ("abstraction", "interface", "abstract")),
            ConceptSpec("Inheritance (code reuse / is-a hierarchy)", ("inheritance", "subclass", "extends", "is-a")),
            ConceptSpec("Compile-time (overloading) vs Runtime (overriding/dynamic dispatch) polymorphism", ("overloading", "overriding", "compile-time", "runtime", "dynamic dispatch")),
        ),
        reference_answer=(
            "Encapsulation bundles data and methods while restricting direct field access. Abstraction exposes what an object does via interfaces/abstract classes while hiding internal details. "
            "Inheritance lets subclasses reuse and specialize base behavior. Polymorphism allows one interface to represent multiple types: compile-time polymorphism uses method overloading (same name, different parameters), "
            "while runtime polymorphism uses method overriding resolved via dynamic dispatch."
        ),
    ),
    QuestionTemplate(
        key="oop-solid-composition",
        category="OOP",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer", "Full Stack Developer"),
        question="Explain the SOLID principles and why engineers often prefer Composition over Inheritance.",
        concepts=(
            ConceptSpec("Single Responsibility & Open/Closed principles", ("single responsibility", "srp", "open/closed", "open-closed", "ocp")),
            ConceptSpec("Liskov Substitution, Interface Segregation, Dependency Inversion", ("liskov", "interface segregation", "dependency inversion", "dip", "lsp", "isp")),
            ConceptSpec("Composition (has-a) avoids fragile deep hierarchies", ("composition", "has-a", "coupling", "fragile", "flexible")),
            ConceptSpec("Real example (e.g. swappable strategy/provider)", ("strategy", "example", "inject", "provider", "swap")),
        ),
        reference_answer=(
            "SOLID stands for Single Responsibility (one reason to change), Open/Closed (open for extension, closed for modification), "
            "Liskov Substitution (subtypes safely replace base types), Interface Segregation (small focused interfaces), and Dependency Inversion (depend on abstractions, not concretions). "
            "Composition (has-a) is preferred over deep inheritance because you can swap behaviors at runtime (like a Strategy pattern for AI providers) with lower coupling."
        ),
    ),
    QuestionTemplate(
        key="oop-abstract-vs-interface",
        category="OOP",
        difficulty="Beginner",
        roles=(),
        question="When should you use an Abstract Class vs an Interface?",
        concepts=(
            ConceptSpec("Interface defines a capability contract & supports multiple implementation", ("contract", "multiple", "capability", "implements")),
            ConceptSpec("Abstract class shares common state/fields & base implementation", ("state", "fields", "constructor", "shared code", "single inheritance")),
            ConceptSpec("Design choice example", ("example", "is-a", "can-do", "default method")),
        ),
        reference_answer=(
            "Use an Interface to define a behavioral contract ('can-do') that unrelated classes can implement, since languages like Java allow implementing multiple interfaces. "
            "Use an Abstract Class when closely related classes ('is-a') share common instance fields, constructors, or partially implemented template methods."
        ),
    ),
    # ---------------- BEHAVIORAL & HR ----------------
    QuestionTemplate(
        key="hr-star-challenging-bug",
        category="Behavioral & HR",
        difficulty="Beginner",
        roles=(),
        question="Tell me about a challenging technical bug or project obstacle you solved. Use the STAR method.",
        concepts=(
            ConceptSpec("Situation (clear project context)", ("situation", "project", "context", "building", "working on")),
            ConceptSpec("Task (specific problem or goal)", ("task", "problem", "issue", "bug", "error", "goal")),
            ConceptSpec("Action (concrete diagnostic & engineering steps you took)", ("action", "debugged", "tested", "fixed", "implemented", "investigated", "diagnosed")),
            ConceptSpec("Result & takeaway (measurable outcome or lesson learned)", ("result", "resolved", "improved", "learned", "passed", "reduced", "outcome")),
        ),
        reference_answer=(
            "Structure your response with STAR: Situation (e.g., building PlacementPath's backend integration), Task (describe the exact failure or bottleneck), "
            "Action (walk through how you isolated root cause, tested safely without data loss, and implemented the fix), "
            "and Result (quantify the verified outcome—like passing automated tests—and share one engineering lesson you now apply proactively)."
        ),
    ),
    QuestionTemplate(
        key="hr-project-architecture-deepdive",
        category="Behavioral & HR",
        difficulty="Intermediate",
        roles=(),
        question="Walk me through your flagship resume project: architecture, key trade-off you made, and what you would improve next.",
        concepts=(
            ConceptSpec("Problem statement & end-to-end stack/architecture", ("architecture", "frontend", "backend", "database", "api", "users")),
            ConceptSpec("Specific design trade-off & reasoning", ("trade-off", "tradeoff", "decided", "instead of", "because", "alternative")),
            ConceptSpec("Security, testing, or reliability highlight", ("security", "auth", "test", "migration", "validation", "rate limit")),
            ConceptSpec("Future scalability / improvement plan", ("improve", "next", "scale", "cache", "ci/cd", "docker")),
        ),
        reference_answer=(
            "Start with a 30-second summary of who the project serves and the architecture (React frontend, FastAPI backend, PostgreSQL + Alembic). "
            "Highlight one deliberate engineering trade-off (e.g., deterministic analytics + modular AI provider fallback instead of relying solely on paid LLMs), "
            "mention verification (transactional integration tests, ownership enforcement), and close with realistic next steps like Redis caching or CI/CD."
        ),
    ),
    QuestionTemplate(
        key="hr-team-conflict-deadline",
        category="Behavioral & HR",
        difficulty="Intermediate",
        roles=(),
        question="Describe a time you disagreed with a teammate or faced a tight deadline. How did you handle it?",
        concepts=(
            ConceptSpec("Context of disagreement or tight deadline", ("team", "teammate", "deadline", "disagreed", "hackathon", "project")),
            ConceptSpec("Active listening & objective evaluation", ("listened", "discussed", "pros and cons", "compromise", "prioritized", "data")),
            ConceptSpec("Concrete action / scoped delivery", ("scoped", "split", "mvp", "communicated", "agreed", "delivered")),
            ConceptSpec("Positive outcome & collaboration lesson", ("delivered", "on time", "outcome", "learned", "trust", "collaboration")),
        ),
        reference_answer=(
            "Focus on calm, objective communication: explain the context, how you listened to your teammate's rationale and compared options against project constraints (time, maintainability, user impact), "
            "how you aligned on a clear scope or compromise, and the positive result for both the deliverable and team trust."
        ),
    ),
    QuestionTemplate(
        key="hr-why-software-role",
        category="Behavioral & HR",
        difficulty="Beginner",
        roles=(),
        question="Why are you interested in this role, and what are your key technical strengths and areas you are actively improving?",
        concepts=(
            ConceptSpec("Alignment with role responsibilities & impact", ("role", "build", "impact", "systems", "engineer", "developer")),
            ConceptSpec("Evidence-backed strengths (projects / coursework / DSA)", ("strength", "built", "project", "dsa", "backend", "full-stack", "java", "python")),
            ConceptSpec("Honest growth area with active improvement plan", ("improving", "learning", "working on", "weakness", "practice", "currently")),
        ),
        reference_answer=(
            "Connect your genuine engineering interests to the role's day-to-day work, back up 2 core strengths with concrete evidence from your projects and DSA preparation, "
            "and share one honest growth area (e.g., deepening distributed system design or advanced DP) alongside the specific steps you're already taking to improve it."
        ),
    ),
    # ---------------- SOFTWARE DEVELOPMENT ----------------
    QuestionTemplate(
        key="swdev-rest-api-idempotency-status",
        category="Software Development",
        difficulty="Intermediate",
        roles=("Software Developer", "Software Engineer", "Backend Developer", "Full Stack Developer"),
        question="How do you design clean, reliable REST APIs? Explain idempotency, proper HTTP status codes, and input validation.",
        concepts=(
            ConceptSpec("Idempotent methods (GET, PUT, DELETE vs POST)", ("idempotent", "put", "post", "get", "delete", "retry")),
            ConceptSpec("Accurate HTTP status codes (200/201/204/400/401/403/404/409/422)", ("200", "201", "400", "401", "403", "404", "409", "422", "status code")),
            ConceptSpec("Schema validation & consistent error payloads", ("validation", "schema", "pydantic", "error", "payload")),
            ConceptSpec("Pagination, filtering & statelessness", ("pagination", "stateless", "limit", "offset", "filter")),
        ),
        reference_answer=(
            "Well-designed REST APIs model resources clearly, remain stateless, and enforce strict schema validation at the boundary. "
            "GET, PUT, and DELETE are idempotent so safe client retries do not duplicate state, while POST creates resources (201) or uses an idempotency key. "
            "Return semantic HTTP codes (401 unauthenticated, 403 forbidden, 404 not found, 409 conflict, 422 validation error) and paginate collection endpoints."
        ),
    ),
    QuestionTemplate(
        key="swdev-git-testing-ci",
        category="Software Development",
        difficulty="Beginner",
        roles=(),
        question="Walk through your software engineering workflow using Git branches, automated testing, and code reviews.",
        concepts=(
            ConceptSpec("Feature branches & clean pull requests", ("branch", "pull request", "pr", "commit", "merge", "git")),
            ConceptSpec("Unit vs integration testing pyramid", ("unit test", "integration", "test", "automated", "regression")),
            ConceptSpec("CI pipeline linting & build gates", ("ci", "github actions", "lint", "build", "pipeline")),
            ConceptSpec("Code review & rollback safety", ("review", "rollback", "revert", "migration")),
        ),
        reference_answer=(
            "I develop changes on isolated feature branches with focused commits, write unit and integration tests covering happy paths and edge cases, "
            "and rely on CI checks (lint, tests, production build) before opening a pull request for review. "
            "Database changes use versioned migrations with safe rollbacks so production remains recoverable."
        ),
    ),
    # ---------------- PROJECT-BASED ----------------
    QuestionTemplate(
        key="project-architecture-tradeoffs",
        category="Project-Based",
        difficulty="Intermediate",
        roles=(),
        question="Walk me through the architecture of your strongest project. What design trade-offs did you make and what would you improve at 10x scale?",
        concepts=(
            ConceptSpec("End-to-end architecture (client, API, database, auth)", ("architecture", "frontend", "backend", "database", "api", "auth")),
            ConceptSpec("Concrete personal ownership & contributions", ("i built", "i designed", "implemented", "my role", "owned")),
            ConceptSpec("Explicit technical trade-off & reasoning", ("trade-off", "tradeoff", "chose", "because", "alternative", "instead of")),
            ConceptSpec("Scaling bottleneck & concrete next improvement", ("scale", "index", "cache", "redis", "queue", "bottleneck", "latency")),
        ),
        reference_answer=(
            "Start with a 30-second problem statement and component flow (client → API/service layer → relational database). "
            "Highlight the modules you personally designed, explain one real trade-off (e.g., PostgreSQL JSONB + relational FKs over NoSQL for transactional integrity), "
            "and identify realistic 10x scaling improvements like query indexing, Redis caching, and background workers."
        ),
    ),
    QuestionTemplate(
        key="project-hardest-bug-debugged",
        category="Project-Based",
        difficulty="Intermediate",
        roles=(),
        question="Describe the hardest technical bug or failure you encountered in one of your projects and how you diagnosed and fixed it.",
        concepts=(
            ConceptSpec("Clear symptom & reproduction steps", ("symptom", "reproduce", "error", "bug", "failed", "crash")),
            ConceptSpec("Systematic root-cause diagnosis (logs, profiler, tests)", ("root cause", "logs", "debug", "trace", "inspect", "isolated")),
            ConceptSpec("Permanent fix & preventive test/guardrail", ("fixed", "test", "prevent", "constraint", "validation", "regression")),
        ),
        reference_answer=(
            "State the observable failure and how you reproduced it reliably, explain the hypothesis-driven investigation (logs, DB constraints, network traces) "
            "that isolated the root cause rather than masking symptoms, and conclude with the clean fix plus the automated test or constraint added to prevent regressions."
        ),
    ),
    # ---------------- HR ----------------
    QuestionTemplate(
        key="hr-self-introduction",
        category="HR",
        difficulty="Beginner",
        roles=(),
        question="Tell me about yourself in 60–90 seconds tailored for a software developer placement interview.",
        concepts=(
            ConceptSpec("Academic background & core technical focus", ("b.tech", "computer science", "student", "degree", "software", "engineering")),
            ConceptSpec("1–2 concrete projects or engineering highlights", ("project", "built", "developed", "api", "application", "stack")),
            ConceptSpec("Preparation discipline & role alignment", ("dsa", "problem solving", "role", "excited", "looking forward", "team")),
        ),
        reference_answer=(
            "Follow a Present → Proof → Future structure: introduce your degree and engineering focus, highlight 1–2 real projects and technical strengths "
            "with your specific contributions, and close by explaining why this role matches the systems and impact you want to build."
        ),
    ),
    QuestionTemplate(
        key="hr-strengths-growth-areas",
        category="HR",
        difficulty="Beginner",
        roles=(),
        question="What are your biggest strengths and one genuine area of improvement you are actively working on?",
        concepts=(
            ConceptSpec("Evidence-backed strength from real work", ("strength", "example", "project", "consistent", "debug", "built")),
            ConceptSpec("Honest non-cliché growth area", ("weakness", "improve", "learning", "working on", "gap", "challenge")),
            ConceptSpec("Concrete active improvement habit", ("practice", "daily", "feedback", "review", "currently", "steps")),
        ),
        reference_answer=(
            "Pick 2 genuine strengths backed by real examples (e.g., structured debugging and clean API design). "
            "For your growth area, avoid clichés—name a real skill you are sharpening (e.g., speaking concisely under interview time pressure or optimizing DP transitions) "
            "and share the measurable routine you use to improve it."
        ),
    ),
    # ---------------- BEHAVIORAL ----------------
    QuestionTemplate(
        key="behav-deadline-pressure-star",
        category="Behavioral",
        difficulty="Intermediate",
        roles=(),
        question="Tell me about a time you faced a tight deadline or unexpected scope change on a project. How did you handle it?",
        concepts=(
            ConceptSpec("Situation & stakes clearly framed (S/T)", ("situation", "deadline", "project", "scope", "team", "goal")),
            ConceptSpec("Prioritization & trade-off actions you took (A)", ("prioritized", "mvp", "communicated", "split", "focused", "action")),
            ConceptSpec("Concrete outcome & takeaway (R)", ("result", "delivered", "on time", "learned", "outcome")),
        ),
        reference_answer=(
            "Use the STAR method: describe the project deadline and sudden constraint, explain how you triaged must-have deliverables vs. nice-to-haves "
            "and communicated transparently with teammates, and finish with the verified outcome and what you changed in your planning afterward."
        ),
    ),
    QuestionTemplate(
        key="behav-team-disagreement-star",
        category="Behavioral",
        difficulty="Intermediate",
        roles=(),
        question="Describe a technical disagreement you had with a teammate. How did you resolve it constructively?",
        concepts=(
            ConceptSpec("Objective context without blaming teammates", ("teammate", "disagreed", "approach", "design", "option")),
            ConceptSpec("Data/prototype-driven evaluation & active listening", ("listened", "compared", "benchmark", "pros and cons", "trade-off", "prototype")),
            ConceptSpec("Aligned resolution & team outcome", ("agreed", "resolved", "compromise", "result", "learned")),
        ),
        reference_answer=(
            "Focus on the technical problem rather than personalities: explain both approaches fairly, describe how you compared concrete criteria "
            "(maintainability, latency, timeline) or built a small proof-of-concept, and share how the team aligned and delivered the final solution."
        ),
    ),
    # ---------------- JAM & COMMUNICATION ----------------
    QuestionTemplate(
        key="jam-ai-software-engineering",
        category="JAM & Communication",
        difficulty="Beginner",
        roles=(),
        question="JAM (Just-A-Minute): Deliver a structured 60-second response on 'How should software engineers use AI coding assistants responsibly?'",
        concepts=(
            ConceptSpec("Clear opening thesis / stance", ("thesis", "believe", "ai", "assistants", "productivity", "tool")),
            ConceptSpec("2–3 structured supporting points (speed vs verification)", ("first", "second", "verify", "test", "security", "review", "hallucination")),
            ConceptSpec("Concise concluding takeaway", ("conclusion", "summary", "therefore", "overall", "responsible")),
        ),
        reference_answer=(
            "Open with a crisp 1-sentence thesis: AI assistants accelerate boilerplate and exploration, but engineers remain accountable for correctness and security. "
            "Support with two concrete points: always verify generated code with tests/code review, and never paste secrets or unverified claims into prompts. "
            "Close with a clear takeaway summarizing disciplined engineering ownership."
        ),
    ),
    QuestionTemplate(
        key="jam-explaining-tech-to-nontech",
        category="JAM & Communication",
        difficulty="Intermediate",
        roles=(),
        question="JAM / Communication: Explain 'What an API and Database Index do' to a non-technical stakeholder in under 90 seconds.",
        concepts=(
            ConceptSpec("Accessible real-world analogy (menu/waiter, book index)", ("analogy", "like", "waiter", "menu", "book", "table of contents", "example")),
            ConceptSpec("Plain-language business benefit (speed, reliability)", ("faster", "seconds", "reliable", "connect", "search", "user")),
            ConceptSpec("Zero unnecessary jargon & clean closing", ("simply", "means", "summary", "overall", "result")),
        ),
        reference_answer=(
            "Use familiar analogies: an API is like a restaurant waiter carrying structured orders between the customer (app) and kitchen (server), "
            "while a database index is like the index at the back of a textbook—letting the system jump straight to the right page instead of flipping every page. "
            "Connect both to business value: faster load times and safer integration between apps."
        ),
    ),
)

QUESTION_BY_KEY: dict[str, QuestionTemplate] = {q.key: q for q in INTERVIEW_QUESTION_BANK}

DEPTH_SIGNAL_WORDS: set[str] = {
    "example", "for instance", "e.g.", "o(1)", "o(n)", "o(log n)", "o(v + e)",
    "o(v+e)", "complexity", "trade-off", "tradeoff", "edge case", "advantage",
    "disadvantage", "compared to", "whereas", "because", "therefore", "step",
    "first", "second", "finally", "result", "learned", "measured", "percent", "%",
}

NON_ANSWER_PHRASES: tuple[str, ...] = (
    "i don't know",
    "i dont know",
    "idk",
    "no idea",
    "not sure",
    "skip",
    "pass",
)


def select_questions_for_session(
    target_role: str,
    category: str,
    difficulty: str,
    question_count: int,
    recently_seen_keys: set[str],
) -> list[QuestionTemplate]:
    resolved_role = resolve_role_key(target_role)
    pool = list(INTERVIEW_QUESTION_BANK)

    if category != "Mixed":
        pool = [q for q in pool if q.category == category]

    if difficulty != "Mixed":
        diff_pool = [q for q in pool if q.difficulty == difficulty]
        if len(diff_pool) >= min(question_count, len(pool)):
            pool = diff_pool

    # Prioritize: 1) unseen questions, 2) role-matching questions, 3) balanced category spread
    def sort_key(q: QuestionTemplate) -> tuple[int, int, str]:
        seen_rank = 1 if q.key in recently_seen_keys else 0
        role_rank = 0 if (not q.roles or resolved_role in q.roles) else 1
        return (seen_rank, role_rank, q.key)

    pool.sort(key=sort_key)

    if category == "Mixed":
        # Pick round-robin across distinct categories for realistic full-loop interview feel
        by_cat: dict[str, list[QuestionTemplate]] = defaultdict(list)
        for q in pool:
            by_cat[q.category].append(q)

        ordered_cats = [
            "DSA",
            "Java",
            "OOP",
            "DBMS",
            "OS",
            "Computer Networks",
            "Behavioral & HR",
        ]
        selected: list[QuestionTemplate] = []
        while len(selected) < question_count:
            added_any = False
            for cat in ordered_cats:
                if by_cat[cat] and len(selected) < question_count:
                    selected.append(by_cat[cat].pop(0))
                    added_any = True
            if not added_any:
                break
        return selected

    return pool[:question_count]


def evaluate_interview_answer(
    question: QuestionTemplate,
    user_answer: str,
) -> dict[str, object]:
    cleaned = user_answer.strip()
    lower = cleaned.lower()
    words = re.findall(r"\S+", cleaned)
    word_count = len(words)

    is_non_answer = word_count < 8 and any(phrase in lower for phrase in NON_ANSWER_PHRASES)

    # 1. Key Concept Coverage (55%)
    matched: list[str] = []
    missed: list[str] = []
    for concept in question.concepts:
        if any(alias in lower for alias in concept.aliases):
            matched.append(concept.label)
        else:
            missed.append(concept.label)

    if is_non_answer:
        concept_score = 0
        clarity_score = 10
        depth_score = 0
    else:
        total_concepts = max(1, len(question.concepts))
        concept_score = round((len(matched) / total_concepts) * 100)

        # 2. Clarity & Structure (25%)
        sentence_count = len([s for s in re.split(r"[.!?\n]+", cleaned) if s.strip()])
        if 40 <= word_count <= 260:
            length_pts = 55
        elif 20 <= word_count < 40 or 260 < word_count <= 400:
            length_pts = 35
        elif 10 <= word_count < 20:
            length_pts = 20
        else:
            length_pts = 10

        structure_pts = min(45, sentence_count * 15)
        clarity_score = min(100, length_pts + structure_pts)

        # 3. Technical Depth & Examples (20%)
        depth_hits = sum(1 for sig in DEPTH_SIGNAL_WORDS if sig in lower)
        has_numbers_or_complexity = bool(re.search(r"o\([^)]+\)|\d+%|\d+\s*(ms|mb|s|x)", lower))
        depth_score = min(
            100,
            depth_hits * 22 + (25 if has_numbers_or_complexity else 0) + (15 if word_count >= 50 else 0),
        )

    overall_score = round(
        0.55 * concept_score + 0.25 * clarity_score + 0.20 * depth_score
    )

    tips: list[str] = []
    if missed:
        tips.append(f"Explicitly cover: {', '.join(missed[:3])}.")
    if word_count < 30:
        tips.append("Expand your answer to 3–5 clear sentences explaining both 'how' and 'why'.")
    if depth_score < 50:
        if question.category == "Behavioral & HR":
            tips.append("Include a concrete Situation, your specific Action, and a measurable Result (STAR).")
        else:
            tips.append("Strengthen depth with a concrete example, time/space complexity, or design trade-off.")
    if not tips:
        tips.append("Strong, well-structured explanation—practice delivering it aloud cleanly in under 90 seconds.")

    if overall_score >= 80:
        feedback = (
            f"Strong answer ({overall_score}/100). You covered {len(matched)} of {len(question.concepts)} core concepts "
            "with clear structure and solid technical depth."
        )
    elif overall_score >= 55:
        feedback = (
            f"Solid foundation ({overall_score}/100). You hit {len(matched)} of {len(question.concepts)} key concepts, "
            "and adding the missed details below will make your response interview-ready."
        )
    else:
        feedback = (
            f"Needs deeper preparation ({overall_score}/100). You covered {len(matched)} of {len(question.concepts)} key concepts. "
            "Review the model reference answer below and retry explaining each missed concept in your own words."
        )

    provider_used = "deterministic_fallback"

    # Optional LLM coaching enhancement ONLY when external AI provider is configured
    external = _resolve_external_provider()
    if external is not None and not is_non_answer:
        try:
            ai_res = external.generate(
                system_prompt=(
                    "You are a concise technical interviewer giving 1 sentence of constructive coaching "
                    "on a student's mock interview answer. Do not change the numeric score."
                ),
                history=[],
                user_message=(
                    f"Question ({question.category}): {question.question}\n"
                    f"Student answer: {cleaned[:1200]}\n"
                    f"Missed concepts: {', '.join(missed) or 'None'}\n"
                    "Give one specific coaching tip."
                ),
            )
            if ai_res.content:
                tips.append(ai_res.content[:280])
                provider_used = ai_res.provider
        except AIProviderError:
            pass

    return {
        "score": overall_score,
        "concept_coverage_score": concept_score,
        "clarity_structure_score": clarity_score,
        "depth_examples_score": depth_score,
        "matched_concepts": matched,
        "missed_concepts": missed,
        "feedback": feedback,
        "improvement_tips": tips[:4],
        "evaluation_provider": provider_used,
    }


def finalize_session_summary(session: MockInterviewSession) -> None:
    answered = [a for a in session.answers if a.score is not None]
    session.answered_questions = len(answered)

    if not answered:
        session.average_score = 0
        session.strengths = []
        session.improvement_areas = ["Answer at least one question to generate strengths and feedback."]
        session.overall_feedback = "Session ended with no submitted answers."
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        return

    avg_score = round(sum(a.score or 0 for a in answered) / len(answered))
    session.average_score = avg_score

    by_cat: dict[str, list[int]] = defaultdict(list)
    all_missed: list[str] = []
    for ans in answered:
        by_cat[ans.category].append(ans.score or 0)
        all_missed.extend(ans.missed_concepts or [])

    strengths = [
        f"{cat} ({round(sum(scores) / len(scores))}/100)"
        for cat, scores in by_cat.items()
        if (sum(scores) / len(scores)) >= 70
    ]
    improvements = [
        f"Strengthen {cat} ({round(sum(scores) / len(scores))}/100)"
        for cat, scores in by_cat.items()
        if (sum(scores) / len(scores)) < 70
    ]
    if all_missed and len(improvements) < 4:
        improvements.append(f"Review missed concepts: {', '.join(dict.fromkeys(all_missed[:4]))}")

    if avg_score >= 80:
        summary = (
            f"Excellent mock interview performance ({avg_score}/100 across {len(answered)} questions) "
            f"for {session.target_role}. Keep refining concise delivery and edge-case examples."
        )
    elif avg_score >= 60:
        summary = (
            f"Good progress ({avg_score}/100 across {len(answered)} questions) for {session.target_role}. "
            "Focus on closing the specific missed technical concepts highlighted below."
        )
    else:
        summary = (
            f"Early practice baseline ({avg_score}/100 across {len(answered)} questions). "
            "Study the model answers for your lowest-scoring topics and retake a focused round."
        )

    session.strengths = strengths[:4]
    session.improvement_areas = improvements[:4]
    session.overall_feedback = summary
    session.status = "completed"
    session.completed_at = datetime.now(timezone.utc)


def serialize_session(session: MockInterviewSession) -> MockInterviewSessionResponse:
    serialized_answers = [
        MockInterviewAnswerResponse(
            id=ans.id,
            question_order=ans.question_order,
            question_key=ans.question_key,
            category=ans.category,
            difficulty=ans.difficulty,
            question_text=ans.question_text,
            user_answer=ans.user_answer,
            score=ans.score,
            concept_coverage_score=ans.concept_coverage_score,
            clarity_structure_score=ans.clarity_structure_score,
            depth_examples_score=ans.depth_examples_score,
            matched_concepts=list(ans.matched_concepts or []),
            missed_concepts=list(ans.missed_concepts or []),
            feedback=ans.feedback,
            improvement_tips=list(ans.improvement_tips or []),
            # Reveal reference answer once answered or when session is completed
            reference_answer=(
                ans.reference_answer
                if (ans.answered_at is not None or session.status == "completed")
                else None
            ),
            evaluation_provider=ans.evaluation_provider,
            answered_at=ans.answered_at,
        )
        for ans in sorted(session.answers, key=lambda a: a.question_order)
    ]

    return MockInterviewSessionResponse(
        id=session.id,
        target_role=session.target_role,
        category=session.category,
        difficulty=session.difficulty,
        status=session.status,
        total_questions=session.total_questions,
        answered_questions=session.answered_questions,
        average_score=session.average_score,
        overall_feedback=session.overall_feedback,
        strengths=list(session.strengths or []),
        improvement_areas=list(session.improvement_areas or []),
        evaluation_provider=session.evaluation_provider,
        started_at=session.started_at,
        completed_at=session.completed_at,
        answers=serialized_answers,
    )


def build_interview_analytics(
    db: Session,
    user: User,
) -> InterviewAnalyticsResponse:
    sessions = list(
        db.scalars(
            select(MockInterviewSession)
            .where(MockInterviewSession.user_id == user.id)
            .order_by(MockInterviewSession.started_at.desc(), MockInterviewSession.id.desc())
            .limit(30)
        ).all()
    )

    answers = list(
        db.scalars(
            select(MockInterviewAnswer).where(
                MockInterviewAnswer.user_id == user.id,
                MockInterviewAnswer.score.is_not(None),
            )
        ).all()
    )

    completed_sessions = [s for s in sessions if s.status == "completed" and s.average_score is not None]
    overall_avg = (
        round(sum(a.score or 0 for a in answers) / len(answers))
        if answers
        else None
    )
    best_score = (
        max((s.average_score or 0) for s in completed_sessions)
        if completed_sessions
        else None
    )

    cat_scores: dict[str, list[int]] = defaultdict(list)
    for ans in answers:
        cat_scores[ans.category].append(ans.score or 0)

    category_performance: list[CategoryPerformanceItem] = []
    for cat in INTERVIEW_CATEGORIES:
        if cat == "Mixed":
            continue
        scores = cat_scores.get(cat, [])
        if not scores:
            continue
        avg = round(sum(scores) / len(scores))
        band = "Strong" if avg >= 75 else "Developing" if avg >= 50 else "Needs Focus"
        category_performance.append(
            CategoryPerformanceItem(
                category=cat,
                questions_answered=len(scores),
                average_score=avg,
                band=band,
            )
        )

    category_performance.sort(key=lambda item: (-item.average_score, item.category))
    weakest_cat = (
        min(category_performance, key=lambda item: item.average_score).category
        if category_performance
        else None
    )

    trend_sessions = list(reversed(completed_sessions[:12]))
    score_trend = [
        SessionTrendPoint(
            session_label=f"#{idx + 1}",
            session_id=s.id,
            category=s.category,
            average_score=s.average_score or 0,
            completed_at=(s.completed_at or s.started_at).strftime("%b %d"),
        )
        for idx, s in enumerate(trend_sessions)
    ]

    recent = [
        MockInterviewSessionSummary(
            id=s.id,
            target_role=s.target_role,
            category=s.category,
            difficulty=s.difficulty,
            status=s.status,
            total_questions=s.total_questions,
            answered_questions=s.answered_questions,
            average_score=s.average_score,
            started_at=s.started_at,
            completed_at=s.completed_at,
        )
        for s in sessions[:15]
    ]

    return InterviewAnalyticsResponse(
        default_target_role=resolve_role_key(user.target_role),
        available_roles=list(ROLE_SKILL_BENCHMARKS.keys()),
        available_categories=list(INTERVIEW_CATEGORIES),
        total_sessions=len(sessions),
        completed_sessions=len(completed_sessions),
        total_evaluated_answers=len(answers),
        overall_average_score=overall_avg,
        best_session_score=best_score,
        weakest_category=weakest_cat,
        category_performance=category_performance,
        score_trend=score_trend,
        recent_sessions=recent,
        rubric_note=RUBRIC_NOTE,
    )


def list_catalog_questions(
    category: str | None = None,
) -> list[InterviewCatalogQuestionResponse]:
    items = INTERVIEW_QUESTION_BANK
    if category and category != "Mixed":
        items = tuple(q for q in items if q.category == category)
    return [
        InterviewCatalogQuestionResponse(
            key=q.key,
            category=q.category,
            difficulty=q.difficulty,
            question=q.question,
            reference_answer=q.reference_answer,
            key_concepts=[c.label for c in q.concepts],
        )
        for q in items
    ]
