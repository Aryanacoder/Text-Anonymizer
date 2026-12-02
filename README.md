<p align="center">
  <img src="textanon/web/brand/logo.svg" width="76" alt="Text Anonymizer">
</p>

<h1 align="center">Text Anonymizer</h1>

<p align="center">
  Mask people, companies, addresses, phone numbers, e-mails and ages in documents
  (Japanese and English) <b>before</b> they go to an LLM, a search index or a partner.<br>
  You get a <b>masked PDF</b>, or <b>LLM-ready Markdown / JSON</b>. It runs on your own machine.
</p>

<p align="center">
  <a href="#use-it-from-an-ai-agent">Agents (MCP)</a> ·
  <a href="#http-api">HTTP API</a> ·
  <a href="#command-line">CLI</a> ·
  <a href="#bring-your-own-model">Ollama / vLLM / OpenAI-compatible / Claude</a> ·
  <a href="#build-your-own-version">Build your own version</a>
</p>

![Home screen](docs/screenshots/01-home.png)

<details><summary>日本語の画面</summary>

![ホーム画面](docs/screenshots/02-home-ja.png)

</details>

> Every document, name and number in this README and its screenshots is **made up**
> (`examples/make_samples.py`).

---

## Why anonymize text?

Organisations have years of reports, e-mails, tickets and letters that would make AI
assistants far more useful. Those documents are also full of customers' names, staff, phone
numbers and addresses.

- **Privacy law.** Personal information under Japan's APPI, the EU and UK GDPR, HIPAA and
  similar laws may only be used for the purpose it was collected for. Sending it to a
  third-party model, or putting it in a shared search index, can break that rule.
  Properly anonymized data can usually be reused.
- **Contracts and trust.** Reports and mails name customers and partners. Many contracts
  forbid passing that on, and customers expect you not to.
- **Models remember and repeat.** Text used for retrieval (RAG), fine-tuning or evaluation
  can come back word for word in an answer to someone who should not see it. Masking
  before indexing is cheaper than filtering every answer.
- **Least privilege.** Someone asking "why did the purifier's filter light stay red?" needs
  the finding and the fix. They don't need the customer's name or phone number.
- **Sharing.** Masked documents can go to vendors, students and benchmark sets without a
  legal review of every page.

Blacking out a PDF by hand is slow, and drawn rectangles often leave the text underneath.
This tool **removes** the text and image pixels under each box. It gives the same label to
the same name everywhere (`[PERSON 1]`, `[COMPANY 2]`), so the text still makes sense.
Then it reads the result again to check that nothing can still be found.

## What it does

