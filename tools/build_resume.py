#!/usr/bin/env python3
"""Single-source résumé builder.

One set of facts, several framings. Every output is derived from the data in this file,
so no format can drift from another:

    README.md                                 GitHub landing page (default framing)
    adam-steinberger-resume{-variant}.txt     plain text, for ATS paste boxes
    adam-steinberger-resume{-variant}.docx    Word, with document properties set
    adam-steinberger-resume{-variant}.pdf     via headless Chrome, with PDF metadata set
    resume.json                               JSON Resume (https://jsonresume.org/schema)
    llms.txt                                  plain summary for LLM crawlers (https://llmstxt.org)
    CITATION.cff                              "Cite this repository" metadata
    profile.jsonld                            schema.org Person, with the engagements as offers
    SERVICES.md                               fixed-scope engagements: scope, proof and price
    freelance/upwork.md, freelance/fiverr-pro.md   platform copy, checked against field limits

Variants are target audiences (open source, non-profit, academia, government or military,
freelance, industry). They change the title, summary, highlights, skill order and which bullets
appear. They never change a fact. Bullets are written once, in EXPERIENCE, and referenced by key.

Sources of truth: LinkedIn profile export (2026-08-18), vibewithadam.matthewsteinberger.com,
GitHub, PyPI, and the-vibey-project/vibey at vibey-v4.2.0 (vibey figures measured 2026-10-07:
86 ADRs, 25 releases, 596 merged PRs, 149-plugin skills marketplace, chaos test at
tests/infrastructure/db/test_chaos.py, 100% branch-coverage floors in ci.yml).
engineering-influence figures measured 2026-12-05 at v1.0.1 (first commit 2026-11-03, v1.0.0
2026-11-25): 56,606 lines under src/, 5,108 test functions, 18 ADRs, fail_under = 100 with branch
coverage in pyproject.toml. Arcadia figures measured 2026-12-13 at origin/develop 89aa979 (public, MIT; 12 commits
because it starts a fresh history, ADR 0013): 45,134 non-test lines of TypeScript, 156 test files, 1,167 it/test
declarations, 14 ADRs, 100% per-package coverage floors in vitest.config.ts. Learn with Adam figures measured the same
day at 740f6b2 (private repository; the live site is public): 223 commits from 2026-12-09 to 2026-12-13, 43,231
non-test lines, 148 test files, 1,105 it/test declarations, 11 ADRs, six courses and 135 lessons in
content/generated (38 + 11 + 5 + 27 + 16 + 38; the 2-lesson demo is excluded), and the 404 CPU change (38 to 55 ms
down to 0 to 3 ms) from ADR 0001 and the perf commit. "9 to 12 hours per book" is the author's own measurement of a full
run, not something recorded in the repository. No invented metrics. When a figure changes, change it here and rebuild.

Usage:
    python tools/build_resume.py [OUT_DIR] [--no-pdf]
    python tools/build_resume.py [OUT_DIR] --federal [--final] [--no-pdf]

PDF output needs Google Chrome (or set CHROME=/path/to/chrome) and pypdf for metadata.

--federal builds ONLY the private résumé for a USAJOBS announcement into OUT_DIR/applications/...,
which is git-ignored, and leaves every public output untouched. It follows the announcement's
format rules (two pages, 10pt+ Arial, 0.5in margins, no links, MM/DD/YYYY dates, hours per week).
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = ARGS[0] if ARGS else "."
MAKE_PDF = "--no-pdf" not in sys.argv
APP = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--application=")), "irs")
FEDERAL = "--federal" in sys.argv or any(a.startswith("--application=") for a in sys.argv)  # private application résumé
FINAL = "--final" in sys.argv       # with --federal: fail while any date or hours figure is still a placeholder

REPO = "https://github.com/adammatthewsteinberger/resume"
RAW = "https://raw.githubusercontent.com/adammatthewsteinberger/resume/HEAD"
SITE = "https://vibewithadam.matthewsteinberger.com"
VIBEY = "https://github.com/the-vibey-project/vibey"
VIBEY_DOCS = "https://the-vibey-project.github.io/vibey/main/"
VIBEY_PYPI = "https://pypi.org/project/vibey-engine/"
PAPER_URL = "https://the-vibey-project.github.io/vibey/main/paper.pdf"
EI = "https://github.com/adammatthewsteinberger/engineering-influence"
EI_PYPI = "https://pypi.org/project/engineering-influence/"
ARCADIA = "https://github.com/the-vibey-project/arcadia"
LEARN = "https://learnwithadam.matthewsteinberger.com"
JOIN_ME = SITE + "/join-me"

# ---------------------------------------------------------------- identity
NAME = "Adam Matthew Steinberger"
EMAIL = "adam@matthewsteinberger.com"
PHONE = "+1-864-517-4117"
CITY, REGION, COUNTRY = "Albany", "NY", "US"  # primary base, for structured fields
LOCALE = "Albany, NY · Greenville, SC · US remote"
PROFILES = [
    ("LinkedIn", "adammatthewsteinberger", "https://www.linkedin.com/in/adammatthewsteinberger/"),
    ("GitHub", "adammatthewsteinberger", "https://github.com/adammatthewsteinberger"),
]
CONTACT = [
    (LOCALE, None),
    (PHONE, "tel:+18645174117"),
    (EMAIL, f"mailto:{EMAIL}"),
    ("linkedin.com/in/adammatthewsteinberger", PROFILES[0][2]),
    ("github.com/adammatthewsteinberger", PROFILES[1][2]),
    ("vibewithadam.matthewsteinberger.com", SITE),
]

# ---------------------------------------------------------------- experience (the canon)
# Inline markup: **bold** for the scannable handle and the outcome worth catching,
# *italic* for titles, _muted_ for qualifiers such as (sole architect, ~54k lines).
# Dates are YYYY-MM or YYYY; end=None means Present.
EXPERIENCE = [
    {
        "key": "vibey", "org": "The Vibey Project (open source)", "loc": "Greenville, SC",
        "role": "Creator and maintainer", "start": "2026-08", "end": None,
        "url": VIBEY, "kind": "project", "project": "vibey",
        "keywords": ["agent orchestration", "PostgreSQL", "Python", "MIT"],
        "bullets": {
            "what": "**vibey & krypton** _(MIT; on PyPI as vibey-engine)_. Built as a Claude Code and Codex replacement: "
                    "completely free, censorship-free, and open to everyone. Writes code the way a principal software "
                    "engineer does so users get rigorous, production-grade quality instead of code slop, completely "
                    "free of charge—architected as an AGI platform with superintelligence coming soon.",
            "ledger": "**Nothing is lost when an agent dies.** Every decision, finding and handoff is a row in an "
                      "append-only PostgreSQL ledger. Workers claim jobs under SKIP LOCKED leases, and a handoff to "
                      "another vendor must pass a model-free no-loss check or it retries, escalates or waits for a "
                      "person. A chaos test runs 500 jobs on 8 workers, crashes a fifth of them mid-job, and passes "
                      "only if **no job is lost or run twice**.",
            "gates": "**Held to its own gates.** 100% branch-coverage floors in CI, 86 architecture decision records, "
                     "and a Helm chart (KEDA, kopf operator) installed on minikube in CI. In its first two months: 596 "
                     "merged pull requests and 25 releases. The design is a paper; the documentation is a book.",
        },
    },
    {
        "key": "ei", "org": "engineering-influence (open source)", "loc": "Greenville, SC",
        "role": "Creator and maintainer", "start": "2026-11", "end": None,
        "url": EI, "kind": "project", "project": "engineering-influence",
        "keywords": ["book generation", "pipeline orchestration", "Python", "MIT"],
        "bullets": {
            "what": "**engineering-influence** _(MIT; on PyPI)_. Writes a complete book on a free local model and "
                    "builds the KDP package: **9 to 12 hours per book**, resumable after a crash, reviewed by a "
                    "person before publication. A 100% branch-coverage gate; **stable 1.0 in three weeks.**",
        },
    },
    {
        "key": "arcadia", "org": "Arcadia (open source)", "loc": "Greenville, SC",
        "role": "Creator and maintainer", "start": "2026-12", "end": None,
        "url": ARCADIA, "kind": "project", "project": "arcadia",
        "keywords": ["course platform", "Cloudflare Workers", "TypeScript", "MIT"],
        "bullets": {
            "what": "**Arcadia** _(MIT)_. The open-source engine behind Learn with Adam: your own course site, free to "
                    "run at **$0 a month** on Cloudflare's free plan. Turns Markdown, DOCX, EPUB or LaTeX into lessons "
                    "with graded practice, a daily review, quizzes, grades and verifiable certificates.",
            "config": "**One file makes it yours.** Name, colours, prices, categories and legal names live in one "
                      "type-checked `arcadia.config.ts`; the build stops on a typo, and a guided setup writes it. "
                      "About 45k lines of TypeScript, 1,100+ tests, 14 architecture decision records, and 100% "
                      "coverage floors on every package.",
            "history": "**Published without leaking.** Extracted from a private repository whose history held full "
                       "book manuscripts, so it starts a fresh history. A privacy scan checks every commit against a "
                       "private deny-list, and a secret scan runs in CI for everyone.",
        },
    },
    {
        "key": "learn", "org": "Learn with Adam", "loc": "Greenville, SC",
        "role": "Creator and engineer", "start": "2026-12", "end": None,
        "url": LEARN, "kind": "project", "project": "learnwithadam",
        "keywords": ["course platform", "Cloudflare Workers", "Stripe", "TypeScript"],
        "bullets": {
            "what": "**Learn with Adam** _(live; private repository)_. My books and code as six courses and 135 "
                    "lessons, with an FSRS-scheduled daily review, graded practice, quizzes, grades and verifiable "
                    "certificates; a free first chapter and a Stripe Pro subscription. **$0 a month** on Cloudflare's "
                    "free plan.",
            "free": "**Built to fit a free plan.** An onion architecture enforced by dependency-cruiser, every page "
                    "prerendered, the Worker held under 2.8 MiB, and an hourly check that emails me when any free-tier "
                    "meter passes 70%. **Pages that don't exist went from 38 to 55 ms of CPU to 0 to 3 ms** by "
                    "answering from a prerendered copy.",
            "gates": "**Held to its own gates.** 100% coverage floors on four packages, 1,100+ tests, 11 architecture "
                     "decision records, and browser tests with Playwright, axe and Lighthouse. Sign-in has no "
                     "passwords, access changes only in the Stripe webhook, and paid lessons sit in a private bucket. "
                     "The build refuses any page without its title, description and canonical address. **223 commits "
                     "in the first five days.**",
        },
    },
    {
        "key": "vizius", "org": "The Vizius Group", "loc": "Greenville, SC",
        "role": "Senior Azure and AI Development Engineer", "start": "2025-09", "end": "2026-08",
        "summary": "Cybersecurity consulting firm. Designed and shipped production platforms on private AKS for "
                   "manufacturing, health-tech, financial-services and SOX-regulated clients.",
        "bullets": {
            "gateway": "**AI governance gateway** _(sole architect, ~54k lines)_. One OpenAI-compatible API in front of "
                       "Azure AI, Anthropic, OpenAI, Cursor, Grok and Gemini, with per-project allowlists and fallback "
                       "policy, Redis rate limits, per-call cost attribution with hard spend caps, and an HMAC-signed, "
                       "hash-chained, write-once audit trail. Callers authenticate with Entra ID over workload identity, "
                       "so no API keys sit in the path; agent sandboxing, egress policy and SSRF checks map to the OWASP "
                       "LLM Top 10 and NIST AI RMF. **Three product teams moved onto it** and retired their app-held credentials.",
            "identity": "**Identity governance as code** _(sole author, two control planes)_. A Kubernetes operator (kopf) "
                        "that reconciles directory governance against Git-declared custom resources, with fully secretless "
                        "multi-tenant auth and an LLM that drafts pull requests for judgment calls. A second platform "
                        "manages 40 identity-provider resource kinds with drift classification: safe drift is fixed "
                        "automatically, destructive changes wait for a pull request and a human approval, and any point in "
                        "time can be restored. A versioned, idempotent sync API for 114+ directory groups **replaced a "
                        "low-code workflow**.",
            "payroll": "**AI payroll automation platform** _(co-lead, ~420k lines)_. Twenty microservices across four "
                       "human-approved phases, with the final submission modeled as irreversible; RAG over the document "
                       "store, AI-directed spreadsheet corrections and earnings review. I owned the Terraform, 20 Helm "
                       "charts, GitOps and 10 CI/CD workflows, backed by 585 test modules. The architecture was "
                       "**production-ready at day 45**, and the junior developer I trained in parallel now owns it.",
            "reports": "**Technical report platform** _(lead, ~54k lines)_. Turns electrical-testing instrument data into "
                       "standards-aware client reports: mail-webhook ingestion with per-document fan-out, a multi-vendor "
                       "parser seam, a deterministic deficiency analyzer with LLM review, and blocking data-quality gates. "
                       "Added SAML 2.0 and Entra dual-issuer SSO, replaced a shared API key with per-user bearer auth, and "
                       "wrote the SOC 2 readiness assessment, STRIDE threat model and ADRs. **Ended silent false-success deploys.**",
            "devsecops": "**Secretless DevSecOps.** OIDC workload identity federation for 20 CI workflows across 9 "
                         "repositories; supply-chain pipelines with SAST, SCA, IaC and secret scanning, SBOMs, keyless "
                         "signing and policy-as-code admission. My own security reviews **caught an auth bypass, path "
                         "traversal, SSRF, a timing-unsafe comparison, query injection and an over-scoped CI credential "
                         "before release**. Led a cross-tenant production migration onto OIDC and least-privilege RBAC.",
            "advisory": "**Regulated advisory.** Identity-governance advisory for a SOX-regulated enterprise of about "
                        "5,700 identities: a platform decision report, API/SDK/MCP coverage across eight platforms, "
                        "GxP-classified functional specifications and SOX-to-IAM risk mapping. Also a white paper on "
                        "export-control compliance and cloud enclave architecture, written from recorded expert "
                        "interviews, and an AI vendor-terms comparison for legal and procurement.",
            "library": "**Shared platform library.** The firm's Python library for logging, alerting, dead-letter "
                       "consumers and the outbox pattern, through three major versions; **adopted by 17+ repositories** "
                       "and four platforms. It lives on in the open as vibey-bootstrap, part of vibey.",
            "relay": "**Multi-system ticket relay** _(sole author, ~20k lines)_. N-way sync with no privileged hub: "
                     "version vectors, echo suppression, a conflict-policy engine, and edge HMAC verification with "
                     "per-tenant secrets in a vault. 653 tests at 93% coverage, mypy --strict clean, with property, "
                     "mutation and chaos tests showing convergence.",
            "also": "**Also.** A multi-system ticket relay (N-way sync, 653 tests); a multi-tenant observability "
                    "portal; five architecture document sets, about 180 pages; the "
                    "*Security-First Scrum* framework and training manuals; mentoring junior developers on three projects.",
        },
    },
    {
        "key": "apologist", "org": "The Apologist Project", "loc": "Remote",
        "role": "Volunteer Software Architect", "start": "2026-04", "end": None, "kind": "volunteer",
        "bullets": {
            "excite": "**Project Excite.** An adapter-based relay service that hands people from an AI chat to live "
                      "volunteers on Chatwoot or EchoGlobal: an explicit session state machine with idempotent "
                      "teardown, Redis-backed sessions, HMAC-verified webhooks and QStash-queued delivery. Shipped as "
                      "split PR stacks with security hardening (DOMPurify, CORS allowlist, Sentry PII off, rate limiting).",
            "discover": "**APG Insight** _(architect; Python, dbt, PostgreSQL, DuckDB)_. A monthly pipeline that works "
                        "out what people ask a nonprofit's AI chat about, with no fixed category list: multilingual "
                        "embeddings are clustered into 40 micro-topics and merged into 12 categories, a local "
                        "open-weight model (Qwen3-4B) judges whether each is a real subject and names it, and every "
                        "message joins up to three. Categories are stability-checked across refits and keep their keys "
                        "from run to run. **Discovery and assignment for 120,901 messages take about two minutes on a "
                        "laptop; a 27 GB, 5.14-million-row dump is read in 2.5 minutes without being restored.**",
            "depth": "**Subtopics, tone and conversations.** Each run splits every large, stable category into named "
                     "subtopics up to three levels deep. An optional tone stage scores messages from Hostile to "
                     "Friendly: a local model scores a sample (the teacher), a classifier trained on those scores "
                     "labels the rest (the student), the student is checked out of fold, and a category it cannot "
                     "judge is withheld. dbt traces conversations from message structure, so topic and tone roll up "
                     "per conversation.",
            "privacy": "**A public portal that answers questions without exposing anyone.** A visitor asks what a "
                       "month talked about; the question is matched against the month's message vectors and the "
                       "matches are split into topics that come from the data (no taxonomy in the code, and no "
                       "language model sees the question). A count appears only when ten different people stand "
                       "behind it, and each secret has one reader, so a compromised portal (Next.js over a read-only "
                       "API) cannot reach the pipeline or the text. Built and tested end to end; not yet deployed.",
            "gates": "**Held to its own gates.** 120 architecture decision records, 100% branch coverage on 4,500+ "
                     "tests, and a queue-driven install (control-plane database, KEDA-scaled stage workers, Helm and "
                     "Kustomize) exercised on minikube, including stopping a pod mid-task. **A dbt step that ran 4 "
                     "hours 20 minutes without finishing now builds in about a minute**, and a test fails if the slow "
                     "query shape returns.",
        },
    },
    {
        "key": "llc", "org": "Adam Matthew Steinberger LLC", "loc": "Greenville, SC",
        "role": "Senior Software Engineering Consultant", "start": "2025-03", "end": "2025-08",
        "bullets": {
            "chatbots": "**Two RAG chatbots, 30 days each.** One fully self-hosted for a non-profit (Mistral-7B, FAISS "
                        "and vLLM, with Grafana and Prometheus on every token and no external dependencies); one "
                        "cloud-based for a sales agency (Gemini RAG with API-driven web search).",
            "review": "**Codebase review.** 59,000 lines across 190+ files reviewed in 10 hours; found 5% test coverage "
                      "and missing auth middleware, and delivered a technical brief, executive summary and phased roadmap.",
            "push": "**Web push notifications** for a non-profit: timezone-aware scheduling and personalization; "
                    "159 of 159 tests passing at 86% coverage, delivered in 5 billable hours against a 30-hour estimate.",
        },
    },
    {
        "key": "limaone", "org": "Lima One Capital", "loc": "Greenville, SC",
        "role": "Senior Software Engineer", "start": "2023-05", "end": "2025-02",
        "bullets": {
            "integration": "**Rearchitected the core integration layer** from legacy MuleSoft APIs into NestJS "
                           "microservices (gRPC and REST) on PostgreSQL, with ETL pipelines and connectors across "
                           "HubSpot, SharePoint, Snowflake and Salesforce.",
            "snow": "**Built Snow Portal**, a Snowflake job scheduler that replaced Alteryx at a fraction of the cost; "
                    "full-stack .NET and React work on a mortgage-broker platform (credit-report integrations, "
                    "pricing-engine APIs).",
        },
    },
]

EARLIER = [
    # org, role, location, start, end, one line
    ("Transcat", "Senior Software Engineer", "Rochester, NY", "2022-04", "2023-01",
     "Led the team delivering .NET Web APIs and a React front end for lab-equipment calibration."),
    ("LeaseTrack", "Senior Software Engineer", "Latham, NY", "2021-06", "2022-04",
     "Python and AWS Textract document parsing; a Java Spring Boot annotation system feeding an ML training pipeline."),
    ("Akmazio Software", "Founding Engineer", "Albany, NY", "2020-05", "2021-05",
     "Built the full C#/.NET and SQL Server backend and wrote the business plan; managed interns and a contractor."),
    ("Bestpass by Fleetworthy", "Software Engineer", "Albany, NY", "2019-09", "2020-04",
     "Introduced automated unit testing to a legacy toll-billing system that had none."),
    ("New York State Insurance Fund", "Software Engineer", "Albany, NY", "2015-03", "2019-08",
     "Migrated VB6 systems to C# MVC, refactored Oracle EDI integrations and mentored junior engineers."),
    ("Town and Country Computer Services", "Junior Software Engineer", "Schenectady, NY", "2013-07", "2015-03",
     "Insurance quoting, rating and reporting apps used all day by underwriters; client-facing from the first day."),
    ("GE HealthCare", "Junior Software Engineer", "Barrington, IL", "2012-08", "2013-02",
     "A browser-based CT/MRI viewer with real-time 3D scrolling; built its full internationalization feature."),
]

OPEN_SOURCE = [
    ("vibey", VIBEY,
     "A Claude Code and Codex killer: completely free, censorship-free, open-source conductor for AI coding agents, "
     "five engine runners, the vibey-gh release tool, vibey-bootstrap and krypton apps for desktop, mobile, web and "
     "VS Code. Writes code like a principal software engineer with quality over slop, built toward AGI with "
     "superintelligence coming soon. MIT; pip install vibey-engine."),
    ("vibey-skills", VIBEY,
     "A 149-plugin Claude Code skills marketplace, shipped inside vibey."),
]

PUBLICATIONS = [
    ("Ledger-Mediated Orchestration: Vendor-Independent Autonomous Software Delivery over a Pool of Coding Agents",
     "Paper describing vibey's design (not peer reviewed).", PAPER_URL, "2026"),
    ("Novice to Navigator: Your Guide to AI Chatbots for Business",
     "Plain-English guide to RAG chatbots for decision-makers; free online (ISBN 979-8274310628).",
     SITE + "/novice-to-navigator", "2025"),
]

EDUCATION = [
    ("Skidmore College", "B.A., Computer Science", "2010", "2012"),
    ("Rensselaer Polytechnic Institute", "Electrical and Electronics Engineering coursework", "2008", "2010"),
]
CERTS = [("Certified ScrumMaster (CSM)", "Scrum Alliance", "2021")]

# ---------------------------------------------------------------- skills
SKILL_SETS = {
    "ai": ("AI & LLM systems",
           "Multi-vendor LLM gateways with cost and policy governance, agent sandboxing and egress policy, multi-agent "
           "orchestration, MCP servers, RAG (pgvector, FAISS, Azure AI Search, Pinecone), human-in-the-loop gating, "
           "structured outputs; Claude, Azure OpenAI/Foundry, GPT, Gemini, Mistral, vLLM, Ollama"),
    "identity": ("Identity & access",
                 "Microsoft Entra ID, Okta (core, IGA, Workflows), SAML 2.0, OIDC/OAuth 2.0, workload identity "
                 "federation, RBAC (control and data plane), governance-as-code reconciliation, SOX-aligned access "
                 "governance, GxP-classified functional specifications"),
    "security": ("Security & compliance",
                 "Secretless delivery (OIDC federated credentials, managed identity, CSI-driver vault secrets); Trivy, "
                 "Semgrep, CodeQL, Bandit, Gitleaks, Checkov, SBOM (Syft/CycloneDX), Cosign keyless signing, "
                 "Kyverno/OPA admission; STRIDE threat modeling, SOC 2 readiness, OWASP LLM Top 10, NIST AI RMF"),
    "platform": ("Platform & cloud",
                 "Private AKS (workload identity, KEDA), Terraform, Bicep, Helm, Kustomize, Flux/Argo CD GitOps, GitHub "
                 "Actions, Service Bus, Event Hubs, Key Vault, Private Endpoints, App Gateway + WAF, OpenTelemetry, "
                 "PostgreSQL, Redis, Cosmos DB, AWS, Cloudflare Workers, Stripe"),
    "languages": ("Languages",
                  "Python 3.12 (FastAPI, SQLAlchemy 2, Pydantic, kopf), TypeScript/NestJS, Next.js + React, C#/.NET, "
                  "Java Spring Boot, SQL, KQL, Bash, gRPC/REST, OpenAPI"),
    "quality": ("Quality",
                "pytest, Hypothesis, Vitest, Playwright, mutation and chaos testing, contract and end-to-end tests, "
                "mypy --strict, ruff, import-linter-enforced onion architecture"),
    "data": ("Data & integration",
             "PostgreSQL, Snowflake, SQL Server, Oracle, MongoDB, Redis, DuckDB, RabbitMQ; dbt and ELT pipelines; embeddings and "
             "clustering; ETL and API integrations (HubSpot, SharePoint, Salesforce, Microsoft Graph); event-driven "
             "pipelines (Service Bus, Event Hubs); data-quality gates; privacy thresholds on published counts"),
    "platform_fd": ("Platform & security",
                    "Kubernetes (AKS, KEDA), Terraform, Helm, GitOps, GitHub Actions; Entra ID, Okta, SAML/OIDC, workload "
                    "identity; STRIDE threat modeling, SOC 2 readiness, OWASP LLM Top 10"),
    "delivery": ("Delivery",
                 "Discovery, a written solution, decomposition into work, then a mentored handoff; executive summaries "
                 "for stakeholders; Scrum (CSM); author of Security-First Scrum"),
}

# ---------------------------------------------------------------- fixed-scope engagements (freelance)
# Five outcomes already delivered, each sold as a fixed scope. The client is the subject of
# every "problem" line; the proof is the evidence, and it may only restate numbers that already
# appear in the EXPERIENCE bullets named in "sources" (check_services() enforces this).
UPWORK_URL = None   # set to the public profile URL once it is live; rendered only when set
FIVERR_URL = None   # likewise, for the Fiverr Pro seller page
INTAKE = "freelance/intake.md"

# ---------------------------------------------------------------- pricing (yours to set)
# TODO(Adam): one entry per offer below. Each value is either None, which renders as
# "Fixed price, quoted after the written intake", or a (price, turnaround) pair such as
# ("from $2,500", "5 business days"). Price by the value of the outcome, not by an hourly
# benchmark (the playbook found hourly benchmarks disagree by up to 2x). Public prices here
# also appear on GitHub, in llms.txt and in the JSON-LD, so decide whether you want them
# public or platform-only before filling them in.
PRICING = {
    "review": None,
    "rag": None,
    "gateway": None,
    "identity": None,
    "readiness": None,
}

SERVICES = [
    {
        "key": "review",
        "portfolio": "Codebase review: 59,000 lines in 10 hours, with a phased roadmap",
        "name": "AI codebase and security review",
        "gig": "I will review your AI codebase for security gaps and give you a phased fix plan",
        "problem": "Your AI feature or fast-grown codebase is about to meet customers or an auditor, and you need to "
                   "know what will break or leak before they find it.",
        "pitch": "A severity-ranked findings report, a one-page executive summary and a phased roadmap.",
        "includes": [
            "Findings ranked by severity, each with the file, the risk and the fix",
            "A one-page executive summary for the people who won't read the report",
            "A phased roadmap: fix this week, fix this quarter, and what can wait",
            "A written walkthrough of the results, with a call if you want one",
        ],
        "proof": "Reviewed a 59,000-line codebase in 10 hours and found missing auth middleware and 5% test "
                 "coverage. My pre-release reviews have caught an auth bypass, path traversal and SSRF.",
        "sources": [("llc", "review"), ("vizius", "devsecops")],
    },
    {
        "key": "rag",
        "portfolio": "Self-hosted RAG chatbot in 30 days (Mistral-7B, FAISS, vLLM)",
        "name": "Production RAG chatbot in 30 days",
        "gig": "I will build a production RAG chatbot on your own documents in 30 days",
        "problem": "You want staff or customers to get answers from your own documents, running in weeks rather "
                   "than quarters, without your data leaving your control.",
        "pitch": "A chatbot that answers from your documents and cites them, with evaluation, monitoring and a handoff.",
        "includes": [
            "A chatbot that answers from your documents and shows the source for each answer",
            "An evaluation set of real questions, so quality is measured rather than guessed",
            "Monitoring on every request, plus a runbook for whoever owns it next",
            "Two tiers: cloud models, or fully self-hosted so no data leaves your servers",
        ],
        "proof": "Delivered two RAG chatbots in 30 days each: one fully self-hosted for a non-profit (Mistral-7B, "
                 "FAISS and vLLM, no external dependencies) and one cloud-based for a sales agency.",
        "sources": [("llc", "chatbots")],
    },
    {
        "key": "gateway",
        "portfolio": "LLM cost and policy gateway adopted by three product teams",
        "name": "LLM cost and policy gateway",
        "gig": "I will build an LLM gateway with spend caps and an audit trail for your teams",
        "problem": "Your teams call several AI vendors with keys scattered through their apps, and nobody can say "
                   "what it costs or who sent what.",
        "pitch": "One API in front of your AI vendors, with spend caps, allowlists and a tamper-evident audit trail.",
        "includes": [
            "One OpenAI-compatible API in front of the vendors you already use",
            "Per-project model allowlists, rate limits and hard spend caps",
            "A tamper-evident audit trail of every call and what it cost",
            "Sign-in through your identity provider, so apps hold no vendor keys",
        ],
        "proof": "Sole architect of a ~54k-line gateway in front of six vendors; three product teams moved onto it "
                 "and retired the credentials their apps held.",
        "sources": [("vizius", "gateway")],
    },
    {
        "key": "identity",
        "portfolio": "Identity governance as code: 40 resource kinds, no stored secrets",
        "name": "Okta and Entra ID governance fixes",
        "gig": "I will fix your Okta or Entra ID access governance and manage it from Git",
        "problem": "Access grew by hand. Now there are stale groups, admins nobody remembers granting, and an "
                   "access review each audit season that nobody fully trusts.",
        "pitch": "An access review, then groups, roles and policy managed from Git with drift detection.",
        "includes": [
            "An access review that names the risky grants",
            "Groups, roles and policies declared in Git and applied by a pipeline",
            "Drift detection: safe drift fixed automatically, risky changes held for approval",
            "A runbook your team can follow without me",
        ],
        "proof": "Sole author of two identity-governance-as-code control planes covering 40 resource kinds with no "
                 "stored tenant secrets; identity advisory for a SOX-regulated enterprise of about 5,700 identities.",
        "sources": [("vizius", "identity"), ("vizius", "advisory")],
    },
    {
        "key": "readiness",
        "portfolio": "SOC 2 readiness and STRIDE threat model for an AI report platform",
        "name": "SOC 2 and OWASP LLM Top 10 readiness for an AI feature",
        "gig": "I will assess your AI feature against SOC 2 and the OWASP LLM Top 10",
        "problem": "A customer's security questionnaire just asked how your AI feature handles prompt injection "
                   "and data leakage, and you need a straight answer backed by evidence.",
        "pitch": "A threat model and a control-gap list mapped to SOC 2, the OWASP LLM Top 10 and the NIST AI RMF.",
        "includes": [
            "A STRIDE threat model of the feature",
            "A control-gap list mapped to SOC 2, the OWASP LLM Top 10 and the NIST AI RMF",
            "A remediation plan in priority order",
            "Plain-language answers you can reuse in security questionnaires",
        ],
        "note": "This is readiness work, not an audit opinion; only a licensed CPA firm issues a SOC 2 report.",
        "proof": "Wrote the SOC 2 readiness assessment and STRIDE threat model for a report platform, and mapped an "
                 "AI gateway's controls to the OWASP LLM Top 10 and NIST AI RMF.",
        "sources": [("vizius", "reports"), ("vizius", "gateway")],
    },
]

# How engagements run. Each line is a professional practice a client can plan around.
WORKING_STYLE = [
    ("Written first.", "Every engagement starts with a short written intake instead of a discovery call. You answer "
                       "on your own time, and I reply with a written scope. Calls are welcome, never required."),
    ("Fixed scope, fixed price.", "Deliverables and an acceptance checklist are agreed in writing before work "
                                  "starts, so we both know what done looks like."),
    ("Predictable replies.", "I answer messages in set windows each weekday, US Eastern time, so you always know "
                             "when to expect a reply."),
    ("Risks in writing, early.", "If something threatens the date or the scope, you get a short written note with "
                                 "options the day I find it."),
    ("A few clients at a time.", "I take two or three engagements at once, so each one gets focused attention."),
    ("Handoffs that hold.", "Every engagement ends with documentation and a handoff your team can run without me."),
]

AI_USE = ("I build with AI coding agents, run through vibey under the same tests and review gates I would hold a "
          "person to. I scope, review and sign off on every deliverable myself, and I will tell you which parts were "
          "agent-assisted. For sensitive work I switch off any platform or vendor setting that would let your code "
          "or messages train a model.")

# Platform field limits. P = platform's own page; S = consistent secondary sources. Checked 2026-09-30.
LIMITS = {
    "upwork_title": 70,             # P: upwork.com/resources/freelancer-headlines
    "upwork_portfolio_title": 70,   # P: support.upwork.com, "How to enhance your freelancer profile"
    "upwork_overview": 5000,        # S
    "upwork_fold": 250,             # S: roughly what shows before "more" in search and previews
    "upwork_skills": 20,            # S
    "fiverr_title": 80,             # S, consistent across sources; includes the fixed "I will"
    "fiverr_description": 1200,     # S
}


SERVICES_NOTE = "Each is a fixed scope, starting with a written intake and an agreed acceptance checklist."


def price_line(key):
    p = PRICING.get(key)
    if not p:
        return "Fixed price, quoted after the written intake."
    price, turnaround = p
    return f"{price}, fixed. Typical turnaround: {turnaround}."


def check_services():
    """Fail the build if a proof line states a number its source bullets don't contain."""
    by_key = {e["key"]: e for e in EXPERIENCE}
    assert set(PRICING) == {s["key"] for s in SERVICES}, "PRICING keys must match SERVICES keys"
    for s in SERVICES:
        src = " ".join(by_key[k]["bullets"][b] for k, b in s["sources"])
        for n in re.findall(r"\d[\d,]*\d|\d", s["proof"]):
            assert n in src, f"service '{s['key']}': '{n}' in proof is not in its source bullets"
        for n in re.findall(r"\d[\d,]*\d|\d", s["portfolio"]):
            assert n in src, f"service '{s['key']}': '{n}' in portfolio title is not in its source bullets"
        assert len(s["gig"]) <= LIMITS["fiverr_title"], f"gig title too long: {s['gig']} ({len(s['gig'])})"
        assert len(s["portfolio"]) <= LIMITS["upwork_portfolio_title"], f"portfolio title too long: {s['portfolio']}"


