# 🗳️ Online Voting System — MNA & MPA

A constituency-based Online Voting System built with **Django, Python, SQLite, HTML, CSS, and Vanilla JavaScript**. The system digitizes the general election process by allowing registered voters to securely cast their votes for both National Assembly (MNA) and Provincial Assembly (MPA) candidates assigned to their respective constituencies.

The application provides two-step voter authentication, anonymous ballot submission, real-time election monitoring, automated result calculations, candidate rankings, and interactive election analytics.

---

## 📌 1. Project Overview

The Online Voting System simulates a Lahore-focused general election using demonstration voters and candidates while displaying **real registered Pakistani party names** from a shared catalog (`core/party_catalog.json`).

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
- Manage voter accounts through Django Admin (`/django-admin/`), including CNIC, email, and assigned MNA/MPA constituencies.
- The current demo data command creates constituencies, parties, candidates, and voters. `core/admin.py` does not currently register constituency, party, candidate, or election configuration models for manual editing in Django Admin.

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
- Total registered non-staff voters.
- Completed dual ballots, counted from voter status flags.
- Overall turnout percentage.
- MNA and MPA constituency-wise turnout progress.

Each dual ballot creates two `Vote` rows, so turnout is computed from voter status flags rather than raw vote-row totals.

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

After the configured end time, voters can view:
- Results for only their assigned MNA and MPA constituencies.
- Winning candidates or a tie with no single winner.
- Candidate vote counts, vote shares, and rankings.
- Interactive local Chart.js result charts.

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
- Voter constituency fields are optional at the database level, but the ballot and results flows require the appropriate assignments.
- Independent candidates are represented using `party=None`.
- OTPs are stored as hashes rather than plain-text codes.
- Vote records do not contain a voter foreign key.
- Vote receipts do not contain voter or candidate identifiers.
- Only one active election configuration is permitted.

---

## 🔄 6. Application Workflow

The system operates through five major phases.

### Phase 1: Election Setup

A management command provides an automated way to populate the database with demonstration data. The command creates one administrator, six Lahore constituencies, **13 registered political parties** (the same parties shown on the home-page carousel), demonstration candidates (including independents), and 60 voters. Its standard mode seeds 50 completed ballots and 10 unvoted accounts; `--live` creates 60 unvoted accounts with an upcoming election window, and `--closed` creates an ended window for results testing.

**Single source for party names:** `core/party_catalog.json` is loaded by `core/party_data.py`. The seeder registers every catalog party in the database (with flag images from `static/images/parties/`), the home page builds its carousel from that catalog merged with live DB candidates, and election results use the same party abbreviations (for example PML-N, PPP, PTI).

Administrators can manage voters, parties, constituencies, and candidates from **Registry** (`/dashboard/registry/`). The seeder remains the fastest way to reset a full demo dataset.

The initial dataset includes:
- 3 MNA constituencies: NA-114, NA-115, NA-116 (Lahore).
- 3 MPA constituencies: PP-140, PP-141, PP-142 (Lahore).
- 13 political parties from `core/party_catalog.json` (PML-N, PPP, PTI, JUI-F, JI, MQM-P, ANP, PML-Q, BNP-Mengal, PkMAP, SIC, ITP, TLP).
- 24 demonstration candidates (4 per constituency) affiliated with those parties plus independents.
- Approximately 60 voter accounts (PUCIT demo emails `bcsf24m001@pucit.edu.pk` … `bcsf24m060@pucit.edu.pk`).

To change party metadata (leaders, showcase candidates, Wikipedia links) for the landing page, edit `core/party_catalog.json` and re-run `python manage.py seed_election --reset` so the database stays in sync.

Supported modes:
- `python manage.py seed_election --reset`: Seeds 50 pre-cast dual ballots (with an intentional 7–7 first-place tie in `NA-114`), 10 unvoted test voters, and an open voting window.
- `python manage.py seed_election --reset --live`: Seeds all 60 voters as unvoted (`0` votes cast) with an upcoming schedule so the admin can dispatch passwords before opening voting.
- `python manage.py seed_election --reset --closed`: Seeds an already-closed window for testing post-election results immediately.

### Phase 2: Two-Step Authentication

**Step 1 — CNIC & Password**

The voter enters their CNIC and temporary or existing password. Five failed login attempts trigger a five-minute lockout.

The server validates the credentials and checks account permissions. Staff and superuser accounts sign in directly without voter OTP.

**Step 2 — Email OTP**

- A six-digit OTP is generated securely.
- The OTP is stored as a hash.
- The OTP expires after 60 seconds.
- A maximum of five verification attempts is permitted.
- OTP resend is limited by a 30-second cooldown.
- Previous unused OTPs are invalidated when a new OTP is generated.
- Administrators authenticate directly without the voter OTP step.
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

### E. Tamper-Evident Integrity Ledger (Blockchain-Inspired)

