# Procurely — Software Requirements Specification

**Version:** 1.0  
**Project:** AI-Powered Procurement Assistant  
**Purpose:** AI Engineer Internship Assessment  
**Source:** `[Internship] Assessment for AI Engineer Candidates.docx`, pp. 1–3

See the [final traceability matrix](assessment.md) for implementation status and evidence. This document preserves the original planning checklist.

## 1. Project Overview

Procurely is a prototype conversational AI assistant for procurement professionals. It enables users to ask natural-language questions about large purchases made by the State of California and receive accurate, relevant answers derived from the provided procurement dataset.

The assistant must translate user requests into MongoDB queries or aggregation pipelines, execute them against the database, and formulate answers based on the retrieved results. The goal is to demonstrate the feasibility and effectiveness of an LLM-powered agent for procurement information retrieval.

## 2. Mandatory Functional Requirements

### 2.1 Data Preparation

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| FR-01 | Use the specified State of California procurement CSV dataset from Kaggle as the primary knowledge source. | The application answers questions using records from the supplied dataset. |
| FR-02 | Load the CSV dataset into MongoDB. | An import process successfully stores the procurement records in MongoDB. |
| FR-03 | Explore the dataset and understand its structure, features, and content. | The schema, relevant fields, data types, and important data relationships or limitations are identified and documented. |

### 2.2 AI Agent

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| FR-04 | Use a Large Language Model (LLM) to interpret natural-language questions. | Users can ask procurement questions without writing database queries. |
| FR-05 | Translate user questions into accurate and efficient MongoDB queries or aggregation pipelines. | Generated queries use the actual database schema and return results consistent with the requested calculation, filtering, or grouping. |
| FR-06 | Use an agentic framework such as LangChain, LangGraph, or a similar SDK. | Agent logic is structured into identifiable query generation, retrieval, and answer formulation stages. |
| FR-07 | Execute generated queries against MongoDB. | The agent retrieves real database results for supported questions. |
| FR-08 | Formulate clear, relevant answers from retrieved results. | Final answers accurately reflect the query results and explain them in natural language. |

### 2.3 Conversational Interface

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| FR-09 | Provide a conversational interface for asking procurement questions. | A user can enter a natural-language question and view the assistant's answer. |
| FR-10 | Calculate the total number of orders created within a specified period, such as a month or quarter. | The assistant applies the requested time period and returns the correct order count using the dataset's order definition. |
| FR-11 | Identify the quarter with the highest spending. | The assistant aggregates spending by quarter and identifies the correct highest-spending quarter for the requested scope. |
| FR-12 | Analyze the most frequently ordered line items. | The assistant groups and ranks line items using an appropriate frequency definition. |
| FR-13 | Support additional relevant procurement questions beyond the listed examples. | The prototype demonstrates additional supported queries, including analytical questions involving the actual dataset fields. |

## 3. Mandatory Technical Requirements

| ID | Requirement |
|---|---|
| TR-01 | Maintain separate frontend and backend codebases. |
| TR-02 | Develop the backend using a Python-based framework, such as FastAPI, Flask, or Django. |
| TR-03 | Use MongoDB as the database management system for the procurement dataset. |
| TR-04 | Use an LLM of the developer's choice. OpenAI, Anthropic, Google, and open-source models are permitted. |
| TR-05 | Use an agentic framework or equivalent SDK to organize the agent workflow. |
| TR-06 | Choose any suitable frontend technology, such as React, Vue, Angular, or vanilla HTML/CSS/JavaScript. |

The assessment does not mandate a particular frontend framework, Python framework, LLM provider, or agentic SDK beyond these constraints.

## 4. Mandatory Evaluation Requirements

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| EV-01 | Test the assistant with a variety of sample procurement questions. | Tests cover time-based counts, spending analysis, frequently ordered items, and additional relevant inquiries. |
| EV-02 | Evaluate generated database query accuracy and efficiency. | Generated queries are checked against expected database behavior and assessed for efficiency. |
| EV-03 | Evaluate the correctness and relevance of final answers. | Responses are compared with verified expected results from the dataset. |
| EV-04 | Evaluate complex or multi-step questions. | Testing includes requests requiring multiple filters, aggregations, calculations, or retrieval steps as appropriate. |

Suggested evaluation approach: maintain a set of natural-language questions with independently verified expected results, compare the agent's query and final answer against those results, and record execution time and observed failures. The assessment does not specify a required number of test cases, an accuracy threshold, or a numerical latency target.