# ---------------------------------------------------------------- variants (the framings)
# Display order is the dict order: FOSS developers, freelancers, universities and academia,
# governments and militaries, non-profit orgs, industry teams.
# "default" is the canonical framing (README, resume.json, llms.txt) and keeps its original filename.
# A "legacy" variant is still built, so old links keep working, but is not listed in the Formats table or llms.txt.
VARIANTS = {
    "default": {
        "stem": "adam-steinberger-resume",
        "label": "FOSS developers",
        "title": "Staff Software Engineer · AI platforms, identity and agent infrastructure",
        "tagline": "Creator of vibey and krypton: a free, censorship-free Claude Code and Codex killer that writes "
                   "code like a principal engineer without slop, built toward AGI with superintelligence coming soon.",
        "availability": "Available now for Staff+ engineering roles and fixed-scope contract work. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've built production software for insurance, lending, healthcare and security teams. "
                   "Lately I build krypton and the vibey engine in the open: a completely free, censorship-free Claude "
                   "Code and Codex killer meant to replace both and open to everyone. It writes code the way a principal "
                   "software engineer does so developers get quality code rather than slop, completely free of charge, "
                   "paving the way to an AGI platform with superintelligence coming soon. I write architecture down before "
                   "code, enforce 100% branch coverage, and ship systems with no lost jobs.",
        "highlights": [
            "**Claude Code & Codex replacement.** Built krypton and vibey engine completely free, censorship-free and "
            "open to everyone, writing code like a principal software engineer with quality over slop.",
            "**Platforms other teams adopted.** Sole architect of a policy-enforced LLM gateway that three product "
            "teams moved onto, and they retired the credentials their apps held. My platform library runs in 17+ repositories.",
            "**Identity at depth.** Sole author of two identity-governance-as-code control planes (40 resource kinds, "
            "multi-tenant, no stored tenant secrets) and advisor to a SOX-regulated enterprise of about 5,700 identities.",
            "**Open source, in public.** Creator of vibey, whose chaos test crashes a fifth of its workers mid-job and "
            "passes only if no job is lost or run twice, and of Arcadia, a course-site engine that is free to run.",
        ],
        "order": ["vibey", "ei", "arcadia", "vizius", "apologist", "llc", "limaone"],
        "pdf_omit": {"vizius": ["also", "library", "reports"], "llc": ["review"], "arcadia": ["history"],
                    "apologist": ["privacy"], "vibey": ["gates"]},
        "skills": ["ai", "identity", "security", "platform", "languages"],
        "bullets": {
            "vibey": ["what", "ledger", "gates"],
            "ei": ["what"],
            "arcadia": ["what", "history"],
            "vizius": ["gateway", "identity", "payroll", "reports", "devsecops", "library", "also"],
            "apologist": ["discover", "privacy"],
            "llc": ["chatbots", "review"],
        },
        "keywords": ["Staff Software Engineer", "AI platform engineering", "agent orchestration", "LLM gateway",
                     "AI governance", "identity and access management", "workload identity", "secretless CI/CD",
                     "Kubernetes", "Python", "open source", "vibey", "engineering-influence", "Arcadia", "course platform",
                     "long-running AI pipelines",
                     "RAG chatbot", "AI security review", "freelance AI engineer"],
    },
    "freelance": {
        "stem": "adam-steinberger-resume-freelance",
        "label": "Freelancers",
        "title": "Independent AI Platform Engineer · fixed-scope AI, identity and security work",
        "tagline": "Senior engineering sold as a fixed scope: RAG chatbots, LLM gateways, identity governance and AI "
                   "security reviews, agreed in writing and handed over clean.",
        "availability": "Taking fixed-scope and contract engagements now. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've built production software for insurance, lending, healthcare and security "
                   "teams. Now I sell that work as fixed-scope engagements. I've delivered two RAG chatbots in "
                   "30 days each, reviewed a 59,000-line codebase in 10 hours, and architected an AI gateway that "
                   "three product teams adopted. I also build krypton and the vibey engine as a free, censorship-free "
                   "Claude Code and Codex killer that writes code like a principal software engineer, architected as an "
                   "AGI platform with superintelligence coming soon.",
        "highlights": [
            "**Fast from zero.** Two RAG chatbots delivered in 30 days each, one fully self-hosted so no data left "
            "the client's servers; a 59,000-line codebase reviewed in 10 hours with a phased roadmap.",
            "**Adoption, not demos.** Three product teams moved onto the AI gateway I architected; my platform "
            "library is used by 17+ repositories.",
            "**Security that holds up.** SOC 2 readiness, STRIDE threat models and OWASP LLM Top 10 mapping; "
            "pre-release reviews that caught an auth bypass, path traversal and SSRF.",
        ],
        "services": True,
        "order": ["llc", "vibey", "ei", "vizius", "apologist", "limaone"],
        "pdf_omit": {"llc": ["push"], "apologist": ["excite"]},
        "skills": ["ai", "security", "identity", "languages"],
        "bullets": {
            "llc": ["chatbots", "review", "push"],
            "vizius": ["gateway", "identity", "reports", "devsecops"],
            "apologist": ["discover", "excite"],
            "vibey": ["what", "ledger"],
            "ei": ["what"],
        },
        "keywords": ["freelance AI engineer", "AI consultant", "RAG chatbot", "LLM gateway", "AI security review",
                     "SOC 2 readiness", "OWASP LLM Top 10", "Okta", "Microsoft Entra ID", "fixed-price",
                     "Upwork", "Fiverr Pro", "Python"],
    },
    "academia": {
        "stem": "adam-steinberger-resume-academia",
        "label": "Universities and academia",
        "title": "Software Engineer · AI systems, open source and technical writing",
        "tagline": "I build AI software whose claims can be checked: the design is a paper, the behavior is pinned by "
                   "tests, and the code is open.",
        "availability": "Available now for engineering roles at universities and research groups. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've built production software, and lately I've written it up as carefully as I "
                   "build it. vibey's design is a paper, its decisions are 86 architecture decision records, its "
                   "documentation is a book, and its chaos test passes only if no job is lost or run twice. I built "
                   "krypton and vibey as an open, censorship-free Claude Code and Codex replacement that writes code like "
                   "a principal software engineer without code slop—advancing towards AGI with superintelligence coming soon. "
                   "I also built an open-source course platform with spaced-repetition review and verifiable "
                   "certificates, wrote a plain-English book on RAG chatbots and mentored engineers across three projects.",
        "highlights": [
            "**Design written as a paper.** vibey's design is published as a paper (not peer reviewed), backed by 86 "
            "architecture decision records and documentation written as a book.",
            "**Claims pinned by tests.** A chaos test runs 500 jobs on 8 workers, crashes a fifth of them mid-job, "
            "and passes only if no job is lost or run twice; CI holds 100% branch-coverage floors.",
            "**Teaching.** Trained the junior developer who now owns a 20-service platform, wrote the Security-First "
            "Scrum framework and training manuals, and mentored junior developers on three projects.",
            "**Open and licensed.** vibey and Arcadia are MIT-licensed, résumé content is CC BY 4.0, and anyone can volunteer.",
        ],
        "order": ["vibey", "ei", "arcadia", "vizius", "llc", "apologist", "limaone"],
        "pdf_omit": {"arcadia": ["config"], "apologist": ["depth"], "vizius": ["library"]},
        "skills": ["ai", "quality", "languages", "data", "platform"],
        "bullets": {
            "vibey": ["what", "ledger", "gates"],
            "ei": ["what"],
            "arcadia": ["what", "config"],
            "vizius": ["payroll", "reports", "gateway", "library", "also"],
            "apologist": ["discover", "depth"],
            "llc": ["review", "chatbots"],
        },
        "keywords": ["university", "academia", "AI systems", "open source", "technical writing",
                     "architecture decision records", "chaos testing", "mentoring", "Python"],
    },
    "government-military": {
        "stem": "adam-steinberger-resume-government-military",
        "label": "Governments and militaries",
        "title": "Staff Software Engineer · Secure, auditable AI platforms for government and defense",
        "tagline": "Secretless, auditable AI platforms for environments where compliance and security are "
                   "requirements from the first day.",
        "availability": "Available now for Staff+ roles in government, defense and public-sector engineering. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've built production systems in regulated industries: insurance, lending, "
                   "healthcare and cybersecurity. I architect AI platforms whose identity, audit and supply-chain "
                   "controls hold up to review: workload identity instead of stored secrets, hash-chained audit "
                   "trails, signed builds with SBOMs, policy-as-code admission, and governance reconciled from Git. "
                   "I build krypton and the vibey engine as a free, censorship-free Claude Code and Codex killer that "
                   "writes code like a principal software engineer rather than slop, built toward an AGI platform with "
                   "superintelligence coming soon. I also wrote a white paper on export-control compliance.",
        "highlights": [
            "**Platforms other teams adopted.** Sole architect of a policy-enforced LLM gateway that three product "
            "teams moved onto, and they retired their app-held credentials. My platform library runs in 17+ repositories.",
            "**Controls mapped to frameworks.** Agent sandboxing, egress policy and SSRF checks mapped to the OWASP "
            "LLM Top 10 and NIST AI RMF; a SOC 2 readiness assessment and STRIDE threat model for a report platform.",
            "**Secretless delivery and supply chain.** OIDC workload identity federation for 20 CI workflows across "
            "9 repositories, with SBOMs, keyless signing and policy-as-code admission.",
            "**Identity at depth.** Sole author of two identity-governance-as-code control planes (40 resource kinds, "
            "multi-tenant, no stored tenant secrets) and identity advisory for a SOX-regulated enterprise of about "
            "5,700 identities.",
        ],
        "order": ["vizius", "vibey", "llc", "apologist", "limaone"],
        "skills": ["identity", "security", "platform", "ai", "languages"],
        "bullets": {
            "vibey": ["what", "ledger"],
            "vizius": ["identity", "gateway", "devsecops", "advisory", "reports", "library", "also"],
            "apologist": ["privacy", "gates"],
            "llc": ["review"],
        },
        "keywords": ["government", "defense", "public sector", "regulated environments",
             "workload identity federation", "NIST AI RMF", "OWASP LLM Top 10", "SOC 2", "export control",
                     "SBOM", "supply-chain security", "policy as code", "Kubernetes", "Python"],
    },
    "nonprofit": {
        "stem": "adam-steinberger-resume-nonprofit",
        "label": "Non-profit orgs",
        "title": "Senior Software Engineer · AI and web platforms for mission-driven organizations",
        "tagline": "I build software for mission-driven teams that keeps data on your own servers when it has to, is "
                   "monitored on every request, and is handed over to the people who will run it.",
        "availability": "Available now for engineering roles at mission-driven organizations. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've built production software for insurance, lending, healthcare and security "
                   "teams. Recently that has included non-profit work: a fully self-hosted RAG chatbot delivered in "
                   "30 days, web push notifications delivered in 5 billable hours against a 30-hour estimate, and, "
                   "since April, volunteer architecture for The Apologist Project. In open source, I built krypton and "
                   "the vibey engine as a free, censorship-free Claude Code and Codex killer that writes code like a principal "
                   "engineer so mission-driven orgs get quality code instead of slop, built toward AGI with superintelligence coming soon.",
        "highlights": [
            "**Self-hosted AI, no outside dependencies.** A RAG chatbot for a non-profit in 30 days on Mistral-7B, "
            "FAISS and vLLM, with Grafana and Prometheus watching every token.",
            "**Small scope, done fast.** Web push notifications for a non-profit, timezone-aware and personalized: "
            "159 of 159 tests passing at 86% coverage, delivered in 5 billable hours against a 30-hour estimate.",
            "**Volunteer architect.** Since April 2026, software architect for The Apologist Project: a relay that "
            "hands people from an AI chat to live volunteers, and a monthly pipeline that finds what the chat's "
            "users talk about, publishing only what ten people stand behind.",
            "**Open source, in public.** I maintain vibey (MIT), and its contributing guide and a volunteer page are "
            "public.",
        ],
        "order": ["apologist", "llc", "vibey", "arcadia", "vizius", "limaone"],
        "pdf_omit": {"apologist": ["gates", "depth"], "arcadia": ["config"]},
        "skills": ["ai", "platform", "security", "languages"],
        "bullets": {
            "arcadia": ["what", "config"],
            "llc": ["chatbots", "push", "review"],
            "vibey": ["what", "ledger"],
            "vizius": ["gateway", "identity", "devsecops", "library"],
            "apologist": ["excite", "discover", "depth", "privacy", "gates"],
        },
        "keywords": ["non-profit", "mission-driven organizations", "self-hosted RAG chatbot", "Mistral-7B", "vLLM",
                     "FAISS", "Prometheus", "Grafana", "web push notifications", "volunteer software architect",
                     "open source", "Python"],
    },
    "industry": {
        "stem": "adam-steinberger-resume-industry",
        "label": "Industry teams",
        "title": "Staff Software Engineer · Enterprise AI and platform engineering, discovery to production",
        "tagline": "I turn unclear business problems into AI and platform software that product teams adopt and that "
                   "keeps running after I hand it over.",
        "availability": "Available now for Staff+ engineering roles in industry. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've turned unclear business problems into production systems for insurance, lending, "
                   "healthcare, manufacturing and industrial-testing teams. Most recently I architected AI platforms "
                   "that put language models into real operational work, and built krypton and the vibey engine as a "
                   "Claude Code and Codex killer—completely free, censorship-free, open to everyone, and writing code "
                   "the way a principal software engineer does so teams get quality code not slop, advancing toward an "
                   "AGI platform with superintelligence coming soon.",
        "highlights": [
            "**Platforms other teams adopted.** Sole architect of a policy-enforced LLM gateway that three product "
            "teams moved onto, and they retired the credentials their apps held. My platform library runs in 17+ repositories.",
            "**Shipped in customer reality.** Co-led a 20-service AI payroll platform to production-ready architecture "
            "by day 45, with human-approved phases and an irreversible final submission; the junior developer I "
            "trained alongside it now owns it.",
            "**Fast from zero.** Two RAG chatbots delivered in 30 days each for different clients; a 59,000-line "
            "codebase reviewed in 10 hours with a phased roadmap.",
            "**Replaced tools, not just added them.** Snow Portal replaced Alteryx at a fraction of the cost, and a "
            "versioned sync API for 114+ directory groups replaced a low-code workflow.",
        ],
        "order": ["vizius", "limaone", "llc", "vibey", "learn", "apologist"],
        "pdf_omit": {"vizius": ["library"], "apologist": ["gates", "privacy"], "learn": ["free"], "llc": ["review"]},
        "skills": ["ai", "platform", "data", "languages", "delivery"],
        "bullets": {
            "learn": ["what", "free"],
            "vizius": ["gateway", "payroll", "reports", "identity", "devsecops", "library"],
            "apologist": ["discover", "privacy", "gates"],
            "llc": ["chatbots", "review"],
            "vibey": ["what", "ledger"],
        },
        "keywords": ["Staff Software Engineer", "enterprise AI", "AI platform engineering", "LLM gateway", "RAG",
                     "data integration", "insurance", "lending", "healthcare", "manufacturing", "Kubernetes",
                     "Python", "TypeScript"],
    },
    "platform-identity": {
        "legacy": True,
        "stem": "adam-steinberger-resume-platform-identity",
        "label": "Platform & identity focus",
        "title": "Staff Software Engineer · AI platform, identity and regulated deployments",
        "tagline": "Secretless, auditable AI platforms for environments where compliance and security are "
                   "requirements from the first day.",
        "availability": "Available now for Staff+ roles in AI platform, identity and public-sector engineering. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've built production systems in regulated industries: insurance, lending, "
                   "healthcare and cybersecurity. I architect AI platforms whose identity, audit and supply-chain "
                   "controls hold up to review, with workload identity instead of stored secrets, hash-chained audit "
                   "trails, policy-as-code admission and governance reconciled from Git. I write the architecture down "
                   "before the code, train the people who inherit it, and hand off systems that keep running.",
        "highlights": [
            "**Platforms other teams adopted.** Sole architect of a policy-enforced LLM gateway that three product "
            "teams moved onto, and they retired their app-held credentials. My platform library runs in 17+ repositories.",
            "**Identity at depth.** Sole author of two identity-governance-as-code control planes (40 resource kinds, "
            "multi-tenant, no stored tenant secrets) and identity advisory for a SOX-regulated enterprise of about 5,700 identities.",
            "**Handoffs that hold.** Co-led a 20-service platform to production-ready architecture by day 45; the junior "
            "developer trained in parallel now owns it.",
        ],
        "pdf_omit": {"vizius": ["also", "library"]},
        "skills": ["identity", "security", "ai", "platform", "languages"],
        "bullets": {
            "vibey": ["what", "ledger", "gates"],
            "ei": ["what"],
            "vizius": ["identity", "gateway", "devsecops", "advisory", "payroll", "reports", "library", "also"],
            "apologist": ["privacy"],
            "llc": ["chatbots", "review"],
        },
        "keywords": ["Staff Software Engineer", "identity and access management", "workload identity federation",
                     "AI platform", "public sector", "regulated environments", "SOC 2", "NIST AI RMF",
                     "supply-chain security", "Kubernetes", "Python"],
    },
    "forward-deployed": {
        "legacy": True,
        "stem": "adam-steinberger-resume-forward-deployed",
        "label": "Forward-deployed focus",
        "title": "Forward Deployed AI Engineer · Enterprise AI, discovery to production",
        "tagline": "I embed with the business, break the messy problem into parts, and ship AI workflows the customer "
                   "can run after I leave.",
        "availability": "Available now for forward-deployed and customer-facing AI engineering roles. Albany, NY, Greenville, SC or US remote.",
        "summary": "For 14 years I've turned unclear business problems into production systems for insurance, lending, "
                   "healthcare and industrial-testing teams, as an employee, a founding engineer and an independent "
                   "consultant. My method is steady: discovery, a written solution, decomposition into work, then a "
                   "handoff to someone I've mentored. Most recently I led AI platforms that put language models into "
                   "real operational work, such as payroll, engineering reports and identity governance, with a person "
                   "approving every step that can't be undone.",
        "highlights": [
            "**Shipped in customer reality.** Co-led a 20-service AI payroll platform to production-ready architecture "
            "by day 45, with human-approved phases and an irreversible final submission; the junior developer I trained "
            "alongside it now owns it.",
            "**Fast from zero.** Two RAG chatbots delivered in 30 days each for different clients; a 59,000-line "
            "codebase reviewed in 10 hours with a phased roadmap.",
            "**Adoption, not demos.** Three product teams moved onto the AI gateway I architected; my platform library "
            "is used by 17+ repositories.",
        ],
        "order": ["vibey", "vizius", "apologist", "llc", "limaone"],
        "pdf_omit": {"vizius": ["also", "advisory"]},
        "skills": ["ai", "data", "languages", "platform_fd", "delivery"],
        "bullets": {
            "vibey": ["what", "ledger", "gates"],
            "vizius": ["payroll", "reports", "gateway", "identity", "advisory", "also"],
            "apologist": ["discover", "privacy"],
            "llc": ["chatbots", "review", "push"],
        },
        "keywords": ["Forward Deployed Engineer", "Forward Deployed AI Engineer", "enterprise AI", "RAG",
                     "AI agents", "customer-facing engineering", "discovery to production", "data integration",
                     "Python", "TypeScript"],
    },
}

