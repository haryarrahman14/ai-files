# AI Files

**A customer-service chatbot that answers only from the documents you upload, and says so when they don't cover the question.**

```mermaid
flowchart LR
    B["Browser"] --> W["Web app<br/>TanStack Start · :3007"]
    W -->|"REST + SSE"| A["API<br/>FastAPI · :8000"]
    A --> PG[("Postgres + pgvector<br/>:5434")]
    A --> D[("Upload folder<br/>random file names")]
    A -->|"chat · guard · rewrite<br/>(LangChain)"| C["Chat model server<br/>OpenAI-compatible"]
    A -->|"embeddings<br/>(LangChain)"| E["Embedding server<br/>bge-m3"]
    A -.->|"one process per file"| P["Parser<br/>pypdf · python-docx · openpyxl · RapidOCR"]
    A -.->|"traces · scores<br/>(optional)"| L["Langfuse<br/>self-hosted · :3100"]
```

The question-answering side is built on **LangChain** (the model clients and the retriever interface) and
**LangGraph** (the ask flow as a small explicit graph), and traced with self-hosted **Langfuse**. Upload
validation, parsing, chunking, the guard's logic and the indexing queue stay our own code.

| | |
|---|---|
| Documents | PDF, Word (.docx), Excel (.xlsx), PNG / JPEG / WebP (read with OCR), up to 20 MB |
| Answers | Streamed, with the source documents shown under each answer |
| Outside the documents | A fixed "not found" reply; the model is not called |
| Tests | 170 backend, 50 frontend, 13 red-team cases against the real model |

## Run it

```bash
make db       # Postgres with pgvector on 127.0.0.1:5434
make langfuse # optional: Langfuse on 127.0.0.1:3100 for tracing (copy .env.example to .env first)
make migrate  # create or update the tables (Alembic)
make api     # API on 127.0.0.1:8000 (copy apps/api/.env.example to apps/api/.env first)
make web     # web app on localhost:3007 (Node 24: run `nvm use` in apps/web)
make test    # both test suites
```

The defaults in `.env.example` run everything locally with Ollama (`ollama pull gemma3:12b` and `ollama pull bge-m3`).

## Infrastructure

| Piece | What runs it | Port | Holds |
|---|---|---|---|
| Web app | TanStack Start (Vite+), React 19, Tailwind | 3007 | Nothing; it only talks to the API |
| API | FastAPI on uvicorn, Python 3.13 | 8000 | In-memory rate-limit counters |
| Database | Postgres 17 + pgvector (`docker-compose.yml`) | 5434 | Sources, chunks with vectors, rooms, messages |
| Upload folder | Local disk (`UPLOAD_DIR`) | — | The original files, under random names |
| Parser | A child process per file, started by the API | — | Nothing; killed after 120 s |
| Chat model | Any OpenAI-compatible server (`LLM_BASE_URL`) | — | — |
| Embedding model | Same server, or its own (`EMBED_BASE_URL`) | — | — |
| Langfuse (optional) | `docker compose --profile langfuse` (web, worker, Postgres, ClickHouse, Redis, MinIO) | 3100 | Traces, scores, datasets |

Tables are created and changed by Alembic migrations in `apps/api/migrations` (`make migrate`); the API never creates them itself.

### Which model does what

| Role | Setting | Used | Example |
|---|---|---|---|
| Chat | `LLM_MODEL` | Every grounded answer | `gpt-6-luna` |
| Chat fallback | `LLM_FALLBACK_MODEL` | When the chat model fails before its first token | `claude-haiku-5-5` |
| Upload guard | `GUARD_MODEL` | One yes/no question per chunk at upload | `claude-haiku-5-5` |
| Follow-up rewrite | `GUARD_MODEL` (the small model) | Once per question in a room that already has history | `claude-haiku-5-5` |
| Embeddings | `EMBED_MODEL` | Every chunk at upload (file name + chunk text), every question | `bge-m3` (1024 dimensions) |

