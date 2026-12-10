# General definitions must not trigger product questionnaires

Reported prompt: what is ayurveda aahara?

Cause: the server override for a planner wrongly choosing clarification recognized Define, What does ... mean, and What is the definition, but not ordinary What is / What are / What's forms. Thus a model could ask users to classify a regulatory term as food or medicine.

Fix: extend the existing checked-legal routing guard to ordinary definitions and explanations. General definitions never use the planner's draft as an answer; they still enter retrieval and answer verification. Independent named definitions do not inherit an unrelated previous product reference. Individual classification/eligibility requests and unresolved this/that references retain clarification. Intellectual property and PCT terms use the existing legal-content boundary.

Validation: 531 backend tests passed; 34 opt-in checks skipped. Adversarial planner fixtures deliberately return product questions for general definitions, then verify checked routing. Negative cases retain product-specific/ambiguous clarification. The exact reported prompt also passed against the actual staging Groq planner: legal, zero questions. This was a planning smoke test, not a claim of full answer-generation or legal correctness. No frontend, database, corpus or production changes.
