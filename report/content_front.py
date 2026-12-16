"""Front matter for the Penguin Store Final / External Evaluation Report.

Text is carried over from the accepted internal report, with the typo pass applied
(notably the cover-page "CCOMSATS" -> "COMSATS" and "Agentic Ai" -> "Agentic AI")
and with the figures that changed since the internal submission brought up to date
against the live code base (125 automated tests, 13 MCP tools, 140 API routes).
"""

META = {
    "university": "COMSATS University Islamabad, Sahiwal Campus",
    "title_line1": "Penguin Store: Orchestrating E-Commerce",
    "title_line2": "Workflows through Agentic AI Systems",
    "degree": "Bachelor of Science in Computer Science (2023–2027)",
    "students": [
        {"name": "Syed Moosa Raza", "reg": "CIIT/SP23-BCS-136/SWL"},
        {"name": "Ahmad Shahzad", "reg": "CIIT/FA22-BCS-014/SWL"},
    ],
    "supervisors": "Supervisor: Syed Anwar Mehdi   •   Co-Supervisor: Bilal Shabbir Qaiser",
    "session": "Session 2023–2027   •   Department of Computer Science",
}

DECLARATION = [
    ("p", "We hereby declare that this software, neither whole nor as a part has been copied "
          "out from any source. It is further declared that we have developed this software and "
          "accompanied report entirely on the basis of our personal efforts. If any part of this "
          "project is proved to be copied out from any source or found to be reproduction of some "
          "other, we will stand by the consequences. No portion of the work presented has been "
          "submitted of any application for any other degree or qualification of this or any other "
          "university or institute of learning."),
]
DECLARATION_SIGS = ["Syed Moosa Raza", "Ahmad Shahzad"]

CERTIFICATE = [
    ("p", "It is to certify that the final year project of BS (CS) “Penguin Store: Orchestrating "
          "E-Commerce Workflows through Agentic AI Systems” was developed by SYED MOOSA RAZA "
          "(CIIT/SP23-BCS-136/SWL) and AHMAD SHAHZAD (CIIT/FA22-BCS-014/SWL) under the supervision "
          "of “Syed Anwar Mehdi” and co-supervisor “Bilal Shabbir Qaiser”, and that in their "
          "opinion it is fully adequate, in scope and quality, for the degree of Bachelor of Science "
          "in Computer Science."),
]
CERTIFICATE_SIGS = ["Supervisor", "External Examiner",
                    "Head of Department\n(Department of Computer Science)"]

EXECUTIVE_SUMMARY = [
    ("p", "Online shoppers still depend on keyword search boxes, static product grids and scripted "
          "chatbots, which fail when a customer does not know a product's exact name, wants to search "
          "with a photo or voice, or asks an open question. Small retailers also struggle to combine "
          "warehouse stock with dropshipped products in one checkout and cannot afford the "
          "infrastructure that large marketplaces use for recommendation and visual search."),
    ("p", "Penguin Store is a full-stack, AI-native e-commerce platform built to close this gap. A "
          "single Flutter code base runs on the web (penguinstore.co), Android and iOS, backed by a "
          "Python FastAPI server exposing 140 routes, Supabase PostgreSQL with pgvector, Stripe and "
          "Cash on Delivery payments, and automatic in-house or dropship fulfilment."),
    ("p", "Its intelligence comes from cooperating subsystems: CTRL-X, a LangGraph multi-agent "
          "assistant that answers only from live catalogue data; multimodal visual search that fuses "
          "cloud vision attributes with catalogue retrieval through Reciprocal Rank Fusion; "
          "Whisper-based voice search with catalogue-aware query repair; regional trending and "
          "collaborative-filtering recommenders; a review-trust engine that scores every review for "
          "authenticity; an interactive 3D product showcase; and a Model Context Protocol server."),
    ("p", "**The Model Context Protocol (MCP) server is the project's principal differentiator.** It "
          "publishes 13 schema-validated commerce tools over JSON-RPC 2.0, so that an external AI "
          "agent such as Claude Desktop or a corporate procurement bot can search the catalogue, "
          "audit review trust, compute wholesale pricing and file a formal quotation request without "
          "a human ever opening the website. The same unified tool registry also backs CTRL-X and the "
          "Voice Concierge, which gives all three interfaces one grounded source of truth and makes "
          "fabricated answers structurally impossible."),
    ("p", "The system was engineered against a hard 512 MB memory ceiling on free cloud hosting, "
          "which shaped every architectural decision: remote model inference, bounded in-memory "
          "caches, single-flight query coalescing and HTTPS data access that survives networks which "
          "block the PostgreSQL port. Commerce correctness is protected by atomic stock decrement, a "
          "three-path idempotent payment reconciliation engine and strictly server-side pricing."),
    ("p", "The platform is deployed publicly at https://penguinstore.co and passes **125 automated "
          "tests with zero failures**, including 71 security regression tests written after a full "
          "OWASP API Security Top 10 audit. Visual search reached 100% top-1 accuracy on sharp "
          "catalogue photos and 100% hit rate in the top five on blurred photos, policy retrieval was "
          "fully grounded, and CTRL-X routed every evaluated workflow correctly — all within the "
          "512 MB budget."),
]

