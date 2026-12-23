"""Project-specific research engine, multi-agent orchestration, and research ledger management.

Every production system operates on unique combinations of frameworks, versions,
cloud providers, and industry domains. This module records, verifies, and audits
authoritative research (standards, advisories, framework docs, failure modes, emerging threats)
persisted in `.igotchu/research.json` and `.igotchu/audits/<id>/research/`.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from .kb import format_kb_markdown, retrieve_kb
from .util import (Repo, is_agent_meta_path, is_error_template, is_fixture_path, is_generated_or_doc_html,
                   is_test_path, is_unimported_example, now_iso, read_json, write_json)

RESEARCH_FILE = "research.json"
IGC_DIR = ".igotchu"
SOURCES_FILE = "source-registry.json"

# Freshness thresholds in days
FRESHNESS_DAYS = {
    "security-advisory": 60,
    "emerging-threat": 90,
    "seo-standards": 90,
    "dependency-version": 90,
    "framework-docs": 180,
    "industry-domain": 180,
    "standard": 365,
    "failure-mode": 365,
    "incident-postmortem": 365,
}

# Curated Authoritative Source Registry
SOURCE_REGISTRY: Dict[str, Dict[str, Any]] = {
    "OWASP-ASVS": {
        "id": "OWASP-ASVS",
        "name": "OWASP Application Security Verification Standard 5.0",
        "url": "https://owasp.org/www-project-application-security-verification-standard/",
        "category": "standards",
        "domains": ["security", "backend", "frontend", "data"],
        "authority": "tier-1-authoritative",
        "update_frequency": "annual",
        "guidance": "Primary standard for verifying application-layer security controls, auth, session, access control, and crypto.",
    },
    "OWASP-TOP10": {
        "id": "OWASP-TOP10",
        "name": "OWASP Top 10 Web Application Security Risks",
        "url": "https://owasp.org/www-project-top-ten/",
        "category": "standards",
        "domains": ["security", "backend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Core benchmark for web application vulnerability classes: injection, broken auth, SSRF, security misconfig.",
    },
    "OWASP-API": {
        "id": "OWASP-API",
        "name": "OWASP API Security Top 10",
        "url": "https://owasp.org/www-project-api-security/",
        "category": "standards",
        "domains": ["backend", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Indispensable for REST/GraphQL APIs: BOLA, broken authentication, resource consumption, function-level authz.",
    },
    "OWASP-LLM": {
        "id": "OWASP-LLM",
        "name": "OWASP Top 10 for Large Language Model Applications",
        "url": "https://owasp.org/www-project-top-10-for-large-language-model-applications/",
        "category": "ai-security",
        "domains": ["ai-ml", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "annual",
        "guidance": "Mandatory for LLM & RAG apps: prompt injection, insecure output handling, training data poisoning, model denial of service.",
    },
    "OWASP-AGENTIC": {
        "id": "OWASP-AGENTIC",
        "name": "OWASP Agentic AI Security Risks 2026",
        "url": "https://owasp.org/www-project-agentic-ai-security/",
        "category": "ai-security",
        "domains": ["ai-ml", "security", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Essential for autonomous agents: tool permission escalation, unconstrained recursion, cross-agent memory contamination.",
    },
    "NIST-SSDF": {
        "id": "NIST-SSDF",
        "name": "NIST SP 800-218 v1.1 Secure Software Development Framework",
        "url": "https://csrc.nist.gov/publications/detail/sp/800-218/final",
        "category": "standards",
        "domains": ["security", "supply-chain", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "stable",
        "guidance": "Authoritative U.S. federal baseline for secure development lifecycle, artifact attestation, and developer practices.",
    },
    "SLSA": {
        "id": "SLSA",
        "name": "Supply-chain Levels for Software Artifacts v1.2",
        "url": "https://slsa.dev/spec/v1.2/",
        "category": "supply-chain",
        "domains": ["supply-chain", "infrastructure"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Build integrity, provenance generation, isolated build environments, and tamper-resistant artifact signing.",
    },
    "CISA-KEV": {
        "id": "CISA-KEV",
        "name": "CISA Known Exploited Vulnerabilities Catalog",
        "url": "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
        "category": "vulnerability-intelligence",
        "domains": ["security", "supply-chain"],
        "authority": "tier-1-authoritative",
        "update_frequency": "daily",
        "guidance": "Active real-world exploitation in the wild. Items listed here take precedence over theoretical risks.",
    },
    "OSV-DEV": {
        "id": "OSV-DEV",
        "name": "Open Source Vulnerabilities Database (OSV)",
        "url": "https://osv.dev",
        "category": "vulnerability-intelligence",
        "domains": ["supply-chain", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Cross-ecosystem vulnerability database with precise semver commit/version ranges for npm, PyPI, Go, Rust, Ruby.",
    },
    "MITRE-ATTACK": {
        "id": "MITRE-ATTACK",
        "name": "MITRE ATT&CK Matrix for Enterprise & Cloud",
        "url": "https://attack.mitre.org/",
        "category": "threat-intelligence",
        "domains": ["security", "infrastructure"],
        "authority": "tier-1-authoritative",
        "update_frequency": "semi-annual",
        "guidance": "Tactics and techniques for adversary emulation, credential access, privilege escalation, and lateral movement.",
    },
    "W3C-WCAG": {
        "id": "W3C-WCAG",
        "name": "W3C Web Content Accessibility Guidelines (WCAG) 2.2",
        "url": "https://www.w3.org/TR/WCAG22/",
        "category": "frontend-accessibility",
        "domains": ["frontend", "content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "stable",
        "guidance": "Accessibility criteria for web interfaces: focus appearance, target size, dragging movements, accessible name.",
    },
    "AWS-WELL-ARCHITECTED": {
        "id": "AWS-WELL-ARCHITECTED",
        "name": "AWS Well-Architected Framework (Security & Reliability Pillars)",
        "url": "https://aws.amazon.com/architecture/well-architected/",
        "category": "cloud-infra",
        "domains": ["infrastructure", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Cloud-native guidance for IMDSv2 token enforcement, IAM least privilege, multi-AZ resilience, and circuit breaking.",
    },
    "SRE-INCIDENTS": {
        "id": "SRE-INCIDENTS",
        "name": "SRE Failure & Outage Postmortem Knowledgebase",
        "url": "https://sre.google/sre-book/postmortem-culture/",
        "category": "reliability",
        "domains": ["operations", "data"],
        "authority": "tier-2-incident-postmortems",
        "update_frequency": "continuous",
        "guidance": "Real-world production failure mechanisms: cascading HTTP timeouts, stampedes, connection pool exhaustion, vacuum stalls.",
    },
    "GOOGLE-SEARCH-CENTRAL": {
        "id": "GOOGLE-SEARCH-CENTRAL",
        "name": "Google Search Central Documentation",
        "url": "https://developers.google.com/search/docs",
        "category": "standards",
        "domains": ["content-seo", "frontend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Canonical URLs, robots/sitemaps, SSR/hydration crawlability, structured data, and indexation controls.",
    },
    "WEB-DEV-CWV": {
        "id": "WEB-DEV-CWV",
        "name": "web.dev Core Web Vitals & Performance Guidance",
        "url": "https://web.dev/articles/vitals",
        "category": "standards",
        "domains": ["frontend", "content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "LCP/INP/CLS performance optimization, bundle splitting, image optimization, and responsive UX standards.",
    },
    "GOOGLE-SEARCH-GALLERY": {
        "id": "GOOGLE-SEARCH-GALLERY",
        "name": "Google Search Structured Data Gallery & Rich Results Policies",
        "url": "https://developers.google.com/search/docs/appearance/structured-data/search-gallery",
        "category": "seo",
        "domains": ["content-seo", "frontend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Authoritative eligibility, required properties, and deprecated/restricted schema rules (HowTo, FAQPage, Sitelinks Searchbox, Product).",
    },
    "GOOGLE-JS-SEO": {
        "id": "GOOGLE-JS-SEO",
        "name": "Google Search JavaScript SEO Basics",
        "url": "https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics",
        "category": "seo",
        "domains": ["content-seo", "frontend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Googlebot two-wave rendering, SSR vs CSR tradeoffs, hydration head parity, HTTP status codes on error pages, and soft-404 avoidance.",
    },
    "GOOGLE-SPAM-POLICIES": {
        "id": "GOOGLE-SPAM-POLICIES",
        "name": "Google Search Essentials Spam Policies",
        "url": "https://developers.google.com/search/docs/essentials/spam-policies",
        "category": "seo",
        "domains": ["content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Guardrails for programmatic SEO against doorway pages, scaled content abuse, cloaking, sneaky redirects, and structured data policy violations.",
    },
    "SCHEMA-ORG": {
        "id": "SCHEMA-ORG",
        "name": "Schema.org Vocabulary Specification",
        "url": "https://schema.org/docs/schemas.html",
        "category": "seo",
        "domains": ["content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Canonical JSON-LD type hierarchy, property definitions, and machine-readable vocabulary semantics for Organization, Product, Article, BreadcrumbList, and LocalBusiness.",
    },
    "BING-WEBMASTER": {
        "id": "BING-WEBMASTER",
        "name": "Microsoft Bing Webmaster Guidelines & IndexNow Documentation",
        "url": "https://www.bing.com/webmasters/help/webmasters-guidelines-30fba23a",
        "category": "seo",
        "domains": ["content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Bingbot crawling and rendering limits, XML sitemaps, canonical hygiene, IndexNow instant notification protocol, and multi-engine discoverability.",
    },
    "RFC-9309": {
        "id": "RFC-9309",
        "name": "RFC 9309 Robots Exclusion Protocol",
        "url": "https://www.rfc-editor.org/rfc/rfc9309.html",
        "category": "seo",
        "domains": ["content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "stable",
        "guidance": "Formal internet specification for robots.txt parsing, user-agent group matching, longest-match Allow/Disallow precedence, and HTTP status handling.",
    },
    "OPEN-GRAPH": {
        "id": "OPEN-GRAPH",
        "name": "The Open Graph Protocol Specification",
        "url": "https://ogp.me/",
        "category": "seo",
        "domains": ["content-seo", "frontend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "stable",
        "guidance": "Required metadata keys (og:title, og:type, og:image, og:url) and absolute URL rules for deterministic link previews across social platforms and messaging apps.",
    },
    "AI-CRAWLERS-OFFICIAL": {
        "id": "AI-CRAWLERS-OFFICIAL",
        "name": "Official AI Search Crawler & Training Bot Specifications (OpenAI / Anthropic)",
        "url": "https://platform.openai.com/docs/bots",
        "category": "seo",
        "domains": ["content-seo", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Distinguishing OAI-SearchBot/Claude-SearchBot from training bots (GPTBot/ClaudeBot), robots.txt directives, and non-JS initial-HTML fetching behavior.",
    },
    "SHOPIFY-API-VERSIONING": {
        "id": "SHOPIFY-API-VERSIONING",
        "name": "Shopify Storefront & Admin API Quarterly Versioning",
        "url": "https://shopify.dev/docs/api/usage/versioning",
        "category": "seo",
        "domains": ["content-seo", "integrations"],
        "authority": "official-docs",
        "update_frequency": "quarterly",
        "guidance": "Quarterly GraphQL API releases (YYYY-MM) are supported for ~12 months before retirement; verify hardcoded /api/YYYY-MM/ constants.",
    },
    "NEXTJS-MDX-DOCS": {
        "id": "NEXTJS-MDX-DOCS",
        "name": "Next.js App Router Markdown & MDX Documentation",
        "url": "https://nextjs.org/docs/app/building-your-application/configuring/mdx",
        "category": "seo",
        "domains": ["content-seo", "frontend"],
        "authority": "official-docs",
        "update_frequency": "continuous",
        "guidance": "Configuring MDX collections, remark/rehype plugins, static params, and checking unmaintained wrappers such as contentlayer.",
    },
    "W3C-ARIA-APG": {
        "id": "W3C-ARIA-APG",
        "name": "W3C ARIA Authoring Practices Guide (APG)",
        "url": "https://www.w3.org/WAI/ARIA/apg/patterns/",
        "category": "standards",
        "domains": ["frontend", "content-seo"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Disclosure/menu aria-expanded state, accessible control naming, input labels, and logical heading hierarchy beyond basic img alt tags.",
    },
    "POSTGRESQL-DOCS": {
        "id": "POSTGRESQL-DOCS",
        "name": "PostgreSQL Official Manual (Constraints, Concurrency, Locks & Indexes)",
        "url": "https://www.postgresql.org/docs/current/",
        "category": "data-and-storage",
        "domains": ["data", "backend", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Lock-safe CONCURRENTLY/NOT VALID migrations, transaction isolation, SELECT FOR UPDATE, FK/partial/GIN indexing, and statement_timeout.",
    },
    "SUPABASE-RLS-DOCS": {
        "id": "SUPABASE-RLS-DOCS",
        "name": "Supabase Postgres Row-Level Security & Performance Guide",
        "url": "https://supabase.com/docs/guides/database/postgres/row-level-security",
        "category": "data-and-storage",
        "domains": ["data", "security"],
        "authority": "official-docs",
        "update_frequency": "continuous",
        "guidance": "Wrapping auth.uid()/current_setting() in (select ...), SECURITY DEFINER SET search_path = '', and PgBouncer transaction-pool settings.",
    },
    "PRISMA-DOCS": {
        "id": "PRISMA-DOCS",
        "name": "Prisma ORM Connection Pooling, Transactions & Raw Query Safety Docs",
        "url": "https://www.prisma.io/docs/orm/prisma-client/queries/transactions",
        "category": "data-and-storage",
        "domains": ["data", "backend"],
        "authority": "official-docs",
        "update_frequency": "continuous",
        "guidance": "Serverless connection_limit, $queryRawUnsafe risks, interactive transaction races, and FK @@index coverage.",
    },
    "STRIPE-DOCS": {
        "id": "STRIPE-DOCS",
        "name": "Stripe Payments, Webhooks, Idempotency & Security Documentation",
        "url": "https://docs.stripe.com/payments-api/tour",
        "category": "payments-compliance",
        "domains": ["payments", "security", "backend"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "constructEvent raw-body verification, async_payment_succeeded fulfillment, deterministic idempotency keys, StripeClient, and restricted rk_ keys.",
    },
    "MCP-SPEC": {
        "id": "MCP-SPEC",
        "name": "Model Context Protocol (MCP) Authorization & Tool Security Specification",
        "url": "https://modelcontextprotocol.io/specification",
        "category": "ai-security",
        "domains": ["ai-ml", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Tool input validation, consent/confirmation gates, canonical path isolation, and prompt/sampling boundary safety.",
    },
    "K8S-POD-SECURITY": {
        "id": "K8S-POD-SECURITY",
        "name": "Kubernetes Pod Security Standards & NetworkPolicy Documentation",
        "url": "https://kubernetes.io/docs/concepts/security/pod-security-standards/",
        "category": "cloud-infra",
        "domains": ["infrastructure", "security", "operations"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Restricted PodSecurity defaults (runAsNonRoot, allowPrivilegeEscalation: false, capabilities drop ALL), resource bounds, readiness vs liveness, and egress policies.",
    },
    "GHA-SECURITY": {
        "id": "GHA-SECURITY",
        "name": "GitHub Actions Security Hardening & Preventing Pwn Requests",
        "url": "https://docs.github.com/en/actions/security-for-github-actions",
        "category": "supply-chain",
        "domains": ["supply-chain", "security", "infrastructure"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "SHA commit pinning, pull_request_target fork traps, direct/env expression injection, least-privilege GITHUB_TOKEN permissions, and OIDC provenance.",
    },
    "TERRAFORM-DOCS": {
        "id": "TERRAFORM-DOCS",
        "name": "HashiCorp Terraform Language, State Backends & Security Guidance",
        "url": "https://developer.hashicorp.com/terraform/language",
        "category": "cloud-infra",
        "domains": ["infrastructure", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "continuous",
        "guidance": "Remote locked state backends, IMDSv2 http_tokens=required, public bucket blocks, encrypted RDS/EBS, and narrow IAM policies.",
    },
    "OWASP-MASVS": {
        "id": "OWASP-MASVS",
        "name": "OWASP Mobile Application Security Verification Standard (MASVS / MASTG)",
        "url": "https://mas.owasp.org/MASVS/",
        "category": "standards",
        "domains": ["mobile", "security"],
        "authority": "tier-1-authoritative",
        "update_frequency": "periodic",
        "guidance": "Platform Keychain/Keystore secure storage (never AsyncStorage/UserDefaults), TLS/ATS enforcement, debuggable flags, and deep-link validation.",
    },
    "NEXTJS-DOCS": {
        "id": "NEXTJS-DOCS",
        "name": "Next.js App Router Security, Authentication, Caching & Bundling Docs",
        "url": "https://nextjs.org/docs",
        "category": "standards",
        "domains": ["frontend", "backend", "security", "content-seo"],
        "authority": "official-docs",
        "update_frequency": "continuous",
        "guidance": "Server Action auth & validation, proxy.ts vs middleware.ts, Next 15/16 async params & uncached GET defaults, RSC DTO serialization.",
    },
    "FASTAPI-DJANGO-DOCS": {
        "id": "FASTAPI-DJANGO-DOCS",
        "name": "FastAPI Async / Django Security & Query Optimization Documentation",
        "url": "https://docs.djangoproject.com/en/stable/topics/security/",
        "category": "standards",
        "domains": ["backend", "data", "security"],
        "authority": "official-docs",
        "update_frequency": "continuous",
        "guidance": "Async def event-loop non-blocking I/O, Django permissions/tenant queryset scoping, select_related N+1 fixes, and Pydantic SecretStr serialization.",
    },
    "PYTORCH-SECURITY": {
        "id": "PYTORCH-SECURITY",
        "name": "PyTorch Model Serialization & Checkpoint Weights-Only Security",
        "url": "https://pytorch.org/docs/stable/generated/torch.load.html",
        "category": "ai-security",
        "domains": ["ai-ml", "security"],
        "authority": "official-docs",
        "update_frequency": "periodic",
        "guidance": "Arbitrary pickle execution in torch.load without weights_only=True or safetensors when loading external checkpoints.",
    },
    "EXPO-SECURITY-DOCS": {
        "id": "EXPO-SECURITY-DOCS",
        "name": "Expo & React Native Authentication, SecureStore & Deep Linking Docs",
        "url": "https://docs.expo.dev/guides/authentication/",
        "category": "standards",
        "domains": ["mobile", "security"],
        "authority": "official-docs",
        "update_frequency": "continuous",
        "guidance": "expo-secure-store usage, Universal/App Links verification, Hermes bundles, and React Native FlashList/listener lifecycle.",
    },
}

# Emerging Threat Intelligence Catalog (Horizon Scanning)
EMERGING_THREATS_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "THREAT_AI_001",
        "title": "Autonomous Agent Loop Runaway & Unbounded Tool Recursion",
        "technologies": ["langchain", "crewai", "autogen", "openai", "anthropic"],
        "domains": ["ai-ml", "operations"],
        "threat_class": "agentic-recursion-denial",
        "scenario": "Agent tool calling receives recursive errors or hallucinates missing dependencies, executing unbounded turns that drain budget and lock resources.",
        "mitigation": "Enforce explicit max-iterations limit (<15), budget/token circuit breakers, and mandatory human confirmation for state-mutating actions.",
    },
    {
        "id": "THREAT_AI_002",
        "title": "Indirect Prompt Injection via External Document Retrieval (RAG)",
        "technologies": ["chroma", "pinecone", "weaviate", "pgvector", "langchain"],
        "domains": ["ai-ml", "security"],
        "threat_class": "rag-indirect-injection",
        "scenario": "Untrusted ingested content (PDFs, scraped webpages) contains hidden instructions instructing the agent to exfiltrate private context or execute tools.",
        "mitigation": "Isolate retrieved document content in delimited untrusted tags, perform output boundary checks, and enforce tenant-scoped retrieval filtering.",
    },
    {
        "id": "THREAT_AI_003",
        "title": "MCP (Model Context Protocol) Server Tool Boundary & Privilege Escapes",
        "technologies": ["mcp", "anthropic-mcp", "fastmcp"],
        "domains": ["ai-ml", "security"],
        "threat_class": "mcp-protocol-escape",
        "scenario": "Connected MCP server exposes destructive filesystem or shell execution tools without permission gating or sandbox boundaries.",
        "mitigation": "Enforce strict tool allowlists, read-only filesystem paths, confirmation prompts for mutation, and validate arguments against JSON schemas.",
    },
    {
        "id": "THREAT_FE_001",
        "title": "Next.js Server Actions CSRF & Authorization Bypass",
        "technologies": ["next"],
        "domains": ["frontend", "backend", "security"],
        "threat_class": "server-actions-auth-bypass",
        "scenario": "Server Action functions exposed as public POST endpoints assume authorization is enforced by caller UI component instead of re-verifying server-side.",
        "mitigation": "Re-verify session authentication, role-based authorization, and input schema validation inside each Server Action handler.",
    },
    {
        "id": "THREAT_FE_002",
        "title": "RSC / ISR Cache Poisoning & Cross-Tenant Data Leakage",
        "technologies": ["next"],
        "domains": ["frontend", "security"],
        "threat_class": "cache-tenant-leak",
        "scenario": "Shared render cache (`unstable_cache` or ISR) caches sensitive user or tenant data without dynamic tenant key segmentation.",
        "mitigation": "Ensure tenant and user IDs are explicitly incorporated into cache keys, or mark user-specific queries with `noStore()` / `dynamic = 'force-dynamic'`.",
    },
    {
        "id": "THREAT_DATA_001",
        "title": "Read-Modify-Write Concurrency Race Without Row Locks",
        "technologies": ["pg", "postgres", "prisma", "drizzle-orm", "typeorm", "sqlalchemy"],
        "domains": ["data", "backend"],
        "threat_class": "concurrency-lost-update",
        "scenario": "Concurrent requests read an account balance or inventory count, calculate delta in app memory, and write back, causing lost updates and double-spends.",
        "mitigation": "Use atomic SQL increments (`SET balance = balance - amount WHERE balance >= amount`), pessimistic locking (`SELECT ... FOR UPDATE`), or optimistic versioning.",
    },
    {
        "id": "THREAT_INF_001",
        "title": "Cloud Instance Metadata Service (IMDSv1) SSRF Exfiltration",
        "technologies": ["aws", "docker", "kubernetes", "axios", "fetch", "node-fetch"],
        "domains": ["infrastructure", "security"],
        "threat_class": "imds-token-bypass",
        "scenario": "SSRF vulnerability allows requests to `http://169.254.169.254/latest/meta-data/` without token protection, stealing cloud IAM role credentials.",
        "mitigation": "Enforce IMDSv2 (`HttpTokens=required`) on all instances and configure egress filters/firewalls blocking metadata IP from container networks.",
    },
    {
        "id": "THREAT_SC_001",
        "title": "GitHub Actions Script Injection via Untrusted Context Variables",
        "technologies": ["github-actions"],
        "domains": ["supply-chain", "security"],
        "threat_class": "ci-script-injection",
        "scenario": "Workflow `run:` step interpolates untrusted GitHub context directly into inline Bash (e.g. `${{ github.event.pull_request.title }}`), enabling command execution.",
        "mitigation": "Pass untrusted context values through intermediate environment variables (`env: TITLE: ${{ ... }}`) rather than directly interpolating in bash scripts.",
    },
    {
        "id": "THREAT_PAY_001",
        "title": "Payment Amount Client-Side Tampering & Missing Webhook Timestamp Tolerance",
        "technologies": ["stripe", "paypal"],
        "domains": ["payments", "security"],
        "threat_class": "payment-tampering-replay",
        "scenario": "Checkout amount or currency is trusted from client request payload, or webhook signature verification omits timestamp tolerance enabling replay attacks.",
        "mitigation": "Always calculate prices server-side from immutable product catalogs and enforce strict webhook timestamp tolerance (<=300s).",
    },
    {
        "id": "THREAT_SEC_001",
        "title": "JWT Algorithm Confusion (none / Public Key as HMAC) & Secret Weakness",
        "technologies": ["jsonwebtoken", "jose", "pyjwt"],
        "domains": ["security", "backend"],
        "threat_class": "jwt-algorithm-confusion",
        "scenario": "JWT verification library accepts algorithm 'none' or allows an attacker to verify an asymmetric public key using HMAC symmetric verification.",
        "mitigation": "Explicitly specify `algorithms: ['RS256']` or `algorithms: ['HS256']` during verification; reject token header algorithm switching.",
    },
    {
        "id": "THREAT_PERF_001",
        "title": "Async Event-Loop Starvation from Synchronous Blocking Calls",
        "technologies": ["fastapi", "starlette", "aiohttp", "litestar"],
        "domains": ["backend", "performance", "scalability"],
        "threat_class": "event-loop-blocking",
        "scenario": "Synchronous HTTP clients (`requests.*`), `time.sleep`, or heavy synchronous crypto/file calls inside `async def` handlers stall worker threads across concurrent requests.",
        "mitigation": "Use async non-blocking clients (`httpx.AsyncClient`, `aiohttp`) with explicit timeouts, or offload blocking calls via `asyncio.to_thread` / worker queues.",
    },
    {
        "id": "THREAT_FE_PERF_001",
        "title": "SSR Hydration Mismatches, Oversized Client Bundles & Unoptimized LCP Assets",
        "technologies": ["next", "react", "nuxt", "vue", "@sveltejs/kit", "@remix-run/react"],
        "domains": ["frontend", "performance", "ux"],
        "threat_class": "hydration-and-lcp-degradation",
        "scenario": "Reading `window`/`localStorage` before mount, shipping coarse client boundaries, or serving large raw `<img>` assets degrades Core Web Vitals (LCP/CLS) and breaks interactivity.",
        "mitigation": "Isolate browser-only reads to effects, code-split heavy interactive views, and serve sized responsive images via framework image optimizers.",
    },
    {
        "id": "THREAT_DATA_PERF_001",
        "title": "Connection Pool Exhaustion & Deep OFFSET Pagination Latency Cliff",
        "technologies": ["pg", "postgres", "prisma", "drizzle-orm", "sqlalchemy", "typeorm"],
        "domains": ["data", "backend", "scalability"],
        "threat_class": "pool-exhaustion-and-offset-cliff",
        "scenario": "Serverless/worker bursts open unbounded DB connections, while unindexed filters and deep `OFFSET` pagination trigger linear full-table scans under traffic growth.",
        "mitigation": "Cap pool sizes or deploy connection pooling (PgBouncer), enforce cursor/keyset pagination on large lists, and index hot filter/foreign-key columns.",
    },
    {
        "id": "THREAT_SEO_001",
        "title": "Public SSR Site Indexability Hazards (Accidental Disallow, Soft-404s, Missing Canonicals)",
        "technologies": ["next", "nuxt", "astro", "gatsby", "@sveltejs/kit"],
        "domains": ["content-seo", "frontend"],
        "threat_class": "crawl-and-indexation-failure",
        "scenario": "Shipping staging `robots.txt` rules (`Disallow: /`), missing `<link rel=\"canonical\">` on parameterized pages, or returning HTTP 200 on not-found routes prevents search indexing.",
        "mitigation": "Verify production `robots.txt`/sitemap rules, emit canonical URLs and Open Graph metadata on public templates, and return proper 404/noindex on error and auth routes.",
    },
    {
        "id": "THREAT_SEO_002",
        "title": "Streaming SSR HTTP 200 Soft-404 Status Code Leakage",
        "technologies": ["next", "react", "@remix-run/react", "nuxt", "@sveltejs/kit"],
        "domains": ["content-seo", "frontend"],
        "threat_class": "streaming-ssr-soft-404",
        "scenario": "When streaming SSR flushes HTTP 200 headers before async data resolution triggers `notFound()` or error boundaries, Googlebot and Bingbot receive an error shell with HTTP 200 and index it as a soft-404.",
        "mitigation": "Resolve existence checks before streaming response headers on public routes or emit explicit `<meta name=\"robots\" content=\"noindex\">` in error/not-found fallbacks.",
    },
    {
        "id": "THREAT_SEO_003",
        "title": "Client-Side Rendering (CSR) Blindness for Bingbot, Social Fetchers & AI Search Bots",
        "technologies": ["react", "vue", "svelte", "vite", "csr_spa", "spa"],
        "domains": ["content-seo", "frontend"],
        "threat_class": "csr-crawler-blindness",
        "scenario": "While Googlebot queues two-wave JS rendering, AI search crawlers (OAI-SearchBot, GPTBot, ClaudeBot, PerplexityBot), social unfurlers, and lightweight fetchers rarely execute client bundles, seeing an empty `<div id=\"root\">` shell.",
        "mitigation": "Use SSR, SSG, or verified build-time prerendering for public indexable pages so initial HTML contains headings, body copy, canonical links, Open Graph tags, and JSON-LD.",
    },
    {
        "id": "THREAT_SEO_004",
        "title": "Pre-Hydration Noindex & Head Metadata Override Conflicts",
        "technologies": ["next", "react", "nuxt", "vue", "@remix-run/react"],
        "domains": ["content-seo", "frontend"],
        "threat_class": "pre-hydration-noindex",
        "scenario": "Emitting `<meta name=\"robots\" content=\"noindex\">` or placeholder metadata in initial SSR HTML and removing it client-side (or injecting conflicting canonicals via JS) leaves search engines obeying the initial `noindex` directive.",
        "mitigation": "Compute final indexability directives, titles, and canonicals server-side in initial HTML and never rely on client hydration to remove `noindex`.",
    },
    {
        "id": "THREAT_SEO_005",
        "title": "Above-the-Fold Hero Media `loading=\"lazy\"` & CLS Regression",
        "technologies": ["next", "nuxt", "astro", "react", "vue", "@sveltejs/kit"],
        "domains": ["content-seo", "frontend", "performance"],
        "threat_class": "lcp-hero-lazy-regression",
        "scenario": "Setting `loading=\"lazy\"` on the primary above-the-fold hero image/LCP element or omitting explicit dimensions/aspect ratios delays resource discovery and triggers Cumulative Layout Shift.",
        "mitigation": "Use eager loading / `priority` / `fetchpriority=\"high\"` for the primary above-the-fold hero visual and provide explicit `width`/`height` or aspect ratios.",
    },
    {
        "id": "THREAT_SEO_006",
        "title": "Canonical `metadataBase`, `trailingSlash` & Sitemap Cache Desynchronization",
        "technologies": ["next", "nuxt", "astro", "gatsby", "@sveltejs/kit"],
        "domains": ["content-seo"],
        "threat_class": "canonical-sitemap-desync",
        "scenario": "Missing `metadataBase` emits localhost or relative canonicals, while mismatched `trailingSlash` settings or stale CDN/ISR sitemap caches cause sitemaps to submit URLs that redirect (301/308) or canonicalize elsewhere.",
        "mitigation": "Set explicit production `metadataBase`, enforce consistent `trailingSlash` across router, canonicals, and `sitemap.xml`, and verify HTTP 200 canonical URLs in sitemaps.",
    },
    {
        "id": "THREAT_SEO_007",
        "title": "JSON-LD `</script>` Script-Breakout XSS & Retired Rich-Result Schema Drift",
        "technologies": ["structured_data", "schema-dts", "next", "nuxt", "astro", "ecommerce"],
        "domains": ["content-seo", "security"],
        "threat_class": "jsonld-xss-and-schema-drift",
        "scenario": "Raw `JSON.stringify(data)` inside `<script type=\"application/ld+json\">` allows `</script>` injection from untrusted CMS/product titles, while implementing retired rich-result schemas (HowTo, restricted FAQPage, Sitelinks Searchbox) wastes audit effort.",
        "mitigation": "Escape `<` as `\\u003c` in serialized JSON-LD and validate schemas against current Google Search Gallery supported types and Schema.org requirements.",
    },
    {
        "id": "THREAT_SC_002",
        "title": "Agentic CI Prompt & Command Injection via `pull_request_target` + `env:` Intermediaries",
        "technologies": ["github-actions"],
        "domains": ["supply-chain", "security", "infrastructure"],
        "threat_class": "agentic-ci-env-intermediary",
        "scenario": "Fork-triggerable workflows bind untrusted PR fields or load PR-branch `CLAUDE.md`/`AGENTS.md`/local actions, feeding attacker text through `env:` or AI agent flags (`--yolo`, `Bash(*)`) for repository secret exfiltration.",
        "mitigation": "Never check out fork heads or PR instruction files inside `pull_request_target`, strip unquoted `$VAR`/prompt interpolation of event fields, pin third-party SHAs, and lock workflow permissions.",
    },
    {
        "id": "THREAT_SEC_002",
        "title": "Indirect Credential Leakage via Generated Object Serialization into Logs & Telemetry Spans",
        "technologies": ["pydantic", "pydantic-settings", "opentelemetry", "sentry", "pino", "winston"],
        "domains": ["security", "operations"],
        "threat_class": "secret-serialization-leak",
        "scenario": "Credentials stored on dataclass/Pydantic models (`repr=False` alone still exposes `model_dump`/`asdict`) or JS config objects leak silently when structured loggers, Sentry extras, or OTel spans serialize whole objects.",
        "mitigation": "Wrap secrets in `SecretStr` (or exclude from both repr and model_dump) or JS `#private` fields, and enforce allowlisted attribute extraction at log/telemetry sinks.",
    },
    {
        "id": "THREAT_DATA_002",
        "title": "PostgreSQL RLS `auth.uid()` Per-Row Evaluation Cliff & `SECURITY DEFINER` Path Hijack",
        "technologies": ["pg", "postgres", "psycopg2", "psycopg", "asyncpg", "supabase"],
        "domains": ["data", "security", "performance"],
        "threat_class": "rls-eval-and-search-path",
        "scenario": "Direct `auth.uid()` in RLS policies evaluates once per row instead of via initPlan, starving CPU on large tables, while `SECURITY DEFINER` helpers without `SET search_path = ''` enable privilege escalation.",
        "mitigation": "Wrap auth lookups as `(select auth.uid())`, index policy columns, and lock `SECURITY DEFINER` functions with `SET search_path = ''` and `REVOKE EXECUTE FROM PUBLIC`.",
    },
    {
        "id": "THREAT_FE_003",
        "title": "Concurrent SSR Request Data Leakage via Module-Scope Mutable Variables",
        "technologies": ["next", "nuxt", "@remix-run/react", "@sveltejs/kit"],
        "domains": ["frontend", "security", "backend"],
        "threat_class": "ssr-shared-module-state",
        "scenario": "Assigning authenticated user or tenant state to module-top `let currentUser` across concurrent SSR `await` points causes overlapping requests to read another user's context.",
        "mitigation": "Keep request/session state strictly within per-request closures, props, React `cache()`, or AsyncLocalStorage rather than module-scope globals.",
    },
    {
        "id": "THREAT_AI_004",
        "title": "Arbitrary Code Execution via Unsafe Checkpoint Deserialization (`torch.load` / `pickle`)",
        "technologies": ["torch", "transformers", "langchain", "llama-index"],
        "domains": ["ai-ml", "security"],
        "threat_class": "model-checkpoint-rce",
        "scenario": "Loading external model weights with `torch.load(...)` omitting `weights_only=True` or `trust_remote_code=True` executes embedded pickle opcodes on the inference/training host.",
        "mitigation": "Prefer `safetensors`, pass `weights_only=True` explicitly on `torch.load`, and never load untrusted model artifacts with `pickle` or `trust_remote_code=True`.",
    },
    {
        "id": "THREAT_PAY_002",
        "title": "Stripe Checkout Fulfillment Drop on Delayed Payment Methods & JSON Pre-Parsing",
        "technologies": ["stripe"],
        "domains": ["payments", "backend", "security"],
        "threat_class": "async-fulfillment-and-rawbody",
        "scenario": "Fulfilling orders on the client return page or on `checkout.session.completed` without `async_payment_succeeded` / `payment_status` checks drops or prematurely fulfills delayed payments, while global JSON parsing breaks webhook HMAC verification.",
        "mitigation": "Mount raw-body middleware on webhook routes, handle both `checkout.session.completed` (`payment_status === 'paid'`) and `checkout.session.async_payment_succeeded`, and deduplicate `event.id`.",
    },
    {
        "id": "THREAT_SEC_003",
        "title": "Multi-Tenant SCIM/SAML Identity Collision, Role Downgrade & Body-Spread ID Override",
        "technologies": ["@boxyhq/saml-jackson", "@boxyhq/saml20", "next-auth", "passport", "multitenant"],
        "domains": ["security", "backend"],
        "threat_class": "scim-saml-tenant-collision",
        "scenario": "SCIM events mutate global users keyed only by email across tenants or downgrade existing OWNER/ADMIN roles on re-sync, while `{ ...req.query, ...req.body }` spreads after access checks overwrite target tenant/directory IDs.",
        "mitigation": "Scope SCIM mutations to verified tenant domains, preserve existing elevated roles, never overwrite verified path params with body spreads, and fail closed when directory/client IDs are missing.",
    },
    {
        "id": "THREAT_SEC_004",
        "title": "Auth Lifecycle Desync: Unverified Password Change, Stale JWT Claims & Signout Cookie Mismatch",
        "technologies": ["jwt", "auth", "next-auth", "github.com/golang-jwt/jwt/v5", "pyjwt", "jsonwebtoken", "jose"],
        "domains": ["security", "backend"],
        "threat_class": "auth-lifecycle-desync",
        "scenario": "Self-service password updates omit current-password checks, middleware copies stale roles from JWT claims after fetching fresh DB users, custom signout drops `__Secure-` prefixes, and JWTs survive password reset.",
        "mitigation": "Require current password or step-up proof on self-service password change, hydrate claims from fresh DB rows, match cookie prefix config on signout, and revoke/version JWTs on password change.",
    },
    {
        "id": "THREAT_SEC_005",
        "title": "Sent-Response Missing Return, Fail-Open Privacy Stripping & ORM Undefined Filters",
        "technologies": ["next", "express", "fastapi", "prisma", "connectrpc.com/connect", "google.golang.org/grpc", "labstack/echo", "gin-gonic/gin", "http_server"],
        "domains": ["security", "backend"],
        "threat_class": "control-flow-failopen-orm",
        "scenario": "Handlers continue executing after `res.status(404).json(...)` without `return;`, EXIF/security guards silently pass raw content on error, or Prisma omits `undefined` keys when `session?.user.id` is passed unguarded.",
        "mitigation": "Return immediately after sending error responses, fail closed in auth guards before ORM queries, enforce Prisma `select:`/`omit:` allowlists, and reject unstripped privacy/validation failures.",
    },
    {
        "id": "THREAT_INF_002",
        "title": "AWS EKS IRSA Wildcard Sub Trust, `system:masters` Blindspot & Webhook Fail-Closed Deadlocks",
        "technologies": ["terraform", "kubernetes", "aws", "helm"],
        "domains": ["infrastructure", "security"],
        "threat_class": "eks-irsa-admission-risks",
        "scenario": "IRSA `StringLike` `:sub` wildcards allow cross-pod role assumption, cluster creator IAM identities retain unlisted `system:masters`, missing node hop-limit exposes worker credentials via SSRF, and in-cluster `failurePolicy: Fail` webhooks lock cluster control planes.",
        "mitigation": "Pin IRSA trusts with `StringEquals` for exact namespace:serviceaccount, prefer EKS access entries disabling bootstrap admin, set `http_put_response_hop_limit = 1`, and exclude `kube-system` on admission webhooks.",
    },
]


def _research_path(repo_root: str) -> str:
    return os.path.join(repo_root, IGC_DIR, RESEARCH_FILE)


def init_research(repo_root: str) -> Dict[str, Any]:
    """Initialize empty research ledger if not existing."""
    p = _research_path(repo_root)
    if os.path.exists(p):
        return read_json(p)
    base = {
        "schema_version": "1.0",
        "initialized_at": now_iso(),
        "last_updated_at": now_iso(),
        "entries": [],
        "sources_registry": {},
        "contradictions": [],
    }
    os.makedirs(os.path.dirname(p), exist_ok=True)
    write_json(p, base)
    return base


def load_research(repo_root: str) -> Dict[str, Any]:
    """Load research ledger or initialize."""
    p = _research_path(repo_root)
    if not os.path.exists(p):
        return init_research(repo_root)
    return read_json(p)


def read_existing_research(repo_root: str) -> Dict[str, Any]:
    """Load research ledger if present without creating `.igotchu/research.json` on disk."""
    p = _research_path(repo_root)
    if not os.path.exists(p):
        return {"entries": [], "sources_registry": {}, "contradictions": []}
    try:
        return read_json(p)
    except (OSError, ValueError):
        return {"entries": [], "sources_registry": {}, "contradictions": []}


def _norm_research_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _is_valid_source_url(url: str) -> bool:
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or any(ch.isspace() for ch in u):
        return False
    try:
        parsed = urlparse(u)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or "." not in host or host.startswith(".") or host.endswith("."):
        return False
    return True


MAX_FUTURE_CLOCK_SKEW = timedelta(days=1)


def _parse_utc_timestamp(raw: Any) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("empty or non-string timestamp")
    ts = raw.strip()
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_research_sources(
    sources: List[Dict[str, str]],
    require_verified_at: bool = False,
    now: Optional[datetime] = None,
) -> None:
    ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    max_future = ref_now + MAX_FUTURE_CLOCK_SKEW
    for s in sources:
        if not isinstance(s, dict):
            raise ValueError(f"Invalid research source entry: expected dict, got {type(s).__name__}")
        url = s.get("url")
        if not url or not str(url).strip() or not _is_valid_source_url(str(url)):
            raise ValueError(f"Invalid research source URL: {url!r} (expected http/https URL with domain host)")
        ver = s.get("verified_at")
        if ver is not None and str(ver).strip():
            try:
                ver_dt = _parse_utc_timestamp(ver)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Invalid source verified_at timestamp {ver!r}: {exc}") from exc
            if ver_dt > max_future:
                raise ValueError(
                    f"Future source verified_at timestamp {ver!r} exceeds {MAX_FUTURE_CLOCK_SKEW.days}d clock-skew tolerance."
                )
        elif require_verified_at:
            raise ValueError("Research source is missing required 'verified_at' ISO timestamp.")


def _entry_freshness_error(entry: Dict[str, Any], now: Optional[datetime] = None) -> Optional[str]:
    ref_now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    max_future = ref_now + MAX_FUTURE_CLOCK_SKEW
    rtype = entry.get("research_type", "framework-docs")
    max_days = FRESHNESS_DAYS.get(rtype, 180)
    rec_time_str = entry.get("recorded_at")
    if not rec_time_str or not isinstance(rec_time_str, str) or not rec_time_str.strip():
        return "missing recorded_at timestamp"
    try:
        rec_date = _parse_utc_timestamp(rec_time_str)
    except (ValueError, TypeError) as exc:
        return f"invalid timestamp ({type(exc).__name__})"
    if rec_date > max_future:
        return "future recorded_at timestamp"
    age_days = (ref_now - rec_date).days
    if age_days > max_days:
        return f"stale research ({age_days}d > {max_days}d)"
    sources = entry.get("sources") or []
    if not sources:
        return "missing research sources"
    for s in sources:
        if not isinstance(s, dict):
            return "invalid source entry"
        ver_str = s.get("verified_at")
        if not ver_str or not isinstance(ver_str, str) or not ver_str.strip():
            return "missing source verified_at timestamp"
        try:
            ver_date = _parse_utc_timestamp(ver_str)
        except (ValueError, TypeError) as exc:
            return f"invalid source verified_at timestamp ({type(exc).__name__})"
        if ver_date > max_future:
            return "future source verified_at timestamp"
        v_age = (ref_now - ver_date).days
        if v_age > max_days:
            return f"stale source verification ({v_age}d > {max_days}d)"
    return None


_GENERIC_FILLER_RE = re.compile(
    r"^(?:checked|verified|reviewed|confirmed|audited)\s+(?:all\s+)?[\w\s,/-]{3,40}(?:are ok|looks? (?:good|ok|fine)|is fine|passed|done)\.?$"
    r"|^(?:ok|done|n/?a|tbd|none|good|pass(?:ed)?)\.?$",
    re.I,
)


def _entry_completeness_error(entry: Dict[str, Any], now_utc: Optional[datetime] = None) -> Optional[str]:
    """Unified quality, source, status, and freshness gate shared across SEO and non-SEO research pillars."""
    findings_txt = (entry.get("findings") or "").strip()
    if len(findings_txt) < 40 or _GENERIC_FILLER_RE.match(findings_txt):
        return "findings too brief or generic"
    if entry.get("finding_status") == "external-recommendation":
        return "external-recommendation cannot satisfy verified research completeness"
    sources = entry.get("sources") or []
    valid_srcs = [s for s in sources if isinstance(s, dict) and _is_valid_source_url(str(s.get("url") or ""))]
    if not valid_srcs:
        return "no valid http/https source URL"
    fresh_err = _entry_freshness_error(entry, now_utc)
    if fresh_err:
        return fresh_err
    return None


def record_research(
    repo_root: str,
    component: str,
    topic: str,
    questions: List[str],
    sources: List[Dict[str, str]],
    findings: str,
    applicability: str,
    candidate_checks: Optional[List[str]] = None,
    unresolved_questions: Optional[List[str]] = None,
    research_type: str = "framework-docs",
    author: str = "agent",
    contradictions: Optional[List[str]] = None,
    finding_status: str = "verified-applicable",
    out_of_catalog: bool = False,
    umbrella_check: Optional[str] = None,
    project_evidence: Optional[List[str]] = None,
    risk_summary: Optional[str] = None,
    strict: bool = False,
) -> Dict[str, Any]:
    """Record or deduplicate-merge a research entry into the persistent research ledger."""
    if finding_status not in ("verified-applicable", "external-recommendation"):
        raise ValueError(
            f"Invalid finding_status {finding_status!r}: expected 'verified-applicable' or 'external-recommendation'."
        )
    if not isinstance(sources, list):
        raise ValueError("Research sources must be a list.")
    if not sources and (strict or finding_status == "verified-applicable"):
        raise ValueError("Research entry requires at least one verified source.")
    _validate_research_sources(sources, require_verified_at=strict)
    if strict:
        findings_clean = (findings or "").strip()
        if len(findings_clean) < 40 or _GENERIC_FILLER_RE.match(findings_clean):
            raise ValueError("Research findings must be substantive (>= 40 chars, non-filler).")
    data = load_research(repo_root)
    entries = data.setdefault("entries", [])
    comp_key = _norm_research_key(component)
    topic_key = _norm_research_key(topic)
    existing = next(
        (
            e for e in entries
            if _norm_research_key(e.get("component", "")) == comp_key
            and _norm_research_key(e.get("topic", "")) == topic_key
            and e.get("finding_status", "verified-applicable") == finding_status
        ),
        None,
    )
    if existing is not None:
        entry_id = existing["id"]
        seen_urls = {s.get("url") for s in existing.get("sources", []) if s.get("url")}
        seen_titles = {s.get("title") for s in existing.get("sources", []) if s.get("title")}
        for s in sources:
            u = s.get("url")
            if (u and u not in seen_urls) or (not u and s.get("title") and s.get("title") not in seen_titles):
                existing.setdefault("sources", []).append(s)
                if u:
                    seen_urls.add(u)
                if s.get("title"):
                    seen_titles.add(s["title"])
        for fld, incoming in (
            ("questions", questions),
            ("candidate_checks", candidate_checks or []),
            ("unresolved_questions", unresolved_questions or []),
            ("contradictions", contradictions or []),
            ("project_evidence", project_evidence or []),
        ):
            cur = existing.setdefault(fld, [])
            for item in incoming:
                if item and item not in cur:
                    cur.append(item)
        if out_of_catalog:
            existing["out_of_catalog"] = True
        if umbrella_check and not existing.get("umbrella_check"):
            existing["umbrella_check"] = umbrella_check
        if risk_summary and risk_summary not in (existing.get("risk_summary") or ""):
            existing["risk_summary"] = ((existing.get("risk_summary") or "").rstrip() + " " + risk_summary).strip()
        if findings and findings not in existing.get("findings", ""):
            existing["findings"] = (existing.get("findings", "").rstrip() + "\n" + findings).strip()
        if applicability and applicability not in existing.get("applicability", ""):
            existing["applicability"] = (existing.get("applicability", "").rstrip() + "; " + applicability).strip()
        existing["recorded_at"] = now_iso()
        entry = existing
    else:
        entry_id = f"RES-{len(entries) + 1:04d}"
        entry = {
            "id": entry_id,
            "recorded_at": now_iso(),
            "author": author,
            "component": component,
            "topic": topic,
            "research_type": research_type,
            "finding_status": finding_status,
            "questions": questions,
            "sources": sources,
            "findings": findings,
            "applicability": applicability,
            "candidate_checks": candidate_checks or [],
            "unresolved_questions": unresolved_questions or [],
            "contradictions": contradictions or [],
            "out_of_catalog": bool(out_of_catalog),
            "umbrella_check": umbrella_check or "",
            "project_evidence": [p for p in (project_evidence or []) if p],
            "risk_summary": risk_summary or "",
        }
        entries.append(entry)
    data["last_updated_at"] = now_iso()

    # Index sources in registry
    data.setdefault("sources_registry", {})
    for s in sources:
        url = s.get("url")
        if url:
            data["sources_registry"][url] = {
                "title": s.get("title", ""),
                "authority": s.get("authority", "general"),
                "date": s.get("date", now_iso()[:10]),
                "referenced_by": list(set(data["sources_registry"].get(url, {}).get("referenced_by", []) + [entry_id])),
            }

    write_json(_research_path(repo_root), data)
    return entry


def evaluate_freshness(repo_root: str) -> List[Dict[str, Any]]:
    """Audit the freshness of recorded research against current time."""
    data = load_research(repo_root)
    now = datetime.now(timezone.utc)
    results = []
    for entry in data.get("entries", []):
        rtype = entry.get("research_type", "framework-docs")
        max_days = FRESHNESS_DAYS.get(rtype, 180)
        rec_time_str = entry.get("recorded_at")
        if not rec_time_str or not isinstance(rec_time_str, str) or not rec_time_str.strip():
            results.append({
                "entry_id": entry.get("id", "?"),
                "component": entry.get("component", "?"),
                "topic": entry.get("topic", "?"),
                "research_type": rtype,
                "age_days": None,
                "max_days": max_days,
                "stale": True,
                "error": "missing recorded_at timestamp",
                "sources_count": len(entry.get("sources", [])),
            })
            continue
        try:
            ts = rec_time_str.replace("Z", "+00:00")
            rec_date = datetime.fromisoformat(ts)
            age_days = (now - rec_date).days
            stale = age_days > max_days
            results.append({
                "entry_id": entry["id"],
                "component": entry["component"],
                "topic": entry["topic"],
                "research_type": rtype,
                "age_days": age_days,
                "max_days": max_days,
                "stale": stale,
                "sources_count": len(entry.get("sources", [])),
            })
        except (ValueError, TypeError, KeyError) as exc:
            results.append({
                "entry_id": entry.get("id", "?"),
                "component": entry.get("component", "?"),
                "topic": entry.get("topic", "?"),
                "research_type": rtype,
                "age_days": None,
                "max_days": max_days,
                "stale": True,
                "error": f"invalid timestamp ({type(exc).__name__})",
                "sources_count": len(entry.get("sources", [])),
            })
    return results


def summarize_research(repo_root: str) -> str:
    """Render human-readable markdown summary of project research, preserving out-of-catalog discoveries."""
    data = load_research(repo_root)
    entries = data.get("entries", [])
    if not entries:
        return "No project-specific research entries recorded yet in `.igotchu/research.json`."
    lines = [
        f"### Project Research Ledger ({len(entries)} Entries, {len(data.get('sources_registry', {}))} Sources)",
        "",
        "| ID | Component | Topic | Type | Classification | Sources | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    freshness = {f["entry_id"]: f for f in evaluate_freshness(repo_root)}
    for e in entries:
        eid = e["id"]
        f = freshness.get(eid, {})
        status = "STALE" if f.get("stale") else "FRESH"
        if e.get("finding_status") == "external-recommendation":
            classification = "External Best-Practice Recommendation (verify before reporting)"
        elif e.get("unresolved_questions"):
            classification = "Unverified Research Lead (open questions remain)"
        else:
            classification = "Verified Codebase Applicability"
        src_count = len(e.get("sources", []))
        lines.append(f"| `{eid}` | {e.get('component')} | {e.get('topic')} | {e.get('research_type')} | {classification} | {src_count} | {status} |")

    custom_entries = [
        e for e in entries
        if e.get("out_of_catalog") or e.get("umbrella_check") or e.get("project_evidence") or e.get("risk_summary") or e.get("unresolved_questions")
    ]
    if custom_entries:
        lines.extend(["", "#### Project-Specific & Out-of-Catalog Discoveries", ""])
        for e in custom_entries:
            eid = e["id"]
            umb = e.get("umbrella_check") or (", ".join(e.get("candidate_checks") or []) or "Standalone project risk (no exact catalog ID)")
            if e.get("finding_status") == "external-recommendation":
                st = "External Recommendation (Unverified Locally)"
            elif e.get("unresolved_questions"):
                st = "Unverified Research Lead"
            else:
                st = "Verified Applicability"
            lines.append(f"- **`{eid}` ({e.get('component')}): {e.get('topic')}** [{st}] (Mapped check: `{umb}`)")
            summary_txt = e.get("risk_summary") or e.get("findings") or ""
            if summary_txt:
                lines.append(f"  - Findings: {summary_txt}")
            if e.get("applicability"):
                lines.append(f"  - Applicability: {e['applicability']}")
            if e.get("project_evidence"):
                lines.append(f"  - Code evidence: {'; '.join(e['project_evidence'][:5])}")
            if e.get("unresolved_questions"):
                lines.append(f"  - Unverified lead / open questions: {'; '.join(e['unresolved_questions'][:3])}")
            src_urls = [s.get("url") for s in (e.get("sources") or []) if s.get("url")]
            if src_urls:
                lines.append(f"  - Sources: {', '.join(src_urls[:4])}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Source Registry Queries
# ---------------------------------------------------------------------------

def list_sources(category: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
    """Query curated authoritative sources."""
    results = []
    for s in SOURCE_REGISTRY.values():
        if category and s.get("category") != category:
            continue
        if search:
            q = search.lower()
            text = f"{s['id']} {s['name']} {s['guidance']} {' '.join(s.get('domains', []))}".lower()
            if q not in text:
                continue
        results.append(s)
    return sorted(results, key=lambda x: x["id"])


def get_source(source_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve an authoritative source by ID."""
    return SOURCE_REGISTRY.get(source_id)