LISTED = {k: v for k, v in VARIANTS.items() if not v.get("legacy")}

# Experience order per variant: open source first, because it is current and public.
ORDER = ["vibey", "ei", "vizius", "apologist", "llc", "limaone"]

# ---------------------------------------------------------------- helpers
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def fmt_date(d):
    if d is None:
        return "Present"
    if len(d) == 4:
        return d
    y, m = d.split("-")
    return f"{MONTHS[int(m) - 1]} {y}"


def span(start, end):
    return f"{fmt_date(start)} – {fmt_date(end)}"


def jobs(v, pdf=False):
    """(entry, [bullet text]) in display order for variant v. A variant's "pdf_omit" drops bullets from the
    two-page PDF only; every other format keeps them."""
    by_key = {e["key"]: e for e in EXPERIENCE}
    out = []
    for k in v.get("order", ORDER):
        e = by_key[k]
        keys = v["bullets"].get(k, list(e["bullets"]))
        if pdf:
            keys = [b for b in keys if b not in v.get("pdf_omit", {}).get(k, [])]
        out.append((e, [e["bullets"][b] for b in keys]))
    return out


def skills(v):
    return [SKILL_SETS[k] for k in v["skills"]]


def split_list(s):
    """Split a skills string on top-level commas/semicolons (parentheses kept intact)."""
    items, depth, cur = [], 0, ""
    for ch in s:
        depth += ch == "("
        depth -= ch == ")"
        if ch in ",;" and depth == 0:
            items.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip():
        items.append(cur.strip())
    return items


