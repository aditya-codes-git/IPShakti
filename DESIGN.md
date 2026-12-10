---
name: IPShakti Native Research Workspace
description: Private research workspaces with readable answers and inspectable evidence.
colors:
  background: "#ffffff"
  foreground: "#1d2433"
  primary: "#1671e8"
  primary-foreground: "#ffffff"
  sidebar: "#e9edf5"
  muted: "#edf1f8"
  muted-foreground: "#536277"
  subtle: "#536277"
  hover: "#e4ebf5"
  border: "#dce2ec"
  ring: "#1262cf"
  native-canvas: "#f5f7fb"
  native-reading: "#ffffff"
  native-conversation: "#f8faff"
  native-selected: "#dce6fa"
  native-blue: "#125ec0"
  native-purple: "#7556cb"
  native-orange: "#a65d17"
  task-blue: "#387fe8"
  task-red: "#da5261"
  task-orange: "#ce7928"
  dark-background: "#000000"
  dark-foreground: "#f5f5f5"
  dark-primary: "#84afff"
  dark-primary-foreground: "#101010"
  dark-sidebar: "#0d0d0d"
  dark-muted: "#171717"
  dark-muted-foreground: "#a1a1a1"
  dark-subtle: "#a1a1a1"
  dark-hover: "#202020"
  dark-border: "#262626"
  dark-ring: "#94b8ff"
  dark-native-canvas: "#000000"
  dark-native-reading: "#000000"
  dark-native-conversation: "#000000"
  dark-native-selected: "#202020"
  dark-native-blue: "#a0c2ff"
  dark-native-purple: "#bba7f5"
  dark-native-orange: "#efbf86"
  dark-task-blue: "#91b8ff"
  dark-task-red: "#f38794"
  dark-task-orange: "#eab371"
  control-border: "#7c8da5"
  action-solid-hover: "#0f62d1"
typography:
  display:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "clamp(32px,3.1vw,46px)"
    fontWeight: 650
    lineHeight: 1.13
    letterSpacing: "-.035em"
  headline:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "30px"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "-.8px"
  title:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "18px"
    fontWeight: 620
    letterSpacing: "-.3px"
  question:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.65
    letterSpacing: "0"
  body:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.85
  label:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "14px"
    fontWeight: 400
  metadata:
    fontFamily: "'Inter Variable', 'Inter', sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.7
rounded:
  control: "10px"
  navigation: "9px"
  action: "10px"
  row: "16px"
  composer: "16px"
  sheet: "0px"
  citation: "6px"
spacing:
  compact: "8px"
  control-gap: "12px"
  frame: "0px"
  field: "20px"
  section: "24px"
  reading-inset: "36px"
components:
  button-new-research:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.primary-foreground}"
    rounded: "{rounded.action}"
    height: "44px"
  button-new-research-hover:
    backgroundColor: "#075bce"
  button-icon:
    textColor: "{colors.muted-foreground}"
    rounded: "{rounded.control}"
    size: "34px"
  field:
    backgroundColor: "{colors.background}"
    textColor: "{colors.foreground}"
    rounded: "{rounded.control}"
    padding: "9px 12px"
  navigation-selected:
    backgroundColor: "{colors.native-selected}"
    textColor: "{colors.native-blue}"
    rounded: "{rounded.navigation}"
    padding: "10px 12px"
  workspace-row:
    rounded: "{rounded.row}"
    padding: "17px"
  citation:
    backgroundColor: "{colors.native-selected}"
    textColor: "{colors.native-blue}"
    rounded: "{rounded.citation}"
  composer:
    backgroundColor: "{colors.native-reading}"
    rounded: "{rounded.composer}"
---
# Design System: IPShakti Native Research Workspace

## Overview

**Creative North Star: "The Native Research Desk"**

A quiet native research desk: compact connected navigation sits beside a broad reading surface, with blue action ink and an original blue/lavender intelligence aperture. The pinned reference is Apple Notes, Finder, Preview and Intelligence as an interaction craft bar; the IPShakti logo and custom aperture retain their own identity.

Operate mode uses compact controls and real workspace rows. Read mode keeps user messages in restrained right-aligned containers and assistant answers in left-aligned document prose, with citations beside the relevant passage. Workspaces are privately owned by the signed-in user; this system does not imply shared editing or invitations.

**Key Characteristics:**
- Soft neutral canvas and an opaque reading sheet.
- Self-hosted Inter, compact navigation and generous answer leading.
- Progressive disclosure for workspace tools, source inspection and service telemetry.

## Colors

The conversation retains its user-selected faint blue tint. The light system coordinates through cool canvas, sidebar, bubble, selection and divider tokens. Composer, evidence, dialogs, popovers and elevated rows stay predominantly white. Dark colors are unchanged. Secondary text and interactive links use deeper tones than the initial reference to remain AA-readable on selected surfaces.

