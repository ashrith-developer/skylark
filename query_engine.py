import os
import ast
import json
import datetime

import pandas as pd
import numpy as np

from typing import List

from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from langchain_core.tools import tool


load_dotenv()


# ============================================================
# SANDBOX SAFETY
# ============================================================

def validate_code_safety(code_str: str) -> bool:
    """
    Validates generated Pandas code before execution.

    Blocks:
    - imports
    - file access
    - OS/system access
    - dangerous Python builtins
    - dunder attribute access
    """

    try:
        tree = ast.parse(code_str)
    except SyntaxError:
        return False

    blocked_calls = {
        "eval",
        "exec",
        "open",
        "__import__",
        "globals",
        "locals",
        "compile",
        "input",
        "getattr",
        "setattr",
        "delattr",
        "breakpoint",
        "help",
        "exit",
        "quit",
    }

    blocked_names = {
        "os",
        "sys",
        "subprocess",
        "shutil",
        "socket",
        "requests",
        "httpx",
        "urllib",
        "pathlib",
    }

    blocked_attrs = {
        "system",
        "popen",
        "spawn",
        "fork",
        "write",
        "read",
        "save",
        "remove",
        "unlink",
        "rmdir",
        "mkdir",
    }

    for node in ast.walk(tree):

        # Block imports
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return False

        # Block dangerous function calls
        if isinstance(node, ast.Call):

            if isinstance(node.func, ast.Name):

                if node.func.id in blocked_calls:
                    return False

                if node.func.id in blocked_names:
                    return False

        # Block dangerous attributes
        if isinstance(node, ast.Attribute):

            if node.attr.startswith("__"):
                return False

            if node.attr in blocked_attrs:
                return False

        # Block direct access to dangerous names
        if isinstance(node, ast.Name):

            if node.id in blocked_names:
                return False

    return True


# ============================================================
# SANDBOX EXECUTION
# ============================================================

def run_sandbox_code(
    code_str: str,
    deals_df: pd.DataFrame,
    work_orders_df: pd.DataFrame,
) -> str:
    """
    Executes safe Pandas operations.

    Available variables:

    deals
    work_orders
    pd
    np
    """

    if not validate_code_safety(code_str):
        return (
            "Security Guardrail Alert: Operation Blocked. "
            "The generated query contains a disallowed command."
        )

    globals_dict = {
        "__builtins__": {}
    }

    locals_dict = {
        "deals": deals_df,
        "work_orders": work_orders_df,
        "pd": pd,
        "np": np,
    }

    try:

        tree = ast.parse(code_str)

        # Capture the last expression as _result
        if tree.body and isinstance(tree.body[-1], ast.Expr):

            last_expr = tree.body[-1].value

            tree.body[-1] = ast.Assign(
                targets=[
                    ast.Name(
                        id="_result",
                        ctx=ast.Store(),
                    )
                ],
                value=last_expr,
            )

            ast.fix_missing_locations(tree)

        compiled_code = compile(
            tree,
            filename="<sandbox>",
            mode="exec",
        )

        exec(
            compiled_code,
            globals_dict,
            locals_dict,
        )

        if "_result" not in locals_dict:
            return "Code executed successfully, but returned no result."

        result = locals_dict["_result"]

        # DataFrame
        if isinstance(result, pd.DataFrame):

            if result.empty:
                return "Query completed successfully, but no matching records were found."

            return result.to_markdown(index=False)

        # Series
        if isinstance(result, pd.Series):

            if result.empty:
                return "Query completed successfully, but no matching records were found."

            return result.to_frame().to_markdown()

        # Dictionary / list
        if isinstance(result, (dict, list)):

            return json.dumps(
                clean_nans(result),
                indent=2,
                default=str,
            )

        # Scalar
        return str(result)

    except Exception as e:

        return f"Execution Error: {str(e)}"


# ============================================================
# JSON CLEANING
# ============================================================

def clean_nans(obj):
    """
    Converts Pandas/NumPy values into JSON-safe values.
    """

    if isinstance(obj, dict):

        return {
            key: clean_nans(value)
            for key, value in obj.items()
        }

    if isinstance(obj, list):

        return [
            clean_nans(value)
            for value in obj
        ]

    if isinstance(
        obj,
        (
            datetime.date,
            datetime.datetime,
            pd.Timestamp,
        ),
    ):

        return str(obj)

    if obj is None:

        return None

    try:

        if pd.isna(obj):

            return None

    except (TypeError, ValueError):

        pass

    return obj


# ============================================================
# BI QUERY ENGINE
# ============================================================

