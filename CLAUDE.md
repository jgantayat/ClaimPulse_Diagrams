# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Design material only for ClaimPulse (plan, Mermaid diagrams, Archify HTML diagrams, GitHub Pages viewer). There is no application code, no tests and no lint; the app lives in a separate repo. Served on GitHub Pages from `docs/` at `https://jgantayat.github.io/ClaimPulse_Diagrams` (`pagesBase` in the manifest).

The only build step is `python3 tools/build_docs.py` (stdlib only, run from the repo root). It reads `docs/architecture/manifest.json` and regenerates:

- `docs/architecture-flow.html` (tabbed viewer; its template is embedded in the script)
- `docs/architecture/MANIFEST.md`
- the block between `<!-- DIAGRAMS:START -->` and `<!-- DIAGRAMS:END -->` in `README.md`

Don't hand-edit any of those; change the manifest or the script and rebuild. To add, rename or reorder a diagram, edit `manifest.json`.

README previews use `docs/architecture/previews/<file>.svg` when it exists. Otherwise they fall back to `docs/mermaid/svg/<mermaid-md-stem>-<k>.svg`, where `k` is the diagram's position among manifest entries that share the same Mermaid source file. So manifest order within one source file has to match the order of the Mermaid blocks in that file.

## Background

You are continuing work that started in a claude.ai session with Jay (Janmajaya Gantayat, goes by **Jay**), a Java full-stack developer with about 5 years' experience (Spring Boot, Angular, AWS). Read `docs/handoff/context.md` first: it has every decision made so far. The complete plan is `docs/plan/claimpulse-roadmap.md`.

## Current task: generate the Archify diagrams

Jay wants every flow diagram rebuilt with the **Archify** skill, in the same style as his SyncTank repo (`https://github.com/jgantayat/synctank`, see `docs/architecture/*.html` and `docs/architecture-flow.html` there): one interactive HTML diagram per flow, a tabbed viewer, preview images, and README links to each diagram.

The Archify skill is installed locally on Jay's machine. Use it; follow its own `SKILL.md` for authoring and the `finalize` command.

### What to produce

The single source of truth is `docs/architecture/manifest.json`: **58 diagrams**, each with `file`, Archify `type`, `title`, `note` and a `source` pointing to the Mermaid section it is based on (`docs/mermaid/<path>#<anchor>`).

For every entry, in manifest order:

1. Read the Mermaid source section **and** the matching part of `docs/plan/claimpulse-roadmap.md`. The Mermaid diagram gives topology; the plan gives the facts. Don't invent components, ports, numbers or rules that aren't in either.
2. Author a fresh Archify candidate of the manifest's `type` (Archify reads Mermaid for meaning; do not copy Mermaid styling). Use Archify's working folder convention (`.archify/<type>-<slug>-<timestamp>/`); `.archify/` is gitignored.
3. Set `meta.output` so the delivered HTML lands at `docs/architecture/<file>.html`. Title = manifest `title`; subtitle = manifest `note`.
4. Run Archify `finalize` with `--quality showcase` (use `standard` for the dense ERDs 39–41 if Archify recommends it). Repair failures as Archify's delivery contract says.
5. Export a static preview: `node tools/export_preview.mjs docs/architecture/<file>.html docs/architecture/previews/<file>.svg light` (drives the viewer's own Export → SVG light in headless Chrome; Archify 3.1 has no CLI SVG exporter).

Then, once (or after each group):

6. Run `python3 tools/build_docs.py`. It rebuilds `docs/architecture-flow.html` (tabbed viewer), `docs/architecture/MANIFEST.md` and the diagram section of `README.md`, switching each README preview from the Mermaid SVG to the Archify SVG once it exists.
7. Commit per group with a conventional message, e.g. `docs(architecture): add Archify diagrams for authentication`.

### Diagram style (set by the Overview rebuild; follow it for every group)

- **Readable first.** Archify scales the canvas to the page width, so keep Architecture canvases around 1100–1300px wide and grow downward instead of sideways. A 1480px-wide map rendered 7px text.
- **Labels say what happens** (`GET /api/v1/public/stats`, `POST /eligibility/checks`, `users.changed via outbox`), not just `route`.
- **Source passports.** Set `meta.repository` to this repo at the latest *pushed* commit (`url` `https://github.com/jgantayat/ClaimPulse_Diagrams`, `provider` `github`, `link_mode` `web`) and give every node `sources` pointing at the roadmap or Mermaid lines it comes from. Run `finalize` with `--repo-root .`.
- **Cards tell the flows.** One card per flow a reader should trace, ending with a `Try ROUTE: A → B` hint for the viewer's ROUTE probe. Archify 3.1 accepts `meta.views` but doesn't render them, so don't use them.
- **Rebuilding an existing diagram:** use a new `.archify/` folder and pass `--out-dir <folder>/review-<n>`; otherwise `browser-check` refuses to overwrite the earlier run's evidence.

### Consistency rules across all 58 diagrams

- **Same names everywhere:** `gateway`, `user-service`, `claims-service`, `eligibility-service`, `audit-service`, `web`; databases `users_db`, `claims_db`, `eligibility_db`, `audit_db`; topics `users.changed`, `claims.status-changed`, `*.DLT`.
- **Dev ports:** gateway 8080, user 8081, claims 8082, eligibility 8083, audit 8084, web 4200.
- **Legend categories (reuse the same set):** Frontend, Backend service, Database, Cache, Messaging, Observability, CI/CD, Cloud/Kubernetes, External/People.
- **Environments:** TEST (k3s namespace `claimpulse-test`, auto), PRE-PROD (k3s namespace `claimpulse-preprod`, approval), PROD (Amazon EKS + RDS, approval).
- **Versions:** `X.Y.Z-snapshot.N` per merge, `X.Y.Z-rc.N` for pre-prod, `X.Y.Z` for prod; same digest from rc to prod.
- **Claim statuses:** DRAFT, SUBMITTED, ELIGIBILITY_CHECK, ELIGIBILITY_PENDING, IN_REVIEW, PENDING_INFO, APPROVED, DENIED, PAID.
- Use Archify cross-diagram links where they help: `system-context` nodes can drill down to `service-communication`, `auth-*`, `resilience-layers`, `frontend-routes`, `erd-*`, `pipeline-overview` (same-directory `.html` targets only).
- Synthetic data only. Never show real patient data, and never claim HIPAA compliance.

### Done when

- `docs/architecture/` has 58 HTML diagrams and `previews/` has 58 SVGs.
- `docs/architecture-flow.html` shows every diagram in its tab.
- `README.md` previews all come from Archify (no "Mermaid preview" tags left).
- Everything is committed and pushed.

## Working preferences (from Jay)

- Call him Jay. Java-first when there is a choice.
- He types application code himself from reference code. In the app repo, give reference code per day; don't write the app for him unless asked.
- Interview prep, when asked: sample answers grouped by topic.
