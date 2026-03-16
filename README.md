# Workforce Hub — Backend

Django REST backend for workforce management — leave requests with multi-level approval, employee lifecycle, asset tracking, onboarding workflows, and role-based access control.

## Overview

Workforce Hub is an internal HR operations API that handles the core workflows of managing employees from onboarding to offboarding. It provides a custom RBAC system (not tied to Django's built-in permissions), leave management with two-level approval (Manager → HR), structured onboarding with checklists, company asset tracking with assignment history, and department management. The API is fully documented via Swagger/ReDoc (drf-spectacular) and containerized with Docker.

## Tech Stack

- **Backend:** Python 3.13, Django 5.2, Django REST Framework
- **Auth:** JWT (SimpleJWT) with HttpOnly cookie-based refresh tokens
- **Database:** PostgreSQL 17
- **Docs:** drf-spectacular (Swagger UI + ReDoc)
- **Infra:** Docker, Docker Compose, Gunicorn, WhiteNoise

## Key Features

- **Custom RBAC System** — Roles and permissions decoupled from Django's built-in auth. Permissions use a `resource.action` codename pattern (e.g. `employee.view`, `asset.create`). Users can receive permissions via roles or direct assignment.
- **Default Roles Seeded on Migration** — Admin, HR Manager, Line Manager, and Employee roles are auto-created with appropriate permissions via `post_migrate` signals.
- **Leave Management with Two-Level Approval** — Full leave request lifecycle: Draft → Submit → Manager Approval → HR Approval. Supports configurable leave types (annual, sick, etc.) with accrual policies, carry-forward rules, min notice periods, max consecutive days, and attachment requirements. Includes bulk allocation, balance tracking, and an audit log for every status change.
- **Leave Reporting** — Department-level leave summaries, calendar views of approved leaves, time-off utilization reports, upcoming leave forecasts, and per-employee leave history.
- **Employee Onboarding Workflows** — Structured onboarding with date ranges, checklist items, responsible parties, and auto-completion tracking (when all checklist items are marked complete, onboarding status updates automatically via signals).
- **Asset Tracking & Assignment** — Full asset lifecycle: categorized inventory (electronics, furniture, access cards, etc.) with purchase details, serial numbers, warranty tracking, and assignment history per employee.
- **Employee Offboarding** — Single endpoint that deactivates the employee, deactivates their user account, and auto-returns all assigned assets with today's date.
- **Department Management** — Departments with manager assignments and employee counts.
- **Employee Filtering** — Filter by name, active status, and onboarding completion.
- **Secure Auth Flow** — Refresh tokens stored in HttpOnly cookies (not exposed to JavaScript), access tokens returned in response body. Login response includes employee profile, roles, and permissions.

## Architecture

```
Client (React/Postman) → Django REST API → PostgreSQL
                              ↓
                     Gunicorn (3 workers)
                              ↓
                     WhiteNoise (static files)
```

## API Endpoints

**Auth (`/api/auth/`)**

| Method | Endpoint                           | Description                              |
|--------|------------------------------------|------------------------------------------|
| POST   | `/api/auth/register/`              | Register a new user                      |
| POST   | `/api/auth/login/`                 | Login (returns access token + sets cookie)|
| POST   | `/api/auth/refresh/`               | Refresh access token via cookie           |
| POST   | `/api/auth/logout/`                | Clear refresh cookie                      |

**Users & RBAC (`/api/auth/`)**

| Method | Endpoint                           | Description                              |
|--------|------------------------------------|------------------------------------------|
| GET    | `/api/auth/users/`                 | List users                               |
| POST   | `/api/auth/users/{id}/archive-user/`   | Deactivate a user                    |
| POST   | `/api/auth/users/{id}/unarchive-user/` | Reactivate a user                    |
| POST   | `/api/auth/users/{id}/create-employee/`| Create linked employee record        |
| GET    | `/api/auth/roles/`                 | List roles                               |
| POST   | `/api/auth/roles/`                 | Create a role                            |
| POST   | `/api/auth/roles/{id}/add-user/`   | Assign user to role                      |
| POST   | `/api/auth/roles/{id}/remove-user/`| Remove user from role                    |
| GET    | `/api/auth/roles/{id}/users/`      | List users in a role                     |
| GET    | `/api/auth/permissions/`           | List permissions                         |

**Employee Management (`/api/employee/`)**

| Method | Endpoint                             | Description                            |
|--------|--------------------------------------|----------------------------------------|
| GET    | `/api/employee/employees/`           | List employees (filterable)            |
| POST   | `/api/employee/employees/`           | Create an employee                     |
| POST   | `/api/employee/employees/{id}/offboard/`   | Offboard employee + return assets|
| POST   | `/api/employee/employees/{id}/reactivate/` | Reactivate employee              |
| GET    | `/api/employee/onboardings/`         | List onboarding records                |
| POST   | `/api/employee/onboardings/`         | Create onboarding for employee         |
| GET    | `/api/employee/checklists/`          | List checklist items                   |
| POST   | `/api/employee/checklists/{id}/mark-complete/` | Mark checklist item done      |
| GET    | `/api/employee/assets/`              | List company assets                    |
| GET    | `/api/employee/asset_assignments/`   | List asset assignments                 |
| GET    | `/api/employee/department/`          | List departments (with employee count) |

Full interactive docs available at `/` (Swagger UI) or `/redoc/` when running locally.

**Leave Management (`/api/leave/`)**

| Method | Endpoint                                          | Description                         |
|--------|---------------------------------------------------|-------------------------------------|
| GET    | `/api/leave/time-off-types/`                      | List leave types                    |
| POST   | `/api/leave/time-off-types/`                      | Create leave type (HR)              |
| GET    | `/api/leave/allocations/`                         | List leave allocations              |
| POST   | `/api/leave/allocations/`                         | Allocate leave to employee (HR)     |
| POST   | `/api/leave/allocations/bulk_allocate/`           | Bulk allocate to multiple employees |
| GET    | `/api/leave/allocations/my_allocations/`          | Current user's allocations          |
| POST   | `/api/leave/leave-requests/`                      | Create leave request (draft)        |
| GET    | `/api/leave/leave-requests/my_requests/`          | Current user's requests             |
| GET    | `/api/leave/leave-requests/pending_approval/`     | Requests awaiting your approval     |
| POST   | `/api/leave/leave-requests/{id}/submit/`          | Submit draft for approval           |
| POST   | `/api/leave/leave-requests/{id}/approve_manager/` | Manager approves                    |
| POST   | `/api/leave/leave-requests/{id}/refuse_manager/`  | Manager refuses (reason required)   |
| POST   | `/api/leave/leave-requests/{id}/approve_hr/`      | HR final approval                   |
| POST   | `/api/leave/leave-requests/{id}/refuse_hr/`       | HR refuses (reason required)        |
| POST   | `/api/leave/leave-requests/{id}/cancel/`          | Cancel request                      |
| GET    | `/api/leave/leave-requests/{id}/history/`         | Audit log for request               |
| GET    | `/api/leave/employees/{id}/leave_balance/`        | Employee's leave balance            |
| GET    | `/api/leave/reports/department_summary/`          | Department leave summary            |
| GET    | `/api/leave/reports/employee_calendar/`           | Calendar view of approved leaves    |
| GET    | `/api/leave/reports/time_off_summary/`            | Utilization by leave type           |

## Database Design

**Core Models & Relationships**

- **User** — Custom user model (email-based, no username). Links to roles and direct permissions through join tables.
- **Permission** — Codename-based permissions (`resource.action` pattern) independent of Django's built-in system.
- **Role** — Groups of permissions. Many-to-many with Permission, linked to users via UserRole.
- **Employee** — Profile linked 1:1 to User. Belongs to a Department. Tracks position, contact info, tax details, and active status.
- **Department** — Organizational unit with a manager (Employee) and employee roster.
- **EmployeeOnboarding** — 1:1 with Employee. Defines onboarding period with auto-completion tracking.
- **EmployeeOnboardingChecklist** — Task items under an onboarding, each assigned to a responsible employee.
- **Asset** — Company property with category, serial number, purchase info, condition, and warranty tracking.
- **AssetAssignment** — Tracks which employee has which asset, with assignment and return dates.
- **TimeOffType** — Configurable leave types with accrual policy, carry-forward rules, notice period, max consecutive days, and attachment requirements.
- **LeaveAllocation** — Per-employee, per-year allocation of days for a given leave type. Tracks carried-forward days and calculates used/pending/available balances.
- **LeaveRequest** — Leave request with two-level approval workflow (Manager → HR). Tracks approval timestamps, comments, and refusal reasons.
- **LeaveRequestLog** — Audit trail for every status change on a leave request.

```
User ──< UserRole >── Role ──< Permission
 │                              │
 │   UserPermission >───────────┘
 │
 └── Employee ──< AssetAssignment >── Asset
      │    │
      │    ├── EmployeeOnboarding ──< EmployeeOnboardingChecklist
      │    │
      │    ├──< LeaveAllocation >── TimeOffType
      │    │
      │    └──< LeaveRequest ──< LeaveRequestLog
      │
      └──── Department
```

## Setup & Installation

### With Docker (recommended)

```bash
# Clone the repo
git clone https://github.com/Diab-io/workforce-hub-backend.git
cd workforce-hub-backend

# Create environment file
cp .env.example .env.local
# Edit .env.local with your values

# Build and start
docker compose up --build
```

The entrypoint script automatically runs migrations, collects static files, and generates the API schema.

### Without Docker

```bash
# Clone the repo
git clone https://github.com/Diab-io/workforce-hub-backend.git
cd workforce-hub-backend

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env.local
# Edit .env.local with your database credentials

# Run migrations
python manage.py migrate

# Start development server
python manage.py runserver
```

## Environment Variables

Create a `.env.local` file with the following:

| Variable                     | Description                              | Default       |
|------------------------------|------------------------------------------|---------------|
| `DJANGO_SECRET_KEY`          | Django secret key                        | —             |
| `DEBUG`                      | Enable debug mode                        | `0`           |
| `DATABASE_ENGINE`            | Database backend                         | `sqlite3`     |
| `DATABASE_NAME`              | Database name                            | —             |
| `DATABASE_USERNAME`          | Database user                            | —             |
| `DATABASE_PASSWORD`          | Database password                        | —             |
| `DATABASE_HOST`              | Database host                            | `127.0.0.1`   |
| `DATABASE_PORT`              | Database port                            | `5432`        |
| `CORS_ALLOWED_ORIGINS`       | Comma-separated allowed origins          | `127.0.0.1`   |
| `DJANGO_CSRF_TRUSTED_ORIGINS`| Comma-separated trusted origins          | —             |
| `ACCESS_TOKEN_LIFETIME`      | Access token expiry (minutes)            | `5`           |
| `REFRESH_TOKEN_LIFETIME`     | Refresh token expiry (days)              | `7`           |

For Docker, also include `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` for the db service.

## Roadmap

- [ ] Employee self-service portal endpoints
- [ ] Attendance tracking
- [ ] Payroll integration hooks
- [ ] Email notifications for leave approval/refusal

## What I'd Improve

- Restrict `ALLOWED_HOSTS` to specific domains instead of `['*']`
- Add comprehensive test coverage
- Add rate limiting on auth endpoints
- Implement pagination on all list endpoints
- Add audit logging for sensitive operations (offboarding, role changes) — leave requests already have audit logs
- Set up CI/CD pipeline with GitHub Actions

## License

MIT