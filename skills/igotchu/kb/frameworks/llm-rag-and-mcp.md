# LLM, Agentic Tools, RAG & MCP Security Knowledge Pack

Applies when LLM SDKs, MCP servers (`mcp`, `@modelcontextprotocol/sdk`), or vector DBs (`pgvector`, `chroma`, `pinecone`, `qdrant`) are present (`AI-*`, `SEC-MT-001`, `SEC-DESER-001`).

## High-Signal Pitfalls
1. **MCP & Tool Excessive Agency (LLM06:2025 / Agentic ASI)**: Trace every `@mcp.tool`, `server.tool(...)`, and function-calling tool from model JSON arguments to shell (`exec`/`subprocess`), filesystem (`open`/`fs.write` without `.resolve().is_relative_to(BASE)`), or HTTP (SSRF). Enforce strict Zod/Pydantic schemas, read-only separation, and human approval for destructive mutations.
2. **RAG Indirect Prompt Injection & Tenant Leakage (LLM01 / LLM08)**: Isolate retrieved document chunks cleanly in user-role delimited blocks (never system prompts) and enforce authenticated server-side tenant/user ACL metadata filters on EVERY vector similarity query.
3. **Improper Output Handling (LLM05)**: Treat model text/JSON outputs as untrusted user input; reject flowing outputs into `eval`/`exec`, raw SQL (`$queryRawUnsafe`, string interpolation), shell commands, or unsanitized HTML (`dangerouslySetInnerHTML`, `innerHTML`).
4. **Bounded Agency & Consumption (LLM10)**: Enforce `maxSteps`/`max_iterations`/`recursion_limit`, `max_tokens`/`max_output_tokens`, timeouts, and spend/rate quotas on every multi-step agent loop so error retries cannot spin indefinitely.
5. **Model Supply Chain & Evals**: Require `weights_only=True` on `torch.load` (especially pinned `< 2.6`) or `safetensors`, avoid `pickle.loads`/`trust_remote_code=True`, and verify prompt/RAG regression eval suites exist alongside versioned prompts/models.