# Inline markup: **bold**, *italic*, _muted_.
_EM = re.compile(r"\*\*(.+?)\*\*|\*(.+?)\*|(?<![\w/])_(.+?)_(?![\w/])")


def plain(s):
    return _EM.sub(lambda m: next(g for g in m.groups() if g is not None), s)


def spans(s):
    pos = 0
    for m in _EM.finditer(s):
        if m.start() > pos:
            yield s[pos:m.start()], None
        if m.group(1) is not None:
            yield m.group(1), "b"
        elif m.group(2) is not None:
            yield m.group(2), "i"
        else:
            yield m.group(3), "muted"
        pos = m.end()
    if pos < len(s):
        yield s[pos:], None


def h(s):
    return html.escape(s, quote=True)


def rich(s):
    out = []
    for text, style in spans(s):
        t = html.escape(text, quote=False)
        out.append({"b": f"<b>{t}</b>", "i": f"<i>{t}</i>", "muted": f"<span class='muted'>{t}</span>"}.get(style, t))
    return "".join(out)


def tex_escape(s):
    replacements = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    return s.replace("--", "-{}-")  # keep command-line flags such as mypy --strict from becoming an en dash


def tex_rich(s):
    out = []
    for text, style in spans(s):
        esc = tex_escape(text)
        if style == "b":
            out.append(f"\\textbf{{{esc}}}")
        elif style == "i":
            out.append(f"\\textit{{{esc}}}")
        elif style == "muted":
            out.append(f"{{\\color{{muted}}{esc}}}")
        else:
            out.append(esc)
    return "".join(out)


def files(v):
    s = v["stem"]
    return {"pdf": f"{s}.pdf", "docx": f"{s}.docx", "txt": f"{s}.txt", "html": f"{s}.html", "tex": f"{s}.tex"}


