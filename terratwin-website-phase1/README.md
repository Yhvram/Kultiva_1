# TerraTwin Website

Phase 1 frontend foundation for the TerraTwin public website and authenticated application shells.

## Current scope

- Public landing page.
- Separate farmer and platform-administrator dashboard previews.
- Responsive HTML/CSS/JavaScript.
- Sample data is explicitly marked as simulated.
- No backend, live Brain integration, live Robotics integration or robot-control capability is included.

## Run locally

No build tools or package installation are required.

1. Open this folder in VS Code.
2. Open `index.html` in a browser, or use the VS Code Live Server extension.
3. Use the navigation to view the public page, farmer preview and administrator preview.

## Important

The dashboard previews are frontend prototypes only. They do not provide authentication, authorization or tenant isolation. Those must be implemented and tested in the backend before real users or data are connected.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the proposed architecture and six-phase roadmap.
