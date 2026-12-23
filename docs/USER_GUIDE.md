# Working in Agora

## Start with one question

1. Choose **Personal** or use **+** beside Projects. Project instructions apply to each new request. Notes and decisions stay private.
2. Enter a question. Select **Parallel** for independent answers or open the mode menu for a different plan.
3. Select an advisor to change the provider, exact model, reasoning effort or role. The plus button adds advisors, including multiple models from one provider. Check the planned call count beside Send.
4. Press **Enter**. Choose a stage tab to inspect it. Use the columns or list icon to switch layout. In a long run, **More → Workflow** shows the actual routes taken by the work. Select a node to see the exact request.
5. Choose **New synthesis** to have the chair combine completed work. On a completed parallel run, **Peer critique** requests one review of competing answers. **Debate round** adds a critique and a rebuttal per participant.

The number is an invocation estimate, not a token budget or a prediction of account charges. A provider can consume usage even if you stop a call. Each CLI has its own instructions and may consume thousands of input tokens for short prompts. Provider turn counts and internal operations can differ from Agora's process count.

## Choose a workflow

The table assumes three participating advisors, one review round and the initial synthesis setting for each mode.

| Mode | Work performed | Planned calls |
| --- | --- | ---: |
| Parallel | Three independent responses. Synthesis is optional | 3 |
| Council | Independent answers, critiques, criterion scores, synthesis | 10 |
| Adversarial debate | Positions, critiques, revisions or concessions, synthesis | 10 |
| Task delegation | Proposed division, work, conditional replies, combined draft, reviews and final | Up to 12 |
| Academic peer review | Independent reviews with different lenses, editorial report | 4 |
| Brainstorming | Independent ideas, clustering, evaluations, shortlist | 8 |
| Coding & build | Architecture, implementation, review, revision, verification, documentation | 8 by default |
| Meta-review | Three comparisons of selected material and a consolidated answer | 4 |
| Theory building | Proposals, component extraction, cross-evaluation, refinement, consolidation | 13 |
| Automatic | Local keyword routing with a visible recommendation and optional synthesis | Depends on route |

**Automatic** changes its estimate as you type. Open the mode selector to override it. The optional chair classifier returns a recommendation in one call. Select **Use recommendation**, check the plan and submit separately. Automatic routing never enables file access.

**Council** requests a 0–10 score per weighted criterion for each competing answer. Valid score records receive a table. The original model output remains available even if it fails to follow the schema. Scores are assessments by peers. Agora does not invent a numeric consensus. Anonymity uses randomized labels for the current run. Textual clues or a provider's self-identification can still reveal authorship.

**Peer review** accepts manuscripts and experimental designs. Leave roles blank for defaults or enter a specialty such as construct validity, statistics, methodology, reproducibility or alternative interpretations. Attach the manuscript to every reviewer and to the chair if it should inform the final report. Review the report against primary sources. Providers may make citation errors despite explicit instructions against fabrication.

**Brainstorming** lets you edit weights under Workflow settings → Evaluation criteria. Use one line per criterion, such as `Originality = 5`. Set positive whole numbers up to 100. **Theory building** asks for definitions, assumptions, mechanisms, evidence, equations, predictions and conditions for falsification. Consider giving different advisors competing theoretical commitments.

**Delegation** can use a chair-proposed division or manual advisor assignments. Each participant may include structured questions in its work. A single exchange stage routes recognized questions to their named recipients. Missing, malformed or restricted questions generate no automatic follow-up. The budget counts the maximum possible replies.

## Advisors, roles and defaults

Codex uses the ChatGPT sign-in. Claude Code uses the Anthropic subscription. Antigravity uses the Google account, even for a Claude model in its catalog. Select a provider before the model. Codex and Google display their CLI catalogs. Claude Code accepts its default, a supported alias or an exact ID. Manual Google IDs must appear in the current catalog. **Settings → Refresh models** updates the catalogs without asking for an answer. **Test connection** requests a short real answer using that provider. It creates a new conversation and consumes usage.

Use the chair control to select any advisor. To create a separate chair, add an advisor, make it chair and turn off participation in independent stages. It still receives eligible work for chair stages. The first slot is initially selected for convenience. Changing the chair on a saved run affects future stages only. Anyone can serve.

Use **Settings** to save global instructions and current advisor defaults. Use the project menu to save overrides. **Workflow settings → Presets** saves the current plan in the current project. Loading defaults or a preset clears working-file selections, write permission and test execution. Select those again for a new coding task.