The admin **Integrity Ledger** (`/dashboard/integrity/`) stores an append-only **SHA-256 hash chain**: each block links to the previous block’s hash. Anonymous ballot records and schedule audit events are written to this ledger. An administrator can **re-verify** the chain; editing old rows breaks verification. This is a **single-node** demonstration ledger (not a distributed public blockchain or cryptocurrency network).

### F. Administrative Accountability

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
| Start Time | Set by the seeded election or administrator schedule form |
| End Time | Set by the seeded election or administrator schedule form |
| Timezone | Asia/Karachi |
| Timezone-Aware Datetimes | Enabled |

The application uses Django's timezone utilities with:

`USE_TZ = True`

`TIME_ZONE = 'Asia/Karachi'`

The `ElectionConfig` model is a singleton: `save()` forces its primary key to `1`, and model validation requires `end_time` to be later than `start_time`. Voting closes when the schedule is inactive or the current time falls outside the configured window. Results unlock only after `end_time`; setting the schedule inactive does not publish results.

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

OTP codes and other outgoing email content are printed in the terminal instead of being delivered through an external email service.

A configuration flag controls the mode. The default is `DEMO_OFFLINE_EMAIL=True`; set it in `.env` to enable console email. The repository includes `.env.example` with optional SMTP environment variables for live email delivery. Copy it to `.env` and fill in the sender address and app password to enable SMTP.

The application reads `.env` in `config/settings.py` without requiring an additional dotenv package. Keep `.env` private and do not commit SMTP credentials.

Offline mode allows the application to demonstrate authentication and voting functionality without requiring an active internet connection.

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

If models change, first check whether a migration is required:

```bash
python manage.py makemigrations --check --dry-run
```

Create migrations with `python manage.py makemigrations` only when model changes are detected. A seeded demo already creates its administrator, so do not run `createsuperuser` before seeding unless you need an additional admin account.

### Step 5: Seed Demonstration Data

```bash
python manage.py check
python manage.py test -v 2
```

**Note:** The `--reset` option clears existing election and demo data before generating a fresh dataset. Use it carefully. Use `--closed` for results testing or `--live` for an all-unvoted upcoming election.

### Step 6: Start the Development Server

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

The current project is organized into four Django apps:

```text
Online_Voting_System/
├── manage.py
├── config/                 # settings, root URLs, ASGI/WSGI entry points
├── core/                   # constituencies, parties, candidates, election schedule, party_catalog.json
├── accounts/               # voter accounts, OTP authentication, credential dispatch
├── voting/                 # ballot, anonymous votes, receipts, seed command
├── dashboard/              # access decorators, turnout, schedule audit, results services
├── templates/
│   ├── accounts/
│   ├── voting/
│   └── dashboard/
├── static/
│   ├── css/
│   └── js/                  # local Chart.js, countdown, and chart scripts
├── media/                   # uploaded candidate and party images
├── requirements.txt
└── README.md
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

The current `main` branch implements the local election demo, including authentication and OTP verification, constituency-based dual voting, receipts, admin turnout and schedule controls, audit logging, and voter/admin results with ranking and charts. The project remains an educational demonstration and is not certified for legally binding elections.

---

**Built with Django and Python.**


# 🗳️ Online Voting System (MNA & MPA) — Current Implementation

## ✅ Current Implementation Status

The current `main` branch includes:

- Django 6.1 project with `core`, `accounts`, `voting`, and `dashboard` apps.
- Nine application models and their initial migrations.
- CNIC/password login, email OTP verification, temporary credential dispatch, and password-change support.
- Constituency-specific MNA and MPA ballot submission with anonymous vote records and receipts.
- Admin turnout monitoring, election schedule controls, and an audit log.
- Results calculations, candidate rankings, tie handling, voter-specific results, admin assembly results, and local charts.
- A demo seeder with standard, live, and closed-election modes.
- Optional SMTP through `.env`; offline console email is the default.

## 🚀 Quick Start

Run these commands from the repository directory on Linux/macOS:

```bash
# Create a virtual environment once, if needed
python3 -m venv venv
source venv/bin/activate

# Install project dependencies
pip install -r requirements.txt

# Apply migrations (safe to rerun)
python manage.py migrate

# Seed a fresh demo dataset; this resets existing election data
python manage.py seed_election --reset

# Start Django's development server
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. For results-only testing, use `python manage.py seed_election --reset --closed`. For a live-voting demonstration with all voters unvoted and voting scheduled to open in 10 minutes, use `python manage.py seed_election --reset --live`. Each seeding command with `--reset` replaces the existing demo records.

The demo administrator is `00000-0000000-1` with password `Admin@12345`. Seeded voter accounts use password `Vote@12345`; their exact CNICs and assigned constituencies are printed by the seeder. With offline email enabled, OTP codes appear in the server terminal.

To use SMTP, copy `.env.example` to `.env` and fill in valid credentials. Keep `.env` private and untracked. The default offline mode does not require SMTP credentials or an internet connection.

To check whether migrations are needed after model changes, run:

```bash
python manage.py makemigrations --check --dry-run
```

A “No changes detected” message means no new migration file is needed.
