# 🗳️ Online Voting System — MNA & MPA

A constituency-based Online Voting System built with **Django, Python, SQLite, HTML, CSS, and Vanilla JavaScript**. The system digitizes the general election process by allowing registered voters to securely cast their votes for both National Assembly (MNA) and Provincial Assembly (MPA) candidates assigned to their respective constituencies.

The application provides two-step voter authentication, anonymous ballot submission, real-time election monitoring, automated result calculations, candidate rankings, and interactive election analytics.

---

## 📌 1. Project Overview

The Online Voting System simulates a general election using dummy voter, candidate, constituency, and political party data.

Its primary objective is to provide a secure, transparent, and user-friendly digital voting experience while maintaining ballot secrecy and preventing duplicate voting.

### Key Highlights

- Two-step voter authentication using CNIC, password, and email OTP.
- Constituency-based MNA and MPA candidate selection.
- One anonymous vote per voter for each assembly seat.
- Server-enforced election start and end times.
- Real-time election countdown and turnout monitoring.
- Automatic candidate ranking and tie detection.
- Separate MNA and MPA election results.
- Interactive charts and party-wise analytics.
- Administrative election management and audit logging.
- Fully functional offline localhost demonstration.

---

## 🛠️ 2. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django |
| Database | SQLite |
| Frontend | HTML5, CSS3 |
| Client-side Logic | Vanilla JavaScript |
| Charts | Chart.js (Locally Bundled) |
| Authentication | Django Authentication System |
| Password Security | Django Password Hashers |
| OTP Generation | Python `secrets` Module |
| Email Delivery | Django Email Backend (SMTP) |
| Time Management | Django Timezone Utilities |
| Version Control | Git & GitHub |

### Local Development Requirements

- Python 3.x
- Django
- SQLite
- Modern web browser
- Internet connection only if live SMTP email delivery is required

---

## 👥 3. User Roles & Permissions

The system supports two primary roles:

### A. Administrator (Election Commission)

The administrator manages election operations and monitors election progress.

**Registry Management**
- Create and manage MNA and MPA constituencies.
- Register political parties and their symbols.
- Add candidates affiliated with political parties or running as independents.
- Register voters with CNIC, email, and assigned constituencies.

**Voter Credential Management**
- Generate temporary passwords for registered voters.
- Dispatch credentials individually or in bulk through email.

**Election Schedule Management**
- Configure election start and end times.
- Extend voting hours or end voting early.
- Require a reason for every schedule modification.
- Maintain permanent audit records of schedule changes.

**Live Election Monitoring**

During active voting, administrators can monitor:
- Total registered voters.
- Total votes cast.
- Overall voter turnout percentage.
- Constituency-wise voter turnout.

Candidate vote counts remain hidden until voting closes.

**Post-Election Analytics**

After voting closes, administrators can access:
- Overall winning party based on seats won.
- Party-wise popular vote standings.
- Constituency-wise candidate rankings.
- Tie detection and reporting.
- Interactive MNA and MPA result charts.

### B. Voter

Registered voters can participate in the election through a secure voting portal.

**Authentication**
- Log in using CNIC and password.
- Verify identity using a six-digit email OTP.
- Access the voter portal only after successful verification.

**Voting**
- View candidates assigned to their MNA constituency.
- View candidates assigned to their MPA constituency.
- Select one candidate for each assembly.
- Submit both votes together in a single action.
- Receive a digital voting receipt.

**Post-Election Results**

After voting closes, voters can view:
- Their MNA constituency results.
- Their MPA constituency results.
- Winning candidates.
- Candidate vote counts and percentages.
- Candidate rankings.
- Interactive result charts.

---

## 🗳️ 4. Election & Voting Rules

The system follows these fundamental election rules:

1. Each registered voter is assigned one MNA constituency and one MPA constituency.
2. Voters can only view candidates belonging to their assigned constituencies.
3. Each voter can cast only one MNA vote and one MPA vote.
4. Both votes are submitted together in a single ballot transaction.
5. Votes are stored anonymously without a direct voter reference.
6. Voting is permitted only within the configured election time window.
7. Candidate vote counts remain confidential during active voting.
8. Results become accessible only after voting closes.
9. A constituency with tied candidates for first place is marked as having no single seat winner.

---

## 🗄️ 5. Database Design

