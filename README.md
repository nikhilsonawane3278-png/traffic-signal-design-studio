# Traffic Signal Design Studio

A Streamlit web application based on the uploaded Excel workbook **Traffic Signal Design Dashboard – Indian Standard Methods**.

## Features
- Four-approach / four-phase traffic input form
- IRC:93 approximate, Webster (IRC:93), and Indo-HCM 2017 calculation methods
- Traffic composition, PCU conversion, saturation flow, cycle, green split, capacity, degree of saturation, delay and LOS
- Phase timing visualisation and method comparison
- Excel and CSV exports
- Public deployment through Streamlit Community Cloud

## Run locally

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy publicly
1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and `README.md`.
2. Open https://share.streamlit.io/ and sign in with GitHub.
3. Choose **Create app**, select the repository, branch, and `app.py` as the main file.
4. Deploy. Streamlit will provide a public `*.streamlit.app` URL.

The source workbook is included as `source_workbook.xlsx` for traceability, but the app does not require it at runtime because the calculation logic and workbook reference values are encoded in `app.py`.

## Important engineering note
The source workbook's `Std Tables` and `References` sheets state that some values were entered from built-in knowledge and must be verified against official standard documents before design use. This application reproduces those workbook values and assumptions; it does not certify a design or replace engineering review.

## Data and privacy
This starter app has no login or persistent database. Anyone with the public URL can use the calculator. Input values are processed for the current session and are not saved as project records by this app.