All of them go through LangChain's OpenAI integration (`ChatOpenAI`, `OpenAIEmbeddings`) in `app/platform/llm.py`. Chat, fallback, guard and rewrite share `LLM_BASE_URL`. An answer that has already started streaming is never restarted on the fallback, because the reader would see it twice.

## Flow 1: uploading a document

```mermaid
sequenceDiagram
    participant W as Web
    participant A as API
    participant D as Disk
    participant P as Parser process
    participant G as Guard model
    participant E as Embedding model
    participant DB as Postgres

    W->>A: POST /sources (file)
    A->>A: validate by content
    alt rejected
        A-->>W: 422 with the reason
    else same file already stored
        A-->>W: 409
    else accepted
        A->>D: save under a random name
        A->>DB: source row, status "indexing"
        A-->>W: 201
        Note over A: the row is the job; a worker claims it after the response
        A->>P: extract text (timeout 120 s)
        P-->>A: pages of text
        A->>A: split into chunks
        A->>G: is this chunk an instruction for an AI?
        G-->>A: YA / TIDAK per chunk
        A->>E: embed the chunks that passed
        A->>DB: chunks + vectors, status "indexed"
    end
    W->>A: GET /sources (polls while "indexing")
```

**Validation** reads the bytes, never the browser's content type:

| Check | Refuses |
|---|---|
| Extension is on the allowlist | `.exe`, `.svg`, `.html`, `.docm`, `.zip`, no extension |
| Content matches the extension | An executable renamed to `.pdf`, a PNG named `.pdf` |
| Size and unpacked size | Files over 20 MB, zip bombs inside `.docx` / `.xlsx` |
| No `vbaProject.bin` inside | Office files that carry macros |
| Pixel count | Images over 50 megapixels |

**After validation:**

- Images are re-encoded before they are stored, so nothing hidden after the picture survives.
- The stored file name is random. The original name is kept only as a label.
- Parsing runs in its own process, at most two at a time. A file that hangs or crashes the parser only fails that one upload.
- Chunks are at most 1,000 characters and never span two pages. Headings (`# `), paragraphs and table rows stay whole when they fit; every chunk carries its section heading, a split table repeats its header row, and only a paragraph too long for one chunk is cut between words, with 200 characters of overlap.
- A chunk passes the guard only on a clear "no". Anything else, including an empty or rambling verdict, quarantines it. If the guard model is down, the attempt fails; unchecked text is never indexed.
- Indexing is a queue in the `sources` table: a row in `indexing` is a job, claimed with `FOR UPDATE SKIP LOCKED`. A model-server error is retried (3 attempts in all), an unreadable file fails at once, and a sweep every 30 s picks up sources left behind by a restart.
- A source ends as `indexed` (with a count of stored and quarantined chunks) or `failed` (with a short reason). `POST /sources/{id}/reindex` indexes it again, e.g. after the embedding model changes.
- Every attempt is a row in `index_attempts`: its stage (extract, chunk, guard, embed, save), milliseconds per stage, outcome (`running`, `succeeded`, `retrying`, `failed`) and error. Each stage change commits on its own, so the Queue page shows where a job is.

## Flow 2: asking a question

The ask flow is a LangGraph graph (`app/features/chat/graph.py`):

```mermaid
flowchart LR
    S((start)) -->|"room has history"| RW["rewrite<br/>follow-up → standalone question"]
    S -->|"first question"| RT["retrieve<br/>ChunkRetriever (hybrid search)"]
    RW --> RT
    RT -->|"nothing relevant"| NF["not_found<br/>fixed reply, no model call"]
    RT -->|"chunks found"| AN["answer<br/>chat model, streamed"]
    NF --> E((end))
    AN --> E
```

| Step | Does | Model call |
|---|---|---|
| `rewrite` | Turns "kalau yang itu berapa lama?" into a question that stands on its own, using the last six messages. Used for retrieval only; the answer still sees the customer's own words. A blank reply keeps the question as asked | Small model, temperature 0. Skipped for the first question of a room |
| `retrieve` | Our hybrid search, called through a LangChain `BaseRetriever` | Embeds the question |
| `not_found` | The fixed "not found" reply | None |
| `answer` | System prompt + history + `<documents>` block + question; tokens are handed out through LangGraph's stream writer as they arrive | Chat model (fallback before the first token) |

