"""Chapters 1-4 of the Penguin Store Final / External Evaluation Report.

Every endpoint count, table name, model name, algorithm and metric in this module
was read directly from D:\\Penguin_Store on 16 December 2026 and, where it is a
measurement, produced by running the project.
"""

CH1 = {
    "num": "1",
    "title": "Introduction",
    "blocks": [
        ("p", "This chapter provides an overview of the Penguin Store project. It introduces the "
              "idea and the outcome of the work, explains how the project relates to the courses "
              "studied during the BS Computer Science programme, describes the technical background "
              "of AI-assisted commerce, reviews related research and products, and finally presents "
              "the methodology and software life cycle that were followed to build the system."),

        ("h2", "1.1 Brief"),
        ("p", "Penguin Store is a cross-platform online store in which artificial intelligence is "
              "part of every step of the shopping journey rather than an add-on. A customer can find "
              "a product by typing, by speaking, by taking a photo or by chatting with an autonomous "
              "shopping agent called CTRL-X. Products can be inspected as interactive 3D models, "
              "bought individually or in wholesale quantities, and paid for through Stripe or Cash on "
              "Delivery. Behind the scenes, each order line is routed either to the in-house warehouse "
              "or to an external dropshipping supplier."),
        ("p", "The outcome of the project is a working, publicly deployed product. The Flutter web "
              "build is served at https://penguinstore.co, the FastAPI back end runs on a 512 MB cloud "
              "instance, and the data layer is a managed Supabase PostgreSQL database with the "
              "pgvector extension. At the time of this report the live catalogue holds 148 active "
              "products across 20 categories, 13 of which carry interactive 3D models."),
        ("p", "The distinguishing capability of the platform is that it treats an AI agent as a "
              "first-class customer. In addition to the human-facing application, Penguin Store "
              "publishes a **Model Context Protocol (MCP) server**: an open, standards-based JSON-RPC "
              "2.0 interface through which an external agent can browse the catalogue, verify review "
              "authenticity, obtain authoritative wholesale pricing and submit a formal quotation "
              "request. This is described in detail in Section 4.5 and Section 5.4."),
        ("p", "The main capabilities delivered by the project are:"),
        ("bullets", [
            "**Multimodal discovery** \u2014 keyword, voice, photograph and conversational search over "
            "one ranking engine.",
            "**CTRL-X agentic concierge** \u2014 a LangGraph supervisor routing to five specialist "
            "agents that answer only from live database tools.",
            "**Hybrid B2C and B2B commerce** \u2014 editions, add-ons, MOQ wholesale tiers and a formal "
            "Request for Quotation workflow.",
            "**Hybrid fulfilment** that routes each order line to the warehouse or to a dropship "
            "supplier.",
            "**Review intelligence** that summarises genuine reviews and flags suspicious ones.",
            "**Interactive 3D showcase** with automatic GLB texture optimisation.",
            "**MCP server** that lets external AI agents use the store through a standard protocol.",
        ]),
        ("figure", "fig_1_1.png", "Figure 1.1: High-level block diagram of Penguin Store"),
        ("p", "The main tools and technologies used in the project are Flutter and Dart for the "
              "client; Python 3.13, FastAPI 0.134, SQLAlchemy 2.0 and Pydantic 2.12 for the server; "
              "Supabase PostgreSQL with pgvector for relational and vector data; LangGraph and "
              "LangChain with Groq-hosted open-weight language models for the agent layer; ONNX "
              "Runtime with FastEmbed for the optional local image-embedding path; Stripe for "
              "payments; Gmail SMTP for e-mail notifications and Firebase for client messaging; and "
              "pytest for automated testing."),

        ("h2", "1.2 Relevance to Course Modules"),
        ("p", "The project draws directly on the core modules of the BS Computer Science programme. "
              "Table 1.1 maps each module to the part of Penguin Store in which it was applied."),
        ("table", "Table 1.1: Relevance of the project to course modules",
         ["Course module", "Application in Penguin Store"],
         [["Programming Fundamentals / OOP", "Dart and Python class design, repository and service layers"],
          ["Data Structures and Algorithms", "Ranking, rank fusion, LRU caches, striped locks, time-decay scoring"],
          ["Database Systems", "Normalised PostgreSQL schema, indexing, stored procedures, row-level security"],
          ["Software Engineering", "Iterative life cycle, SRS and SDD artefacts, traceability matrix"],
          ["Web Technologies", "REST and JSON-RPC API design, CORS, responsive Flutter web client"],
          ["Computer Networks", "HTTPS transport, port-blocking fallback, rate limiting, webhooks"],
          ["Artificial Intelligence", "Multi-agent orchestration, grounded retrieval, tool calling"],
          ["Machine Learning / Vision", "Image embeddings, cosine similarity, collaborative filtering"],
          ["Information Security", "bcrypt, JWT, RBAC, OWASP API hardening, audit logging"],
          ["Human Computer Interaction", "Dark-mode-first responsive UI, voice and camera interaction"]],
         [2.0, 4.0]),

        ("h2", "1.3 Project Background"),
        ("p", "Four strands of background work motivate the design of Penguin Store."),
        ("h3", "1.3.1 Conversational Agents and Large Language Models"),
        ("p", "Large language models can hold a natural conversation but have no knowledge of a "
              "particular shop's live stock or prices, and will confidently invent them when asked. "
              "This failure mode, commonly called hallucination, is unacceptable in commerce: a "
              "fabricated price is a mis-sold product and a fabricated stock level is an order that "
              "cannot be fulfilled. The ReAct pattern [1] interleaves reasoning with tool calls so "
              "that an agent retrieves facts instead of recalling them, and Retrieval-Augmented "
              "Generation [2] formalises the same idea for textual knowledge by conditioning "
              "generation on retrieved passages."),
        ("p", "Penguin Store adopts both patterns and hardens them. The language model never supplies "
              "a price, a stock level or an order status; it only composes language around values "
              "returned by deterministic Python functions that query the database. The division of "
              "responsibility is deliberate and is the single most important design decision in the "
              "agent layer: the model is responsible for understanding the request and phrasing the "
              "answer, while the tool layer is solely responsible for facts. Section 5.1.1 describes "
              "the resulting control flow and Section 6.1.3 reports the tests that verify it."),
        ("h3", "1.3.2 Content-Based Image Retrieval"),
        ("p", "Content-based image retrieval represents an image as a numeric vector and compares "
              "vectors by cosine similarity, so that visual similarity becomes an arithmetic question. "
              "Deep residual networks [3] made this practical by training very deep convolutional "
              "models whose penultimate layer yields a transferable descriptor; a ResNet-50 produces a "
              "2048-dimensional vector well suited to product photographs. Later vision-language "
              "models such as CLIP [4] aligned images and text in a shared space, which allows a "
              "photograph and a written description to be compared directly."),
        ("p", "Two practical problems follow. The first is storage and search: a catalogue of several "
              "hundred products needs an indexed vector column, which the pgvector extension [18] "
              "provides inside PostgreSQL so that no separate vector database is required. The second "
              "is memory, and it proved decisive in this project. Loading a ResNet-50 inside the "
              "application process exceeds the 512 MB budget of the free hosting tier, so the system "
              "had to obtain visual understanding without holding model weights locally. The hybrid "
              "retrieval design that resulted is described in Section 5.1.2 and is one of the "
              "project's main engineering contributions."),
        ("h3", "1.3.3 Recommendation and Trust"),
        ("p", "Recommender systems raise basket size, and neighbourhood collaborative filtering [9] "
              "remains a strong and, importantly, explainable baseline for catalogues of moderate size: "
              "a recommendation can always be justified by the orders that produced it. Its weakness is "
              "the cold-start problem, because a customer with no purchase history has no neighbours."),
        ("p", "Recommendations and star ratings are, however, only as useful as the reviews beneath "
              "them. Research on deceptive opinion spam [10] shows that fabricated reviews are both "
              "widespread and difficult for human readers to detect, while being separable by "
              "statistical features such as lexical diversity and the distribution of sentiment terms. "
              "Penguin Store therefore pairs the recommender with a review trust engine that scores "
              "every review for authenticity, using information-theoretic and set-similarity measures "
              "[7], [8], before that review is allowed to influence a displayed rating. The engine is "
              "specified in Section 5.1.6."),
        ("h3", "1.3.4 Infrastructure Constraints of Small Retailers"),
        ("p", "Large marketplaces run recommendation and visual search on dedicated clusters with "
              "memory measured in tens of gigabytes. A small retailer in Pakistan cannot, and the "
              "subscription cost of the equivalent commercial add-ons is frequently larger than the "
              "margin on the goods being sold. This project therefore sets an explicit non-functional "
              "goal: the complete platform, including every intelligent feature, must run within a "
              "512 MB free cloud instance alongside a free managed database."),
        ("p", "The constraint is treated as a design driver rather than as a limitation. It dictated "
              "that model inference be remote, that every in-memory structure be explicitly bounded, "
              "that concurrent requests for the same data be coalesced rather than multiplied, and "
              "that the data layer tolerate a blocked PostgreSQL port by falling back to HTTPS. Each "
              "of those decisions is documented in Chapter 4 and measured in Chapter 6, and together "
              "they constitute the larger part of the engineering contribution of the project."),

        ("h2", "1.4 Literature Review"),
        ("h3", "1.4.1 Conversational Commerce Assistants"),
        ("p", "Research on conversational commerce consistently shows that assistants which retrieve "
              "from a catalogue outperform assistants that generate from parameters alone, both in "
              "factual accuracy and in the trust users place in the answer. Retrieval-Augmented "
              "Generation [2] formalises this by conditioning generation on retrieved passages, so "
              "that the generated text is anchored to a document that can be cited. ReAct [1] extends "
              "the idea from passive retrieval to active tool use, allowing a model to decide which "
              "query to issue next on the basis of what it has already observed."),
        ("p", "Commercial assistants embedded in storefronts generally fall short of this standard. "
              "They are typically scripted decision trees, which cannot answer an open question, or "
              "thin wrappers around a language model, which answer every question but cannot be "
              "trusted on price or availability. The gap this project addresses is the combination: "
              "open-ended conversation whose factual content is nonetheless guaranteed to come from "
              "the live database, with the tools that were used made visible to the shopper."),
        ("h3", "1.4.2 Visual Search Systems"),
        ("p", "Deep residual networks [3] established transferable visual descriptors, and later "
              "vision-language models such as CLIP [4] aligned images with text so that a photograph "
              "and a phrase could be compared in one space. Commercial systems including Google Lens "
              "and Amazon StyleSnap apply these ideas at scale on dedicated infrastructure, and "
              "regional marketplaces increasingly offer a camera button that performs a similar "
              "search."),
        ("p", "Two aspects of the published work were directly useful here. The first is that "
              "retrieval quality degrades gracefully rather than catastrophically as image quality "
              "falls, provided the query is enhanced before embedding; this motivated the "
              "deconvolution variants described in Section 5.1.2. The second is that honest "
              "calibration matters more to users than raw accuracy: a system that admits a weak match "
              "retains trust, whereas one that presents every result as a confident match loses it. "
              "Penguin Store therefore reports calibrated confidence tiers rather than a single "
              "percentage, and caps the score a result can receive when the evidence is weak."),
        ("h3", "1.4.3 Recommender Systems"),
        ("p", "Neighbourhood collaborative filtering [9] remains a strong and explainable baseline "
              "for catalogues of moderate size. Item-based and user-based formulations both rely on "
              "co-occurrence in transaction histories, which makes them cheap to compute and easy to "
              "justify to a shop owner. Their well-known weakness is the cold-start problem, for which "
              "this project uses an explicit popularity fallback rather than leaving the carousel "
              "empty. A complementary signal is recency: a product that sold well six months ago is "
              "not necessarily trending today, so the trending engine applies exponential time decay "
              "with a seven-day half-life, described in Section 5.1.3."),
        ("h3", "1.4.4 Interactive 3D Product Presentation"),
        ("p", "The glTF 2.0 and GLB formats [13] are the accepted web standard for transmitting "
              "product models, because they carry geometry, materials, textures and animation in a "
              "single binary container that a browser can render without conversion. Published retail "
              "studies associate interactive 3D presentation with higher conversion and fewer returns, "
              "on the condition that the model loads quickly; a model that takes ten seconds to appear "
              "is worse than a photograph. Downloaded models routinely embed 2K or 4K textures that "
              "make a file 20 to 80 MB, which motivated the texture optimiser described in "
              "Section 5.1.12."),
        ("h3", "1.4.5 Protocols for AI Agents"),
        ("p", "Before 2024 every AI-to-application integration was bespoke. A tool had to be "
              "described, authenticated and invoked differently for each AI application that wished to "
              "use it, giving N tools multiplied by M applications of integration work. The Model "
              "Context Protocol [14], published by Anthropic in November 2024 and adopted broadly "
              "through 2025 and 2026, standardises capability discovery and invocation over JSON-RPC "
              "2.0 so that the cost becomes N plus M."),
        ("p", "The protocol matters to commerce specifically because the buyer is changing. When a "
              "shopper delegates a purchase to an assistant, that assistant must obtain prices, "
              "availability and quotations from somewhere. In the absence of a published interface it "
              "scrapes pages built for human eyes, which is fragile, unauthenticated, unmetered and "
              "invisible to the retailer. A published MCP server replaces all four properties with "
              "their opposites: a typed contract, scoped credentials, enforced quotas and a complete "
              "audit trail. Very few production storefronts currently expose such an interface, which "
              "is the opportunity this project takes and the reason the server is given dedicated "
              "treatment in Sections 4.5, 5.4 and 6.3."),
        ("h3", "1.4.6 Summary of Reviewed Work"),
        ("table", "Table 1.2: Summary of reviewed literature and products",
         ["Source / System", "Main contribution", "Relation to Penguin Store"],
         [["ReAct (Yao et al., 2023)", "Interleaved reasoning and acting", "CTRL-X tool-calling loop"],
          ["RAG (Lewis et al., 2020)", "Grounding generation in retrieval", "Policy knowledge agent"],
          ["ResNet-50 (He et al., 2016)", "Deep residual image descriptors", "2048-dimensional embeddings"],
          ["CLIP (Radford et al., 2021)", "Joint image-text embedding", "Motivates multimodal fusion"],
          ["Whisper (Radford et al., 2023)", "Robust speech recognition", "Voice search transcription"],
          ["RRF (Cormack et al., 2009)", "Rank-based fusion of retrievers", "Multimodal ranking, k = 60"],
          ["Google Lens / StyleSnap", "Commercial visual search", "Comparable feature, far smaller budget"],
          ["Shopify / WooCommerce", "Extensible commerce platforms", "Paid add-ons for the same features"],
          ["MCP (Anthropic, 2024)", "Open agent-tool protocol", "Penguin Store MCP server"]],
         [1.6, 2.2, 2.2]),

        ("h2", "1.5 Analysis from Literature Review"),
        ("p", "The reviewed work shows that each capability exists somewhere, but not together and "
              "not within the budget available to a small retailer. Large marketplaces offer visual "
              "search and recommendation but not an open agent interface; commerce platforms offer "
              "extensibility but charge separately for each intelligent feature; and regional "
              "marketplaces offer neither. Table 1.3 positions Penguin Store against four "
              "representative platforms."),
        ("table", "Table 1.3: Comparison of Penguin Store with Amazon, Shopify, Daraz and Alibaba",
         ["Capability", "Amazon", "Shopify", "Daraz", "Alibaba", "Penguin Store"],
         [["Keyword search", "Yes", "Yes", "Yes", "Yes", "Yes, hybrid with synonyms"],
          ["Visual search", "Yes", "Paid app", "Limited", "Yes", "Yes, built in"],
          ["Voice search", "Partial", "No", "No", "No", "Yes, with query repair"],
          ["Grounded AI assistant", "Partial", "Paid app", "No", "Partial", "Yes, CTRL-X multi-agent"],
          ["Review authenticity scoring", "Internal", "No", "No", "No", "Yes, 0\u2013100 explainable"],
          ["Interactive 3D models", "Partial", "Paid app", "No", "Partial", "Yes, with GLB optimiser"],
          ["B2B MOQ tiers and RFQ", "Limited", "Plugin", "No", "Yes", "Yes, server enforced"],
          ["Cash on Delivery", "Regional", "Plugin", "Yes", "Limited", "Yes, first-class"],
          ["**Open MCP agent interface**", "**No**", "**No**", "**No**", "**No**", "**Yes, 13 tools**"],
          ["Runs within 512 MB", "No", "No", "No", "No", "Yes, by design"]],
         [1.5, 0.75, 0.8, 0.7, 0.75, 1.52]),
        ("p", "Two gaps follow from this analysis and define the contribution of the project. First, "
              "no reviewed platform combines multimodal discovery, grounded conversational assistance, "
              "review-trust analysis and hybrid B2C/B2B commerce in a single deployable system that a "
              "small retailer can afford. Second, none of them exposes an open, authenticated, "
              "audited protocol through which an autonomous AI agent can transact. Penguin Store "
              "addresses both."),

        ("h2", "1.6 Methodology and Software Lifecycle for This Project"),
        ("p", "An iterative and incremental life cycle [12] was followed. Each increment delivered a "
              "working slice of the product: requirements were refined, the increment was designed, "
              "implemented, tested and deployed, and the deployed result informed the next increment. "
              "The project ran from February 2026 to December 2026 across 117 recorded commits, with "
              "the first public deployment in August 2026."),
        ("p", "The increments were, in order: the catalogue and administrative CRUD with role-based "
              "access; payment and order fulfilment with Stripe [20] and Cash on Delivery; the "
              "conversational agent layer; visual and voice search; the review trust engine and the "
              "3D showcase; the Model Context Protocol server; and finally a security and performance "
              "hardening pass. Deploying from the fourth month onwards meant that the hosting "
              "constraint was discovered early and could shape the architecture, rather than being "
              "encountered as a crisis at submission time."),
        ("figure", "fig_1_2.jpg", "Figure 1.2: Iterative and incremental life cycle followed in the project"),
        ("figure", "fig_1_3.png", "Figure 1.3: Project schedule of the main increments (Gantt chart)"),
        ("h3", "1.6.1 Rationale behind Selected Methodology"),
        ("p", "A sequential waterfall model was not suitable because several requirements could only "
              "be settled by experiment. The memory ceiling of the hosting tier, for example, was only "
              "discovered when the first vision model was deployed and the process was terminated by "
              "the out-of-memory reaper; the architecture changed as a direct result. An incremental "
              "life cycle allowed the team to deploy early, measure, and revise the design against "
              "real constraints rather than assumptions."),
        ("h3", "1.6.2 Development Practices and Tools"),
        ("table", "Table 1.4: Development practices used in the project",
         ["Practice", "Tool", "Purpose"],
         [["Version control", "Git and GitHub", "117 commits, branch history, defect traceability"],
          ["Continuous deployment", "Render, GitHub Pages", "Back end and web client deployed on push"],
          ["Automated testing", "pytest, FastAPI TestClient", "125 tests run before every release"],
          ["API contract", "OpenAPI / Swagger UI", "Shared contract between client, tests and MCP tools"],
          ["Static analysis", "flutter analyze", "Zero errors enforced on the client"],
          ["Database migration", "Idempotent SQL script", "22 numbered, re-runnable sections"],
          ["Security review", "OWASP API Top 10 audit", "15 findings fixed, 71 regression tests added"]],
         [1.3, 1.5, 3.2]),
    ],
}

