# Antigravity Handoff Report Template

**Use**: When handing work from Antigravity to OpenCode, or when logging session end in the Antigravity workflow.

## Session Information
- **Session ID**: {{SESSION_ID or "current"}}
- **Date**: {{DATE or "YYYY-MM-DD"}}
- **Branch**: {{BRANCH_NAME or "master"}}
- **Commit**: {{LATEST_COMMIT_SHA or "None" }}

## Agent & Workflow
- **Agent**: Antigravity
- **Framework**: OpenCode (if applicable)
- **Model**: {{MODEL_ID or "Custom"}}

## Completed Work This Session
- List files modified, created, or deleted
- Describe functional changes from the user's perspective
- Note any completed features or resolved issues

## Files Changed
| File Path | Change Type | Summary |
|-----------|-------------|---------|
| | | |

## Remaining Work
- **Current Task**: {{TASK_ID or "T005" }} — {{STATUS or "IN_PROGRESS"}}
- **Blockers**: {{Any blocking issues}}
- **Dependencies**: {{Any pending dependencies}}

## Agent Memory State
- `.agent-memory/CURRENT_STATE.md`: {{STATUS — up to date / needs update}}
- `.agent-memory/NEXT_ACTION.md`: {{STATUS — up to date / needs update}}
- `.agent-memory/KNOWN_ISSUES.md`: {{STATUS — up to date / needs update}}

## Git Synchronisation Status
- [ ] Working tree clean
- [ ] Latest commit pushed to GitHub
- [ ] Remote branch verified: `git rev-parse origin/{{BRANCH}}`
- [ ] No secrets or large unapproved files staged

## Handoff Recipient
- **To Agent**: {{OpenCode / Antigravity next session}}
- **Author**: {{Current agent name}}

## Verification Checklist (Receiving Agent)
- [ ] Fetch `git pull` and verify state matches this handoff
- [ ] Read `.agent-memory/CURRENT_STATE.md` and confirm accuracy
- [ ] Read `.agent-memory/NEXT_ACTION.md` and confirm next task
- [ ] Review any changed files for unexpected modifications
- [ ] Confirm no secrets or large files in recent commits
- [ ] Report any discrepancies before proceeding