Cool light materials and preserved true-black dark surfaces keep research legible; action blue carries interaction, lavender identifies intelligence, and orange marks caution or ordinary non-research work. Frontmatter values are extracted from the native stylesheet; `dark-` entries map the same roles in dark mode.

### Primary

- **Action Blue:** primary actions; the dedicated new-research and send controls retain their saturated blue treatment in both themes.
- **Reading Blue:** selected navigation, citation ink and source links use the theme-aware native blue.

### Secondary

- **Intelligence Lavender:** subject icons and the aperture's blue/lavender gradient; it is identity rather than a generic status color.
- **Caution Amber:** unresolved outcomes and the international subject icon. Loader orange specifically identifies ordinary non-research work.
- **Telemetry Colors:** blue for ordinary research, red only for actual complex-routing telemetry. These are not success, failure or completion scores.

### Neutral

- **Canvas / Reading Sheet:** light destination canvases use cool near-white paper, the conversation keeps its faint blue tint, and elevated surfaces stay white. The darker cool sidebar remains distinct without a floating frame. Dark materials remain unchanged.
- **Muted / Hover / Selected:** small surface changes disclose interactivity without adding nested card chrome.
- **Foreground / Muted Foreground / Subtle:** primary text, supporting copy and compact metadata respectively; borders separate documents and rows.

**The Evidence Color Rule.** A colored research state must correspond to actual application state or service telemetry.

## Typography

**Display and Body Font:** self-hosted Inter Variable, loaded through the existing fontsource package. Every UI component inherits this stack, including portaled dialogs and settings. Browser checks require an Inter font face to reach loaded status.

**Character:** familiar native controls and a clear document hierarchy. The display role is used for the home heading; reading prose remains plain and spacious.

Inter remains the declared family for Hindi and Marathi text, including mixed Latin runs. Inter lacks Devanagari glyphs, so the browser supplies missing glyphs through its operating-system fallback. No separate script font is downloaded.

### Hierarchy

- **Display:** responsive home heading; compact-height desktop uses 37px and mobile uses 32px.
- **Headline:** destination heading, reduced to 27px on mobile.
- **Question:** ordinary 16px user-message prose at every viewport; supplied product Q&A uses a compact 14px definition list, never an oversized heading.
- **Title:** section headings; answer issue headings use 19px and 1.4 leading, reduced to 18px on mobile.
- **Body:** answer prose uses the user's text-size setting with a 16px fallback and 1.85 leading. Supporting destination prose uses 14px with 1.7–1.8 leading.
- **Label / Metadata:** compact navigation and form labels, source metadata and workspace descriptions. Keep sentence case.

**The Reading Hierarchy Rule.** User messages remain right-aligned and contained; assistant answers use document prose, with citation markers attached to the relevant claim.

## Layout

The desktop application has no outer viewport padding or inter-panel gap. A 240px sidebar joins a flexible reading pane through subtle surface contrast and a light-mode divider. Sidebar collapse leaves a 64px rail. Home is capped at 960px; conversations and the composer are capped at 840px. Destination pages cap at 1120px. The answer column uses 36px horizontal insets; source inspection can narrow it while retaining reading position.

Subject entry points use four equal columns. Recent workspaces use two columns; ordinary workspace lists use rows divided by thin rules. Workspace tabs scroll horizontally when required. Source Library uses a 0.8fr / 1.2fr list-and-preview arrangement until the 1100px breakpoint.

At 1100px and below the sidebar becomes 220px, the document preview stacks, inspector resizing stops and the main pane no longer reserves inspector space. At 880px and below navigation moves into a drawer, the frame stays flush and the inspector becomes an overlaid side sheet. At 600px and below the frame disappears, the header uses two rows (103px), subjects use two columns and workspace cards stack. The inspector becomes a full-width bottom sheet from 9dvh to the bottom, with its own scrolling content. Mobile fields use 16px text and composer action targets grow to 40px. Desktop heights at or below 780px receive tighter home spacing.

The wide inspector starts at 420px and supports 320–620px via pointer or arrow keys, changing by 20px per keypress. Closing restores focus without scrolling the original citation.

Navigation and pinned research share one vertical scroll region; pinned research never creates a nested scrollbar. The account control stays outside that region.

## Elevation & Depth

Depth is a restrained hybrid of tonal layering, subtle borders and diffuse shadows. Navigation and reading surfaces are opaque and cohesive. The sidebar has no outer rounding, outline or shadow. Dialog overlays use a dark veil and small backdrop blur. Focus is explicit: a 2px ring with 3px offset, with search-field focus applied to its container.

