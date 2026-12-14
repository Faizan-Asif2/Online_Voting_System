# 🗳️ Online Voting System — MNA & MPA

A constituency-based Online Voting System built with **Django, Python, SQLite, HTML, CSS, and Vanilla JavaScript**. The system digitizes the general election process by allowing registered voters to securely cast their votes for both National Assembly (MNA) and Provincial Assembly (MPA) candidates assigned to their respective constituencies.

The application provides two-step voter authentication, anonymous ballot submission, real-time election monitoring, automated result calculations, candidate rankings, and interactive election analytics.

---

## 📌 1. Project Overview

The Online Voting System simulates a general election using dummy voter, candidate, constituency, and political party data.

Its primary objective is to provide a secure, transparent, and user-friendly digital voting experience while maintaining ballot secrecy and preventing duplicate voting.

### Key Highlights

- Two-step voter authentication using CNIC, password, and 60-second email OTP.
- Constituency-based MNA and MPA candidate selection (Green MNA & White MPA ballots).
- One anonymous vote per voter for each assembly seat with downloadable `.txt` & printable digital receipts.
- Server-enforced election start and end times with live countdowns.
- Real-time election turnout monitoring and confidentiality locks until voting closes.
- Automatic candidate ranking (Standard Competition Ranking) and tie detection.
- Separate MNA and MPA election results with interactive Chart.js analytics.
- Administrative credential dispatch (individual/bulk), schedule control, and append-only audit logging.
- Light & Dark civic-tech UI with offline localhost mode and `.env`-configured live Gmail SMTP support.

---

## 🛠️ 2. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django 6.1.4 |
| Database | SQLite |
| Frontend | HTML5, CSS3 (Design Tokens, Light/Dark Mode) |
| Client-side Logic | Vanilla JavaScript |
| Charts | Chart.js (Locally Bundled) |
| Authentication | Django Authentication System (`accounts.Voter`) |
| Password Security | Django Password Hashers |
| OTP Generation | Python `secrets` Module (60s TTL) |
| Email Delivery | Django 6.1 `MAILERS` (Console / Gmail SMTP via `.env`) |
| Time Management | Django Timezone Utilities (`Asia/Karachi`) |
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

A management command (`python manage.py seed_election`) populates the database with demonstration or live-class election data:

- 1 Admin superuser (`00000-0000000-1`)
- 3 MNA constituencies: `NA-114`, `NA-115`, `NA-116`
- 3 MPA constituencies: `PP-140`, `PP-141`, `PP-142`
- 4 political parties (`PCL`, `UDF`, `NRP`, `GFA`) + independent candidates (24 candidates total)
- 60 voters (`35201-1000001-1` to `35201-1000060-1`) mapped to `bcsf24m001@pucit.edu.pk`–`bcsf24m060@pucit.edu.pk` with class roster names

Supported modes:
- `python manage.py seed_election --reset`: Seeds 50 pre-cast dual ballots (with an intentional 7–7 first-place tie in `NA-114`), 10 unvoted test voters, and an open voting window.
- `python manage.py seed_election --reset --live`: Seeds all 60 voters as unvoted (`0` votes cast) with an upcoming schedule so the admin can dispatch passwords before opening voting.
- `python manage.py seed_election --reset --closed`: Seeds an already-closed window for testing post-election results immediately.

### Phase 2: Two-Step Authentication

**Step 1 — CNIC & Password**

The voter enters their CNIC and temporary or existing password.

The server validates the credentials and checks account permissions.

**Step 2 — Email OTP**

- A six-digit OTP is generated securely via `secrets.randbelow`.
- The OTP is stored as a salted hash (`EmailOTP.code_hash`).
- The OTP expires after **60 seconds** (with a live countdown on screen).
- A maximum of **5** verification attempts is permitted.
- Resend enforces a **30-second** cooldown and invalidates previous unused OTPs.
- Successful verification establishes the authenticated Django session and routes directly to the dual ballot.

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
6. Generates a unique digital vote receipt (`VOTE-XXXX-XXXX`).
7. Redirects the voter via Post/Redirect/Get to the receipt page with one-click code copy, `.txt` download, and print/PDF options.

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
- 60-second OTP expiration.
- Maximum five OTP verification attempts.
- 30-second OTP resend cooldown.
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

The application supports two email modes configured via `.env` (copied from `.env.example`, automatically loaded by `config/settings.py`):

**Live Email Mode (`DEMO_OFFLINE_EMAIL=False`)**

