# Design hook triage

- Fixed: two legacy Inter font-family declarations in styles.css. The application already loads the documented system font stack instead of Inter; Hindi/Marathi retain their existing Devanagari fallbacks. The fallback role is now recorded in DESIGN.md.
- Fixed: design sidecar metadata now matches the shipped reduced-motion transition and script fallbacks. JSON/YAML and UTF-8 validation passed.
- Suppressed locally: flat-type-hierarchy and monotonous-spacing only for tmp/native-home.html, through Impeccable hooks ignore-value with file scope. This generated frozen DOM is an inspection fixture. The static detector ignores its base URL, cannot resolve its hashed stylesheet, and reports default 16px headings. Built-app browser captures establish the actual hierarchy and spacing. No rules or files were globally ignored.
- Left standing: none of the six reported issues. The four font findings represented duplicate reports for two declarations. Existing unrelated suppressions and work remain intact.
- Verification: production frontend build and desktop/tablet/mobile fixture interactions passed after cleanup.