The application uses Django ORM with SQLite for local development and demonstration.

The database consists of the following primary models:

| Model | Purpose |
|---|---|
| `Constituency` | Stores MNA and MPA constituency information. |
| `Party` | Stores political party names, abbreviations, and symbols. |
| `Candidate` | Stores candidate information and constituency affiliations. |
| `Voter` | Custom user model containing CNIC, email, assigned constituencies, and voting status. |
| `EmailOTP` | Stores hashed OTP information and verification status. |
| `Vote` | Stores anonymous candidate votes. |
| `VoteReceipt` | Generates proof of successful ballot submission. |
| `ElectionConfig` | Stores election schedule and active election configuration. |
| `AuditLog` | Maintains administrative activity records. |

### Important Database Constraints

- Constituency codes are unique.
- Party names and abbreviations are unique.
- CNIC and voter email addresses are unique.
- MNA voters must be assigned an MNA constituency.
- MPA voters must be assigned an MPA constituency.
- Independent candidates are represented using `party=None`.
- OTPs are stored as hashes rather than plain-text codes.
- Vote records do not contain a voter foreign key.
- Vote receipts do not contain voter or candidate identifiers.
- Only one active election configuration is permitted.

---

## 🔄 6. Application Workflow

The system operates through five major phases.

### Phase 1: Election Setup

The administrator prepares the election by registering:
- Constituencies.
- Political parties.
- Candidates.
- Voters.

A management command provides an automated way to populate the database with demonstration data.

The initial dataset includes:
- 3 MNA constituencies: NA-114, NA-115, NA-116.
- 3 MPA constituencies: PP-140, PP-141, PP-142.
- 3–4 political parties.
- Independent candidates.
- Approximately 60 dummy voters.

The demonstration dataset includes pre-cast votes, unvoted test accounts, and an intentional first-place tie to demonstrate ranking and tie-handling functionality.

### Phase 2: Two-Step Authentication

**Step 1 — CNIC & Password**

The voter enters their CNIC and temporary or existing password.

The server validates the credentials and checks account permissions.

**Step 2 — Email OTP**

- A six-digit OTP is generated securely.
- The OTP is stored as a hash.
- The OTP expires after five minutes.
- A maximum of five verification attempts is permitted.
- Previous unused OTPs are invalidated when a new OTP is generated.
- Successful verification establishes the authenticated Django session.

### Phase 3: Dual-Seat Voting

After authentication, voters access their personalized ballot.

**National Assembly (MNA)**
- Displays candidates belonging to the voter's assigned NA constituency.

**Provincial Assembly (MPA)**
- Displays candidates belonging to the voter's assigned PP constituency.

The voter selects one candidate for each assembly.

Before submission, a confirmation dialog displays both selections.

After confirmation, the server:
1. Validates both candidate selections.
2. Checks constituency and seat-type ownership.
3. Verifies that voting is currently open.
4. Prevents duplicate voting.
5. Stores both anonymous votes in one database transaction.
6. Generates a unique digital vote receipt.
7. Redirects the voter to the receipt page.

### Phase 4: Election Monitoring

During active voting, the administrator accesses the live dashboard.

The dashboard displays overall and constituency-wise turnout statistics.

The administrator can also modify the election schedule by providing a mandatory reason. Every schedule modification is recorded in the audit log.

Candidate vote counts remain inaccessible until the election closes.

### Phase 5: Results & Analytics

After the configured election end time, the system unlocks election results.

Results are calculated separately for MNA and MPA constituencies.

The system provides:
- Candidate-wise vote counts.
- Vote share percentages.
- Candidate rankings.
- Constituency winners.
- Tie detection.
- Party-wise popular vote standings.
- Total seats won by each party.
- Interactive Chart.js visualizations.

---

## 📊 7. Candidate Ranking & Tie Handling

The system uses **Standard Competition Ranking** to determine candidate positions.

Candidates are ordered by their total votes in descending order.

For example:

| Candidate | Votes | Rank |
|---|---:|---|
| Candidate A | 18 | 1st |
| Candidate B | 18 | 1st |
| Candidate C | 12 | 3rd |
| Candidate D | 8 | 4th |

If multiple candidates receive the highest number of votes:
- All tied candidates receive the first-place ranking.
- The constituency is flagged as a tie.
- No single seat winner is assigned.
- The tied seat is not counted as a seat won by any political party.

