# MamaCare – Maternal Healthcare Management Platform

**Connecting mothers, healthcare providers and maternity facilities through accessible digital healthcare.**

## 1. About MamaCare

MamaCare is a maternal healthcare management platform designed to improve access to antenatal and postnatal healthcare services by connecting mothers, patients, healthcare providers and hospitals.

The platform provides a centralized system for managing maternal health records, monitoring pregnancy progress, tracking appointments, accessing healthcare facilities and obtaining maternal health education.

MamaCare aims to support better communication between patients and healthcare providers while making maternal healthcare information more accessible.

## 2. Project Objectives

- Improve access to maternal healthcare services.
- Support digital management of antenatal care records.
- Help healthcare providers monitor pregnancy progress.
- Make it easier to locate nearby hospitals and maternity facilities.
- Improve appointment management and patient follow-ups.
- Promote responsible handling of sensitive maternal health information.

## 3. Key Features

### A. Patient Profile Management

- Patient registration and profile management.
- Patient identification and ANC registration number.
- Pregnancy information and gestational age.
- Hospital and healthcare facility information.
- Maternal health record management.

### B. Antenatal Care (ANC) Registry

- Record antenatal clinic visits.
- Track previous and upcoming ANC appointments.
- Maintain patient pregnancy records.
- View patient visit history.
- Print or export patient records where authorized.

### C. Vital Signs Monitoring

Healthcare providers can record and monitor relevant maternal health indicators, including:

- Blood pressure.
- Weight.
- Haemoglobin levels.
- Other clinically appropriate measurements.

The dashboard provides a structured view of recorded measurements and previous visits.

### D. Fetal Growth Monitoring

- Monitor recorded fetal growth measurements.
- Display fetal growth trends.
- Present gestational age information.
- Support visualization against appropriate WHO fetal growth references.

Clinical interpretation must remain the responsibility of qualified healthcare professionals.

### E. KEPI Vaccination Schedule

- Display relevant maternal vaccination schedules.
- Record administered vaccinations.
- Track upcoming vaccination dates.
- Show vaccination status, such as scheduled or administered.
- Support healthcare provider follow-ups.

### F. Appointment Management

**Patient dashboard**
- Request appointments.
- View appointment details.
- Check appointment status.
- Access healthcare information.

**Healthcare provider dashboard**
- Review appointment requests.
- Confirm or reschedule appointments.
- Update appointment status.
- Manage patient follow-ups.

### G. Hospital and Healthcare Facility Maps

MamaCare will include an interactive hospital map to help patients locate maternity and maternal healthcare services.

Proposed functionality:

- Display hospitals and maternity facilities on an interactive map.
- Show facility names, addresses and contact information.
- Display available maternity services.
- Allow users to search for hospitals by location.
- Help users identify nearby healthcare facilities.
- Provide directions to selected hospitals.
- Include hospital information such as emergency contacts and available services where verified.

**Potential technologies:**
- Leaflet.js for interactive maps.
- OpenStreetMap for map data.
- Geolocation API for optional location-based searches.

Hospital information should be verified and regularly updated. Patient medical records and pregnancy details must never be exposed through public map markers.

### H. Maternal Health Education Library

- Pregnancy education resources.
- Antenatal and postnatal care information.
- Maternal nutrition information.
- Newborn care education.
- Vaccination information.
- Maternal health awareness articles.

Educational content should be reviewed by qualified healthcare professionals.

## 4. Data Protection and Privacy

MamaCare is designed with reference to the **Kenya Data Protection Act, 2019**.

Maternal healthcare information, including pregnancy records, medical history and vital signs, is sensitive personal data and requires appropriate protection.

The platform aims to incorporate the following safeguards:

### Data Privacy Principles

- **Informed consent:** Explain why personal information is collected and how it will be used.
- **Data minimization:** Collect only information necessary for the intended healthcare purpose.
- **Purpose limitation:** Use patient information only for specified and lawful purposes.
- **Data accuracy:** Allow appropriate correction of inaccurate patient information.
- **Confidentiality:** Prevent unauthorized access to patient records.
- **Data retention:** Avoid keeping identifiable information longer than necessary.
- **Secure data transfer:** Protect information when transmitted between systems.

