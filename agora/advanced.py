"""Templates for specialist modes. Stages execute through the same scheduler."""

import re

NAMES = {
    "delegate": "Task delegation",
    "academic": "Academic peer review",
    "brainstorm": "Brainstorming",
    "coding": "Coding & build",
    "meta": "Meta-review",
    "theory": "Theory building",
    "auto": "Automatic",
}
TASKS = {
    "proposal": "Independently propose a theory, outline its scope and explain its distinctive predictions.",
    "components": "Extract your proposal's definitions, assumptions, mechanisms, empirical predictions, mathematical formulations, supporting evidence and falsification conditions. Mark missing components explicitly.",
    "evaluate": "Cross-evaluate competing theories for internal consistency, explanatory power, evidence and discriminating tests. Avoid claims beyond the supplied material.",
    "manuscript": "Review the supplied manuscript independently through your assigned lens. Give an overall assessment, major and minor issues, and actionable revisions. Separate observations verified in the material from claims requiring verification. Never invent references, DOIs or quotations.",
    "ideas": "Propose a diverse independent set of original ideas including an unusual alternative. Explain the mechanism behind each. Defer ranking.",
    "cluster": "Group related proposals, trace duplicates to their sources and keep rare, original ideas in their own right. Give clusters stable short names.",
    "rank": "Evaluate grouped ideas against every criterion using the relative weights. Report per-criterion judgments, supporting reasons and a shortlist, retaining high-upside outliers.",
    "compare": "Map claims to sources. Label original evidence, prior AI answers and personal writing separately. Identify overlap, contradictions, unsupported claims and possible resolutions.",
    "divide": "Propose a complementary division of labour using the supplied participant labels. Specify interfaces, artifacts and dependencies for each.",
    "work": (
        'Complete your assigned subtask. Use a proposed division when supplied. Return a JSON object with "artifact" (your contribution), "assumptions", and optional "requests" (an array of {"to":"exact participant label","question":"specific dependency"}).'
    ),
    "exchange": "Answer questions addressed to your own label by the other contributors. Return a structured handoff with answers, evidence and remaining unknowns.",
    "combine": "Combine the artifacts and handoffs into a coherent draft, resolving dependencies and flagging gaps.",
    "review": "Independently review the combined work or proposed code against the original requirements. Check missing cases, defects, safety and test coverage. Give concrete fixes.",
    "architecture": "Analyze requirements, propose a minimal architecture and specify testable acceptance criteria. No changes to files.",
    "implement": "Produce a complete implementation and tests. Include regression tests named test_*.py for Python. Do not claim execution.",
    "debug": "Address the reviewers and actual check results. Debug only your own implementation and submit a complete revised version including tests.",
    "verify": "Independently verify the result, including mathematical invariants, counterexamples and tests. Separate executed evidence from proposed tests. Give a merge recommendation with blockers.",
    "classify": "Recommend one workflow for the user task. Return a JSON object with keys mode (one exact allowed identifier) and reason. Do not perform the task.",
}
SUMMARIES = {
    "academic": "Write a consolidated editorial report, separating verifiable findings, claims to check, revisions and a reasoned recommendation. Never fabricate citations.",
    "theory": "Present surviving mechanisms, competing explanations and experimentally distinguishable predictions. Retain uncertainty.",
    "brainstorm": "Return an actionable shortlist based on the weights. Include duplicate clusters and unconventional alternatives.",
    "meta": "Attribute claims to the original material. Distinguish the user's writing and AI statements. Do not treat agreement as verification.",
    "coding": "Give final documentation, installation and test instructions, review findings and remaining risks. Never state that code was merged or tests passed without evidence.",
    "delegate": "Deliver the reviewed work, identify unresolved dependencies and credit artifacts by label.",
}
LENSES = [
    "Theoretical contribution and literature coverage",
    "Methodology, construct validity and statistics",
    "Scientific validity, reproducibility and alternative interpretations",
    "Research ethics and limitations",
]
DUTIES = [
    "Requirements and foundations",
    "Develop the core solution",
    "Edge cases, validation and risks",
    "Alternative approach",
    "Integration and examples",
    "Evidence review",
    "Testing",
    "Documentation",
]


