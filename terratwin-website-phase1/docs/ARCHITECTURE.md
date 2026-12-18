# TerraTwin Website — Architecture and Implementation Roadmap

**Status:** Proposed target architecture. Integration endpoints and operational capabilities must be verified before being represented as live.

## 1. Purpose and product boundaries

TerraTwin will have two related experiences backed by a common backend:

- **Public website:** product overview, capabilities, contact/enquiry information and roadmap.
- **Authenticated application:** separate experiences for platform administrators and farmers.

The website is a management and monitoring surface. It must not imply that unverified Brain or Robotics interfaces are operational.

## 2. User roles and access boundaries

### Platform administrator
May be granted platform-wide visibility into:
- Farms and fields registered on the platform.
- UGV and UAV fleet inventory and device connectivity.
- Telemetry, device health, alerts and operational events.
- Farmer accounts, farm assignments and audit logs.

Visibility does not automatically grant permission to issue robot commands, approve farmer plans or change operational settings. Those actions require explicit, separately granted permissions and audit records.

### Farmer
May access only:
- Farms and fields assigned to that farmer.
- Their irrigation plans, reports and relevant alerts.
- Device information for devices assigned to their farms.
- Actions explicitly allowed by their role and farm assignment.

### Enforcement
Authorization must be enforced by the backend on every relevant request. Hiding navigation items or buttons is not authorization. Tenant/farm isolation must be tested at the API and database-query layers.

## 3. Recommended initial technology

Use a modular monolith to keep the first release maintainable:

| Layer | Initial choice |
|---|---|
| Public and application UI | HTML, CSS and JavaScript modules |
| Web backend | Python FastAPI |
| Data store | PostgreSQL |
| Database access/migrations | SQLAlchemy and Alembic |
| API | REST; WebSockets only where live updates are justified |
| Authentication | Secure server-managed sessions; MFA in security phase |
| Deployment | A straightforward managed application/container host and managed PostgreSQL |

Do not introduce React, Kubernetes or microservices at the beginning unless a demonstrated requirement justifies them.

## 4. Proposed repository structure

```text
terratwin-website/
├── app/
│   ├── main.py
│   ├── core/                 # configuration, identity, permissions
│   ├── database/             # connection, models, migrations
│   ├── routes/               # public, auth, farmer, admin, API
│   ├── services/             # farm, plans, audit, device services
│   ├── integrations/         # Brain and Robotics adapters
│   └── templates/            # server-rendered pages
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── tests/
├── docs/
├── .env.example
├── requirements.txt
└── README.md
```

This is the intended backend-ready structure. Phase 1 may begin with a small static frontend and evolve into this structure without changing the product boundaries.

## 5. System context and integration boundaries

### TerraTwin Brain
The Brain repository describes digital-twin and irrigation intelligence capabilities, including FAO-56-based modelling and PPO-based irrigation scheduling. The architecture document in that repository proposes API routes for farm state, plans, approvals, reports and events. Treat these routes as proposals until verified against a running implementation and its actual schemas.

### TerraTwin Robotics
The Robotics repository contains ROS 2-oriented UGV/UAV work, mission-management and safety-related components, with UGV simulation as the first validation target. The web application should consume a deliberately designed gateway/API rather than connect directly to ROS 2.

### Safe integration rules
- Never expose ROS 2/DDS directly to the public internet.
- Use a secure gateway or backend adapter for telemetry and permitted requests.
- Keep the robotics safety supervisor independent of the website.
- Do not expose physical actuator or UAV command controls until the command path, authorization, interlocks, emergency behaviour and failure modes have been validated.
- Label every value as **live**, **simulated**, **estimated** or **unavailable**.
- Do not claim an integration is operational merely because an adapter or UI placeholder exists.
- UGV simulation/monitoring is the first robotics integration target. UAV functionality remains a roadmap item until the UGV path is validated.

## 6. Security and operational requirements

Security is a release requirement, not a visual feature:
- Role-based access control (RBAC) and farm-level tenant isolation.
- MFA for privileged accounts.
- Secure, HttpOnly, SameSite cookies and safe session lifecycle.
- CSRF protection for state-changing browser requests.
- TLS in transit; secrets kept outside source control.
- Input validation, output encoding and parameterized database access.
- Rate limiting and security headers.
- Audit logs for privileged access, assignments, approvals and operational actions.
- Backups, restore testing, monitoring and dependency updates.
- Least-privilege service credentials and explicit integration permissions.

## 7. Data and product integrity

- Pricing and subscription information remains unpublished until confirmed.
- Demo data must be visibly labelled as sample/simulated.
- No real farmer, farm or device data should be shown in a public demo.
- Admin visibility is not the same as authority to operate a device or approve a plan.
- All API and integration contracts must be verified against actual implementations before enabling dependent features.

## 8. Delivery roadmap

### Phase 1 — Website and interface foundation
- Build the public-facing website.
- Establish distinct administrator and farmer application shells.
- Make the interface responsive and accessible.
- Use clearly labelled sample/simulated data only.
- Do not implement live robot control, live Brain integration or pricing claims.

### Phase 2 — Backend foundation
- Introduce FastAPI and PostgreSQL.
- Implement identity, RBAC, farm membership and tenant isolation.
- Add farm, contact and device data APIs.
- Add automated authorization and isolation tests.

### Phase 3 — Security and operational readiness
- Add MFA, CSRF protections, rate limiting and secure headers.
- Add validation, audit logging, secrets management and backup procedures.
- Add monitoring and operational checks.

### Phase 4 — Brain integration
- Verify the Brain's implemented API and data schemas.
- Build backend adapters for farm state, irrigation plans, approvals and reports.
- Add clear status and error handling for unavailable services.

### Phase 5 — Robotics integration
- Validate the UGV simulation and telemetry path first.
- Add a secure gateway and administrator fleet monitoring.
- Provide farmers only their assigned-device view.
- Consider UAV integration after the UGV path is validated.
- Keep physical command capabilities disabled until separately safety-validated.

### Phase 6 — Deployment and release
- Configure hosting, HTTPS, database, monitoring and backups.
- Complete accessibility, security, performance and recovery testing.
- Run a controlled release with documented rollback procedures.

## 9. Phase 1 acceptance criteria

Phase 1 is complete when:
1. Public landing page works on desktop and mobile.
2. Admin and farmer experiences have visibly distinct navigation and page content.
3. Demo data is clearly marked as simulated.
4. No page implies that a live Brain or Robotics integration is active.
5. No physical robot command controls are exposed.
6. Pricing is not invented or published.
7. Navigation, forms and responsive layouts pass basic manual testing.
8. The codebase has a clear README and can be run locally without external services.

## 10. Key architecture decision

Start as a modular monolith with a simple HTML/CSS/JavaScript interface and a FastAPI/PostgreSQL backend when backend work begins. Keep Brain and Robotics behind replaceable adapters. Prioritize correctness of identity, tenant boundaries and safety over feature count.
