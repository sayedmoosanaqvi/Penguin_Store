# Penguin Store — Agentic AI E-Commerce Platform

A full-stack B2C and B2B e-commerce platform integrating multimodal product discovery (photo, voice, and conversational search), agentic workflow orchestration, and Model Context Protocol (MCP) tooling under low-cost cloud hosting constraints.

- **Live Web Application:** [https://penguinstore.co](https://penguinstore.co)

---

## Final Year Project Report

- [View FYP Report on GitHub](./Penguin_Store_FYP_Report.pdf)
- [Open Report Directly in Browser (CDN)](https://cdn.jsdelivr.net/gh/sayedmoosanaqvi/Penguin_Store@main/Penguin_Store_FYP_Report.pdf)
- [Download Raw PDF](https://raw.githubusercontent.com/sayedmoosanaqvi/Penguin_Store/main/Penguin_Store_FYP_Report.pdf)

**Academic Details:**
- **Title:** *Penguin Store: Orchestrating E-Commerce Workflows through Agentic AI Systems*
- **Authors:** Syed Moosa Raza & Ahmad Shahzad
- **Supervision:** Syed Anwar Mehdi (Supervisor) & Bilal Shabbir Qaiser (Co-Supervisor)
- **Institution:** Department of Computer Science, COMSATS University Islamabad, Sahiwal Campus

---

## Key Features & Architecture

- **Multimodal Product Search:** Live camera image search powered by ResNet-50 embeddings (ONNX Runtime) and `pgvector` similarity retrieval, alongside voice input and text search.
- **Multi-Agent Assistant (LangGraph):** Supervisor agent routing user queries across specialized agents for product discovery, order tracking, cart operations, and store policy retrieval (RAG).
- **Model Context Protocol (MCP) Server:** JSON-RPC 2.0 MCP endpoint exposing 13 tools with scoped API keys and audit logging so external AI agents can search the catalogue, manage carts, and inspect orders.
- **Commerce & Payments:** Product catalogue, interactive 3D product viewer, cart and checkout flow with Stripe integration (test mode), JWT authentication, role-based access control, and rate limiting.
- **Automated Testing:** 54 `pytest` test cases covering order processing, access control, MCP protocol compliance, and checkout concurrency.

---

## Tech Stack

- **Frontend:** Flutter (Web & Android), Dart, Provider, `go_router`
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic
- **Database & Vector Search:** Supabase PostgreSQL, `pgvector`
- **AI & ML:** LangGraph, LangChain, ONNX Runtime (ResNet-50)
- **Deployment & Testing:** GitHub Pages, Render, `pytest`

---

## Repository Structure

- `lib/` — Flutter client application (Web & Android)
- `backend/` — FastAPI server, LangGraph multi-agent system, ONNX visual search, and MCP server
- `test/` — Automated test suites
- `docs/` — Architecture and technical documentation
- `Penguin_Store_FYP_Report.pdf` — Complete Final Year Project thesis report