### Shadow Vocabulary

- **Application shell:** no pane shadows; surface contrast defines structure.
- **Composer:** `0 6px 22px #25344d08` distinguishes the input from the reading surface.
- **New research:** `0 4px 12px #1268e817` gives the main navigation action restrained emphasis.
- **Selected segment:** `0 1px 4px #00000012` lifts the active segment.
- **Dialog / Spotlight:** `0 20px 70px #0003` / `0 18px 75px #0003` separates temporary work from the underlying context.

**The Opaque Reading Rule.** Reserve blur for modal backdrops; navigation and document text sit on opaque neutral surfaces.

## Shapes

The shell and desktop inspector have square outer edges. Controls and message containers retain restrained rounded corners. The composer uses a 16px desktop radius and 18px mobile radius; workspace rows retain their existing radius. The mobile inspector uses rounded top corners (16px). Circular send buttons and the circular aperture remain distinct from rectangular controls. Do not replace line SVG icons with text glyphs.

## Components

### Buttons

New research is a full-width saturated action with a 40px minimum height, action radius and darker hover. Icon controls use a 34px square with hover wash. Shared Radix/shadcn buttons remain in dialogs and destination tools; preserve their primary, outline and ghost variants and disabled states rather than assuming every button has the navigation action's dimensions.

### Inputs / Fields

Profile and dialog fields use a thin theme border, control radius and 9px 12px padding. Search uses an icon and a focusable container; the command search opens with Cmd/Ctrl K. The composer has a separate rounded reading surface, a theme-aware focus border, media tools and a circular send control. A disabled send button reduces opacity; it does not imply a completed request.

### Navigation

The navigation sheet presents Home, My Research, Source Library, Saved Findings, Reports and Settings, with real pinned workspaces below. Active destinations use selected wash and reading-blue text. On small screens the same navigation is disclosed in a drawer. Workspace tabs use blue text and an underline for the current section.

### Chips / Citations

Citation numbers use a selected wash and a tight radius, with blue interactive ink. Dark-mode selection surfaces remain neutral. Saved-finding source buttons repeat this treatment; source metadata uses small secondary/outline badges. Segmented controls use a muted track with an opaque selected segment and subtle shadow.

### Cards / Containers

Subject entry controls use muted fill, row radius and a small subject-colored SVG icon. Workspace rows use thin borders, a selected-wash folder tile and restrained hover fill. Answers and findings favor document sections and dividers over nested cards.

### Evidence Inspector

Citation selection opens a source sheet containing the original passage, locator, version, checked date, available provenance, answer caveats and official-source link. Highlighted text uses selected wash. Preserve these limitations beside the excerpt; a citation establishes traceability, not complete current-law coverage.

### Intelligence Aperture and Research Trace

The original circular SVG aperture combines a blue/lavender gradient and a white asymmetric core. It is 70px on ordinary home, 58px on mobile and 26px in compact identity. Focus scales it to 1.06; completion rotates it 12 degrees. The core slowly oscillates at idle and rotates during research. The trace is a disclosure of observed service stages, elapsed time and returned retrieval/routing/status metadata, never private chain of thought. Missing saved telemetry is stated explicitly.

Navigation and composer chrome use 0.32s cubic-bezier(.22,1,.36,1); the main inspector margin uses .24s ease. Aperture state changes use a spring (stiffness 180, damping 22); idle and research core loops last 9s and 8s. Reduced motion removes chrome duration, the margin transition, loader animations and aperture core loops. The outer aperture state transition also becomes immediate when reduced motion is requested.

## Do's and Don'ts

### Do:
- **Do** keep citations, source dates and uncertainty adjacent to the research they qualify.
- **Do** reuse the selected blue wash for navigation, citations and passage highlights.
- **Do** preserve keyboard focus and the mobile inspector close action.
- **Do** use actual saved material for Markdown and print-ready HTML reports.

### Don't:
- **Don't** present saved findings, completed tasks or citations as legal clearance.
- **Don't** fabricate progress stages, confidence percentages or complex-routing states.
- **Don't** place private reasoning or chain of thought in the research trace.
- **Don't** imply collaborative workspaces or automatic PDF generation.

Evidence: `frontend/src/native-workspace.css`, `components/research-platform.tsx`, `components/intelligence-symbol.tsx`, `components/thought-line.tsx`, `App.tsx`; desktop light/dark, tablet and mobile captures in `planning/native-rebuild/evidence`. Captures use illustrative test data and do not establish live-provider accuracy or physical-device behavior.

Not canonized: residual 10px secondary labels in legacy dialogs are not a target for new reading surfaces. Physical-device and live-provider behavior remain outside fixture verification.
