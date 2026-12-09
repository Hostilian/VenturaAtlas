# Local agent improvement and video workflow

This is a review-only extension to the existing Venture Atlas operating system. The authoritative backlog remains .agent-system; this workflow does not establish a second task registry.

- Run `/improve-system-local` explicitly in Claude Code; select scope `ventura`. The user-level skill and the twice-weekly Windows task are installed separately on the authorized laptop.
- The scanner reads only scoped local Claude Code user turns from the last 14 days. It writes aggregate counts and generic skill/automation drafts to the user's local report directory; never copy raw logs, reports, credentials, personal records or private venture evidence into Git or Pages.
- Candidate counts are heuristic, not verified errors or measured savings. Compare against existing rules, skills, tests and actual evidence; propose at most three improvements. Human review of the exact diff is required before activation, rule edits, scheduling side effects or deployment. Use the existing authorized lifecycle and backlog for accepted changes.
- Use the existing [video studio](VIDEO_STUDIO.md) for rights-cleared product explainers. Review factual summary, storyboard, captions, masks and visual QA before export. No paid calls or automatic publication.
- Design work: establish references, typography and spacing; preserve existing functionality and evidence labels; audit desktop/mobile screenshots, keyboard and accessibility. Do not copy private screenshots or migrate architecture solely for appearance.

## Run locally

From the repository root, `python -B -m unittest discover -s tools/agent-improvement -p "test_*.py"`. To scan manually, run `python tools/agent-improvement/review_sessions.py --scope ventura`. The default output is outside the repo under ~/.local/share/agent-improvement/reports. Never set the output to a tracked path.

The global Windows task runs Mondays and Fridays at 09:00 local time. No third-party BuildPartner plugin, paid API, telemetry, account login or automatic rule activation is implied. Reports for this scope may be empty when no recent matching sessions exist.