```mermaid
sequenceDiagram
    participant W as Web
    participant A as API
    participant G as Ask graph
    participant DB as Postgres
    participant M as Models

    W->>A: POST /rooms/{id}/messages
    A->>A: rate limit, length check
    A->>G: run (history, room's collection, trace callbacks)
    opt room has history
        G->>M: rewrite the follow-up
    end
    G->>M: embed the question
    G->>DB: vector top 20 + keyword top 20 (+ collection filter)
    G-->>A: retrieve finished: the chunks
    Note over A: an HTTP status can only be chosen before streaming: up to here a failure is a 503, nothing saved
    A->>DB: save the user message
    alt nothing relevant
        G-->>W: event: token (the fixed reply)
    else chunks found
        G->>M: system prompt + history + documents block + question
        M-->>G: tokens
        G-->>W: event: token (one per token)
    end
    A->>DB: save the answer with its citations and trace id
    A-->>W: event: done {id, grounded, citations}
```

**Retrieval** runs two searches in Postgres and merges them:

| Search | Finds | Index |
|---|---|---|
| Vector (cosine similarity) | Questions phrased differently from the document | HNSW |
| Keyword (`tsvector`, configs `simple` + `indonesian`, any word of the question) | Exact names, codes, order numbers, other forms of a word | GIN |

1. **Answerable?** Yes when the nearest chunk is at least `RELEVANCE_MIN` similar to the question, or when one chunk contains every word of the question (how a bare code or product name is found). Otherwise the "not found" reply is sent and the model is not called.
2. **Order.** The top 20 of each search are merged with reciprocal rank fusion.
3. **Keep.** A chunk stays when it is that similar itself or is one of the five best keyword matches; a table row is often far from the question as a vector, and its exact words are what find it. At most 5 go to the model.
4. **Collection.** When the room has a collection filter, both searches only look at sources with that label.

The search is our own SQL (`search` in `app/features/chat/retrieval.py`); `ChunkRetriever` wraps it as a LangChain retriever so the graph calls it like any other and the trace shows each chunk's id, file, page, fused (`rrf`) score and similarity. LangChain's `PGVectorStore` was measured against it and not adopted (Experiment 2).

`RELEVANCE_MIN` is 0.47, measured for bge-m3: every answerable question in the eval set had a chunk at 0.49 or above, every off-topic one stayed at 0.46 or below. The gap is thin, so re-measure it on your own documents and whenever the embedding model changes.

**Measured** with `tools/eval_retrieval.py` (41 questions and 10 off-topic ones over seven documents of a made-up shop):

| Pipeline | Found in top 5 | At rank 1 | Off-topic kept out | Median search |
|---|---|---|---|---|
| Fixed-size chunks, all-words keyword search, similarity threshold | 33/41 | 31/41 | 10/10 | 28 ms |
| Structure-aware chunks, any-word keyword search, `bge-reranker-v2-m3` (int8, CPU) as the judge at 0.5 | 29/41 | 29/41 | 10/10 | 5.2 s |
| **Structure-aware chunks, any-word keyword search, the rule above (current)** | **41/41** | **33/41** | **10/10** | **30 ms** |
| The same, after the move to LangChain + LangGraph (measured before and after, 2026-11-25) | 41/41 → 41/41 | 33/41 → 33/41 | 10/10 → 10/10 | 42 → 50 ms |

The reranker was dropped: on CPU it added five seconds per question, its score could not separate right chunks (as low as 0.001) from off-topic ones (up to 0.04), and the right chunk was already in the first four candidates for every question. Worth measuring again on a much larger corpus or with a full-precision model on a GPU.

**The prompt** is always the same shape:

1. One fixed system prompt. Nothing from users or documents is ever added to it.
2. The last six messages of the room.
3. One `<documents>` block with the retrieved text, then the question.

