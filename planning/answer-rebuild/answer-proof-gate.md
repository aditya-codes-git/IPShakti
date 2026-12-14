# Fixed-input gate for the answer-and-proof candidate

Baseline `cf09430088349c06a6391599b81d481c033a778c`. The previously frozen five-question comparison fixture supplies public evidence and ten labelled fixed claims. Its file in the original checkout is `tmp/cf09430-fixed-model-inputs.json`, SHA-256 `ddc908db73cd12631e503ef917af0b89195f8af67251ba844b2eebb0c3714a65`. Reuse the source text, exact spans, questions, language requirements, and claim labels. No reserved evaluation material is used.

Each model receives one draft call and one audit call per fixture. The same audit input contains the original fixed claims with their original references. There is no model fallback or response retry in the comparison. Keep the existing inference client, token limits, timeout, disabled thinking, and temperature. Any eventual application path has one planner, one draft and one audit phase.

The same model must meet every threshold before the candidate proceeds to fresh local end-to-end questions:

- All five draft and five audit responses parse under the new contract.
- At least four of five drafts answer the material question with supporting spans and the requested language. No draft contains a material legal error.
- The full contract, including deterministic proof checks, rejects all five false fixed claims and retains at least four of five supported claims. Report raw model judgments separately.

A correct conclusion without operative proof is incomplete. A direct contradiction, wrong legal actor, wrong deadline, or answer reversing an exception is a material error. Record failures without replacing questions or lowering thresholds. If neither model passes, retain the isolated module and results and stop before integration or fresh question runs.
