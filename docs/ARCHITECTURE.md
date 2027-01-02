# Architecture

Helpdesk Copilot reads a support message, answers the routine ones from help articles, and hands everything else to a person. **Models label, write and check. Fixed rules in code decide what is sent.**

## 1. System overview

```mermaid
flowchart LR
    C([Customer]) -->|demo code + browser ID| API
    A([Support agent]) -->|API key| API
    subgraph App["One container"]
        UI[React screens] --- API[FastAPI]
        API --> WF[LangGraph workflow]
        EMB[Local embedding and reranker models] --- WF
    end
    WF --> G[Gemini: labels and writes]
    WF --> J[Groq gpt-oss-120b: judges]
    API --> DB[(PostgreSQL + pgvector)]
    WF --> DB
    WF -.masked traces.-> LS[LangSmith]
```

Each model has a backup on the other provider. If a backup is used, a person must check the reply.

## 2. One ticket, step by step

```mermaid
flowchart TD
    M[Message, personal data masked] --> I{1 Input check}
    I -->|injection, not English, empty| P[A person handles it]
    I --> T[2 Triage: type, queue, priority]
    T --> R{3 Risk: rules, then model}
    R -->|security, legal, outage, unsure| P
    R --> E{4 Help article close enough?}
    E -->|no, even after one rewrite| P
    E -->|yes| D{5 Draft passes rules and judge?}
    D -->|no, after one redraft| P
    D -->|yes| X{6 Every auto-send rule passes?}
    X -->|no| V[A person reviews the draft]
    X -->|yes| S[Sent to the customer]
```

An answer is sent without a person only if **all** of these hold:

- auto-send is switched on
- every article it cites is marked `auto_answer: true`
- priority is not high, and no risk was found
- no backup model was used
- the customer does not ask for an action or say the steps failed
- the judge confirms the answer is supported, complete and needs no staff action

A question asking for more details follows the same rules, except that no article mark is needed and the judge instead confirms that it does nothing but ask. After a customer replies, a further AI reply is never sent automatically.

Any unexpected error also hands the ticket to a person.

## 3. Finding the right article

```mermaid
flowchart LR
    Q[Question] --> V[Meaning search: pgvector]
    V --> G{Similarity at least 0.62?}
    G -->|no| N[Rewrite once, then a person]
    G -->|yes| F[Merge with keyword search by rank]
    K[Keyword search: PostgreSQL] --> F
    F --> RR[Reranker orders results]
    RR --> TOP[Top 2 full articles go to the writer]
```

Small sections are searched, and the whole parent article is given to the model.

## 4. Ticket status

```mermaid
stateDiagram-v2
    [*] --> received: background mode
    received --> processing
    processing --> waiting_review
    processing --> needs_reply
    processing --> waiting_customer: AI asked a question
    processing --> replied: AI answered
    waiting_review --> replied: agent approves or edits
    waiting_review --> needs_reply: agent rejects
    needs_reply --> replied: agent writes
    waiting_review --> closed: no reply needed
    needs_reply --> closed: no reply needed
    waiting_review --> waiting_customer: agent approves a question
    waiting_customer --> received: customer replies
    replied --> received: customer replies
    replied --> closed: thank-you only
```

In inline mode the app runs the workflow inside the request, so a ticket goes straight to its result.

## 5. From code to production

```mermaid
flowchart LR
    DEV[Push to dev] --> T[Lint and tests]
    T --> Q[Quality gate: safety rules and search]
    Q --> B[Build image and smoke test]
    B -->|main branch only| R[Publish to GitHub registry]
    R -->|manual update| AZ[Azure Container Apps]
    AZ --> NEON[(Neon PostgreSQL)]
```

Azure Container Apps scales to zero when idle and is limited to one replica, which keeps cost low.

## 6. Folders

| Folder | Holds |
| --- | --- |
| `src/helpdesk/api` | HTTP routes, sign-in, limits |
| `src/helpdesk/graph` | The workflow and the routing rules |
| `src/helpdesk/guardrails` | Personal data masking, input and output checks |
| `src/helpdesk/triage`, `retrieval`, `generation` | Labelling, search, drafting |
| `src/helpdesk/adapters` | Models, database, tracing |
| `src/helpdesk/ingestion` | Cuts and indexes articles and past tickets |
| `knowledge`, `prompts` | Help articles and model instructions |
| `evals`, `tests` | Quality measurements and tests |
| `web` | React screens |

## Known limits

- The customer screen uses a demo code and a browser ID, not real accounts.
- Rate limits are held in memory, so they assume one replica.
- Personal data masking and injection detection are pattern based and will miss some cases. Names and addresses are not masked.
- Only English messages are handled automatically.