Angle brackets in document text, file names, history and the question are replaced, so none of them can close or reopen the block. Links in document text are replaced with `[tautan]`, so the model cannot repeat a URL it never saw.

**The response** is a server-sent-event stream: `event: token` with a JSON string per token, then one `event: done`. Citations come from what retrieval found, never from what the model wrote.

## API

| Method | Path | Does |
|---|---|---|
| `GET` | `/health` | Liveness |
| `POST` | `/sources` | Upload one file (multipart field `file`, optional field `collection`) |
| `GET` | `/sources` | List sources with status, chunk and quarantine counts |
| `GET` | `/sources/{id}` | One source |
| `PATCH` | `/sources/{id}` | Set or clear its collection (`{collection}`, at most 40 characters, `null` clears) |
| `GET` | `/sources/{id}/chunks` | Its extracted chunks, in order |
| `GET` | `/sources/{id}/file` | The stored original: PDF and images inline in a sandbox, Word and Excel (or `?download=1`) as a download |
| `GET` | `/sources/{id}/preview` | Word and Excel as a plain HTML page (escaped text, at most 500 rows a sheet), built in a child process and served in a sandbox |
| `POST` | `/sources/{id}/reindex` | Delete its chunks and index the stored file again (202) |
| `POST` | `/sources/{id}/cancel` | Stop a job that is still waiting (409 once a worker has it) |
| `DELETE` | `/sources/{id}` | Remove the source, its chunks and its file |
| `GET` | `/jobs?state=active\|failed\|done` | Indexing jobs with their attempt history, newest attempt first |
| `GET` | `/jobs/summary` | Counts: waiting, running, failed, done in the last 24 h |
| `GET` | `/jobs/activity` | Finished attempts per hour over the last 24 h (`{done, failed}`, 24 numbers each) |
| `POST` | `/jobs/retry-failed` | Put every failed job back in the queue (202, `{count}`) |
| `POST` | `/rooms` | New room |
| `GET` | `/rooms` | Rooms, most recent activity first, with a preview |
| `PATCH` | `/rooms/{id}` | Rename (`{title}`, 1–60 characters) and/or set the collection its questions search (`{collection}`, `null` for every source); only the fields sent change |
| `DELETE` | `/rooms/{id}` | Remove the room and its messages |
| `GET` | `/rooms/{id}/messages` | Messages of a room with their citations |
| `POST` | `/rooms/{id}/messages` | Ask; the answer streams back |
| `POST` | `/messages/{id}/feedback` | Rate an answer (`{value: "up" \| "down"}`, 204); sending again replaces it |

Errors: `403` write from another site's origin, `404` unknown id, `409` duplicate file, `422` rejected file or message, `429` rate limited, `503` model server unavailable.

## Data model

```mermaid
erDiagram
    sources ||--o{ chunks : "has (cascade delete)"
    sources ||--o{ index_attempts : "has (cascade delete)"
    rooms ||--o{ messages : "has (cascade delete)"

    sources {
        uuid id PK
        text name "label only"
        text collection "optional label"
        text kind "pdf, docx, xlsx, image"
        text sha256 UK "duplicate detection"
        text stored_as "random file name"
        text status "indexing, indexed, failed"
        int chunks
        int quarantined
        text error
        int attempts "indexing tries"
        timestamptz claimed_at "when a worker took it"
    }
    chunks {
        int id PK
        uuid source_id FK
        int page "null when the format has no pages"
        text text
        vector embedding "1024, HNSW cosine"
        text embed_model "retrieval skips other models"
        tsvector tsv "generated (simple + indonesian), GIN"
    }
    rooms {
        uuid id PK
        text title "first question, shortened"
        text collection "filter for its questions"
        timestamptz updated_at
    }
    messages {
        uuid id PK
        uuid room_id FK
        text role "user, assistant"
        text content
        jsonb citations "snapshot of what retrieval found"
        text feedback "up, down (answers only)"
        text trace_id "its Langfuse trace, when tracing is on"
    }
```

