# Intake question bank (Phase 0)

Ask in **rounds**. Number every question and give your recommended default, so the human can answer "1 yes, 2 yes, 3: 16 GB" quickly. Later questions often depend on earlier answers, so don't ask them before you have the answers they need. Keep going until every line below is answered or explicitly marked "unknown, decide later". Read the result back as the Fleet Brief and get an explicit confirmation.

**Why this much detail:** in the run this skill came from, nearly every hour lost traced back to something nobody asked at the start:
- which account the git push would use;
- that the repo was private;
- when a teammate's usage limit reset;
- whether rented compute was allowed;
- what "better" meant.

## A. Goal and definition of done

1. What is the task, in one sentence?
2. What is the **deliverable**? (A file, a repo state, a model, a report, a deployed service.)
3. How will it be **judged**? Paste the rules or the rubric if there is one. Who judges?
4. What does **"better"** mean, as a number? (A score, a pass rate, latency, accuracy, the number of tests passing.) How is it measured, and with which command?
5. What is the **current baseline** on that number?
6. Is partial credit possible? Which parts are worth the most? Put effort where the points are.
7. Are there several stages, such as a qualifier and a final? Does anything carry over?

## B. Time

8. Exact deadline, with timezone. Is it the deadline for submission or for the work itself?
9. Can the deadline move? Who announces a change, and how will you hear about it?
10. Are there checkpoints before the deadline: demos, reviews, partial submissions?
11. How much time does submission need: packaging, validation, upload, making a repo public? Reserve it.
12. Does anyone have to sleep or leave, and when? Which machines go offline then?

## C. Hard rules (anything that disqualifies or breaks things)

13. Competition or licence rules: forbidden tools, models, data or pre-trained weights, required formats.
14. Things that must never be touched: files, branches, settings, production systems, OS power settings.
15. Size, time and resource limits on the deliverable (repo size, runtime, memory, CPU threads).
16. Security: which secrets exist, where they live, and who may use them. Confirm the plan never moves them.
17. Anything the human has been burned by before and wants guarded against?

## D. People and machines (one block per machine, the leader's included)

18. Name or label, owner, and how the human reaches the owner quickly (chat app, phone, sitting next to them).
19. OS and version. Are shells and permissions restricted (corporate laptop, no admin)?
20. CPU model and core count, RAM, GPU model and VRAM, free disk.
21. Network: speed, whether it's metered, whether it's stable.
22. Power: plugged in? Do sleep or power settings interrupt long jobs? (Never change them without asking.)
23. Which AI agent and model runs there (Claude Code, Codex, Cursor, Gemini CLI, Copilot, none)?
24. **Usage limits:** plan or tier, what's left now, **exact reset time**, and what happens on hitting the limit (blocked, slower, paid).
25. Skill level of the human at that machine. Can they follow commands, or must every step be exact?
26. Hours that machine and person are available, and any gaps.
27. What is that machine already set up for (repo cloned, environment built, datasets downloaded)? Setup time is real time.
28. Known quirks: popups, multiple git accounts, antivirus, VPN, small disk.

## E. Board repository and access

29. Use the existing project repo, or a separate coordination repo?
30. Private or public? If it must be public by the deadline, who flips it, and when?
31. Does **every** member have write access right now? Test it: each member pushes `JOIN`.
32. Is large-file storage needed (Git LFS for models or data)? Quota?
33. Branch policy: who may push to `main`? Do candidates go on a separate branch?
34. Which git account on each machine? Prevent account-picker popups up front (pin a credential helper).

## F. Compute and money

35. Is paid or rented compute allowed? Which provider? Is an account set up, with credit?
36. Hard budget cap, total and per hour.
37. Who approves each rental? (Default: the human, every time, with item and price stated.)
38. Auto-shutdown policy: every rented machine gets a tested destroy timer and is listed at wrap-up.
39. Keys policy: provider keys stay on the leader. Rented machines receive code (a git bundle or a clone) and data, never credentials.

## G. Quality bar (agree it before any result exists)

40. The ship rule: what evidence must a change have before it replaces the current best? (See `quality-gates.md` for a default.)
41. Held-out or "exam" data: does it exist? If not, create it now and lock it until the final pick.
42. How many repeats or seeds count as enough? What noise level do you expect?
43. Who is the independent checker for each kind of result?
44. Rollback: how is the current best tagged and backed up?
45. What does a "small but real" improvement look like? Does the human want those shipped? (Usually yes, behind the rule.)

## H. Communication with the human

46. How often do they want updates, and in what form (numbers, a table, one line)?
47. Which decisions must always come back to them (purchases, shipping, deleting, rule questions)?
48. Can they relay messages to members by phone or chat when the board isn't enough?
49. What should wake them or interrupt them, if anything?

## I. Final read-back (the Fleet Brief)

Write `fleet/BRIEF.md` from `templates/BRIEF.md` and show it in full. Ask: "Is anything wrong or missing?" Proceed only on an explicit yes. Re-confirm the brief whenever the goal, the deadline or the roster changes.
