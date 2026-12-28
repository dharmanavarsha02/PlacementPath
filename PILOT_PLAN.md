# PlacementPath 2.0 — Controlled Student Pilot Plan (5–10 Volunteers)

> **Scope:** Small, opt-in pilot with 5–10 volunteer computer science / engineering students to validate real-world usability, daily workflow usefulness, and edge cases before any wider deployment. No automated outreach to students, faculty, or college authorities is performed by the platform.

---

## 1. Pilot Objectives
1. Validate whether new students understand **what to study today** within 10 seconds of finishing onboarding.
2. Verify that daily preparation plans, direct external coding/learning links, and spaced-repetition revisions fit realistically into students' daily schedules (`30–120 min/day`).
3. Evaluate clarity and usefulness of **ATS Resume Builder + PDF Export**, **JD Matcher**, **11-Domain Interview Practice Studio**, and **Company Prep**.
4. Identify real UX friction, broken external links, mobile responsiveness edge cases, and feature gaps before considering public production hosting.

---

## 2. Volunteer Onboarding Instructions (Manual Opt-In)
1. Share the controlled pilot URL and a brief privacy notice explaining that the pilot uses a staging database and deterministic AI Mentor mode (no external AI API receives resume data unless explicitly enabled).
2. Ask each volunteer to register an account with their email and complete the **5-step Onboarding Wizard** honestly (selecting their real target role, skill levels, available daily study minutes, and preferred tracks).
3. Remind students:
   - Never enter external platform passwords (LeetCode/HackerRank/GFG only accept public usernames or profile links).
   - Never upload sensitive government IDs or confidential documents; upload only standard student resumes if testing PDF analysis.

---

## 3. Suggested 7-Day Pilot Testing Activities
- **Day 1 (Onboarding & Dashboard):** Complete 5-step onboarding, inspect Today's Preparation Plan, click `Start ↗` on 2 external links, complete 1 task, reschedule 1 task, and verify daily progress updates.
- **Day 2 (My Preparation & Spaced Repetition):** Open **My Preparation → DSA → Hashing**, complete 1 concept guide, solve 1 LeetCode problem externally, record an **Assisted** attempt, and verify the scheduled 3-day revision on Dashboard & My Progress.
- **Day 3 (Development & Communication Tracks):** Log 1 custom Development milestone and 1 Communication practice reflection.
- **Day 4 (AI Mentor Studio):** Ask 2 contextual questions in **AI Mentor Chat**, try `Light Day` or `Exam Period` mode in **Smart Planner**, test Stages 1–3 of **Guided DSA Coach**, and review **Weekly Review**.
- **Day 5 (Resume Builder & JD Match):** Create a resume in **My Profile → Resume Builder**, reorder sections, review & approve/dismiss suggestions, export PDF and inspect readability, then paste a real internship JD into **Resume Analysis → JD Matcher**.
- **Day 6 (Interview Studio & Opportunities):** Record 2 written answers in **Interview Preparation → Practice Studio**, flag 1 for reattempt, track 1 real opportunity in **Opportunities → Applications**, and generate 1 **Company Prep** plan.
- **Day 7 (Mobile & Persistence Check):** Log out, log back in on a phone browser (`~390px` width), verify all progress persisted, and submit the feedback form.

---

## 4. Pilot Feedback Questionnaire
Rate each item 1–5 and add brief comments:
1. *Dashboard Clarity:* Did you immediately understand what to study today?
2. *Daily Plan Realism:* Did generated tasks match your available time and skill level?
3. *External Links & Tracking:* Were the coding/learning links specific and helpful, and was attempt logging smooth?
4. *AI Mentor Usefulness:* Were the recorded facts and recommendations accurate and actionable?
5. *Career Hub Value:* Were the Resume Builder PDF export, JD Matcher, Interview Studio, and Company Prep genuinely helpful?
6. *Open Questions:* What confused you most? Which single improvement would make you use PlacementPath daily?

---

## 5. Bug Reporting Process
Volunteers submit issues via a simple shared bug template (GitHub Issues or private pilot form) including:
- Page / tab name and device/viewport (Desktop vs Mobile)
- Steps to reproduce + expected vs. actual behavior
- Screenshot (redacting personal contact details)
- Approximate timestamp (matched against structured backend latency/status logs)

---

## 6. Privacy & Data Handling
- Pilot accounts are strictly isolated per student (`user_id == current_user.id`).
- Pilot administrators do **not** inspect private student resumes, AI chats, or mock interview answers without explicit student consent when debugging a reported bug.
- Volunteers may request deletion of their pilot account and uploaded resume at any time at the end of the 7-day pilot.

---

## 7. Pilot Success Criteria & Prioritization Rubric
**Success Criteria:**
- `>= 80%` of volunteers complete 5-step onboarding without external assistance.
- `>= 80%` export a clean, readable ATS PDF and complete at least 1 coding attempt + 1 interview practice attempt.
- `0` cross-account data leaks, `0` unhandled HTTP 500 errors, and `0` broken primary navigation flows.

**Issue Prioritization After Pilot:**
- **P0 (Fix Immediately):** Auth/isolation bugs, data loss, HTTP 500 errors, broken PDF export.
- **P1 (Fix Before Wider Rollout):** Broken external curriculum URLs, confusing onboarding/dashboard UX, mobile overflow or form bugs.
- **P2 (Backlog):** Additional ATS templates, extra coding problems/interview domains, optional live LLM evaluation.
