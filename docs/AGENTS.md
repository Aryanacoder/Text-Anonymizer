# Using Text Anonymizer from AI agents

The rule is simple: **mask first, then let the model read.** The masking runs on your
machine with a model you choose. Agents, cloud LLMs and search indexes only ever get the
masked text.

```mermaid
flowchart LR
    D["Confidential files"] --> N["textanon<br/>(MCP · HTTP · CLI · Python)<br/>local model"]
    N --> M["Masked Markdown / JSON / PDF"]
    M --> A["Agent / cloud LLM"]
    M --> V["Vector index (RAG)"]
    M --> T["Fine-tuning / eval sets"]
```

## 1. MCP server (Claude Code, Claude Desktop, Cursor, Windsurf, Cline, …)

```bash
pip install -e ".[mcp]"
claude mcp add textanon -- textanon mcp
# with settings:
claude mcp add textanon -e TEXTANON_LLM_URL=http://127.0.0.1:11434/v1 -e TEXTANON_LLM_MODEL=qwen2.5:14b -- textanon mcp
```

Claude Desktop / Cursor (`claude_desktop_config.json`, `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "textanon": {
      "command": "/path/to/.venv/bin/textanon",
      "args": ["mcp"],
      "env": {
        "TEXTANON_LLM_URL": "http://127.0.0.1:11434/v1",
        "TEXTANON_LLM_MODEL": "qwen2.5:14b"
      }
    }
  }
}
```

Tools:

| Tool | Input | Returns |
|---|---|---|
| `anonymize_text` | `text`, `use_llm=true` | `{masked, entities, stats}` |
| `anonymize_file` | `path`, `output_dir=""`, `formats=["pdf","md"]`, `use_llm=true` | `{masked_name, pages, stats, still_readable, markdown, files}` |
| `supported_formats` | – | extensions, outputs, the model in use |

`entities` gives labels, types and counts (`{"label": "PERSON 1", "type": "person",
"occurrences": 3}`). It **never** gives the original text, so the agent cannot un-mask by
accident.

Prompts that work well:

- *"Before you read any file in ./customer-mails, run it through textanon.anonymize_file and
  work only with the masked Markdown."*
- *"Anonymize ~/reports/*.pdf to ~/reports-masked with formats pdf and md, then list which
  failure causes come up most often."*
- *"Mask this text with textanon before you paste it into the ticket: …"*

To make it a standing rule for Claude Code, put this in the project's `CLAUDE.md`:

```markdown
Documents under ./confidential contain personal and customer data.
Never read them directly. Use the textanon MCP tool `anonymize_file` and work with its
masked Markdown only.
```

## 2. HTTP API (any language, any agent framework)

```bash
TEXTANON_API_TOKEN=change-me textanon serve --host 0.0.0.0 --port 8092
```

| Endpoint | Body | Returns |
|---|---|---|
| `POST /api/anonymize` | multipart `file`, `format` = `json` / `md` / `pdf`, `use_llm` | JSON (see README), Markdown or PDF |
| `POST /api/anonymize/text` | `{"text": "...", "use_llm": true}` | `{masked, entities, stats}` |
| `GET /api/health` | – | version and the model in use |
| `GET /api/formats` | – | supported extensions, size limit |
| `GET /api/docs` | – | OpenAPI / Swagger UI |

The OpenAPI schema at `/api/openapi.json` can be loaded as a tool by LangChain
(`OpenAPIToolkit`), LlamaIndex, Semantic Kernel, n8n, Dify, Flowise and OpenAI-style function
calling. Examples: [`examples/client.py`](../examples/client.py) and
[`examples/curl.sh`](../examples/curl.sh).

### As a tool for a Claude agent (Anthropic SDK)

```python
import anthropic, httpx

client = anthropic.Anthropic()
tools = [{
    "name": "anonymize_text",
    "description": "Mask names of people, companies, addresses, phone numbers, e-mails and ages. "
                   "Call it on any customer text before quoting or storing it.",
    "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
}]

def run_tool(name, args):
    r = httpx.post("http://127.0.0.1:8092/api/anonymize/text", json={"text": args["text"]},
                   headers={"Authorization": "Bearer change-me"}, timeout=300)
    return r.json()["masked"]
```

## 3. RAG pipelines

Use `format=json`. `chunks` are about 1200 characters, aligned to paragraphs, and each one
carries its page number. Index `chunks[].text` and store `document` and `page` as metadata.
The labels stay the same within a document, so "[PERSON 1] reported … [PERSON 1] confirmed"
still reads correctly.

```python
import httpx
r = httpx.post("http://127.0.0.1:8092/api/anonymize",
               files={"file": open("report.pdf", "rb")}, data={"format": "json"}, timeout=600).json()
docs = [{"text": c["text"], "meta": {"doc": r["document"], "page": c["page"]}} for c in r["chunks"]]
```

## 4. Batches

```bash
textanon mask /data/confidential -o /data/confidential-masked -j 8 --format pdf,md,json
```

It mirrors the folder tree and masks file names. It resumes after a stop, and one bad file
doesn't stop the run. The resume manifest lists the original paths, so it is kept outside
the output folder.

## Choosing the model

| | Privacy | Quality | Notes |
|---|---|---|---|
| Ollama / vLLM, local 7–14B | documents stay on the machine | good (Qwen2.5-14B recommended for JA + EN) | the default |
| OpenAI-compatible cloud | the provider sees the original text | depends on the model | `TEXTANON_LLM_URL`, `TEXTANON_LLM_API_KEY` |
| Claude (`TEXTANON_LLM_PROVIDER=anthropic`) | Anthropic sees the original text | very good | `pip install -e ".[claude]"` |
| none | nothing leaves the process | patterns only | `TEXTANON_LLM_PROVIDER=none` |