# ---------------------------------------------------------------- README (default framing, FOSS first)
def md():
    v = VARIANTS["default"]
    L = [f"# {NAME}", "", f"**{v['title']}**", "", v["tagline"], ""]
    L.append(" · ".join(f"[{t}]({u})" if u else t for t, u in CONTACT))
    L.append("")
    L.append(f"[![vibey on PyPI](https://img.shields.io/pypi/v/vibey-engine?label=vibey)]({VIBEY_PYPI}) "
             f"[![Code: MIT](https://img.shields.io/badge/code-MIT-yellow.svg)](LICENSE) "
             f"[![Content: CC BY 4.0](https://img.shields.io/badge/content-CC%20BY%204.0-lightgrey.svg)](LICENSE-CONTENT.md)")
    L.append("")
    L.append(f"> {v['availability']}")
    L.append("")
    L.append("**[Contribute to vibey](#open-source)** · [Hire me for a fixed-scope project](#fixed-scope-engagements) · "
             "[Hire me full-time](#experience)")
    L.append("")
    L.append(v["summary"])
    L.append("")

    L += [
        "## Open source",
        "",
        f"**[vibey]({VIBEY})** is where most of my current work happens. If you've left an AI coding agent "
        "running overnight, you've met the gap it fills. An agent can finish a task, but it can't interview you "
        "until the spec is sharp, keep going when one vendor's credits run out, or remember what was decided after "
        "a crash. vibey keeps all of that in a PostgreSQL ledger instead of a chat session, and moves work between "
        "engines without losing an open question.",
        "",
        "```bash",
        "uv tool install vibey-engine    # or: pipx install vibey-engine",
        "```",
        "",
        f"Setup, including PostgreSQL, is in the [install guide]({VIBEY}#install). "
        f"The [design paper]({PAPER_URL}) explains why it works the way it does.",
        "",
        "**Good ways in, if you'd like to help:**",
        "",
        "- **Add an engine.** Each coding agent runs behind one engine contract, checked by a conformance suite "
        "(`vibey doctor --conformance`). Another agent CLI is a well-bounded first contribution.",
        "- **Write a skill.** vibey-skills is a 140-plugin Claude Code marketplace, and a plugin is mostly Markdown. "
        "If you know a field well, that knowledge is useful there.",
        "- **Try to break it.** Run it on a real repository and open an issue for whatever surprised you. "
        f"The [contributing guide]({VIBEY}/blob/develop/CONTRIBUTING.md) is command-level, and it treats anything "
        "unclear as a bug in the guide.",
        "",
        f"[Contributing]({VIBEY}/blob/develop/CONTRIBUTING.md) · [Open issues]({VIBEY}/issues) · "
        f"[Docs]({VIBEY_DOCS}) · [Volunteer with me]({JOIN_ME})",
        "",
        "**This repository is a small tool too.** [`tools/build_resume.py`](tools/build_resume.py) is one Python "
        "file that renders this page, the PDF, Word and text résumés, a [JSON Resume](resume.json) file and "
        "[`llms.txt`](llms.txt) from a single set of facts, so no format can drift from another. The code is MIT; "
        "fork it for your own résumé.",
        "",
        f"**[engineering-influence]({EI})** writes books. Give it an idea and it writes a complete book, "
        "non-fiction or a novel, with nobody in the loop, then builds what Amazon KDP asks for: interior PDF, EPUB, "
        "covers, listing and a quality report. A free model on your own machine does the writing, a book takes 9 to "
        "12 hours, and `--resume` picks up after a crash without redoing finished work. You read the book before you "
        "publish it; nothing is uploaded for you.",
        "",
        "```bash",
        "uv tool install engineering-influence    # then: ei doctor --ready",
        "```",
        "",
        f"[Source and install guide]({EI}) · [Package on PyPI]({EI_PYPI}) · "
        f"[Decision records]({EI}/tree/main/docs/adr)",
        "",
        f"**[Arcadia]({ARCADIA})** is the newest. It is your own course site, free to run: it turns Markdown, DOCX, "
        "EPUB or LaTeX into short lessons with graded practice, a daily review, quizzes, grades and certificates "
        "anyone can verify, and serves them from Cloudflare's free plan for $0 a month. Payments, email and "
        "narration are optional. It is the open-source engine behind "
        f"[Learn with Adam]({LEARN}), where I teach from my own books.",
        "",
        f"[Source and quick start]({ARCADIA}#quick-start) · [Decision records]({ARCADIA}/tree/develop/docs/adr)",
        "",
    ]

    L += services_md_section(level=2) + [""]

    L += ["## Highlights", ""] + [f"- {b}" for b in v["highlights"]] + [""]

    L += ["## Experience", ""]
    for e, bullets in jobs(v):
        L.append(f"### {e['org']}")
        L.append(f"**{e['role']}** · {span(e['start'], e['end'])} · {e['loc']}")
        L.append("")
        # The README has no page limit, so it shows every bullet of the volunteer entry in full.
        L += [f"- {b}" for b in (list(e["bullets"].values()) if e["key"] == "apologist" else bullets)]
        L.append("")
    L += ["### Earlier experience", ""]
    for org, role, loc, s, e, line in EARLIER:
        L.append(f"- **{org}**, {role} ({span(s, e)}). {line}")
    L.append("")

    readme_skills = skills(v) + ([SKILL_SETS["data"]] if "data" not in v["skills"] else [])
    L += ["## Skills", ""] + [f"- **{k}:** {t}" for k, t in readme_skills] + [""]

    L += ["## Publications", ""]
    for title, desc, url, _ in PUBLICATIONS:
        L.append(f"- **[{title}]({url})**. {desc}")
    L.append("")

    L += ["## Education & certification", ""]
    for school, deg, s, e in EDUCATION:
        L.append(f"- **{school}**, {deg} ({s}–{e})")
    for c, org, yr in CERTS:
        L.append(f"- **{c}**, {org} ({yr}) · [certificate](scrum-certificate.pdf)")
    L.append("")

    L += ["## Formats", "", "| Audience | PDF | Word | Text |", "|---|---|---|---|"]
    for v_ in LISTED.values():
        f = files(v_)
        L.append(f"| {v_['label']} | [PDF]({f['pdf']}) | [DOCX]({f['docx']}) | [TXT]({f['txt']}) |")
    L.append("")
    L.append(f"Machine-readable: [resume.json](resume.json) (JSON Resume) · [llms.txt](llms.txt) · "
             f"[profile.jsonld](profile.jsonld) (schema.org) · [CITATION.cff](CITATION.cff) · "
             f"[Scrum certificate](scrum-certificate.pdf) · "
             f"Everything else: [{JOIN_ME.split('//')[1]}]({JOIN_ME})")
    L.append("")
    L.append("---")
    L.append("")
    L.append("Code [MIT](LICENSE) · résumé content [CC BY 4.0](LICENSE-CONTENT.md) · "
             "built by `tools/build_resume.py`. Found a broken link or a stale number? "
             f"[Open an issue]({REPO}/issues); see [CONTRIBUTING.md](CONTRIBUTING.md).")
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- fixed-scope engagements: shared pieces
def slug(s):
    """GitHub's heading anchor: lowercase, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^\w\- ]", "", s.lower()).replace(" ", "-")


def channels_md():
    out = [f"[email](mailto:{EMAIL})"]
    if UPWORK_URL:
        out.append(f"[Upwork]({UPWORK_URL})")
    if FIVERR_URL:
        out.append(f"[Fiverr Pro]({FIVERR_URL})")
    return ", ".join(out[:-1]) + (" or " if len(out) > 1 else "") + out[-1]


def services_md_section(level=2, base="SERVICES.md"):
    """The compact version for the README; SERVICES.md carries the full catalog."""
    hh = "#" * level
    priced = any(PRICING.values())
    L = [f"{hh} Fixed-scope engagements", "",
         "If you need one of these outcomes, I have delivered it before. Each one is sold as a fixed scope, "
         "with the deliverables and an acceptance checklist agreed in writing before work starts.", ""]
    L += ["| Engagement | What you get |" + (" Price |" if priced else ""),
          "|---|---|" + ("---|" if priced else "")]
    for s in SERVICES:
        row = f"| **[{s['name']}]({base}#{slug(s['name'])})** | {s['pitch']} |"
        L.append(row + (f" {price_line(s['key'])} |" if priced else ""))
    L.append("")
    if not priced:
        L += ["Each is a fixed price, quoted after the written intake. Proof and full scope for each are in "
              f"[{base}]({base}).", ""]
    L += ["**How I work:**", ""] + [f"- **{h_}** {t}" for h_, t in WORKING_STYLE[:3]] + [""]
    L += [f"**How I use AI.** {AI_USE}", ""]
    L += [f"**Start with the [written intake]({INTAKE}).** It takes about ten minutes, and I reply with a written "
          f"scope and a fixed price. Send it by {channels_md()}."]
    return L


def services_page():
    L = ["# Fixed-scope AI engineering engagements", "",
         f"**{NAME}** · {VARIANTS['freelance']['title']}", "",
         "Five outcomes I have already delivered in production, each sold as a fixed scope. You get a written "
         "scope, a fixed price and an acceptance checklist before any work starts, and documentation your team "
         "can run without me when it ends.", "",
         "**Contents:** " + " · ".join(f"[{s['name']}](#{slug(s['name'])})" for s in SERVICES)
         + " · [How I work](#how-i-work) · [How I use AI](#how-i-use-ai) · [Start](#start)", ""]
    for s in SERVICES:
        L += [f"## {s['name']}", "", f"**The problem.** {s['problem']}", "", "**What you get:**", ""]
        L += [f"- {i}" for i in s["includes"]] + [""]
        if s.get("note"):
            L += [f"_{s['note']}_", ""]
        L += [f"**Proof.** {s['proof']}", "", f"**Price.** {price_line(s['key'])}", ""]
    L += ["## How I work", ""] + [f"- **{h_}** {t}" for h_, t in WORKING_STYLE] + [""]
    L += ["## How I use AI", "", AI_USE, ""]
    L += ["## Start", "",
          f"Answer the [written intake]({INTAKE}) and send it by {channels_md()}. I reply with a written scope, "
          "a fixed price and an acceptance checklist. If the brief is not a good fit, I will say so plainly and, "
          "where I can, point you to someone better suited.", "",
          f"The full résumé is in the [README](README.md); a résumé focused on contract work is "
          f"[here]({VARIANTS['freelance']['stem']}.pdf). This page is generated by `tools/build_resume.py` "
          "from the same facts as the résumé, so the two cannot disagree.", ""]
    return "\n".join(L)


def fenced(label, text, limit=None):
    count = f"{len(text):,}" + (f" / {limit:,}" if limit else "")
    return [f"**{label}** ({count} characters)", "", "```text", text, "```", ""]


def upwork_title():
    return "AI Platform Engineer | RAG, LLM Gateways, Okta/Entra & AI Security"


UPWORK_SKILLS = ["Retrieval Augmented Generation", "Large Language Model", "AI Agent Development", "Python",
                 "FastAPI", "PostgreSQL", "Kubernetes", "Microsoft Azure", "Microsoft Entra ID", "Okta",
                 "Identity & Access Management", "Application Security", "Security Assessment", "SOC 2",
                 "DevSecOps", "Terraform", "OpenAI API", "Claude", "TypeScript", "API Integration"]


def upwork_overview():
    hook = ("I put AI into production for teams that can't afford a leak: RAG chatbots on your own documents, LLM "
            "gateways with spend caps and audit trails, and security reviews that find the gaps first. 14 years in "
            "production; written-first, fixed-scope.")
    L = [hook, "", "What I deliver, each at a fixed price:"]
    L += [f"• {s['name']}: {s['pitch']}" for s in SERVICES]
    L += ["", "Proof:"] + [f"• {s['proof']}" for s in SERVICES]
    L += ["", "How I work:"] + [f"• {h_} {t}" for h_, t in WORKING_STYLE]
    L += ["", f"How I use AI: {AI_USE}", "",
          "Open source: I maintain vibey, an MIT-licensed conductor for AI coding agents, so you can read the code "
          "I write in public before you hire me.", "",
          "Message me with the outcome you need. I'll send a short written intake, then a fixed scope and price."]
    return hook, "\n".join(L)


def upwork_page():
    hook, overview = upwork_overview()
    title = upwork_title()
    assert len(title) <= LIMITS["upwork_title"], f"Upwork title {len(title)} > {LIMITS['upwork_title']}"
    assert len(hook) <= LIMITS["upwork_fold"], f"Upwork hook {len(hook)} > {LIMITS['upwork_fold']}"
    assert len(overview) <= LIMITS["upwork_overview"], f"Upwork overview {len(overview)} > {LIMITS['upwork_overview']}"
    assert len(UPWORK_SKILLS) <= LIMITS["upwork_skills"], "too many Upwork skills"
    L = ["# Upwork profile copy", "",
         "Generated by `tools/build_resume.py` from the same facts as the résumé. Paste each block into the "
         "matching field; the build fails if any block passes the platform's limit. Upwork restricts contact "
         "details before a contract starts, so this copy contains none.", "",
         "Platform rules this kit keeps: every proposal is written and sent by a person; no tool logs in or bids "
         "on my behalf; payments for Upwork clients stay on Upwork. Clients I already know come in as Direct "
         "Contracts.", ""]
    L += fenced("Title", title, LIMITS["upwork_title"])
    L += fenced(f"Overview. The first {len(hook)} characters show before \"more\"", overview,
                LIMITS["upwork_overview"])
    L += [f"**Skills** ({len(UPWORK_SKILLS)} / {LIMITS['upwork_skills']})", "", ", ".join(UPWORK_SKILLS), ""]
    L += ["## Portfolio items", ""]
    for s in SERVICES:
        L += fenced("Title", s["portfolio"], LIMITS["upwork_portfolio_title"])
        L += [f"{s['problem']} {s['proof']}", ""]
    L += ["## Project Catalog", ""]
    for s in SERVICES:
        L += [f"### {s['name']}", "", s["pitch"], ""] + [f"- {i}" for i in s["includes"]]
        L += ["", f"**Price.** {price_line(s['key'])}", ""]
    L += ["## Proposals", "", "Start from [proposal-template.md](proposal-template.md). Keep proposals to about "
          "150–250 words: their outcome in their words, one proof line, three steps, one question.", ""]
    return "\n".join(L)


def fiverr_description(s):
    text = (f"{s['problem']}\n\nWhat you get:\n" + "\n".join(f"• {i}" for i in s["includes"])
            + (f"\n\n{s['note']}" if s.get("note") else "")
            + f"\n\nProof: {s['proof']}\n\n"
            "How I work: you send a short written brief first, and calls are optional. Scope, price and an "
            "acceptance checklist are fixed before work starts. I use AI coding agents under my own review and "
            "will tell you which parts were agent-assisted.")
    assert len(text) <= LIMITS["fiverr_description"], f"Fiverr description for {s['key']}: {len(text)} chars"
    return text


def fiverr_page():
    L = ["# Fiverr Pro gig copy", "",
         "Generated by `tools/build_resume.py`. Apply through Fiverr Pro rather than the standard marketplace: "
         "Pro vetting weighs off-platform experience, so attach "
         f"[{VARIANTS['freelance']['stem']}.pdf](../{VARIANTS['freelance']['stem']}.pdf). Fiverr does not allow "
         "external links or contact details in gigs, so this copy contains none.", "",
         "Fiverr's AI guidelines ask for original, customized work, human judgment in every delivery, and "
         "disclosure of AI use when a buyer asks. Each description below discloses it up front.", ""]
    for n, s in enumerate(SERVICES, 1):
        L += [f"## Gig {n}: {s['name']}", ""]
        L += fenced("Title", s["gig"], LIMITS["fiverr_title"])
        L += fenced("Description", fiverr_description(s), LIMITS["fiverr_description"])
        L += [f"**Price.** {price_line(s['key'])}", ""]
    return "\n".join(L)


# ---------------------------------------------------------------- plain text
def txt(v):
    L = [NAME.upper(), v["title"], v["tagline"], "", " | ".join(t for t, _ in CONTACT), "", v["availability"], ""]
    L += ["SUMMARY", v["summary"], "", "HIGHLIGHTS"] + [f"- {b}" for b in v["highlights"]] + [""]
    if v.get("services"):
        L += ["FIXED-SCOPE ENGAGEMENTS"] + [f"- {s['name']}: {s['pitch']}" for s in SERVICES]
        L += [f"{SERVICES_NOTE} Details and proof: {REPO}/blob/HEAD/SERVICES.md", ""]
    L.append("EXPERIENCE")
    for e, bullets in jobs(v):
        L += ["", f"{e['org']} | {e['loc']}", f"{e['role']} | {span(e['start'], e['end'])}"]
        L += [f"- {b}" for b in bullets]
    L += ["", "EARLIER EXPERIENCE"]
    L += [f"- {org}, {role}, {loc} ({span(s, e)}). {line}" for org, role, loc, s, e, line in EARLIER]
    L += ["", "SKILLS"] + [f"- {k}: {t}" for k, t in skills(v)]
    L += ["", "OPEN SOURCE"] + [f"- {n} ({u}): {d}" for n, u, d in OPEN_SOURCE]
    L.append(f"Volunteer with me: {JOIN_ME}")
    L += ["", "PUBLICATIONS"] + [f"- {t}. {d} ({u})" for t, d, u, _ in PUBLICATIONS]
    L += ["", "EDUCATION & CERTIFICATION"]
    L += [f"- {s}, {d} ({a}–{b})" for s, d, a, b in EDUCATION] + [f"- {c}, {o} ({y})" for c, o, y in CERTS]
    L.append("")
    return plain("\n".join(L))


# ---------------------------------------------------------------- JSON-LD / JSON Resume
def json_ld(v):
    return {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": NAME,
        "jobTitle": v["title"].split(" · ")[0],
        "description": plain(v["tagline"]),
        "email": f"mailto:{EMAIL}",
        "telephone": PHONE,
        "url": SITE,
        "address": {"@type": "PostalAddress", "addressLocality": CITY, "addressRegion": REGION,
                    "addressCountry": COUNTRY},
        "sameAs": [u for _, _, u in PROFILES] + [SITE, REPO] + [u for u in (UPWORK_URL, FIVERR_URL) if u],
        "knowsAbout": v["keywords"],
        "makesOffer": [offer_ld(s) for s in SERVICES],
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": s} for s, *_ in EDUCATION],
        "hasCredential": [{"@type": "EducationalOccupationalCredential", "name": c,
                           "recognizedBy": {"@type": "Organization", "name": o}} for c, o, _ in CERTS],
        "subjectOf": [{"@type": "CreativeWork", "name": t, "url": u} for t, _, u, _ in PUBLICATIONS]
                     + [{"@type": "SoftwareSourceCode", "name": n, "codeRepository": r,
                         "license": "https://opensource.org/licenses/MIT"}
                        for n, r in (("vibey", VIBEY), ("engineering-influence", EI), ("arcadia", ARCADIA))],
    }


def offer_ld(s):
    o = {"@type": "Offer", "name": s["name"], "description": s["pitch"],
         "url": f"{REPO}/blob/HEAD/SERVICES.md#{slug(s['name'])}",
         "itemOffered": {"@type": "Service", "name": s["name"], "description": s["problem"],
                         "serviceType": "Software engineering consulting", "areaServed": "Remote"}}
    if PRICING.get(s["key"]):
        o["priceSpecification"] = {"@type": "PriceSpecification", "description": price_line(s["key"])}
    return o


def json_resume():
    v = VARIANTS["default"]
    by_key = {e["key"]: e for e in EXPERIENCE}

    def entry(e, bullets):
        d = {"name": e["org"], "position": e["role"], "location": e["loc"], "startDate": e["start"],
             "highlights": [plain(b) for b in bullets]}
        if e["end"]:
            d["endDate"] = e["end"]
        if e.get("summary"):
            d["summary"] = e["summary"]
        if e.get("url"):
            d["url"] = e["url"]
        return d

    work, volunteer, projects = [], [], []
    for e, bullets in jobs(v):
        if e.get("kind") == "project":
            projects.append({"name": e["project"], "description": plain(bullets[0]), "url": e["url"],
                             "startDate": e["start"], "roles": [e["role"]],
                             "highlights": [plain(b) for b in bullets[1:]],
                             "keywords": e["keywords"]})
        elif e.get("kind") == "volunteer":
            d = entry(e, bullets)
            volunteer.append({"organization": d.pop("name"), **d})
        else:
            work.append(entry(e, bullets))
    for org, role, loc, s, e, line in EARLIER:
        work.append({"name": org, "position": role, "location": loc, "startDate": s, "endDate": e, "summary": line})

    return {
        "$schema": "https://raw.githubusercontent.com/jsonresume/resume-schema/v1.0.0/schema.json",
        "basics": {
            "name": NAME, "label": v["title"], "email": EMAIL, "phone": PHONE, "url": SITE,
            "summary": v["summary"],
            "location": {"city": CITY, "region": REGION, "countryCode": COUNTRY},
            "profiles": [{"network": n, "username": u, "url": url} for n, u, url in PROFILES],
        },
        "work": work,
        "volunteer": volunteer,
        "projects": projects,
        "education": [({"institution": s, "studyType": d.split(", ")[0], "area": d.split(", ")[1]} if ", " in d
                       else {"institution": s, "area": d}) | {"startDate": a, "endDate": b}
                      for s, d, a, b in EDUCATION],
        "certificates": [{"name": c, "issuer": o, "date": y} for c, o, y in CERTS],
        "publications": [{"name": t, "summary": d, "url": u, "releaseDate": y} for t, d, u, y in PUBLICATIONS],
        "skills": [{"name": k, "keywords": split_list(t)} for k, t in skills(v)],
        "meta": {"canonical": f"{RAW}/resume.json", "version": "v1.0.0",
                 "lastModified": "2026-12-13"},
    }


# ---------------------------------------------------------------- llms.txt
def llms_txt():
    v = VARIANTS["default"]
    L = [f"# {NAME}", "", f"> {plain(v['title'])}. {plain(v['tagline'])}", ""]
    L += [plain(v["summary"]), "", v["availability"], ""]
    L += ["Key facts, each traceable to the résumé and to public repositories:"]
    L += [f"- {plain(b)}" for b in v["highlights"]]
    L += ["", "## Open source", ""]
    L.append(f"- [vibey]({VIBEY}): conductor for AI coding agents with an append-only PostgreSQL ledger; "
             "MIT; pip install vibey-engine")
    L.append(f"- [vibey documentation]({VIBEY_DOCS}): install, architecture, decision records")
    L.append(f"- [Ledger-Mediated Orchestration (paper)]({PAPER_URL}): vibey's design (not peer reviewed)")
    L.append(f"- [Contribute to vibey]({VIBEY}/blob/develop/CONTRIBUTING.md): how to start")
    L.append(f"- [engineering-influence]({EI}): writes a complete book from an idea on a free local model and "
             "builds the KDP package; MIT; pip install engineering-influence")
    L.append(f"- [Arcadia]({ARCADIA}): your own course site, free to run on Cloudflare's free plan; graded practice, "
             "daily review, quizzes and verifiable certificates; MIT")
    L.append(f"- [Learn with Adam]({LEARN}): the live course platform built on Arcadia, teaching from my books and code")
    L += ["", "## Fixed-scope engagements", "",
          "Available for contract work, each engagement a fixed scope with a written acceptance checklist. "
          "AI use is disclosed: " + AI_USE, ""]
    for s in SERVICES:
        L.append(f"- [{s['name']}]({REPO}/blob/HEAD/SERVICES.md#{slug(s['name'])}): {s['pitch']} "
                 f"Proof: {s['proof']}")
    L.append(f"- [Written intake]({REPO}/blob/HEAD/{INTAKE}): how an engagement starts")
    L += ["", "## Résumé", ""]
    L.append(f"- [Résumé (Markdown)]({REPO}/blob/HEAD/README.md): the full résumé, including open-source work")
    L.append(f"- [Résumé (JSON Resume)]({RAW}/resume.json): structured, machine-readable")
    L.append(f"- [Profile (schema.org JSON-LD)]({RAW}/profile.jsonld): Person, with the engagements as offers")
    for vv in LISTED.values():
        L.append(f"- [{vv['label']} résumé (text)]({RAW}/{files(vv)['txt']}): {plain(vv['title'])}")
    L += ["", "## Contact", ""]
    L.append(f"- [Email](mailto:{EMAIL})")
    L += [f"- [{n}]({u})" for n, u in (("Upwork", UPWORK_URL), ("Fiverr Pro", FIVERR_URL)) if u]
    L += [f"- [{n}]({u})" for n, _, u in PROFILES]
    L.append(f"- [Personal site]({SITE})")
    L += ["", "## Optional", ""]
    L.append(f"- [Novice to Navigator]({SITE}/novice-to-navigator): plain-English book on RAG chatbots")
    L.append(f"- [Volunteer with Adam]({JOIN_ME})")
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- CITATION.cff
def citation_cff():
    v = VARIANTS["default"]
    kw = "\n".join(f"  - {k}" for k in v["keywords"])
    return f"""# Citation metadata. GitHub renders this as "Cite this repository"; citation managers read it directly.