ACKNOWLEDGEMENT = [
    ("p", "All praise is to Almighty Allah who bestowed upon us a minute portion of His boundless "
          "knowledge by virtue of which we were able to accomplish this challenging task. We are "
          "greatly indebted to our project supervisor “Syed Anwar Mehdi” and our Co-Supervisor "
          "“Bilal Shabbir Qaiser”. Without their personal supervision, advice and valuable "
          "guidance, completion of this project would have been doubtful. We are deeply indebted to "
          "them for their encouragement and continual help during this work. And we are also thankful "
          "to our parents and family who have been a constant source of encouragement for us and "
          "brought us the values of honesty and hard work."),
]
ACK_SIGS = ["Syed Moosa Raza", "Ahmad Shahzad"]

_ABBR = [
    ("AI", "Artificial Intelligence"),
    ("API", "Application Programming Interface"),
    ("ASR", "Automatic Speech Recognition"),
    ("B2B", "Business to Business"),
    ("B2C", "Business to Consumer"),
    ("CF", "Collaborative Filtering"),
    ("CNN", "Convolutional Neural Network"),
    ("COD", "Cash on Delivery"),
    ("CORS", "Cross-Origin Resource Sharing"),
    ("CRUD", "Create, Read, Update, Delete"),
    ("DFD", "Data Flow Diagram"),
    ("ERD", "Entity Relationship Diagram"),
    ("FR", "Functional Requirement"),
    ("GLB", "Binary glTF 3D Model Format"),
    ("GMV", "Gross Merchandise Value"),
    ("HMAC", "Hash-Based Message Authentication Code"),
    ("IDOR", "Insecure Direct Object Reference"),
    ("JSON-RPC", "JavaScript Object Notation Remote Procedure Call"),
    ("JWT", "JSON Web Token"),
    ("LLM", "Large Language Model"),
    ("MCP", "Model Context Protocol"),
    ("MOQ", "Minimum Order Quantity"),
    ("NFR", "Non-Functional Requirement"),
    ("ONNX", "Open Neural Network Exchange"),
    ("ORM", "Object Relational Mapping"),
    ("OWASP", "Open Worldwide Application Security Project"),
    ("RAG", "Retrieval-Augmented Generation"),
    ("RBAC", "Role-Based Access Control"),
    ("REST", "Representational State Transfer"),
    ("RFQ", "Request for Quotation"),
    ("RLS", "Row-Level Security"),
    ("RRF", "Reciprocal Rank Fusion"),
    ("SDLC", "Software Development Life Cycle"),
    ("SDD", "Software Design Description"),
    ("SRS", "Software Requirement Specification"),
    ("STT", "Speech to Text"),
    ("TTS", "Text to Speech"),
    ("UI", "User Interface"),
]

ABBREVIATIONS = [
    ("table", None, ["Abbreviation", "Expansion"],
     [[a, b] for a, b in _ABBR], [1.4, 4.6]),
]
