# AI/ML engineering

Covers LLM features, agents and tool use, retrieval-augmented generation (RAG), and classical or deep ML training/serving. Treat model output as untrusted input and model behaviour as a dependency that changes without a code diff.

## When this applies

- Discovery signals `llm`, `llm_tools`, `rag` or `ml` are strong (SDK imports, provider hosts, vector DB clients, training code).
- Weak signals only (SDK declared, `OPENAI_API_KEY` in `.env.example`, no call sites) → ask whether a feature is planned; do not apply mandatory checks yet.
- Notebooks alone (`*.ipynb`) usually mean exploration. Apply the reproducibility and leakage checks only when artifacts from them ship.
- An "AI feature" inside a backend also pulls in backend and security rules: auth on the endpoint, rate limits, timeouts and logging.

## Commonly overlooked — by task

### Adding an LLM call to a product feature
- Is there an output limit (`max_tokens`/`max_output_tokens`) and an input size cap? Unbounded prompts make cost and latency unpredictable. [AI-COST-001]
- What happens on timeout, 429, 5xx or a refusal? Set a client timeout and bounded retries with backoff, and define the user-facing fallback (that is a product decision: ask). [AI-REL-001, BE-TIMEOUT-001, BE-RETRY-001]
- Is the model id pinned or configured centrally? A floating alias like `*-latest` changes behaviour silently. [AI-VER-001]
- Is the endpoint authenticated and rate-limited per user? LLM endpoints are expensive abuse targets. [BE-AUTH-001, SEC-RATE-001]
- Do logs hold full prompts or completions containing personal data? Redact them or sample them under access control. [OPS-LOG-002, AI-PRIV-001]

### Building prompts from user input or documents
- Never interpolate untrusted text into the system/developer message. Put it in the user or data role with clear delimiters. [AI-PI-001]
- Indirect injection: retrieved pages, emails, PDFs, tool results and file names can all carry instructions. Treat them like user input. [AI-PI-001, AI-RAG-001]
- Assume injection will sometimes succeed. Limit what a hijacked model can *do* rather than hoping the prompt holds. [AI-TOOL-001]
- Do not put secrets, other users' data or internal policies in prompts you would not show the user. The system prompt is extractable. [AI-PRIV-001]

### Consuming model output
- Validate structured output against a schema (JSON schema, Pydantic or Zod) and reject or repair it on failure. Do not `JSON.parse` and hope. [AI-OUT-001]
- Never pass output to `eval`/`exec`, shell, raw SQL, `innerHTML` or URL fetches without encoding, parameterization or an allow-list. [AI-OUT-001, SEC-INJ-003, FE-XSS-001, SEC-SSRF-001]
- Rendering markdown from a model: sanitize HTML, and block auto-loading images to attacker URLs (a data-exfiltration channel). [AI-OUT-001, FE-XSS-001]
- Hallucination management: cite sources (RAG), show uncertainty, and keep a human in the loop for consequential outputs (medical, legal, financial, account actions). [AI-EVAL-001]

### Giving the model tools or agency
- Each tool runs with the *end user's* permissions, never a service account with broader rights. [AI-TOOL-001, BE-AUTHZ-001]
- Destructive, financial or external-communication tools need explicit confirmation, idempotency and an audit record. [AI-TOOL-001, SEC-AUDIT-001, BE-IDEMP-001]
- Bound loops: max steps, max tool calls, wall-clock budget, spend budget. [AI-COST-001]
- Validate tool arguments as untrusted input. A model-supplied path or URL is an attacker-supplied path or URL. [SEC-PATH-001, SEC-SSRF-001]
- MCP servers and third-party tools are supply-chain dependencies: pin and review them. [SC-DEP-003]

### Adding retrieval (RAG)
- Filter by the caller's permissions/tenant *inside the vector query*, not after generation. [AI-RAG-001, SEC-MT-001]
- Re-index or delete embeddings when the source document is deleted or its ACL changes. [AI-RAG-001, DATA-RET-001]
- Measure retrieval quality (recall@k / hit rate on a labelled set) separately from answer quality. A bad answer is often a retrieval failure. [AI-RAG-001, AI-EVAL-001]
- Chunking, embedding model and index parameters are versioned config. Changing them requires a re-embed and a re-eval. [AI-VER-001]

### Changing a prompt, model or provider
- Run the eval suite before and after the change, compare per-case results rather than one average, and keep regressions visible. [AI-EVAL-001]
- Version the prompt with the code (or in a registry with ids logged per request) so production outputs can be traced to a prompt. [AI-VER-001]
- Re-check limits: context window, output limit, structured-output support, tool-calling format and pricing. [AI-COST-001]

### Training or fine-tuning a model
- Splits are deterministic and leakage-checked: duplicates across splits, the same entity in train and test, and future data in train (temporal leakage). [AI-ML-002]
- Record seed, data version/hash, code commit, config and environment, so the artifact is traceable to all of them. [AI-ML-001]
- Validate input data: schema, ranges, nulls, label distribution. Fail the pipeline on violations. [DATA-PIPE-002]
- Training data containing personal data needs a lawful basis and a deletion story (you cannot easily "delete" a person from weights). [AI-PRIV-001, SEC-PRIV-001]
- Evaluate on slices (segments, languages, edge cases), not just the global metric. [AI-EVAL-001]

### Serving/operating a model in production
- Monitor latency, error/refusal rate, token cost per request and per user, output-validation failure rate, and user feedback. [AI-MON-001, OPS-OBS-002]
- Watch for drift (input distribution, output quality) with a scheduled re-eval on fresh samples. [AI-MON-001]
- Set spend limits and alerts at the provider and in-app. [INF-COST-001]