Uses Django 6.1's SMTP mailer (`smtp.gmail.com:587`, TLS) to deliver:
- Generated voter passwords dispatched by the Administrator (all voters, unvoted voters, selected, or individual).
- 60-second six-digit OTP verification codes on login.

Set `EMAIL_HOST_USER` and a 16-character Google App Password in `EMAIL_HOST_PASSWORD` inside `.env` (never commit `.env` to Git).

**Offline Demonstration Mode (`DEMO_OFFLINE_EMAIL=True`, Default)**

Uses Django's console email backend (`django.core.mail.backends.console.EmailBackend`).
OTP codes and credential emails are printed directly in the `runserver` terminal so you can demo offline without internet access.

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
git clone https://github.com/Faizan-Asif2/Online_Voting_System.git
cd Online_Voting_System
```

### Step 2: Create & Activate a Virtual Environment

```bash
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

- For offline terminal demo, keep `DEMO_OFFLINE_EMAIL=True`.
- For live Gmail delivery, set `DEMO_OFFLINE_EMAIL=False`, `EMAIL_HOST_USER`, and your 16-character Google App Password in `EMAIL_HOST_PASSWORD`.

### Step 5: Apply Migrations & Seed Data

```bash
python manage.py migrate

# Option A — Demo dataset (50 pre-voted + 10 unvoted + tie in NA-114, voting open):
python manage.py seed_election --reset

# Option B — Real-time class election (all 60 voters unvoted, voting upcoming):
python manage.py seed_election --reset --live
```

### Step 6: Run Automated Tests (Optional)

```bash
python manage.py check
python manage.py test -v 2
```

### Step 7: Start the Development Server

```bash
python manage.py runserver
```

Key application URLs:
- Landing page: `http://127.0.0.1:8000/`
- Login & OTP: `http://127.0.0.1:8000/accounts/login/`
- Dual Ballot (Voter): `http://127.0.0.1:8000/vote/`
- Vote Receipt & Download (Voter): `http://127.0.0.1:8000/vote/receipt/`
- Voter Results (after close): `http://127.0.0.1:8000/dashboard/my-results/`
- Admin Turnout & Schedule: `http://127.0.0.1:8000/dashboard/`
- Admin Credential Dispatch: `http://127.0.0.1:8000/accounts/credentials/`
- Admin Audit Log: `http://127.0.0.1:8000/dashboard/audit/`
- Admin Results & Analytics (after close): `http://127.0.0.1:8000/dashboard/results/`

---

## 📁 14. Project Structure

```text
Online_Voting_System/
│
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── TEAM_ROLES.md
├── db.sqlite3
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── core/                      # Constituency, Party, Candidate, ElectionConfig models
├── accounts/                  # Voter custom user, EmailOTP, 2FA login, credential dispatch
├── voting/                    # Dual ballot, atomic Vote/VoteReceipt, seed_election command
├── dashboard/                 # Decorators, turnout dashboard, schedule/audit, ranking & results
│
├── templates/
│   ├── base.html              # Civic-tech shell, navbar, Light/Dark toggle, landing hero
│   ├── 403.html / 404.html / 500.html
│   ├── accounts/              # login, verify_otp, change_password, credential_dispatch
│   ├── voting/                # ballot, vote_receipt, already_voted, voting_closed
│   ├── dashboard/             # admin_dashboard, admin_results, audit_log, voter_results, results_locked
│   └── errors/                # error_status.html
│
├── static/
│   ├── css/
│   │   └── style.css          # Design tokens (Light/Dark) and component library
│   └── js/
│       ├── chart.umd.min.js   # Local Chart.js bundle
│       ├── countdown.js       # Server-synced election timer
│       ├── admin-results.js   # Admin assembly tabs & charts
│       └── results-charts.js  # Voter constituency charts
│
└── media/
    ├── candidate_photos/
    └── party_symbols/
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

<code>Complete &amp; Integrated</code>

Both team feature tracks (`feat/auth-and-voting` by Faizan and `feat/admin-and-results` by Shahbaz) are integrated, styled with a unified Light/Dark civic-tech UI, and verified with **45/45 passing automated tests** across `accounts`, `voting`, and `dashboard`.

### Default Seeded Accounts
- **Admin (Election Commission):** CNIC `00000-0000000-1` · Password `Admin@12345`
- **60 Registered Voters:** CNIC `35201-1000001-1` to `35201-1000060-1` · Emails `bcsf24m001@pucit.edu.pk` to `bcsf24m060@pucit.edu.pk` · Initial seeded password `Vote@12345` (replaced by generated passwords when dispatched via `/accounts/credentials/`).

---

**Built with Django 6.1.4 and Python.**