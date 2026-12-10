# Changelog

## v2.0 — Engineering review build
- Replaced fixed four-approach/four-phase assumptions with editable movement groups and custom phase assignments.
- Critical flow ratio is selected as the maximum q/S within each phase.
- Added explicit lost-time inputs, minimum green constraints, cycle feasibility checks and optional conflict-pair checks.
- Removed unverified hard-coded Indo-HCM PCU and saturation-flow models.
- Removed delay and LOS claims pending full verification against Indo-HCM Chapter 6.
- Added automated calculation tests and transparent engineering limitations.
