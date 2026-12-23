# Verification and limitations

## Tested

- The automated suite passed 24 cases covering process arguments, account checks, discovery, permissions, timeouts, concurrent execution, cancellation, errors, pause and recovery, role and sharing rules, all workflow plans, exports, search, deletion and local request protection.
- A temporary Chrome test with simulated providers exercised both themes, a narrow viewport, role and model selection, project creation, PDF and Markdown import, pasted text, recipient selection, presets, Council, rendered equations, code highlighting, unsafe HTML removal, graph nodes, a changed chair, follow-up and JSON download.
- A macOS sandbox fixture executed two synthetic tests. The sample could perform a calculation while external file reads, writes and socket connections were denied.
- A short live test used five official CLI invocations. Three independent answers fed one peer critique and a final synthesis. A restart and browser reopen recovered all five results. No live transcripts, user account details or response fixtures from that test are distributed.
- The setup script, launcher build, desktop startup, duplicate server prevention, stop script and server-triggered launcher exit were exercised on Apple Silicon.

## Remaining limits

- Only the five-call path used real providers. Specialist workflows, provider-specific edge cases and generated implementations were tested with fixtures. The native Quit menu shortcut, every model and effort combination, large research collections and browser print fidelity were not independently verified.
- CLI versions and account access can change. Google authentication is inferred from catalog access. Claude Code has no enumeration command in the tested version. Some clients report only completed messages. Requested IDs, configured defaults and observed model IDs are distinct fields.
- Conversation continuation uses explicit recorded public context. Native provider session resumption is intentionally disabled to keep sharing and exclusions inspectable. Official providers may keep separate logs, settings and history. Existing account billing and managed policies are outside Agora's control.
- Anonymization hides identity labels from reviewers. Wording and self-identification can reveal an author. Model claims, citations, scores and tests require independent verification. There is no automatic literature lookup or guarantee against hallucination.
- Source text and run snapshots are unencrypted on local disk. No OCR, hard process memory ceiling or general-purpose isolation for hostile code is provided. Only selected text copies are writable. Tests use Python unittest on supported Macs. Integration into the original project requires human review.
- This is a single-user localhost application. It has no remote authentication service, multi-user isolation, signed distribution installer or cloud synchronization.
