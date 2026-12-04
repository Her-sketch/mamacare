# MamaCare – Maternal Healthcare Access and Coordination Prototype

MamaCare is a Flask web application prototype with two connected portals:
- Patient portal: appointment requests, appointment overview, facility directory and maternal health learning resources.
- Provider portal: appointment request overview and status updates.

The app uses SQLite and fictional demo records.

## 1. Requirements
- Python 3.10 or newer
- VS Code (recommended)
- Internet connection for Google Fonts; the app itself runs locally without external APIs

## 2. Open the project
Extract the ZIP file, open the `MamaCare` folder in VS Code, then open the integrated terminal.

## 3. Create and activate a virtual environment

Windows PowerShell:
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use Command Prompt:
```cmd
venv\Scripts\activate.bat
```

## 4. Install dependencies
```bash
python -m pip install -r requirements.txt
```

## 5. Run the application
```bash
python app.py
```

Open this address in your browser:
http://127.0.0.1:5000

## 6. Try the demo
- Landing page: `/`
- Patient dashboard: `/patient`
- Provider dashboard: `/provider`
- Appointment request: `/appointments`
- Facilities: `/facilities`
- Health library: `/library`

Submit an appointment from the patient side, then open the provider dashboard and update its status. Return to the patient dashboard to see the shared record.

The first run creates `mamacare.db` and inserts sample appointments. Delete that database file while the app is stopped if you want to reset the demo data; it will be recreated on the next run.

## Important prototype limitations
- This is a hackathon demonstration, not a production healthcare system.
- There is no real login or role-based access control. Patient and provider pages are demo routes and must not be used with real patient data.
- All sample facilities, contacts and appointments are fictional.
- Do not enter real medical or personal information.
- Educational content is starter text and must be reviewed by qualified maternal healthcare professionals and linked to authoritative health sources before public use.
- A real deployment would require secure authentication, authorization, encryption, audit logging, privacy review, backups, security testing and applicable regulatory approvals.
- The Flask development server is for local testing only. Do not deploy it as-is.

## Project structure
```text
MamaCare/
├── app.py
├── requirements.txt
├── README.md
├── mamacare.db       # created automatically on first run
├── templates/
└── static/
    ├── css/style.css
    └── js/main.js
```