CH2 = {
    "num": "2",
    "title": "Problem Definition",
    "blocks": [
        ("p", "This chapter states the problem the project addresses, the objectives and scope "
              "derived from it, the deliverables and development requirements, an assessment of the "
              "current systems available to a small retailer, and the business model that makes the "
              "proposed system sustainable."),

        ("h2", "2.1 Problem Statement"),
        ("p", "Shoppers who cannot name a product precisely are poorly served by keyword search; "
              "shoppers who distrust ratings have no way to tell genuine reviews from manufactured "
              "ones; business buyers cannot obtain wholesale pricing without leaving the website; and "
              "small retailers cannot afford the infrastructure that would fix any of this. A newer "
              "problem compounds these: as customers increasingly delegate shopping to AI assistants, "
              "stores have no authenticated, structured way to serve those assistants, leaving them to "
              "scrape pages that were designed for human eyes. The Model Context Protocol [14] was "
              "published to close precisely this gap, but publication of a specification does not by "
              "itself produce storefronts that implement it."),
        ("p", "Penguin Store addresses the combined problem by delivering an AI-native storefront "
              "whose intelligent features run within a 512 MB budget, and by publishing an open agent "
              "protocol [14] so that software customers are served as deliberately as human ones."),
        ("h3", "2.1.1 Objectives"),
        ("numbers", [
            "Provide product discovery by text, voice and photograph over a single ranking engine.",
            "Deliver a grounded multi-agent assistant that never invents catalogue facts.",
            "Produce trending and personalised recommendations from real order history.",
            "Support Stripe and Cash on Delivery with hybrid in-house or dropship fulfilment.",
            "Offer B2B wholesale tiers, product editions, add-ons and a formal RFQ workflow.",
            "Present selected products as interactive 3D models and summarise verified reviews.",
            "Expose an authenticated Model Context Protocol server for external AI agents.",
            "Keep the entire platform inside a 512 MB cloud instance and harden it against the "
            "OWASP API Security Top 10 [11].",
        ]),
        ("p", "The eight objectives are not independent. Objectives 1 to 3 concern discovery and "
              "are unified by one ranking engine, so that a photograph, a spoken phrase and a typed "
              "query all converge on the same scored candidate set. Objectives 4 and 5 concern the "
              "commercial transaction and share one server-side pricing function, so that a quotation "
              "shown by any surface is the amount actually charged. Objective 7 exposes objectives 1 "
              "to 5 to software clients. Objective 8 constrains all of them, and is therefore stated "
              "as a non-functional requirement in Section 3.4 rather than as an aspiration."),
        ("h3", "2.1.2 Scope"),
        ("p", "The project covers the customer storefront, the administrative console, the AI "
              "subsystems, the payment and fulfilment pipeline, and the agent protocol. It does not "
              "cover warehouse robotics, courier vehicle routing, or a native desktop application. "
              "Real courier and supplier integrations are represented by an adapter layer with a "
              "demonstration supplier."),
        ("h3", "2.1.3 Target Users"),
        ("table", "Table 2.1: Target user groups",
         ["User group", "Primary need", "Served by"],
         [["Retail shopper (B2C)", "Find the right product quickly and trust the reviews",
           "Multimodal search, CTRL-X, review trust engine, 3D viewer"],
          ["Business buyer (B2B)", "Volume pricing and a formal quotation",
           "MOQ tiers, RFQ workflow, Penguin Pro verification"],
          ["Store administrator", "Manage catalogue, orders and revenue without SQL",
           "Five-tab admin console with live analytics"],
          ["External AI agent", "Structured, authenticated access to live commerce data",
           "MCP server with 13 schema-validated tools"],
          ["Developer / integrator", "A documented, metered API to build on",
           "MCP plan tiers and the Agent Hub playground"]],
         [1.35, 2.0, 2.65]),

        ("p", "Three exclusions deserve explicit statement because an external examiner will "
              "reasonably ask about them. Real courier integration is out of scope: tracking numbers "
              "are generated by the fulfilment router and an adapter boundary is provided so that a "
              "commercial courier API can be substituted without touching checkout. Real supplier "
              "integration is likewise represented by a demonstration feed behind the same adapter. "
              "Finally, the project does not claim a user study; the usability decisions are design "
              "arguments supported by measurement of the system, and Section 7.3 states this plainly."),
        ("h2", "2.2 Deliverables and Development Requirements"),
        ("table", "Table 2.2: Project deliverables",
         ["No.", "Deliverable", "Description"],
         [["1", "Flutter client application", "Web, Android and iOS builds from one code base, 89 Dart files"],
          ["2", "FastAPI back end", "140 REST and JSON-RPC routes, AI agents and ML engines, 72 Python files"],
          ["3", "Database schema", "Supabase PostgreSQL schema of 20 tables with pgvector and row-level security"],
          ["4", "MCP server", "13 tools, 4 resources, 2 resource templates and 4 prompt templates"],
          ["5", "Test suites", "125 automated pytest cases and an AI evaluation harness"],
          ["6", "Documentation", "This report, OpenAPI documentation and the deployment runbook"]],
         [0.5, 1.6, 3.9]),
        ("p", "Each deliverable is a running artefact rather than a document about a running "
              "artefact. The client is deployed and publicly reachable, the back end answers requests "
              "from the same public domain, the schema is applied to a live managed database, the MCP "
              "server responds to external JSON-RPC clients, and the test suite executes against that "
              "same live stack rather than against mocks. This was a deliberate decision, consistent "
              "with the emphasis placed on executable rather than documentary deliverables in "
              "contemporary software engineering practice [12]: it makes every number in Chapter 6 "
              "reproducible by the examiner during the defence."),
        ("h3", "2.2.1 Hardware Requirements"),
        ("table", "Table 2.3: Hardware requirements",
         ["Component", "Development", "Production"],
         [["Processor", "Intel Core i5 or equivalent", "Shared vCPU on the hosting tier"],
          ["Memory", "8 GB", "**512 MB for the back end instance**"],
          ["Storage", "20 GB free", "Managed object storage for media"],
          ["Client device", "Modern browser or Android device", "Any WebGL-capable browser"]],
         [1.3, 2.3, 2.4]),
        ("h3", "2.2.2 Software Requirements"),
        ("table", "Table 2.4: Software requirements",
         ["Layer", "Technology", "Version / tier"],
         [["Client", "Flutter and Dart", "Flutter 3.35.2"],
          ["Server", "Python, FastAPI, SQLAlchemy, Pydantic", "3.13, 0.134, 2.0, 2.12"],
          ["Database", "Supabase PostgreSQL with pgvector", "Managed cloud"],
          ["Agents", "LangGraph, LangChain, Groq inference", "1.2.12, 1.6, hosted"],
          ["Vision and speech", "Groq Vision, Whisper, ONNX Runtime", "Hosted; ONNX optional"],
          ["Payments", "Stripe Checkout and webhooks", "15.5.1 (test mode)"],
          ["Hosting", "Render, GitHub Pages, custom domain", "Free tiers, penguinstore.co"]],
         [1.3, 2.7, 2.0]),
        ("h3", "2.2.3 Constraints and Assumptions"),
        ("table", "Table 2.5: Development constraints and assumptions",
         ["Constraint or assumption", "Consequence for the design"],
         [["512 MB memory ceiling", "All heavy model inference is remote; every cache is bounded"],
          ["Free database tier", "Single-flight query coalescing to avoid connection exhaustion"],
          ["PostgreSQL port often blocked", "HTTPS data access over PostgREST with automatic fallback"],
          ["Free LLM rate limits", "Regex fast-routing and three-model failover"],
          ["Stripe operated in test mode", "Payment correctness proven by tests, not by live revenue"],
          ["Card penetration is low locally", "Cash on Delivery is a first-class payment path"]],
         [2.3, 3.7]),

        ("h2", "2.3 Current System"),
        ("p", "A small retailer today either uses a generic storefront template or a regional "
              "marketplace. Table 2.6 contrasts the resulting experience with the proposed system."),
        ("table", "Table 2.6: Limitations of the current system and the proposed solution",
         ["Limitation of current systems", "Penguin Store solution"],
         [["Keyword search only; fails without the exact name", "Text, voice, photo and conversational discovery"],
          ["Ratings cannot be distinguished from fake reviews", "Trust score per review and trust-weighted rating"],
          ["Wholesale pricing requires an offline negotiation", "Automatic MOQ tiers and an in-app RFQ workflow"],
          ["Flat photographs only", "Interactive 3D models with optimised textures"],
          ["Intelligent features sold as separate paid add-ons", "All features included in one deployable system"],
          ["No machine-readable interface for AI agents", "Authenticated MCP server with audited tool calls"],
          ["Requires paid infrastructure", "Runs on a free 512 MB tier"]],
         [3.0, 3.0]),
        ("p", "The comparison is not merely one of features. The deeper limitation of the current "
              "options is architectural: intelligence is sold as a set of separate add-ons that do "
              "not share state. A visual search plug-in does not know what the review-moderation "
              "plug-in has flagged, and neither is reachable by the chatbot. Penguin Store instead "
              "routes every intelligent surface through one tool layer over one database, which is "
              "why a quotation produced by the conversational agent, by the wholesale panel and by an "
              "external procurement bot are necessarily identical."),
        ("h3", "2.3.1 Proposed System Workflow"),
        ("p", "A customer arrives at the storefront and discovers a product by whichever modality "
              "suits the situation. The product page presents verified review intelligence, an "
              "optional 3D model served as a glTF 2.0 binary asset [13], selectable editions and "
              "add-ons, and live wholesale tiers. The "
              "server re-prices every line before checkout, decrements stock atomically and routes "
              "each line to the warehouse or to a supplier. In parallel, an external AI agent may "
              "perform the same discovery and quotation steps through the MCP server, with every call "
              "scoped, metered and audited."),

        ("p", "Two workflows run in parallel and are worth separating. The human workflow begins "
              "with discovery, proceeds through the product page with its review intelligence and 3D "
              "inspection, and ends at a checkout that re-prices every line before taking payment. "
              "The agent workflow begins with capability discovery over JSON-RPC, proceeds through "
              "catalogue search and authoritative pricing, and ends either with a cart mutation or "
              "with a formal quotation request. Both are served by the same functions; only the "
              "presentation layer differs. This equivalence is what the phrase agent-operable commerce "
              "is intended to capture."),
        ("h2", "2.4 Business Model and Monetization"),
        ("p", "An external evaluation properly asks how the platform sustains itself. Penguin Store "
              "implements four revenue streams in code rather than describing them in prose; each one "
              "is enforced by the server and observable in the administrative dashboard. Table 2.7 "
              "summarises them."),
        ("table", "Table 2.7: Multi-stream revenue model implemented in the platform",
         ["Stream", "Mechanism", "Margin profile", "Implementation status"],
         [["B2C retail margin and add-ons",
           "Product margin plus Gift Wrap ($9.99), Extended Warranty ($29.99) and Priority Express ($14.50)",
           "Add-ons are near-pure margin", "Live; 51 paid orders recorded"],
          ["B2B wholesale and RFQ",
           "12% discount from 10 units, 22% from 50 units, plus administrator-quoted RFQ deals",
           "Lower percentage, high absolute value", "Built and tested; no live quotes yet"],
          ["Penguin Pro subscription",
           "Recurring Stripe subscription; waives express handling, unlocks the Enterprise API tier and the b2b:write scope",
           "Recurring, very high", "Flow built; billing price not yet configured"],
          ["Metered MCP API tiers",
           "Free Sandbox 100 tool calls per day; Enterprise Procurement 10,000 per day",
           "Recurring plus usage", "Metering live; 43 audited tool calls"]],
         [1.35, 2.35, 1.1, 1.2]),
        ("p", "The economic argument is concrete. On a product listed at $99.99 the pricing engine "
              "computes a plain order total of $104.99 including 5% tax, but the same order with Gift "
              "Wrap and Extended Warranty reaches $146.97 \u2014 an increase of $39.98, or **40% more "
              "order value with no additional inventory**. On the wholesale side a single 20-unit order "
              "at the 12% tier produces a subtotal of $1,759.80, which at the measured average order "
              "value of $66.33 is equivalent to roughly 24 retail orders acquired in one transaction. "
              "The subscription and metered API streams are the only recurring ones and are therefore "
              "strategically the most valuable. All figures in this paragraph were produced by running "
              "the live pricing engine and are reproduced in Section 7.2."),
    ],
}