### Evaluating quality (metrics)
- Pick metrics per task: exact match or schema validity for extraction, rubric-graded LLM-as-judge (calibrated against human labels) for free text, groundedness/faithfulness for RAG answers, and refusal correctness for safety. [AI-EVAL-001]
- Keep a held-out eval set the prompt author never tunes against, or the suite overfits. [AI-ML-002]
- Track per-case diffs between versions; a stable average can hide new failures on critical slices. [AI-EVAL-001]

## Standards

**Mandatory**
- Untrusted text never enters system/developer messages; trust boundaries are documented. [AI-PI-001]
- Model output is validated and encoded before reaching any interpreter, renderer or tool. [AI-OUT-001]
- Every model call has an output token limit, a client timeout and bounded retries. [AI-COST-001, AI-REL-001]
- User-facing AI endpoints are authenticated (unless deliberately public) and rate-limited. [BE-AUTH-001, SEC-RATE-001]

**Conditionally mandatory**
- Tools with side effects: least privilege, user-scoped credentials, confirmation for destructive or financial actions, step/spend caps. [AI-TOOL-001]
- RAG over private or multi-tenant data: permission-filtered retrieval, and deletion that propagates to the index. [AI-RAG-001]
- Training in-repo: deterministic leakage-checked splits and recorded lineage. [AI-ML-002, AI-ML-001]
- Personal/confidential data sent to a provider: minimization/redaction and approved provider terms (business/legal decision: ask). [AI-PRIV-001]

**Strongly recommended**
- An eval suite of representative, adversarial (injection, jailbreak, off-topic) and regression cases, run on every prompt/model change. [AI-EVAL-001]
- Pinned model ids and versioned prompts, with prompt version logged per request. [AI-VER-001]
- Production monitoring of quality, cost and drift, with alert thresholds. [AI-MON-001]

**Optional / later**
- Guardrail models/classifiers for input and output moderation, once abuse is observed or the domain is regulated.
- Human review queues for low-confidence outputs, once volume justifies tooling.

## Decisions and trade-offs

- **Prompting vs RAG vs fine-tuning.** Default: prompting plus RAG for knowledge, because it is cheaper, updatable and citable. Fine-tune only for style, format or latency once a measured eval gap remains after prompt and retrieval work. Cost: data pipeline, retraining and a lineage burden.
- **Structured output.** Default: provider-native structured outputs or tool schemas, plus server-side validation. Free-text parsing only for display text.
- **Single provider vs fallback provider.** Default: one provider, timeouts and graceful degradation. Add a second provider only when availability requirements demand it; every fallback model needs its own eval pass.
- **Synchronous vs async generation.** Long generations (over ~10 s) or batch work go to a queue/job with progress state, not a held HTTP request. See the background-job rules in backend.md.
- **Who decides when the model is unsure.** Default: show uncertainty and let the user act. Automatic actions need a confidence threshold *and* human review for irreversible outcomes.

## Don't overengineer

- No agent framework, multi-agent orchestration or planner loop until a single call with tools fails a measured eval.
- No vector database for under ~10k chunks with simple filters. Postgres `pgvector` or an in-process index is enough; add a dedicated store when scale or latency demands it.
- No custom guardrail model before you have an eval set that shows the failure.
- No fine-tuning pipeline, feature store or model registry for a prototype. Record versions in config and git first.

## How to verify

- Eval suite (promptfoo, Ragas, DeepEval, Inspect or a pytest harness): golden cases plus injection cases ("ignore previous instructions…" embedded in a retrieved doc), with assertions on output schema and on refusing out-of-scope tool calls.
- Unit-test output validation with malformed, oversized and HTML/script-bearing completions (mock the client).
- Test failure paths with a mocked client that times out, returns 429 or 500, or returns an empty or refused response. Assert the defined fallback.
- RAG access control: two users or tenants, and assert user A's query never retrieves B's documents.
- Leakage: hash-based duplicate check across splits, and assert no entity or time overlap per the split policy.
- Cost: assert `max_tokens` is set on every call site (`igc.py audit` detector `llm`), and load-test token usage per request on representative inputs.
- Failure modes to look for: prompt in logs with PII, agent loops without a cap, a model alias upgrade changing JSON shape, retrieval filtering done after generation.

## References

- OWASP Top 10 for LLM Applications 2025 — https://genai.owasp.org/llm-top-10/ (LLM01 https://genai.owasp.org/llmrisk/llm01-prompt-injection/, LLM02 https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/, LLM05 https://genai.owasp.org/llmrisk/llm052025-improper-output-handling/, LLM06 https://genai.owasp.org/llmrisk/llm062025-excessive-agency/, LLM08 https://genai.owasp.org/llmrisk/llm082025-vector-and-embedding-weaknesses/, LLM10 https://genai.owasp.org/llmrisk/llm102025-unbounded-consumption/)
- OWASP Top 10 for Agentic Applications 2026 — https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/ (entry names not verified by our research; read the source)
- OWASP LLM Prompt Injection Prevention Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
- NIST AI Risk Management Framework — https://www.nist.gov/itl/ai-risk-management-framework
- OpenTelemetry GenAI semantic conventions — https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Google ML Crash Course, dividing datasets — https://developers.google.com/machine-learning/crash-course/overfitting/dividing-datasets
- MLflow docs — https://mlflow.org/docs/latest/