def route(text):
    for mode, pattern in [
        ("academic", r"peer[- ]review|manuscript|research proposal|review (this|my|the) paper"),
        (
            "meta",
            r"meta[- ]review|compare (?:these|the) (?:answers|documents|responses|conversations)",
        ),
        (
            "coding",
            r"debug|refactor|write (?:a )?(?:script|function|program)|implement|python|typescript|code review|unit test",
        ),
        ("theory", r"theor(?:y|ies|etical)|falsifiability|explanatory mechanism"),
        ("brainstorm", r"brainstorm|(?:generate|suggest|propose) .*ideas|ideate"),
        ("debate", r"debate|adversarial|argue|counterargument|pros and cons|steelman"),
        ("delegate", r"subtasks|delegate|division of labo[u]?r|divide the work"),
        ("council", r"evaluate|choose|decide|assess|compare|consensus|recommend"),
    ]:
        if re.search(pattern, text, re.I):
            return mode
    return "parallel"


def stages(c, mode, stage):
    members = c.members
    chair = [c.chair]

    def group(kind, n=1):
        return stage(kind, members, n)

    def lead(kind):
        return stage(kind, chair)

    if mode == "theory":
        return [group("proposal"), group("components")] + [
            group(k, n) for n in range(1, c.rounds + 1) for k in ("evaluate", "rebuttal")
        ]
    if mode == "academic":
        return [group("manuscript")]
    if mode == "brainstorm":
        return [group("ideas"), lead("cluster"), group("rank")]
    if mode == "meta":
        return [group("compare")]
    if mode == "delegate":
        return ([lead("divide")] if c.propose else []) + [
            group("work"),
            group("exchange"),
            lead("combine"),
            group("review"),
        ]
    if mode == "coding":
        writers = [a.id for a in c.agents if a.participant and a.implement]
        reviewers = [id for id in members if id not in writers]
        if c.writes and (not writers or not reviewers):
            raise ValueError("For writes choose an implementer and a separate reviewer.")
        architects = [id for id in members if "architect" in c.agent(id).role.lower()]
        implementers = writers or [members[1 if len(members) > 1 else 0]]
        reviewers = [id for id in members if id not in implementers] or members
        return [
            stage("architecture", architects or chair),
            stage("implement", implementers),
            stage("review", reviewers),
            stage("debug", implementers),
            stage("verify", reviewers),
        ]
    return []


def enrich(run, c, kind, a, context, label):
    mode = run["mode"]
    additional = ""
    if kind == "classify":
        context["allowed_identifiers"] = ["parallel", "council", "debate"] + [
            k for k in NAMES if k != "auto"
        ]
    if kind == "synthesis":
        additional = " " + SUMMARIES.get(mode, "")
    if kind == "manuscript" and not a.role:
        context["role"] = LENSES[c.members.index(a.id) % len(LENSES)]
    if kind in ("divide", "work", "exchange"):
        context["participants"] = [
            {"label": label(i), "role": c.agent(i).role or DUTIES[n]}
            for n, i in enumerate(c.members)
        ]
        context["your_label"] = label(a.id)
        if kind == "work" and not a.role:
            context["role"] = DUTIES[c.members.index(a.id)]
    if mode == "brainstorm":
        context["weights"] = c.criteria
    if mode == "coding":
        context["selected_project_files"] = run.get("snapshot", {})
        if kind in ("implement", "debug") and c.writes and a.implement:
            additional += ' Output ONLY JSON {"files":{"relative/path.ext":"full UTF-8 contents of each new or changed file"},"summary":"short note"}. Use simple paths and no hidden files. Each version must include all changes relative to the original snapshot.'
    if mode == "theory" and kind == "rebuttal":
        additional += " Include alternative formulations and refined predictions."
    return additional