Default limits are three concurrent calls, 300 seconds per provider attempt and 24 calls per run. Choose up to eight advisors, six simultaneous calls, four planned review rounds, 64 total attempts and 3,600 seconds per call. The app allows up to eight debate rounds including additions. The server has a shared ceiling of six simultaneous advisor calls. Reduce concurrency for account limits or battery life.

## Sources and memory

- Use the paperclip or **Project library**. Choose Original source, Previous AI response or My writing, then import files or paste a conversation. A file is stored locally first. Select each recipient explicitly.
- Text-based PDFs, Markdown, plain text, UTF-8 JSON, CSV and TeX are supported. Limits include 10 MB per upload, 200 PDF pages, 300,000 extracted characters per source and 420,000 characters across selected materials. OCR is unavailable. The library stores extracted text.
- An answer based on restricted material can pass only to recipients shared by all of its inputs. To have the chair synthesize that material, include the chair. This can leave a reviewer with fewer competing responses. Inspect the graph before interpreting results.
- Choose **Include history** to send earlier prompts and the last available response group from each turn. Reattaching history explicitly authorizes a new sharing selection. **Ask this advisor** includes the selected answer and its original question in a private one-advisor turn. A plain follow-up with no source chip starts with fresh context.
- New turns use new CLI invocations. Agora supplies the recorded public text you selected. It never silently resumes an unrelated CLI session. Provider conversation identifiers are recorded if exposed.
- Communication structures include all-to-all, a ring receiving from the preceding advisor and a chair-centered arrangement. Turning off peer sharing restricts prior work to one's own contributions until synthesis. The chair still receives eligible inputs at synthesis.

## Coding safely

Set a dedicated absolute project folder under **Project settings**. Choose **Coding & build** and configure each advisor. Use **Designate as implementer** for any writers. Set an architect role if desired. All other participants are reviewers. A writer and separate reviewer are required for changes.

In Workflow settings, list relative source paths, one per line. All coding participants receive these selected texts. Agora rejects links, hidden paths, several sensitive names and unsupported extensions. Check the content yourself. Use at most 30 source files totaling 240 KB. Never submit secrets.

By default, implementation takes the form of a proposal. With isolated writes enabled, a designated implementer's validated JSON file map becomes a separate working copy under `.agora/artifacts/`. Each implementation and revision gets its own directory. Expand **Working copy & checks** for its location, checks and differences. Open the path in Finder using **Shift–Command–G**. Review the final verification and inspect the differences before manually incorporating files. Agora has no merge, push or publish action.

Syntax checks cover Python and JSON. Optional automated tests execute untrusted Python in a restricted macOS subprocess, using standard-library unittest discovery for `test_*.py`. The runner has no general shell or package installation facility. Use only with trusted material and review the test output. Generated tests can be weak or misleading. A successful exit cannot establish correctness or safety.

## Inspect, recover and export

Use the inspection icon on any card for its exact request, observed model metadata, inputs and usage. Click the eye to exclude a specific response from subsequent synthesis. This does not erase its influence on responses already generated. Use **More** for workflow, timeline, sources, disagreements or execution logs.

A failed or canceled call pauses the workflow at its stage boundary. Other active peers may finish. Retry an individual failure, resume unfinished work, or explicitly skip unsuccessful calls. Review the call estimate before confirming. Successful calls are retained. The next launch marks unfinished work as interrupted. No paid operation is restarted automatically.

The compare icon prepares the same question in another mode or opens saved results side by side. Reattach sources deliberately. Compare the same inputs, roles, model IDs and effort settings when designing a controlled experiment.

Download a run or conversation as JSON for the full record. Choose Markdown for a readable transcript. Print the current view and select Save as PDF in the system print dialog. Export a project from its settings. Use the conversation menu to rename or delete a thread. Deleting a document removes it from the library. Existing run snapshots retain it until their conversations are deleted. Deleting a conversation also removes its isolated copies. Export any work you want to keep first.

## Shortcuts

| Keys | Action |
| --- | --- |
| Enter / Shift–Enter | Submit / insert a new line |
| Command–Shift–O | New conversation |
| Command–K | Search conversation titles, prompts and answers |
| Command–B | Toggle sidebar |
| Command–comma | Settings |
| Escape | Close a dialog |
| Command–Q with Agora active | Quit the launcher and server |