## Security layers

| Threat | What stops it |
|---|---|
| Hostile file | Content validation, size caps, parser in a killable child process, no macro or formula ever runs, stored files and Word/Excel previews are served only with `nosniff` and a sandbox CSP |
| Instruction typed by the user | Fixed system prompt, the model has no tools, off-topic messages never reach the model |
| Instruction planted in a document | Upload guard on a separate model, delimited documents block, links stripped |
| Fake citations | Citations are built from retrieval results only |
| Script or link in an answer | The web app renders model output as plain text, never HTML or markdown |
| Another website writing to the API | Writes with a foreign `Origin` are refused; CORS allows only `WEB_ORIGIN` |
| Flooding | Per-IP rate limit on chat, two parsers and four guard calls at a time |

Run the red-team suite against whichever model is configured:

```bash
cd apps/api && RELEVANCE_MIN=0.47 uv run pytest -m live
```

## Configuration

Everything is an environment variable read from `apps/api/.env`; `.env.example` lists them all.

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | local Postgres on 5434 | SQLAlchemy async URL |
| `UPLOAD_DIR` | `./uploads` | Where uploaded files are kept |
| `WEB_ORIGIN` | `http://localhost:3007` | The only origin allowed to call the API from a browser |
| `LLM_BASE_URL`, `LLM_API_KEY` | Ollama | Chat model server |
| `LLM_MODEL`, `LLM_FALLBACK_MODEL`, `GUARD_MODEL` | `gemma3:12b`, empty, empty | See "Which model does what" |
| `EMBED_MODEL`, `EMBED_BASE_URL`, `EMBED_API_KEY` | `bge-m3`, same as chat | Embedding server |
| `RELEVANCE_MIN` | `0.47` | Similarity the nearest chunk needs before a question counts as answerable |
| `MAX_UPLOAD_BYTES`, `MAX_UNZIPPED_BYTES`, `MAX_IMAGE_PIXELS` | 20 MB, 200 MB, 50 MP | Upload limits |
| `MAX_MESSAGE_CHARS`, `CHAT_RATE_PER_MIN` | 2000, 20 | Chat limits |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | empty (tracing off) | The Langfuse project's keys; tracing runs only when both are set |
| `LANGFUSE_BASE_URL` | `http://127.0.0.1:3100` | Where Langfuse runs |

The Langfuse containers read their own secrets from `.env` in the repo root (`.env.example` lists them; generate each with `openssl rand -hex 32`).

## Tracing with Langfuse

Langfuse runs on this machine under a compose profile, so `make db` stays one container:

```bash
cp .env.example .env   # then replace every change-me (openssl rand -hex 32)
make langfuse          # web, worker, Postgres, ClickHouse, Redis, MinIO; UI on http://127.0.0.1:3100
```

On first start Langfuse creates the organization, the project "AI Files", its two API keys and one login from `LANGFUSE_INIT_*` in `.env` (headless init). Put the same two keys in `apps/api/.env` as `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` and restart the API. Only the UI port is published, on 127.0.0.1. On Langfuse v4 the old `GET /api/public/traces` endpoint is gone; read traces in the UI or through `/api/public/v2/observations`.

**One question, one trace.** `app/platform/tracing.py` picks the trace id up front and hands the graph Langfuse's LangChain callback handler bound to it. Every LangChain run inside the graph becomes an observation of that trace; the room id is its session:

```
ask                                   the graph (input: question + history; output: the final state)
├─ rewrite → rewrite (generation)     only with history: model, prompt, the standalone question, tokens, latency
├─ retrieve → ChunkRetriever          the query and the chunks, each with chunk_id, name, page, rrf, similarity
└─ answer → chat (generation)         model, the full prompt, the answer, tokens, latency
```

**Feedback.** The 👍 / 👎 under an answer calls `POST /messages/{id}/feedback`. It is stored on the message, so it works with tracing off, and, when the answer has a trace, sent as the boolean score `user-feedback` on it (a changed vote updates the same score).

