# Hackathon Solution: Deterministic Business Intelligence from Multi-Source Data

## Overview

This solution extracts deterministic answers to business questions from complex enterprise synthetic data using a **hybrid approach** that combines template-driven SQL queries with selective Retrieval-Augmented Generation (RAG). The system is **agentic** and **context-aware**, routing questions to appropriate data sources based on the question's nature.

## Core Approach

### Hybrid RAG + Structured Answering

The solution uses a **two-tier strategy**:

1. **Template-Driven SQL (Primary)**: Pre-defined SQL templates for questions that can be answered from structured data (Parquet tables)
2. **Selective RAG (Secondary)**: LLM-powered retrieval and generation for questions requiring unstructured data (PDFs, logs)

### Key Principles

- **Deterministic Outputs**: Even when using non-deterministic LLMs, the system produces reliable, reproducible answers
- **Context-Aware Routing**: Intelligent agents determine whether a question needs SQL, RAG, or both
- **Template Reusability**: SQL templates are designed to be reusable across similar question patterns

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Question Input                             │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              Context-Aware Router                             │
│  (Determines: SQL-only, RAG-only, or Hybrid)                 │
└──────┬──────────────────────────────┬───────────────────────┘
       │                              │
       ▼                              ▼
┌──────────────┐            ┌──────────────────┐
│ SQL Templates│            │   RAG Pipeline    │
│  (DuckDB)    │            │  (LanceDB + LLM) │
└──────┬───────┘            └─────────┬────────┘
       │                              │
       └──────────┬───────────────────┘
                  ▼
         ┌─────────────────┐
         │  Answer Format  │
         │  (CSV Output)   │
         └─────────────────┘