class BIQueryEngine:

    def __init__(
        self,
        monday_api_key: str,
        deals_board_id: str,
        work_orders_board_id: str,
        llm_api_key: str,
        model_name: str,
        provider: str = "groq",
        deals_df: pd.DataFrame = None,
        work_orders_df: pd.DataFrame = None,
        deals_dq: dict = None,
        work_orders_dq: dict = None,
        langsmith_api_key: str = None,
        langsmith_project: str = "monday-bi-agent",
    ):

        self.monday_api_key = monday_api_key
        self.deals_board_id = deals_board_id
        self.work_orders_board_id = work_orders_board_id

        self.provider = provider.lower()
        self.model_name = model_name

        # Use preloaded data when provided by Streamlit
        self.deals_df = deals_df
        self.work_orders_df = work_orders_df

        self.deals_dq = deals_dq or {}
        self.work_orders_dq = work_orders_dq or {}

        # ----------------------------------------------------
        # LANGSMITH
        # ----------------------------------------------------

        if langsmith_api_key:

            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGCHAIN_API_KEY"] = langsmith_api_key
            os.environ["LANGCHAIN_PROJECT"] = langsmith_project

        # ----------------------------------------------------
        # LLM INITIALIZATION
        # ----------------------------------------------------

        if self.provider == "gemini":

            self.llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=llm_api_key,
                temperature=0,
            )

        elif self.provider == "groq":

            self.llm = ChatGroq(
                model=model_name,
                groq_api_key=llm_api_key,
                temperature=0,
            )

        elif self.provider == "openai":

            self.llm = ChatOpenAI(
                model=model_name,
                api_key=llm_api_key,
                temperature=0,
            )

        else:

            raise ValueError(
                f"Unsupported provider: {provider}"
            )

        self._setup_tools()

    # ========================================================
    # TOOLS
    # ========================================================

    def _setup_tools(self):

        @tool
        def get_deals_schema() -> str:
            """
            Returns the Sales Deals dataframe schema, sample rows,
            and data quality warnings.

            Use this before writing a query about sales deals,
            deal values, pipeline, sectors, deal status,
            close dates, or sales metrics.
            """

            if self.deals_df is None:

                return "Error: Deals board is not loaded."

            schema = {
                "table": "deals",
                "columns": list(self.deals_df.columns),
                "dtypes": {
                    column: str(dtype)
                    for column, dtype
                    in self.deals_df.dtypes.items()
                },
                "sample_values": (
                    self.deals_df
                    .head(3)
                    .to_dict(orient="records")
                ),
                "data_quality_warnings": (
                    self.deals_dq.get("warnings", [])
                ),
            }

            return json.dumps(
                clean_nans(schema),
                indent=2,
            )

        @tool
        def get_work_orders_schema() -> str:
            """
            Returns the Work Orders dataframe schema, sample rows,
            and data quality warnings.

            Use this before writing a query about work orders,
            execution, billing, invoices, collections,
            PO dates, or operational delivery.
            """

            if self.work_orders_df is None:

                return "Error: Work Orders board is not loaded."

            schema = {
                "table": "work_orders",
                "columns": list(self.work_orders_df.columns),
                "dtypes": {
                    column: str(dtype)
                    for column, dtype
                    in self.work_orders_df.dtypes.items()
                },
                "sample_values": (
                    self.work_orders_df
                    .head(3)
                    .to_dict(orient="records")
                ),
                "data_quality_warnings": (
                    self.work_orders_dq.get("warnings", [])
                ),
            }

            return json.dumps(
                clean_nans(schema),
                indent=2,
            )

        @tool
        def execute_pandas_query(
            pandas_code: str,
        ) -> str:
            """
            Executes Pandas code against the available data.

            Available DataFrames:

            deals
                Sales Deals data.

            work_orders
                Work Orders data.

            pd and np are already available.

            Do not use import statements.

            Examples:

            deals["Masked Deal value"].sum()

            deals.groupby("Sector/service")[
                "Masked Deal value"
            ].sum()

            work_orders.groupby("Execution Status").size()
            """

            if (
                self.deals_df is None
                or self.work_orders_df is None
            ):

                return "Error: DataFrames are not loaded."

            return run_sandbox_code(
                pandas_code,
                self.deals_df,
                self.work_orders_df,
            )

        self.tools = [
            get_deals_schema,
            get_work_orders_schema,
            execute_pandas_query,
        ]

        self.tool_map = {
            tool_obj.name: tool_obj
            for tool_obj in self.tools
        }

        # Native LangChain tool binding
        self.llm_with_tools = self.llm.bind_tools(
            self.tools
        )

    # ========================================================
    # DATA LOADING FALLBACK
    # ========================================================

    def _ensure_data_loaded(self):

        if (
            self.deals_df is not None
            and self.work_orders_df is not None
        ):

            return None

        try:

            from monday_client import MondayClient

            from data_processor import (
                normalize_deals,
                normalize_work_orders,
            )

            client = MondayClient(
                self.monday_api_key
            )

            if self.deals_df is None:

                raw_deals = client.fetch_board_data(
                    self.deals_board_id
                )

                (
                    self.deals_df,
                    self.deals_dq,
                ) = normalize_deals(
                    raw_deals["rows"]
                )

            if self.work_orders_df is None:

                raw_orders = client.fetch_board_data(
                    self.work_orders_board_id
                )

                (
                    self.work_orders_df,
                    self.work_orders_dq,
                ) = normalize_work_orders(
                    raw_orders["rows"]
                )

            return None

        except Exception as e:

            return (
                "Error loading Monday.com boards: "
                f"{str(e)}"
            )

    # ========================================================
    # AGENT EXECUTION
    # ========================================================

    def run(
        self,
        query: str,
        chat_history: List[BaseMessage] = None,
    ) -> str:

        if chat_history is None:

            chat_history = []

        # ----------------------------------------------------
        # LOAD DATA
        # ----------------------------------------------------

        load_error = self._ensure_data_loaded()

        if load_error:

            return load_error

        # ----------------------------------------------------
        # SYSTEM PROMPT
        # ----------------------------------------------------

        system_prompt = """
You are an executive-level Business Intelligence assistant for Skylark Drones.

You analyze two Monday.com datasets:

1. deals
   Sales pipeline and deal information.

2. work_orders
   Project execution, billing, invoicing, and collection information.

IMPORTANT RULES:

READ-ONLY MODE:
You are strictly read-only.
Never edit, delete, create, or modify Monday.com data.

AMBIGUITY:
If the user's question is genuinely ambiguous, ask a concise clarification question.
Do not ask unnecessary clarifications for simple questions.

For example:
- "revenue" may mean invoiced revenue, collected amount, or deal value.
- "pipeline" may require clarification if the status or date definition is unclear.

TOOL SELECTION:

For questions about:
- deal value
- deal status
- sales
- sector performance
- close dates
- pipeline

Use get_deals_schema first.

For questions about:
- work order execution
- PO/LOI
- billing
- invoices
- collections
- receivables

Use get_work_orders_schema first.

For questions requiring BOTH datasets:
- fetch both schemas
- then analyze both datasets.

Do not call both schema tools unless both datasets are needed.

ANALYSIS FLOW:

1. Identify the relevant dataset.
2. Fetch the relevant schema.
3. Write Pandas code.
4. Call execute_pandas_query.
5. Interpret the result.
6. Give a concise executive answer.

PANDAS RULES:

- The available DataFrames are deals and work_orders.
- pd and np are already available.
- Never use import statements.
- Always use actual column names returned by the schema tool.
- The final line of the code should contain the result to return.

DATA QUALITY:

When the schema or results indicate relevant data-quality warnings,
mention them clearly.

EXECUTIVE RESPONSE STYLE:

- Start with the direct answer.
- Show important numbers clearly.
- Explain what the result means.
- Mention relevant caveats.
- Do not expose internal tool calls or raw reasoning.
"""

        messages = [
            SystemMessage(
                content=system_prompt
            )
        ]

        messages.extend(chat_history)

        messages.append(
            HumanMessage(
                content=query
            )
        )

        # ----------------------------------------------------
        # TOOL CALLING LOOP
        # ----------------------------------------------------

        max_steps = 8

        try:

            for step in range(max_steps):

                print(
                    f"[Agent Step {step + 1}] "
                    f"Calling {self.provider} / "
                    f"{self.model_name}"
                )

                response = (
                    self.llm_with_tools
                    .invoke(messages)
                )

                # No tool calls -> final answer
                if not response.tool_calls:

                    if response.content:

                        return str(
                            response.content
                        )

                    return (
                        "I completed the analysis, "
                        "but the model returned an empty response."
                    )

                # Add AI tool-call message
                messages.append(response)

                # Execute every requested tool
                for tool_call in response.tool_calls:

                    tool_name = (
                        tool_call.get("name")
                    )

                    tool_args = (
                        tool_call.get("args", {})
                    )

                    tool_id = (
                        tool_call.get("id")
                    )

                    tool_obj = (
                        self.tool_map.get(tool_name)
                    )

                    if tool_obj is None:

                        result = (
                            f"Error: Unknown tool "
                            f"'{tool_name}'."
                        )

                    else:

                        try:

                            result = tool_obj.invoke(
                                tool_args
                            )

                        except Exception as tool_error:

                            result = (
                                "Tool execution error: "
                                f"{str(tool_error)}"
                            )

                    messages.append(
                        ToolMessage(
                            content=str(result),
                            tool_call_id=tool_id,
                        )
                    )

            return (
                "The agent exceeded its maximum analysis steps "
                "without producing a final answer."
            )

        except Exception as e:

            error_message = str(e)

            if (
                "tool_calling is not supported"
                in error_message.lower()
                or "tool calling is not supported"
                in error_message.lower()
            ):

                return (
                    f"⚠️ The selected model "
                    f"`{self.model_name}` does not support "
                    "the tool-calling workflow required by this BI agent. "
                    "Please select another model."
                )

            if (
                "RESOURCE_EXHAUSTED"
                in error_message
                or "429"
                in error_message
            ):

                return (
                    "⚠️ The selected LLM provider has reached "
                    "its current API quota or rate limit. "
                    "Please wait or select another provider/model."
                )

            return (
                "Agent encountered an error: "
                f"{error_message}"
            )