## 5. Required Deliverables

### DEL-01 — GitHub Repository

- [ ] Complete, working, well-documented source code.
- [ ] Separate frontend and backend codebases.
- [ ] Submit a link to the GitHub repository.

Recommended supporting documentation: setup instructions, environment-variable configuration, dataset import instructions, application architecture, and evaluation results.

### DEL-02 — Video Demonstration

- [ ] Record a video lasting **5–8 minutes**.
- [ ] Demonstrate the final application and its main features.
- [ ] Provide a walkthrough of the code implementation.
- [ ] Explain the key design choices.

**Disqualification rule:** Any video longer than 8 minutes will be disqualified.

### DEL-03 — Submission Deadline

- [ ] Submit the complete deliverables within **7 days of receiving the assessment**.

The exact calendar deadline depends on the actual receipt time and must be confirmed from the original assessment communication.

## 6. Recommended Implementation Requirements (Not Mandatory)

These are proposed engineering improvements, not additional requirements imposed by the assessment issuer.

| ID | Recommendation |
|---|---|
| REC-01 | Use a reproducible import script; validate data types, missing values, dates, currency amounts, and duplicate records before querying. |
| REC-02 | Provide the agent with the verified collection schema, field descriptions, and relevant business definitions. Do not invent fields or values. |
| REC-03 | Use a read-only MongoDB account and validate generated operations against an allowlist. Prevent write or administrative operations and enforce query time and result limits. |
| REC-04 | Handle ambiguous questions by requesting clarification, and handle unsupported questions, empty results, invalid queries, and service failures without fabricating answers. |
| REC-05 | Return useful analytical details, such as the selected period, units, filters, or supporting calculations, when needed to interpret the answer. |
| REC-06 | Protect API keys and database credentials through environment variables; provide an example configuration without real secrets. |
| REC-07 | Keep agent logic, database access, API handling, and UI components modular and testable. |
| REC-08 | Optimize database queries using appropriate indexes, projections, filters, and aggregation stages based on the actual workload. |
| REC-09 | Log sanitized query execution outcomes and errors for debugging and evaluation. |
| REC-10 | Provide an accessible, responsive chat UI with clear loading, error, and empty states. |

## 7. Suggested Data and Query Flow

```text
Procurement CSV -> Data Import -> MongoDB

User Question -> Frontend -> Python Backend -> LLM Agent
                                                |
                                         Generate Query
                                                |
                                  Validate and Execute Query
                                                |
                                             MongoDB
                                                |
                                      Retrieved Query Results
                                                |
                                        Formulate Answer
                                                |
                                    Backend -> Frontend -> User
```

Query validation is a recommended safety control. The required core flow is natural-language interpretation, MongoDB query generation, execution, and response formulation.

## 8. Scope Boundaries and Open Decisions

- The project is a working prototype, not a complete procurement management or purchasing system.
- The procurement CSV is the primary knowledge source. Exact collection names, field names, data types, date semantics, order identifiers, spending definitions, and line-item identifiers must be confirmed through dataset exploration.
- The original assessment links to [Large Purchases by the State of CA](https://www.kaggle.com/datasets/sohier/large-purchases-by-the-state-of-ca).
- The frontend framework, Python framework, LLM provider, and agentic SDK remain implementation decisions within the allowed technical constraints.
- Authentication, persistent chat history, dashboards, charts, deployment, RAG/vector search, and multi-agent orchestration are not explicitly required by the assessment. They may be considered after the mandatory functionality is complete.
- Creativity and innovation are encouraged, but must not compromise the accuracy or completeness of the required solution.

## 9. Definition of Done

- [ ] The specified CSV dataset is loaded into MongoDB and the schema is understood.
- [ ] The frontend and Python backend are separate and functional.
- [ ] An LLM-backed agent using an agentic framework generates and executes MongoDB queries.
- [ ] The assistant provides accurate, data-grounded natural-language answers.
- [ ] All three explicitly requested analytical query examples work.
- [ ] Additional procurement inquiries and complex or multi-step questions are demonstrated and tested.
- [ ] Query accuracy, efficiency, and answer correctness are evaluated.
- [ ] The complete source code is documented and available through a GitHub repository link.
- [ ] The demonstration video is 5–8 minutes long and covers features, implementation, and design choices.
- [ ] Both deliverables are submitted within the assessment's seven-day window.