| | |
|---|---|
| **Reads** | PDF (text or scanned), images (JPG / PNG / TIFF, multi-page), Word, Excel, PowerPoint, e-mail (`.msg`, `.eml`), text / CSV |
| **Finds** | people, companies and organisations, addresses, phone / fax, e-mail, ages, in Japanese and English, using patterns plus a language model. [Profiles](#build-your-own-version) add more: ships and hull numbers (`maritime`), patient IDs, project names… |
| **Keeps** | dates, model codes, values, roles ("manager", 担当者), your own organisation's name, anything on your keep-list |
| **Masks** | the PDF (text and image pixels are removed, then a label is drawn), and the file name itself |
| **Checks** | reads the masked PDF again, with OCR on scanned pages, and reports anything still readable |
| **Outputs** | masked **PDF**, **Markdown** (front matter + one section per page) and **JSON** (pages, RAG chunks, entity labels). The original names never appear in any output |
| **Runs as** | a review web app, an HTTP API, a CLI for whole folders, a Python library, and an **MCP server** for Claude Code, Claude Desktop, Cursor and other agents |

## Pipeline

```mermaid
flowchart LR
    A["Upload / folder / agent call<br/>PDF · scan · image · Word · Excel<br/>PowerPoint · .msg · .eml · text"] --> B["Convert to PDF<br/>(LibreOffice · PyMuPDF)"]
    B --> C{"Text layer?"}
    C -- yes --> D["Characters + boxes<br/>from the text layer"]
    C -- "scan / picture" --> E["OCR (RapidOCR, JA + EN)<br/>box per character"]
    D --> F["Find"]
    E --> F
    P["Profile<br/>general · maritime · yours"] -.-> F
    F --> F1["Patterns<br/>phone · e-mail · age · IDs<br/>株式会社 · Co., Ltd. · 殿/様"]
    F --> F2["Language model<br/>Ollama · vLLM · OpenAI-compatible · Claude"]
    F1 --> G["Keep-list<br/>dates · model codes · roles · own company"]
    F2 --> G
    G --> H["Same name → same label<br/>[PERSON 1] [COMPANY 2]"]
    H --> I["Redact the PDF<br/>text + image pixels removed<br/>metadata stripped"]
    H --> J["Mask the file name"]
    I --> K["Re-check<br/>read again + OCR"]
    K --> R{"Human review<br/>(optional)"}
    R -- "click / draw a box" --> H
    R --> O1["Masked PDF"]
    R --> O2["LLM-ready Markdown"]
    R --> O3["JSON: pages · chunks · labels"]
    O2 --> L["RAG index · fine-tuning · any LLM or agent"]
    O3 --> L
```

---

## The review app

People can check every page before anything is shared.

**1. Upload files or a whole folder.** Each file becomes a job, and several run side by side.

![Progress](docs/screenshots/03-progress.png)

**2. Review: original on the left, masked on the right.** Every name found is in the list on
the right. Switch one off and it stays readable everywhere. Click a box to unmask just
that spot.

![Side-by-side review](docs/screenshots/04-review-en.png)

Japanese works the same way, including 様/殿, 株式会社, 〒 addresses and 45歳:

![Japanese document](docs/screenshots/05-review-ja.png)

Scanned pages are read with OCR, which gives a box for each character. The re-check reads
the masked picture again.

![Scanned page](docs/screenshots/06-scan.png)

E-mails (`.msg` / `.eml`) are laid out as pages: the header, the body and the names of the
attachments.

![E-mail](docs/screenshots/07-mail.png)

**3. Missed something? Drag a box over it.** If the area has text, that text is masked on
every page. If it has none (a signature, a stamp, a photo), the area itself is blacked out,
and an optional small vision model labels it.

| Drag over a missed word… | …and it is masked everywhere |
|---|---|
| ![Drawing a box](docs/screenshots/08-draw-box.png) | ![Box added](docs/screenshots/08b-box-added.png) |

**4. See the text an AI would get.** The **Text (for AI)** tab shows the masked Markdown,
ready to copy.

![LLM-ready text](docs/screenshots/09-text-tab.png)

**5. Download** the masked PDF, Markdown or JSON. You can open the original, the masked
version, both side by side, the PDF or the text in separate windows, for example on a
second screen. Those windows update when you edit masks in the main one.

| Download | Open in another window |
|---|---|
| ![Download menu](docs/screenshots/10-download-menu.png) | ![Open menu](docs/screenshots/11-open-menu.png) |

![Viewer window](docs/screenshots/12-viewer.png)

It has day and night themes, a Japanese and an English UI, and a layout for phones:

| Night | Phone |
|---|---|
| ![Night theme](docs/screenshots/13-night.png) | ![Phone](docs/screenshots/14-mobile.png) |

---

## Install

```bash
git clone https://github.com/Aryanacoder/text-anonymizer.git
cd text-anonymizer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[all]"          # or: pip install -r requirements.txt
# for Word / Excel / PowerPoint files:
sudo apt install libreoffice-core libreoffice-writer libreoffice-calc libreoffice-impress
pytest -q                        # no model needed
textanon serve                   # http://127.0.0.1:8092
```

It needs Python 3.10+ and runs on Linux, macOS and Windows, on x86-64 and ARM64 (it was
built on an NVIDIA DGX Spark). OCR runs on the CPU.

To try it, run `python examples/make_samples.py` and upload the files in `examples/samples/`.

## Bring your own model

Patterns alone already catch phone numbers, e-mails, ages, honorifics (様/殿/さん) and legal
forms (株式会社, Co., Ltd.). A language model finds the rest: which word is a person, a
company or a place. Choose the model with environment variables:

| You have | Settings |
|---|---|
| **Ollama** (default) | `ollama pull qwen2.5:14b`, nothing else to set (`http://127.0.0.1:11434/v1`) |
| **vLLM / llama.cpp / LM Studio / TGI** | `TEXTANON_LLM_URL=http://127.0.0.1:8000/v1` `TEXTANON_LLM_MODEL=Qwen/Qwen2.5-14B-Instruct` |
| **Any OpenAI-compatible API** | `TEXTANON_LLM_URL=https://…/v1` `TEXTANON_LLM_MODEL=…` `TEXTANON_LLM_API_KEY=…` |
| **Claude** (Anthropic API) | `pip install -e ".[claude]"` `TEXTANON_LLM_PROVIDER=anthropic` `TEXTANON_LLM_API_KEY=sk-ant-…` (the model defaults to `claude-opus-5-5`; set `TEXTANON_LLM_MODEL` to change it) |
| **No model** | `TEXTANON_LLM_PROVIDER=none` (patterns only) |

```bash
textanon check        # shows the model and profile in use, and makes one test call
```

> **Where do your documents go?** The text of each document is sent to the model you
> configure. For confidential files, use a model on your own machine or network (Ollama,
> vLLM), because a cloud API sees the original text. The agent integrations below only
> ever see the **masked** result.

A 7–14B instruction model is enough. Qwen2.5-14B-Instruct finds Japanese and English names
well.

---

## Use it from an AI agent

### MCP (Claude Code, Claude Desktop, Cursor, any MCP client)

```bash
claude mcp add textanon -- textanon mcp
```

or in an MCP config file:

```json
{
  "mcpServers": {
    "textanon": {
      "command": "textanon",
      "args": ["mcp"],
      "env": { "TEXTANON_LLM_URL": "http://127.0.0.1:11434/v1", "TEXTANON_LLM_MODEL": "qwen2.5:14b" }
    }
  }
}
```

| Tool | What it does |
|---|---|
| `anonymize_text(text)` | returns the text with names replaced by labels, and which labels were used |
| `anonymize_file(path, output_dir?, formats?)` | masks a file on the machine and returns the masked Markdown; with `output_dir` it also writes the PDF / MD / JSON there |
| `supported_formats()` | lists the file types it can read |

Masking runs inside the MCP server, and the agent reads only the masked result. You can let
an agent work through confidential folders without it ever seeing the names. For example:

> *Use textanon to anonymize every PDF in ~/tickets/2025, then summarize the most common
> complaints.*

There are more patterns for agents in [docs/AGENTS.md](docs/AGENTS.md).

### HTTP API

```bash
textanon serve --port 8092                 # review app + API; docs at /api/docs
export TEXTANON_API_TOKEN=change-me        # optional: require "Authorization: Bearer …"
```

One call per document:

```bash
# JSON: masked Markdown, page texts, RAG chunks, entity labels
curl -s -H "Authorization: Bearer $TEXTANON_API_TOKEN" \
     -F "file=@report.pdf" -F "format=json" http://127.0.0.1:8092/api/anonymize

# Markdown only
curl -s -F "file=@mail.msg" -F "format=md" http://127.0.0.1:8092/api/anonymize -o mail_masked.md

# the masked PDF
curl -s -F "file=@scan.tif" -F "format=pdf" http://127.0.0.1:8092/api/anonymize -o scan_masked.pdf

# plain text, e.g. a prompt before it goes to a cloud model
curl -s -H "Content-Type: application/json" \
     -d '{"text": "Dr. John Smith of Example Trading Co., Ltd. called 090-1234-5678"}' \
     http://127.0.0.1:8092/api/anonymize/text
# {"masked": "Dr. [PERSON 1] of [COMPANY 1] called [PHONE 1]", "entities": [...], "stats": {...}}
```

The JSON response looks like this:

```jsonc
{
  "masked_name": "support_case_[PERSON 1]_[COMPANY 1].pdf",
  "document": "support_case_[PERSON 1]_[COMPANY 1].pdf",
  "markdown": "---\nsource: …\n---\n# …\n## Page 1\n…",
  "pages":    [{"page": 1, "text": "Customer: Ms. [PERSON 1] ([AGE 1]) …", "source": "text"}],
  "chunks":   [{"id": 1, "page": 1, "text": "…"}],          // ~1200 characters, paragraph-aligned
  "entities": [{"label": "PERSON 1", "type": "person", "occurrences": 4}, …],   // never the original text
  "stats":    {"person": 5, "company": 2, "phone": 2, …},
  "check":    {"still_readable": 0}
}
```

The full OpenAPI schema is at `/api/docs`, so anything that reads OpenAPI (LangChain,
LlamaIndex, n8n, Dify…) can use the API as a tool.

![API docs](docs/screenshots/15-api-docs.png)

### Python

```python
from textanon import pipeline

r = pipeline.anonymize_file("report.pdf", out_dir="masked/", formats=("pdf", "md", "json"))
print(r["masked_name"], r["stats"], r["leaks"])
print(r["markdown"][:500])

pipeline.anonymize_text("山田太郎様（45歳）、サンプル商事株式会社")["masked"]
# '[PERSON 1]様（[AGE 1]）、[COMPANY 1]'
```

### Command line

```bash
textanon mask report.pdf mail.msg -o masked/                     # → masked/<masked name>.pdf + .md
textanon mask "Confidential/" -o "Confidential masked/" -j 8 --format pdf,md,json
textanon text "Dr. John Smith, Example Trading Co., Ltd."        # → Dr. [PERSON 1], [COMPANY 1]
echo "…" | textanon text --json
```

- A folder is mirrored: `OUT/<same sub-folders>/<masked file name>.pdf|.md|.json`.
- Long batches resume where they stopped, and one bad file never stops the run. The list of
  finished files is kept in a manifest **outside** the output folder, because it contains
  the original file names.
- Office lock files (`~$…`) and macOS `._` files are skipped.
- Progress (files per hour, ETA) is written to stderr.
- If a reader crashes on a damaged file (the worker process dies), only that file is marked as
  failed; the batch goes on. `-j N` files run in parallel; `deploy/batch.sh` also gives each
  OCR a fair share of the CPU (`TEXTANON_OCR_THREADS` = cores / N).

`deploy/batch.sh` runs a batch in the background with a line cache
(`TEXTANON_LLM_CACHE`). Mail threads repeat the same quotes and signatures, and text the
model has already read is not sent again.

**Check a sample before you trust a batch.** A *review round* puts files into the review app,
where people look at each one next to its original and give a verdict: **OK**, **missed
something** or **too much hidden**, with a note:

```bash
textanon review-set "Round 1" --from-manifest batch.jsonl --sample 250   # 250 of a batch, spread over folders and file types
textanon review-set "Round 1" some/folder/ --owner @admins               # or given files
```

The round's page shows how many files are checked and what was found, and downloads the
verdicts as a CSV. It is visible to the admins (`TEXTANON_ADMINS`).

---

## Build your own version

Text Anonymizer is meant to be built on. Without changing its code you can give it:

- **your documents' vocabulary**, with a *profile* (`TEXTANON_PROFILE`): your own company stays
  visible, your ID formats are found by pattern, your own types (patient IDs, project
  names, ships…) are found by the model and get their own labels and chips;
- **your look**, with a *brand* (`TEXTANON_BRAND_DIR`): name, logo, colours, texts and
  default language.

```bash
PYTHONPATH=examples/acme TEXTANON_PROFILE=acme_profile TEXTANON_BRAND_DIR=examples/acme/brand textanon serve
```

![A custom brand](docs/screenshots/16-custom-brand.png)

A `maritime` profile is included as an example of an industry pack. It adds ships, hull
numbers, IMO numbers and shipyards, and keeps classification societies visible:

![Maritime profile](docs/screenshots/17-maritime.png)

The guide is in **[docs/BUILD-YOUR-OWN.md](docs/BUILD-YOUR-OWN.md)**.

> **Commercial use?** It's allowed. Show your users the line *"Built on Text Anonymizer by
> Aryanacoder"* with a link to this repository; the app's footer does this for you. See
> [License](#license).

---

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `TEXTANON_LLM_PROVIDER` | `openai` | `openai` (any OpenAI-compatible server), `anthropic`, `none` |
| `TEXTANON_LLM_URL` | `http://127.0.0.1:11434/v1` | OpenAI-compatible base URL |
| `TEXTANON_LLM_MODEL` | `qwen2.5:14b` / `claude-opus-5-5` | model name |
| `TEXTANON_LLM_API_KEY` | – | API key, if the endpoint needs one |
| `TEXTANON_LLM_WINDOW` | `1800` | characters per model call (overlapping windows) |
| `TEXTANON_LLM_WORKERS` | `6` | model calls in parallel per document |
| `TEXTANON_LLM_CACHE` | – | SQLite file that remembers what the model found per line |
| `TEXTANON_PROFILE` | `general` | `general`, `maritime`, or your module, comma-separated |
| `TEXTANON_CONTEXT` | from the profile | one line about your documents, for the model |
| `TEXTANON_OWNER` | – | your own organisation, which stays visible: `Acme: Acme Corporation, ACME` |
| `TEXTANON_KEEP` | – | more words that must stay visible, comma-separated |
| `TEXTANON_BRAND_DIR` | – | your brand folder (brand.json, logo, brand.css) |
| `TEXTANON_OCR_ALL` | `1` | also OCR digital pages (logos, stamps, pasted pictures) |
| `TEXTANON_VLM_URL` / `TEXTANON_VLM_MODEL` | – | optional small vision model that labels drawn areas |
| `TEXTANON_API_TOKEN` | – | require `Authorization: Bearer …` on `/api/anonymize*` |
| `TEXTANON_AUTH` | – | `accounts`: people sign up once and sign in; each sees only their own files |
| `TEXTANON_SIGNUP` / `TEXTANON_SIGNUP_DOMAINS` | `open` / – | `off` closes sign-up; or only these e-mail domains |
| `TEXTANON_ADMINS` | – | e-mails of the admins (they see the review rounds) |
| `TEXTANON_AUTH_PROVIDERS` | – | your module(s) for "sign in with your company account" |
| `TEXTANON_DATA` | `~/.textanon` | where `accounts.sqlite` is kept |
| `TEXTANON_JOB_WORKERS` | `2` | files the review app processes at the same time (the rest wait in line) |
| `TEXTANON_OCR_THREADS` | all cores | CPU threads per OCR |
| `TEXTANON_JOBS` | `~/.textanon/jobs` | where the review app keeps uploads (deleted after `TEXTANON_KEEP_DAYS`, default 14) |
| `TEXTANON_MAX_MB` | `200` | largest upload |
| `TEXTANON_HOST` / `TEXTANON_PORT` | `127.0.0.1` / `8092` | where `textanon serve` listens |

## Running it for a team

```bash
cp .env.example .env               # TEXTANON_* settings (model, profile, brand, token)
deploy/run.sh                      # start in the background → 127.0.0.1:8092, log in logs/app.log
deploy/install_autostart.sh        # or a systemd user service: starts at boot, restarts on crash
deploy/batch.sh "/data/in" "/data/out" mybatch     # a big folder in the background (resumes)
```

**Accounts.** With `TEXTANON_AUTH=accounts` everyone signs up once (name, e-mail,
password) and then signs in. Each person sees only the files they uploaded. Passwords are
stored as scrypt hashes, sessions as hashes of a random cookie; a state change must carry the
app's own header, so another site cannot make one; repeated wrong passwords lock the account
for 5 minutes. `TEXTANON_SIGNUP_DOMAINS=acme.com` keeps sign-up to your company's addresses.

**Sign in with an account you already have.** A *provider* is a small module that asks your
existing system who someone is: a portal, an intranet, an identity service. Its users can
then sign in with that account, or are signed in at once when their browser is signed in
there already. See the docstring of `textanon/accounts.py`; set
`TEXTANON_AUTH_PROVIDERS=your.module`.

The app listens on `127.0.0.1`. For a team, put a reverse proxy with HTTPS in front of it
(Caddy, nginx, Traefik). Without `TEXTANON_AUTH`, the app has no sign-in of its own: the
proxy then does it and can pass the user name in a header (`TEXTANON_USER_HEADER`, default
`X-Forwarded-User`), so each upload records who sent it.

## How the masking works

1. **Read.** Each file becomes a PDF. Every character gets a box in PDF points, from the
   text layer or from OCR (RapidOCR, Japanese and English, per-character boxes).
2. **Find.** Patterns run first. Then the model reads the text in overlapping windows, with
   the file name as context, and returns JSON. A keep-list removes dates, codes, roles and
   your own organisation. Short forms are added under the same label ("Example Trading" for
   "Example Trading Co., Ltd.", "Hartley" for "Daniel Hartley" when the text says "Mr.
   Hartley"). Japanese full names are completed from family names (森田 → 森田 花子).
3. **Label.** Matching ignores full-width/half-width, case and spaces, and allows one typo
   in long names. The same name always gets the same label.
4. **Redact.** PyMuPDF redaction removes the text **and** the image pixels under each box,
   then prints the label. Metadata, annotations and attachments are removed.
5. **Check.** The masked PDF is read again (scanned pages with OCR), and any name that is
   still readable is reported.
6. **Export.** Markdown and JSON are made from the masked page text. A character counts as
   masked when its box is under a redaction, and a final text pass replaces any name left.

No automatic tool finds everything. Use the review app, or at least spot-check the output,
before you publish anything.

## Project layout

| Path | What it does |
|---|---|
| `textanon/doc.py` | any supported file → PDF |
| `textanon/layout.py` | page text with a box per character (text layer + OCR) |
| `textanon/profiles.py` | `general` and `maritime` profiles, and the loader for your own |
| `textanon/detect.py` | patterns, model reading, keep-list, short forms |
| `textanon/llm.py` | model providers: OpenAI-compatible (Ollama, vLLM, …) and Anthropic |
| `textanon/mask.py` | labels, finding every occurrence, redaction, re-check |
| `textanon/export.py` | masked Markdown / JSON / chunks |
| `textanon/pipeline.py` | one file in → masked PDF / MD / JSON out |
| `textanon/jobs.py` | review-app jobs and edits |
| `textanon/server.py` | HTTP API, brand overlay, review app (`textanon/web/`) |
| `textanon/cli.py` | `textanon mask / text / serve / mcp / check` |
| `textanon/mcp_server.py` | MCP server for agents |
| `deploy/` | systemd unit, start scripts, background batch |
| `examples/` | invented sample documents, API clients, the Acme profile + brand |

## License

The **Text Anonymizer License**: the MIT license, plus an attribution requirement for
commercial use. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

- **Personal, research and internal use:** free. Keep the license file with the code.
- **Commercial use** (a product, a hosted or SaaS service, a rebranded version, or paid work
  for others): also free, as long as your users can see
  **"Built on Text Anonymizer by Aryanacoder"** with a link to
  https://github.com/Aryanacoder/text-anonymizer. The app's footer shows this line already.

Built something with it? Open an issue or a pull request and say hello.
