# Monday.com Business Intelligence Agent

An AI-powered Business Intelligence (BI) agent built using **LangChain**, **Streamlit**, and **Pandas** to query Monday.com boards dynamically, clean messy real-world data, and generate interactive conversational responses and leadership briefs.

## System Architecture

```mermaid
graph TD
    User([User Chat UI]) --> Streamlit[Streamlit UI]
    Streamlit --> InputGuardrail[Input Guardrail: Intent & Safety Check]
    InputGuardrail -->|Safe Query| LangChainAgent[LangChain Agent Loop]
    LangChainAgent -->|Traces| LangSmith[(LangSmith Observability)]
    LangChainAgent -->|Calls Tools| ToolLayer[Tool Calling Layer]
    ToolLayer --> MondayClient[Monday.com Client]
    MondayClient --> Normalizer[In-Memory Normalization]
    Normalizer -->|Cleaned DataFrame| ToolLayer
    ToolLayer -->|Data Summary| LangChainAgent
    LangChainAgent -->|Generates Python Query| ASTGuardrail[AST Execution Guardrail]
    ASTGuardrail -->|Executes safe operations| QueryExecutor[Pandas Query Executor]
    QueryExecutor -->|Execution Results| LangChainAgent
    LangChainAgent -->|Synthesized Answer + DQ Caveats| Streamlit
    Streamlit --> User
```

The system does not pre-ETL data. Instead, it queries Monday.com live at runtime, normalizes the raw GraphQL results in-memory using Pandas, and uses a LangChain agent loop to generate and execute sandboxed Pandas commands to answer BI questions.

---

## Features

1. **Conversational BI Interface**: Asks and answers questions about revenue, pipeline, sectoral performance, and operational KPIs.
2. **Dynamic Live Queries**: Queries Monday.com GraphQL API v2 dynamically, handling pagination via cursors.
3. **Data Resilience**: Formats and coerces dates, currency, numbers, and fuzzy sector names. Audits data and reports quality alerts directly.
4. **AST Sandboxed Executor**: Executes LLM-generated Python/Pandas commands safely. Prevents imports, builtin hijacks, and filesystem reads/writes.
5. **Leadership Hub**: One-click generation of Markdown briefs and downloadable summaries for leadership updates.
6. **LangSmith Integration**: Fully tracks latency, queries, prompts, and tool calls.

---

## Setup & Monday.com Configuration

### Step 1: Install Dependencies
Create a virtual environment and install the required Python packages:
```bash
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### Step 2: Configure Monday.com credentials
1. Log into Monday.com.
2. Go to **Profile -> Administration -> Developers** (or **Developer Center**).
3. Copy your **Personal API Token**.

### Step 3: Run the Automatic Data Importer
Place the downloaded CSV data files in this folder:
- `Deal funnel Data.xlsx - Deal tracker.csv`
- `Work_Order_Tracker Data.xlsx - work order tracker.csv`

Ensure you have your **Monday.com API key** and either an **OpenAI API Key** or a **Gemini API Key** (from Google AI Studio).

Run the importer script to automatically create formatted Monday.com boards and populate them with the data:
```bash
python import_to_monday.py
```
This script cleans the headers, resolves duplicate headers in your CSV, creates the columns with appropriate types (`text`, `numbers`, `date`), uploads all rows with rate-limiting safety, and writes the generated Board IDs and API Key into a local `.env` file.

### Step 4: Run the BI Agent locally
Once the `.env` file is generated, launch the Streamlit app:
```bash
streamlit run app.py
```

Streamlit will automatically detect whether you entered an OpenAI key or a Gemini key (by checking if it starts with `AIzaSy`) and route requests to the correct model and endpoint.


---

## Deployment (Hosted Prototype)

To host the prototype publicly (e.g. on Streamlit Community Cloud) so it can be evaluated without local setup:
1. Push this codebase to a private/public GitHub repository.
2. Connect your repository to [Streamlit Community Cloud](https://streamlit.io/cloud).
3. Set your environment variables (like `OPENAI_API_KEY`, `MONDAY_API_KEY`, etc.) in the Streamlit Cloud dashboard under **Secrets**, or configure them directly in the application's sidebar at runtime.
