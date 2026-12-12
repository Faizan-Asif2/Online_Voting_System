# 👥 Team Roles & Work Division — Online Voting System (MNA & MPA)

**Team Members:** Faizan (Member 1) & Shahbaz (Member 2)  
**Target Code Freeze & Merge:** Sunday, 11:59 PM  
**Submission & 10-Minute Live Demo:** Monday

---

## 1. Faizan (Member 1) — Authentication, Dual Ballot & Seeder

* **Git Branch:** `feat/auth-and-voting`
* **Owned Folders:** `accounts/`, `voting/`, `templates/accounts/`, `templates/voting/`
* **Already Completed on `main`:** Phase 0 Django setup, `config/settings.py`, all 9 database models, initial migrations, `base.html`, local Chart.js, and URL/decorator stubs.

### Task Checklist
1. **Dummy Data Seeder (`voting/management/commands/seed_election.py`)**
   * Build `python manage.py seed_election --reset`.
   * Seed 1 Admin superuser, 3 `NA` (MNA) + 3 `PP` (MPA) constituencies, 3–4 parties + Independent candidates, ~60 voters (50 pre-voted with **1 intentional 1st-place tie**, plus 10 unvoted test voters for the live demo).
   * Create default `ElectionConfig` active window.
2. **Two-Step Voter Authentication (`accounts/`)**
   * **Step 1 (Login):** Validate CNIC format (`XXXXX-XXXXXXX-X`), authenticate hashed password, and block brute-force attempts (5 failed tries → 5-minute cache lockout).
   * **Step 2 (Email OTP):** Generate 6-digit OTP via `secrets.randbelow`, store hashed in `EmailOTP` (5-min TTL, max 5 attempts, 60-second resend cooldown), send via Django `MAILERS` (console fallback when offline).
   * **Security:** `POST`-only logout with CSRF token; force password change on first login (optional/if time allows).
   * **Admin Credential Dispatch:** Action/view to generate random temporary passwords (`secrets.token_urlsafe`), hash via `set_password()`, and email voters.
3. **Color-Coded Dual Ballot & Receipt (`voting/`)**
   * Query **only** candidates belonging to `request.user.mna_constituency` and `request.user.mpa_constituency`.
   * Build the **Green (MNA)** + **White (MPA)** ballot UI with a confirmation modal before submission.
   * **Anti-Tampering Validation:** On `POST`, verify submitted MNA/MPA candidate IDs actually belong to the voter's assigned constituencies (`400 Bad Request` if tampered).
   * **Atomic Double-Vote Prevention:** Wrap `Voter.objects.filter(..., has_voted_mna=False, has_voted_mpa=False).update(...)` + anonymous `Vote.objects.bulk_create(...)` + `VoteReceipt` creation inside `transaction.atomic()`.
   * **Digital Vote Receipt Page (`vote_receipt`):** Show unique confirmation code (`VOTE-XXXX-XXXX`) using Post/Redirect/Get.

---

## 2. Shahbaz (Member 2) — Admin Controls, Time Locks, Rankings & Analytics

* **Git Branch:** `feat/admin-and-results`
* **Owned Folders:** `dashboard/`, `templates/dashboard/`, `static/js/`

### Task Checklist
1. **Access & Time-Lock Decorators (`dashboard/decorators.py`)**
   * Replace the Phase 0 placeholders with real server-side enforcement:
     * `@voter_required`: Allows authenticated non-staff voters only (blocks admin accounts from `/vote/`).
     * `@admin_required`: Allows authenticated staff/superusers only.
     * `@voting_open_required`: Checks `ElectionConfig.get_current().is_voting_open()` against `timezone.now()`.
     * `@results_open_required`: Checks `ElectionConfig.get_current().is_after_end()` against `timezone.now()`.
2. **Admin Live Turnout Dashboard (`dashboard/views.py`)**
   * Show total registered voters, votes cast, overall turnout %, and per-constituency turnout progress bars.
   * **Strict Integrity Rule:** Keep candidate vote counts hidden while voting is active.
3. **Schedule Control & Audit Trail (`dashboard/views.py`)**
   * Form to update `ElectionConfig` (`start_time`, `end_time`, `is_active`), validating `end_time > start_time`.
   * Require a mandatory `reason` (min 5 characters) on every change and save an append-only record to `AuditLog`.
   * Build a read-only `AuditLog` table view for the demo.
4. **Ranking & Tie-Handling Engine (`dashboard/services.py`)**
   * Compute candidate rankings per constituency using standard competition ranking (`1st`, `2nd`, `Tied for 1st`, `3rd`).
   * Compute party standings separately for **MNA** and **MPA** by:
     1. **Seats Won** (constituencies with a tie count as *"Tie — No Single Winner"*).
     2. **Total Popular Votes** and vote share %.
5. **Voter & Admin Results Pages + Offline Charts (`templates/dashboard/`, `static/js/`)**
   * **Live Countdown Timer (`static/js/countdown.js`):** Reads server ISO `end_time`, counts down every second, and auto-reloads when voting closes.
   * **Voter Results (`voter_results`):** Displays only `request.user`'s `NA` and `PP` results (never trusts URL parameters) with local Chart.js bar/doughnut charts.
   * **Admin Results (`admin_dashboard` / results view):** Tabbed **National Assembly (MNA)** and **Provincial Assembly (MPA)** views with Overall Winner cards, Party Standings tables, constituency breakdowns, and Chart.js charts.

---

## 3. Shared Integration Contract (Do Not Rename)

Both branches plug together seamlessly if these exact names stay unchanged:

| Interface | Owner | Used By | Exact Name |
| :--- | :--- | :--- | :--- |
| Decorators | Shahbaz | Faizan | `from dashboard.decorators import voter_required, admin_required, voting_open_required, results_open_required` |
| Auth URLs | Faizan | Both | `name='login'`, `name='logout'` |
| Voting URLs | Faizan | Both | `name='ballot'`, `name='vote_receipt'` |
| Dashboard URLs | Shahbaz | Both | `name='voter_results'`, `name='admin_dashboard'` |
| Base Template Blocks | Shared | Both | `{% block title %}`, `{% block content %}`, `{% block extra_js %}` |

---

## 4. Git Rules (Zero Merge Conflicts)
1. **Never edit `models.py` or `config/settings.py`** without confirming with the other teammate first.
2. **Stay strictly inside your owned folders.**
3. Push commits to your own feature branch (`feat/auth-and-voting` or `feat/admin-and-results`).
4. Merge both branches into `main` together on **Sunday at 5:00 PM** and run two timed 10-minute rehearsals.