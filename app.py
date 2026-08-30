import os

import streamlit as st
import pandas as pd

from dotenv import load_dotenv

from monday_client import MondayClient

from data_processor import (
    normalize_deals,
    normalize_work_orders,
)

from query_engine import BIQueryEngine

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
)


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Skylark Monday BI Agent",
    page_icon="🦅",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# STYLING
# ============================================================

st.markdown(
    """
    <style>

    @import url(
        'https://fonts.googleapis.com/css2?family=Outfit:
        wght@300;400;500;600;700&display=swap'
    );

    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }

    .stApp {
        background:
            radial-gradient(
                circle at 10% 20%,
                rgba(88, 86, 214, 0.05) 0%,
                rgba(10, 10, 20, 1) 90%
            );
    }

    .main-title {
        background:
            -webkit-linear-gradient(
                45deg,
                #a5b4fc,
                #818cf8,
                #6366f1
            );

        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;

        font-size: 42px;
        font-weight: 700;
        margin-bottom: 4px;
    }

    .sub-title {
        color: #a0aec0;
        font-size: 16px;
        margin-bottom: 24px;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
    }

    .stTabs [data-baseweb="tab"] {
        height: 50px;
        color: #a0aec0;
        font-size: 16px;
        font-weight: 500;
    }

    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        color: #f7fafc;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.markdown("# 🦅 Skylark")

st.sidebar.markdown(
    "### Configuration Panel"
)


# ------------------------------------------------------------
# MONDAY.COM SETTINGS
# ------------------------------------------------------------

monday_api_key = st.sidebar.text_input(
    "Monday.com API Key",
    value=os.getenv(
        "MONDAY_API_KEY",
        "",
    ),
    type="password",
)

deals_board_id = st.sidebar.text_input(
    "Deals Board ID",
    value=os.getenv(
        "MONDAY_DEALS_BOARD_ID",
        "",
    ),
)

work_orders_board_id = st.sidebar.text_input(
    "Work Orders Board ID",
    value=os.getenv(
        "MONDAY_WORK_ORDERS_BOARD_ID",
        "",
    ),
)


# ============================================================
# LLM PROVIDER
# ============================================================

st.sidebar.markdown("---")

st.sidebar.markdown(
    "### LLM Agent Settings"
)


provider = st.sidebar.radio(
    "API Provider",
    options=[
        "Groq",
        "Gemini (Google)",
        "OpenAI",
    ],
    index=0,
)


# ------------------------------------------------------------
# GROQ
# ------------------------------------------------------------

if provider == "Groq":

    default_llm_key = os.getenv(
        "GROQ_API_KEY",
        "",
    )

    key_help = (
        "Paste your Groq API key "
        "(starts with gsk_)"
    )

    # Do NOT put groq/compound here.
    # Your current agent requires native tool calling.
    model_options = [
    "openai/gpt-oss-20b",
]


# ------------------------------------------------------------
# GEMINI
# ------------------------------------------------------------

elif provider == "Gemini (Google)":

    default_llm_key = os.getenv(
        "GEMINI_API_KEY",
        "",
    )

    key_help = (
        "Paste your Gemini API key"
    )

    model_options = [
        "gemini-2.5-flash",
        "gemini-2.5-pro",
    ]


# ------------------------------------------------------------
# OPENAI
# ------------------------------------------------------------

else:

    default_llm_key = os.getenv(
        "OPENAI_API_KEY",
        "",
    )

    key_help = (
        "Paste your OpenAI API key"
    )

    model_options = [
        "gpt-4o-mini",
        "gpt-4o",
    ]


# ============================================================
# LLM KEY
# ============================================================

llm_api_key = st.sidebar.text_input(
    f"{provider} API Key",
    value=default_llm_key,
    type="password",
    help=key_help,
)


model_name = st.sidebar.selectbox(
    "Agent LLM Model",
    options=model_options,
    index=0,
)


# ============================================================
# LANGSMITH
# ============================================================

st.sidebar.markdown("---")

with st.sidebar.expander(
    "LangSmith Tracing (Optional)"
):

    langsmith_api_key = st.text_input(
        "LangSmith API Key",
        value=os.getenv(
            "LANGCHAIN_API_KEY",
            "",
        ),
        type="password",
    )

    langsmith_project = st.text_input(
        "LangSmith Project",
        value=os.getenv(
            "LANGCHAIN_PROJECT",
            "monday-bi-agent",
        ),
    )


# ============================================================
# LOAD DATA
# ============================================================

@st.cache_data(
    show_spinner="Loading Monday.com boards..."
)
def get_clean_data(
    api_key,
    deals_id,
    orders_id,
):

    if not api_key or not deals_id or not orders_id:

        return (
            None,
            None,
            None,
            None,
        )

    try:

        client = MondayClient(api_key)

        # Deals
        deals_raw = (
            client.fetch_board_data(
                deals_id
            )
        )

        deals_df, deals_dq = (
            normalize_deals(
                deals_raw["rows"]
            )
        )

        # Work Orders
        orders_raw = (
            client.fetch_board_data(
                orders_id
            )
        )

        orders_df, orders_dq = (
            normalize_work_orders(
                orders_raw["rows"]
            )
        )

        return (
            deals_df,
            deals_dq,
            orders_df,
            orders_dq,
        )

    except Exception as e:

        return (
            None,
            {
                "error": str(e)
            },
            None,
            {
                "error": str(e)
            },
        )


# ============================================================
# FETCH DATA
# ============================================================

if (
    monday_api_key
    and deals_board_id
    and work_orders_board_id
):

    (
        deals_df,
        deals_dq,
        orders_df,
        orders_dq,
    ) = get_clean_data(
        monday_api_key,
        deals_board_id,
        work_orders_board_id,
    )

else:

    deals_df = None
    deals_dq = {}

    orders_df = None
    orders_dq = {}


# ============================================================
# DATA QUALITY SIDEBAR
# ============================================================

if (
    deals_dq
    and orders_dq
    and "total_records" in deals_dq
    and "total_records" in orders_dq
):

    st.sidebar.markdown("---")

    st.sidebar.markdown(
        "### Data Quality Diagnostics"
    )

    # --------------------------------------------------------
    # DEALS HEALTH
    # --------------------------------------------------------

    d_total = deals_dq.get(
        "total_records",
        0,
    )

    d_missing = sum(
        deals_dq.get(
            "missing_counts",
            {},
        ).values()
    )

    d_columns = len(
        deals_dq.get(
            "missing_counts",
            {},
        )
    )

    if d_total > 0 and d_columns > 0:

        d_health = max(
            0,
            100 - int(
                (
                    d_missing
                    / (d_total * d_columns)
                )
                * 100
            ),
        )

    else:

        d_health = 0

    st.sidebar.markdown(
        f"**Deals Board Health:** "
        f"`{d_health}%` "
        f"({d_total} rows)"
    )

    for warning in deals_dq.get(
        "warnings",
        [],
    )[:2]:

        st.sidebar.caption(
            f"⚠️ {warning}"
        )

    # --------------------------------------------------------
    # WORK ORDER HEALTH
    # --------------------------------------------------------

    wo_total = orders_dq.get(
        "total_records",
        0,
    )

    wo_missing = sum(
        orders_dq.get(
            "missing_counts",
            {},
        ).values()
    )

    wo_columns = len(
        orders_dq.get(
            "missing_counts",
            {},
        )
    )

    if wo_total > 0 and wo_columns > 0:

        wo_health = max(
            0,
            100 - int(
                (
                    wo_missing
                    / (wo_total * wo_columns)
                )
                * 100
            ),
        )

    else:

        wo_health = 0

    st.sidebar.markdown(
        f"**Work Orders Health:** "
        f"`{wo_health}%` "
        f"({wo_total} rows)"
    )

    for warning in orders_dq.get(
        "warnings",
        [],
    )[:2]:

        st.sidebar.caption(
            f"⚠️ {warning}"
        )


# ============================================================
# MAIN HEADER
# ============================================================

st.markdown(
    '<div class="main-title">'
    'Monday.com BI Agent'
    '</div>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="sub-title">'
    'Generates real-time business intelligence, '
    'pipeline reports, and leadership briefs '
    'from Monday.com.'
    '</div>',
    unsafe_allow_html=True,
)


# ============================================================
# VALIDATION
# ============================================================

if not monday_api_key:

    st.warning(
        "Please enter your Monday.com API key."
    )

    st.stop()


if not deals_board_id or not work_orders_board_id:

    st.warning(
        "Please provide both Monday.com Board IDs."
    )

    st.stop()


if not llm_api_key:

    st.warning(
        f"Please provide your {provider} API key."
    )

    st.stop()


if deals_df is None or orders_df is None:

    error_message = None

    if isinstance(deals_dq, dict):

        error_message = deals_dq.get("error")

    st.error(
        "Unable to load Monday.com data."
        + (
            f"\n\n{error_message}"
            if error_message
            else ""
        )
    )

    st.stop()


# ============================================================
# SESSION STATE
# ============================================================

if "ui_messages" not in st.session_state:

    st.session_state.ui_messages = []


# ============================================================
# HELPER: CREATE ENGINE
# ============================================================

def create_engine():

    provider_map = {
        "Groq": "groq",
        "Gemini (Google)": "gemini",
        "OpenAI": "openai",
    }

    return BIQueryEngine(

        monday_api_key=monday_api_key,

        deals_board_id=deals_board_id,

        work_orders_board_id=work_orders_board_id,

        llm_api_key=llm_api_key,

        model_name=model_name,

        provider=provider_map[provider],

        deals_df=deals_df,

        work_orders_df=orders_df,

        deals_dq=deals_dq,

        work_orders_dq=orders_dq,

        langsmith_api_key=(
            langsmith_api_key
            if langsmith_api_key
            else None
        ),

        langsmith_project=langsmith_project,
    )


# ============================================================
# TABS
# ============================================================

tab1, tab2, tab3 = st.tabs(
    [
        "💬 BI Chat Agent",
        "📊 Leadership Update Hub",
        "🔎 Raw Data Auditor",
    ]
)


# ============================================================
# TAB 1 — CHAT
# ============================================================

with tab1:

    st.markdown(
        "## Executive Conversational Assistant"
    )

    st.markdown(
        "Ask anything about sales metrics, "
        "pipeline size, project status, "
        "billing timelines, or "
        "cross-board relationships."
    )

    # Display history
    for message in st.session_state.ui_messages:

        with st.chat_message(
            message["role"]
        ):

            st.markdown(
                message["content"]
            )

    # Chat input
    user_query = st.chat_input(
        "Enter your business intelligence question..."
    )

    if user_query:

        # Show user message
        with st.chat_message("user"):

            st.markdown(
                user_query
            )

        st.session_state.ui_messages.append(
            {
                "role": "user",
                "content": user_query,
            }
        )

        # Convert previous messages
        lc_history = []

        for message in (
            st.session_state.ui_messages[:-1]
        ):

            if message["role"] == "user":

                lc_history.append(
                    HumanMessage(
                        content=message["content"]
                    )
                )

            else:

                lc_history.append(
                    AIMessage(
                        content=message["content"]
                    )
                )

        # Run agent
        with st.spinner(
            "Analyzing business data..."
        ):

            try:

                engine = create_engine()

                response_text = engine.run(
                    user_query,
                    chat_history=lc_history,
                )

                with st.chat_message(
                    "assistant"
                ):

                    st.markdown(
                        response_text
                    )

                st.session_state.ui_messages.append(
                    {
                        "role": "assistant",
                        "content": response_text,
                    }
                )

            except Exception as e:

                error_message = str(e)

                if (
                    "RESOURCE_EXHAUSTED"
                    in error_message
                    or "429"
                    in error_message
                ):

                    st.error(
                        "⚠️ API quota or rate limit reached. "
                        "Try another provider or model."
                    )

                elif (
                    "tool_calling"
                    in error_message.lower()
                ):

                    st.error(
                        "⚠️ This model does not support "
                        "the tool-calling workflow required "
                        "by this BI agent. "
                        "Select another model."
                    )

                else:

                    st.error(
                        f"Agent encountered an error:\n\n"
                        f"{error_message}"
                    )


# ============================================================
# TAB 2 — LEADERSHIP REPORT
# ============================================================

with tab2:

    st.markdown(
        "## Leadership Update Hub"
    )

    st.markdown(
        "Generate a presentation-ready executive overview "
        "of sales, execution, billing, and strategic risks."
    )

    if st.button(
        "Generate Executive Briefing",
        type="primary",
    ):

        report_query = """
Prepare an executive summary for leadership using the available
Deals and Work Orders datasets.

Structure the response using these sections:

## 1. SALES PIPELINE & FORECAST

Include:
- total deal value
- deal status distribution
- wins versus other statuses
- sector performance

## 2. WORK ORDERS & EXECUTION

Include:
- execution status distribution
- total work order value
- major operational observations

## 3. FINANCIAL HEALTH

Include relevant:
- billed values
- collected values
- receivables
- amounts pending billing

Use only columns that actually exist in the dataset.

## 4. KEY STRATEGIC FINDINGS

Identify:
- major opportunities
- operational risks
- financial risks
- important data quality caveats

Keep the report concise, professional, and suitable for senior leadership.
Use markdown headings, bullets, and tables where useful.
"""

        with st.spinner(
            "Generating executive briefing..."
        ):

            try:

                engine = create_engine()

                report_content = engine.run(
                    report_query
                )

                st.markdown("---")

                st.markdown(
                    report_content
                )

                st.download_button(
                    label="Download Report (Markdown)",
                    data=report_content,
                    file_name=(
                        "skylark_leadership_brief.md"
                    ),
                    mime="text/markdown",
                )

            except Exception as e:

                st.error(
                    f"Failed to generate briefing:\n\n{e}"
                )


    # --------------------------------------------------------
    # PIPELINE VISUALS
    # --------------------------------------------------------

    st.markdown("---")

    st.markdown(
        "### Dynamic Pipeline Visuals"
    )

    if not deals_df.empty:

        col1, col2 = st.columns(2)

        # Sector contribution
        with col1:

            st.markdown(
                "**Sales Segment Contribution**"
            )

            required_cols = [
                "Sector/service",
                "Masked Deal value",
            ]

            if all(
                col in deals_df.columns
                for col in required_cols
            ):

                sector_data = (
                    deals_df
                    .groupby(
                        "Sector/service",
                        dropna=False,
                    )[
                        "Masked Deal value"
                    ]
                    .sum()
                    .reset_index()
                )

                st.bar_chart(
                    sector_data,
                    x="Sector/service",
                    y="Masked Deal value",
                )

            else:

                st.info(
                    "Required sector/value columns "
                    "are not available."
                )

        # Status split
        with col2:

            st.markdown(
                "**Deal Status Split**"
            )

            if (
                "Deal Status"
                in deals_df.columns
            ):

                status_data = (
                    deals_df[
                        "Deal Status"
                    ]
                    .value_counts(
                        dropna=False
                    )
                    .reset_index()
                )

                status_data.columns = [
                    "Deal Status",
                    "Count",
                ]

                st.bar_chart(
                    status_data,
                    x="Deal Status",
                    y="Count",
                )


# ============================================================
# TAB 3 — RAW DATA
# ============================================================

with tab3:

    st.markdown(
        "## Raw Data Auditor"
    )

    st.markdown(
        "Inspect the normalized Monday.com datasets "
        "used by the BI agent."
    )

    col1, col2 = st.columns(2)

    # --------------------------------------------------------
    # DEALS
    # --------------------------------------------------------

    with col1:

        st.subheader(
            "Sales Deals Board"
        )

        st.metric(
            "Total Rows",
            len(deals_df),
        )

        st.dataframe(
            deals_df.head(50),
            use_container_width=True,
        )

        st.markdown(
            "#### Missing Data Profile"
        )

        st.json(
            deals_dq.get(
                "missing_pct",
                {},
            )
        )

        st.markdown(
            "#### Warnings"
        )

        warnings = deals_dq.get(
            "warnings",
            [],
        )

        if warnings:

            for warning in warnings:

                st.warning(warning)

        else:

            st.success(
                "No critical warnings detected."
            )

    # --------------------------------------------------------
    # WORK ORDERS
    # --------------------------------------------------------

    with col2:

        st.subheader(
            "Work Orders Board"
        )

        st.metric(
            "Total Rows",
            len(orders_df),
        )

        st.dataframe(
            orders_df.head(50),
            use_container_width=True,
        )

        st.markdown(
            "#### Missing Data Profile"
        )

        st.json(
            orders_dq.get(
                "missing_pct",
                {},
            )
        )

        st.markdown(
            "#### Warnings"
        )

        warnings = orders_dq.get(
            "warnings",
            [],
        )

        if warnings:

            for warning in warnings:

                st.warning(warning)

        else:

            st.success(
                "No critical warnings detected."
            )