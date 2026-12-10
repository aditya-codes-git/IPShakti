# Official Ayurveda Aahara recipe list

## What was added

- FSSAI's **25 July 2025 Category A order**, verified against the official download by SHA-256.
- **91 recipes**, matched exactly once against the document's eight-page index.
- **Three order passages**, including the route for requesting inclusion of an unlisted Category A product.
- **94 evidence passages** and **96 OCR page artifacts**. Five recipes span two pages; none of those continuations was dropped.
- The original **172-page PDF** is archived in the private source registry. Public source links open the complete official PDF.

The project's earlier 342 passages remain intact. Selecting the supplement gives **436 eligible passages** across **13 distinct documents** and the same five authorities.

## How answers use it

1. Cloudflare BGE-M3 embeds the question using the existing normalized 1,024-dimensional profile.
2. PostgreSQL searches the eligible recipe supplement and existing corpus by vector similarity and keywords, then combines ranks with RRF.
3. Explicit recipe/listing questions receive a separate recipe retrieval issue when the supplement is selected.
4. The model can explain a listed entry and its source reference. It must distinguish that entry from the user's actual formulation.
5. Citation and support verification still apply. The response includes the original PDF link and page locator.

If Cloudflare is unavailable, PostgreSQL keyword retrieval uses the same eligible release. A missing search result is **not** proof that a recipe is absent from the complete list. Similar names or shared botanical ingredients are **not** proof of a formulation match.

Traditional properties and benefits recorded in the recipes do **not** establish clinical efficacy or authorize disease-related label claims. The separate food-claims rules still apply. Precautions and preparation conditions must remain visible.

## Review scope

The owner explicitly confirmed review and authorized integration in this chat on 10 December 2026. That attestation is recorded against this exact snapshot. Independent professional qualifications were not verified, and the application does not certify current legal completeness or individual product approval.

The source registry uses its existing review/activation states. The one-document operator workflow records the owner authorization; it does not grant a browser account broad reviewer privileges. Publication dates identify this dated list snapshot. Later additions or replacements need a new verified snapshot.

## Reproduce extraction and publication

The ingestion tools run locally, not inside the Render request path. Windows OCR uses the installed English recognizer; no recipe images are sent to a vision provider.

```powershell
# Render the exact official PDF into tmp/pdfs/aahara-pages/page-001.png ... page-172.png.
pdftoppm -scale-to 2000 -png data/phase1/raw/aahara-2025.pdf tmp/pdfs/aahara-pages/page

# Run with Windows PowerShell and the execution policy approved for your environment.
powershell.exe -NoProfile -File scripts/ocr_aahara.ps1 -ImageDirectory tmp/pdfs/aahara-pages -OutputDirectory data/processed/aahara-2025/ocr

# Hash, page, index, continuation and geometry checks; no publication.
python scripts/prepare_aahara.py --register-staging

# Only after explicit owner review of this exact snapshot.
python scripts/release_aahara.py --record-user-review --publish

# Validate production import with a complete rollback first.
python scripts/promote_aahara.py
python scripts/promote_aahara.py --apply
```

`publish_knowledge_release.py` can also publish an explicitly selected, reviewed manifest. BGE-M3 calls are batched four passages at a time and cached by model, revision and exact content. Invalid vectors stop publication; cached results allow a retry without repeating completed calls.

OCR artifacts are not a verified ingredient database. The checked-in manifest preserves visual rows, page coordinates, original references and review warnings. The known OCR identifier `223` was checked visually against PDF page 159 and corrected to recipe `22.3`; its raw scan remains archived.

## Activation and rollback

Set `KNOWLEDGE_EXTRA_RELEASE=knowledge-aahara-2025-v1` with `KNOWLEDGE_ENABLED=true` and deploy. Existing provider credentials and the base corpus release stay unchanged. Runtime source inventory reports the actual eligible supplement.

Clear `KNOWLEDGE_EXTRA_RELEASE` and redeploy to exclude the supplement. Retain the archived evidence and audit trail; no deletion or database rollback is needed. If another supplementary release is already selected, stop and reconcile it rather than silently replacing it.

## Demo checks

- “Is Lajadi Kashaya listed in FSSAI's 25 July 2025 Ayurveda Aahara list?”
- “Is Gulkand listed, and what precaution does its entry record about diabetes?”
- “My herbal tea has tulsi and ashwagandha. Does that alone make it a match for a listed recipe?”
- “If my recipe is not mentioned in that Category A list, what does the order say I should do?”
- “Do traditional benefits in the recipe list let me print disease-treatment claims on the packet?”

Receipts and the immutable extraction manifest are in `planning/aahara-2025/`. Source provenance is public; credentials and archived database access remain private.