### Proposed Technical Security Measures

- Secure authentication for patients and healthcare providers.
- Role-based access control.
- Password hashing.
- HTTPS encryption during data transmission.
- Appropriate protection of stored patient information.
- Secure database access.
- Session management and automatic logout.
- Audit logs for access to sensitive records.
- Regular backups and recovery procedures.
- A process for reporting and responding to data breaches.

### Patient Data Rights

The platform should support applicable data subject rights, including:

- The right to be informed about personal data processing.
- The right to access personal information.
- The right to object to processing.
- The right to correction of inaccurate information.
- The right to request deletion of false or misleading information, subject to applicable law.

### Legal Reference

The project references:

- Kenya Data Protection Act, 2019.
- Data Protection (General) Regulations, 2021.
- Relevant guidance from the Office of the Data Protection Commissioner (ODPC).

**Important:** This project is a prototype and does not claim full legal compliance or certification. Before handling real patient information, the system requires a professional privacy and security assessment, appropriate legal review, and implementation of applicable regulatory requirements.

## 5. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| SQLite | Database management for the prototype |
| HTML5 | Website structure |
| CSS3 | Website styling |
| JavaScript | Frontend interactions |
| Leaflet.js | Proposed interactive hospital maps |
| OpenStreetMap | Proposed map data source |

## 6. Project Structure

```text
MamaCare/
│
├── app.py
├── requirements.txt
├── README.md
├── mamacare.db
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── patient_dashboard.html
│   ├── provider_dashboard.html
│   ├── appointments.html
│   ├── facilities.html
│   ├── library.html
│   ├── article.html
│   └── about.html
│
└── static/
    ├── css/
    │   └── style.css
    │
    └── js/
        └── main.js
```

## 7. Installation and Setup

### Prerequisites

- Python 3.
- Visual Studio Code.
- Git.
- Internet connection for installing dependencies.

### Step 1: Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
```

### Step 2: Enter the project directory

```bash
cd MamaCare
```

### Step 3: Create a virtual environment

```bash
python3 -m venv venv
```

### Step 4: Activate the virtual environment

On Linux Mint:

```bash
source venv/bin/activate
```

On Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 5: Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 6: Run the application

```bash
python app.py
```

### Step 7: Open MamaCare

Visit:

```text
http://127.0.0.1:5000
```

The SQLite database is initialized by the application when required.

## 8. Team Collaboration

MamaCare is developed collaboratively using Git and GitHub.

Team members can contribute by:

1. Cloning the project repository.
2. Creating individual development branches.
3. Working on assigned features.
4. Testing their changes.
5. Committing and pushing their code.
6. Creating pull requests for review and merging.

Example:

```bash
git checkout -b feature/hospital-maps
```

Commit changes:

```bash
git add .
git commit -m "Add hospital mapping feature"
```

Push the branch:

```bash
git push origin feature/hospital-maps
```

## 9. Future Improvements

- Interactive hospital maps and navigation.
- SMS and appointment reminders.
- Secure patient-provider messaging.
- Advanced maternal health analytics.
- Improved reporting and record export.
- Integration with verified healthcare information systems.
- Enhanced authentication and authorization.
- Secure cloud deployment and database management.

## 10. Disclaimer

MamaCare is an educational and demonstration prototype. It is not a replacement for qualified medical professionals, clinical diagnosis or emergency medical services.

Do not use this prototype to store real patient information. Clinical features, health calculations, privacy controls and security measures must be properly validated before real-world deployment.

## 11. Project Vision

Our vision is to contribute to a more connected maternal healthcare system where mothers can access healthcare information, identify nearby maternity facilities and remain connected with healthcare providers throughout their pregnancy journey.

**MamaCare – Supporting safer, more accessible and connected maternal healthcare.**