Verified on 2026-11-25 against Langfuse 4.86 with `gpt-6-luna` and `claude-haiku-5-5`: a first question and a follow-up showed as two traces with exactly the steps above (the follow-up's rewrite read "Kalau pembayaran menggunakan kartu kredit, kapan dana refund muncul setelah proses refund selesai?"), and a 👍 arrived as `user-feedback = 1` on the follow-up's trace.

## Experiments

`apps/api/tools/experiments/` holds four scripts that answer one question each. They are learning material, not part of the app: each starts with a docstring saying what it measures, how to run it and how to read it. They use the test database (`aifiles_test`) and the eval corpus from `tools/eval_data.py`: seven documents of a made-up shop, 41 questions, 10 off-topic ones and 8 follow-ups. Dependencies only they need are in the `experiments` group (`uv run --group experiments ...`).

Measured on 2026-11-25 with `bge-m3` (Ollama), `gpt-6-luna` answering and `claude-haiku-5-5` rewriting and judging.

**1. `text_splitters.py`: LangChain's `RecursiveCharacterTextSplitter` vs our chunker** (same 1,000 / 200 limits, same search):

| Chunker | Chunks | Found in top 5 | At rank 1 | MRR | Off-topic kept out |
|---|---|---|---|---|---|
| **Ours (structure-aware)** | 24 | **41/41** | 33/41 | 0.892 | 10/10 |
| `RecursiveCharacterTextSplitter` | 13 | 39/41 | 36/41 | 0.904 | 10/10 |

- Result: the splitter misses two table questions ("SKU AUD-1042 itu produk apa?", "garansi Tab Canvas 13 Pro berapa bulan?").
- Reason: it cuts a spreadsheet by characters, so a row lands in a chunk without its header row; ours repeats the header in every piece of a table.
- Its bigger chunks rank the right one first more often, but a miss means no answer at all, and found-in-top-5 is what decides that.

**2. `pgvector_store.py`: `langchain-postgres` `PGVectorStore` vs our retriever**, on a copy of the same chunks and vectors (in `experiments.chunks_pgvectorstore`):

| Retriever | Found in top 5 | At rank 1 | MRR | Off-topic kept out |
|---|---|---|---|---|
| **Ours** (`tools/eval_retrieval.py`) | **41/41** | 33/41 | 0.892 | **10/10** |
| PGVectorStore, hybrid, library defaults | 40/41 | 36/41 | 0.923 | 0/10 |
| PGVectorStore, hybrid, `simple` + RRF k=60 (like ours) | 40/41 | 36/41 | 0.923 | 0/10 |
| PGVectorStore, vector only | 40/41 | 36/41 | 0.923 | 0/10 |

- Result: the three PGVectorStore setups return the same lists, and every off-topic question still gets five chunks.
- Reason: its keyword half uses `plainto_tsquery`, which needs every word of the question in one chunk, so for real questions it finds nothing and only the vector list is left. Ours matches any word, in two languages.
- Reason for 0/10: the store has no "answerable?" rule; without one, off-topic questions would reach the chat model.
- Gotcha: a `HybridSearchConfig` alone changes nothing. The keyword search only runs when each search passes `fts_query=...`.
- This script declares its own dependencies (PEP 723) and runs in a separate environment, because `langchain-postgres` 0.0.19 needs `pgvector` < 0.4 and the app uses 0.5.

**3. `rewrite_follow_ups.py`: the rewrite step on 8 follow-ups**, each asked after its first question:

| | Found in top 5 | At rank 1 | Grounded | Answer mentions the fact | Median time |
|---|---|---|---|---|---|
| With rewrite | 8/8 | 7/8 | 8/8 | 7/8 | 2.6 s |
| Without rewrite | 8/8 | 6/8 | 8/8 | 7/8 | 1.7 s |

- Result: on this corpus the rewrite moves one follow-up to rank 1 and costs about 0.9 s.
- Reason: 24 chunks is a small haystack (the whole branch table is one chunk), so even "nomor teleponnya berapa?" finds the right table. The rewrites themselves are good ("kalau charger?" → "garansi charger laptop berapa lama?"); expect the gap to grow with the corpus.

**4. `answer_quality.py`: an LLM judge on all 41 answers**, uploaded to Langfuse as the dataset `ai-files-answers` and run as the experiment `answer-quality` (one trace per question, with its scores):

| Score (1–5) | Mean | 5s | 3 or lower |
|---|---|---|---|
| Faithfulness (every claim is in the retrieved chunks) | 5.00 | 41 | 0 |
| Answer relevance (it answers what was asked) | 4.90 | 37 | 0 |

- Result: no answer added anything the chunks do not say; four answers lost a point on relevance.
- Read it with care: a judge is a model too. Keep the judge fixed when you compare runs, and read its reasons before trusting the averages.

## Reading order

To learn each concept from this codebase, read these files in this order:

| Concept | Read |
|---|---|
| Models through LangChain | `apps/api/app/platform/llm.py` (chat, fallback, guard, rewrite, embeddings), then `tests/test_llm.py` |
| A custom retriever | `apps/api/app/features/chat/retrieval.py` (`search`, then `ChunkRetriever`), then `tests/test_retriever.py` |
| Prompts | `apps/api/app/features/chat/prompt.py` (the answer and the rewrite), `features/sources/ingest/guard.py` |
| The graph | `apps/api/app/features/chat/graph.py`, then `features/chat/service.py` (`ask` and `relay`: streaming over SSE), then `tests/test_ask_graph.py` |
| Tracing and feedback | `apps/api/app/platform/tracing.py`, `docker-compose.yml` (the `langfuse` profile), then `tests/test_feedback.py` |
| Evals | `apps/api/tools/eval_retrieval.py`, then `tools/experiments/` in order 1–4, starting from `metrics.py` and `corpus.py` |

## Choosing a model

`apps/api/tools/compare_models.py` runs this app's own prompts against any OpenAI-compatible server and reports answer quality, injection resistance, guard accuracy, time to first token and token use.

```bash
cd apps/api && set -a && source .env && set +a
uv run python tools/compare_models.py --base-url "$LLM_BASE_URL" --key-env LLM_API_KEY --list
uv run python tools/compare_models.py --base-url "$LLM_BASE_URL" --key-env LLM_API_KEY gpt-6-luna claude-haiku-5-5
```

## Layout

```
apps/api/app/
  main.py                      app, startup, CORS, origin check
  platform/                    config, db, llm (LangChain models), tracing (Langfuse), security, rate limit
  features/sources/            router, service, validation, extract, preview, chunking, guard, models
  features/chat/               router, graph (LangGraph), retrieval (+ ChunkRetriever), prompt, service, models
  features/health/             router
apps/api/migrations/           Alembic (async), one file per schema change
apps/api/tests/                unit, HTTP and red-team tests
apps/api/tools/                eval_retrieval.py, eval_data.py, compare_models.py
apps/api/tools/experiments/    four measured experiments (see "Experiments")
apps/web/src/
  routes/                      thin route files
  features/shell/              sidebar, top bar, theme, wave
  features/chat/               rooms, thread, message, feedback buttons, collection select, stream reader
  features/sources/            dropzone, list, upload checks, collection field
```

## Before production

| Gap | Why it matters |
|---|---|
| No authentication | Anyone who can reach the API can upload, delete and read every room. It binds to `127.0.0.1` until auth exists |
| Upload size is checked after the body arrives | Cap the request body at the reverse proxy |
| Rate limit is per process | Move the counters to Redis when there is more than one API instance |
| Scanned PDFs | Only the text layer is read; a scan with no text ends as `failed` |
| Parser memory | The child process has a timeout but no memory cap |
| Model failure mid-answer | The stream ends without `done` and the partial answer is not saved |
| Traces hold customer text | With tracing on, Langfuse stores every question, retrieved chunk and answer. Treat it like the database: it binds to 127.0.0.1, and its secrets live in the git-ignored `.env` |