CH3 = {
    "num": "3",
    "title": "Requirement Analysis",
    "blocks": [
        ("p", "This chapter presents the requirements of Penguin Store. It begins with use case "
              "diagrams for each actor, documents the principal use cases in detail, and then lists "
              "the functional and non-functional requirements with a traceability matrix and a "
              "prioritisation."),

        ("h2", "3.1 Use Case Diagrams"),
        ("p", "Four actors interact with the system: the guest visitor, the registered customer, the "
              "administrator, and the external AI agent. Actor identification follows the "
              "conventional criterion of a role that exchanges value with the system across its "
              "boundary [12]. The external agent is modelled as a full actor because it "
              "authenticates, holds scopes and performs transactions in its own right."),
        ("figure", "fig_3_1.png", "Figure 3.1: Use case diagram for guest and registered customer"),
        ("figure", "fig_3_2.png", "Figure 3.2: Use case diagram for administrator and external actors"),

        ("p", "Modelling the external agent as a full actor rather than as a system interface is a "
              "deliberate analytical choice. The agent authenticates with its own credential, is "
              "granted a subset of permissions that may be narrower than its owner's, consumes a "
              "metered quota, and leaves an audit trail attributable to that credential. Those are "
              "the properties of an actor, not of a transport mechanism, and treating it as such is "
              "what produced the scope model described in Section 4.5.3. The protocol specification "
              "itself is deliberately silent on authorisation [14], which places the entire burden "
              "of modelling the agent as a bearer of rights on the implementing system."),
        ("h2", "3.2 Detailed Use Cases"),
        ("table", "Table 3.1: Use case UC-01 Register and Login",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-01 Register and Login"],
          ["Actor", "Guest visitor, registered customer"],
          ["Precondition", "The client application is reachable"],
          ["Main flow",
           "1. User opens the authentication screen.\n"
           "2. User enters e-mail and password.\n"
           "3. System validates the input and verifies the bcrypt password hash.\n"
           "4. System issues a signed JWT valid for seven days.\n"
           "5. Client stores the token securely and unlocks customer or admin features."],
          ["Alternate flow", "Invalid credentials return HTTP 401 without revealing which field failed"],
          ["Postcondition", "An authenticated session exists and the role is resolved from the database"]],
         [1.4, 4.6]),
        ("table", "Table 3.2: Use case UC-03 Visual Search by Photo",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-03 Visual Search by Photo"],
          ["Actor", "Guest visitor, registered customer"],
          ["Precondition", "The catalogue contains active products"],
          ["Main flow",
           "1. User captures a photo with the camera or selects one from the gallery.\n"
           "2. Client sends the image (maximum 8 MB) to the visual search API.\n"
           "3. System validates the file signature and runs the local image quality gate.\n"
           "4. System extracts visual attributes and fuses them with catalogue retrieval.\n"
           "5. Client shows matches with calibrated confidence badges and allows text refinement."],
          ["Alternate flow", "Blank or noise images are rejected before any model is called"],
          ["Postcondition", "Ranked, in-stock matches are displayed with honest confidence tiers"]],
         [1.4, 4.6]),
        ("table", "Table 3.3: Use case UC-05 Chat with CTRL-X Agent",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-05 Chat with CTRL-X Agent"],
          ["Actor", "Guest visitor, registered customer"],
          ["Precondition", "The agent service is reachable"],
          ["Main flow",
           "1. User sends a message with the current screen context.\n"
           "2. Supervisor routes the message to a specialist agent.\n"
           "3. Retrieval agent builds a shopping plan and searches the live catalogue.\n"
           "4. Grounded responder writes the answer using only returned products.\n"
           "5. Client renders text, product cards or a comparison table; cart actions are dispatched."],
          ["Alternate flow", "If every language model fails, a deterministic catalogue fallback answers"],
          ["Postcondition", "The answer and the tools used are recorded in the CTRL-X audit log"]],
         [1.4, 4.6]),
        ("table", "Table 3.4: Use case UC-08 Checkout with Stripe or Cash on Delivery",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-08 Checkout with Stripe or Cash on Delivery"],
          ["Actor", "Registered customer, guest with receipt token"],
          ["Precondition", "The cart contains at least one in-stock line"],
          ["Main flow",
           "1. User reviews the cart, enters a shipping address and optionally a promo code.\n"
           "2. System re-prices every line on the server (MOQ tier, edition, add-ons, promo, tax).\n"
           "3. User chooses Stripe; system creates a Checkout Session and redirects.\n"
           "4. Payment is confirmed by webhook, redirect verification or later reconciliation.\n"
           "5. Stock is decremented atomically once and a confirmation e-mail is queued."],
          ["Alternate flow", "Cash on Delivery confirms immediately with payment status cod_confirmed"],
          ["Postcondition", "Exactly one order exists, stock is correct and the cart is cleared"]],
         [1.4, 4.6]),
        ("table", "Table 3.5: Use case UC-13 Manage Products and 3D Models",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-13 Manage Products and 3D Models"],
          ["Actor", "Administrator"],
          ["Precondition", "The caller holds the admin role in the database"],
          ["Main flow",
           "1. Administrator opens the product studio.\n"
           "2. Administrator uploads an image (maximum 10 MB) and optionally a GLB model.\n"
           "3. System checks magic bytes and the glTF header and stores the files.\n"
           "4. System optimises embedded textures and saves the product.\n"
           "5. The product appears in all catalogue feeds and caches are invalidated."],
          ["Alternate flow", "A non-admin caller receives HTTP 403 before the body is validated"],
          ["Postcondition", "The catalogue, the 3D showcase and the search caches are consistent"]],
         [1.4, 4.6]),
        ("table", "Table 3.6: Use case UC-09 Track Orders",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-09 Track Orders"],
          ["Actor", "Registered customer"],
          ["Precondition", "The customer has at least one order"],
          ["Main flow",
           "1. Customer opens order tracking.\n"
           "2. System verifies that the order belongs to the requesting user.\n"
           "3. System returns each item with its fulfilment type, dispatch status and tracking number."],
          ["Alternate flow", "A request for another customer's order returns HTTP 403"],
          ["Postcondition", "Only the caller's own orders are disclosed"]],
         [1.4, 4.6]),
        ("table", "Table 3.7: Use case UC-04 Voice Search",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-04 Voice Search"],
          ["Actor", "Guest visitor, registered customer"],
          ["Precondition", "Microphone permission has been granted"],
          ["Main flow",
           "1. User presses the microphone button and speaks.\n"
           "2. Client records audio (maximum 10 MB) and sends it for transcription.\n"
           "3. System transcribes with Whisper large-v3 and falls back to the turbo model.\n"
           "4. System rejects silence or known hallucinated phrases and repairs the query.\n"
           "5. The repaired query is executed and results are shown; the transcript stays editable."],
          ["Alternate flow", "Clips under 0.38 seconds return an empty-clip response, never an error"],
          ["Postcondition", "A corrected, executable query and its results are presented"]],
         [1.4, 4.6]),
        ("table", "Table 3.8: Use case UC-10 Write and Vote Reviews",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-10 Write and Vote Reviews"],
          ["Actor", "Registered customer"],
          ["Precondition", "The customer is authenticated"],
          ["Main flow",
           "1. Customer submits a rating, title and comment.\n"
           "2. System checks whether the customer bought the product and sets verified_purchase.\n"
           "3. Review trust service scores the text and records explainable flags.\n"
           "4. The review is stored and product insights are regenerated.\n"
           "5. Other shoppers can vote the review as helpful, once each."],
          ["Alternate flow", "A second review for the same product returns HTTP 409"],
          ["Postcondition", "Ratings, trust-weighted ratings and insights are consistent"]],
         [1.4, 4.6]),
        ("table", "Table 3.9: Use case UC-12 Request B2B Quote (RFQ)",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-12 Request B2B Quote (RFQ)"],
          ["Actor", "Business buyer, administrator"],
          ["Precondition", "The requested quantity is at least five units"],
          ["Main flow",
           "1. Buyer opens the wholesale panel on a product page.\n"
           "2. Buyer enters company, quantity, target unit price and customisation notes.\n"
           "3. System validates the request and stores it with status Pending.\n"
           "4. Administrator reviews it and replies with a quoted price (Quoted, Approved or Rejected).\n"
           "5. Buyer sees the updated status and the tracked deal value in the quotations list."],
          ["Alternate flow", "Quantities below the minimum are rejected by schema validation"],
          ["Postcondition", "The quotation and its deal value are recorded for revenue reporting"]],
         [1.4, 4.6]),
        ("table", "Table 3.10: Use case UC-14 External Agent Uses MCP",
         ["Field", "Description"],
         [["Use case ID / Name", "UC-14 External Agent Uses MCP"],
          ["Actor", "External AI agent"],
          ["Precondition", "The agent holds a valid scoped API key, or calls anonymously for read-only tools"],
          ["Main flow",
           "1. Agent posts a JSON-RPC 2.0 request to /mcp.\n"
           "2. Agent calls tools/list and receives 13 tools with JSON schemas.\n"
           "3. Agent calls tools such as search_catalog or calculate_pricing_and_deals.\n"
           "4. Server verifies the key hash, checks the scope, validates arguments and executes.\n"
           "5. Every call is recorded in the MCP audit log and counted against the daily quota."],
          ["Alternate flow", "An exhausted quota returns JSON-RPC error -32012 with HTTP 429"],
          ["Postcondition", "The agent holds grounded data; the call is audited and metered"]],
         [1.4, 4.6]),

        ("p", "Ten use cases are documented in full above. They were selected to cover every actor "
              "and every architecturally significant path: authentication, each of the three "
              "non-textual discovery modes, the conversational agent, the two payment routes, "
              "administrative catalogue management, the review lifecycle, the business-to-business "
              "quotation lifecycle, and the external agent. The remaining use cases, such as managing "
              "a wishlist or a saved address, follow the same ownership and validation patterns and "
              "are covered by the functional requirements in Table 3.11. Each use case is documented "
              "with its actors, preconditions, main flow, alternative flows and postconditions in "
              "the standard form [12], so that every flow can be traced to a test in Chapter 6."),
        ("h2", "3.3 Functional Requirements"),
        ("table", "Table 3.11: Functional requirements",
         ["ID", "Module", "Requirement"],
         [["FR-01", "Authentication", "Register, log in and issue a signed JWT"],
          ["FR-02", "Authentication", "Resolve the role from the database on every request"],
          ["FR-03", "Catalogue", "Browse, filter and sort active products"],
          ["FR-04", "Search", "Hybrid keyword search with synonyms and inline price parsing"],
          ["FR-05", "Search", "Visual search from a camera capture or gallery upload"],
          ["FR-06", "Search", "Voice search with transcription and query repair"],
          ["FR-07", "Search", "Multimodal search fusing image and text ranks"],
          ["FR-08", "CTRL-X", "Route a message to the correct specialist agent"],
          ["FR-09", "CTRL-X", "Answer only from live catalogue tool results"],
          ["FR-10", "CTRL-X", "Execute cart and navigation actions on confirmation"],
          ["FR-11", "Cart", "Server-synchronised cart with variant and add-on lines"],
          ["FR-12", "Pricing", "Re-price every line on the server, ignoring client prices"],
          ["FR-13", "Pricing", "Apply MOQ tiers of 12% at 10 units and 22% at 50 units"],
          ["FR-14", "Pricing", "Validate promo codes and reject stacked or unknown codes"],
          ["FR-15", "Checkout", "Create Stripe Checkout Sessions and handle Cash on Delivery"],
          ["FR-16", "Checkout", "Decrement stock atomically with compensating rollback"],
          ["FR-17", "Fulfilment", "Route each line to in-house packing or a dropship supplier"],
          ["FR-18", "Orders", "Track orders with dispatch status and tracking numbers"],
          ["FR-19", "Reviews", "Submit, edit and delete a single review per product"],
          ["FR-20", "Reviews", "Score every review for authenticity and flag suspicious ones"],
          ["FR-21", "Reviews", "Record one helpful vote per user per review"],
          ["FR-22", "3D", "Upload, optimise and serve GLB models with signed URLs"],
          ["FR-23", "B2B", "Submit and administer Requests for Quotation"],
          ["FR-24", "Recommendation", "Produce regional trending and personalised recommendations"],
          ["FR-25", "Admin", "Full product, order, review and 3D model management"],
          ["FR-26", "Admin", "Report revenue by stream from live data"],
          ["FR-27", "MCP", "Publish tools, resources and prompts over JSON-RPC 2.0"],
          ["FR-28", "MCP", "Issue, scope, meter and revoke hashed API keys"],
          ["FR-29", "MCP", "Audit every tool invocation"],
          ["FR-30", "Notifications", "Generate order, price-drop and review notifications"]],
         [0.65, 1.35, 4.0]),

        ("p", "Thirty functional requirements are listed. They are grouped by module rather than by "
              "actor so that each one maps onto a single implementation file, which is what makes the "
              "traceability matrix in Section 3.4.1 verifiable rather than decorative. Requirements "
              "FR-12 to FR-16 are the commercially critical group, because together they guarantee "
              "that the amount charged is computed by the server and that stock cannot be oversold; "
              "they are consequently the most heavily tested, as Table 6.4 and Table 6.13 show."),
        ("h2", "3.4 Non-Functional Requirements"),
        ("table", "Table 3.12: Non-functional requirements",
         ["ID", "Category", "Requirement"],
         [["NFR-01", "Performance", "Catalogue reads answer within one second under 100 concurrent callers"],
          ["NFR-02", "Performance", "AI subsystems report their own latency to a telemetry table"],
          ["NFR-03", "Resource", "The back end operates within 512 MB; every cache is bounded"],
          ["NFR-04", "Correctness", "No oversell and no duplicate order under concurrency"],
          ["NFR-05", "Security", "Passwords stored with bcrypt; sessions as signed JWTs"],
          ["NFR-06", "Security", "Object ownership verified on every object endpoint"],
          ["NFR-07", "Security", "Rate limiting on authentication, AI, checkout and MCP routes"],
          ["NFR-08", "Reliability", "Graceful degradation when any external service fails"],
          ["NFR-09", "Portability", "One code base builds web, Android and iOS clients"],
          ["NFR-10", "Usability", "Dark mode by default with a light mode toggle"],
          ["NFR-11", "Maintainability", "Idempotent, re-runnable database migrations"],
          ["NFR-12", "Auditability", "AI and MCP activity recorded for later inspection"]],
         [0.75, 1.3, 3.95]),
        ("p", "The non-functional requirements are deliberately phrased so that each can be "
              "falsified by an automated test rather than merely asserted. NFR-01 names a concurrency "
              "level and a latency bound; NFR-03 names a memory ceiling; NFR-04 states that no "
              "oversell and no duplicate order may occur under concurrency; NFR-05 to NFR-07 name "
              "specific controls from the OWASP API Security Top 10 [11]. Each is linked to the "
              "measurement that demonstrates it in Table 6.13, and a requirement that could not be "
              "measured was rewritten until it could."),
        ("h3", "3.4.1 Requirements Traceability"),
        ("table", "Table 3.13: Requirements traceability matrix",
         ["Requirement", "Design section", "Implementation", "Verified by"],
         [["FR-04 to FR-07", "4.4.3", "visual_search.py, voice_ai.py, multimodal_search_service.py", "Table 6.3, Table 6.12"],
          ["FR-08 to FR-10", "4.4.1", "agent/multi_agent_orchestrator.py", "Table 6.6, Table 6.12"],
          ["FR-12 to FR-16", "4.4.4", "routers/orders.py, routers/stripe.py", "Table 6.4, Table 6.7, Table 6.8"],
          ["FR-19 to FR-21", "4.2.1", "services/review_trust_service.py", "Table 6.13"],
          ["FR-27 to FR-29", "4.5", "mcp/registry.py, mcp/auth.py, mcp/audit.py", "Table 6.10, Table 6.15"],
          ["NFR-03, NFR-04", "4.1.1", "core/concurrency.py, atomic stock RPCs", "Table 6.13"],
          ["NFR-05 to NFR-07", "4.4.7", "core/security.py, middleware/security.py", "Table 6.14"]],
         [1.2, 0.95, 2.45, 1.4]),
        ("h3", "3.4.2 Requirement Prioritisation"),
        ("table", "Table 3.14: MoSCoW prioritisation of requirements",
         ["Priority", "Requirements"],
         [["Must have", "FR-01 to FR-03, FR-11 to FR-18, FR-25, NFR-03 to NFR-07"],
          ["Should have", "FR-04 to FR-10, FR-19 to FR-21, FR-27 to FR-29, NFR-01, NFR-08"],
          ["Could have", "FR-22 to FR-24, FR-26, FR-30, NFR-10, NFR-12"],
          ["Will not have (this release)", "Augmented reality try-on, persistent agent memory, live courier APIs"]],
         [1.6, 4.4]),
    ],
}