# Generated by tools/build_resume.py. Format: Citation File Format 1.2.0.
cff-version: 1.2.0
message: If you reuse the résumé builder, please cite this repository. To cite vibey, cite the paper below.
title: "{NAME}: résumé and single-source résumé builder"
type: software
abstract: >-
  The résumé of {NAME} ({plain(v['title'])}) and the single-file Python builder that
  renders it to Markdown, plain text, Word, PDF, JSON Resume and llms.txt from one set of facts.
authors:
  - family-names: Steinberger
    given-names: Adam Matthew
    email: {EMAIL}
    website: {SITE}
license: MIT
repository-code: {REPO}
url: {SITE}
keywords:
{kw}
references:
  - type: software
    title: vibey
    authors:
      - family-names: Steinberger
        given-names: Adam Matthew
    repository-code: {VIBEY}
    url: {VIBEY_DOCS}
    license: MIT
  - type: article
    title: >-
      Ledger-Mediated Orchestration: Vendor-Independent Autonomous Software Delivery over
      a Pool of Coding Agents
    authors:
      - family-names: Steinberger
        given-names: Adam Matthew
    year: 2026
    url: {PAPER_URL}
    notes: Not peer reviewed.
"""


# ---------------------------------------------------------------- HTML (→ PDF)
CSS = """
@page { size: Letter; margin: 0.4in 0.45in; }
:root { --ink: #1b1f24; --muted: #59626d; --accent: #1f4e8c; --rule: #d5dbe3; }
* { box-sizing: border-box; }
body { font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; color: var(--ink);
       font-size: 9pt; line-height: 1.24; margin: 0; }
h1 { font-size: 20pt; line-height: 1.1; margin: 0; letter-spacing: -0.2px; }
.title { font-size: 11.5pt; font-weight: 600; color: var(--accent); margin: 2pt 0 0; }
.tagline { color: var(--muted); margin: 2pt 0 5pt; }
.contact { margin: 0 0 3pt; }
.contact a, a { color: var(--accent); text-decoration: none; }
.avail { font-weight: 600; margin: 0 0 4pt; }
h2 { font-size: 9.5pt; text-transform: uppercase; letter-spacing: 0.8px; color: var(--accent);
     border-bottom: 1px solid var(--rule); padding-bottom: 1.5pt; margin: 6pt 0 2.5pt;
     break-after: avoid; page-break-after: avoid; }
p { margin: 0 0 3pt; }
ul { margin: 1pt 0 3pt; padding-left: 12pt; }
li { margin: 0 0 1.2pt; }
.job { margin: 0 0 3pt; }
.early { font-size: 8.6pt; }
.job-head { display: flex; justify-content: space-between; align-items: baseline;
            break-after: avoid; page-break-after: avoid; }
.org { font-weight: 700; font-size: 10pt; }
.loc, .dates, .muted { color: var(--muted); font-weight: 400; }
.dates { white-space: nowrap; }
.role { font-style: italic; margin: 0 0 1pt; break-after: avoid; page-break-after: avoid; }
li b { font-weight: 700; }
.skills li { list-style: none; margin-left: -12pt; }
"""


def html_doc(v):
    L = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>",
         f"<title>{h(NAME)} · {h(v['title'].split(' · ')[0])}</title>",
         f"<meta name='author' content='{h(NAME)}'>",
         f"<meta name='description' content='{h(plain(v['tagline']))}'>",
         f"<meta name='keywords' content='{h(', '.join(v['keywords']))}'>",
         f"<script type='application/ld+json'>{json.dumps(json_ld(v), ensure_ascii=False)}</script>",
         f"<style>{CSS}</style></head><body>"]
    L.append(f"<header><h1>{h(NAME)}</h1><div class='title'>{h(v['title'])}</div>"
             f"<div class='tagline'>{rich(v['tagline'])}</div>")
    L.append("<div class='contact'>" + " &nbsp;·&nbsp; ".join(
        f"<a href='{h(u)}'>{h(t)}</a>" if u else h(t) for t, u in CONTACT) + "</div>")
    L.append(f"<div class='avail'>{h(v['availability'])}</div></header>")
    L.append(f"<h2>Summary</h2><p>{rich(v['summary'])}</p>")
    L.append("<h2>Highlights</h2><ul>" + "".join(f"<li>{rich(b)}</li>" for b in v["highlights"]) + "</ul>")
    if v.get("services"):
        L.append("<h2>Fixed-scope engagements</h2><ul>"
                 + "".join(f"<li><b>{h(s['name'])}.</b> {h(s['pitch'])}</li>" for s in SERVICES)
                 + f"</ul><p>{h(SERVICES_NOTE)} Details and proof: "
                 f"<a href='{h(REPO)}/blob/HEAD/SERVICES.md'>github.com/adammatthewsteinberger/resume/SERVICES.md</a></p>")
    L.append("<h2>Experience</h2>")
    for e, bullets in jobs(v):
        L.append("<div class='job'><div class='job-head'>"
                 f"<span class='org'>{h(e['org'])} <span class='loc'>· {h(e['loc'])}</span></span>"
                 f"<span class='dates'>{h(span(e['start'], e['end']))}</span></div>"
                 f"<div class='role'>{h(e['role'])}</div><ul>"
                 + "".join(f"<li>{rich(b)}</li>" for b in bullets) + "</ul></div>")
    L.append("<h2>Earlier experience</h2><p class='early'>" + " &nbsp;·&nbsp; ".join(
        f"<b>{h(org)}</b>, {h(role)} <span class='muted'>({h(s[:4])}–{h(e[:4])})</span>. {h(line)}"
        for org, role, loc, s, e, line in EARLIER) + "</p>")
    L.append("<h2>Skills</h2><ul class='skills'>" + "".join(
        f"<li><b>{h(k)}:</b> {rich(t)}</li>" for k, t in skills(v)) + "</ul>")
    L.append("<h2>Open source &amp; publications</h2><ul>"
             + "".join(f"<li><b><a href='{h(u)}'>{h(n)}</a></b>. {h(d)}</li>" for n, u, d in OPEN_SOURCE)
             + "".join(f"<li><b><a href='{h(u)}'>{h(t)}</a></b>. {h(d)}</li>" for t, d, u, _ in PUBLICATIONS)
             + "</ul>")
    L.append("<h2>Education &amp; certification</h2><p>" + " &nbsp;·&nbsp; ".join(
        [f"<b>{h(s)}</b>, {h(d)} ({a}–{b})" for s, d, a, b in EDUCATION]
        + [f"<b>{h(c)}</b>, {h(o)} ({y})" for c, o, y in CERTS]) + "</p>")
    L.append("</body></html>")
    return "".join(L)


# ---------------------------------------------------------------- LaTeX (→ PDF)
def latex_doc(v):
    L = [
        r"\documentclass[10pt,letterpaper]{article}",
        r"\usepackage[letterpaper,top=0.4in,bottom=0.4in,left=0.6in,right=0.6in]{geometry}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage{cmap}",
        r"\usepackage[T1]{fontenc}",
        r"\input{glyphtounicode}",
        r"\ifdefined\pdfgentounicode\pdfgentounicode=1\fi",
        r"\usepackage{helvet}",
        r"\renewcommand{\familydefault}{\sfdefault}",
        r"\usepackage[protrusion=true,expansion=true]{microtype}",
        r"\usepackage{xcolor}",
        r"\usepackage[hidelinks,pdfusetitle]{hyperref}",
        r"\usepackage{enumitem}",
        r"\usepackage{titlesec}",
        r"\usepackage{needspace}",
        "",
        r"% Palette",
        r"\definecolor{primary}{HTML}{0F172A}",
        r"\definecolor{accent}{HTML}{1D4ED8}",
        r"\definecolor{ink}{HTML}{1E293B}",
        r"\definecolor{muted}{HTML}{64748B}",
        r"\definecolor{rulecolor}{HTML}{CBD5E1}",
        "",
        r"% One type scale, used everywhere: name 20, title 10.5, body 9, meta 8.",
        r"\newcommand{\szname}{\fontsize{20pt}{24pt}\selectfont}",
        r"\newcommand{\sztitle}{\fontsize{10.5pt}{13pt}\selectfont}",
        r"\newcommand{\szbody}{\fontsize{9pt}{10.8pt}\selectfont}",
        r"\newcommand{\szmeta}{\fontsize{8pt}{10pt}\selectfont}",
        r"\newcommand{\secfmt}[1]{\MakeUppercase{#1}}",
        "",
        r"\pagestyle{empty}",
        r"\setlength{\parindent}{0pt}",
        r"\setlength{\parskip}{0pt}",
        r"\raggedright",
        r"\setlength{\emergencystretch}{3em}",
        r"\clubpenalty=10000",
        r"\widowpenalty=10000",
        r"\displaywidowpenalty=10000",
        r"\hyphenpenalty=2000",
        "",
        r"\titleformat{\section}{\fontsize{9pt}{11pt}\bfseries\color{primary}}{}{0em}{\secfmt}[\vspace{-1pt}\color{rulecolor}\titlerule]",
        r"\titlespacing*{\section}{0pt}{6pt}{3pt}",
        "",
        r"\setlist[itemize]{leftmargin=11pt,labelsep=5pt,topsep=1pt,partopsep=0pt,parsep=0pt,itemsep=1.1pt}",
        r"\renewcommand\labelitemi{{\color{accent}\textbullet}}",
        "",
        r"\begin{document}",
        r"\color{ink}\szbody",
        "",
        r"\begin{center}",
        f"{{\\szname\\bfseries\\color{{primary}} {tex_escape(NAME)}}}\\\\[3pt]",
        f"{{\\sztitle\\bfseries\\color{{accent}} {tex_escape(v['title'])}}}\\\\[4pt]",
        f"{{\\szbody {tex_rich(v['tagline'])}}}\\\\[6pt]",
    ]

    c_line1 = [
        tex_escape(LOCALE).replace("·", r"\textbullet{}"),
        f"\\href{{tel:+18645174117}}{{{tex_escape(PHONE)}}}",
        f"\\href{{mailto:{EMAIL}}}{{{tex_escape(EMAIL)}}}"
    ]
    c_line2 = [
        f"\\href{{{PROFILES[0][2]}}}{{linkedin.com/in/{PROFILES[0][1]}}}",
        f"\\href{{{PROFILES[1][2]}}}{{github.com/{PROFILES[1][1]}}}",
        f"\\href{{{SITE}}}{{vibewithadam.matthewsteinberger.com}}"
    ]
    dot = r"\ {\color{rulecolor}\textbar}\ "
    L.append(f"{{\\szmeta\\color{{muted}} {dot.join(c_line1)}}}\\\\[2pt]")
    L.append(f"{{\\szmeta\\color{{muted}} {dot.join(c_line2)}}}\\\\[6pt]")
    L.append(f"{{\\szbody\\bfseries {tex_escape(v['availability'])}}}")
    L.append(r"\end{center}")
    L.append(r"\vspace{-6pt}")

    L.append(f"\\section*{{Summary}}\n{tex_rich(v['summary'])}\\par")

    L.append("\\section*{Highlights}\n\\begin{itemize}")
    for b in v["highlights"]:
        L.append(f"\\item {tex_rich(b)}")
    L.append(r"\end{itemize}")

    if v.get("services"):
        L.append(r"\section*{Fixed-scope engagements}\begin{itemize}")
        for s in SERVICES:
            L.append(f"\\item \\textbf{{{tex_escape(s['name'])}.}} {tex_escape(s['pitch'])}")
        L.append(r"\end{itemize}")
        L.append(f"{{\\szmeta {tex_escape(SERVICES_NOTE)} Details and proof: \\href{{{REPO}/blob/HEAD/SERVICES.md}}{{SERVICES.md}}}}\\par")

    L.append(r"\section*{Professional Experience}")
    for idx, (e, bullets) in enumerate(jobs(v, pdf=True)):
        org = tex_escape(e["org"])
        loc = tex_escape(e["loc"])
        dates = tex_escape(span(e["start"], e["end"]))
        role = tex_escape(e["role"])
        L.append(r"\Needspace{4\baselineskip}")
        L.append(r"\vspace{" + ("0pt" if idx == 0 else "3pt") + "}")
        L.append(f"\\noindent{{\\bfseries\\fontsize{{10pt}}{{13pt}}\\selectfont {org}}} \\hfill {{\\color{{muted}}\\szmeta {dates}}}\\\\[1pt]")
        L.append(f"{{\\itshape {role}}}{{\\color{{muted}}\\ \\textbullet\\ {loc}}}")
        L.append(r"\vspace{2pt}")
        L.append(r"\begin{itemize}")
        for b in bullets:
            L.append(f"\\item {tex_rich(b)}")
        L.append(r"\end{itemize}")

    L.append(r"\section*{Earlier Experience}")
    L.append(r"\begingroup\szmeta\begin{itemize}[leftmargin=11pt,labelsep=5pt,topsep=1pt,partopsep=0pt,parsep=0pt,itemsep=1pt]")
    for org, role, loc, s_, e_, line in EARLIER:
        L.append(f"\\item \\textbf{{{tex_escape(org)}}}, {tex_escape(role)} {{\\color{{muted}}({s_[:4]}--{e_[:4]})}}. {tex_escape(line)}")
    L.append(r"\end{itemize}\endgroup")

    L.append(r"\section*{Skills}")
    skills_lines = []
    for k, t in skills(v):
        skills_lines.append(f"\\textbf{{{tex_escape(k)}:}} {tex_rich(t)}")
    L.append("{\\szmeta " + r"\par\vspace{2pt}".join(skills_lines) + "}\\par")

    L.append(r"\section*{Open Source and Publications}\begin{itemize}")
    for n, u, desc in OPEN_SOURCE:
        L.append(f"\\item \\textbf{{\\href{{{u}}}{{{tex_escape(n)}}}}}. {tex_escape(desc)}")
    for t, desc, u, _ in PUBLICATIONS:
        L.append(f"\\item \\textbf{{\\href{{{u}}}{{{tex_escape(t)}}}}}. {tex_escape(desc)}")
    L.append(r"\end{itemize}")

    L.append(r"\Needspace{4\baselineskip}")
    L.append(r"\section*{Education and Certifications}")
    edu = [f"\\textbf{{{tex_escape(s_)}}}, {tex_escape(d.replace('Electrical and Electronics Engineering coursework', 'Electrical Engineering coursework'))} {{\\color{{muted}}({a_}--{b_})}}" for s_, d, a_, b_ in EDUCATION]
    edu += [f"\\textbf{{{tex_escape(c)}}}, {tex_escape(o)} {{\\color{{muted}}({y})}}" for c, o, y in CERTS]
    L.append("{\\szmeta " + "; ".join(edu) + "}\\par")

    L.append(r"\end{document}")
    return "\n".join(L)


def latex_compiler():
    for cmd in ("pdflatex", "xelatex", "lualatex", "tectonic"):
        p = shutil.which(cmd)
        if p and os.path.exists(p):
            return cmd
    return None


ATS_HEADINGS = ["SUMMARY", "PROFESSIONAL EXPERIENCE", "EARLIER EXPERIENCE", "SKILLS", "EDUCATION AND CERTIFICATIONS"]


def ats_check(reader, v):
    """What an applicant-tracking parser needs from the PDF's text layer: real text in reading order, standard section
    headings, contact details as plain text, a real bullet character, and no icon glyphs or letter-spaced words."""
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    problems = []
    if len(text) < 2000:
        problems.append("the text layer is nearly empty")
    for heading in ATS_HEADINGS:
        if heading not in text:
            problems.append(f"missing section heading {heading!r}")
    if text.find("SUMMARY") > text.find("PROFESSIONAL EXPERIENCE") >= 0:
        problems.append("sections are out of order")
    for needle in (EMAIL, PHONE):
        if needle not in text:
            problems.append(f"contact detail {needle!r} is not in the text")
    if any(0xE000 <= ord(c) <= 0xF8FF or ord(c) in (0x25CB, 0x25CF) for c in text):
        problems.append("icon or private-use glyphs in the text layer")
    if re.search(r"\b(?:[A-Z] ){4,}[A-Z]\b", text):
        problems.append("letter-spaced words")
    if re.search(r"[a-z0-9\)][|][A-Za-z]", text):
        problems.append("words glued across a separator")
    if "\u2022" not in text:
        problems.append("no bullet character in the text")
    return problems


def pdf(v, tex_path, pdf_path):
    compiler = latex_compiler()
    if not compiler:
        print(f"  skipped {pdf_path}: LaTeX compiler (pdflatex/xelatex/tectonic) not found")
        return
    with tempfile.TemporaryDirectory() as td:
        tex_file = os.path.basename(tex_path)
        shutil.copyfile(tex_path, os.path.join(td, tex_file))
        if compiler == "tectonic":
            cmd = ["tectonic", tex_file]
        else:
            cmd = [compiler, "-interaction=nonstopmode", tex_file]
        res = subprocess.run(cmd, cwd=td, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out_pdf = os.path.join(td, os.path.splitext(tex_file)[0] + ".pdf")
        if res.returncode != 0 or not os.path.exists(out_pdf):
            err_msg = res.stdout.decode("latin1", errors="replace")
            raise RuntimeError(f"{compiler} failed to compile {tex_path}:\n{err_msg[-1000:]}")
        shutil.copyfile(out_pdf, pdf_path)

    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        print("  pypdf not installed: PDF written without metadata")
        return

    reader = PdfReader(pdf_path)
    page_count = len(reader.pages)
    if page_count != 2:
        print(f"  WARNING: {pdf_path} is {page_count} pages (expected exactly 2 pages)")
    ats_problems = ats_check(reader, v)
    for problem in ats_problems:
        print(f"  WARNING: {pdf_path} is not ATS-safe: {problem}")
    writer = PdfWriter(clone_from=reader)
    from pypdf.generic import NameObject, TextStringObject
    writer._root_object[NameObject("/Lang")] = TextStringObject("en-US")  # the document language, for parsers and readers
    writer.add_metadata({
        "/Title": f"{NAME}: {v['title']}",
        "/Author": NAME,
        "/Subject": plain(v["tagline"]),
        "/Keywords": ", ".join(v["keywords"]),
        "/Creator": "tools/build_resume.py (Markdown -> LaTeX -> PDF)",
    })
    with open(pdf_path, "wb") as f:
        writer.write(f)



# ---------------------------------------------------------------- DOCX
def docx_doc(v, path):
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    ACCENT, MUTED = RGBColor(0x1F, 0x4E, 0x8C), RGBColor(0x59, 0x62, 0x6D)
    d = Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = Inches(0.55)
        s.left_margin = s.right_margin = Inches(0.6)
    base = d.styles["Normal"]
    base.font.name = "Calibri"
    base.font.size = Pt(10)
    base.paragraph_format.space_after = Pt(2)

    def link(par, url, text):
        r_id = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                                  is_external=True)
        hl = OxmlElement("w:hyperlink"); hl.set(qn("r:id"), r_id)
        run = OxmlElement("w:r"); rpr = OxmlElement("w:rPr")
        c = OxmlElement("w:color"); c.set(qn("w:val"), "1F4E8C"); rpr.append(c)
        run.append(rpr); t = OxmlElement("w:t"); t.text = text; run.append(t); hl.append(run)
        par._p.append(hl)

    def heading(text):
        p = d.add_paragraph(); r = p.add_run(text.upper()); r.bold = True; r.font.size = Pt(10.5)
        r.font.color.rgb = ACCENT
        p.paragraph_format.space_before = Pt(8); p.paragraph_format.space_after = Pt(2)
        ppr = p._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
        for k, val in (("w:val", "single"), ("w:sz", "4"), ("w:space", "1"), ("w:color", "D5DBE3")):
            b.set(qn(k), val)
        bdr.append(b); ppr.append(bdr)

    def add_rich(par, text):
        for t, style in spans(text):
            r = par.add_run(t)
            if style == "b":
                r.bold = True
            elif style == "i":
                r.italic = True
            elif style == "muted":
                r.font.color.rgb = MUTED

    def bullet(text):
        p = d.add_paragraph(style="List Bullet"); p.paragraph_format.space_after = Pt(1.5)
        add_rich(p, text)
        return p

    p = d.add_paragraph(); r = p.add_run(NAME); r.bold = True; r.font.size = Pt(20)
    p = d.add_paragraph(); r = p.add_run(v["title"]); r.bold = True; r.font.size = Pt(11.5); r.font.color.rgb = ACCENT
    p = d.add_paragraph(); r = p.add_run(plain(v["tagline"])); r.font.color.rgb = MUTED
    p = d.add_paragraph()
    for i, (t, u) in enumerate(CONTACT):
        if i:
            p.add_run("  ·  ")
        link(p, u, t) if u else p.add_run(t)
    p = d.add_paragraph(); r = p.add_run(v["availability"]); r.bold = True

    heading("Summary"); add_rich(d.add_paragraph(), v["summary"])
    heading("Highlights")
    for b in v["highlights"]:
        bullet(b)
    if v.get("services"):
        heading("Fixed-scope engagements")
        for s in SERVICES:
            bullet(f"**{s['name']}.** {s['pitch']}")
        p = d.add_paragraph(SERVICES_NOTE + " Details and proof: ")
        link(p, f"{REPO}/blob/HEAD/SERVICES.md", "SERVICES.md")
    heading("Experience")
    for e, bullets in jobs(v):
        p = d.add_paragraph(); p.paragraph_format.space_before = Pt(5); p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(e["org"]); r.bold = True; r.font.size = Pt(10.5)
        p.add_run(f"  ·  {e['loc']}").font.color.rgb = MUTED
        p.paragraph_format.tab_stops.add_tab_stop(Inches(7.3), alignment=2)
        p.add_run(f"\t{span(e['start'], e['end'])}").font.color.rgb = MUTED
        p = d.add_paragraph(); p.paragraph_format.space_after = Pt(1); p.paragraph_format.keep_with_next = True
        r = p.add_run(e["role"]); r.italic = True
        for b in bullets:
            bullet(b)
    heading("Earlier experience")
    for org, role, loc, s, e, line in EARLIER:
        bullet(f"**{org}**, {role} _({span(s, e)})_. {line}")
    heading("Skills")
    for k, t in skills(v):
        bullet(f"**{k}:** {t}")
    heading("Open source & publications")
    for n, u, desc in OPEN_SOURCE:
        p = d.add_paragraph(style="List Bullet"); link(p, u, n); p.add_run(f". {desc}")
    for t, desc, u, _ in PUBLICATIONS:
        p = d.add_paragraph(style="List Bullet"); link(p, u, t); p.add_run(f". {desc}")
    heading("Education & certification")
    for s, deg, a, b in EDUCATION:
        bullet(f"**{s}**, {deg} ({a}–{b})")
    for c, o, y in CERTS:
        bullet(f"**{c}**, {o} ({y})")

    cp = d.core_properties
    cp.author = NAME
    cp.title = f"{NAME}: {v['title']}"
    cp.subject = plain(v["tagline"])
    kept = []  # Word caps this property at 255 characters; keep whole keywords, in priority order
    for k in v["keywords"]:
        if len(", ".join(kept + [k])) > 255:
            break
        kept.append(k)
    cp.keywords = ", ".join(kept)
    d.save(path)


# ================================================================ FEDERAL RÉSUMÉ
# A USAJOBS résumé plays by different rules from the public ones above, so it has its own
# renderer instead of a VARIANTS entry. A federal announcement typically requires:
#   - two pages at most, Arial or Calibri at 10pt or larger, 0.5in margins (readability tricks
#     to squeeze in more are grounds for ineligibility);
#   - no embedded links, no photo, no SSN, no copied announcement language;
#   - MM/DD/YYYY start and end dates and hours per week for every position.
# Facts still live once: title, employer, location and months come from EXPERIENCE/EARLIER, and
# check_federal() fails the build if a condensed bullet states a number its source does not.
# The output is private per-application material, so it goes to a git-ignored folder.
# Per-application data (announcement, wording, exact dates and hours) is PRIVATE. It lives in the
# git-ignored applications/profiles.py and is loaded by load_private_profiles(); see
# tools/federal_profiles.example.py for the shape. Until then these names are unset.
FED_ANNOUNCEMENT = FED_DIR = FED = FED_BULLETS = FED_NOTES = FED_DAYS = FED_HOURS = None
FED_HOURS_CONFIRMED = False
APPLICATIONS = {}


def load_private_profiles():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "applications", "profiles.py")
    if not os.path.exists(path):
        sys.exit("applications/profiles.py not found. It holds your private per-application data and is "
                 "git-ignored; copy tools/federal_profiles.example.py there and fill it in.")
    with open(path, encoding="utf-8") as fh:
        exec(compile(fh.read(), path, "exec"), globals())


FED_CSS = """
@page { size: Letter; margin: 0.5in; }
:root { --ink: #111; --muted: #444; --rule: #999; }
* { box-sizing: border-box; }
body { font-family: Arial, "Liberation Sans", Helvetica, sans-serif; color: var(--ink); font-size: 10pt;
       line-height: 1.17; margin: 0; }
h1 { font-size: 18pt; line-height: 1.1; margin: 0 0 1pt; }
.target { font-weight: 700; margin: 0; }
.contact { margin: 0 0 2pt; }
h2 { font-size: 10pt; text-transform: uppercase; letter-spacing: 0.6px; border-bottom: 1px solid var(--rule);
     padding-bottom: 1pt; margin: 6pt 0 2pt; break-after: avoid; page-break-after: avoid; }
p { margin: 0 0 2pt; }
ul { margin: 1pt 0 2pt; padding-left: 13pt; }
li { margin: 0 0 1.2pt; }
.job { margin: 0 0 3pt; }
.row { display: flex; justify-content: space-between; align-items: baseline; break-after: avoid;
       page-break-after: avoid; }
.org { font-weight: 700; }
.loc, .muted { color: var(--muted); font-weight: 400; }
.dates, .hrs { white-space: nowrap; color: var(--muted); }
.role { font-style: italic; }
.note { color: var(--muted); margin: 0 0 1pt; }
ul.plain { list-style: none; padding-left: 0; }
"""


FED_LOCATION = f"{CITY}, {REGION}"   # per profile; a profile may override it


def fed_contact():
    """Plain text only: no links, and no 'US remote', because the duty stations are on-site."""
    return [FED_LOCATION, PHONE, EMAIL]


DATE_STYLE = "day"   # "day" = MM/DD/YYYY (federal); "month" = MM/YYYY (New York State)


def fed_date(ym, day):
    if ym is None:
        return "Present"
    y, m = ym.split("-")
    if DATE_STYLE == "month":
        return f"{m}/{y}"
    return f"{m}/{day:02d}/{y}" if day else f"{m}/DD/{y}"


def fed_span(key, start, end):
    sd, ed = FED_DAYS.get(key, (None, None))
    return f"{fed_date(start, sd)} – {fed_date(end, ed)}"


def fed_hrs(key):
    h_ = FED_HOURS.get(key)
    return f"{h_} hrs/week" if h_ else "## hrs/week"


def fed_jobs():
    by_key = {e["key"]: e for e in EXPERIENCE}
    return [(by_key[k], FED_BULLETS[k]) for k in ORDER]


def fed_earlier():
    """(org, role, loc, dates, hours, line) for each earlier position."""
    return [(org, role, loc, fed_span(org, s, e), fed_hrs(org), line) for org, role, loc, s, e, line in EARLIER]


def fed_unresolved():
    """Everything the applicant still has to supply or confirm before this can be submitted."""
    todo = []
    rows = [(e["key"], e["org"], e["start"], e["end"]) for e, _ in fed_jobs()]
    rows += [(org, org, s, e) for org, _, _, s, e, _ in EARLIER]
    for key, org, start, end in rows:
        sd, ed = FED_DAYS.get(key, (None, None))
        if DATE_STYLE == "month":
            sd = ed = True
        if not sd:
            todo.append(f"{org}: start day for {start}")
        if end is not None and not ed:
            todo.append(f"{org}: end day for {end}")
        if not FED_HOURS.get(key):
            todo.append(f"{org}: hours per week")
    if not FED_HOURS_CONFIRMED:
        todo.append("hours per week: 40 is assumed for the salaried roles; confirm them, then set FED_HOURS_CONFIRMED")
    return todo


def check_federal():
    """Fail the build if the federal text breaks a rule or states a number its sources do not."""
    nums = lambda s: re.findall(r"\d[\d,.]*\d|\d", s)
    by_key = {e["key"]: e for e in EXPERIENCE}
    canon = " ".join(
        [b for e in EXPERIENCE for b in e["bullets"].values()] + [e.get("summary", "") for e in EXPERIENCE]
        + [line for *_, line in EARLIER] + [v["summary"] for v in VARIANTS.values()]
        + [" ".join(p[:2]) + " " + p[3] for p in PUBLICATIONS] + [s["proof"] for s in SERVICES]
        + [f"{e['start']} {e['end'] or ''}" for e in EXPERIENCE])  # job years are facts too
    assert set(FED_BULLETS) == set(ORDER), "FED_BULLETS must cover every job in ORDER"
    for key, bullets in FED_BULLETS.items():
        src = " ".join(by_key[key]["bullets"].values()) + " " + by_key[key].get("summary", "")
        for b in bullets:
            for n in nums(plain(b)):
                assert n in src, f"federal '{key}': '{n}' is not in that job's source bullets"
    for t in FED["highlights"] + [FED["summary"], FED["publications"]]:
        for n in nums(plain(t)):
            assert n in canon, f"federal highlights/summary: '{n}' is not in the source facts"
    for size in re.findall(r"font-size:\s*([\d.]+)pt", FED_CSS):
        assert float(size) >= 10, f"federal CSS has a {size}pt font; the announcement requires 10pt or larger"
    assert "0.5in" in FED_CSS and "Arial" in FED_CSS
    assert FED["title"] and "http" not in json.dumps(FED), "no links are allowed on a federal résumé"


def fed_txt():
    L = [NAME.upper(), FED["title"], FED["target"], "",
         " | ".join(fed_contact()), "",
         "SUMMARY", FED["summary"], "", "QUALIFICATION HIGHLIGHTS"] + [f"- {b}" for b in FED["highlights"]]
    L += ["", "PROFESSIONAL EXPERIENCE"]
    for e, bullets in fed_jobs():
        L += ["", f"{e['org']} | {e['loc']}", f"{e['role']} | {fed_span(e['key'], e['start'], e['end'])} | "
                                              f"{fed_hrs(e['key'])}"]
        if FED_NOTES.get(e["key"]):
            L.append(FED_NOTES[e["key"]])
        L += [f"- {b}" for b in bullets]
    L += ["", "EARLIER EXPERIENCE"]
    L += [f"- {org}, {role}, {loc}, {dates}, {hrs}. {line}" for org, role, loc, dates, hrs, line in fed_earlier()]
    L += ["", "SKILLS"] + [f"- {k}: {t}" for k, t in FED["skills"]]
    L += ["", "PUBLICATIONS", FED["publications"], "", "EDUCATION AND CERTIFICATION"]
    L += [f"- {s}, {d} ({a}–{b})" for s, d, a, b in EDUCATION] + [f"- {c}, {o} ({y})" for c, o, y in CERTS]
    L.append("")
    return plain("\n".join(L))


def fed_html():
    contact = " &nbsp;·&nbsp; ".join(h(t) for t in fed_contact())
    L = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>",
         f"<title>{h(NAME)} · {h(FED['title'])}</title>",
         f"<meta name='author' content='{h(NAME)}'>", f"<style>{FED_CSS}</style></head><body>",
         f"<header><h1>{h(NAME)}</h1><div class='target'>{h(FED['title'])}</div>"
         f"<div class='target muted'>{h(FED['target'])}</div><div class='contact'>{contact}</div></header>",
         f"<h2>Summary</h2><p>{rich(FED['summary'])}</p>",
         "<h2>Qualification highlights</h2><ul>" + "".join(f"<li>{rich(b)}</li>" for b in FED["highlights"])
         + "</ul>", "<h2>Professional experience</h2>"]
    for e, bullets in fed_jobs():
        L.append("<div class='job'><div class='row'>"
                 f"<span class='org'>{h(e['org'])} <span class='loc'>· {h(e['loc'])}</span></span>"
                 f"<span class='dates'>{h(fed_span(e['key'], e['start'], e['end']))}</span></div>"
                 f"<div class='row'><span class='role'>{h(e['role'])}</span>"
                 f"<span class='hrs'>{h(fed_hrs(e['key']))}</span></div>"
                 + (f"<div class='note'>{h(FED_NOTES[e['key']])}</div>" if FED_NOTES.get(e["key"]) else "")
                 + "<ul>" + "".join(f"<li>{rich(b)}</li>" for b in bullets) + "</ul></div>")
    L.append("<h2>Earlier experience</h2><ul class='plain'>" + "".join(
        f"<li><b>{h(org)}</b>, {h(role)}, {h(loc)}, {h(dates)}, {h(hrs)}. {h(line)}</li>"
        for org, role, loc, dates, hrs, line in fed_earlier()) + "</ul>")
    L.append("<h2>Skills</h2><ul class='plain'>" + "".join(
        f"<li><b>{h(k)}:</b> {h(t)}</li>" for k, t in FED["skills"]) + "</ul>")
    L.append(f"<h2>Publications, education and certification</h2><p>{rich(FED['publications'])}</p><p>"
             + " &nbsp;·&nbsp; ".join([f"<b>{h(s)}</b>, {h(d)} ({a}–{b})" for s, d, a, b in EDUCATION]
                                      + [f"<b>{h(c)}</b>, {h(o)} ({y})" for c, o, y in CERTS]) + "</p>")
    L.append("</body></html>")
    return "".join(L)


def fed_docx(path):
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    d = Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Inches(0.5)
    base = d.styles["Normal"]
    base.font.name = "Arial"
    base.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    base.font.size = Pt(10)
    base.paragraph_format.space_after = Pt(1.5)
    base.paragraph_format.line_spacing = 1.0
    for style in ("List Bullet",):
        d.styles[style].font.name = "Arial"
        d.styles[style].font.size = Pt(10)

    def add_rich(par, text):
        for t, style in spans(text):
            r = par.add_run(t)
            r.bold = style == "b" or None
            r.italic = style == "i" or None

    def heading(text):
        p = d.add_paragraph(); r = p.add_run(text.upper()); r.bold = True
        p.paragraph_format.space_before = Pt(5); p.paragraph_format.space_after = Pt(1.5)
        p.paragraph_format.keep_with_next = True
        bdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
        for k, val in (("w:val", "single"), ("w:sz", "4"), ("w:space", "1"), ("w:color", "999999")):
            b.set(qn(k), val)
        bdr.append(b); p._p.get_or_add_pPr().append(bdr)

    def bullet(text):
        p = d.add_paragraph(style="List Bullet"); p.paragraph_format.space_after = Pt(1)
        # Match the PDF's 13pt bullet indent so Word wraps lines where Chrome does (page count).
        p.paragraph_format.left_indent = Pt(13); p.paragraph_format.first_line_indent = Pt(-10)
        add_rich(p, text)

    def two_col(left, right, bold=False, italic=False):
        p = d.add_paragraph(); p.paragraph_format.space_after = Pt(0); p.paragraph_format.keep_with_next = True
        p.paragraph_format.tab_stops.add_tab_stop(Inches(7.5), alignment=2)
        r = p.add_run(left); r.bold = bold or None; r.italic = italic or None
        p.add_run(f"\t{right}")

    p = d.add_paragraph(); r = p.add_run(NAME); r.bold = True; r.font.size = Pt(18)
    p.paragraph_format.space_after = Pt(0)
    p = d.add_paragraph(); r = p.add_run(FED["title"]); r.bold = True; p.paragraph_format.space_after = Pt(0)
    p = d.add_paragraph(); r = p.add_run(FED["target"]); r.bold = True; p.paragraph_format.space_after = Pt(0)
    d.add_paragraph("  ·  ".join(fed_contact()))

    heading("Summary"); add_rich(d.add_paragraph(), FED["summary"])
    heading("Qualification highlights")
    for b in FED["highlights"]:
        bullet(b)
    heading("Professional experience")
    for e, bullets in fed_jobs():
        two_col(f"{e['org']}  ·  {e['loc']}", fed_span(e["key"], e["start"], e["end"]), bold=True)
        two_col(e["role"], fed_hrs(e["key"]), italic=True)
        if FED_NOTES.get(e["key"]):
            d.add_paragraph(FED_NOTES[e["key"]]).paragraph_format.space_after = Pt(1)
        for b in bullets:
            bullet(b)
    heading("Earlier experience")
    for org, role, loc, dates, hrs, line in fed_earlier():
        p = d.add_paragraph(); r = p.add_run(org); r.bold = True
        p.add_run(f", {role}, {loc}, {dates}, {hrs}. {line}")
    heading("Skills")
    for k, t in FED["skills"]:
        p = d.add_paragraph(); r = p.add_run(f"{k}: "); r.bold = True; p.add_run(t)
    heading("Publications, education and certification")
    add_rich(d.add_paragraph(), FED["publications"])
    p = d.add_paragraph()
    for i, (s, deg, a, b) in enumerate(EDUCATION):
        p.add_run("  ·  " if i else "").bold = None
        r = p.add_run(s); r.bold = True; p.add_run(f", {deg} ({a}–{b})")
    for c, o, y in CERTS:
        p.add_run("  ·  "); r = p.add_run(c); r.bold = True; p.add_run(f", {o} ({y})")

    cp = d.core_properties
    cp.author = NAME
    cp.title = f"{NAME}: {FED['title']}"
    cp.subject = FED["tagline"]
    cp.keywords = ", ".join(FED["keywords"])
    d.save(path)


def select_application(name):
    """Rebind the module-level federal data to another application profile."""
    if name == "irs":
        return
    if name not in APPLICATIONS:
        sys.exit(f"unknown --application={name}; choose irs or one of {', '.join(sorted(APPLICATIONS))}")
    a = APPLICATIONS[name]
    globals().update(FED=a["fed"], FED_BULLETS=a["bullets"], FED_DIR=a["dir"], DATE_STYLE=a["date_style"],
                     FED_LOCATION=a.get("location", FED_LOCATION))


# Federal PDFs come from headless Chrome (exact 10pt layout), not the LaTeX path the public résumés use.
def chrome_path():
    for p in (os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if p and os.path.exists(p):
            return p
    return None


def fed_pdf(v, html_path, pdf_path):
    chrome = chrome_path()
    if not chrome:
        print(f"  skipped {pdf_path}: Chrome not found (set CHROME=...)")
        return
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    with tempfile.TemporaryDirectory() as profile:
        # Headless Chrome sometimes lingers after printing, so wait for a complete PDF
        # (size stable and ending in %%EOF), then stop the process ourselves.
        proc = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                                 "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                 f"--user-data-dir={profile}", f"--print-to-pdf={os.path.abspath(pdf_path)}",
                                 "file://" + os.path.abspath(html_path)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        last, deadline = -1, time.time() + 90
        while time.time() < deadline:
            time.sleep(0.5)
            if proc.poll() is not None and os.path.exists(pdf_path):
                break
            if os.path.exists(pdf_path):
                size = os.path.getsize(pdf_path)
                with open(pdf_path, "rb") as fh:
                    fh.seek(max(0, size - 1024))
                    done = b"%%EOF" in fh.read()
                if done and size == last:
                    break
                last = size
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
    if not os.path.exists(pdf_path):
        raise RuntimeError(f"Chrome did not produce {pdf_path}")
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        print("  pypdf not installed: PDF written without metadata")
        return
    writer = PdfWriter(clone_from=PdfReader(pdf_path))
    writer.add_metadata({"/Title": f"{NAME}: {v['title']}", "/Author": NAME,
                         "/Subject": plain(v["tagline"]), "/Keywords": ", ".join(v["keywords"]),
                         "/Creator": "tools/build_resume.py (federal)"})
    with open(pdf_path, "wb") as f:
        writer.write(f)


def build_federal():
    check_federal()
    out = os.path.join(OUT, FED_DIR)
    os.makedirs(out, exist_ok=True)
    stem = os.path.join(out, FED["stem"])
    with open(stem + ".txt", "w", encoding="utf-8") as f:
        f.write(fed_txt())
    with open(stem + ".html", "w", encoding="utf-8") as f:
        f.write(fed_html())
    fed_docx(stem + ".docx")
    pages = None
    if MAKE_PDF:
        fed_pdf(FED, stem + ".html", stem + ".pdf")
        try:
            from pypdf import PdfReader
            pages = len(PdfReader(stem + ".pdf").pages)
        except (ImportError, FileNotFoundError):
            pass
    print(f"wrote federal résumé → {out}/{FED['stem']}.(txt|html|docx|pdf)")
    if pages is not None:
        print(f"  PDF is {pages} page(s); the announcement allows 2")
    todo = fed_unresolved()
    for t in todo:
        print(f"  TODO {t}")
    if (pages is not None and pages > 2) or (FINAL and todo):
        sys.exit(f"federal build failed: {'over two pages' if pages and pages > 2 else f'{len(todo)} items unresolved'}")


# ---------------------------------------------------------------- write
def write(name, text):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(text)


def render(v, out_dir=None, make_pdf=None):
    """Write one variant's TXT, HTML, TeX, DOCX and (optionally) PDF into out_dir; return its file names."""
    out_dir = OUT if out_dir is None else out_dir
    make_pdf = MAKE_PDF if make_pdf is None else make_pdf
    f = files(v)
    for name, text in ((f["txt"], txt(v)), (f["html"], html_doc(v)), (f["tex"], latex_doc(v))):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as fh:
            fh.write(text)
    docx_doc(v, os.path.join(out_dir, f["docx"]))
    if make_pdf:
        pdf(v, os.path.join(out_dir, f["tex"]), os.path.join(out_dir, f["pdf"]))
    return f


def main():
    if FEDERAL:
        load_private_profiles()
        select_application(APP)
        build_federal()
        sys.exit(0)

    check_services()
    os.makedirs(os.path.join(OUT, "freelance"), exist_ok=True)
    write("README.md", md())
    write("SERVICES.md", services_page())
    write("freelance/upwork.md", upwork_page())
    write("freelance/fiverr-pro.md", fiverr_page())
    write("profile.jsonld", json.dumps(json_ld(VARIANTS["default"]), indent=2, ensure_ascii=False) + "\n")
    write("resume.json", json.dumps(json_resume(), indent=2, ensure_ascii=False) + "\n")
    write("llms.txt", llms_txt())
    write("CITATION.cff", citation_cff())
    for key, v in VARIANTS.items():
        f = render(v)
        print(f"wrote {key}: {', '.join(sorted(f.values()))}")
    print("wrote README.md, SERVICES.md, freelance/, profile.jsonld, resume.json, llms.txt, CITATION.cff →", OUT)


# Importable: `import build_resume` reuses the facts and renderers without writing anything,
# so a private script (for example under the git-ignored applications/) can build its own framing.
if __name__ == "__main__":
    main()