This ensures that party seat tallies do not incorrectly count tied constituencies as victories.

---

## 🔐 8. Security & Election Integrity

Security and data integrity are fundamental requirements of the application.

### A. Authentication Security

- CNIC-based authentication.
- Django password hashing.
- Temporary password generation using Python's `secrets` module.
- Six-digit email OTP verification.
- Hashed OTP storage.
- Five-minute OTP expiration.
- Maximum five OTP verification attempts.
- OTP resend cooldown.
- Login brute-force protection.
- Secure session management.

### B. Ballot Security

- One MNA and one MPA vote per voter.
- Server-side candidate constituency validation.
- Server-side election time validation.
- Atomic database transactions.
- Atomic conditional voter-status updates to prevent duplicate voting.
- Anonymous vote storage without voter identifiers.
- Unique digital vote receipts.

### C. Access Control

The application separates administrative and voter permissions.

- Administrators can access election management and analytics.
- Voters can access only their own assigned constituencies.
- Administrative accounts cannot use the voter voting portal.
- Unauthenticated users cannot access protected pages.
- Direct URL access cannot bypass role or election-time restrictions.

### D. Web Application Security

- CSRF protection on POST forms.
- Django template auto-escaping against XSS.
- Django ORM to prevent SQL injection.
- Server-side form and model validation.
- Secure file upload restrictions.
- POST-only logout.
- HTTP-only session and CSRF cookies.
- Reasonable session expiration.

### E. Administrative Accountability

Every election schedule modification generates an audit record containing:
- Administrator information.
- Action performed.
- Previous value.
- New value.
- Reason for modification.
- Timestamp.

Audit records are append-only through the application interface.

---

## ⏰ 9. Election Time Management

The election schedule is controlled by the server.

**Default Election Schedule**

| Setting | Default Value |
|---|---|
| Start Time | 08:00 AM |
| End Time | 05:00 PM |
| Timezone | Asia/Karachi |
| Timezone-Aware Datetimes | Enabled |

The application uses Django's timezone utilities with:

`USE_TZ = True`

`TIME_ZONE = 'Asia/Karachi'`

JavaScript displays a countdown synchronized with the server-provided election end time.

When voting closes:
- The voting interface automatically refreshes.
- New vote submissions are rejected by the backend.
- Candidate results become available.

The backend independently validates election status on every protected request rather than relying on frontend controls.

---

## 📧 10. Email & Offline Demonstration Support

The application supports two email configurations.

**Live Email Mode**

Uses Django's SMTP email backend to deliver:
- Temporary voter passwords.
- Six-digit OTP verification codes.

**Offline Demonstration Mode**

Uses Django's console email backend.

OTP codes and other outgoing email content are printed in the terminal instead of being delivered through an external email service.

A configuration flag controls the mode:

`DEMO_OFFLINE_EMAIL = True`

This allows the application to demonstrate authentication and voting functionality without requiring an active internet connection.

---

## 📈 11. Results & Visualization

Chart.js is bundled locally to ensure charts work without external CDN dependencies.

### Administrator Results Dashboard

Provides separate dashboards for:

**National Assembly (MNA)**
- Party-wise seats won.
- Popular vote standings.
- Constituency-wise candidate rankings.
- Candidate vote comparisons.

**Provincial Assembly (MPA)**
- Party-wise seats won.
- Popular vote standings.
- Constituency-wise candidate rankings.
- Candidate vote comparisons.

### Voter Results Dashboard

Provides two separate result panels:

- Your MNA Result.
- Your MPA Result.

Each panel displays the relevant constituency winner, candidate standings, vote counts, percentages, and charts.

---

## 💻 12. Offline-Safe Demonstration

The project is designed to run locally without requiring external services for its core functionality.

Offline support includes:

- SQLite database.
- Locally bundled Chart.js.
- Locally stored CSS and JavaScript assets.
- Django console email backend.
- Localhost-based authentication and voting.
- Pre-seeded election demonstration data.

Only live email delivery requires an active internet connection.

---

## 🚀 13. Installation & Setup

### Step 1: Clone the Repository

```bash
git clone <repository-url>
cd <project-folder>
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Activate it on Linux/macOS:

```bash
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Apply Database Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### Step 5: Create an Administrator

```bash
python manage.py createsuperuser
```

