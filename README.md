# Traffic Signal Design Studio v2 — Engineering Review Build

A Streamlit application for movement-group-based signal timing screening with editable/custom phases.

## Included
- Editable movement-group demand table (approach, movement, veh/h, PCU factor, saturation flow, phase, pedestrian minimum green).
- User-defined phase settings, lost time, amber and all-red.
- Critical movement-group flow ratio selection (maximum y = q/S within each phase).
- Webster optimum cycle calculation using sum of critical phase flow ratios.
- Effective-green allocation with minimum green/pedestrian constraints.
- Movement-group capacity and v/c screening.
- Optional conflicting movement-pair checks.
- Excel and CSV exports.
- Five automated calculation tests.

## Run locally (Windows)
1. Install Python 3.11 or 3.12 from https://www.python.org/downloads/ (tick "Add Python to PATH").
2. Open this folder in File Explorer.
3. Click the address bar, type `cmd`, and press Enter.
4. Run:
   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   py -m pip install -r requirements.txt
   py -m streamlit run app.py
   ```
5. A browser tab opens at the local Streamlit address.

## Deploy on Streamlit Community Cloud
Upload these files to the GitHub repository root:
- `app.py`
- `engine.py`
- `requirements.txt`
- `README.md`
- `.gitignore`
- `test_engine.py` (optional for runtime, recommended for traceability)

Then create a Streamlit app using branch `main` and main file `app.py`.

## Engineering basis and boundaries
This is an **engineering review build**, not a certified design package. It does not claim full implementation of every IRC or Indo-HCM procedure.

- IRC:93-1985 Appendix 3 gives the Webster optimum cycle formula and defines Y as the sum of critical approach flow ratios for each phase. Section 22 discusses pedestrian green, cycle rounding, preferred maximum cycle, and phase limits.
- Indo-HCM 2017 Chapter 6 is primarily for fixed-time isolated signal-controlled intersections. It requires movement, geometry, traffic and control inputs, and includes separate saturation-flow adjustments for bus blockage, standing right-turn blockage and initial surge.
- For this release, the engineer enters PCU factors and movement-group saturation flow rates from an approved source or field measurement. The software does not invent these factors.
- Delay and LOS are intentionally not calculated in this release. The prior workbook's simplified delay implementation is not accepted as a validated Indo-HCM implementation.
- Conflict checking is only as complete as the conflict pairs entered by the engineer. An empty conflict list does not prove that a phase plan is conflict-free.
- Amber, all-red, startup loss, pedestrian clearance, lane-group definition, and saturation flow must be independently checked for the actual site.
- No signal warrants, geometric design, queue model, controller-ready intergreen, coordination, actuated control, or construction approval is provided.

## Before engineering use
1. Verify all movement groups and lane assignments from a condition diagram.
2. Enter observed/classified peak-hour demand and documented PCU factors.
3. Enter field-measured or independently derived saturation flow for each movement group.
4. Define phases from a movement conflict study; enter known incompatible movement pairs.
5. Verify phase lost time, amber, all-red and pedestrian intervals independently.
6. Compare the results with worked examples and independent calculations.
7. Obtain review and sign-off from the responsible traffic engineer/authority.

## References
- IRC:93-1985, *Guidelines on Design and Installation of Road Traffic Signals*, Section 22 and Appendices 2–3.
- CSIR–CRRI, *Indian Highway Capacity Manual (Indo-HCM)*, December 2017, Chapter 6, Signalized Intersections.
- IRC:106-1990 is a road capacity guideline; do not assume road-link PCU values automatically apply to every signalized movement group.

The original workbook should be retained separately. Do not upload a private project workbook to a public GitHub repository unless you intend it to be publicly downloadable.