CH4 = {
    "num": "4",
    "title": "Design and Architecture",
    "blocks": [
        ("p", "This chapter describes how Penguin Store is structured. It presents the layered and "
              "deployment architecture, the data representation and dictionary, the process flows, the "
              "principal design models, and finally the architecture of the Model Context Protocol "
              "server, which is the distinguishing component of the system."),

        ("h2", "4.1 System Architecture"),
        ("p", "The system follows a layered architecture. The presentation layer is the Flutter "
              "client; the application layer is the FastAPI service containing routers, AI services "
              "and the MCP server; the domain layer holds pricing, fulfilment and trust logic; and the "
              "data layer is Supabase PostgreSQL with object storage. External services (Groq, Stripe, "
              "SMTP, Firebase) are reached only through the application layer."),
        ("figure", "fig_4_1.png", "Figure 4.1: Layered architecture of Penguin Store"),
        ("p", "Dependencies run in one direction only. The presentation layer knows the application "
              "layer through HTTP alone and holds no database credential; the application layer calls "
              "into the domain layer; the domain layer reaches the data layer through a repository "
              "boundary. No layer calls upwards. The practical benefit appeared during the security "
              "audit: because pricing lives in the domain layer and is reachable only through the "
              "application layer, making every price authoritative required changing one function "
              "rather than auditing every endpoint. The framework choices themselves, FastAPI [16] on "
              "the server and Flutter [17] on the client, were made for the same reason, since both "
              "encourage a declarative boundary at the edge of the system."),
        ("h3", "4.1.1 Architectural Decisions"),
        ("p", "Two decisions shape everything else and are the most defensible engineering content of "
              "the project."),
        ("p", "**Remote inference.** Every model \u2014 language, vision, speech recognition and speech "
              "synthesis \u2014 executes on Groq's infrastructure. The back end holds no model weights "
              "in memory. A local ResNet-50 ONNX path exists behind the ENABLE_LOCAL_RESNET_ONNX flag "
              "and is disabled in production; it is retained as a comparison baseline. This single "
              "decision is what makes the 512 MB target achievable."),
        ("p", "**HTTPS-first data access.** The back end reaches PostgreSQL through PostgREST on port "
              "443, treating a direct PostgreSQL socket as an opportunistic optimisation rather than a "
              "requirement, because many campus and ISP networks block port 5432. A real handshake "
              "probe decides which path to use and caches the verdict for 90 seconds. A related "
              "defect, httpx.ReadError (WinError 10035) under concurrent threads, was resolved by "
              "giving each worker thread its own HTTP/1.1 client with multiplexing disabled."),
        ("p", "A third decision supports the first two. All caching is in-process and explicitly "
              "bounded, rather than delegated to an external cache. On a 512 MB instance an unbounded "
              "dictionary is an eventual crash, so each cache carries a hard entry limit and, where "
              "appropriate, a time-to-live; concurrent misses on the same key are coalesced into a "
              "single database read. The cost of this decision is that cache state does not survive a "
              "restart and would not be shared across instances; both are acceptable because the "
              "caches are an optimisation over an authoritative database rather than a source of "
              "truth, and Section 7.4 identifies an external cache as the first change required to "
              "scale horizontally."),
        ("h3", "4.1.2 Deployment Architecture"),
        ("p", "The Flutter web build is published as static assets through GitHub Pages at the custom "
              "domain penguinstore.co. The FastAPI service runs on Render. Supabase provides the "
              "database and two storage buckets: a public bucket for product imagery and a private "
              "bucket for 3D models served through time-limited signed URLs."),
        ("figure", "fig_4_2.png", "Figure 4.2: Deployment diagram"),

        ("p", "Three properties of this deployment are worth noting. The client is wholly static, "
              "so it can be served from a content delivery network at no cost and cannot itself leak "
              "a credential. The back end is the only component holding secrets, and the only "
              "component that talks to Supabase [19], Groq or Stripe [20]. And the two halves are "
              "released independently: a client change is a static redeploy, while a server change "
              "restarts only the API process. During the ten months of the project this separation "
              "allowed the user interface to be iterated many times a day without risk to live "
              "orders."),
        ("h2", "4.2 Data Representation"),
        ("p", "The schema contains 20 tables, 16 of which are mapped by the SQLAlchemy ORM while the "
              "remainder are reached over PostgREST. Figure 4.3 shows the core entities and Table 4.1 "
              "lists every table with its purpose."),
        ("figure", "fig_4_3.png", "Figure 4.3: Entity relationship diagram of the core tables"),
        ("table", "Table 4.1: Database tables and their purpose",
         ["Table", "Purpose"],
         [["products", "Catalogue, stock, lifecycle flag and 2048-dimensional image embedding"],
          ["users", "Accounts, bcrypt password hash, role and active flag"],
          ["orders", "Order headers, payment and fulfilment state, idempotency key"],
          ["order_items", "Line items with edition, add-ons, pricing mode and dispatch status"],
          ["cart_items", "Server-synchronised cart, unique per user, product and variant"],
          ["reviews", "Ratings and comments with trust score and moderation state"],
          ["review_helpful_votes", "One helpfulness vote per user per review"],
          ["product_review_insights", "Cached pros, cons, verdict and aspect sentiment"],
          ["product_3d_assets", "GLB models with storage bucket, path and file size"],
          ["premium_subscriptions", "Penguin Pro billing state from Stripe"],
          ["rfq_requests", "B2B quotations with target and administrator-quoted prices"],
          ["mcp_api_keys", "SHA-256 key hashes, scopes, expiry and revocation"],
          ["mcp_audit_logs", "Immutable record of every MCP invocation; also the billing meter"],
          ["ai_metrics_logs", "Latency and accuracy telemetry for the AI subsystems"],
          ["ctrlx_audit_logs", "CTRL-X conversations, routed agent and tools called"],
          ["notifications", "Order, price-drop and review notifications"],
          ["wishlists / favorites", "Saved products with the price at the time of saving"],
          ["recently_viewed", "Recently viewed products per user"],
          ["user_addresses", "Saved shipping addresses"]],
         [1.7, 4.3]),
        ("p", "The schema divides into four groups. The catalogue group holds products with their "
              "3D assets and visual embeddings [18]. The commerce group holds the cart, orders and "
              "line items, and is the only group whose rows represent money. The trust group holds "
              "reviews, helpful votes and cached insights. The agent group holds MCP keys and the "
              "audit log together with AI telemetry. Four tables carry a user identifier that is "
              "enforced on every read, which is the structural basis of the anti-IDOR work reported "
              "in Section 6.4."),
        ("h3", "4.2.1 Data Dictionary"),
        ("table", "Table 4.2: Data dictionary of the products table",
         ["Column", "Type", "Constraint", "Description"],
         [["id", "SERIAL", "Primary key", "Product identifier"],
          ["name", "VARCHAR(150)", "Not null", "Display name"],
          ["price", "DOUBLE PRECISION", "Not null", "Current retail unit price"],
          ["original_price", "DOUBLE PRECISION", "Nullable", "Pre-discount price"],
          ["category", "VARCHAR", "Indexed", "Catalogue category"],
          ["stock", "INTEGER", "Checked at checkout", "Units available"],
          ["is_active", "BOOLEAN", "Default true", "Soft-delete flag; inactive rows are hidden"],
          ["image_embedding_v2", "VECTOR(2048)", "Nullable", "ResNet-50 descriptor for visual search"],
          ["fulfillment_type", "VARCHAR(32)", "Default IN_HOUSE", "IN_HOUSE or DROPSHIP routing"],
          ["bulk_tiers_json", "TEXT", "Default '[]'", "Per-product wholesale tier overrides"]],
         [1.5, 1.3, 1.1, 2.1]),
        ("table", "Table 4.3: Data dictionary of the orders table",
         ["Column", "Type", "Constraint", "Description"],
         [["id", "SERIAL", "Primary key", "Order identifier"],
          ["user_id", "INTEGER", "Foreign key, nullable", "Owner; null for guest orders"],
          ["customer_email", "VARCHAR(254)", "Not null", "Contact and ownership check"],
          ["status", "VARCHAR(64)", "Default confirmed", "Fulfilment milestone"],
          ["payment_method", "VARCHAR(32)", "Default COD", "STRIPE or COD"],
          ["payment_status", "VARCHAR(64)", "Not null", "pending, paid or cod_confirmed"],
          ["subtotal_amount", "DOUBLE PRECISION", "Nullable", "Server-computed subtotal"],
          ["discount_amount", "DOUBLE PRECISION", "Default 0", "Promo discount applied"],
          ["tax_amount", "DOUBLE PRECISION", "Default 0", "5% tax"],
          ["stripe_session_id", "VARCHAR(255)", "Unique when present", "Links the payment session"],
          ["idempotency_key", "VARCHAR(128)", "Unique when present", "Prevents duplicate orders"],
          ["stock_deducted", "BOOLEAN", "Default false", "Guards double decrement"]],
         [1.6, 1.4, 1.2, 1.8]),
        ("table", "Table 4.4: Data dictionary of the order_items table",
         ["Column", "Type", "Constraint", "Description"],
         [["id", "SERIAL", "Primary key", "Line identifier"],
          ["order_id", "INTEGER", "Foreign key", "Parent order"],
          ["product_id", "INTEGER", "Foreign key", "Purchased product"],
          ["quantity", "INTEGER", "1 to 1000", "Units purchased"],
          ["unit_price", "DOUBLE PRECISION", "Not null", "Server-computed unit price"],
          ["selected_variant", "VARCHAR(160)", "Nullable", "Size or edition chosen"],
          ["selected_addons", "JSONB", "Default '[]'", "Gift wrap, warranty, express"],
          ["pricing_mode", "VARCHAR(32)", "Default B2C", "B2C or B2B; drives revenue attribution"],
          ["dispatch_status", "VARCHAR", "Default QUEUED_FOR_PACKING", "Fulfilment state"],
          ["tracking_number", "VARCHAR", "Nullable", "Warehouse or supplier tracking"]],
         [1.6, 1.3, 1.3, 1.8]),
        ("table", "Table 4.5: Data dictionary of the reviews table",
         ["Column", "Type", "Constraint", "Description"],
         [["id", "SERIAL", "Primary key", "Review identifier"],
          ["product_id / user_id", "INTEGER", "Unique together", "One review per product per user"],
          ["rating", "INTEGER", "1 to 5", "Star rating"],
          ["comment", "TEXT", "Not null", "Review body"],
          ["verified_purchase", "BOOLEAN", "Default false", "Set only from a real paid order"],
          ["trust_score", "DOUBLE PRECISION", "Default 85", "Authenticity score from 0 to 100"],
          ["is_flagged_suspicious", "BOOLEAN", "Default false", "Set below the trust threshold"],
          ["trust_flags", "TEXT", "JSON array", "Explainable reasons for the score"],
          ["aspect_sentiments", "TEXT", "JSON object", "Quality, value, delivery, performance"],
          ["moderation_status", "VARCHAR(32)", "Default approved", "approved, flagged or hidden"],
          ["helpful_count", "INTEGER", "Default 0", "Maintained by a database trigger"]],
         [1.7, 1.3, 1.2, 1.8]),

        ("p", "Two columns deserve emphasis because they are easy to overlook and carry "
              "disproportionate weight. The is_active flag on products implements soft deletion: a "
              "product referenced by a historical order can never be physically removed without "
              "destroying that order's integrity, so deletion sets the flag and the storefront "
              "filters on it, with an in-memory tombstone making the change visible immediately "
              "rather than after the cache expires. The idempotency_key column on orders carries a "
              "partial unique index, so a duplicate submission is refused by the database itself and "
              "not merely by application logic, which is what makes the guarantee survive a process "
              "restart in the middle of a checkout."),
        ("h2", "4.3 Process Flow/Representation"),
        ("figure", "fig_4_4.png", "Figure 4.4: Data flow diagram, level 0 (context diagram)"),
        ("figure", "fig_4_5.png", "Figure 4.5: Data flow diagram, level 1"),
        ("table", "Table 4.6: Processes of the level 1 data flow diagram",
         ["Process", "Input", "Output", "Data store"],
         [["1.0 Authenticate", "E-mail and password", "JWT and role", "D1 Users"],
          ["2.0 Search and discover", "Text, audio or image", "Ranked products", "D2 Products"],
          ["3.0 CTRL-X assistant", "Chat message and context", "Grounded answer and actions", "D2, D3"],
          ["4.0 Cart and checkout", "Cart lines, address, promo", "Priced order", "D3 Orders"],
          ["5.0 Fulfilment", "Paid or COD order", "Dispatch status and tracking", "D3 Orders"],
          ["6.0 Catalogue administration", "Product and model uploads", "Updated catalogue", "D2 Products"],
          ["7.0 MCP tool call", "JSON-RPC request and key", "Structured result", "D4 Audit log"]],
         [1.55, 1.5, 1.6, 1.35]),
        ("figure", "fig_4_6.png", "Figure 4.6: Activity diagram of the checkout process"),
        ("figure", "fig_4_7.png", "Figure 4.7: State diagram of an order item"),
        ("table", "Table 4.7: States of an order item",
         ["State", "Meaning", "Transition trigger"],
         [["PENDING_PAYMENT", "Stripe draft awaiting payment", "Checkout session created"],
          ["QUEUED_FOR_PACKING", "Confirmed and awaiting packing", "Payment verified or COD confirmed"],
          ["PROCESSING", "Being prepared", "Administrator advances the order"],
          ["PACKED", "Ready for collection", "Administrator advances the order"],
          ["DISPATCHED", "Handed to carrier or supplier", "Warehouse or dropship dispatch"],
          ["SHIPPED", "In transit", "Carrier update"],
          ["DELIVERED", "Received by customer", "Administrator or carrier update"],
          ["CANCELLED", "Cancelled before fulfilment", "Customer cancels or session expires"]],
         [1.7, 2.2, 2.1]),

        ("h2", "4.4 Design Models"),
        ("h3", "4.4.1 CTRL-X Multi-Agent Graph"),
        ("p", "CTRL-X is a LangGraph state machine. A supervisor node classifies the request and a "
              "conditional edge dispatches it to exactly one of five specialists, each of which "
              "terminates the graph. The state carries the conversation, the screen context, suggested "
              "products, pending confirmations and timing data."),
        ("figure", "fig_4_8.png", "Figure 4.8: CTRL-X LangGraph multi-agent state graph"),
        ("table", "Table 4.8: Responsibilities of the CTRL-X agents",
         ["Agent", "Responsibility", "Representative tools"],
         [["Supervisor", "Classify intent and route to one specialist", "Regex fast-route, then LLM"],
          ["RetrievalAgent", "Products, comparison, bundles, cart", "search_products_db, compare_and_decide_best"],
          ["OperationsAgent", "Store telemetry, low stock (admin only)", "operations_overview"],
          ["KnowledgeAgent", "Returns, refunds, warranty, shipping policy", "retrieve_store_knowledge"],
          ["LogisticsAgent", "A specific order and its tracking", "lookup_order_status"],
          ["GeneralAgent", "Greetings, capabilities, small talk", "None"]],
         [1.3, 2.3, 2.4]),
        ("p", "The graph terminates after exactly one specialist. This is a deliberate restriction "
              "rather than a limitation of the framework [15]: permitting specialists to call one "
              "another would allow a cycle in which the agent repeatedly searches, and on a free "
              "inference tier a cycle exhausts the rate limit within a single conversation. Bounding "
              "the graph to one hop, and bounding retrieval within that hop to at most two catalogue "
              "searches, makes the worst-case cost of a turn predictable. Behaviour that would "
              "otherwise require multiple hops, such as comparing several products, is implemented "
              "inside a single tool that performs the comparison deterministically."),
        ("h3", "4.4.2 Sequence Diagram: CTRL-X Shopping Request"),
        ("figure", "fig_4_9.png", "Figure 4.9: Sequence diagram of a CTRL-X shopping request"),
        ("h3", "4.4.3 Sequence Diagram: Visual Search"),
        ("figure", "fig_4_10.png", "Figure 4.10: Sequence diagram of visual search"),
        ("h3", "4.4.4 Sequence Diagram: Checkout and Payment"),
        ("figure", "fig_4_11.png", "Figure 4.11: Sequence diagram of checkout and payment"),
        ("h3", "4.4.5 Class Diagram"),
        ("figure", "fig_4_12.png", "Figure 4.12: Class diagram of the core back-end classes"),
        ("h3", "4.4.6 Interface Design"),
        ("p", "The back end publishes 140 routes. Table 4.9 lists the principal endpoints with their "
              "access level; the complete contract is generated as OpenAPI documentation."),
        ("table", "Table 4.9: Main API endpoints",
         ["Method", "Endpoint", "Access", "Purpose"],
         [["GET", "/api/v1/products/", "Public", "Catalogue listing with filters and sorting"],
          ["GET", "/api/v1/products/search", "Public", "Hybrid keyword search"],
          ["POST", "/api/search/visual", "Public", "Visual search from an uploaded photo"],
          ["POST", "/api/v1/search/multimodal", "Public", "Image and text rank fusion"],
          ["POST", "/api/v1/ai/transcribe", "Public", "Whisper transcription with query repair"],
          ["POST", "/api/agent/chat", "Public / bearer", "CTRL-X conversation turn"],
          ["POST", "/api/v1/auth/login", "Public", "Authenticate and issue a JWT"],
          ["GET", "/api/v1/cart/", "Customer", "Server-synchronised cart"],
          ["POST", "/api/orders/checkout", "Customer / guest", "Create an order with server pricing"],
          ["POST", "/api/v1/stripe/webhook", "Stripe signature", "Verified payment fulfilment"],
          ["GET", "/api/v1/orders/my", "Customer", "Own orders, self-healing reconciliation"],
          ["POST", "/api/v1/products/{id}/reviews", "Customer", "Submit a scored review"],
          ["POST", "/api/v1/rfq", "Customer", "Submit a B2B quotation request"],
          ["GET", "/api/v1/admin/revenue", "Admin", "Revenue by stream from live data"],
          ["DELETE", "/api/v1/products/{id}", "Admin", "Soft or hard delete with cache invalidation"],
          ["POST", "/mcp", "Scoped key", "JSON-RPC 2.0 tool invocation"],
          ["GET", "/.well-known/mcp.json", "Public", "MCP server discovery document"]],
         [0.8, 2.25, 1.05, 1.9]),
        ("h3", "4.4.7 Security Design"),
        ("p", "Security is layered. Passwords are hashed with bcrypt at cost 12. Sessions are signed "
              "JWTs carrying issuer, audience, expiry and a unique identifier; the role is never read "
              "from the token but resolved from the database on every request, so a forged role claim "
              "is worthless. Authorisation is a FastAPI dependency, which executes before the handler "
              "and before body validation. Object ownership is verified on every order, cart, "
              "quotation, notification and key endpoint. Row-level security is enabled on every table "
              "as defence in depth, and execute permission on the stored procedures is restricted to "
              "the service role."),
        ("p", "Authorisation deserves particular comment because it is where most of the audit "
              "findings in Section 6.4 originated. Three rules are now enforced without exception. "
              "First, the role is resolved from the database on every request and never read from the "
              "token, so a forged role claim is inert. Second, the role check is a dependency and "
              "therefore executes before the request body is validated, which is why a "
              "non-privileged caller receives 403 rather than a 422 that would disclose the schema. "
              "Third, every endpoint accepting an object identifier verifies ownership before "
              "returning data, and returns an identical response for a missing object and for another "
              "user's object, so the API cannot be used to enumerate what exists [11]."),
        ("h3", "4.4.8 Design Patterns"),
        ("table", "Table 4.10: Design patterns used in Penguin Store",
         ["Pattern", "Where it is used", "Benefit"],
         [["Repository", "product_repo, supabase_rest", "Isolates storage access from business logic"],
          ["Adapter", "supplier_adapter", "Swaps dropship suppliers without touching checkout"],
          ["Strategy", "Three atomic stock-decrement strategies", "Correctness survives transport failures"],
          ["Registry", "MCP tool registry", "One definition serves agents, chat and voice"],
          ["Facade", "security.py over core.security", "Preserves legacy imports during refactoring"],
          ["Single-flight", "SingleFlightAsyncCache", "Collapses concurrent misses into one query"],
          ["Circuit breaker", "Text-to-speech and audit persistence", "Stops hammering a failing service"],
          ["Context variable", "agent/identity.py", "Binds tools to the verified caller"]],
         [1.25, 2.3, 2.45]),
        ("h3", "4.4.9 User Interface Navigation Design"),
        ("p", "Navigation uses a declarative router with a persistent bottom navigation bar for Home, "
              "Discover, Cart, Support and Profile, a drawer for secondary destinations, and deep "
              "links for product pages and payment returns. Dark mode is the default theme with a "
              "light mode toggle in settings. A capability grid on the home screen exposes the eight "
              "differentiating features within one screen of the landing page."),

        ("h2", "4.5 Model Context Protocol Server Architecture"),
        ("p", "This section describes the component that most distinguishes Penguin Store from a "
              "conventional storefront. Its implementation is covered in Section 5.4 and its "
              "evaluation in Section 6.3."),
        ("h3", "4.5.1 Rationale and Protocol Model"),
        ("p", "Shopping is increasingly delegated to AI assistants. An assistant that wants to buy "
              "from a conventional store must scrape pages built for human eyes, which is fragile, "
              "unauthenticated and invisible to the retailer. The Model Context Protocol, published by "
              "Anthropic in November 2024, standardises the interface between AI applications and "
              "external systems so that integration cost falls from N times M to N plus M."),
        ("p", "Penguin Store implements an MCP **server**. All traffic is JSON-RPC 2.0 over a single "
              "HTTP endpoint, POST /mcp. A client first calls tools/list to discover the available "
              "capabilities and their JSON schemas, then calls tools/call to execute one. Because "
              "discovery happens at runtime, the client does not need prior knowledge of the store's "
              "URL structure; it learns the capabilities on connection. The server implements two "
              "protocol revisions, 2026-07-28 and 2025-11-25, negotiated through either the "
              "MCP-Protocol-Version header or the _meta object, and rejects a disagreement between "
              "them as a protocol error."),
        ("p", "The server publishes four kinds of capability: **13 tools** (callable functions), "
              "**4 resources** (readable documents addressed by URI), **2 resource templates** "
              "(parameterised URIs such as penguin://products/{id}), and **4 prompt templates** "
              "(reusable task recipes such as a budget bundle architect)."),
        ("p", "Three properties of the protocol shaped the implementation. It is stateless: every "
              "request carries its own authentication and protocol version, so no session has to be "
              "held between calls and the server scales without affinity. It is self-describing: the "
              "JSON Schema returned by tools/list is sufficient for a client to construct a valid "
              "call without documentation. And it is transport-agnostic above JSON-RPC, so the same "
              "registry is reachable over HTTP for remote clients and over standard input and output "
              "through a small bridge process, which is how desktop AI applications connect."),
        ("p", "Resources and prompts complete the model. Resources are read-only documents addressed "
              "by URI, allowing an agent to fetch the store manifest, the category list, the 3D "
              "showcase or the wholesale policy without calling a tool; resource templates "
              "parameterise this, so that penguin://products/144 resolves to one product's full "
              "profile. Prompts are reusable task recipes, such as a budget bundle architect or a "
              "trust-verified comparison, which encode the sequence of tool calls an agent should "
              "make for a common commercial task. Together they mean a newly connected agent can "
              "orient itself in the store with no bespoke integration work."),
        ("h3", "4.5.2 Unified Tool Registry"),
        ("p", "The architectural decision that gives the protocol its value is that the MCP tool "
              "registry is not a separate adapter written for external agents. It is **the single tool "
              "layer used by every intelligent surface in the product**. CTRL-X chat, the Voice "
              "Concierge and external MCP clients all execute the same validated Python handlers "
              "through the same scope checks."),
        ("p", "Two properties follow. First, there is one source of truth: a price quoted by an "
              "external procurement agent is computed by the same function that prices the customer's "
              "basket at checkout, so the two can never disagree. Second, grounding is structural "
              "rather than advisory. Because the handlers are deterministic Python that query the "
              "database, a language model cannot substitute a fabricated price or stock level; it can "
              "only compose language around values the tools returned."),
        ("table", "Table 4.11: MCP tool registry and required scopes",
         ["Tool", "Scope", "Writes", "Purpose"],
         [["search_catalog", "catalog:read", "No", "Hybrid catalogue search with filters"],
          ["get_product_full_profile", "catalog:read", "No", "Specs, stock, editions, add-ons, MOQ tiers, 3D"],
          ["audit_product_reviews", "catalog:read", "No", "Trust report, pros, cons, flagged count"],
          ["compare_and_score_products", "catalog:read", "No", "Score two to four products and pick a winner"],
          ["calculate_pricing_and_deals", "catalog:read", "No", "Authoritative quote from the checkout engine"],
          ["list_3d_showcase_models", "catalog:read", "No", "Products carrying interactive GLB models"],
          ["get_my_commerce_context", "commerce:write", "No", "Caller's cart, favourites, orders, quotations"],
          ["manage_cart_item", "commerce:write", "Yes", "Add, update or remove the caller's cart line"],
          ["toggle_favorite_product", "commerce:write", "Yes", "Save or remove a favourite"],
          ["track_my_order", "commerce:write", "No", "Caller's own order status only"],
          ["submit_b2b_rfq", "b2b:write", "Yes", "File a wholesale quotation request"],
          ["get_store_ai_telemetry", "admin:read", "No", "Administrator analytics"],
          ["list_pending_b2b_rfqs", "admin:read", "No", "Administrator quotation queue"]],
         [1.85, 1.15, 0.6, 2.4]),
        ("p", "The registry is declarative. Each tool is a single declaration carrying its name, "
              "human-readable title, description, required scope, JSON Schema for its arguments, "
              "behavioural annotations and a handler function. The descriptor published by tools/list "
              "is generated from that declaration, and the validation performed before the handler "
              "runs uses the same schema object. There is therefore no way for the advertised "
              "contract and the executed code to drift apart, which is a common defect in "
              "hand-maintained API documentation."),
        ("p", "The consequence of unification is worth stating concretely. When a shopper asks CTRL-X "
              "for the wholesale price of fifty units, when the Voice Concierge is asked the same "
              "question aloud, and when an external procurement agent calls "
              "calculate_pricing_and_deals, all three execute the identical function, which in turn "
              "calls the same pricing routine the checkout endpoint uses. There is no second "
              "implementation to keep in step, and no possibility of an agent quoting a price the "
              "store will not honour. The same argument applies to stock levels, order status and "
              "review trust."),
        ("h3", "4.5.3 Security and Governance"),
        ("p", "The protocol is only useful to a retailer if it is safe to expose. Four controls apply."),
        ("p", "**Scoped least privilege.** Four scopes exist: catalog:read for public browsing, "
              "commerce:write for the caller's own cart, favourites and orders, b2b:write for filing "
              "quotations, and admin:read for telemetry. An anonymous caller may use read-only "
              "catalogue tools and nothing else. The b2b:write scope is reserved for the Enterprise "
              "plan, and is dropped automatically from an already-issued key if the subscription "
              "lapses."),
        ("p", "**One-way hashed keys.** A key has the form ps_mcp_ followed by 43 URL-safe characters "
              "generated from a cryptographic source. Only its **SHA-256 hash** is stored in "
              "mcp_api_keys; the plaintext is displayed once at creation and never again. A database "
              "disclosure therefore yields no usable credentials. Every key carries an expiry, a "
              "revocation timestamp and a last-used timestamp."),
        ("p", "**Identity binding.** Every write tool operates on the principal identifier resolved "
              "from the key record, never on an argument. The tool schemas set additionalProperties to "
              "false, so an injected user_id argument is rejected as invalid before the handler runs. "
              "The order-tracking tool returns an identical message for an order that does not exist "
              "and one belonging to another customer, so the protocol cannot be used as an existence "
              "oracle."),
        ("p", "**Transport protections.** Browser origins outside the allowlist are rejected to "
              "prevent DNS rebinding, request bodies are capped at 256 KB, JSON-RPC batching is "
              "refused as the specification requires, and per-client rate limiting applies to the "
              "endpoint."),
        ("p", "A worked example makes the boundary concrete. Suppose an agent holding a key scoped "
              "only to catalog:read attempts to add an item to a cart. The scope check rejects the "
              "call before the handler is reached and the response is a JSON-RPC error with HTTP 403. "
              "Suppose instead the agent holds commerce:write and attempts to add the item to a "
              "different user's cart by supplying a user identifier argument. The schema sets "
              "additionalProperties to false, so the argument is rejected as invalid; and even had it "
              "been accepted, the handler reads the identifier from the authenticated principal and "
              "never from the arguments. Both failures are recorded in the audit log against the key "
              "that attempted them."),
        ("h3", "4.5.4 Auditing, Metering and Telemetry"),
        ("p", "Every invocation writes a row to mcp_audit_logs recording the method, tool name, "
              "principal type, protocol version, latency, HTTP status and outcome. The write happens "
              "in a background task so it does not delay the response. The same table serves three "
              "purposes: it is the audit trail, the telemetry source for the Agent Hub dashboard, and "
              "the **billing meter** for the metered API plans described in Section 2.4. At the time "
              "of writing it holds 43 recorded tool executions."),
        ("p", "Using one table for all three purposes is a deliberate simplification with a useful "
              "property: the number a customer is billed for is by construction the same number the "
              "security record shows and the same number the dashboard displays, so there is no "
              "reconciliation step between metering and auditing and therefore no opportunity for "
              "them to disagree. The row is written from a background task so that persistence never "
              "appears in the latency a client observes, and a circuit breaker suspends database "
              "writes for two minutes if the table is unreachable, falling back to a bounded "
              "in-memory ring buffer so telemetry degrades rather than failing the request."),
        ("table", "Table 4.12: Fields recorded for every MCP invocation",
         ["Field", "Purpose"],
         [["created_at", "Ordering and the daily quota window"],
          ["source", "Which surface issued the call: http, simulator, ctrl-x, voice or stdio-bridge"],
          ["method", "JSON-RPC method, for example tools/call or resources/read"],
          ["tool_name", "The tool executed, where the method was tools/call"],
          ["protocol_version", "Negotiated protocol revision, used for conformance analysis"],
          ["principal_type", "anonymous, jwt or api_key"],
          ["user_id and key_id", "Attribution for metering and revocation; omitted from public telemetry"],
          ["latency_ms", "Server-side duration, also returned in the Server-Timing header"],
          ["success and error_code", "Outcome, and the JSON-RPC error code where one was raised"],
          ["http_status", "Transport status, separating protocol errors from tool errors"],
          ["client_name", "Self-reported client identity from the initialize handshake"]],
         [1.7, 4.3]),
    ],
}

CHAPTERS = [CH1, CH2, CH3, CH4]