```

## How to Generate Output

### Prerequisites

1. **Data Setup**: Ensure the dataset is downloaded and placed in `data/antm/data/`
2. **Environment**: Set up Python virtual environment and install dependencies
3. **Database**: DuckDB database will be created automatically on first run
4. **Embeddings**: LanceDB indexes will be created automatically for PDFs and logs

### Step-by-Step Execution

#### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

#### 2. Generate Training Answers (Validation)

```bash
PYTHONPATH=/Users/utkarshparekh/antm python3 backend/src/training/run_structured.py
```

Output: `data/output/submissions/training_structured.csv`

#### 3. Generate Round 1 Answers

```bash
PYTHONPATH=/Users/utkarshparekh/antm python3 backend/src/round1/run_structured.py
```

Output: `data/output/submissions/round1_structured.csv`

#### 4. Generate Round 2 Answers

```bash
PYTHONPATH=/Users/utkarshparekh/antm python3 backend/src/round2/run_structured.py
```

Output: `data/output/submissions/round2_structured.csv`

#### 5. Build Final Submission

```bash
PYTHONPATH=/Users/utkarshparekh/antm python3 scripts/build_submission_from_structured.py
```

Output: `submission.csv` (final format for leaderboard)

### Complete Workflow

```bash
# Run all rounds sequentially
python3 backend/src/training/run_structured.py
python3 backend/src/round1/run_structured.py
python3 backend/src/round2/run_structured.py
python3 scripts/build_submission_from_structured.py
```

## Technology Stack

### Core Technologies

| Technology | Purpose | Why Chosen |
|------------|---------|-----------|
| **DuckDB** | Analytical queries on Parquet files | Fast columnar analytics, SQL interface, zero-copy reads |
| **LanceDB** | Vector database for semantic search | Efficient embedding storage, fast similarity search |
| **Polars** | High-performance DataFrame operations | 10-100x faster than Pandas, lazy evaluation |
| **LangGraph** | Multi-step agentic workflows | Orchestrates complex reasoning chains |
| **DSPy** | LLM programming framework | Structured prompts, automatic optimization |
| **OpenRouter** | LLM API access | Unified interface to multiple models (GPT-4, Claude, etc.) |

### Data Sources

| Source Type | Format | Count | Purpose |
|-------------|--------|-------|---------|
| Structured | Parquet | 24 tables | Core business metrics, transactions, inventory |
| Unstructured | PDF | 100K+ | Purchase orders, compliance documents, reports |
| Semi-structured | JSONL logs | 19 files | Application events, system logs, audit trails |

## Python Libraries and Their Purposes

### Core Data Processing

| Library | Version | Purpose | Usage |
|---------|---------|---------|-------|
| `duckdb` | Latest | Analytical database engine | Execute SQL queries on Parquet files, create views |
| `polars` | Latest | DataFrame operations | High-performance data manipulation, transformations |
| `lancedb` | Latest | Vector database | Store and search document embeddings |
| `pyarrow` | Latest | Parquet I/O | Read/write Parquet files efficiently |

### LLM and AI

| Library | Version | Purpose | Usage |
|---------|---------|---------|-------|
| `openai` | Latest | OpenAI API client | Access GPT-4, GPT-3.5 for RAG and reasoning |
| `openrouter` | Latest | OpenRouter API | Unified access to multiple LLM providers |
| `langchain` | Latest | LLM orchestration | Chain prompts, manage context |
| `langgraph` | Latest | Agent workflows | Build multi-step reasoning pipelines |
| `dspy` | Latest | LLM programming | Structured prompt engineering, optimization |

### Document Processing

| Library | Version | Purpose | Usage |
|---------|---------|---------|-------|
| `pypdf` | Latest | PDF parsing | Extract text from PDF documents |
| `pdfplumber` | Latest | Advanced PDF parsing | Extract tables, structured data from PDFs |
| `sentence-transformers` | Latest | Embedding generation | Create vector embeddings for semantic search |

### Utilities

| Library | Version | Purpose | Usage |
|---------|---------|---------|-------|
| `python-dotenv` | Latest | Environment variables | Load API keys, configuration |
| `pydantic` | Latest | Data validation | Validate question schemas, observation formats |
| `typing-extensions` | Latest | Type hints | Enhanced type annotations for Python 3.8+ |

## Solution Components

### 1. Question Parser (`backend/src/questions/parser.py`)

**Purpose**: Parse markdown question files to extract slugs, questions, and observation schemas

**Technology**: Regular expressions, JSON parsing

**Input**: Markdown files with question blocks
**Output**: Structured `QuestionBlock` objects

### 2. SQL Templates (`backend/src/round1/sql_templates.py`, `backend/src/round2/sql_templates.py`)

**Purpose**: Pre-defined SQL queries for deterministic answers

**Technology**: DuckDB SQL, template registration system

**Key Features**:
- Reusable templates mapped to question slugs
- Observation mapping for output formatting
- Handles edge cases (NULLs, rounding, formatting)

### 3. DuckDB Loader (`backend/src/data/duckdb_loader.py`)

**Purpose**: Manage DuckDB connections and register Parquet tables as views

**Technology**: DuckDB Python API

**Features**:
- Automatic view registration
- Connection pooling
- Query execution with error handling

### 4. RAG Pipeline (`backend/src/retrieval/`)

**Purpose**: Retrieve relevant documents and generate answers using LLMs

**Components**:
- **Planner** (`planner.py`): Determines which documents/logs are needed
- **Search** (`search.py`): Semantic search using LanceDB
- **LLM Clients** (`backend/src/core/llm_clients.py`): Unified LLM API interface

**Technology**: LanceDB, OpenAI/OpenRouter, LangChain

### 5. Structured Output Generator (`backend/src/*/run_structured.py`)

**Purpose**: Execute templates, format results, generate CSV output

**Technology**: CSV writer, template execution

**Features**:
- Numeric formatting (trailing zeros, precision)
- JSON encoding for lists
- Row index management
- Error handling with fallback to empty values

### 6. Submission Builder (`scripts/build_submission_from_structured.py`)

**Purpose**: Merge outputs from all rounds into final submission format

**Technology**: CSV manipulation

**Output**: `submission.csv` with all 50 questions

## Approach Details

### Template-Driven SQL

**When Used**: Questions answerable from structured data (Parquet tables)

**Example Template**:
```sql
-- Question: "the quarter that succeeds most"
WITH quarterly AS (
  SELECT
    dd.d_year,
    dd.d_qoy,
    SUM(ss_net_profit) AS net_profit
  FROM store_sales ss
  JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
  GROUP BY dd.d_year, dd.d_qoy
)
SELECT CONCAT(d_year, 'Q', d_qoy) AS successful_quarter
FROM quarterly
ORDER BY net_profit DESC
LIMIT 1
```

**Benefits**:
- Deterministic results
- Fast execution
- Reliable and reproducible
- No LLM costs

### Selective RAG

**When Used**: Questions requiring information from PDFs or logs

**Process**:
1. **Planning**: LLM analyzes question to identify needed documents
2. **Retrieval**: Semantic search finds relevant PDFs/logs
3. **Extraction**: LLM extracts specific information
4. **Synthesis**: Combine information from multiple sources
5. **Formatting**: Convert to required output format

**Example**: "Which approver has the highest unsigned purchase orders?"
- Searches PDFs for purchase order documents
- Extracts approver signatures
- Calculates totals
- Returns formatted answer

### Context-Aware Routing

The system uses intelligent routing to determine the best approach:

- **SQL-only**: Structured metrics, aggregations, joins
- **RAG-only**: Document-based questions, compliance checks
- **Hybrid**: Questions requiring both structured data and documents

## Deterministic Output Formatting

### Numeric Formatting

- Uses `.15g` format to preserve precision
- Adds trailing zero for single decimal place (e.g., `-32798.3` → `-32798.30`)
- Handles Decimal types from DuckDB

### List Formatting

- JSON encoding for list values (e.g., `[10, 11, 12]`)
- Preserves order and structure

### String Formatting

- As-is for text values
- Proper encoding for special characters

## Performance Optimizations

1. **Lazy Evaluation**: Polars lazy frames for efficient query planning
2. **Vector Indexing**: Pre-computed embeddings for fast semantic search
3. **Connection Pooling**: Reuse DuckDB connections
4. **Batch Processing**: Process multiple questions efficiently

## Error Handling

- **Template Missing**: Returns empty row
- **SQL Errors**: Logs warning, returns empty row
- **RAG Failures**: Falls back to empty or partial answer
- **Format Errors**: Validates before writing to CSV

## Future Improvements

1. **Knowledge Graphs**: Model entities and relationships for multi-hop reasoning
2. **Hierarchical Reasoning Models**: Advanced AI architectures for complex reasoning
3. **Embedding Management**: Enterprise-grade vector database infrastructure
4. **Caching**: Cache frequent queries and RAG results
5. **Validation**: Automated testing of template correctness

## Key Learnings

1. **Deterministic Systems with LLMs**: Possible with proper architecture and selective use
2. **Template-Driven > LLM-Generated SQL**: More reliable for structured queries
3. **RAG for Unstructured Data**: Essential for document-based questions
4. **Context-Aware Agents**: Critical for routing questions appropriately
5. **Formatting Matters**: Strict output formatting required for evaluator compatibility

---

## Quick Reference

**Generate all outputs:**
```bash
python3 backend/src/training/run_structured.py
python3 backend/src/round1/run_structured.py
python3 backend/src/round2/run_structured.py
python3 scripts/build_submission_from_structured.py
```

**Output location:** `submission.csv`

**Questions location:** `data/input/business_questions/`

**Templates location:** `backend/src/*/sql_templates.py`

