# Phase 1 implementation checklist

- [x] Public landing page foundation
- [x] Responsive navigation and layout
- [x] Farmer application shell
- [x] Platform administrator application shell
- [x] Clearly label prototype/sample data
- [x] Keep robot controls out of the prototype
- [x] Avoid unverified integration claims and pricing
- [ ] Review branding, copy and imagery with the team
- [x] Chrome 159 and Firefox 162 smoke tests on all five pages at 1366 px and 390 px, 21 December 2026
- [ ] Confirm content and role terminology
- [x] Commit the architecture and Phase 1 foundation to the website repository

## Important implementation boundary

The farmer and administrator preview pages use simulated data. The signed-in workspace uses FastAPI and database-backed access control. Pricing is provisional. See the [Phase 2 checklist](../PHASE2_CHECKLIST.md) for verification.