### Step 6: Seed Demonstration Data

```bash
python manage.py seed_election --reset
```

**Note:** The `--reset` option clears existing demonstration data before generating a fresh dataset. Use it carefully.

### Step 7: Start the Development Server

```bash
python manage.py runserver
```

Open the application in your browser:

```text
http://127.0.0.1:8000/
```

---

## 📁 14. Planned Project Structure

The following represents the intended high-level Django project organization. Exact app names and file organization will be established during development.

```text
online-voting-system/
│
├── manage.py
├── requirements.txt
├── README.md
├── db.sqlite3
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── apps/
│   ├── accounts/
│   ├── elections/
│   ├── voting/
│   ├── results/
│   └── dashboard/
│
├── templates/
│
├── static/
│   ├── css/
│   ├── js/
│   │   └── chart.umd.min.js
│   └── images/
│
└── media/
    ├── candidates/
    └── parties/
```

---

## 🎯 15. Project Objectives

The main objectives of this project are:

1. Digitize the traditional constituency-based election process.
2. Provide secure voter authentication using two-step verification.
3. Ensure voters can only vote in their assigned constituencies.
4. Prevent duplicate voting through server-side validation and database transactions.
5. Maintain anonymous ballots and voter privacy.
6. Provide transparent election monitoring and administrative accountability.
7. Automate candidate rankings, tie detection, and party-wise result calculations.
8. Deliver an interactive and accessible election experience.
9. Demonstrate the complete election lifecycle using a locally hosted Django application.

---

## ⚠️ 16. Project Scope & Disclaimer

This project is developed for **academic and educational demonstration purposes only**.

It uses dummy election data and is not intended for conducting legally binding public elections.

Although the application incorporates authentication, ballot secrecy, validation, and election integrity mechanisms, a real-world election deployment would require independent security audits, legal compliance, infrastructure hardening, accessibility testing, and formal election certification.

---

## 📌 Project Status

<code>In Development</code>

The project specification defines the intended functionality, architecture, security requirements, and demonstration workflow. Implementation details and the final application structure will evolve during development.

---

**Built with Django and Python.**


# 🗳️ Online Voting System (MNA & MPA) — Team Onboarding & Status

## ✅ What Has Already Been Done (Phase 0 on `main`)
The entire project skeleton and database layer are already configured, migrated, and tested with `python manage.py check` (0 issues):

- **Django 6.1.4 Project & Apps:** Created `config` plus all 4 apps (`core`, `accounts`, `voting`, `dashboard`).
- **Settings Configured (`config/settings.py`):**
  - Custom user model set to `AUTH_USER_MODEL = 'accounts.Voter'`.
  - Timezone set to `Asia/Karachi` (`USE_TZ = True`).
  - Static & Media directories configured (`static/`, `media/`, `templates/`).
  - Django 6.1 `MAILERS` configured with `DEMO_OFFLINE_EMAIL = True` (prints OTPs to terminal for offline demo safety).
- **All 9 Database Models & Initial Migrations Committed:**
  - `core`: `Constituency`, `Party`, `Candidate`, `ElectionConfig`
  - `accounts`: `Voter` (CNIC regex + MNA/MPA seats), `EmailOTP`
  - `voting`: `Vote` (anonymous), `VoteReceipt`
  - `dashboard`: `AuditLog`
- **Shared Stubs & Offline Assets Ready:**
  - `templates/base.html` (with `{% block content %}` and `{% block extra_js %}`).
  - `static/js/chart.umd.min.js` downloaded locally (no internet/CDN needed).
  - `config/urls.py` wired to `accounts/urls.py`, `voting/urls.py`, and `dashboard/urls.py`.
  - Placeholder decorators created in `dashboard/decorators.py` so imports work immediately.

---

## 🚀 Quick Start (For Member 2)
Run these commands to set up locally and start on your branch:

```bash
git clone [https://github.com/Faizan-Asif2/Online_Voting_System.git](https://github.com/Faizan-Asif2/Online_Voting_System.git)
cd Online_Voting_System

# Create & activate virtual environment
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate

# Install dependencies & apply existing migrations
pip install -r requirements.txt
python manage.py migrate

# Create your feature branch (DO NOT code directly on main)
git checkout -b feat/admin-and-results

# Verify server runs
python manage.py runserver