# Decision Log - Monday.com BI Agent

## 1. Key Assumptions & Interpretations
* **Read-Only Context**: The assignment states that the agent must "read only" data from the boards. We assumed that the agent should explicitly prevent any write commands. We configured a Read-Only Input Guardrail to reject user prompts requesting modifications.
* **Messy Source CSVs**: Inspection of the local datasets revealed duplicate header rows injected midway (e.g. Deals CSV containing `Bugs Bunny` / `Nezuko` followed by header lists), empty rows, placeholder error values (like `#VALUE!`), and inconsistent date formats. We assumed these anomalies must be cleaned before presenting schemas to the LLM.
* **Leadership Updates Interpretation**: We interpreted this requirement as an on-demand, executive summary compilation. We built a **Leadership Update Hub** tab inside the interface that performs predefined statistical analysis (joining pipeline value, work order counts, financial collections, and data caveats) and formats them into a polished markdown executive brief that is downloadable with a single click.

---

## 2. Tech Stack & Integration Trade-offs

### Python + Pandas vs SQL/Database ETL
* **Decision**: Fetch raw Monday.com data dynamically at query time and perform in-memory cleanup and joins in Pandas, rather than setting up a database (SQL/PostgreSQL) and running ETL schedules.
* **Rationale**: The brief requires querying Monday.com "dynamically" and forbids hardcoding. A local database sync would introduce synchronization overhead and latency. Since business boards are typically small (under 10,000 items), fetching raw JSON via Monday.com API, normalising to Pandas, and running queries in memory takes under 1.5 seconds. This guarantees real-time accuracy and complete analytical flexibility for cross-board joins.

### Monday.com GraphQL API vs Model Context Protocol (MCP)
* **Decision**: We connected directly using the Monday.com GraphQL API v2 rather than building or deploying an MCP server.
* **Rationale**: While MCP is an emerging pattern, configuring, containerizing, and authenticating an MCP server within the 6-hour timeline poses deployment risks. Directly invoking GraphQL using a Personal API Token is lightweight, highly reliable, easy to authenticate on Streamlit Community Cloud, and fully satisfies the requirement to read dynamically.

### LangChain vs Raw APIs
* **Decision**: Used LangChain for tool definition, agent runnables, and LangSmith observability.
* **Rationale**: LangChain provides standard abstractions to structure our tools and conversations. LangSmith enables full observability (tracing LLM inputs, tool calls, and execution latencies) which is critical for debugging BI operations.

### OpenAI API vs Gemini API Compatibility
* **Decision**: Implemented adaptive LLM endpoint routing. If the user input API key begins with `AIzaSy` (the Google/Gemini API key prefix) or if a Gemini model is selected, the query engine automatically redirects tool calling requests to the official Gemini OpenAI-compatibility layer (`https://generativelanguage.googleapis.com/v1beta/openai/`) using a Gemini model (`gemini-1.5-flash` or `gemini-1.5-pro`).
* **Rationale**: Natively supporting both key types allows developers and evaluators to run and test the BI agent using their preferred API platform (including Gemini's free tier) out-of-the-box without requiring manual code changes or extra heavy dependencies.

---

## 3. Data Normalization & Resilience Strategy
* **Messy Headers**: The `import_to_monday.py` script skips repeating header lines in Deals and removes blank rows in Work Orders, ensuring a clean schema is created on Monday.com.
* **Date Standardization**: Dates are parsed using Pandas, mapping mismatched text dates to a standard `YYYY-MM-DD` ISO string or `NaT` (Not a Time) if invalid.
* **Currency & Number Coercion**: Strips all currency symbols, commas, and handles cells with strings like `#VALUE!` by coercing them to `NaN`.
* **Fuzzy Sector Mapping**: Standardizes messy entries (e.g., "energy sector", "Renewables", "solar", "wind") to unified categories using a mapping dictionary (`SECTOR_MAP`) to prevent grouping errors in aggregates.
* **Data Quality (DQ) Logs**: The normalization step produces a data quality audit dictionary. The agent is prompted to inspect these audits and prepend or append caveats to its summaries (e.g. "Note: 181 deals lack deal values, so this pipeline sum represents a conservative floor estimate").

---

## 4. Query Understanding & AST Sandbox Guardrails
* **Ambiguity Handling**: The system prompt instructs the agent to analyze user queries for ambiguity before querying. If a user asks a query like "how is pipeline looking this quarter", the agent stops and asks which quarter (calendar vs fiscal) or date field to filter by.
* **AST Sandbox (Execution Safety)**: Allowing an LLM to execute generated code creates a code-injection risk. To secure the system, we implement an AST (Abstract Syntax Tree) validator before running `exec()`. It blocks all imports, OS calls, file reads/writes, network calls, and builtins (like `eval`, `open`, `__import__`). Only safe slicing, mathematics, and pandas methods (like `groupby`, `sum`, `merge`) on the `deals` and `work_orders` dataframes are permitted.

---

## 5. What We'd Do Differently With More Time
1. **Caching Layer**: Implement a TTL-based cache for Monday.com board responses (e.g., 5-minute cache) to reduce API hits for identical queries while preserving live consistency.
2. **Dynamic Schema Sync**: Auto-detect schema alterations on Monday.com boards to dynamically update the agent prompt, rather than assuming constant column structures.
3. **Enterprise Authentication**: Use OAuth2 authorization instead of Personal API Tokens for a cleaner, multi-tenant public hosting deployment.