# ---------------------------------------------------------------------------
# Architecture & Component Reconstruction
# ---------------------------------------------------------------------------

def _extract_technologies(repo_root: str, discovery: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from .discover import TECH, discover
    from .discover import discover
    disc = discovery or discover(repo_root)
    label_to_name = {label.lower(): pkg for pkg, (_, label, _) in TECH.items()}
    tech: Dict[str, Dict[str, Any]] = {}
    for unit in disc.get("units", []):
        for cat, items in unit.get("technologies", {}).items():
            for it in items:
                if isinstance(it, dict):
                    tech[it["name"]] = it
                elif isinstance(it, str):
                    strength = "weak" if it.endswith(" (declared only)") else "strong"
                    label = it.replace(" (declared only)", "").strip()
                    key = label_to_name.get(label.lower(), label.lower())
                    tech[key] = {"name": key, "label": label, "category": cat, "strength": strength}
    for sig_name, sig_info in disc.get("signals", {}).items():
        strength = sig_info.get("strength", "strong") if isinstance(sig_info, dict) else str(sig_info)
        if sig_name not in tech:
            tech[sig_name] = {"name": sig_name, "label": sig_name, "category": "signal", "strength": strength}
    return tech


_COMP_PERSIST_RE = re.compile(
    r"(?:^|/)(?:prisma/schema\.prisma|schema\.prisma|drizzle[^/]*|migrations?|alembic|db/(?:schema|models?)|schemas?|models?|entities?)(?:/|[._-][^/]*$|\.[^/]+$)",
    re.I,
)
_COMP_AUTH_RE = re.compile(
    r"(?:^|/)(?:auth|guards?|sessions?|jwt|passport|oauth|sso|rbac|permissions?)(?:/|[._-][^/]*$|\.[^/]+$)",
    re.I,
)
_COMP_EXT_RE = re.compile(
    r"(?:^|/|[._-])(webhooks?|stripe|paypal|razorpay|paddle|shopify|twilio|slack|resend|sendgrid|mailer|postmark)(?:/|[._-]|$)",
    re.I,
)
_COMP_BG_RE = re.compile(
    r"(?:^|/|[._-])(workers?|jobs?|queues?|crons?|celery|bullmq?|inngest|trigger)(?:/|[._-]|$)|(?:^|/)tasks\.py$",
    re.I,
)
_COMP_AI_RE = re.compile(
    r"(?:^|/|[._-])(agents?|rag|langchain|langgraph|llamaindex|prompts?|vectordb|embeddings?|openai|anthropic|llm|mcp)(?:/|[._-]|$)",
    re.I,
)
_COMP_INFRA_RE = re.compile(
    r"(?:^|/)(?:dockerfile[^/]*|containerfile[^/]*|\.github/workflows/[^/]+|k8s|helm|charts|terraform)(?:/|[._-]|$)|(?:^|/)docker-compose[^/]*\.ya?ml$|(?:^|/)compose[^/]*\.ya?ml$",
    re.I,
)


def _extract_routes(repo_root: str, repo: Optional[Repo] = None) -> List[Dict[str, Any]]:
    repo_obj = repo or Repo(repo_root)
    routes = []
    seen = set()
    route_regex = re.compile(r"""(?:app|router|e|g|r|v\d)\.(get|post|put|delete|patch|HandleFunc|Handle)\s*\(\s*['"]([^'"]+)['"]""", re.IGNORECASE)
    fastapi_regex = re.compile(r"""@(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]""", re.IGNORECASE)
    go_http_rx = re.compile(r"""(?:http|mux)\.(?:HandleFunc|Handle)\s*\(\s*"([^"]+)\"""")
    go_rpc_rx = re.compile(r"""^func\s+\(\s*\w+\s+\*?\w+\s*\)\s+([A-Z]\w+)\s*\(\s*ctx\s+context\.Context\s*,\s*\w+\s+\*?(?:connect\.Request\[|\w*pb\.\w+)""")
    for rel in repo_obj.app_files():
        if is_test_path(rel) or is_fixture_path(rel) or is_unimported_example(repo_obj, rel):
            continue
        m_next = re.search(r"(?:^|/)(?:src/)?(app|pages/api)(?:/(.*?))?/(route|page)\.(?:t|j)sx?$", rel)
        m_pages_api = re.search(r"(?:^|/)(?:src/)?pages/api/(.+)\.(?:t|j)sx?$", rel)
        if m_next:
            sub = re.sub(r"\([^)]+\)/?", "", (m_next.group(2) or "")).strip("/")
            kind_label = "NEXT-API" if m_next.group(3) == "route" or m_next.group(1) == "pages/api" else "NEXT-PAGE"
            key = (rel, 1)
            if key not in seen:
                seen.add(key)
                routes.append({"name": f"{kind_label} /{sub}", "method": kind_label, "path": "/" + sub, "file": rel, "line": 1})
        elif m_pages_api:
            key = (rel, 1)
            if key not in seen:
                seen.add(key)
                routes.append({"name": f"NEXT-API /api/{m_pages_api.group(1)}", "method": "ANY", "path": "/api/" + m_pages_api.group(1), "file": rel, "line": 1})
        if rel.endswith((".js", ".ts", ".mjs", ".py", ".go")):
            content = repo_obj.read(rel) or ""
            is_go = rel.endswith(".go")
            if not is_go and not any(tok in content for tok in ("app.", "router.", "@app.", "@router.", "APP.", "ROUTER.")):
                continue
            for line_no, line in enumerate(content.splitlines(), start=1):
                if is_go:
                    m_rpc = go_rpc_rx.match(line)
                    if m_rpc:
                        key = (rel, line_no)
                        if key not in seen:
                            seen.add(key)
                            routes.append({
                                "name": f"RPC {m_rpc.group(1)}",
                                "method": "RPC",
                                "path": f"rpc/{m_rpc.group(1)}",
                                "file": rel,
                                "line": line_no,
                            })
                        continue
                    m_gh = go_http_rx.search(line)
                    if m_gh:
                        key = (rel, line_no)
                        if key not in seen:
                            seen.add(key)
                            routes.append({"name": f"HTTP {m_gh.group(1)}", "method": "ANY", "path": m_gh.group(1), "file": rel, "line": line_no})
                        continue
                for rx in (route_regex, fastapi_regex):
                    for m in rx.finditer(line):
                        key = (rel, line_no)
                        if key not in seen:
                            seen.add(key)
                            routes.append({
                                "name": f"{m.group(1).upper()} {m.group(2)}",
                                "method": m.group(1).upper(),
                                "path": m.group(2),
                                "file": rel,
                                "line": line_no,
                            })
    return routes


_COMP_SEO_PAGE_RE = re.compile(
    r"(?:^|/)(?:src/)?app/(?:.+/)?page\.(?:t|j)sx?$|"
    r"(?:^|/)(?:src/)?pages/(?!api/|_app\.|_document\.|_error\.).+\.(?:t|j)sx?$|"
    r"(?:^|/)(?:src/)?pages/(?!api/).+\.astro$|"
    r"(?:^|/)(?:src/)?routes/(?!api/).*\+page\.svelte$|"
    r"(?:^|/)(?:src/)?pages/(?!api/).+\.vue$",
)
_COMP_SEO_SHELL_RE = re.compile(
    r"(?:^|/)(?:src/)?(?:app|pages)/(?:.+/)?(?:layout|_app|_document)\.(?:t|j)sx?$|"
    r"(?:^|/)(?:src/)?routes/.*\+layout\.svelte$|"
    r"(?:^|/)(?:src/)?layouts/.*\.(?:astro|vue)$",
)
_COMP_SEO_PRIV_SEG_RE = re.compile(
    r"(?:^|/)(?:admin|dashboard|app|account|settings|billing|auth|login|signin|sign-in|signup|sign-up|portal|internal)(?:/|$)",
    re.I,
)


def _route_subpath(rel: str) -> str:
    return re.sub(r"^(?:.*?/)?(?:src/)?(?:app|pages|routes)/", "", rel)


def _seo_applicable_from_sigs(strong_sigs: set) -> bool:
    if "noindex_app" in strong_sigs and "content_site" not in strong_sigs:
        return False
    return "content_site" in strong_sigs


def _applicable_seo_pillars(comp_data: Dict[str, Any]) -> List[str]:
    strong_sigs = set(comp_data.get("strong_signals", []))
    if not _seo_applicable_from_sigs(strong_sigs):
        return []
    pillars = ["crawl_indexability", "rendering_metadata", "canonical_urls"]
    if strong_sigs & {"structured_data", "ecommerce", "local_business", "video_content"}:
        pillars.append("structured_data")
    if "i18n_site" in strong_sigs:
        pillars.append("i18n_hreflang")
    if "ecommerce" in strong_sigs:
        pillars.append("ecommerce_catalog")
    return pillars


def reconstruct_components(repo_root: str, discovery: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Reconstruct high-level application components and trust boundaries from code."""
    from .discover import discover, is_path_in_public_seo_scope, public_seo_profiles
    repo_obj = Repo(repo_root)
    from .discover import discover
    disc = discovery or discover(repo_root)
    tech = _extract_technologies(repo_root, disc)
    strong_signals = [
        k for k, v in disc.get("signals", {}).items()
        if (v.get("strength") if isinstance(v, dict) else v) == "strong"
    ]
    seo_profiles = public_seo_profiles(disc)

    components: Dict[str, List[Dict[str, Any]]] = {
        "entrypoints": _extract_routes(repo_root, repo=repo_obj),
        "persistence": [],
        "auth_boundaries": [],
        "external_integrations": [],
        "async_background": [],
        "ai_agent_infrastructure": [],
        "frontend_ui": [],
        "seo_surface": [],
        "infrastructure_cicd": [],
    }

    for rel in repo_obj.app_files():
        low = rel.lower()
        if is_test_path(rel) or is_fixture_path(rel) or is_unimported_example(repo_obj, rel):
            continue
        suffix = os.path.splitext(low)[1]

        # Persistence
        if suffix in (".ts", ".js", ".mjs", ".py", ".prisma", ".sql", ".go", ".rb") and _COMP_PERSIST_RE.search(low):
            components["persistence"].append({"file": rel, "type": "schema-or-migration"})

        # Auth boundaries
        if suffix in (".ts", ".js", ".mjs", ".tsx", ".jsx", ".py", ".go", ".rb") and _COMP_AUTH_RE.search(low):
            components["auth_boundaries"].append({"file": rel, "type": "auth-control"})

        # External integrations, Webhooks, and API endpoint constants
        if suffix not in (".svg", ".png", ".jpg", ".css", ".md", ".mdx") and not re.search(r"(?:^|/)(?:ui|components|icons?|docs?)/", low):
            if _COMP_EXT_RE.search(low):
                components["external_integrations"].append({"file": rel, "type": "external-integration"})
            elif re.search(r"(?:^|/)(?:constants|config|endpoints?|api[-_]?client)\.(?:t|j)s$", low):
                ctext = repo_obj.read(rel) or ""
                if re.search(r"/api/20\d\d-\d\d/|GRAPHQL_API_ENDPOINT|SHOPIFY_|STRIPE_|https?://[a-z0-9.-]+", ctext):
                    components["external_integrations"].append({"file": rel, "type": "api-endpoint-constants"})

        # Background & Queues
        if suffix in (".py", ".ts", ".js", ".mjs", ".go", ".rb") and not re.search(r"(?:^|/)(?:ui|components|views|evals?)/", low) and _COMP_BG_RE.search(low):
            components["async_background"].append({"file": rel, "type": "background-worker"})

        # AI & Agents (token-bounded code files only; never matches storage/icmp/AGENTS.md/vector icons)
        if suffix in (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".go", ".rb", ".java", ".rs") and not re.search(r"(?:^|/)(?:icons?|images?|assets?)/", low) and _COMP_AI_RE.search(low):
            components["ai_agent_infrastructure"].append({"file": rel, "type": "ai-component"})

        # Frontend UI views
        if suffix in (".tsx", ".jsx", ".vue", ".svelte", ".astro"):
            components["frontend_ui"].append({"file": rel, "type": "ui-component"})

        # SEO surface artifacts, metadata shells, public templates, feeds, structured data, and routing configs
        in_public_seo = is_path_in_public_seo_scope(rel, disc) and not is_generated_or_doc_html(rel)
        if in_public_seo:
            if re.search(r"(?:^|/)(?:public/|static/)?(?:robots\.txt|sitemap[^/]*\.xml)$|(?:^|/)(?:src/)?app/(?:robots|sitemap)\.(?:t|j)s$|robots\.txt\.(?:t|j)s$|sitemap\.xml\.(?:t|j)s$|next-sitemap", low):
                components["seo_surface"].append({"file": rel, "type": "seo-artifact"})
            elif re.search(r"(?:^|/)(?:public/)?(?:feed|rss)\.xml$|(?:^|/)(?:src/)?app/(?:feed|rss)(?:\.xml)?\.(?:t|j)s$", low):
                components["seo_surface"].append({"file": rel, "type": "seo-feed"})
            elif _COMP_SEO_SHELL_RE.search(rel):
                components["seo_surface"].append({"file": rel, "type": "seo-metadata-shell"})
            elif (_COMP_SEO_PAGE_RE.search(rel) and not is_error_template(rel)) or (low.endswith((".html", ".htm")) and not is_error_template(rel)):
                sub = _route_subpath(rel)
                if not _COMP_SEO_PRIV_SEG_RE.search(sub):
                    components["seo_surface"].append({"file": rel, "type": "seo-public-page"})
                    if "application/ld+json" in (repo_obj.read(rel) or ""):
                        components["seo_surface"].append({"file": rel, "type": "seo-structured-data"})
            elif "content_site" in strong_signals and re.search(r"(?:^|/)(?:contentlayer\.config|velite\.config|src/content\.config)\.\w+$", low):
                components["seo_surface"].append({"file": rel, "type": "seo-content-config"})
            elif "content_site" in strong_signals and re.search(r"(?:^|/)(?:next|nuxt|astro|svelte|remix)\.config\.\w+$|(?:^|/)(?:vercel\.json|netlify\.toml|middleware\.(?:t|j)s|_headers|_redirects)$", low):
                cfg_txt = repo_obj.read(rel) or ""
                if re.search(r"redirect|rewrite|trailingslash|i18n|x-robots-tag|images\s*:", cfg_txt, re.I):
                    components["seo_surface"].append({"file": rel, "type": "seo-routing-config"})

        # CI/CD & Infra
        if suffix not in (".svg", ".png", ".jpg", ".webp") and _COMP_INFRA_RE.search(low):
            components["infrastructure_cicd"].append({"file": rel, "type": "infra-or-cicd"})

    return {
        "repo_root": repo_root,
        "scanned_at": now_iso(),
        "tech_stack": tech,
        "strong_signals": strong_signals,
        "seo_profiles": seo_profiles,
        "components": components,
        "summary": {k: len(v) for k, v in components.items()},
    }


def horizon_scan(repo_root: str, discovery: Optional[Dict[str, Any]] = None, tech_list: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Scan for emerging threats, novel vulnerability classes, and SEO/Agentic hazards."""
    from .discover import discover
    from .discover import discover
    disc = discovery or discover(repo_root)
    tech_map = _extract_technologies(repo_root, disc)
    strong_sigs = {
        k for k, v in disc.get("signals", {}).items()
        if (v.get("strength") if isinstance(v, dict) else v) == "strong"
    }
    if tech_list is not None:
        detected_tech = set(tech_list)
    else:
        # Exclude weak-only signals (e.g., weak declared-only heuristics) when filtering signal threats
        detected_tech = {
            k for k, v in tech_map.items()
            if not (v.get("category") == "signal" and v.get("strength") != "strong")
        }
    is_private_noindex = "noindex_app" in strong_sigs and "content_site" not in strong_sigs
    repo_obj = Repo(repo_root)
    has_app_router = False
    has_use_server = False
    for rel in repo_obj.app_files():
        if re.search(r"(?:^|/)(?:src/)?app/(?:.+/)?(?:page|layout|route)\.(?:t|j)sx?$", rel):
            has_app_router = True
        if not has_use_server and rel.endswith((".ts", ".tsx", ".js", ".jsx")):
            hd = (repo_obj.read(rel) or "")[:2048]
            if '"use server"' in hd or "'use server'" in hd:
                has_use_server = True
        if has_app_router and has_use_server:
            break

    applicable_threats = []
    for threat in EMERGING_THREATS_CATALOG:
        # Do not spam private authenticated dashboards with public SEO indexability threats
        if is_private_noindex and threat.get("id", "").startswith("THREAT_SEO_") and "security" not in threat.get("domains", []):
            continue
        if threat.get("id") == "THREAT_FE_001" and not (has_use_server or has_app_router):
            continue
        if threat.get("id") == "THREAT_FE_002" and not has_app_router:
            continue
        target_techs = set(threat.get("technologies", []))
        match = target_techs.intersection(detected_tech)
        if match or not target_techs:
            item = dict(threat)
            item["matched_technologies"] = sorted(match)
            applicable_threats.append(item)

    return applicable_threats


# ---------------------------------------------------------------------------
# Contradiction Register
# ---------------------------------------------------------------------------

def record_contradiction(
    repo_root: str,
    topic: str,
    component: str,
    sources: List[Dict[str, str]],
    divergence_summary: str,
    resolution_state: str = "unresolved_preserved_uncertainty",
    resolution_rationale: str = "",
) -> Dict[str, Any]:
    """Record a contradiction between authoritative sources or versions."""
    data = load_research(repo_root)
    contradictions = data.setdefault("contradictions", [])
    cid = f"CON-{len(contradictions) + 1:03d}"
    item = {
        "id": cid,
        "recorded_at": now_iso(),
        "topic": topic,
        "component": component,
        "sources": sources,
        "divergence_summary": divergence_summary,
        "resolution_state": resolution_state,  # 'resolved' | 'unresolved_preserved_uncertainty'
        "resolution_rationale": resolution_rationale,
    }
    contradictions.append(item)
    write_json(_research_path(repo_root), data)
    return item


def list_contradictions(repo_root: str) -> List[Dict[str, Any]]:
    """List all recorded contradictions."""
    data = load_research(repo_root)
    return data.get("contradictions", [])


# ---------------------------------------------------------------------------
# Multi-Agent Research Planner
# ---------------------------------------------------------------------------

_HIGH_RISK_SEC_PKGS = (
    "next", "next-auth", "@auth/core", "@boxyhq/saml-jackson", "@boxyhq/saml20",
    "@xmldom/xmldom", "fast-xml-parser", "@sentry/nextjs", "@sentry/node",
    "nodemailer", "sharp", "ai", "@ai-sdk/provider-utils", "dompurify",
    "katex", "papaparse", "form-data", "axios", "vite", "jsonwebtoken", "jose",
    "zod", "stripe", "svix", "micromatch", "i18next-fs-backend", "protobufjs",
    "fastapi", "starlette", "pyjwt", "python-multipart", "jinja2", "sqlmodel",
    "drizzle-orm", "prisma", "cryptography", "pydantic", "pyyaml", "lxml",
    "defusedxml", "pillow", "authlib", "python-jose", "django", "flask", "httpx",
    "github.com/golang-jwt/jwt/v5", "github.com/golang-jwt/jwt/v4",
    "github.com/disintegration/imaging", "github.com/yuin/goldmark",
    "google.golang.org/grpc", "github.com/grpc-ecosystem/grpc-gateway/v2",
    "connectrpc.com/connect", "golang.org/x/net", "golang.org/x/crypto",
    "golang.org/x/oauth2", "github.com/modelcontextprotocol/go-sdk",
    "gopkg.in/yaml.v3", "github.com/labstack/echo/v4",
)


def _extract_locked_security_packages(repo_root: str, repo_obj: Optional[Repo] = None) -> List[Tuple[str, str]]:
    """Extract exact pinned versions of high-risk security & parser dependencies across JS, Python, and Go lockfiles."""
    repo_obj = repo_obj or Repo(repo_root)
    found: Dict[str, str] = {}
    targets = set(_HIGH_RISK_SEC_PKGS)
    for pf in ("package.json", "frontend/package.json", "apps/web/package.json", "web/package.json"):
        raw = repo_obj.read(pf)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for sec in ("dependencies", "devDependencies"):
            d = data.get(sec)
            if isinstance(d, dict):
                for k, v in d.items():
                    kl = str(k).lower()
                    if kl in targets and isinstance(v, str) and any(ch.isdigit() for ch in v):
                        found.setdefault(kl, v.lstrip("^~="))

    # Extract exact resolved versions from package-lock.json (including transitive XML/parser/security deps)
    for plf in ("package-lock.json", "frontend/package-lock.json", "web/package-lock.json"):
        pl_txt = repo_obj.read(plf)
        if not pl_txt:
            continue
        try:
            pl_data = json.loads(pl_txt)
        except ValueError:
            continue
        pkgs = pl_data.get("packages")
        if isinstance(pkgs, dict):
            for pkey, pmeta in pkgs.items():
                if not pkey or not isinstance(pmeta, dict):
                    continue
                pname = pkey.split("node_modules/")[-1].lower()
                if pname in targets and pmeta.get("version"):
                    found[pname] = str(pmeta["version"])
        deps_v1 = pl_data.get("dependencies")
        if isinstance(deps_v1, dict):
            for pname, pmeta in deps_v1.items():
                if pname.lower() in targets and isinstance(pmeta, dict) and pmeta.get("version"):
                    found.setdefault(pname.lower(), str(pmeta["version"]))

    # Extract exact resolved versions from go.mod
    for gmf in ("go.mod", "backend/go.mod"):
        gm_txt = repo_obj.read(gmf)
        if not gm_txt:
            continue
        for m in re.finditer(r"^\s*(?:require\s+)?([\w./\-]+\.[\w./\-]+)\s+(v[\w.\-+]+)", gm_txt, re.M):
            mod_name = m.group(1).lower()
            mod_ver = m.group(2)
            if mod_name in targets or any(pk in mod_name for pk in ("jwt", "imaging", "goldmark", "yaml", "grpc", "oauth2", "xml", "archive", "connectrpc", "modelcontextprotocol")):
                found[mod_name] = mod_ver

    # Extract pinned versions from requirements*.txt
    for reqf in ("requirements.txt", "backend/requirements.txt", "requirements-prod.txt"):
        rtxt = repo_obj.read(reqf)
        if not rtxt:
            continue
        for line in rtxt.splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*(?:==|>=|~=)\s*([0-9][0-9A-Za-z.\-]+)", line)
            if m and m.group(1).lower() in targets:
                found.setdefault(m.group(1).lower(), m.group(2))

    # Extract exact resolved versions from uv.lock (TOML-style [[package]] blocks)
    uv_txt = repo_obj.read("uv.lock") or repo_obj.read("backend/uv.lock")
    if uv_txt:
        for m in re.finditer(r'name\s*=\s*"([^"]+)"\s*\n\s*version\s*=\s*"([^"]+)"', uv_txt):
            nl = m.group(1).lower()
            if nl in targets:
                found[nl] = m.group(2)

    # Extract exact resolved versions from bun.lock / pnpm-lock.yaml
    bun_txt = repo_obj.read("bun.lock") or repo_obj.read("frontend/bun.lock")
    if bun_txt:
        for pkg in targets:
            bm = re.search(rf'"{re.escape(pkg)}"\s*:\s*\[\s*"{re.escape(pkg)}@([^"]+)"', bun_txt)
            if bm:
                found[pkg] = bm.group(1)

    for pnf in ("pnpm-lock.yaml", "web/pnpm-lock.yaml", "frontend/pnpm-lock.yaml"):
        pnpm_txt = repo_obj.read(pnf)
        if pnpm_txt:
            for pkg in targets:
                pm = re.search(rf"(?m)^\s*['\"]?/?{re.escape(pkg)}@(\d[^:\s'\"(]+)", pnpm_txt)
                if pm:
                    found[pkg] = pm.group(1)

    return sorted(found.items())


def _build_targeted_search_queries(
    repo_root: str,
    comp_data: Dict[str, Any],
    kb_data: Dict[str, Any],
    focus: str = "all",
) -> Tuple[List[Dict[str, str]], List[str]]:
    """Generate concrete vendor/version-specific search queries and repo-grounded cross-layer probes across all active domains."""
    queries: List[Dict[str, str]] = []
    seen_q: set = set()
    repo_obj = Repo(repo_root)
    strong_sigs = set(comp_data.get("strong_signals") or [])
    focus_low = (focus or "all").lower().strip()
    seo_active = (focus_low == "seo") or (focus_low in ("all", "release", "content-seo") and _seo_applicable_from_sigs(strong_sigs))

    def _add_q(query: str, purpose: str, tier1_hint: str) -> None:
        qn = " ".join(query.split())
        if qn and qn.lower() not in seen_q:
            seen_q.add(qn.lower())
            queries.append({"query": qn, "purpose": purpose, "tier1_hint": tier1_hint})

    pkg_deps: Dict[str, str] = {}
    pkg_path = os.path.join(repo_root, "package.json")
    if os.path.isfile(pkg_path):
        pkg = read_json(pkg_path) or {}
        for sec in ("dependencies", "devDependencies"):
            d = pkg.get(sec)
            if isinstance(d, dict):
                for k, v in d.items():
                    pkg_deps[str(k).lower()] = str(v)

    tech_keys = set((comp_data.get("tech_stack") or {}).keys())

    # Scan constants, API clients, framework configs, schemas, CI/IaC, payment/AI/mobile files, and content corpora
    api_ver_hits: List[Tuple[str, int, str]] = []
    cfg_hits: List[str] = []
    mw_files: List[str] = []
    i18n_files: List[str] = []
    product_files: List[str] = []
    og_files: List[str] = []
    mdx_dirs: Dict[str, int] = {}
    use_server_files: List[str] = []
    sql_rls_files: List[str] = []
    tf_instance_files: List[str] = []
    gha_pr_target_files: List[str] = []
    mcp_tool_files: List[str] = []
    stripe_webhook_files: List[str] = []
    py_serial_files: List[str] = []
    has_contentlayer = any("contentlayer" in k for k in pkg_deps)
    has_next_image_svg_cfg = False

    for rel in repo_obj.app_files():
        if is_test_path(rel) or is_fixture_path(rel):
            continue
        low = rel.lower().replace("\\", "/")
        if low.endswith((".md", ".mdx")) and not low.endswith("readme.md"):
            top = "/".join(low.split("/")[:2]) if "/" in low else "."
            mdx_dirs[top] = mdx_dirs.get(top, 0) + 1
        if "contentlayer.config" in low:
            has_contentlayer = True
            cfg_hits.append(rel)
        if re.search(r"(?:^|/)(?:next|astro|nuxt|vite|svelte)\.config\.\w+$", low):
            cfg_hits.append(rel)
            txt = repo_obj.read(rel) or ""
            if "dangerouslyAllowSVG" in txt:
                has_next_image_svg_cfg = True
        if re.search(r"(?:^|/)(?:proxy|middleware)\.(?:t|j)s$", low):
            mw_files.append(rel)
        if "[locale]" in low or "[lang]" in low or "i18n" in low:
            i18n_files.append(rel)
        if "opengraph-image" in low or "twitter-image" in low:
            og_files.append(rel)
        if re.search(r"(?:^|/)(?:product|products)/", low):
            product_files.append(rel)
        if low.endswith((".ts", ".tsx", ".js", ".jsx")):
            txt = (repo_obj.read(rel) or "")[:8192]
            if '"use server"' in txt or "'use server'" in txt:
                use_server_files.append(rel)
            if "constructEvent" in txt or "checkout.session" in txt:
                stripe_webhook_files.append(rel)
            if "McpServer" in txt or "server.tool(" in txt or "@modelcontextprotocol" in txt:
                mcp_tool_files.append(rel)
        if low.endswith(".py"):
            txt = (repo_obj.read(rel) or "")[:8192]
            if "FastMCP" in txt or "@mcp.tool" in txt or "mcp.server" in txt:
                mcp_tool_files.append(rel)
            if "BaseModel" in txt or "@dataclass" in txt or "torch.load" in txt or "pickle.load" in txt:
                py_serial_files.append(rel)
            if "stripe.Webhook" in txt or "construct_event" in txt:
                stripe_webhook_files.append(rel)
        if low.endswith(".sql") or "/migrations/" in low or "/supabase/" in low:
            txt = (repo_obj.read(rel) or "")[:8192]
            if "CREATE POLICY" in txt.upper() or "SECURITY DEFINER" in txt.upper():
                sql_rls_files.append(rel)
        if low.endswith(".tf"):
            txt = (repo_obj.read(rel) or "")[:8192]
            if "aws_instance" in txt or "aws_launch_template" in txt or "metadata_options" in txt:
                tf_instance_files.append(rel)
        if low.startswith(".github/workflows/") and low.endswith((".yml", ".yaml")):
            txt = (repo_obj.read(rel) or "")[:8192]
            if "pull_request_target" in txt or "workflow_run" in txt or "issue_comment" in txt:
                gha_pr_target_files.append(rel)
        if re.search(r"(?:constants|config|shopify|stripe|client|api)\.(?:t|j)s$", low):
            txt = repo_obj.read(rel) or ""
            for m in re.finditer(r"/api/(20\d\d-\d\d)/", txt):
                ln = txt.count("\n", 0, m.start()) + 1
                api_ver_hits.append((rel, ln, m.group(1)))

    # 1. Domain & Tech-Stack Targeted External Queries
    if "next" in pkg_deps or "next" in tech_keys:
        ver_m = re.search(r"(\d+)", pkg_deps.get("next", ""))
        maj = ver_m.group(1) if ver_m else ""
        if seo_active and maj:
            _add_q(f'site:nextjs.org/docs "Next.js {maj}" metadataBase sitemap robots proxy', f"Verify Next.js {maj} metadata/proxy behavior", "nextjs.org/docs")
        if focus_low != "seo" or use_server_files:
            _add_q('site:nextjs.org/docs/app/guides/authentication server actions authorization Zod', "Verify Next.js Server Actions auth & RSC serialization safety", "nextjs.org/docs")
    if has_next_image_svg_cfg and seo_active:
        _add_q('site:nextjs.org/docs/app/api-reference/next-config-js/images "dangerouslyAllowSVG" contentSecurityPolicy', "Verify SVG CSP requirements on next/image", "nextjs.org/docs")
    if seo_active and ("next-intl" in pkg_deps or "i18n_site" in strong_sigs):
        _add_q('site:next-intl.dev "sitemap" OR "alternates" OR "localePrefix" SEO hreflang', "Verify next-intl routing and hreflang caveats", "next-intl.dev")
    if ("@arcjet/next" in pkg_deps or "arcjet" in pkg_deps) and seo_active:
        _add_q('site:docs.arcjet.com "detectBot" "CATEGORY:SEARCH_ENGINE" AI crawlers', "Verify which AI search bots Arcjet allows vs blocks", "docs.arcjet.com")
    if seo_active and ("astro" in pkg_deps or "astro" in tech_keys):
        _add_q('site:docs.astro.build "@astrojs/sitemap" filter serialize lastmod trailingSlash', "Verify Astro sitemap exclusions, lastmod, and trailingSlash", "docs.astro.build")
        _add_q('site:docs.astro.build fonts formats woff2 image optimization', "Verify Astro font formats and image optimization", "docs.astro.build")
    if seo_active and ("@shopify/hydrogen" in pkg_deps or any("shopify" in hit[0].lower() for hit in api_ver_hits) or "ecommerce" in strong_sigs):
        _add_q('site:developers.google.com/search/docs/appearance/structured-data/product "AggregateOffer" offerCount lowPrice', "Verify current Google Merchant/Product JSON-LD specs", "developers.google.com/search/docs")
    for fpath, ln, ver in api_ver_hits[:2]:
        if "shopify" in fpath.lower():
            _add_q(f'site:shopify.dev/docs/api/usage/versioning "{ver}" storefront api supported schedule', f"Verify whether Shopify Storefront API {ver} in {fpath}:{ln} is deprecated/retired", "shopify.dev/docs")
        elif "stripe" not in fpath.lower():
            _add_q(f'"{ver}" api version deprecation lifecycle', f"Verify API version {ver} referenced in {fpath}:{ln}", "official-docs")
    if seo_active and (has_contentlayer or mdx_dirs):
        _add_q('site:nextjs.org/docs/app/building-your-application/configuring/mdx', "Verify Next.js MDX/Contentlayer corpus rendering and metadata patterns", "nextjs.org/docs")

    if focus_low != "seo":
        locked_sec = _extract_locked_security_packages(repo_root, repo_obj)
        if locked_sec:
            # Batch up to 9 high-risk / parser packages across 3 targeted CVE queries
            for start in range(0, min(len(locked_sec), 9), 3):
                chunk = locked_sec[start:start + 3]
                batch = [f'"{pkg}" "{ver}"' for pkg, ver in chunk]
                _add_q(
                    " OR ".join(batch) + " CVE security advisory",
                    f"Verify exact locked dependency CVEs for {', '.join(p + '@' + v for p, v in chunk)}",
                    "nvd.nist.gov / github.com/advisories",
                )
        if "@boxyhq/saml-jackson" in pkg_deps or "saml" in " ".join(cfg_hits).lower():
            _add_q('site:cheatsheetseries.owasp.org SAML Security Cheat Sheet XSW SCIM multi-tenant isolation', "Verify SAML XML signature wrapping & multi-tenant SCIM isolation", "cheatsheetseries.owasp.org")
        if strong_sigs & {"auth", "jwt", "cookies_session"} or tech_keys & {"jsonwebtoken", "jose", "pyjwt", "python-jose", "github.com/golang-jwt/jwt/v5"}:
            _add_q('site:cheatsheetseries.owasp.org JWT algorithm confusion session fixation HttpOnly SameSite', "Verify JWT alg allowlist & cookie security flags", "cheatsheetseries.owasp.org")
        if "fastapi" in tech_keys or "starlette" in tech_keys:
            _add_q('site:fastapi.tiangolo.com async blocking calls requests httpx run_in_threadpool', "Verify FastAPI async event-loop non-blocking I/O & dependency auth", "fastapi.tiangolo.com")
        if "django" in tech_keys or "djangorestframework" in tech_keys:
            _add_q('site:docs.djangoproject.com/en/stable/topics/db/optimization/ select_related prefetch_related object permissions', "Verify Django/DRF tenant scoping & N+1 optimization", "docs.djangoproject.com")
        if strong_sigs & {"database", "migrations"} or tech_keys & {"pg", "postgres", "prisma", "@prisma/client", "drizzle-orm", "sqlalchemy"}:
            _add_q('site:postgresql.org/docs/current/ CONCURRENTLY NOT VALID lock_timeout SELECT FOR UPDATE statement_timeout', "Verify Postgres lock-safe migrations, pooling & concurrency locks", "postgresql.org/docs")
        if sql_rls_files or "@supabase/supabase-js" in tech_keys or "@supabase/ssr" in tech_keys:
            _add_q('site:supabase.com/docs/guides/database/postgres/row-level-security select auth.uid SECURITY DEFINER search_path', "Verify Supabase/Postgres RLS performance & SECURITY DEFINER safety", "supabase.com/docs")
        if "payments" in strong_sigs or "stripe" in tech_keys or stripe_webhook_files:
            _add_q('site:docs.stripe.com/checkout/fulfillment checkout.session.completed async_payment_succeeded constructEvent idempotency', "Verify Stripe raw-body signature, async checkout & idempotent retries", "docs.stripe.com")
        if strong_sigs & {"llm", "rag", "llm_tools"} or mcp_tool_files:
            _add_q('site:genai.owasp.org OWASP LLM Top 10 2025 2026 prompt injection excessive agency vector RAG', "Verify LLM/RAG/MCP tool permissions & tenant isolation", "genai.owasp.org")
        if mcp_tool_files:
            _add_q('site:modelcontextprotocol.io/specification tool permissions security path traversal user consent', "Verify MCP server tool schema validation & filesystem/shell confinement", "modelcontextprotocol.io")
        if gha_pr_target_files or "github_actions" in strong_sigs:
            _add_q('site:securitylab.github.com github actions pull_request_target env intermediary script injection SHA pinning', "Verify GitHub Actions fork threat model, expression injection & SHA pinning", "securitylab.github.com")
        if tf_instance_files or "terraform" in strong_sigs:
            _add_q('site:registry.terraform.io/providers/hashicorp/aws metadata_options http_tokens required IMDSv2 EKS IRSA StringEquals', "Verify AWS Terraform IMDSv2, EKS IRSA trust & IAM scope", "registry.terraform.io")
        if "kubernetes" in strong_sigs:
            _add_q('site:kubernetes.io/docs/concepts/security/pod-security-standards/ restricted runAsNonRoot allowPrivilegeEscalation NetworkPolicy egress', "Verify Kubernetes PodSecurity restricted profile & egress NetworkPolicy", "kubernetes.io/docs")
        if "mobile" in strong_sigs:
            _add_q('site:mas.owasp.org MASTG AsyncStorage SecureStore cleartext deep links AndroidManifest', "Verify mobile credential storage, ATS/cleartext & deep-link validation", "mas.owasp.org")

    for pat in kb_data.get("patterns") or []:
        for sq in (pat.get("search_queries") or [])[:1]:
            _add_q(sq, f"Verify pattern {pat['id']}: {pat['title']}", ", ".join(pat.get("sources") or [])[:120])

    # 2. Repo-Grounded Cross-Layer Correlation Probes (strictly scoped to active components/focus)
    cross_layer_probes: List[str] = []
    if api_ver_hits and seo_active:
        refs = ", ".join(f"{f}:{ln} ({v})" for f, ln, v in api_ver_hits[:3])
        cross_layer_probes.append(f"API Constants & SDK Versioning ({refs}): verify dated API endpoints are still supported and not past deprecation/removal windows.")
    if seo_active and mdx_dirs:
        corpus_desc = ", ".join(f"{d} ({n})" for d, n in sorted(mdx_dirs.items())[:4])
        cross_layer_probes.append(
            f"Content Corpus x Uniqueness & Links ({corpus_desc}): hash normalized markdown/MDX bodies for copy-pasted duplicates or Lorem Ipsum (including legal pages), check duplicate frontmatter titles, and verify internal <Card href> / Markdown links / DocsPager items resolve."
        )
    if seo_active and ("ecommerce" in strong_sigs or product_files or og_files):
        scope_files = ", ".join((product_files + og_files + cfg_hits)[:4]) or "product/ and opengraph-image files"
        cross_layer_probes.append(
            f"Product Schema x UI & Social Asset Parity ({scope_files}): check AggregateOffer for offerCount + lowPrice, confirm JSON-LD price matches initial rendered variant price (avoid maxVariantPrice mismatch), and hash opengraph-image.* across route groups for duplicates."
        )
    if seo_active and ("i18n_site" in strong_sigs or "next-intl" in pkg_deps or "i18next" in pkg_deps or i18n_files):
        cross_layer_probes.append("i18n Config x Page JSX Body: check if [locale] pages hardcode literal English prose instead of calling t(...), and verify sitemap alternates include defaultLocale + x-default.")
    if ("@arcjet/next" in pkg_deps or "arcjet" in pkg_deps or mw_files) and (seo_active or focus_low in ("security", "all")):
        mw_desc = ", ".join(mw_files[:3]) or "middleware/proxy"
        cross_layer_probes.append(f"Middleware/WAF x Bot & Auth Boundaries ({mw_desc}): inspect detectBot, matcher exclusions, and auth enforcement for unintended bot blocks or unguarded private/Server Action routes.")

    if focus_low != "seo":
        if comp_data["summary"].get("entrypoints", 0) > 0 or use_server_files:
            sa_note = f" (including Server Actions: {', '.join(use_server_files[:3])})" if use_server_files else ""
            cross_layer_probes.append(f"Auth Boundary x Entrypoints & IDOR{sa_note}: map global middleware/decorators/managers first, then verify object ownership & Zod/Pydantic parsing on every mutating or `:id` endpoint.")
        if comp_data["summary"].get("persistence", 0) > 0 or sql_rls_files:
            rls_note = f" & RLS policies in {', '.join(sql_rls_files[:2])}" if sql_rls_files else ""
            cross_layer_probes.append(f"Schema/Migrations x ORM Pooling & Concurrency{rls_note}: correlate migration DDL locks (`CONCURRENTLY`, `NOT VALID`, `lock_timeout`), PgBouncer prepared-statement settings, N+1 relation traversal, and atomic balance/stock writes.")
        if "payments" in strong_sigs or stripe_webhook_files:
            cross_layer_probes.append("Payment Webhooks x Body Parser & Checkout State: confirm raw bytes reach constructEvent before JSON parsing, both `checkout.session.completed` (`payment_status`) and `async_payment_succeeded` run fulfillment, and retry idempotency keys are deterministic.")
        if comp_data["summary"].get("ai_agent_infrastructure", 0) > 0 or mcp_tool_files:
            mcp_note = f" (MCP tools: {', '.join(mcp_tool_files[:3])})" if mcp_tool_files else ""
            cross_layer_probes.append(f"AI/Agent Tools x Tenant RAG & Output Sinks{mcp_note}: trace MCP/function arguments into FS/shell/HTTP sinks, verify tenant ACL filters on vector retrieval, check agent loop maxSteps/max_tokens, and confirm torch.load `weights_only=True`.")
        if comp_data["summary"].get("infrastructure_cicd", 0) > 0:
            cross_layer_probes.append("CI/CD & Cloud Boundaries x Threat Model: trace `pull_request_target`/`issue_comment` through `env:` into shells/AI prompts, verify third-party action SHA pinning, container `USER`/`.dockerignore`, K8s `NetworkPolicy`, and Terraform `IMDSv2`.")
        if "terraform" in strong_sigs:
            cross_layer_probes.append(
                "Terraform IAM Wiring, Confused Deputy & Example Separation: inspect every `aws_iam_role_policy_attachment` in root and `modules/*` to ensure `role = aws_iam_role.<name>` matches its intended role (not `this[0]`), check `*_condition` variable defaults and `*:*` account/region ARNs, inspect CloudWatch KMS CMK & EBS defaults, and report `examples/` hazards separately from reusable module defaults."
            )
        if py_serial_files or strong_sigs & {"logging", "observability"}:
            cross_layer_probes.append("Secret Holders x Logging/Telemetry Sinks: check Pydantic/dataclass/config credential fields (`repr=False` AND `exclude=True` or `SecretStr`) against whole-object logging, Sentry extras, and OpenTelemetry spans.")
        if "mobile" in strong_sigs:
            cross_layer_probes.append("Mobile Secure Storage, Transport & Deep Links: verify credentials use Keychain/Keystore/SecureStore (never AsyncStorage/UserDefaults), check ATS/cleartext/debuggable manifest flags, and confirm deep-link origin/parameter validation.")
        if "data_pipeline" in strong_sigs:
            cross_layer_probes.append("Data Pipeline Idempotency & Backfill Safety: verify reruns/backfills are partition-idempotent (MERGE/UPSERT/overwrite), schemas/expectations validate corrupt rows before writes, and memory/shuffle bounds prevent OOM.")

    if seo_active or (focus_low in ("all", "frontend") and comp_data["summary"].get("frontend_ui", 0) > 0):
        cross_layer_probes.append(
            "Accessibility Depth Beyond Tag Presence: inspect <Image alt> fallbacks for 'Image' placeholders or raw filenames, .map() loops for repeated static aria-label strings, search <input> elements for explicit label/aria-label, mobile drawer buttons for aria-expanded, and sidebar heading skips (<h1> -> <h3>/<h4>)."
        )
    if seo_active:
        cross_layer_probes.append(
            "Config, Metadata & Error Routes: inspect next.config/astro.config image/trailingSlash settings, metadataBase localhost:3000 fallbacks, static public/ icon/OG asset paths, and streaming Suspense notFound() / custom 404/not-found.tsx status handling."
        )
        cross_layer_probes.append(
            "SSR Rendering & Canonical Consistency: confirm critical route headings, metadata, and JSON-LD render in initial HTML rather than client-only effects, and align sitemap/robots/canonical trailing slashes."
        )
        if has_contentlayer:
            cross_layer_probes.append(
                "Content Schema & Deprecation Check (contentlayer.config.*): check unmaintained Contentlayer dependency risks and confirm frontmatter fields (author, date, description) flow into metadata/JSON-LD."
            )

    return queries[: (28 if focus_low == "all" else 20)], cross_layer_probes


def generate_research_plan(
    repo_root: str,
    focus: str = "all",
    depth: str = "standard",
    discovery: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate structured, non-overlapping research assignments for specialist agents.
    
    Partitions research into 8 specialist roles:
      1. repo-analyst
      2. standards-researcher
      3. security-researcher
      4. technology-researcher
      5. reliability-researcher
      6. emerging-researcher
      7. incident-researcher
      8. independent-verifier
    """
    from .discover import discover
    disc = discovery or discover(repo_root)
    comp_data = reconstruct_components(repo_root, disc)
    techs = list(comp_data["tech_stack"].keys())
    horizon = horizon_scan(repo_root, disc)
    strong_sigs = set(comp_data.get("strong_signals", []))
    seo_profiles = comp_data.get("seo_profiles", [])
    seo_pillars = _applicable_seo_pillars(comp_data)
    archetypes = sorted({p.get("archetype") for p in seo_profiles if p.get("archetype") and p.get("archetype") != "unclassified"})
    renderings = sorted({p.get("rendering_mode") for p in seo_profiles if p.get("rendering_mode") and p.get("rendering_mode") != "unknown"})

    tasks: List[Dict[str, Any]] = []

    if focus == "seo":
        pub_count = sum(p.get("public_route_templates", 0) for p in seo_profiles)
        priv_count = sum(p.get("private_route_templates", 0) for p in seo_profiles)
        is_private = ("noindex_app" in strong_sigs and "content_site" not in strong_sigs)
        arch_desc = ", ".join(archetypes) or ("private_app" if is_private else "web application")
        rend_desc = ", ".join(renderings) or "unknown rendering"

        tasks.append({
            "role": "repo-analyst",
            "pillar": "architecture_boundaries",
            "objective": f"Map public vs private URL templates, rendering modes ({rend_desc}), metadata inheritance shells, and canonical/sitemap entrypoints for archetype '{arch_desc}'",
            "scope": f"{pub_count} public templates, {priv_count} private templates, {comp_data['summary']['seo_surface']} SEO surface items",
            "deliverable": "architecture-map.md & component-inventory.json",
            "focus_areas": [
                "Separate public marketing/content routes from authenticated /dashboard, /admin, or /app routes",
                "Trace root layout -> nested route metadata & canonical inheritance chains",
                "Inspect middleware, trailingSlash, and CDN/edge rewrite rules affecting crawled HTML",
            ],
        })
        tasks.append({
            "role": "standards-researcher",
            "pillar": "crawl_indexability",
            "objective": "Identify governing search engine specifications (Google Search Central, RFC 9309, Bing Webmaster, Schema.org, Open Graph) applicable to this site",
            "scope": f"Stack: {', '.join(techs[:8]) or 'web'} | Archetype: {arch_desc}",
            "deliverable": "applicable-standards.md",
            "sources": ["GOOGLE-SEARCH-CENTRAL", "GOOGLE-JS-SEO", "RFC-9309", "BING-WEBMASTER", "GOOGLE-SEARCH-GALLERY", "SCHEMA-ORG", "OPEN-GRAPH", "AI-CRAWLERS-OFFICIAL"],
        })
        tasks.append({
            "role": "security-researcher",
            "pillar": "structured_data_and_crawler_safety",
            "objective": "Audit SEO-adjacent attack surfaces: JSON-LD script-breakout XSS, open redirects, CMS draft preview leaks, and private route exposure via sitemaps",
            "scope": f"Depth: {depth} | SEO surface files: {comp_data['summary']['seo_surface']}",
            "deliverable": "threat-model.md & attack-surface.json",
            "focus_areas": [
                "Unescaped '<' / '</script>' serialization in application/ld+json script tags",
                "Staging/draft CMS content or private admin URLs leaked into sitemap.xml or robots.txt Disallow lists",
                "Distinguish intentional training-bot blocking (GPTBot) from AI-search indexing (OAI-SearchBot/ClaudeBot)",
            ],
        })
        tech_focus = [
            f"Framework metadata API & canonical resolution ({rend_desc}, metadataBase, trailingSlash)",
            "SSR vs CSR initial HTML parity (critical copy, links, title/canonical before hydration)",
        ]
        if "i18n_site" in strong_sigs:
            tech_focus.append("Bidirectional hreflang links, x-default fallback, locale prefixes, and localized canonicals")
        if "ecommerce" in strong_sigs:
            tech_focus.append("Faceted navigation URL bloat, variant canonicalization, out-of-stock HTTP status, and Product schema")
        if "structured_data" in strong_sigs or "local_business" in strong_sigs:
            tech_focus.append("JSON-LD syntax vs current Google Search Gallery supported types (avoid deprecated HowTo/Searchbox)")
        tasks.append({
            "role": "technology-researcher",
            "pillar": "rendering_metadata",
            "objective": "Research framework-specific rendering, metadata inheritance, canonical URL emission, and Core Web Vitals (LCP hero media / CLS dimensions)",
            "scope": f"Tech stack: {', '.join(techs) if techs else 'standard'}",
            "deliverable": "technology-hazards.md",
            "focus_areas": tech_focus,
        })
        tasks.append({
            "role": "reliability-researcher",
            "pillar": "canonical_urls",
            "objective": "Verify sitemap freshness, HTTP 404/301/308 status semantics, trailing-slash canonical alignment, and streaming SSR notFound() behavior",
            "scope": f"{comp_data['summary']['seo_surface']} SEO surface items, {len(seo_pillars)} applicable SEO pillars",
            "deliverable": "reliability-failure-modes.md",
            "focus_areas": [
                "Streaming SSR returning HTTP 200 instead of 404/410 on missing slugs (soft-404)",
                "ISR / CDN stale caching keeping removed URLs in sitemap.xml or caching preview noindex headers",
                "301 vs 307/308 redirect chains and canonical-vs-redirect loops",
            ],
        })
        seo_threats = [t["title"] for t in horizon if "content-seo" in t.get("domains", []) or "frontend" in t.get("domains", [])]
        tasks.append({
            "role": "emerging-researcher",
            "pillar": "ai_search_and_modern_rendering",
            "objective": "Horizon scan for modern search hazards: streaming SSR soft-404s, non-JS AI crawler blindness, pre-hydration noindex, and Google Spam Policies",
            "scope": f"{len(horizon)} total threats ({len(seo_threats)} SEO/Frontend focused)",
            "deliverable": "emerging-threat-assessment.md",
            "threats_to_evaluate": (seo_threats or [t["title"] for t in horizon])[:8],
        })
        tasks.append({
            "role": "incident-researcher",
            "pillar": "crawl_and_canonical_incidents",
            "objective": "Investigate real-world search deindexing postmortems relevant to this stack and preserve novel out-of-catalog project risks",
            "scope": f"Archetype: {arch_desc} | Pillars: {', '.join(seo_pillars) or 'private-noindex verification'}",
            "deliverable": "incident-postmortems.md",
            "focus_areas": [
                "Production deployments accidentally shipping staging Disallow: / or preview X-Robots-Tag headers",
                "Root layout static canonicals collapsing an entire multi-page site onto the homepage",
                "Custom CMS, middleware, or CDN rewrite workflows creating project-specific indexability hazards",
            ],
        })
        tasks.append({
            "role": "independent-verifier",
            "pillar": "evidence_and_myth_filtering",
            "objective": "Filter SEO myths from verified requirements; separate confirmed codebase issues from best-practice recommendations and verify out-of-catalog evidence",
            "scope": "All SEO specialist deliverables and discovery entries",
            "deliverable": "independent-research-review.md",
            "rules": [
                "Reject unverified SEO blog myths (never treat llms.txt presence as a search ranking requirement or invent E-E-A-T meta tags)",
                "Distinguish confirmed crawl/index blockers from optional enhancements (--finding-status external-recommendation)",
                "Preserve out-of-catalog project discoveries with explicit file:line evidence and closest umbrella check mapping",
            ],
        })
    else:
        # 1. repo-analyst task
        tasks.append({
            "role": "repo-analyst",
            "objective": "Map architecture, data flow paths, trust boundaries, and public entry points",
            "scope": f"{comp_data['summary']['entrypoints']} routes, {comp_data['summary']['persistence']} schema files, {comp_data['summary']['infrastructure_cicd']} infra/CI files",
            "deliverable": "architecture-map.md & component-inventory.json",
            "focus_areas": ["Entry point authentication guards", "Data store transactions & migrations", "External APIs"],
        })

        # 2. standards-researcher task
        tasks.append({
            "role": "standards-researcher",
            "objective": "Identify governing tier-1 standards (OWASP, NIST, W3C) applicable to detected stack",
            "scope": f"Technologies: {', '.join(techs[:8]) or 'general stack'}",
            "deliverable": "applicable-standards.md",
            "sources": ["OWASP-ASVS", "OWASP-TOP10", "OWASP-API", "NIST-SSDF", "W3C-WCAG"],
        })

        # 3. security-researcher task
        tasks.append({
            "role": "security-researcher",
            "objective": "Conduct STRIDE threat modeling & attack surface analysis on routes and integrations",
            "scope": f"Focus: {focus}, Depth: {depth}",
            "deliverable": "threat-model.md & attack-surface.json",
            "focus_areas": ["BOLA/IDOR on entity IDs", "SSRF in external client calls", "Webhook signature verification"],
        })

        # 4. technology-researcher task
        tasks.append({
            "role": "technology-researcher",
            "objective": "Research official framework production hardening, known limitations, performance/scalability patterns, SEO/UX standards, and locked version hazards",
            "scope": f"Tech stack: {', '.join(techs) if techs else 'standard'}",
            "deliverable": "technology-hazards.md",
            "focus_areas": [
                "Framework default cookie, session, and caching behavior",
                "Known framework limitations, scaling bottlenecks, and async event-loop pitfalls",
                "ORM query performance, indexing, and connection pooling limits",
                "SEO metadata, canonicals, Core Web Vitals, and accessibility standards (when frontend/content_site applies)",
            ],
        })

        # 5. reliability-researcher task
        tasks.append({
            "role": "reliability-researcher",
            "objective": "Investigate failure propagation, concurrency lost updates, database scaling/indexing, circuit breakers, and horizontal scalability bottlenecks",
            "scope": f"{comp_data['summary']['persistence']} datastores, {comp_data['summary']['async_background']} background workers",
            "deliverable": "reliability-failure-modes.md",
            "focus_areas": [
                "Read-modify-write concurrency races and connection pool sizing",
                "N+1 query patterns, index coverage, and offset vs cursor pagination",
                "Graceful degradation and circuit breakers for external APIs",
                "Shared state (sessions, rate limits, file uploads) vs multi-instance scaling",
            ],
        })

        # 6. emerging-researcher task
        tasks.append({
            "role": "emerging-researcher",
            "objective": "Horizon scanning for 2024-2026 exploit techniques, Agentic AI bypasses, async/ORM performance cliffs, SSR hydration/LCP regressions, and recent CVEs",
            "scope": f"{len(horizon)} identified emerging risk vectors",
            "deliverable": "emerging-threat-assessment.md",
            "threats_to_evaluate": [t["title"] for t in horizon[:8]],
        })

        # 7. incident-researcher task
        tasks.append({
            "role": "incident-researcher",
            "objective": "Investigate real-world postmortems across security outages, database locks, scaling bottlenecks, and frontend/SEO regressions",
            "scope": "Production failure and degradation case studies",
            "deliverable": "incident-postmortems.md",
            "focus_areas": [
                "Database migration locks and connection pool exhaustion",
                "Cascading third-party timeouts and missing graceful fallbacks",
                "Bundle/LCP regressions, hydration mismatches, and unintended disallow rules",
            ],
        })

        # 8. independent-verifier task
        tasks.append({
            "role": "independent-verifier",
            "objective": "Blind verification of source credibility, primary citation validation, separation of verified codebase findings from external recommendations, and contradiction audit",
            "scope": "All specialist deliverables and research findings",
            "deliverable": "independent-research-review.md",
            "rules": [
                "Reject secondary blog posts",
                "Distinguish verified codebase applicability from generic external best practices (--finding-status external-recommendation)",
                "Document unresolved contradictions",
            ],
        })

    dimension_guidance: Dict[str, List[str]] = {}
    if focus == "security":
        dimension_guidance["security_and_supply_chain"] = [
            "Map centralized auth middleware/decorators/managers BEFORE flagging routes; verify tenant/owner IDOR constraints on every :id/[id] handler and Server Action.",
            "Trace untrusted inputs end-to-end (SQL/OS/HTML/SSRF/Archive/Deserialization/JWT alg confusion) and audit credential serialization across dataclass/Pydantic models into logs and OTel/Sentry spans.",
            "Audit GitHub Actions workflows for pull_request_target fork checkouts, env-var intermediary injection into shells or AI prompts, unpinned actions, and Terraform IMDSv2 / K8s PodSecurity restricted + egress policies.",
        ]
    else:
        dimension_guidance["architecture_and_scalability"] = [
            "Evaluate module separation between transport handlers, domain workflows, and persistence.",
            "Identify stateless scaling blockers (in-memory sessions/rate limits/local disk uploads/shared SSR module state).",
        ]
        dimension_guidance["performance"] = [
            "Inspect async handlers for blocking synchronous calls, hot loops and ORM serializers for N+1 queries, RLS auth.uid() row evaluations, and caches/pools for bounds.",
        ]
        if comp_data["summary"].get("persistence", 0) > 0:
            dimension_guidance["data_and_migrations"] = [
                "Audit SQL/ORM migrations for lock-safe CONCURRENTLY/NOT VALID/lock_timeout practices, foreign-key indexes, connection pooling (PgBouncer prepared statements), and atomic read-modify-write transactions.",
            ]
        if comp_data["summary"].get("infrastructure_cicd", 0) > 0 or focus == "release":
            dimension_guidance["infrastructure_and_operations"] = [
                "Audit Dockerfiles (non-root USER, .dockerignore, layer secrets), Kubernetes (securityContext, readiness vs liveness separation, NetworkPolicy egress), Terraform (IMDSv2, remote state locking), and SIGTERM shutdown draining.",
            ]
    if (comp_data["summary"].get("frontend_ui", 0) > 0 or strong_sigs & {"frontend_web", "spa"}) and focus != "seo":
        dimension_guidance["frontend_and_ux"] = [
            "Research Server Action authz, RSC/SSR caching & DTO serialization, hydration mismatches, waterfall/bundle splitting, listener cleanup, and WCAG 2.2 AA accessibility beyond img alt tags.",
        ]
    if _seo_applicable_from_sigs(strong_sigs) and focus != "security":
        seo_guidance = [
            "Research SSR/CSR crawlability parity, unique titles/descriptions with layout inheritance, canonical URL normalization (metadataBase, trailingSlash), robots.txt/robots.ts rules, and XML/dynamic sitemaps via Google Search Central and Bing Webmaster docs.",
        ]
        if "csr_spa" in strong_sigs:
            seo_guidance.append("Evaluate client-side SPA rendering impact on non-JS search and AI crawlers; check whether public pages need SSR/SSG or verified prerendering.")
        if "hybrid_saas" in strong_sigs:
            seo_guidance.append("Audit hybrid SaaS public vs private route boundaries: ensure /dashboard, /admin, and /app templates carry auth + X-Robots-Tag/meta noindex and stay excluded from sitemaps.")
        if "i18n_site" in strong_sigs:
            seo_guidance.append("Research multilingual hreflang reciprocity, x-default configuration, localized self-canonicals, and per-locale sitemap entries.")
        if "ecommerce" in strong_sigs:
            seo_guidance.append("Research parameterized facet/sort URL canonicalization, out-of-stock HTTP status semantics, and Merchant Product JSON-LD completeness.")
        if "structured_data" in strong_sigs:
            seo_guidance.append("Validate JSON-LD schema types against current Google Search Gallery support (skipping retired HowTo/Searchbox claims) and verify </script> escaping.")
        if "local_business" in strong_sigs:
            seo_guidance.append("Verify LocalBusiness/PostalAddress schema accuracy and consistent location page metadata.")
        if "video_content" in strong_sigs:
            seo_guidance.append("Check VideoObject structured data, crawlable poster/embed URLs, and dedicated landing URLs for indexable video content.")
        dimension_guidance["seo_and_discoverability"] = seo_guidance

    kb_data = retrieve_kb(repo_root, focus=focus, discovery=disc)
    search_queries, cross_layer_probes = _build_targeted_search_queries(repo_root, comp_data, kb_data, focus=focus)

    return {
        "repo_root": repo_root,
        "planned_at": now_iso(),
        "focus": focus,
        "depth": depth,
        "component_summary": comp_data["summary"],
        "seo_profiles": seo_profiles,
        "seo_pillars": seo_pillars,
        "emerging_threats_count": len(horizon),
        "dimension_guidance": dimension_guidance,
        "kb_summary": {
            "patterns": [p["id"] for p in kb_data.get("patterns") or []],
            "guides": [g["path"] for g in kb_data.get("guides") or []],
            "timeline_rules": [r["id"] for r in kb_data.get("timeline_rules") or []],
        },
        "search_queries": search_queries,
        "cross_layer_probes": cross_layer_probes,
        "tasks": tasks,
    }


# ---------------------------------------------------------------------------
# Audit Research Workspace Initializer
# ---------------------------------------------------------------------------

def init_audit_research(audit_dir: str, repo_root: str, focus: str = "all", depth: str = "standard") -> str:
    """Initialize structured research workspace under `.igotchu/audits/<id>/research/`."""
    rdir = os.path.join(audit_dir, "research")
    os.makedirs(rdir, exist_ok=True)

    from .discover import discover
    disc = discover(repo_root)
    plan = generate_research_plan(repo_root, focus, depth, discovery=disc)
    comps = reconstruct_components(repo_root, disc)
    horizon = horizon_scan(repo_root, disc)
    kb_data = retrieve_kb(repo_root, focus=focus, discovery=disc)

    # 0. Write local RAG knowledge brief
    write_text(os.path.join(rdir, "kb-context.md"), format_kb_markdown(kb_data))

    # 1. Write research-plan.md
    plan_md = [
        f"# Multi-Agent Research Plan (Focus: {focus}, Depth: {depth})",
        "",
        f"Generated at: {plan['planned_at']} · Target: `{repo_root}`",
        "",
        "## Specialist Task Assignments",
        "",
        "| Role | Objective | Deliverable | Scope |",
        "|---|---|---|---|",
    ]
    for t in plan["tasks"]:
        plan_md.append(f"| `{t['role']}` | {t['objective']} | `{t['deliverable']}` | {t.get('scope', '')} |")
    if plan.get("search_queries"):
        plan_md.extend(["", "## Targeted External Search Queries", ""])
        for sq in plan["search_queries"]:
            plan_md.append(f"- `{sq['query']}` ({sq['purpose']}; prioritize `{sq['tier1_hint']}`)")
    if plan.get("cross_layer_probes"):
        plan_md.extend(["", "## Cross-Layer Correlation Probes", ""])
        for cp in plan["cross_layer_probes"]:
            plan_md.append(f"- {cp}")
    plan_md.append("")
    write_text(os.path.join(rdir, "research-plan.md"), "\n".join(plan_md))

    # 2. Write research-questions.json
    write_json(os.path.join(rdir, "research-questions.json"), plan)

    # 3. Write component-inventory.json
    write_json(os.path.join(rdir, "component-inventory.json"), comps)

    # 4. Write architecture-map.md
    arch_md = [
        "# Application Architecture & Component Inventory",
        "",
        f"Scanned at: {comps['scanned_at']}",
        "",
        "## Discovered Tech Stack",
        "",
    ]
    for k, v in comps["tech_stack"].items():
        arch_md.append(f"- **{k}**: {v.get('label', k)} ({v.get('category', 'general')})")
    if comps.get("seo_profiles"):
        arch_md.append("")
        arch_md.append("## SEO Architecture & Rendering Profiles")
        arch_md.append("")
        for idx, prof in enumerate(comps["seo_profiles"], 1):
            arch_md.append(
                f"- **Unit {idx}**: archetype=`{prof.get('archetype')}`, rendering=`{prof.get('rendering_mode')}`, "
                f"public_templates={prof.get('public_route_templates', 0)}, private_templates={prof.get('private_route_templates', 0)}, "
                f"seo_artifacts={len(prof.get('seo_artifacts', []))}"
            )
    arch_md.append("")
    arch_md.append("## Component Breakdown")
    arch_md.append("")
    for cat, items in comps["components"].items():
        arch_md.append(f"### {cat.replace('_', ' ').title()} ({len(items)})")
        for it in items[:15]:
            desc = it.get("name") or it.get("file") or str(it)
            arch_md.append(f"- `{desc}`")
        if len(items) > 15:
            arch_md.append(f"- ... and {len(items) - 15} more")
        arch_md.append("")
    write_text(os.path.join(rdir, "architecture-map.md"), "\n".join(arch_md))

    # 5. Write source-registry.json
    write_json(os.path.join(rdir, "source-registry.json"), SOURCE_REGISTRY)

    # 6. Write emerging-developments.json
    write_json(os.path.join(rdir, "emerging-developments.json"), horizon)

    # 7. Write contradiction-register.md
    contra_md = [
        "# Contradiction Register",
        "",
        "Records cases where authoritative sources, framework versions, or security standards disagree.",
        "Unresolved contradictions must preserve explicit uncertainty rather than forcing false agreement.",
        "",
        "| ID | Topic | Component | Divergence | Status | Resolution |",
        "|---|---|---|---|---|---|",
        "",
    ]
    write_text(os.path.join(rdir, "contradiction-register.md"), "\n".join(contra_md))

    # 8. Write tool-integration-matrix.md
    tool_md = [
        "# Tool & Ecosystem Integration Matrix",
        "",
        "| Tool | Category | Status in Environment | Invocation Method | Evidence Target |",
        "|---|---|---|---|---|",
        "| `npm audit` | Supply Chain / Vulnerabilities | Auto-detected | `igc/detectors.py:deps_vulns` | Part A (lockfile) |",
        "| `pip-audit` | Python Vulnerabilities | Auto-detected | `igc/detectors.py:deps_vulns` | Part A (requirements/poetry) |",
        "| `gitleaks` | Secret Detection | Auto-detected | `igc/detectors.py:gitleaks` | Part A (repo secrets) |",
        "| `semgrep` | SAST / Custom AST Rules | Optional external CLI | Ingest via SARIF / JSON | Part A (AST patterns) |",
        "| `trivy` | Container & IaC Security | Optional external CLI | Ingest via SARIF / JSON | Part A (Dockerfile/K8s) |",
        "| `osv-scanner` | Transitive Dependency Audits | Optional external CLI | Direct API / CLI | Part A (lockfile) |",
        "",
    ]
    write_text(os.path.join(rdir, "tool-integration-matrix.md"), "\n".join(tool_md))

    return rdir


# ---------------------------------------------------------------------------
# Research Completeness & Gap Closure Analyzer
# ---------------------------------------------------------------------------

_SEO_PILLAR_RULES = {
    "crawl_indexability": {
        "label": "crawlability & indexability (robots, sitemaps, status codes, private route boundaries)",
        "checks": ("SEO-CRAWL-", "SEO-INDEX-", "SEO-REDIR-", "SEO-B-"),
        "keywords": ("robots", "sitemap", "crawl", "noindex", "indexability", "soft-404", "soft 404", "redirect", "status code", "indexnow", "rfc 9309"),
    },
    "rendering_metadata": {
        "label": "rendering parity, page metadata & CWV (SSR/CSR HTML, title/description, Open Graph, hero LCP)",
        "checks": ("SEO-META-", "SEO-RENDER-", "SEO-OG-", "SEO-MEDIA-", "SEO-CWV-", "CONTENT-", "FE-PERF-"),
        "keywords": ("metadata", "title", "description", "open graph", "opengraph", "og:", "ssr crawl", "ssr html", "ssr parity", "crawlable", "csr", "core web vitals", "lcp", "cwv", "cls"),
    },
    "canonical_urls": {
        "label": "canonicalization & URL normalization (canonical links, metadataBase, trailing slashes, duplicate URLs)",
        "checks": ("SEO-CANON-", "SEO-URL-"),
        "keywords": ("canonical", "metadatabase", "trailing slash", "trailingslash", "duplicate url", "url structure", "permalink", "normalization"),
    },
    "structured_data": {
        "label": "structured data & rich results (JSON-LD schemas, Google Search Gallery eligibility, </script> escaping)",
        "checks": ("SEO-SD-",),
        "keywords": ("structured data", "json-ld", "jsonld", "schema.org", "rich result", "rich snippet", "videoobject", "localbusiness"),
    },
    "i18n_hreflang": {
        "label": "international & multilingual SEO (hreflang reciprocity, x-default, locale canonicals)",
        "checks": ("SEO-I18N-",),
        "keywords": ("hreflang", "x-default", "locale", "i18n", "international", "multilingual", "alternates.languages"),
    },
    "ecommerce_catalog": {
        "label": "e-commerce catalog SEO (faceted URLs, product schema, out-of-stock handling, pagination)",
        "checks": ("SEO-CRAWL-004", "SEO-CANON-001", "SEO-URL-001", "SEO-SD-001"),
        "keywords": ("product schema", "faceted", "pagination", "out-of-stock", "out of stock", "variant", "ecommerce", "storefront", "merchant"),
    },
}


def infer_candidate_checks(
    component: str,
    topic: str,
    findings: str,
    applicability: str = "",
    focus: str = "all",
) -> List[str]:
    """Infer up to 2 concrete catalog check IDs when CLI callers omit `--checks`."""
    head = f"{component} {topic}".lower()
    full = f"{head} {findings} {applicability}".lower()
    inferred: List[str] = []
    focus_low = (focus or "all").lower().strip()
    non_seo_context = any(k in full for k in ("mcp", "exif", "linkmeta", "imds", "169.254.169.254", "token", "jwt", "saml", "scim", "cve-", "ghsa-"))
    allow_seo_infer = (focus_low == "seo") or (focus_low in ("all", "content-seo") and not non_seo_context)

    sec_rules = (
        (("server action", "use server"), "BE-ACT-001"),
        (("jwt", "alg=none", "algorithm confusion", "hs256", "rs256", "stale claim", "userclaims"), "SEC-JWT-002"),
        (("timingsafeequal", "compare_digest", "timing attack", "constant-time", "timing oracle"), "SEC-TIME-001"),
        (("prototype pollution", "__proto__", "constructor.prototype"), "SEC-PROTO-001"),
        (("scim", "dsync", "saml", "tenant isolation", "team_id", "teamid", "row-level security", "rls"), "SEC-MT-001"),
        (("idor", "bola", "ownership", "directoryid", "session?.user", "undefined filter"), "BE-AUTHZ-001"),
        (("current password", "cwe-620", "password change", "account linking", "alloweddomains", "custom-signout"), "SEC-AUTH-001"),
        (("__secure-", "sessiontoken", "httponly", "samesite", "cookie"), "SEC-SESS-001"),
        (("missing return", "res.status(404)", "req.body spread", "mass assignment"), "BE-VAL-001"),
        (("svg", "exif", "xssunsafetypes", "magic byte"), "SEC-UPLOAD-001"),
        (("ssrf", "html_meta", "169.254.169.254", "metadata ip", "ec2 metadata", "aws metadata"), "SEC-SSRF-001"),
        (("imds", "imdsv2", "http_tokens"), "INF-IMDS-001"),
        (("mcp tool", "excessive agency", "disablelocalhostprotection", "mcp"), "AI-TOOL-002"),
        (("dns rebinding", "origin reflection", "allow-origin"), "SEC-CORS-001"),
        (("irsa", "stringlike", "system:masters", "cluster-admin", "iam"), "INF-IAM-001"),
        (("secret serialization", "repr=false", "model_dump", "secretstr"), "OPS-LOG-002"),
        (("pull_request_target", "pwn request"), "SC-CI-002"),
        (("env intermediary", "expression injection", "github.event"), "SC-CI-004"),
        (("commit sha", "pinned action"), "SC-CI-001"),
        (("provenance", "slsa", "id-token"), "SC-PROV-002"),
        (("networkpolicy", "egress filter"), "INF-EGR-001"),
        (("runasnonroot", "allowprivilegeescalation", "securitycontext", "failurepolicy", "validatingwebhook", "mutatingwebhook"), "INF-K8S-002"),
        (("dockerignore", "non-root user", "docker history"), "INF-CTR-001"),
        (("concurrently", "not valid", "lock_timeout"), "DATA-MIG-002"),
        (("lost update", "read-modify-write", "for update"), "DATA-RACE-001"),
        (("pgbouncer", "statement_timeout", "connection pool"), "DATA-VAC-001"),
        (("n+1", "select_related", "prefetch_related"), "DATA-QUERY-001"),
        (("blocking async", "event loop", "run_in_threadpool"), "BE-ASYNC-001"),
        (("constructevent", "timestamp tolerance", "replay attack", "webhook signature"), "PAY-TIME-001"),
        (("async_payment_succeeded", "checkout.session"), "PAY-STATE-001"),
        (("idempotency key", "idempotencykey"), "PAY-IDEMP-001"),
        (("minor unit", "floatfield", "floating-point"), "PAY-PREC-001"),
        (("vector acl", "indirect prompt injection", "rag"), "AI-RAG-002"),
        (("recursion_limit", "maxsteps", "agent loop"), "AI-LOOP-001"),
        (("weights_only", "torch.load", "pickle.loads"), "SEC-DESER-001"),
        (("unstable_cache", "cache poisoning"), "FE-CACHE-001"),
        (("asyncstorage", "securestore", "keychain"), "MOB-SEC-001"),
        (("cleartexttraffic", "nsallowsarbitraryloads"), "MOB-NET-001"),
        (("xmldom", "imaging", "cve-", "ghsa-", "locked dependency", "advisory"), "SC-DEP-002"),
    )
    seo_rules = (
        (("alttext", "alt=\"image\"", "filename alt", "placeholder alt", "image alt"), "FE-A11Y-001"),
        (("aria-label", "aria-expanded", "unlabeled input", "placeholder=", "keyboard", "clickable"), "FE-A11Y-003"),
        (("lorem ipsum", "duplicate body", "copy-paste", "thin content", "doorway", "programmatic", "mdx corpus"), "SEO-CONTENT-001"),
        (("pager", "disabled", "card href", "broken internal link", "orphan", "docs navigation"), "SEO-ARCH-001"),
        (("aggregateoffer", "offercount", "maxvariantprice", "lowprice", "product schema", "blogposting", "json-ld"), "SEO-SD-002"),
        (("opengraph-image", "og:image", "twitter:card", "open graph"), "SEO-OG-001"),
        (("favicon", "meta description", "html title", "title template"), "SEO-META-001"),
        (("hreflang", "x-default", "next-intl", "i18n", "locale"), "SEO-I18N-001"),
        (("metadatabase", "canonical", "localhost:3000", "syndicated"), "SEO-CANON-001"),
        (("trailingslash", "trailing slash"), "SEO-URL-001"),
        (("sitemap", "lastmodified", "serialized"), "SEO-CRAWL-002"),
        (("robots.txt", "robots.ts", "disallow"), "SEO-CRAWL-001"),
        (("faceted", "search page", "search.astro", "/search"), "SEO-CRAWL-004"),
        (("notfound", "not-found", "404", "noindex", "soft 404"), "SEO-INDEX-001"),
        (("detectbot", "arcjet", "gptbot", "oai-searchbot", "claudebot", "ai crawler", "llms.txt"), "SEO-AI-001"),
        (("shopify", "/api/20", "woff2", "dangerouslyallowsvg", "scroll listener", "lcp", "cwv"), "SEO-CWV-001"),
        (("h1", "heading skip", "h3", "shared layout h1"), "SEO-ONPAGE-001"),
        (("hydration", "'use client'", "ssr parity"), "SEO-RENDER-001"),
    )
    active_rules = sec_rules + (seo_rules if allow_seo_infer else ())
    _BOUNDARY_WORDS = frozenset({
        "rls", "rag", "iam", "svg", "mcp", "lcp", "cwv", "h1", "h3", "404",
        "idor", "bola", "scim", "saml", "dsync", "ssrf", "exif",
    })

    def _kw_hit(kw: str, scope_txt: str) -> bool:
        if kw in _BOUNDARY_WORDS:
            return bool(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", scope_txt))
        return kw in scope_txt

    # Prefer header/component+topic matches first so multi-topic findings map tightly
    for text_scope in (head, full):
        for kws, cid in active_rules:
            if any(_kw_hit(k, text_scope) for k in kws) and cid not in inferred:
                inferred.append(cid)
                if len(inferred) >= 2:
                    return inferred
    return inferred


def verify_research_completeness(audit_dir: str, repo_root: str) -> Dict[str, Any]:
    """Verify bidirectional research completeness and identify uninvestigated gaps.
    
    Checks:
      1. Did all high-risk components (routes with auth, payment endpoints, AI tools) receive research?
      2. When public SEO applies, were all applicable SEO pillars researched (never satisfied by one catch-all row)?
      3. Were non-SEO / private noindex projects kept free of irrelevant SEO mandates?
      4. Are security/reliability claims corroborated with >= 2 authoritative sources?
    """
    rdir = os.path.join(audit_dir, "research")
    comp_file = os.path.join(rdir, "component-inventory.json")
    if os.path.exists(comp_file):
        comps = read_json(comp_file)
    else:
        comps = reconstruct_components(repo_root)
    q_file = os.path.join(rdir, "research-questions.json")
    plan_focus = (read_json(q_file).get("focus", "all") if os.path.exists(q_file) else "all")

    ledger_data = load_research(repo_root)
    entries = ledger_data.get("entries", [])
    researched_components = {e.get("component") for e in entries if e.get("component")}

    # Map stack-named components (e.g. "database-planetscale-prisma", "payments-stripe-webhooks") and candidate checks into canonical buckets.
    covered_buckets: set[str] = set()
    bucket_tokens = {
        "entrypoints": ("entrypoint", "entrypoints", "route", "routes", "backend", "api", "trpc", "express", "fastapi", "hono", "django", "auth", "middleware", "server-actions", "connectrpc", "grpc", "go", "golang", "scim", "saml", "sso", "oauth", "oauth2", "session", "fileserver"),
        "persistence": ("persistence", "database", "data", "db", "prisma", "drizzle", "postgres", "postgresql", "mysql", "sqlite", "sql", "redis", "clickhouse", "mongo", "migration", "migrations", "rls", "performance", "scalability"),
        "external_integrations": ("external_integrations", "external", "webhook", "webhooks", "payment", "payments", "stripe", "paypal", "billing", "checkout", "shopify", "integration"),
        "ai_agent_infrastructure": ("ai_agent_infrastructure", "ai-ml", "ai", "llm", "agent", "rag", "prompt", "openai", "anthropic", "gemini", "langchain", "mcp"),
        "frontend_ui": ("frontend_ui", "frontend", "ux", "ui", "react", "next", "nextjs", "vue", "svelte", "a11y", "accessibility", "hydration", "performance", "wcag", "aria"),
        "infrastructure_cicd": ("infrastructure_cicd", "infrastructure", "infra", "ci", "cicd", "github-actions", "workflow", "workflows", "docker", "container", "k8s", "kubernetes", "terraform", "tf", "supply-chain", "imds", "iam"),
        "seo_surface": ("seo", "seo_surface", "content-seo", "content_site", "sitemap", "robots", "metadata", "canonical", "hreflang", "schema"),
    }
    check_prefixes = {
        "entrypoints": ("BE-AUTH", "BE-AUTHZ", "BE-VAL", "BE-RATE", "BE-ACT", "FS-AUTH", "SEC-AUTH", "SEC-JWT", "SEC-SSRF", "SEC-PROTO", "SEC-TIME", "SEC-INJ", "OPS-LOG-002"),
        "persistence": ("DATA-", "BE-TXN", "BE-CONC", "BE-PAGE", "SEC-MT-001"),
        "external_integrations": ("BE-WEBHOOK", "PAY-", "OPS-BRK", "BE-TIMEOUT"),
        "ai_agent_infrastructure": ("AI-",),
        "frontend_ui": ("FE-", "FS-"),
        "infrastructure_cicd": ("INF-", "SC-CI-", "SC-PROV-"),
        "seo_surface": ("SEO-", "CONTENT-"),
    }
    quality_warnings: List[str] = []
    now_utc = datetime.now(timezone.utc)

    for e in entries:
        comp_low = (e.get("component") or "").lower()
        comp_parts = set(re.split(r"[^a-z0-9]+", comp_low))
        cand_ids = [str(x).upper() for x in (e.get("candidate_checks") or [])]
        if e.get("umbrella_check"):
            cand_ids.append(str(e["umbrella_check"]).upper())
        matched_buckets = [
            bucket for bucket, toks in bucket_tokens.items()
            if comp_low in toks or (comp_parts & set(toks)) or any(cid.startswith(pfx) for cid in cand_ids for pfx in check_prefixes[bucket])
        ]
        topic_low = f"{e.get('component', '')} {e.get('topic', '')}".lower()
        is_dep_cve_entry = bool(
            (cand_ids and all(cid.startswith("SC-DEP-") for cid in cand_ids))
            or ("dependency cve" in topic_low)
            or (
                any(tok in topic_low for tok in ("cve-", "ghsa-", "advisory", "vulnerabilities"))
                and not any(tok in topic_low for tok in ("hydration", "a11y", "wcag", "lcp", "bundle", "index", "lock", "migration", "pool", "rls", "concurrency", "race", "middleware", "auth"))
            )
        )
        if is_dep_cve_entry:
            matched_buckets = [b for b in matched_buckets if b not in ("frontend_ui", "persistence")]
        if not matched_buckets:
            continue
        comp_err = _entry_completeness_error(e, now_utc)
        if comp_err:
            if e.get("finding_status") != "external-recommendation":
                quality_warnings.append(f"{e.get('id')} rejected for research completeness: {comp_err}.")
            continue
        for bucket in matched_buckets:
            covered_buckets.add(bucket)

    applicable_pillars = _applicable_seo_pillars(comps) if plan_focus in ("all", "seo", "content-seo") else []
    covered_set: set[str] = set()
    for e in entries:
        cids = [str(x).upper() for x in (e.get("candidate_checks") or [])]
        if e.get("umbrella_check"):
            cids.append(str(e["umbrella_check"]).upper())

        # Shared substantive grounding, source URL, status, and freshness gate for BOTH pinned and unpinned entries.
        findings_txt = (e.get("findings") or "").strip()
        comp_err = _entry_completeness_error(e, now_utc)
        if comp_err:
            if e.get("finding_status") != "external-recommendation":
                if cids and any(cid.startswith(pfx) for cid in cids for p in applicable_pillars for pfx in _SEO_PILLAR_RULES[p]["checks"]):
                    w = f"{e.get('id')} rejected for SEO pillar completeness: {comp_err}."
                    if w not in quality_warnings:
                        quality_warnings.append(w)
            continue

        if cids:
            # Pinned entries already passed length, filler, status, source URL, and freshness gates above.
            for pillar in applicable_pillars:
                spec = _SEO_PILLAR_RULES[pillar]
                if any(cid.startswith(pfx) for cid in cids for pfx in spec["checks"]):
                    covered_set.add(pillar)
            continue

        proj_evs = [str(x).strip() for x in (e.get("project_evidence") or []) if str(x).strip()]
        risk_sum = (e.get("risk_summary") or "").strip()
        has_tech_anchor = bool(
            re.search(
                r"[\w.-]+\.(?:tsx?|jsx?|mdx?|mjs|cjs|html|xml|txt|json|css|scss|vue|svelte|astro|png|jpe?g|webp|svg|ico|woff2?)\b"
                r"|(?:^|\s)/[a-z0-9_.\-\[\]/*]+"
                r"|\b[a-z]+[A-Z][A-Za-z0-9]{2,}\b"
                r"|\b[a-z_]+\.[a-z_]{2,}\b"
                r"|\b(?:x-default|hreflang|noindex|json-ld|ld\+json|next/dynamic|Filter/sort|product schema|aria-[a-z-]+|AggregateOffer|metadataBase|dangerouslyAllowSVG|trailingSlash|detectBot)\b",
                findings_txt,
                re.I,
            )
        )
        if not proj_evs and len(risk_sum) < 15 and not has_tech_anchor:
            continue

        topic_comp_txt = f"{e.get('component', '')} {e.get('topic', '')}".lower()
        body_txt = " ".join([
            topic_comp_txt,
            findings_txt,
            e.get("risk_summary", ""),
            " ".join(e.get("questions") or []),
        ]).lower()
        best_pillar = None
        best_score = 0
        for pillar in applicable_pillars:
            spec = _SEO_PILLAR_RULES[pillar]
            topic_hits = sum(1 for kw in spec["keywords"] if kw in topic_comp_txt)
            body_hits = sum(1 for kw in spec["keywords"] if kw in body_txt)
            if topic_hits >= 1 or body_hits >= 2:
                score = topic_hits * 3 + body_hits
                if score > best_score:
                    best_score = score
                    best_pillar = pillar
        if best_pillar:
            covered_set.add(best_pillar)
    covered_pillars: List[str] = [p for p in applicable_pillars if p in covered_set]
    missing_pillars = [p for p in applicable_pillars if p not in covered_pillars]

    summary = comps.get("summary", {})
    strong_sigs = set(comps.get("strong_signals", []))
    gaps: List[str] = []
    if plan_focus != "seo":
        # Check entrypoints
        if summary.get("entrypoints", 0) > 0 and "entrypoints" not in covered_buckets:
            gaps.append(f"{summary['entrypoints']} route entrypoints lack specific authorization/input validation research")

        # Check persistence / datastore scalability & performance
        if summary.get("persistence", 0) > 0 and "persistence" not in covered_buckets:
            gaps.append(f"{summary['persistence']} schema/migration files lack database performance, indexing, connection pool, or concurrency research")

        # Check external integrations
        if summary.get("external_integrations", 0) > 0 and "external_integrations" not in covered_buckets:
            gaps.append(f"{summary['external_integrations']} external integration files lack webhook signature, idempotency, or fallback research")

        # Check AI agent infrastructure
        if summary.get("ai_agent_infrastructure", 0) > 0 and "ai_agent_infrastructure" not in covered_buckets:
            gaps.append(f"{summary['ai_agent_infrastructure']} AI/agent files lack prompt injection / tool boundary research")

        # Check Infrastructure & CI/CD
        if summary.get("infrastructure_cicd", 0) > 0 and "infrastructure_cicd" not in covered_buckets:
            gaps.append(f"{summary['infrastructure_cicd']} infrastructure/CI files lack workflow injection, container, or cloud IAM/IMDSv2 research")

    # Check frontend UI & UX/performance (skip in security-only focus if zero frontend files or unrelated; include for all/frontend/release)
    if summary.get("frontend_ui", 0) > 0 and plan_focus != "security" and "frontend_ui" not in covered_buckets:
        gaps.append(f"{summary['frontend_ui']} frontend UI files lack SSR hydration, bundle performance, accessibility, or responsive UX research")

    # Check applicable SEO pillars individually instead of accepting one broad seo_surface entry
    for mp in missing_pillars:
        gaps.append(f"Public site missing SEO research pillar '{mp}': {_SEO_PILLAR_RULES[mp]['label']}")

    high_risk_words = ("auth", "security", "advisory", "cve", "payment", "webhook", "ssrf", "injection", "concurrency", "race")
    for e in entries:
        fresh_err = _entry_freshness_error(e, now_utc)
        if fresh_err:
            w = f"{e.get('id')} ({e.get('component')} / {e.get('topic')}) has freshness issue: {fresh_err}."
            if w not in quality_warnings:
                quality_warnings.append(w)
        invalid_urls = [
            str(s.get("url")) for s in (e.get("sources") or [])
            if isinstance(s, dict) and s.get("url") and not _is_valid_source_url(str(s.get("url")))
        ]
        if invalid_urls:
            quality_warnings.append(f"{e.get('id')} contains invalid source URL(s): {', '.join(invalid_urls)}.")
        if e.get("finding_status") == "verified-applicable" and len(e.get("sources", [])) < 2:
            txt = f"{e.get('component', '')} {e.get('topic', '')} {e.get('research_type', '')}".lower()
            if e.get("research_type") == "security-advisory" or any(w in txt for w in high_risk_words):
                quality_warnings.append(
                    f"{e.get('id')} ({e.get('component')} / {e.get('topic')}) cites only {len(e.get('sources', []))} source; corroborate security/reliability claims with >= 2 authoritative references."
                )

    complete = len(gaps) == 0
    return {
        "status": "COMPLETE" if complete else "GAPS_IDENTIFIED",
        "complete": complete,
        "researched_components_count": len(researched_components),
        "total_research_entries": len(entries),
        "seo_pillars": {
            "applicable": applicable_pillars,
            "covered": covered_pillars,
            "missing": missing_pillars,
        },
        "gaps": gaps,
        "quality_warnings": quality_warnings,
        "recommendation": "Ready to proceed to deterministic audit stage." if complete else "Spawn specialist follow-up research for identified gaps before finalizing audit.",
    }


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
