# Part 2 verification guide

Source references apply to this checkout. Formal acceptance, live performance, uptime and accessibility need separate evidence.

## Functional requirements

| Requirement | Check or limitation | Source |
|---|---|---|
| FR-01 · M · Accounts | Verify resident email and simulate staff sign-in. Try a protected action with the wrong role. | [app.py:191](app.py#L191) [server.py:38](server.py#L38) [test_civic.py:820](test_civic.py#L820) [test_civic.py:295](test_civic.py#L295) |
| FR-02 · M · Submission | Create five reports and check the sixth against the rolling limit. | [app.py:392](app.py#L392) [test_civic.py:121](test_civic.py#L121) |
| FR-03 · M · Duplicate handling | Suggest nearby open matches, merge into a valid master and check subscriptions. | [app.py:311](app.py#L311) [app.py:500](app.py#L500) [test_civic.py:130](test_civic.py#L130) |
| FR-04 · M · Priority | The three deadlines are 24, 72 and 168 hours after triage. | [config.py:12](config.py#L12) [test_civic.py:178](test_civic.py#L178) |
| FR-05 · M · Capacity | Only a matching department with capacity may receive the job. | [app.py:523](app.py#L523) [app.py:620](app.py#L620) [test_civic.py:200](test_civic.py#L200) |
| FR-06 · M · Work and proof | Check ownership, transition, repair evidence and notification recipients. | [app.py:547](app.py#L547) [app.py:333](app.py#L333) [test_civic.py:209](test_civic.py#L209) |
| FR-07 · M · Confirmation | Check the exact seven-day boundary and automatic closure. | [app.py:575](app.py#L575) [app.py:668](app.py#L668) [test_civic.py:239](test_civic.py#L239) |
| FR-08 · M · Crew SLA | Check warning and breach once for the assigned crew. Dispatch uses a separate clock. | [app.py:690](app.py#L690) [test_civic.py:178](test_civic.py#L178) [test_civic.py:391](test_civic.py#L391) |
| FR-09 · M · Notifications | Trace the owner and followers through event and the latest notices returned by me. | [app.py:333](app.py#L333) [app.py:721](app.py#L721) |
| FR-10 · M · Public map | Check the JSON fields. Three decimal places give approximate positions and do not guarantee anonymity. | [app.py:711](app.py#L711) [test_civic.py:568](test_civic.py#L568) |
| FR-11 · M · Department metrics | Use assignment dates and compare resolved, on-time share and overdue open work. | [app.py:809](app.py#L809) [test_civic.py:253](test_civic.py#L253) [test_civic.py:556](test_civic.py#L556) |
| FR-12 · S · Rejection | Require a reason and check that the reporter receives it. | [app.py:500](app.py#L500) [test_civic.py:285](test_civic.py#L285) |
| FR-13 · S · Follow | Check the unique resident-report pair and the open-state restriction. | [schema.sql:14](schema.sql#L14) [app.py:468](app.py#L468) [test_civic.py:130](test_civic.py#L130) |
| FR-14 · S · Dispute | The third request raises a dispute while the report remains resolved. | [app.py:575](app.py#L575) [test_civic.py:209](test_civic.py#L209) |
| FR-15 · C · Monthly CSV | Export only records closed during the selected UTC month. | [app.py:844](app.py#L844) [test_civic.py:423](test_civic.py#L423) |
| FR-16 · S · Audit | An admin can reconstruct decisions from audit entries. Automatic events have a null actor. | [app.py:333](app.py#L333) [app.py:721](app.py#L721) [static/ui.js:264](static/ui.js#L264) |

## Quality requirements

| Requirement | Check or limitation | Source |
|---|---|---|
| NFR-01 · Performance | The saved local workload meets the sampled target. Repeat on deployment before making a live performance claim. | [load_test.py:12](load_test.py#L12) [performance.txt:1](performance.txt#L1) |
| NFR-02 · Availability | Availability requires observed uptime over a defined window. A working link alone cannot establish this target. | [server.py:211](server.py#L211) |
| NFR-03 · Security controls | Trace identity, password verification, transport and role checks. The demo provider is simulated. | [server.py:186](server.py#L186) [app.py:191](app.py#L191) [app.py:120](app.py#L120) |
| NFR-04 · OWASP | Controls and negative tests provide evidence. A release-level security assessment is a separate requirement. | [app.py:132](app.py#L132) [app.py:93](app.py#L93) [test_civic.py:348](test_civic.py#L348) |
| NFR-05 · Privacy | Review public fields and retention separately. The routine anonymizes portions of old records and removes inactive resident accounts. Legal compliance requires independent review. | [maintenance.py:7](maintenance.py#L7) [app.py:711](app.py#L711) [test_civic.py:446](test_civic.py#L446) |
| NFR-06 · Accessibility | Bilingual UI and direction handling are implemented. Full accessibility needs a separate assessment. | [static/ui.js:1](static/ui.js#L1) [templates/sla_demo.html:1](templates/sla_demo.html#L1) |
| NFR-07 · Portability | Responsive CSS alone does not prove compatibility across Chrome, Firefox, Safari and Edge. | [static/style.css:1](static/style.css#L1) |
| NFR-08 · Coverage | The aggregate measured statement coverage exceeds the threshold. The suite is not exclusively unit tests. | [.coveragerc:1](.coveragerc#L1) [test_civic.py:10](test_civic.py#L10) |
| NFR-09 · Recovery | Recovery checks integrity and the presence of all referenced images. Local testing does not guarantee each scheduled backup succeeds. | [maintenance.py:7](maintenance.py#L7) [maintenance.py:54](maintenance.py#L54) [test_civic.py:253](test_civic.py#L253) |
| NFR-10 · Deployment | One-command local startup is available. The repository workflow tests the project and does not provision the hosted environment. | [Start.cmd:1](Start.cmd#L1) [.github/workflows/tests.yml:1](.github/workflows/tests.yml#L1) |
