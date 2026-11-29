# Member bootstrap

Don't fill this in by hand: `python fleet.py invite <name>` prints it, filled in with your board's location.
Add `--private` to print a version that mentions no skill or tool, only plain rules and git or folder commands.

What every invite contains:
1. who you are (name, role) and where the board is (a git repo or a synced folder), with the command to get it;
2. read `fleet/BRIEF.md` first: the goal, the deadline, and the rules you must never break;
3. write ONLY to your own file `fleet/log/<name>.md`, one line per message:
   `<ISO time with offset> | <TYPE> | <task or -> | <to or -> | <text>`;
4. JOIN now; for every task ACK within 10 min, START, an HB at least every 15 min, then DONE (paths + numbers) or BLOCKED;
5. never idle: when a task ends, START your next backlog item;
6. LIMIT before your usage runs out, with a handover note (done / half-done / commit) and your reset time;
7. REVIEW independently, VOTE with a reason, CHALLENGE any result you doubt;
8. no secrets on the board; never buy, delete or force-push anything yourself.
