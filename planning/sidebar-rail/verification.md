# Collapsed sidebar parity

The collapsed rail previously used the legacy chat/search/source-coverage actions and omitted several workspace destinations. Both sizes now render NavigationLinks from the same destination list, icon components, ordering and active-state rule. New research opens the same workspace dialog, Search opens Spotlight, and Settings opens the same settings dialog. Source review remains conditional on the existing permissions. Account access and the tooltip-free expand/collapse control are preserved.

Verification: production frontend build; four UI rendering tests including menu parity, active workspace/home states and conditional admin visibility; actual collapsed-rail clicks through Home, My Research, Source Library, Saved Findings, Reports, Settings, New research and Search. Light/dark captures and the full responsive fixture flow passed without runtime errors. No backend or production changes.
