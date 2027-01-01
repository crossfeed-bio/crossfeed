# Agent notes (shared memory)

This is the handoff file between agent sessions. Read it at the start of a session and update it in the
same pull request as your change.

Rules for this file:

- Record what is not obvious from the code, the git history, or the issues: decisions and their reasons,
  dead ends, quirks of external systems, open questions.
- Edit in place. Replace stale entries instead of appending contradictions. This is not a session log;
  the history lives in commits and pull requests.
- Date each entry (YYYY-MM-DD) and link the issue or pull request when there is one.
- Tasks do not go here. They are GitHub Issues.
- The repository is public and the house style gate applies (see [AGENTS.md](../../AGENTS.md)).

## Current state

- 2027-01-01: **one branch holds the whole spent-medium feature, and the merge of `main` into it found
  two things no per-branch check could.** The feature was spread over eleven pull requests, none of which
  contained the other two at the end (#381 and #383 are siblings off #378), and `main` had moved 16
  commits away. Karoline's instruction of 2026-09-27 is one branch for a human to test, so
  `spent-medium-all` is `main` plus #378's stack plus #381 plus #383, merged in that order.
  - **`live_check._needs_partner_abundance` read `e.evidence == "biculture"`**, which is false for every
    arc once /v7 makes `evidence` a list. Both sides of the merge wrote that condition, main as this
    helper and the stack inline as `in`, and the conflict offered them as a choice: taking main's line
    alone would have switched the partner-abundance check off in silence and left `make check` green. It
    now tests `in`.
  - **#353's own test asserted the published arc's `evidence` is the string `"biculture"`.** It is the one
    test that failed on the merged tree and on neither parent. Asserted on the file rather than on the
    model's reading, since `as_evidence` accepts both forms and would hide it.
  Measured on the merged branch: the corpus derives 356 arcs above the threshold and 104 below, identical
  in every field to what the stack tip alone derives, and the daily live check reports 0 problems where
  #383's own base reported 40, because `main` carries #353's sparse-curve allowance and that base does
  not. The external network check (the three studies of Craig's example, three metrics each, arcs below
  the threshold included) compares 412 arcs against `main`: none gone, none new, no strength changed, and
  the only differences are 322 p-values at the 1e-16 level and #377's deliberate rewording of the
  start-density note to "without the source".

- 2027-01-01: **the live check has rules of its own about a spent-medium arc** (#361). Checked first, one
  line per acceptance criterion, which is why this took rules and not only a test.
  - "A spent-medium arc with no partner abundance is not a violation": it HELD, by the wording of an
    unrelated rule, which keys on `biculture`. Nothing stated it, and no test in `tests/test_live_check.py`
    mentioned a spent-medium arc at all. A test states it now.
  - "An arc that carries a coefficient, or names a donor the network does not hold, is a violation": NOT
    implemented. The words "spent" and "donor" did not occur in `packaging/live_check.py`. A spent arc with
    a coefficient passed, because the coefficient arm runs only where the derivation is `integrated` AND a
    partner abundance is present, so such an arc skipped it.
  - "Runs clean against the live published All network": met, in the weak sense that the check said nothing
    about these arcs.
  **Now three rules**, each pinned by a mutation that fails one test: no coefficient on a spent arc, the
  donor not in its own community (the design's defining property), and every arc leading to a node. The
  last is general rather than spent-only, since all 460 arcs of the live network already satisfy it.
  **Measured, not argued:** with these rules in, the 2026-12-31 live network gives 40 problems, every one
  the sparse-curve partner-abundance case, and NONE from the new rules. `main`'s own live check gives 0 on
  the same network, because it carries #353's allowance for curves too sparse for a rate window and this
  branch's base does not yet. With both in, the check is clean.
  **Left out on purpose:** a rule that the medium string names the supernatant. It holds on all 146 live
  arcs, and it would fail the daily run, which opens an issue, on a cosmetic rewording of a human-facing
  string. **Not expressible from the published file:** "its control is a monoculture of the same carbon
  source", which #361 asks for under What. The file carries the two experiment ids and no descriptions, so
  the check cannot tell what the control was. That wants its own task under #354.

- 2027-01-01: **the integrated form refuses a run in another organism's spent medium** (#365, Karoline:
  "Build it"). It collected every single-strain run as a monoculture, so a recipient in a donor's
  cell-free supernatant was one, and stage 1 would have taken the spent medium's rate and plateau as the
  organism's own r_i and A_ii. `derive.monoculture_rates` has refused such a run since #358; this form has
  its own reading and did not.
  **What it cost was silence, not a number.** On a study holding only such a run that form returned no
  record AND no skipped entry, where the replicate comparison names the run and says why. Measured live
  on 2027-01-01, across the three studies this reader now understands (SMGDB00000022, SMGDB00000023 and
  SMGDB00000024): 83, 4 and 180 single-strain spent-medium runs, 267 in all, every one batch, and not one
  with a usable per-strain series (729 skips of "no usable per-strain series", 267 of "average of the
  replicates"). That form reads per-strain series alone, so nothing reached the branch and nothing
  published moves.
  **The reason and the label are now one definition**, `derive.SPENT_NOT_MONOCULTURE` and
  `derive.spent_run_label`, read by both readings, as the medium rule's name abbreviations are. The test
  drives the same experiment through both and fails if either writes its own wording; removing the guard
  fails it too, and so does changing the wording on one side.
  **Not confirmed, and the guard does not rest on it:** #365 also argues that the medium key stops a spent
  run pooling with a real monoculture of the same organism. It reads that way (a spent medium is its own
  condition key), but the probe that would have measured it produced no fitted rate either way.

- 2026-12-31: **the About page's "Next release" list is written, and LIMITATIONS has entries 9 and 10**
  (#377). `help.NEXT` was `()` at the stack tip, so nothing said what this release brings; it now holds
  eight lines, each with the pull request it describes in the comment above it, so the release pull request
  can drop the line of anything that did not merge (RELEASING.md step 1). The release check refuses a tag
  while NEXT is not empty, which is the mechanism that moves those lines under the version.
  **The two limitations, both measured live on 2026-12-31 and worth knowing when reading an arc.** Entry 9:
  a spent-medium arc is about the supernatant, not the donor, and the one ordered pair the corpus measures
  both ways disagrees across designs AND across carbon sources (no interaction from the drop-out community
  at strength 0.1364 and q 0.272; from the five supernatants -6.64, -6.59, -4.23, -0.94 and +1.04, the
  facilitation carrying the lowest q of the five). None of the 146 spent-medium arcs carries a
  `partner_abundance` against 33 of 124 biculture arcs, so the design yields no gLV coefficient, and all
  146 come from SMGDB00000024 alone. Entry 10: `--derivation steady` returns 0 nodes and 0 arcs over all
  34 studies; one community is at an unperturbed steady state (SMGDB00000005, D 0.04 per h,
  Wilkins-Chalgren, 3 organisms) and determines no row alone, and of the runs set aside 8 record no
  dilution rate, 8 do not record whether their end was perturbed, 7 hold no usable per-strain series and 5
  name no organism their study's records match.
  **Found while measuring, and fixed in the same pull request:** of the 23 amount notes
  `media.unread_amount` put in the report, four named a stated zero, all of SMGDB00000014's "0% linoleic
  acid" and "0% oleic acid" control arms. #155 item 3 had already settled that an addition needs an amount
  above zero, in `alterations` and in `key_from_label`; the note was the one place in the module that did
  not follow it, and it asked a reader to check a grouping that rule had already made correct. The note
  now names 19 experiments in 4 studies, SMGDB00000014 dropping out of the list entirely.

- 2026-12-22: **an eighth round: the arithmetic was right and the accounting of it was not.** All 146
  spent-medium arcs of the one spent-media study were rebuilt from the raw curves with numpy (strength,
  sd, se, outcome, both metrics, the bound, the window) and matched to the last digit, as did every
  matrix cell, both corrections and both merges. Lessons:
  - **A negative the tool itself disproves is the cheapest bug to find and the easiest to ship.** The page
    said "mGrowthDB holds these strains, but no study grows them" for a species whose arcs the same tool
    publishes 120 of every day. Nothing was inconsistent *within* one surface; the contradiction only
    appears when you ask one surface about what another already answered. Worth doing deliberately: take
    each claim a surface makes and look for the surface that contradicts it.
  - **Do not take an external index as the whole truth about data you have read yourself.** The crawl had
    already seen where every taxon is; the query asked the search instead. Where a service answers a
    question you can also answer from what you hold, hold both and union them, and say in the code why.
  - **A fake whose two answers disagree tests nothing about either.** Two clients answered every study id
    with the same payload while their own `search` named one or two. No test caught it; a fix that made
    the product consistent made the suite take twenty minutes, which is how it surfaced. A fake's answers
    must be consistent with each other, or it is not a model of anything.
  - **`1 - cdf` is not a tail.** It is exactly 0 below about 1e-16 in double precision, so the most
    significant results were reported as p = 0.0. Compute the tail you need directly and check it against
    a reference over the range it will actually see.
  - **Counts that describe one set must partition it.** Three counts described the arcs of a matrix and
    one arc was in two of them. Write the identity down (`arcs + left_out + self == edges`) and assert it,
    rather than checking each count alone.
  - **A number measured once needs measuring again when the thing it measures moves.** Five figures in
    comments written one round earlier were wrong, and the test pinning one of them swept the wrong half
    of the range: it would have passed with the glyph unreadable on every cell it is drawn on. A sweep
    must cover the range the claim is about, and a figure in a comment should say when it was measured.
  - **An empty output is an output.** A matrix with no organisms got six paragraphs about its rows, its
    columns, its 0 cells and its NA cells, and an R recipe for a file R refuses to read. Ask what each
    surface says when the thing it describes is empty.

- 2026-12-22: **a seventh round, which found where a sentence and the code it describes drifted apart.**
  Ten of the twelve surface findings were wrong against today's corpus, not merely fragile. Lessons:
  - **A predicate that is true of the arc is not the predicate the sentence needs.** `merged_arcs` says an
    arc IS a merge; the hover said the merge reached into the vessel. Both are about merging, so the wrong
    one reads as right in review, and it fired on all ten live merged arcs. The file beside the grid asked
    the right question (`len(evidence) > 1`) in the same release, and the two disagreed on ten of twelve
    pairs. When two surfaces describe one fact, derive both from one helper or expect them to diverge.
  - **A censored arc has a direction even though it has no number.** The picture's sign test read the
    strengths and so saw 13 contradictory pairs where `matrix.cells` counts 16, and the three it missed
    include the one holding a single +1.98 against two abolished arcs. Any count written beside a matrix
    must apply the matrix's own rule, by calling it where possible.
  - **Explaining a gap by the wrong mechanism is worse than not explaining it.** The page attributed a
    17-arc gap to arcs merging by their median when 14 of it is the grid REFUSING to merge a pair whose
    arcs disagree. A reader checking the sidecar finds those pairs listed under a heading that says the
    opposite of the page.
  - **A contrast threshold is a measurement, not a taste.** White ink was switched on at 30 per cent of
    the scale, which is where white is at its worst against this palette: 2.77:1 on four live cells, under
    a paragraph of ours claiming WCAG 1.4.11's 3:1. Ink beats white up to about 87 per cent. The rule is
    now `readable_ink`, which computes the ratio for both and takes the better; the worst case anywhere on
    the scale is 4.09:1. Where a threshold decides whether something can be read, compute it.
  - **Fixing a layout bug can move it.** Round 6 gave the supernatant-pairs list the trailing blank line
    every other section has, which took the two READING IT paragraphs out from under its heading and left
    them under no heading at all, between two lists. The fix was the order, not the blank line: the
    paragraphs belong before the first list.
  - **"The strongest" and "the sharpest" are different arcs.** METHOD_NOTES named 1.87 against an sd of
    0.09 as the strongest two-replicate arc; it is the sharpest. The strongest is +2.33 against 0.28. Where
    a note quotes one extreme of a set, say which extreme and re-derive it.
  - **One sentence should carry one count.** Help's "the measured area, which is 0 on 10 arcs" rolled up
    three different facts: 11 arcs carry the bound rule, the metric WITHOUT the source is a measured 0 on
    2 of them, and the metric WITH it is 0 on the 8 abolished ones. A reader could not have got any of the
    three right from the sentence.
  - **A measurement of an empty set proves nothing.** A test docstring reported that two runs of the steady
    derivation differing only in `--correction` give byte-identical arcs. They do: that derivation produces
    no arc anywhere in mGrowthDB today. The assertion is sound and the measurement was theatre. Say
    "asserted" where it is asserted.
  - A round can find no behavioural defect and still be worth running: the reader's eight new rules changed
    no live answer, all 267 donor phrases having already been read correctly, and every one of them closes
    a case the corpus is one study away from.

- 2026-12-22: **a sixth round, on the fifth round's own fixes**, which is where two of them turned out to
  be wrong rather than incomplete. Lessons, each paid for:
  - **A sentence can become more precise and more false in one edit.** Open question 2 of METHOD_NOTES was
    rewritten to say the alternative control rule adds 48 comparisons "that the tool records as absent".
    Re-derived live: 41 of the 48 are present arcs, the strongest |log2| 1.87 against sd 0.09. The earlier
    vaguer wording was wrong too, but the rewrite put a number on it and so made it quotable. Re-derive
    before rewording a measurement, even when only the wording changes.
  - **A caution is emitted by a rule, not by a reason.** A new README sentence promised the
    `zero_at_start` caution on every arc resting on a zero-start set; `zero_start_cautions` emits it only
    for an obligate or abolished comparison, so 136 of 146 arcs in the one spent-media study carry none.
    Check what a field is written by, not what it is for.
  - **"The cell is NA" is a claim about a file.** An arc resting on a supernatant has no cell in the
    adjacency matrix at all, so the report telling its reader to look for NA sent them to a 0 that the
    sidecar reads as "no arc". Any sentence about another artifact has to be checked against that
    artifact, not against the code that writes this one.
  - **An argparse default makes a choice indistinguishable from a default.** gLV mode announced
    overriding `--metric growth_rate` (nothing was overridden) and overrode `--metric auc` in silence.
    A flag whose value may be overridden later carries no default of its own: resolve it where the run
    resolves everything else, as `--derivation` already did.
  - **A guard that widens to catch a miss can drop a hit.** Widening the donor-as-subject check from "the
    subject resolves to the donor alone" to "the donor is among the matches" cleared a real disagreement
    between a description and mGrowthDB's own record. What distinguished the two cases was not what the
    subject resolves to but where it stood in the sentence.

- 2026-12-22: **a fifth round, and what a picture can say that words cannot**. The adjacency image drew
  every pair whose arcs all rest on a cell-free supernatant as "No arc in this search" or as judged no
  interaction: 26 pairs of the live corpus, 120 arcs, 10 of them obligate or abolished, which is the
  recipient not growing in the supernatant at all. The CSV's sidecar said it in words one file away and
  the picture said the opposite. Four lessons. (1) **A surface that leaves something out must say so on
  the surface**: `matrix.cells` had always left these arcs out for a good reason, and every other reader
  of that function (the run line, the sidecar, the page) had been taught to say it, while the drawing
  inherited "empty" as its default and said nothing. Ask of each surface what its DEFAULT states, not
  only what its branches state. (2) **A sentence corrected for a merged arc has neighbours in the same
  paragraph**: the fourth round fixed the run-and-control sentence and the collection sentence of the
  spent-medium block for merges and left the clause asserting one carbon source, which is false of all 10
  live merges (they span five sugars). The lesson of round four was the same one, one paragraph over.
  (3) **Two copies of one list is a defect even while they agree**: `_ABBREV` and the lookbehinds of
  `_NOT_A_NAME_DOT` were two hand-written copies, and where they disagree the terminator is blocked while
  the body refuses the character, so the donor reader matches nothing: deleting `subsp`, the one
  abbreviation the live study writes, left the whole suite green. One constant, and a test that names the
  entries instead of looping over the module's own list (a loop passed by not testing what was deleted).
  (4) **A guard written as equality is a guard for one shape**: the donor-as-subject guard compared the
  matched names to the donor's by set equality, so a preculture clause naming the donor by SPECIES gave a
  superset and the run was refused with the very sentence the guard exists to remove. Membership, not
  equality, wherever a resolver may return more than it was asked about.

- 2026-12-22: **a fourth round, and the first behavioural defect since the first one**. `derive <STUDY>
  --no-spent-medium` recorded the flag in the report's settings block and never passed it to the
  derivation, so a run made with it printed "off" above 120 arcs that each rest on a supernatant, and gLV
  mode, which unticks that setting because such an arc is no coefficient, derived them too. The `--all`
  path and the page both honored it. Three lessons. (1) **A flag is not wired until a test derives with it
  and without it**: the settings test drove the parser, asserted the settings dict, and stopped, and it
  covered this flag by name. Assert the call, or better the output. (2) **A fix answers the question it
  was given, so check its neighbours**: the 2026-12-21 fix for a merged arc's experiments asked whether
  the arc holds several evidence KINDS, which is true of the case that was reported and false of a merge
  of one kind, so a merge of five spent-medium arcs still named four other spent runs as controls of
  itself. The condition was always "was this merged". (3) **A rule about text is worth writing as what the
  text IS, not as what may follow it**: the name-period rule was rewritten three times, each spelling
  letting a clause run into the next sentence (the capital after `(?i)`, then the digit of "16S rRNA", then
  the "var" inside "cultivar"), and only the version that names what a name writes (a genus initial, an
  epithet, an abbreviation plus a designation, a period between digits) stopped. mGrowthDB already writes
  the shape that broke it: SMGDB00000016 breaks a sentence before a digit.

- 2026-12-22: **a third round against the same work**, after the second round's fixes were in. Twenty-two
  more defects, nearly all of them in what the tool SAYS rather than in what it computes, and the pattern
  is worth keeping. Three lessons. (1) **A patch that changes words needs a test of the words**: five
  surfaces reworded on 2026-12-21 for the spent-medium design could each be reverted with the whole suite
  green (the help page's arc-attribute table, the legend's censored rows, the page's replicate header, the
  merged arc's method sentence and the no-control reason), and one of them, the help table, had not been
  reworded at all. Where a sentence is the fix, assert the sentence. (2) **Re-derive every number in the
  record before a release, not once when it is written**: "314 to 462 arcs", "148 arcs from study 24" and
  five figures beside them were all two arcs stale within a day, because a later fix refused two runs; the
  arithmetic stayed consistent and only the record was wrong. (3) **A rule stated in a comment is not a
  rule**: "a period belongs to the name when a lowercase letter or a digit follows it" was written under a
  case-insensitive pattern, so it matched the capital that starts the NEXT sentence, and the donor of
  "... ATCC 15697. The cells were harvested after 72 h." was the whole of that sentence too. The fix names
  the abbreviations a name actually writes.

- 2026-12-22: **the same review, attacked again**, which is the only way the first round's own fixes get
  read: fourteen more defects, six of them in yesterday's patch. Three lessons. (1) **A fallback that
  guesses is worse than a field that says nothing**: the collection clause kept "the study's own words"
  when it could not parse a time, and those words were usually the donor phrase, so the report printed
  "supernatant collected of Bifidobacterium bifidum JCM 1254 grown on lactose, filtered through a 0". It
  is gone; `unrecorded` is the honest answer. (2) **When two records of one run disagree, refuse the run**:
  mGrowthDB names the organism in the description and again in `communityStrains`, and two runs of
  SMGDB00000024 disagree; the derivation believed the structured field and published an arc about the
  wrong organism. (3) **A rule that lives in two files drifts in one of them**: "which ids hold one
  evidence value" was fixed in `schema.py` and left as "every id before the current one" in
  `publish_all.py`, where the next move of the format would have published a /v7 file every /v7 copy
  refuses. It is one function in `model.py` now, and both call it.

- 2026-12-21: **a review of the whole spent-media stack, against the merge of every open pull request**,
  found fourteen defects worth fixing and three questions for the humans (#377). Three lessons for the
  next agent. (1) **A published schema is not checked by `grownet validate`**: `validate_document` got a
  per-id branch for the evidence list and `SCHEMA_DOC` did not, so the file the project tells downstream
  tools to use refused every older file the project itself writes, and nothing noticed, since there is no
  JSON Schema library among the dependencies. (2) **A parser anchored on one study's words finds one
  study**: "supernatant of" read SMGDB00000024 and missed the 83 runs of SMGDB00000022, whose title says
  "spent media". Check a new parser against every study in the corpus, not against the study that
  prompted it. (3) **Equality against a tuple is a membership test waiting to go wrong**: `evidence ==
  (SPENT_MEDIUM,)` in three sentences of the report described a merged arc as a partner comparison and
  dropped every word about the supernatant, while the matrix tested membership two files away.

- 2026-12-21: **the written surfaces had fallen behind the code** (#375), found because Karoline asked
  whether the help and the command line were up to date. Two kinds of drift, both invisible to the gate:
  a COUNT in prose ("the four settings gLV mode sets", in five places, while the mode had set five since
  #360) and a FORMAT ID written out by hand (the help page's attributes section said `/v5` while the tool
  wrote `/v7`; the viewer's example said `/v6`). The ids are now read back against `model.SCHEMA` by
  `test_help.py`, and the gLV list is pinned by name rather than by count in `test_interface.py`.
  **When you add a setting to gLV mode or move the format id, grep the prose**: `--glv-mode`'s own help in
  `__main__.py` is a separate string from `help.SETTINGS["--glv-mode"]`, and #360 updated only the latter.

- 2026-12-21: **`evidence` is a list and the format is `/v7`** (#367, Karoline's decision of that day).
  `model.as_evidence` normalizes anything into the tuple the field holds, in `EVIDENCE` order, and is the
  one place that reads an older file's single value; `derive._record` wraps a caller's one value, so the
  record builders in `interaction`, `integrated` and `subcommunity` did not all have to change (two did,
  because they build their records by hand). The merge is now a union.
  **Where a port like this bites**: `e.evidence == "dropout"` ports to membership in most places and to
  `== ("dropout",)` in a few, and the difference matters. `report.opposed_designs` sets a pure co-culture
  arc against a pure drop-out arc, so a merged arc holding both belongs to NEITHER side (it is one
  measurement over both); the report's spent-medium design sentence and its "in the spent medium / in the
  plain medium" wording are for an arc resting on a supernatant ALONE; the matrix and the drop-out pill
  are membership, since what matters there is whether a supernatant or a community is in it at all.
  The viewer reads a list or an older file's bare string (`evidenceOf`), and `test_legend`'s parity test
  now extracts those helpers and carries a TWO-kind arc: with one kind the two writers' joins ("; "
  against " ") are the same string and the test could not see them disagree.
  **Merging across evidence stays** (her word the same day, asked whether such pairs should merge at all:
  "Keep merging"), so #367 is settled in both halves and closed. A pair measured both ways is one arc
  whose strength is the median over measurements with different controls, and its list says so.
  **Live, 2026-12-21, the whole of mGrowthDB merged**: 323 arcs, 2 of them `["biculture", "dropout"]`,
  which before this said `dropout` alone. The `/v3`, `/v4` and `/v5` files hold 233 arcs each (90
  spent-medium arcs left out) with those 2 written as `dropout`; `/v6` holds all 323. Every older file
  validates and holds a string.

- 2026-12-21: **`culture_level_proxy` is gone** (#371), on Karoline's word, three days after she asked for
  the flag that became it. Worth keeping in mind for the next flag: she asked for a reader to see the
  proxy, and the first answer was a new value in an enum; the field that already carried the fact,
  `technique` (her own request on #305), was the better answer. Check what an arc already says before
  adding a value a reader has to learn.

- 2026-12-20: **the spent-media setting is in** (#360, the last build task of #354). `include_spent_medium`
  on the page and `--no-spent-medium` on the command line, on by default, passed through
  `ReplicateDeriver(spent_medium=...)` and `derive_interactions`. gLV mode unticks it beside the drop-out
  one. Advanced settings has its FIRST heading, `<div class="group">` with the new `.group` style in
  `brand.py`: "Which comparisons the replicate derivation includes", over the two comparison settings, as
  Karoline asked on 2026-12-20. A later task may group the rest of that list the same way.
  Live: the All network goes 460 to 314 arcs with the setting off, the 146 removed are all spent-medium,
  none is added, and **no field changes on any remaining arc** except the corrected p-value, on 206 of
  them, because the correction spans 146 fewer tests. The same is true of `--no-dropout` and always was.
  The report's generic "with / without" wording is wrong for this design (both sides hold the same one
  organism and the medium differs), so an arc of it reads "in the spent medium / in the plain medium" and
  carries a line naming the donor, the recipient, the run and its control.
  **To see the page from a worktree**, add a config to `.claude/launch.json` in the workspace folder with
  `PYTHONPATH=<worktree>/src` on its own port: the plain "grownet" config runs the main checkout's
  installed copy, so a worktree's page edits do not show in it.

- 2026-12-20: **the format is `grownet.interaction_network/v6`** (#359, after #358). One new arc field,
  `collection_time`, the spent-medium supernatant's collection time or `unrecorded`; null elsewhere, and
  invalid on an arc without spent-medium evidence (`model.Edge.validate`; `schema.validate_document` routes
  through it, so one check covers the document and the object, and a second copy there had no teeth).
  Manifest, schema, help, Cytoscape column, GraphML key, the viewer's key list and its arc panel all
  carry it, each enforced by a test or the gate.
  **The older files now leave arcs out.** A reader validates `evidence` against its own list and reports a
  value outside it as a PROBLEM, so one spent-medium arc would make the whole file invalid to an installed
  copy and send it to derive All live. The value is in a field every published format declares, so the arc
  itself goes: `publish_all.LEGACY_EVIDENCE` says what each format's readers know, `legacy_payload` filters,
  the run log says how many per file, and `live_check` subtracts `left_out_for` before comparing the arc
  counts (both read that one function, so they cannot disagree). Live on 2026-12-22: 356 arcs in the /v6 and /v7
  files, 236 in each of /v3, /v4 and /v5, which is what those copies are served today, so nothing installed
  changes until it upgrades.
  **A merged arc** carries a collection time only where every arc in it rests on a supernatant. What a
  merged arc should say about evidence of several kinds is a question for the humans, now in METHOD_NOTES
  and in #367.
  **Where a format move lands**: `model.SCHEMA` and `PREVIOUS_SCHEMAS`, `schema/format_fields.json`
  (`current` plus a new entry), the regenerated schema, `publish_all.LEGACY_META`, `READERS` and
  `LEGACY_EVIDENCE` (an entry for the new current id, read after the NEXT move), README's format section,
  the viewer's example, and the tests that pin the id by name (test_schema, test_publish_all,
  test_format_v5). The suite names every one of them, so follow the failures.

- 2026-12-20: **spent-medium arcs are derived** (#358, after #355 to #357, for #354). A third design in
  `interactions_from_replicates`: `spent_designs` finds the runs and their controls, `_spent_medium` builds
  one arc each, and `interaction.spent_medium_strength` is the comparison, the same log2 machinery on one
  species in two media. Evidence `spent_medium`, no `partner_abundance` (the donor is not in the vessel),
  out of `matrix.cells` (a cell multiplies the actor's abundance, which here is zero) with the count in the
  file beside the grid, and out of `monoculture_rates` (a run in another organism's leftovers is not a
  monoculture of its own). The setting is `spent_medium=True`; its checkbox is #360.
  **Live over SMGDB00000024, re-derived 2026-12-22**: 146 arcs from the 150 non-self runs (two have no
  control, two name different organisms in their description and in their record). 136 quantified, 8
  abolished, 2 obligate, 17 on a single spent-side replicate (the others had an area of zero). The whole of
  mGrowthDB goes from 314 to 460 arcs and 35 to 42 organisms, or 236 to 356 counted as the published file
  counts them; no existing arc moves except its corrected p-value, which every arc's does because the
  correction spans 146 more comparisons. Re-derive before quoting any of these: they are of a live
  database, and two reviews have already moved them.
  **Read the numbers before quoting them.** 111 of the 136 are negative, median -2.13. With the control
  Karoline chose, the standard medium holds its carbon source while the spent medium is carbon-free base
  plus supernatant, so most of the comparison is the donor having eaten the sugar. By carbon source: none
  of the 28 lactose arcs is positive (median -4.48), against 4 of 27 on 2'FL, 2 of 27 on LNT, 9 of 27 on
  LNnT and 10 of 27 on 3'SL. A no-supernatant carbon-free control would separate depletion from what was
  left behind; this study holds none. Said to Karoline on 2026-12-20, not acted on.
  **Two gotchas for whoever is next.** A new parameter of `interactions_from_replicates` goes LAST: callers
  pass positionally, and inserting one next to `dropout` sent a float into `selection` and failed a CLI
  test. And the integrated form still reads a single-strain spent-medium run as a monoculture of that
  organism; today it gets no curves from this study, since it never reads culture-level traces, so nothing
  moves, and the guard is a sub-issue of #354 rather than a quiet change to a form the collaboration owns.

- 2026-12-20: **culture-level optical density may be compared as a ratio** (#357, after #356, for #354).
  `adapter.RATIO_TECHNIQUES` adds "od" to the culture-level techniques and `ratio_trace_replicates` reads
  it; the rate path still asks for `CULTURE_TECHNIQUES` (counts only) and the capacity path still refuses
  every culture-level curve, both untouched, and the tests that pin Karoline's "Counts only" still pass as
  they stand. An arc on such curves carried the caution `culture_level_proxy` until 2026-12-21, when
  Karoline removed it (#371): only a spent-medium comparison reads such a curve, and the arc's `technique`
  field already names what the curves were, so the caution repeated two other fields. The report names the
  technique on a spent-medium arc instead.
  **Live, over SMGDB00000024**: the rate path reads 0 curves of that study, the ratio path reads 719, all
  optical density. **Lengths differ and #358 must handle it**: 135 monoculture and 395 spent curves run 17
  points over 48 h, 45 monoculture curves have 3 points, and 144 spent curves (48 of the 180 experiments)
  have 2. An area under the curve depends on its window, so the comparison has to run over a shared window
  (`growth.shared_window`) rather than compare a 48 h area with a 24 h one.
  **Nothing derives these yet.** #358 builds the arcs: the control is the recipient's monoculture in the
  plain medium on the same sugar, self runs stay out, and the flag above goes on each arc.

- 2026-12-20: **reading a spent-medium experiment** (#356, after #355, both for #354). `grownet.spent`
  turns one experiment of SMGDB00000024 into the facts an arc needs: the recipient (its single community
  strain), the donor, the carbon source the donor was grown on (from the medium rule), and the collection
  time of the supernatant.
  **The donor needs three routes, and that is the point of the module.** It is named in prose alone, and
  each of this study's three donors disagrees with its own strain record differently: "Bifidobacterium
  bifidum JCM 1254" is the record; "Bacteroides thetaiotaomicron VPI-5482" is recorded as "Cato VIP 5482",
  so only genus and species reach it; "Bifidobacterium infantis ATCC 15697" is recorded as "Bifidobacterium
  longum subsp. infantis ATCC 15697", so only the designation reaches it. Routes are tried most specific
  first and `matched_by` says which carried it. A phrase that reaches two nodes of the study is refused
  rather than guessed, and so is one that reaches none, with the organism named in the reason.
  **Read live over all 240 experiments of the study**: 180 spent runs read, none refused, 60 monocultures
  correctly not read; each donor placed by a different route, 60 runs each; all five carbon sources read;
  every collection time `unrecorded`, which is right, since the study states none.
  **A self run is a comparison of nodes, not of names.** 30 of the 180 are the matrix diagonal: the 15
  where the recipient is the donor strain, and 15 more where a Bifidobacterium longum strain grows in the
  supernatant of Bifidobacterium longum subsp. infantis, which is one node under two taxa (216816 and
  391904). A name comparison would have found only half of them. Karoline put the diagonal out of scope for
  this feature, so #358 keeps these out of the arcs.
  **A data problem in mGrowthDB that #358 has to know about** (reported to Karoline on 2026-12-20, to be
  fixed in the database and not in the tool): three experiments of this study record a community strain
  their own name contradicts, all three recording ATCC 15697. `MonoCulture_VPI5482_LNT` and
  `VPI5482_in_JCM1254_LNnT` should be Bacteroides thetaiotaomicron, `WAL14673_in_VPI5482_LNnT` should be
  Lachnoclostridium symbiosum. The strain counts across the study show the same thing: ATCC 15697 appears
  in 23 experiments where every other strain appears in 20, and the two it displaced appear in 18 and 19.
  The reader does not second-guess the structured record, so until the database is fixed, two spent-medium
  arcs would carry ATCC 15697 as the recipient and one monoculture control would be filed under it. No
  fuzzy name check went in to catch them: "VPI5482" against "Cato VIP 5482" is a transposition, and a rule
  loose enough to match it is a rule that guesses.

- 2026-12-20: **a stated carbon source now tells two media apart** (#355, the first task of the
  spent-medium feature #354). `media.alterations` could not read a concentration written as "2% (w/v)
  lactose", or the same form after a plus sign, because a compound may not begin with a bracket: the five
  carbon sources of SMGDB00000024 keyed as one medium and SMGDB00000023's polymeric and digested alginate
  were not told apart. It also read a trailing "with 4 replicates" as part of the compound, which made one
  medium into two in the same study. A cell-free supernatant is now a medium named by the donor and the
  carbon source it was made on, read from "supernatant of <organism> grown on <sugar>" and never from
  "grown on" alone, which SMGDB00000014 uses of an organism and its own medium.
  **What this moves.** Measured live on 2026-12-20 over all 1332 experiments: 24 media by name, 178 by the
  rule before, 197 after, the difference being SMGDB00000024 going from 2 media to 20. The published All
  network does not change at all: derived live before and after, 35 nodes and 314 arcs both times, no arc
  gained, lost or altered in any field, because the two studies this touches contribute no arcs yet. So the
  medium rule is ready for the spent-medium arcs and nothing else had to be renegotiated.
  **What is next.** #356 reads the design (donor, recipient, sugar, collection time) and resolves the
  donor's name to a taxon; the medium key deliberately keeps the donor's name as the study wrote it. The
  arcs themselves wait on #357 (culture-level OD for a ratio only) and #358.
  **One thing to know when reading keys.** SMGDB00000024 states the amount for its oligosaccharides but
  not for lactose, so one donor's tokens read "grown on 1% lacto-n-tetraose" and "grown on lactose". That
  is the study's own wording; it separates the sugars correctly, and the pairing of a spent medium with its
  control is #358's job, not the key's.

- 2026-12-20: **the live check allows a missing `partner_abundance` on curves too sparse for a rate window,
  and only after reading them back.** SMGDB00000032 (OMM12 pairs, qPCR at 0, 24, 48 and 72 h, one replicate
  each) arrived on 2026-12-17, and from 2026-12-18 the daily live check failed on its 40 quantified arcs.
  The partner abundance is the partner's mean over the target's easylinear window, which needs window + 1
  positive points, so these arcs cannot have one; the derivation says so in its notes, and the published
  file cannot. `live_check.sparse_arcs` therefore reads each such arc's experiments from mGrowthDB and
  allows the gap only when the target has too few positive points in every co-culture replicate; an arc
  whose curves cannot be read stays a violation and says so. Only easylinear is known there, so under
  another rate method nothing is allowed. No method change: Karoline chose this over taking the partner's
  level over the whole course. Still open, hers to decide: whether single-replicate arcs (91 of All's
  236 since that study) belong in the default network, and the inoculum's share of the area under the
  curve (65 of 220 replicated arcs in the 2026-12-18 report started more than 3-fold apart).
- 2026-11-14: **the README's "where it settles" follows `settled`, not the sign of the full solution.**
  It used the full solution whenever no entry was at or below zero, but a positive interior can be
  unstable: three organisms with A / (r / K) = [[-1, -1.68, -0.8], [-0.44, -1, -1.58], [-2.49,
  -1.03, -1]] settle with B alone (miaSim from 1% beside the interior ends at B 1e9), and the check
  said so while the README did not. It now defers to `settled` whenever that state loses anyone, and judges
  the full solution's own stability before calling it stable or not (past the 12-organism limit the search
  says nothing about it). **Stability is now judged from eigenvalues** (`steady._eigenvalues`, EISPACK's
  balanc, elmhes and hqr in plain Python, `_stable`; balancing matters, since diag(x) A is graded and
  without it 20 of 6000 near-edge verdicts differed from R's): the Routh-Hurwitz test on the Faddeev-LeVerrier polynomial
  judged 23 of 3000 random package-scale states wrongly against R's eigen() where abundances spanned many
  orders, with condition numbers in the hundreds, so the conditioning gate never saw them; one of them
  turned a bistable system into a confident single prediction. The routine matches R's eigenvalues to
  6.3e-15 on 2000 random matrices of 1 to 12 rows (balanced). The check refuses an organism with no growth rate, as
  the README does, instead of taking r = 0. Left as they are, and Low: states exactly on the edge between
  S and S plus k, where the two relative tolerances use different scales, can be found twice or not at all.
- 2026-11-14 (#341): **the matrix image is `matrix_image.py`, and its gLV hover reads `block["behind"]`.**
  `adjacency_cells` takes each cell's value from `matrix.cells`, so the image and the CSV cannot
  disagree, and names every arc of the pair. For the gLV image, `_pair_values` now keeps the arcs whose
  numbers entered a cell (`edges`, per unit), and `coefficients` puts them in each block as `behind`,
  so a hover names exactly the arcs of the cell's own abundance unit, not every arc of the pair. The
  payload and the CSV copy named keys, so neither carries `behind`. **The hover is a box inside the
  SVG**, beside its cell: every box is drawn after every cell (so no cell covers it) and hidden until its
  cell is hovered, by one `svg:has(#c:hover) #t` rule per cell inside the SVG, so it needs no script, the
  page stays free of JavaScript, and the downloaded file keeps it. A panel under the legend was tried and
  was off screen for a third of the All network's cells. `brand._LITERAL` holds `svg`, since the prose
  filter put markup inside a `<text>` and closed the image early. The gLV diagonal's hover follows
  `derivation_of`: the integrated form fits the diagonal and implies K, the opposite of -r/K. A `<title>` alone was the first build and failed in use (Karoline: "the hover does not
  work"): the app's browser pane, like some others, never draws the native tooltip. The `<title>` stays
  for screen readers. A PNG was declined for now (Karoline: "SVG only for now"): the standard library cannot
  draw its text.
- 2026-11-14 (#329, and #330's last paragraph): **CI runs once per branch, and the suite leaves the tree
  as it found it on Windows.** In `ci.yml`, a `push` run on a branch other than `main` first asks the API
  whether the branch has an open pull request in this repository that GitHub will test (the `duplicate`
  job): matched on the exact branch with the name passed as a query parameter, since `#`, `&` or `+` in
  a raw URL changed the filter and an empty one matched every pull request, and only when every such
  pull request has `mergeable` true, since GitHub runs no `pull_request` workflow on one with a conflict.
  Only an answer about the pushed commit counts (`head.sha == GITHUB_SHA`, still open). Then every job is
  skipped and the pull request's run tests the commit merged into its base. GitHub reports a skipped job
  as success; a skipped push run cannot satisfy a required check only because the skipped matrix job
  reports as plain `test` while the ruleset requires the expanded names, so **no job without a matrix may
  be made a required check**. Tags never ask. Every doubt runs the jobs: no
  answer, an error (`gh api` writes its error JSON to stdout, so `$(...) || echo 0` never gave 0), or
  `mergeable` still null after five tries. A `concurrency` group that canceled the older copy was tried
  first and dropped: GitHub counts a canceled required check as a failure in the pull request's status.
  Separately, a test that edits a committed file to provoke a check puts it back with
  `read_bytes`/`write_bytes`, never as text: text mode on Windows writes `\r\n`, which is how
  `schema/format_fields.json` came back 419 lines different after every run there. `.gitattributes` checks JSON
  out with LF everywhere, so a Windows checkout matches the committed bytes and the test's byte check can
  fail on the Windows CI leg (with `autocrlf` the file was CRLF there already and the round trip hid it).
- 2026-11-14: **the integrated form cites Kloppers & Greeff 2013 and Dattner & Klaassen 2015**, in the help,
  the README and `integrated.py`'s docstring, because Karoline supplied both PDFs and asked for exactly those
  two. She read their abstracts; her agent read their full text. Do not write that a human read a paper
  because they supplied it: that is how this entry, the docstring, a test and METHOD_NOTES first came to
  say she had read both in full. Do not add Himmelblau, Jones & Bischoff 1967 (the chemical engineering
  origin Dattner and Klaassen cite) unless someone has read it: she could not obtain it. What each supports and where grownet departs
  (cumulative rows against their intervals; raw points and a fixed x(0) against their smoothed states and
  estimated x(0)) is in the docstring and in docs/METHOD_NOTES.md, "What the integrated form cites".
- 2026-11-13: **where a gLV package settles is `steady.settled`, not the solution with everyone present.**
  The check and the README solved `A x = -(r - D)` with all organisms and called every negative entry washed
  out. Study 7's package (BT, BH, RI) at D 0.04 puts BH and RI below zero there, while the system settles,
  stably, at BT 3.75e8 and RI 7.21e8 with only BH lost; a deterministic miaSim run from study 5's A8
  inoculum reaches the same state. `settled` tries every sub-community (2^n, capped at
  `MAX_SETTLED` = 12): positive on its own system, no outsider with a positive rate there, and stable
  (every eigenvalue of `diag(x) A_SS` with a negative real part; see 2026-11-14 for how it is computed). One such state is the
  prediction; two (bistability), none, or a candidate whose `A_SS` is too ill-conditioned to judge are
  said and the chemostat is not scored. Conditioning is checked per candidate, before stability, because
  the eigenvalues of an ill-conditioned `A_SS` carry fewer digits than the verdict needs; and one relative tolerance (`SETTLED_TOLERANCE`) covers both boundaries, so an edge
  state is found once (Craig's agent's review). A "none" says only that no sub-community passed, never
  that the system oscillates or diverges, which the search does not establish. The full solution survives only as supporting text and in the payload's `equilibrium` and
  `not_above_zero`, whose meaning did not change, so the format id did not move. Adding the settled state to
  the payload would be a format change and is not done. A side effect worth knowing: test fixtures with
  mutual facilitation stronger than self-limitation used to be scored (with negative predictions) and now
  are not, because they have no bounded state.
- 2026-11-08 (#275, instance in #333): **a guard that fails closed still needs to know how many times to
  look.** The daily All publish refuses when it cannot read the artifact it would replace, because a read
  that does not succeed means "cannot tell whether this run collapsed" and not "there is nothing to
  compare with". That part is right. What was missing is that the guard read once, so a single HTTP 504
  from the CDN that serves the release asset refused the whole day's publish (run 42471472131), and a
  re-run with nothing changed went green: the answer had cleared by itself.
  **The rule to carry forward:** failing closed sets what a guard decides, and it says nothing about how
  hard the guard tried to find out. For a condition the code's own message calls transient ("run the
  workflow again"), one observation is the defect even when the verdict on that observation is correct.
  Ask of any fail-closed check how many times it looks before it refuses, and whether its cost of a false
  refusal is paid by someone who is not in the room: here it was every installed copy, which derives All
  live from mGrowthDB once the published file ages out, 36 hours on this version and a day on 0.3.x and
  0.4.x.
  **What keeps it narrow**, and what the test arms are: only an answer that waiting fixes is read again.
  A 404 is the first run; a code that waiting does not fix answers on the first read; a body that parses
  and is not a network is a format defect and not a network one. A retry that cannot tell those apart
  would turn a 403 into four 403s and a daily job into a slower daily job, and would hide a format defect
  behind a delay.
  **And naming the exception class is half the work, which the first version of this got wrong**
  (Karoline's agent, reviewing, who reproduced it against a local socket that promised 100 bytes and
  sent 10). It retried `JSONDecodeError` on the reasoning that a body cut short reaches the parser as
  short bytes. That is only the form without a `Content-Length`, chunked or close-delimited. When the
  server sends a length, `read()` notices the shortfall itself and raises `http.client.IncompleteRead`,
  which derives from `HTTPException` and **not** from `OSError`, so it fell through to the blanket
  clause and refused on the first read: the one transient case the retry exists for, and a release asset
  from the CDN normally carries a length. The rule to carry forward is that a retry is only as narrow as
  the class it names, and that the class a failure actually arrives in is worth reproducing rather than
  reasoning about. `HTTPException` itself was offered and declined: it would also retry a malformed
  status line or headers, which is a broken response rather than a short one.
  **And it was the THIRD form, not the second, and the `Content-Length` is what sorts them** (same
  reviewer, after approving, findings 2 and 3; each reproduced here against the shipping code before
  anything changed). `all_network.json` is written with `ensure_ascii=False`, so a body can carry
  multi-byte characters, and one cut INSIDE a character reaches `decode` rather than `json.loads` and
  raises `UnicodeDecodeError`, which derives from `ValueError` and so was not retried either: one read,
  no wait, while this entry and the changelog both said both forms of a short body were read again. The
  other direction is the same question answered the other way: a parse failure is a short read ONLY
  where no length was sent, because where one was sent a short body makes `read()` raise
  `IncompleteRead` instead, so a parse failure WITH a length means the body arrived whole and is not the
  artifact. A complete HTML error page was read four times over fourteen seconds and refused anyway, and
  so was a certificate that will never verify, which arrives as `URLError` and so as `OSError`.
  **The rule to carry forward:** a retry's narrowness is a property of the DISCRIMINATOR it has, not of
  the class list alone. Until there was a length to test, "short body" and "wrong body" were the same
  exception and no list of classes could separate them.
  **And the tests guarded less than their docstrings said**, which is the half worth keeping. Four
  changes left the file at 26 passed: `BACKOFF = 1.0`, `READS = 10`, a linear `sleep(BACKOFF * read)`,
  and `WAITS_OUT` shrunk to two codes. Three things hid them. The oracle was the SUBJECT: the assertion
  read `waited == [publish_all.BACKOFF, publish_all.BACKOFF ** 2]`, so changing the constant changed
  what was expected as well as what happened. The happy paths succeed on the third read and so take only
  two waits, and 2*1 and 2*2 equal 2**1 and 2**2, so linear and exponential are indistinguishable until
  the third wait, which only the all-fail path reaches. And one code of seven was ever driven. All three
  are closed: literals instead of constants, the schedule pinned on the all-fail path, every member of
  `WAITS_OUT` driven, and the set's own membership asserted so it cannot shrink unnoticed. All seven
  mutations, the four above and one per new clause, were run and every one now fails.

- 2026-11-06: **a union merge can put back text a branch had correctly deleted, and the squash hides
  it.** `docs/METHOD_NOTES.md` carried the pre-re-derivation validation section under a second
  `## Open decisions` heading for two merges, with the superseded coverage of 93% standing against the
  live 85% to 94% in the same file. The branch of #321 was clean: one heading, and only the re-derived
  table. `main` still held the original from #320. A merge of `main` into that branch resolved the hunk
  as a union, so the result had both tables and both headings, and the squash's diff against `main`
  could not show the deletion, because `main` still held the copy being deleted. Two paragraphs in this
  file were finished twice by the same mechanism, one of them saying strain ids survive only on arcs six
  lines under the text saying a genus node lists them in `merged_nodes`. **If you re-derive numbers in a
  branch while `main` holds the old ones, read the merge rather than the squash: counting a section's
  headings is the cheapest test, and no check in this repository catches a duplicated heading or a
  stranded block.** One thing went with the stale block and is not replaced: the worked example under
  the coverage bullet, naming which coefficient was worst. Its numbers came from the run the #321
  review repudiated, so they could not be kept, and the surviving sentence stated the generalization
  with no instance behind it. Karoline, 2026-11-14 (#331): "drop the sentence", so it is gone too; a
  claim about which coefficients are worst comes back only with a measurement behind it.
- 2026-10-11 (#255 item 2): **a derived quantity is collected where it is measured, not rebuilt from what
  survived.** `_widen_by_rate_selection` rebuilt its rate table from `pending`, the arcs that became
  records, keyed by `id(got)`. Both are wrong for the quantity: the spread is how much stage 1 moves when
  the matched condition moves, so the unit is the matched monoculture SET, and a fit whose arcs were
  dropped still measured that organism's rate. Two co-cultures matched to one set counted twice, and a
  dropped fit vanished, giving a spread 4.96 times too small and an arc that said "one matched
  monoculture set" for an organism matched to five.
  **The rule to carry forward:** if a number describes what the RUN did, collect it at the point the run
  does it. Rebuilding it later from the output can only see what the output kept, which is a different
  population, and the difference is invisible because both are plausible numbers.
  **How the line was drawn, since the gLV statistics are fenced** (Karoline: "they were vetted a lot and
  we're not going to improve them"): Craig's agent's test, which Karoline accepted on 2026-10-11, is
  whether the DEFINITION of the quantity moves or only which data reaches it. Only the data moved here,
  so it is a defect and not a method change. Arcs do change, so it is not a silent patch on a tagged
  release: 4 of 16 p-values moved, one crossed 0.05, two arcs fell below the absence threshold.

- 2026-10-11 (#215, #194): **a claim about a run belongs to the DERIVATION, not to the settings.**
  `meta.statistics` and `meta.provisional` already came from the deriver, and `meta.no_growth` did not:
  it was built from the settings for every derivation, so a form with no no-growth rule published
  `{"applied": true, "obligate": 0, "abolished": 0}` and a reader of the published All artifact concluded
  the rule had run over every study and found no organism in mGrowthDB that grows only with a partner.
  The comparison finds 15 on the same corpus the same day.
  **The seam is a class attribute on the deriver**, beside `statistics` and `provisional`:
  `no_growth_rule` says whether the rule exists at all, and `ignores` lists the settings that derivation
  does not read. When adding a derivation, set both, or it will claim the previous one's behavior.
  **A derivation that does not apply a rule carries no count for it**, because a 0 reads as a
  measurement. The reason says where a censored arc under that form DOES come from, since #201 means one
  can exist from the fit.
  **`meta.settings_not_used` is why the list travels in the file** rather than only in the report: a
  reader who did not run the tool is the one most likely to read a recorded setting as one that was used.

- 2026-10-11 (#195, #197, #198): **three things about the plumbing that are worth knowing before changing
  it again.**
  **What stops a symlink at a cache entry is the rename, not a flag.** `os.rename` acts on the link
  itself, so writing to a temporary name beside the target and replacing the target is the whole defense;
  `O_NOFOLLOW` on the final name was the obvious reach and is not what does the work. The temporary is
  opened with mode `"x"`, which refuses an existing name, a planted link included. A planted link is
  replaced rather than refused, so a cache someone has interfered with still works instead of silently
  never caching that key again.
  **A non-finite setting is not caught by a range check unless the range check is there.** `float()`
  accepts `nan`, `inf` and `1e999`, and `json.dumps` writes `NaN` and `Infinity`, which RFC 8259 section 6
  forbids, so R refuses the file while grownet's own `validate` accepts it: Python's json module reads the
  specials by default, and that is why nothing between the two caught it. `max_adjusted_p` was already
  safe, by accident of keeping its value only when `0 < value <= 1`, which is False for both. Any new
  float setting needs the check, and `tests/test_gui.py` fails with a named key if one is added without it.
  **The remembered address family is a timeout decision, so forgetting it matters as much as setting it.**
  A remembered family gets the caller's whole timeout and an unproven one gets `FIRST_TRY`, so an entry
  that outlives the network it describes is worse than no entry: it costs the full timeout on every
  connection, repeatedly, which is the case the fallback was built for.

- 2026-10-09 (#182, Karoline's decision): **what a study holds is kept between runs and reused while its
  `uploadedAt` is unchanged.** The premise is hers, confirming for the mGrowthDB team, that "uploadedAt is
  kept fresh", and that "it's coupled to study submission".
  **Where the design went, and why the first version was wrong.** The first attempt kept a central index
  (`studies.json`) mapping each URL to its study and stamp. It failed its own test: the index is written
  when a study record is read, and the measurements are cached afterwards, so a second run found the
  responses on disk and no ownership for them and read everything again. Writing the index after every
  response is O(n^2) on a 3738-request corpus, and leaning on `atexit` loses a killed run. So **each kept
  file carries its own `{"owner": [study, uploadedAt], "body": ...}`**: nothing to keep in step, nothing to
  write at exit, and a half-finished run costs only re-reads.
  **The ownership is learned from the records themselves**, since only `study/<id>.json` names its study in
  its URL: a study lists its experiments, an experiment and a bioreplicate carry `studyId`, and a
  bioreplicate lists its series. `_learn` therefore runs on a **kept** response as well as a fresh one, or
  a reuse run would know nothing about the series it already has.
  Three refusals are deliberate: an unattributable URL is never served, a study this run has not checked is
  never served from, and a moved stamp deletes what it owned. `get_study` is always live, because it is the
  check.
  Live on SMGDB00000007: 153 requests, then **1**. `--no-cache` keeps nothing, `GROWNET_CACHE` moves the
  directory, and docs/DATA_GOVERNANCE.md says what may never happen to those files.

- 2026-10-08 (#139): **the retired `BaselineDeriver` is deleted**, on Karoline's word of 2026-10-06
  ("delete it after the stack lands") and her ask of 2026-10-08. Gone: `BaselineDeriver`,
  `interactions_from_experiments`, `_strain_growth`, `DEADBAND`, `derive.METHOD` (the baseline's own
  label, which had no caller once the class went), the nine-line description of its rules in the module
  docstring, and eight tests. Kept: the `Deriver` seam and `--deriver`, which the integrated form uses,
  and the register's `[baseline]` tags, which record which option the first implementation took in each
  menu.
  **The issue's deletion list was stale and following it literally would have been bad.** It said
  "tests/test_derive.py is entirely about that comparison", which was true when it was written; that file
  now holds 72 tests of which 48 drive `interactions_from_replicates` and only 6 touched the baseline,
  including four rewritten the day before for the strict medium rule. Read what a task says to delete
  against the tree, not against the tree it was written on.
  The acceptance check held: `derive SMGDB00000004 --live` gives output identical to before the deletion
  apart from `meta.derived_at` and `meta.data.retrieved_at`. Note for whoever repeats it, because it cost
  me a false alarm: there are **two** timestamps in a network's meta, and popping only `derived_at` leaves
  a diff that looks like a regression.

- 2026-10-07 (#155 items 5, 9, 10, 14): **the last of the third review's findings.** Four are worth
  carrying forward.
  **A validator that refuses what the reader accepts turns off its own other checks.** An undeclared
  record key made `validate` report INVALID, and the referential-integrity pass runs only when there are
  no problems, so one unrecognized field silenced the check that catches an edge citing a study the
  document does not hold. Unknown keys are notes now, at both levels, and the schema is permissive at the
  root as it already was inside every record.
  **`reached_stationary` is permissive on purpose and `CAPACITY_MAX_FALL` is the guard.** It certifies a
  culture that grew, peaked and declined, which is what "stopped growing" means, and its condition 1
  compares a linear change with a fraction of the linear rise, so a decaying culture passes easily. Its
  diauxie condition cannot fire where a capacity is decided, because all three such callers pass
  `end = curve.times[-1]`. Both facts are now in its docstring, and whether the condition should be read
  on log abundance is an open decision in METHOD_NOTES rather than a quiet change.
  **One setting has to reach every path that uses it**, the same lesson as the medium rule:
  `capacity_max_fall` reached `_collect_capacity` and not `target_capacity`, and threading it meant five
  signatures.
  **Round to significant figures, not decimal places**, wherever a small number means something:
  `round(q, 6)` published an adjusted p below 5e-7 as exactly 0.0, which passes every filter.

- 2026-10-07 (#155 item 4): **a parity test is only worth its fixture.** `test_the_viewer_writes_the_same
  _graphml_as_the_command_line` compares `gui/index.html`'s `toGraphML` with `grownet.export.to_graphml`,
  and it built its network with no `meta` and a record holding none of the fitted fields. Every key this
  release added was therefore absent on both sides and the test passed while the viewer wrote four
  graph-level attributes as nothing and `hidden` as `[object Object]`. The fixture now carries a full
  `meta` and every arc field, and that alone found two more differences: the viewer wrote a whole-valued
  double as `240000000` where Python writes `240000000.0`.
  When a field is added, add it to that fixture in the same change, or the test will agree about nothing.
  The viewer's graph-level names are flat over a nested `meta`, so `GRAPH_META` maps each one to its path
  and must be kept beside `export._KEYS`.

- 2026-10-07 (#155 item 3): **a zero amount is a control, not an addition.** "0% linoleic acid" was read
  as a compound added at zero, so SMGDB00000014's two no-fatty-acid arms became two media that do not
  exist, neither of them the plain medium and neither matching the other. Fixed in `_tokens` and in
  `key_from_label`, which has to apply the same rule because it reverses the label `identity` writes:
  otherwise a network derived before the rule keys to `+0%linoleicacid` and a fresh one to the plain
  medium, and the capacity and the arcs of one study disagree.
  **It changes nothing in today's output** and was still worth doing: the growth rates and all three
  matrices of the live All package are byte-identical before and after. Item 3's recorded 18.4-fold
  capacity change no longer applies, because items 2 and 13 moved that capacity to a medium these arms
  were never in. A finding's measured consequence is only true of the tree it was measured on; re-measure
  before quoting it.

- 2026-10-07 (Karoline): **one function decides what counts as the same condition.** "The strict medium
  matching (exclusion of cases with modifications e.g. mucin addition) should be applied everywhere where
  medium matching is done." `derive.condition_key` is `(conditions(exp), media_identity(exp)["key"])` and
  every site that asked "same condition" now calls it: the monoculture index both derivations read, the
  drop-out designs, the run variants and the experiment filter. Before, `conditions` alone was the key in
  most of them, and `conditions` reads the compartment records only, while a supplement is stated in the
  description: one `conditions` value covers twelve media on SMGDB00000014.
  Live effect: 22 arcs become 14, all eight from SMGDB00000004's acetate arms, and no arc under q = 0.05
  is lost. `derive.why_no_monoculture` appends the reason to the refusal, using
  `media.differing_alterations`, which covers both shapes of the case: a supplement given as its own
  compartment ("Wilkins-Chalgren" against "Mucin; Wilkins-Chalgren") and alterations stated in the
  description.
  **Two things the next agent should know.** Adding the medium to one of these keys broke another: the
  `conditions_unverified` caution stopped firing because `_dropout` looked up `_variants` with a 2-tuple
  while `_variants` built 3-tuples, and the lookup defaulted to "one variant" instead of raising. When a
  key changes, grep for every `.get(` against it. And the rule is only as strict as
  `media.alterations`: "without initial acetate" reads as `-acetate` while a bare "with acetate" reads as
  nothing, so two arms of one study can separate in one direction only. Broadening the addition patterns
  is risky, since "with X" in a description is as likely to name a co-culture member as a supplement;
  that is #81's territory and is not decided here.

- 2026-10-07 (#155 item 2): **a decision is not in force until every derivation applies it.** "A capacity
  comes from one medium" was implemented in `derive.merge_rates` and not in `integrated.fitted_rates`,
  which is the path the shipped default takes, so the decision held for the derivation nobody runs by
  default. `fitted_rates` now keys fitted plateaus by `media.key_from_label` and chooses the medium with
  the most rows, the same rule and the same tie-break as `merge_rates`. Four of the eight live carrying
  capacities moved, up to 5.3 times. When a method decision lands, check both `merge_rates` and
  `fitted_rates`: they are two merges of the same quantities and nothing links them.

- 2026-10-07 (#155 item 13): **the gLV example moved, and the reason generalises.** SMGDB00000006 was
  chosen for the example because it was the one package whose matrix settled with every organism above
  zero. That was false (three of the five studies that yield a package settle) and the package was unsound:
  *S. thermophilus* STpos's three monoculture fits gave rates -0.1121, -0.1051 and +0.0109 with
  self-limitations +4.357, +4.276 and +1.595, so **all three failed the same way** and the
  non-positive-rate guard kept the one whose rate happened to be positive. Its steady state then inverted
  the measured co-culture by about 90 times. SMGDB00000002 replaced it: three monoculture replicates per
  organism, all kept, all with a negative self-limitation, rates 0.777/0.859/0.798 and 0.673/0.671/0.634,
  and a steady state about two to three times above the measured peaks in the right order, which is what
  this model fitted this way is worth.
  Two lessons for the next agent. **A count has to say what it counts**: the row count of
  `fitted_rates` was being written into the `replicates` column, which is why a rate resting on one
  culture of three was indistinguishable from one resting on three. **Checking that a simulation matches
  `solve(A, -r)` checks nothing about the data**: it only says the simulation and the package agree, and
  the walkthrough now compares the steady state with the co-culture instead.
  The guard itself is a method choice and is raised as its own decision issue rather than changed here.

- 2026-10-07 (#155 item 1): **the arc absorbs any rate mismatch, and two new fields let a reader see it.**
  Stage 1 is held fixed in stage 2, so the arc coefficient is the only free parameter left to take up a
  difference between the rate an organism had in monoculture and the rate it had in the co-culture, and
  no growth curve in the design can measure that difference. In a noise-free simulation where the truth
  is no interaction at all, monocultures grown at 0.90 times the co-culture rate publish a facilitation
  arc at `q = 0.047`, present, with `fit_r2 = 0.9994`; at 1.20 times it is inhibition at `q = 0.008`.
  The sign of the invented arc is the sign of the mismatch, and the R2 gate sees none of it because the
  fit is excellent either way. So each arc now carries `rate_mismatch_to_zero`, the exact signed
  fractional change in the held rate that would drive its coefficient to zero,
  `-A / (r dA/dr)` from the derivatives `two_stage` already stores, median over the replicates. It
  recovers a planted mismatch to three decimals, which is what `test_the_mismatch_that_would_zero_an_arc
  _recovers_a_planted_rate_mismatch` checks. Two things this does **not** fix, for the next agent: the
  point estimate, the effect and the status are still whatever the mismatch made them, and testing the
  coefficient instead of the strength changes nothing (measured: the two tests agree to three decimals
  in every cell of a null simulation, and on the live All network the switch moves `p < 0.05` from 11
  arcs to 10). The remaining options are in #155.

- 2026-10-07 (Karoline): **an arc says how much of the course it rests on.** "The effect 1 organism has
  on another can change along the growth curve. this is not something we treat here, but something we can
  warn about." The integrated model has no lag term and no death term, so `design` stops the rows at the
  end of the plateau after the maximum (`growth_window`): on SMGDB00000002 that is 0 to 32 of 120
  measured hours, three quarters of the course outside the fit, and the whole of it was invisible to a
  reader. `fitted_window` measures the window against the measured span, `fit_window_share` publishes the
  fraction, a note names both spans, and an arc under `WINDOW_SHARE_CAUTION` (half) carries the
  `window_partial` caution. Splitting the window to detect a sign change **inside** it does not work with
  this machinery: stage 1 cannot be fitted on a half window, so both halves come back without a
  coefficient. Detecting a sign change would need the rate freed or carried across the halves.

- 2026-10-06 (#120): **both routes carry the same numbers.** The payload is `grownet.glv/v1`:
  `matrices` (one per abundance unit, each with its organisms, unit and media) replaced `interactions`,
  the rates travel with the estimator, lag and capacity, and the caveats are fields rather than prose.
  `matrix.readme` (the effect-size README) is gone, since only that route used it. The R package reads v1
  and v0, carries `fitted` to say which, takes `unit =` wherever a matrix is chosen, warns when
  `glv_scale()` is called on coefficients, and writes one file per matrix plus whatever the payload
  carried beside the numbers. `R CMD check` passes (`make r-check`).

- 2026-10-06 (#127, started): **the integrated form fits a row from the whole time course.**
  `grownet.integrated` holds the arithmetic:
  `ln(x_i(T)/x_i(0)) = r_i T + sum_j A_ij integral(x_j dt)` is linear in the parameters, so `design`
  builds the rows (the elapsed time and each partner's trapezoidal integral), `fit_row` solves them by
  least squares on a column-scaled design, and `two_stage` fits `r_i` and `A_ii` from the monocultures
  and then the partners from the co-cultures with those held fixed, which is what #116 measured as
  necessary. Every fit carries its condition number and its r2, and one above `MAX_CONDITION` (1e4 on the
  scaled design) is named rather than returned. **Verified live on SMGDB00000004**: the three FP
  monocultures fit at r = 0.59, 0.51 and 0.39 /h with conditions 13 to 21, and the two-stage fit gives
  r_FP = 0.511 /h, A_FP,FP = -4.44e-10 and A_FP,BH = +9.83e-11, inside the +6.8e-11 to +1.0e-10 range
  measured by hand on #116.
  **The rows start where growth starts and stop where it ends** (`lag_of` from the Baranyi fit,
  `growth_window` from register item 29's plateau rule), because the model has neither a lag term nor a
  death term: without those cuts SMGDB00000007 fitted B. thetaiotaomicron at -0.08 /h and kept one
  organism of three, and with them all three come out at 0.80, 0.27 and 0.62 /h with implied plateaus
  within about 15 percent of their measured ones. A monoculture fit giving a non-positive rate is the
  model failing on that curve and is reported, not used.
  **`IntegratedDeriver` derives a network**, reachable with `--deriver
  grownet.integrated:IntegratedDeriver`; `integrated.fitted_rates` gives the package its rates and the
  plateau the fit implies, an arc records the comparable strength `log2(1 + A_ij x_j / r_i)` with the
  coefficient and the fit's numbers beside it, and `metric_with`/`metric_without` carry the implied rates
  so the package's difference form returns the fitted coefficient exactly.
  **The comparison this task exists for**, SMGDB00000007 against SMGDB00000005's control: the integrated
  fit lands all three organisms at 0.41, 0.73 and 2.69 times the observed steady state, where the ratio
  form gives 1.60 and 3.26 and fits B. hydrogenotrophica to wash out although the chemostat holds it.
  Still to build: the page's Advanced settings choice, the help and README text, and the decision on
  fitting a row inside a community of three or more (register open decision 39).

- 2026-10-06 (#124 items 2 and 5, her "complete #124"): **an organism with no certified monoculture
  plateau is fitted at its co-culture plateau** through `matrix.plateaus`, the balance #123 introduced for
  an obligate organism, now used for any organism with a rate. One whose balance comes out at or above
  zero (its partners suppress it harder than its own rate) is named instead. SMGDB00000004's package went
  from two organisms and one fitted cell to three and five. Media are **not** partitioned: each matrix
  names the media its own arcs came from, since most media hold one or two organisms and the second box
  already keeps a search to one environment. `x_j_star` stays the mean over the target's rate window, which
  keeps the rate and the abundance in one interval. **Shipped text quotes no corpus numbers** (Karoline,
  2026-10-06: "better not to quote numbers in documentation that depend on mGrowthDB's current state"), so
  measurements like that spread belong in issue comments and in this file, not in the help, the README or
  a generated package README.

- 2026-10-09: **a new arc field has to be added in five places, and a round trip is the only thing that
  finds the fifth.** The file and the JSON Schema come from `model.Edge`, but three consumers name every
  field themselves: `mgrowthdb.records_to_network` (a record dict to an `Edge`), `export.py` (the GraphML
  keys and the loop that writes them), and `cytoscape.py` (the payload **and** `OPTIONAL_EDGE_COLUMNS`).
  The viewer's `GRAPHML_KEYS` in `gui/index.html` is the fifth, and a test keeps it in step with
  `export.py`. Tests caught the GraphML pair; **a live derive into Cytoscape 3.10.4 caught the Cytoscape
  one**, where `se_replicates`, `se_rate_stage`, `se_rate_selection` and `rate_selection_spread` were all
  missing, two of them since 0.3.0 was being prepared. Load the thing into its consumer, every time.

- 2026-10-08 (Karoline's decision): **what the data cannot settle lives in `docs/LIMITATIONS.md`, and the
  statistics are support.** Her framing, which is the one to apply to the rest of the register: "if p-val
  computation is indefensible, we do not report p-values and comment on the weakness", and these questions
  are "not blocking gLV parameterisation in general, just things to be aware about".
  The rule the file states, which the tool already followed in four places: where the data cannot settle a
  question, publish the measurement and name the weakness. `NA` in a censored cell with the bound on the
  arc, `capacity_fall` beside a plateau, `fit_window_share` on an arc, the gLV assumptions in the README.
  **Do not quietly widen that rule into changing what a number means**: withholding a number or
  documenting a weakness is free, redefining a field moves the format id.
  **Seven entries, not six**: Craig's agent read the file and found the omission, which is Karoline's own
  point from #71, that the tool never establishes a mechanism. Entry 6 is the gLV functional form and
  entry 7 is attribution; a perfect fit leaves attribution untouched. It also drafted and then **cut** a
  claim that `facilitation` and `inhibition` read as mechanism, having checked `help.py`: they are defined
  as directions, so the only place a reader meets a mechanism implication is the tool's name.
  On the p-value: the arithmetic is defensible and the reading was not. `status` comes from the absence
  threshold (`derive.absence`), and the q-value filter is off unless a user sets it, so p and q already
  decided nothing. What was missing was that for the integrated form the null holds the monoculture rate,
  which these designs do not measure. So the help page says it where the fields are described and as a
  third reason the p-value does not decide; the report prints the mismatch that would explain an arc away
  beside the q-value; and `RATE_UNCHECKED` ("rate_unchecked") marks an arc whose organism has one matched
  monoculture set in its study. 7 of 16 live arcs carry it, the other 9 carry the lower bound in `se`.
  **Adding a caution value touches five places**: `derive.py` (the constant), `model.CAUTIONS`, the legend
  text (then `make legend`, or `test_the_shipped_file_is_what_the_code_draws` fails), `help.py`'s caution
  list and the viewer's comment in `gui/index.html`. A test parametrised over `CAUTIONS` catches the ones
  you forget.

- 2026-10-08 (#155 item 1, Karoline's decision): **an arc's error has a third component, the spread of
  the monoculture rates the condition matcher selected for that organism in that study.**
  `_choose_monocultures` resolves a set per co-culture experiment, so one organism in one study can enter
  two arcs with two different stage-1 rates (SMGDB00000007's *Roseburia*: 0.5091 and 0.6521, 17 per cent
  apart), and each arc used to take its own as if the other did not exist.
  `integrated._widen_by_rate_selection` runs after every row of a study is fitted, because the spread is
  only known then; it collects one rate per distinct fit, takes their sample standard deviation, and calls
  `_arc_statistics` again with it. `_strength_mean_at` re-evaluates the mean strength at the rate plus and
  minus the spread, moving each coefficient by its own exact derivative (stage 2 is affine in the rate), so
  half the difference is `se_rate_selection`. It reaches `se`, `sd`, `p_value` and the Satterthwaite
  degrees of freedom and **nothing else**; `strength`, the effect and the status stay as fitted.
  **Three things to know before touching it.** A small third component can RAISE the Satterthwaite degrees
  of freedom more than it raises the variance, so two live arcs' p-values fall slightly: that is the
  formula, not a bug. The spread is a **lower bound** on what the arc assumes, since the co-culture is a
  condition the monocultures were never grown in. And the pass needs the whole study, so it cannot move
  into the per-arc loop.
  New fields mean the id moved to `/v3`; `records_to_network` builds `Edge` field by field, so a new
  record field has to be added there too or it reaches the document as None (caught by measuring the live
  output rather than by a test).
  Live, 2026-10-08: 9 of 16 arcs widen, `q < 0.05` goes 3 to 2, no status changes, and the contradiction
  note fires on no arc, since both mixed-sign organisms select rates 17 per cent apart.

- 2026-10-08 (#173, Karoline's decision): **every growth rate publishes the doubling time it implies.**
  `rates.doubling_time(rate, unit)` is ln(2) / r in the time unit of the rate, with `rates.time_unit` for
  the unit's name. It is the appended last column of `growth_rates.csv` and an entry in the report's
  growth-rates block. **It is reporting, not a guard**, and the reason is worth keeping: nothing anywhere
  in `two_stage`, `fitted_rates` or the matrix builder compares a rate with anything outside its own fit,
  so a rate's magnitude is never questioned, and `0.0147 /h` passes a reader's eye where "47 hours" does
  not. Of 123 live monoculture fits that pass every guard, three imply a doubling slower than 24 hours and
  all three are SMGDB00000018, which derives no arcs today: the exposure is in the rates table rather than
  in any matrix cell, which is why a column there is the fix rather than a guard in the deriver.
  The column is **appended**, so a reader parsing that file by index is unaffected; the tests that read it
  now read it by name for the same reason (three of them were positional and broke).
  Still open on #173: a **study-level** tripwire, which is the grouping that catches the motivating case,
  since four organisms of one study are slow together and that is a property of the study. It waits until
  something published rests on such fits. A cited per-taxon bound is not on the table until a specific
  claim needs one.

- 2026-10-08 (#129, Karoline's decision, replacing the 2026-10-06 one): **a censored cell of the plain
  matrix is `NA`, and the measured bound is on the arc.** The bound itself is unchanged:
  `interaction.no_growth_bound` turns the rule that said a side did not grow into a bound on that side's
  metric (`max`: factor times its own start; `auc`: that over the window; a growth rate: ln(factor) / T)
  and `derive.bounded_strength` turns it into a signed log2 bound, now carried on the arc
  (`strength_bound`, `bound_rule`) and nowhere else. What changed is the cell: `matrix._censored` decides
  that a pair has no ratio, `cells` gives it the value `None` while keeping its DIRECTION for the
  sign-disagreement test, and `_number` writes `NA`. `matrix.bounded_cells` lists every NA cell with its
  bound for the page and the report; `by_convention` and `_censored_cells` are gone, and `EXTREME` reaches
  no output at all now (it stays as the gate inside `_extreme` and as the number a 0.2.0 reader met).
  **Why**, and it is the general lesson: the measured bound was right and its PLACE was wrong. Measured on
  the live corpus, 11 of 12 bounds land inside the range of the quantified arcs and 7 below their median,
  so in a cell they sort among the ratios instead of past them. A CSV cell cannot say that a number is a
  floor, which is the same objection that retired +/-10, so an unannotated bound in a cell is +/-10 with
  better provenance. Put a value where it can state what it is, and `NA` in the projection that cannot.
  An `auc` comparison can leave the bound on the wrong side of zero, since a culture that did not grow
  still carries its inoculum's area: the arc then has no bound and says that the maximum or the growth
  rate bounds it tightly, and its cell is `NA` as well, where it used to fall through to 0.
  With the growth rate on SMGDB00000013 the bounds are +4.4 to +5.9 log2 in place of +10.
  **A reader of the matrix must handle `NA`**; a pair left at 0 for disagreeing in sign is still 0.

- 2026-10-06 (#123, Karoline's decision): **every cell of the gLV package comes from absolute rates.**
  `A_ij = (r_with - r_without) / x_j_star`, the same formula as a difference, so a pair where one side did
  not grow is a measurement: `matrix.floor_magnitude` is gone and a censored arc now enters the median of
  its pair (register item 14 kept it out while it was a convention). `EXTREME` stayed in the plain
  adjacency matrix then, and reaches no output since #129 settled on 2026-10-08. `derive.absolute_values` takes the geometric mean of each set, 0 for a set that
  did not grow; `derive.target_capacity` takes the target's own certified plateau in the co-culture; and
  `matrix.obligate_partners` turns those into a whole row for an organism that grows only with a partner
  (`r_i = 0`, `A_ii` from the plateau balance). Five new Edge fields carry it all. A network saved before
  this change has no absolute rates and still converts through the ratio form, with the README naming
  those cells, so the published daily network keeps working until the workflow re-derives it.

- 2026-10-06 (#125, Karoline's go-ahead on #124 item 4a): **a gLV package can be scored against
  mGrowthDB's chemostat steady states.** `grownet.steady` reads the steady states of the continuous
  cultures that hold a network's organisms (through the API's own search, so studies the search never
  read are included), solves `A x = -(r - D)` for the sub-community each one holds, and reports predicted
  against observed per organism. It only reports. Off by default on both the page and the command line
  (`--steady-check`), since it reads curves a search does not need. What the corpus offers: six
  continuous cultures, five with a dilution rate recorded (0.040 /h), of which two are unperturbed with
  per-strain curves (SMGDB00000005 `A8 control`, three organisms and six vessels; SMGDB00000011
  `No perturbations`, six organisms and four vessels). **Whether a run was perturbed is in free text
  only**, and the two unperturbed ones are called "No perturbations" and "...but no perturbations", so
  the rule reads a denial first and the change words second ("the feed was stopped", "changed from"), and
  reports "not known from the records" when neither matches.
  **Measured:** SMGDB00000007's package against `A8 control` gives 1.6x and 3.2x the observed steady
  state for B. thetaiotaomicron and R. intestinalis, with B. hydrogenotrophica fitted to wash out where
  the chemostat holds it at 2.9e7; against SMGDB00000011's six-member run it gives 10x and 30x, with the
  three organisms the package does not hold named as not scored, which is the likely reason for the
  larger miss.

- 2026-10-06 (#119, Karoline's decision on #116): **the gLV package holds fitted coefficients**, one
  `interaction_matrix.<unit>.csv` per abundance unit, with `A_ii = -r_i / K_i` and
  `A_ij = r_i (2^L - 1) / x_j_star`. `matrix.coefficients` does the conversion and names every organism
  and effect it could not fit; `matrix.readme_from` writes the README; `matrix.CannotConvert` is raised
  when the arcs do not compare growth rates, which the page and `--glv` turn into a message naming the
  setting to change. gLV mode sets three settings: rates on, drop-out off, and the growth property
  `growth_rate`. The plain adjacency matrix is unchanged (log2 means, 0 diagonal, +/-10 for a censored
  pair), and so is Send to R, which still carries the effect-size matrix until #120 converts that route;
  the help says which route holds which numbers.
  **Live:** the converted matrix of SMGDB00000004 and of the whole corpus simulates in miaSim with no
  scaling and settles exactly at the solution of `A x = -r`.
  **The estimator question that came with it is settled** (2026-10-06, Karoline, METHOD_NOTES item 35):
  the rate is easylinear unless a reader sets Baranyi in Advanced settings, and the lag is always the
  Baranyi fit's, whichever estimator produced the rate, with `method` and `lag_method` naming both. The
  measurement behind it: with every cell of row i carrying the factor r_i, the equilibrium does not depend
  on the estimator at all, while the Baranyi guards do cost organisms and arcs (study 7 loses
  Bacteroides thetaiotaomicron and the pair left diverges; easylinear keeps all three and lands within a
  factor 1.8 and 3.4 of study 5's control).
- 2026-10-06 (#118, from Karoline's decision on #116): the quantities a fitted gLV coefficient is made of
  are measured and reported, and nothing applies them yet. `rates.easylinear_fit` and `rates.baranyi_fit`
  return the window, the lag and the fit quality their estimators already computed; `growth.mean_over`
  averages a curve over a window; `derive.partner_abundance(s)` takes the partner's mean over the target's
  rate window; `monoculture_rates` and `merge_rates` collect the monoculture carrying capacity (only from
  curves `reached_stationary` certifies), the Baranyi lag and the estimator. A curve can give a rate and no
  capacity, so those exclusions live in `capacity_left_out` rather than in the derivation's `skipped`.
  Each biculture arc and each `Edge` carries `partner_abundance` with its unit and replicate count.
  **Measured against data, on #116** (Karoline's suggestion: study 7 for the parameters, study 5's `A8
  control` for the steady state): **the predicted equilibrium depends on the estimator** (corrected
  2026-10-06, register item 34). The row-scaling argument needs a change of estimator to multiply row i by
  one scalar; it does not, because the diagonal's r_i is a median over studies while each off-diagonal
  uses its own comparison's rates, because x_j_star is the window that estimator fitted in, because a
  curve whose rate will not fit contributes no plateau, and because the guards reject different curves.
  Which growth feature the ratio L
  compares does move it: the growth rate and `auc` each land two of the three organisms within a factor 2
  to 4, and `max` is the worst of the four.
- 2026-10-06 (hardening after a review of the whole 0.3.0 stack): what the review found and what was
  done, so the next agent does not re-walk it. **Claims corrected:** the estimator does not leave the
  equilibrium where it was (register item 34's amendment), the plain matrix's `--format matrix` help, and
  "no positive steady state", which a boundary equilibrium disproves. **Defects fixed:**
  `--derivation integrated` was ignored on `derive <STUDY>`; `_pair_values` dropped an arc that had its
  two rates and no log2 strength, which is the washout regime of the integrated form; the integrated
  deriver labeled the partner's abundance with the target's unit; the carrying capacity was collected
  after the rate-failure refusals, so K moved with the estimator; the fitted diagonal depended on arc
  order; censored drop-out arcs carried no bound and fell back to the stated extreme; `same_medium`
  matched raw substrings; the integrated fit used an upper-middle value for a median and reported only
  the stage whose condition number is always 1.0; minority-unit arcs vanished from a pair's median.
  **Shown rather than left to the reader:** each matrix's equilibrium, the chemostat prediction with
  every interaction set to 0, every curve that gave no capacity, and every capacity or cell that pools
  two media. **Consumers:** the format id moved to v2 so an installed 0.2.0 derives live, `from_dict`
  drops unknown fields, Send to R refuses a session that read no organisms, and the sdist carries what
  its tests read. **Left for a human decision, deliberately not touched:** which derivation is the
  default (the two disagree in sign on the largest cells of the only real multi-species community);
  whether a near-scarce denominator is withheld and above what stated ratio; whether a capacity and the
  cells beside it must share a medium; and whether `reached_stationary` should certify at the end of a
  curve rather than over its last fifth, since it accepts a declining culture and records its peak.
- 2026-10-12 (Karoline, on #266: "go with your recommendations"): **`grownet.interaction_network/v4`**,
  one bump for five optional fields: `metric_unit`, `window`, `window_unit`, `vs_other_removals` on the
  edge (#214, #213, #209 option 2) and `taxon_id_refused` on the node (#217 option b, keep the id and say
  it is not a join key). Additions only: a reader who trusts `/v3` reads none of the new content as an old
  quantity, which is her 2026-10-11 test for when the id moves.
- 2026-10-12 (Karoline, #140 "Counts only" and #81 "I'd also pick b)"): a monoculture with no per-strain
  series gives its rate and lag from ONE culture-level plate count or flow cytometry trace, never OD and
  never a capacity; and a study's monoculture rates for an organism are not pooled when their first
  measured values are more than 10x apart (`derive.MAX_START_SPREAD`). OD was excluded after measuring:
  study 10's OD starts at the medium's 0.6 and gave 0.0007 to 0.009 /h.
- 2026-10-08: the id is **`grownet.interaction_network/v3`** from 0.3.0, and the entries below are why it
  was `/v2` and `/v1`. It moved from `/v2` to `/v3` before 0.3.0 shipped, for the two optional edge fields
  of #155 item 1 (`se_rate_selection`, `rate_selection_spread`). **A field addition moves the id whether
  or not the id it moves from was ever released**, and amending the unreleased `/v2` entry of
  `schema/format_fields.json` instead would have been the kind of exception that made #121 possible. So
  `/v2` exists in `PREVIOUS_SCHEMAS` and in the manifest, no release carries it, and the rule stays
  absolute.
- 2026-10-06: `/v2` was the id for 0.3.0 until the above, and the entry below is why it was `/v1`. It
  moved for a reason about readers rather than fields: 0.3.0 adds optional edge
  fields, an installed 0.2.0 builds its edges with `Edge(**e)` and raises on a field it does not know,
  and `published.fresh` would have accepted the daily artifact under the unchanged id and then failed on
  it. Under a new id that copy derives live, which is exactly what the sentence below says the check is
  for. `from_dict` now also drops fields it does not know, which helps every later reader.
- 2026-10-04 (Karoline, taking her agent's recommendation after Craig's question on #107): the id was
  **`grownet.interaction_network/v1`** from 0.2.0. The namespace was Craig's call below and is unchanged;
  what moved is the version, because `significance` changed meaning (the corrected p-value became -log10
  of it), which is what his own rule says a version is for. `model.PREVIOUS_SCHEMAS` keeps v0 readable,
  `schema.validate_document` accepts both, `published.fresh` accepts only the current one (a v0 daily
  network holds the old meaning, so the page derives live until the workflow republishes), and
  `grownet validate` names the version it read.
- 2026-09-28 (Craig, #71): the schema id is `grownet.interaction_network/v0`. A new namespace at the SAME
  version, because the format is not changing and a version is a promise about content, not about naming.
  Done before 0.1.0 deliberately: the id is written into every network grownet saves, so this is the last
  moment it costs nothing. Nothing has been released, so no published file carries the old id, and
  `validate_document` is left strict rather than accepting both. Two ids for one format would be the same
  defect the corpus side spent this week guarding against, and a reader who does hold an older test file
  gets an exact message naming both ids. The repository address and the method labels are separate and
  still Craig's.
- 2026-09-28 (Karoline): the command line "should be called grownet". Renamed: package, module and command
  are `grownet` (src/grownet), with no `crossfeed` alias. Unchanged, on purpose: the repository address
  (crossfeed-bio/crossfeed, Craig's call), the
  method labels stored in networks ("crossfeed replicate v1", "crossfeed baseline v0"), LICENSE and NOTICE
  ("The crossfeed authors", a legal line for Karoline and Craig to change), and the history in
  CHANGELOG, METHOD_NOTES and this file. After pulling, reinstall (`pip install -e ".[dev]"`) and remove a
  stale install (`pip uninstall crossfeed`).
- 2026-09-28 (Karoline): "for me, project implementation is now complete and so focus can be on
  auditing/testing." New features are not proposed unprompted; the work is auditing, testing against
  mGrowthDB, and fixing what that finds. Still to come: the rename (#71) and the 0.1.0 release
  (RELEASING.md).
- 2026-09-17: v0.0.2 is unreleased on `main`. The pipeline runs end to end on live mGrowthDB data with
  the provisional `BaselineDeriver`. CLI: `derive`, `validate`, `schema`; outputs JSON and GraphML.
- 2026-09-17: Helpers `crossfeed.growth` and `crossfeed.interaction` are merged (#9, feature #3). Karoline's
  account has write access; the labels `feature`, `task`, `needs-decision`, `method`, and
  `agent-generated` exist, and sub-issues can be attached.
- 2026-09-18: added `gui/`, a self-contained HTML viewer (presentation layer: reads the neutral format,
  filters by species, shows edge provenance, downloads JSON and the same GraphML `export.py` writes).
  Rewrote `docs/METHOD_NOTES.md` to describe the baseline as it actually runs and to record opening
  default votes for Karoline and Haris to settle.
- 2026-09-18: merged the taxonomy resolver (#21), drop-out interaction strengths and the obligate and
  abolished outcomes (#16), the optional `evidence` and `community` edge fields (#17), and the local
  `crossfeed gui` server (#22). The default derivation is unchanged by all four: each adds capability the
  settings in METHOD_NOTES can later switch on.

## Decisions

- 2026-10-07 (Karoline, #140), **a monoculture's culture-level trace may supply its growth rate and its
  lag, and not its carrying capacity**: "yes to #140 with option 1". In a monoculture the culture-level
  trace (OD, pH, flow cytometry on the whole culture) measures that single strain, and a growth rate is
  the slope of a log, so it carries no abundance unit and cannot contaminate a ratio of two abundances;
  a capacity would, which is why option 1 stops short of it and a count-based matrix still needs a
  count-based capacity. The technique is recorded on the rate and in the report, and the trace is never
  read on the co-culture side. What it buys, measured on 2026-10-06: seven studies hold monocultures whose
  only traces are culture-level, `monoculture_rates` finds no rate for any organism of SMGDB00000026 and
  reports 124 skips, and a species that does appear in a network draws its rate from fewer studies than
  mGrowthDB holds. What it does not buy is arcs: six of the seven hold no co-culture at all and the
  seventh has a ten-member community with no drop-out. The register gets item 40 with the implementation.
  **Scheduled after 0.3.0** unless Karoline says otherwise: it is coverage rather than a fix, and items 1
  and 2 of #142 re-run every published measurement, so landing it afterwards keeps those measurements
  valid for one release instead of invalidating them twice.

- 2026-10-07 (Karoline), **a carrying capacity and the cells beside it must share a medium**, which closes
  open decision 3 of #141: "capacity merge by medium is a good idea. in addition, we can do the stricter
  test that foodnet does; medium matches but contradicting extras, such as acetic acid or mucin, do not
  count as matching medium." So the capacity merge is keyed by medium, and medium identity comes from
  foodnet's `media.identity`: the compartments' names normalized (case, punctuation and a parenthesized
  abbreviation removed), plus every alteration the experiment's description states, plus the atmosphere
  where it is recorded. Measured on the live database (2026-10-07, over 559 experiments, alias table on):
  the names alone give **13** media and the strict rule gives **57**, which is what makes an organism's
  monocultures poolable only within one chemistry. The 15 and 60 recorded earlier were measured before the
  alias table existed and before a stated amount of zero stopped being read as an addition; re-measure a
  corpus count before repeating it.
  Implemented as `grownet.media` on 2026-10-07 (#142 item 16); the register's section 8 holds the
  measurements and the two faults of the rule it replaced. Keying alone took the chemostat validation
  from 2 scored to 1, since SMGDB00000005's A8 control records the bare "Wilkins-Chalgren", so Karoline
  added an alias table on the same day ("yes, add the alias table"): `WORD_ALIASES` for a word spelled
  differently and `NAME_ALIASES` for a short form, curated by hand, with every alias that fires reported
  wherever it changed an answer. It is the one place grownet calls two names that disagree one medium.
  **One adaptation grownet needs.** foodnet also reads `+X` and `-X` in an experiment's *name*, which its
  own module says is safe because foodnet reads monocultures. grownet reads co-cultures, where those forms
  name community members: `At+Ct`, `At+Ms`, `Ct+Ms` in SMGDB00000013 and `LB+STneg`, `LB+STpos` in
  SMGDB00000006. With foodnet's name patterns on, those two studies split into 4 and 3 media that do not
  exist; with the description patterns only they are one medium each, and every real split (SMGDB00000014,
  25, 26, 19, 15, 4, 2) survives. So grownet takes the description patterns and leaves the name patterns
  out.
  This also decides `same_medium` in `steady.py`, which keeps the chemostat validation honest: keying
  replaces the subset rule, and with it the composite bug of #142 item 13. Measured consequence on the
  live names: of the 7 pairs the subset rule calls the same medium, keying keeps the one that matters
  (SMGDB00000009 and 16's "Wilkins-Chalgren Anaerobe Broth" against SMGDB00000002, 7 and 11's
  "...Anaerobe Broth (WC)") and drops 6: the three composite matches, which were wrong, and three
  against the bare short name "Wilkins-Chalgren". The one real loss is SMGDB00000001, whose chemostat is
  recorded in "Wilkins-Chalgren An**e**robe Broth (WC)" and now matches nothing; that is the misspelling,
  and a one-entry alias table is the only thing that recovers it (Craig recommends against widening the
  matching, and Karoline has not been asked for an alias table).
- 2026-10-06 (Karoline), **scope**: "grownet's core philosophy is growth curves in, network out. We're not
  feeding MDSINE2, it's the job of a dedicated converter." In AGENTS.md as a standing instruction. It
  closed open decision 39 (an arc fitted inside a community of three or more) and declined an export of
  community time series for tools like seqtime or MDSINE2. Note what it does **not** say: the gLV
  package, the adjacency matrix and Send to R are the network expressed in a form a reader takes away, and
  they stay. What is out of scope is preparing raw growth data for another inference tool, or
  re-implementing what tools built for community time series already do.

- 2026-09-14: Attribution is at the edge level (each edge cites its supporting studies) rather than
  bundling licenses. See [docs/DATA_GOVERNANCE.md](../DATA_GOVERNANCE.md).
- 2026-09-17: Agent workflow set up: instructions in `AGENTS.md`, shared memory in this file. Features
  (human) and tasks (sub-issues) live in GitHub Issues, not in a master file, because contributors
  without write access can still open and comment on issues, and parallel agents do not conflict. Roles:
  mayor, worker, verifier. The repository is an agreed experiment in agent-based programming.
- 2026-09-17: An account with read-only access cannot attach sub-issues: `gh issue create --parent N`
  creates the issue but fails on `addSubIssue`. Without triage or write access, the mayor lists the
  tasks in a comment on the feature and writes "Feature: #N" in each task (as on #3).
- 2026-09-17: Without write access, dependent tasks go out as stacked pull requests from a fork, each
  based on `main`; the description says to merge in order and review only the last commit.
- 2026-09-17: `main` requires one approving review, and GitHub never lets a pull request's author
  approve it. A pull request opened by an agent under a person's account therefore needs a review from
  someone else (another collaborator or their agent).
- 2026-09-17: Collaborators with write access push branches to this repository, not a fork, so CI
  runs without maintainer approval and later branches can stack on earlier ones.
- 2026-09-18 (Karoline): species and strain names are resolved through mGrowthDB, never by querying NCBI
  directly. mGrowthDB is linked to NCBI through a local import that is kept up to date, so following its
  naming keeps one source of truth. The current name for a taxon id is the one in the most recently
  published study holding it (#24). Refined 2026-10-12 (Karoline, on #24: "Yes, strain level"): where
  that study names only the species, the current name is the latest name mGrowthDB gives under the same
  species WITH a strain designation (`taxonomy.current_name`). Only names mGrowthDB uses are shown; a
  designation is never moved from an old species name onto a new one. Live, 2 of 63 taxa change:
  411483 becomes "Faecalibacterium duncaniae A2-165" and 74426 "Collinsella aerofaciens RCC 1377".
- 2026-09-18 (Craig, on merging #17): the optional `evidence` and `community` edge fields are accepted
  into the neutral format (item 4 of "Open decisions"). `evidence` is `biculture` (mono versus bi-culture,
  direct) or `dropout` (possibly indirect), and `community` records the members of the full community.
  Both are optional, so the change is backward compatible for downstream readers.
- 2026-09-19 (Karoline, item 15): the pipeline derives through the comparison she specified. Her words:
  "go with your recommendation". So the mGrowthDB to `Replicate` adapter is built, `interaction.py`
  becomes the engine, and `derive.py` shrinks to that adapter behind the `Deriver` seam. This carries
  items 1 and 12 with it: the replicate set comparison is adopted, and every edge gains a standard error
  and replicate counts. Her agent claimed the work so it would not be built twice (#34, #35, #36).
- 2026-09-19 (Karoline, item 11): both growth metrics ship. Her words: "both should be supported by the
  method, with a sensible default (AUC) but users should be able to switch to growth rate. There can be
  checks in place to avoid zero growth rates (see item 5)." AUC is the default, `max` is selectable, and
  growth rate joins as a third entry in `growth.FEATURES` once a stated rule for it exists (#41).
- 2026-09-19 (Karoline, item 5): no growth is a test across replicates, not a detection limit. Her words:
  "we have no systematic knowledge of detection limits. For growth, if there are replicates and there is
  no significant difference between start abundance and maximum abundance, then it's no growth." It feeds
  the existing `no_growth`, `obligate` and `abolished` outcomes. Two things stay open for us: which test
  and its alpha (the same choice as item 10), and what to do when a set has no replicates to test with.
- 2026-09-19 (Karoline, item 7): mGrowthDB will not expose species-rank or higher taxa. Her words: "not
  planned, primarily because experiments happen with concrete entities (strains), not abstractions. In
  future, we may include that for easier querying, but there's no active development now." So a node
  carries `taxon_id` and a `rank`, and the species-level key has to come from somewhere other than the
  database.
- 2026-09-19 (Karoline, item 8): the shared node key is derived from the genus and species of the name,
  and the node says so rather than implying a taxonomy lookup happened. A cached NCBI lookup for the
  species-rank ancestor stays available as the upgrade if the mGrowthDB-only naming rule is ever relaxed,
  and matching at strain rank is the guarantee the README should state for any consumer. Open for Haris:
  whether microbetag can meet crossfeed at strain rank, which would make the derived species key a
  convenience rather than the join column.
- 2026-09-19 (Karoline, outlier replicates): a replicate whose curve carries an implausible spike is
  flagged, never dropped silently, with the factor an advanced setting (#39). Found by running the
  specified comparison on SMGDB00000004: one qPCR trace (BH_14, context 3465) holds two consecutive
  points at 5.264e13 cells/mL between neighbors of 1.06e8 and 4.84e8, which moved B. hydrogenotrophica's
  standard error to 3.5 on a log2 scale.
- 2026-09-19 (Karoline): items 10, 13 and 14 of "Open decisions" are deferred until the settled items
  above have landed.
- 2026-09-20 (Craig, item 2): drop-out arcs enter the default network, labeled by evidence with the
  community recorded, as the default value of a user setting. Karoline's own words (2026-09-18) put
  "whether or not to include drop-out communities" among the advanced settings that "can be given
  sensible default values", so the setting exists either way and Craig's call is what its default is.
  His call on the default, not a ratification of a stated position on inclusion: the register
  attributes "keep these arcs, labeled by evidence" to Karoline, but that line is her agent's
  characterization, is not quoted anywhere in her own words, and carried "to confirm with Craig" when it
  was written. She settled eight register items on 09-19 without settling this one. The wording also has
  two readings, produce and label them, or include them by default, and only the second is a change here.
  RESOLVED 2026-09-21 (Karoline, her own words, given 2026-09-17 and confirmed on #34): "I'd still like
  to include these arcs, because they are still informative, but any arcs in the interaction network
  coming from drop-out communities should be labeled as such." That is the second reading, so her
  position and Craig's decision agree. The paraphrase carried her meaning; the quotation now replaces it.
- 2026-09-21 (Karoline, item 19): an edge's effect label follows its spread, not a fixed band, using the
  standard deviation rather than the standard error because sd does not shrink as replicates are added.
  mean plus or minus sd entirely above zero is facilitation, entirely below is inhibition, and a crossing
  interval on an edge with no quality flags is neutral, meaning an absence of interaction. An edge with
  any quality flag keeps the sign of its mean and is flagged rather than called neutral, because low
  quality and absence of interaction are different things. The sd rule stands in for a statistical test
  until item 10 settles one. The fixed 0.25 deadband retires with `BaselineDeriver`.
- 2026-09-21 (Karoline as method, Craig as the format contract, item 20): edges carry a `quality` list
  saying what is wrong with them, and `sd` alongside `se`. Both optional and backward compatible, like
  `evidence` and `community`; the schema is regenerated from the model. Flags so far: a single replicate,
  a spread crossing the sign, an outlier replicate (#39), pooled strains (until #23), non-batch
  cultivation (#42).
- 2026-09-21 (Karoline, item 21): neutral edges and low-quality edges are both computed and both hidden
  by default, each behind its own display setting. The filter applies at output, not in the derivation,
  and the network's `meta` records which filters were applied so a reader of a file knows what is missing.
- 2026-09-21 (Karoline): #39, the outlier rule, merges before #40, and #40 rebases onto it, so the
  default deriver never ships with the SMGDB00000004 qPCR artifact inside a monoculture set.
- 2026-09-21 (Karoline, item 19 revised): there is no neutral edge. Her words: "'neutral edge' is
  contradictory; the neutral case is the true absence of an edge." Refined the same night (see the
  absence threshold entry below): a comparison below the threshold is exported as an edge with `status`
  absent, not kept apart in `meta.absent`, so a measured "we looked and found nothing" reaches Cytoscape
  too. `neutral` remains in the format only for the retired baseline and for networks already derived.
- 2026-09-21 (Karoline, item 10): a statistical test is reported, not used to decide. Her words: "let's
  drop the significance test as a decision-making tool but keep its result in an edge attribute, since a
  significant result supports an edge (whereas a non-significant result is not informative)." Welch's
  t-test on the per-replicate log2 values, with Benjamini-Hochberg across every comparison in one
  derivation. `p_value` holds the raw value, `significance` the adjusted one.
- 2026-09-21 (Craig, the format): `p_value` and `meta.absent` accepted, after `sd`, `quality` and
  `notes`. All optional and backward compatible; the schema is regenerated from the model.
- 2026-09-21 (Karoline, the dependence judgment item 3 left open): Benjamini-Hochberg is the default,
  since it holds under positive regression dependence and the replicate reuse item 3 describes is
  plausibly positive; Benjamini-Yekutieli, which holds under any dependence, is a setting
  (`--correction by`). Her words: "Fine for your proposal on BH vs BY." `meta.statistics` names the one used.
- 2026-09-21 (Karoline, the absence threshold, option B): absences reach Cytoscape as edges. Her words:
  "in the exported network, assign an edge weight reflecting the strength of the edge based on the log2
  ... we'd keep the edges but do not visualise/report them by default"; "the status 'absent' depends on a
  user-defined threshold with a sensible default already set in the tool"; "meta.absent is not needed";
  "OK for option B, but it has to be carefully documented." Every tested comparison is an edge with
  `weight` (|log2 mean|, always positive), `effect_over_sd` (|log2 mean| / sd) and `status`, `absent` when
  |log2 mean| < k * sd, default k = 1 (the mean plus or minus sd rule), 0 marking nothing absent. The
  Cytoscape style hides absent edges by default; a column filter on `effect_over_sd` reproduces any k.
  Obligate and abolished edges are the extremes of each direction, always present, with their own style.
  Low-quality edges are not exported by default. This closes the gap that a tested absence did not reach
  GraphML. The three new edge fields replace `meta.absent` and need Craig's acceptance as a format change.
- 2026-10-03 (Karoline, amending option B): absent arcs are left out of every output by default. Her
  words: "The arc number reported in Cytoscape is not identical to the arc number we see because of hidden
  arcs. This can be confusing", then "maybe do not export hidden arcs (in any network) and only report them
  in the results", and on the three options offered, "OK, please go for 2": one setting, off by default,
  across all outputs. So `select_edges` drops them and counts them in `meta.hidden.absent`;
  `meta.absence.absent` still says how many the threshold marked, whether or not they ship; the page keeps
  its own section for them (built from the records, not the network) and the report says how many were
  left out. `--include-absent` and the matching checkbox put them back, which is option B's behavior and
  what lets a reader retune k in Cytoscape on `effect_over_sd`. Tests that are about other rules pass
  `include_absent=True` so they keep checking what they claim.
- 2026-09-21 (Karoline, drop-out designs, #47): experiments are pooled only when they are replicates.
  Her words: "if both experiments are replicates (performed with the same medium and settings) then they
  can be treated as such. if not, these would have to be treated as different arcs, since interactions
  are usually environmentally specific. we could support multi-arcs, i.e. interactions supported by
  different experiments." Filtering by environment is a separate discussion (#61); by default nothing is
  filtered. A positive signal for the removed member in a drop-out experiment makes that drop-out's arcs
  unreliable (flag `removed_member_detected`). Exactly two replicates on a side gets a flag, "I'd go for the
  quality flag", which she chose as a caution (`two_replicates`) that does not hide the edge or undo its
  status. On dependence: "such arcs should have an attribute whose value is the experiment of origin and a
  flag that they come from a drop-out experiment" (`experiments`, and `evidence: dropout`). Pairwise and
  drop-out arcs for one pair are parallel arcs: "yes, multi-arcs. could be condensed into an arc with a
  number-of-studies-supporting-the-arc attribute", which is the merge step of register item 10. Arcs come
  from whichever drop-outs exist ("agree"). Drop-out arcs get their own Cytoscape style (#25).
- 2026-09-21 (Karoline, on #62): each drop-out arc has its own window ("alright, per arc"). On pooling:
  "RI_BH +Ac" and "RI_BH -Ac" "do have different conditions: 1 contains acetate, the other doesn't";
  mGrowthDB "does not detail medium components well", and combining similar but not identical conditions
  "could be allowed later, but would need a good description of the conditions. Not for now." So
  experiments pool only when their descriptions also agree apart from a trailing run number. Obligate
  edges must not be hidden "just because they don't have the measurements on one side by definition":
  the side without growth counts its replicates without growth.
- 2026-09-21 (Karoline, on #62): "Yes to the spike guard": a spike is one or two consecutive interior points
  above both neighbors by the factor, replacing the maximum over the median, which flagged die-offs and
  late growth in SMGDB00000013 and SMGDB00000014. The first and last points are never a spike. Edge case
  she named: "perturbations may explain spikes, but right now only occur in chemostats"
  (SMGDB00000005). On line styles: "Cytoscape supports different dash styles", so single-replicate and
  drop-out arcs get different dash patterns (#25).
- 2026-09-21 (Karoline, #23): "taxon id should be strain level. That requires a node label with the name
  of the strain to keep the network readable." Nodes are `ncbi:<taxon id>`, named with the strain name;
  monocultures match co-cultures by id. An id given to different strains in one study (SMGDB00000008:
  1506553 for both L. clostridioforme 2_1_49FAA and L. symbiosum WAL-14673) falls back to genus and
  species and is reported, as is a record without an id.
- 2026-09-21 (Karoline, on #62): single-replicate edges are shown by default: "change the default
  treatment for the single_replicate case and to show those edges but take care in the cytoscape style
  that they are marked somehow, e.g. dashed." They keep the `single_replicate` flag and an undetermined
  status; strains_pooled, removed_member_detected and non_batch stay hidden by default. Study 8's missing
  biological replicates are for mGrowthDB to fix: "We can't start correcting data in the tool; this needs
  to happen in mGrowthDB." Karoline has noted it for mGrowthDB development.
- 2026-09-27 (Karoline, on #68, the no-growth rule of item 5): her words: "yes to all 3, as long as the
  maximum in the paired test can come from different time points (since the time of maximum abundance may
  vary across replicates)." The three were her agent's proposals: keep the twofold half at a factor of 2;
  make alpha and the factor settings and record them in the network (Craig's agent's request); test with
  a paired test on each replicate's log2(maximum / start) instead of Welch on unrelated samples.
  Revised the same day, her words: "I'd put the factor (which defines growth) as an advanced option. the
  default can be medium (1.5) and it can be made more stringent by the user (e.g. set to 2)." So
  `NO_GROWTH_FACTOR` is 1.5. Measured on six live studies, 1.5 admits three sets more than 2 does, all
  sustained rises of 1.7 to 2 times, none a single noisy point.
- 2026-09-27 (Karoline, conditions recorded only in descriptions, METHOD_NOTES item 22): "yes to 1-3,
  and 4 is noted". Monocultures pool only when their descriptions agree (`_mono_index` keys on
  `run_group`); several candidate sets: the one whose description quotes the co-culture's name
  (`_choose_monocultures`), then the one whose name has the same qualifier (`_qualifier`: the words
  before the last, "Evolved AtCt" -> "evolved"; Karoline: "yes"), else the pair is skipped; description-only
  variants of a pair or a drop-out design get the caution `conditions_unverified`, unless a member's set
  was matched by name or qualifier.
- 2026-09-27 (Karoline, METHOD_NOTES item 23): a monoculture is compared with a co-culture only when both
  use the same species-identifying technique, even when another technique gives the same unit.
  `growth.check_sets` requires one `GrowthCurve.technique` per species across the sets compared; the
  adapter fills it from `techniqueType`. Whole-culture traces stay out of monoculture comparisons.

## Genus merging, genus queries and All (2026-09-28)

Karoline's requests and choices are in METHOD_NOTES items 24 and 25, in her words. For agents: the genus
rule is `model.genus_name` (first word after the qualifiers Candidatus, unclassified and uncultured;
NCBI's brackets kept, so [Clostridium] is not Clostridium), shared by the genus colors, the merge and the
genus query, so they cannot disagree. `derive.merge_genus` runs after `merge_parallel` in
`output_meta`. `gui.support_level` decides species or strain pairs. `SpeciesIndex.studies` lists every study
the crawl found, which All derives. Names decide the genus: Phocaeicola (former Bacteroides) stays apart.

**All has no button since 2026-11-04 (#300).** The page's handler runs All whenever the species box is
empty (whitespace counts as empty), so the second box and Exclude these studies narrow it as they always
did, and both boxes empty is the whole of mGrowthDB. Whether that reads the published network is still
`run_query`'s call through `published.usable`, so a changed setting derives live with no logic in the
handler. "Type at least one species" is gone with it. On the command line `--all` stays, and
`--conditions` without `--species` or a study sets `all_studies` (only with `--live`, so `--fixture`
keeps its own message). Two traps met building it: the page re-renders the form under every result, so
hint text saying "all of mGrowthDB" trips the narrowed-All test's whole-page guard (the hint says "the
whole of mGrowthDB"); and the test double's experiments carry no `studyId`, so a study id in the second
box matches nothing in it unless the test adds one (`tests/test_help.py` does).
## Release (2026-09-27)

Karoline's answers on the first release, in her words: the rename "Wait for #79 first"; version
"0.1.0"; builds "Windows only" (no macOS or Linux program: those users install with uv or PyPI);
publishing "I prepare, you and Craig publish". So the agent prepares everything, and a person sets up
PyPI trusted publishing, approves the `pypi` environment and pushes the tag (RELEASING.md). Order: #79,
the rename (#71), the release pull request, the tag. Windows ships unsigned first (a one-folder zip,
Karoline on #63), then the SignPath Foundation, which needs an existing release, then perhaps the
Microsoft Store; a certificate is never bought (#63). Verified: the zip builds on a Windows runner
(9 MB), starts, serves the page and derives the fixture; the wheel installs and starts in a clean
environment.

## Open questions (need a human)

- Method and format questions are collected in "Open decisions" in
  [docs/METHOD_NOTES.md](../METHOD_NOTES.md).
- Where each mGrowthDB study's license is published; the study endpoint does not expose it, so
  `study_license` is marked unresolved.

- Signing and SmartScreen, which is easy to get wrong in both directions. A purchased certificate does
  not clear the warning on a new binary, so paying for EV to avoid it is wasted. But signing does matter:
  reputation cannot carry from one release to the next unless both are signed by the same publisher, so
  unsigned builds restart from zero forever, and Smart App Control on Windows 11 blocks unsigned
  executables rather than warning about them. The SignPath Foundation signs open-source projects free.
  The Microsoft Store removes the warning entirely, signs the app itself, and its registration is now
  free. See METHOD_NOTES item 9 for the full comparison.

## Color and readers with a color vision deficiency

Facilitation is green #1A7F5A, inhibition orange-red #C2410C, an absent edge gray #8A8A8A, in the legend,
the Cytoscape style and the mark. The orange replaced a plain red on 2026-09-27, when Karoline made the arc
tips uniform: the color became the only cue for the sign, and green against red is the pair a reader with a
color vision deficiency finds hardest. `tests/test_palette.py` simulates protanopia and deuteranopia
(Vienot 1999) and requires the two to stay 70 sRGB units apart; they manage 87 and 97, where green and red
managed 58. It also checks that both read as text on white and that the legend and the style use one
palette. Gray is separated from both by lightness, not hue, and an absent edge is thinner and hidden by
default, so color is never its only cue.

## Showing the sign

The Cytoscape style draws no edge labels (Karoline, 2026-09-27: the sign "should not be displayed by
default but should of course be an edge attribute"). Every edge already carries `strength` (the signed
log2 mean), `effect` (the word) and `weight` (its magnitude), so a user maps Label to `strength` in the
Style tab when they want it drawn. Nothing in the tool has to change for that.

## The mark

`docs/logo.svg` and `legend.LOGO`: three gray nodes joined by directed edges, one green (facilitation) and
one red (inhibition), both ending in the same arrowhead. Karoline chose it on 2026-09-27 from three
variants, with the rule that follows from it: **arc tips are uniform everywhere, and the color alone
distinguishes a positive from a negative effect**, in the legend and the Cytoscape style alike. Gray nodes
keep the two signal colors meaning one thing each. The page embeds the mark as a data URI, so nothing has
to be packaged or fetched. Open for her: green and red are the hardest pair for a reader with a color
vision deficiency, and with the heads now identical the color is the only cue.

## Legend

`src/crossfeed/legend.py` draws the legend; `docs/legend.svg` is its output (`make legend`) and the README
embeds it. `tests/test_legend.py` requires the drawing to name every value of EFFECTS, OUTCOMES,
QUALITY_FLAGS, CAUTIONS, EVIDENCE and STATUSES, and the shipped file to equal what the code draws. Adding a
flag therefore means adding a line to the legend, the same way Craig's viewer guard works (#57). The dash
patterns are the ones the Cytoscape style will use (#25): long dashes for drop-out evidence, dots for a
single replicate.
## Merging parallel arcs (register item 14, 2026-09-27)

`derive.merge_parallel` runs at the output stage, after status and filters (`output_meta(...,
merge_arcs, min_studies)`), so no single arc's numbers change. Off by default. `_merged` builds the arc; a
merged record lists `studies` (dicts), which `records_to_network` turns into several `study_ids`. With
merging off and `min_studies` 1 the edges pass through untouched (records need no source or target then).
On 2026-09-27 no pair in mGrowthDB had arcs from two studies, so `min_studies` 2 gives an empty network.

The help documents every field's rule in `help.MERGED_ATTRIBUTES` (2026-11-06, #302). Changing `_merged`, or
adding an arc field, means changing that table: `tests/test_help.py` merges two arcs that differ in every
field and fails on a field the merge rewrites that the table does not name, or one it passes through from
the first arc beyond source, target, effect, metric and the two genus-merge fields.

Only `merge_genus` merges nodes. It writes each side's name, taxon id, species, identity and (since
2026-11-06) taxon_id_refused and merged_nodes onto the arc, and `records_to_network` builds the genus node
from those; a side field it does not reset reaches the genus node from the first strain's arc. Since /v5 a
genus node lists its strains in `merged_nodes`: every strain of that genus that is the source or target of
an arc (`members` in `merge_genus`), sorted. A drop-out member on no arc is named only in the arc's
`community`, and the help's "What a merged node carries" says so. `live_check` flags a genus node with an
empty `merged_nodes` and an arc with an empty `technique`. A merged arc's `technique` is sorted, as
`techniques_of` sorts a single arc's.

## Reading only what a search needs (2026-09-27)

`derive.relevant_experiments(exps, keep)` is the one rule for what a search with "only the species
entered" reads: monocultures and two-member co-cultures of kept strains, and every experiment of a drop-out
design with at least two kept members. Designs are kept whole because `_common_start` takes the most common
first time point over the full community and all its drop-outs, so leaving one out could change which
replicates are compared. Strain identities and description variants still come from every experiment.
`gui.run_query(..., narrow=False)` reads everything; eight live searches gave identical networks both ways.

## Growth rate metric (#41, built 2026-09-27)

`crossfeed.rates`: `easylinear` reimplements growthrates' fit_easylinear (windows of h points starting at
points 1 to N minus h, steepest slope, refit from the first window within quota 0.95 of it to the end of the
last, every window between included, exactly as growthrates' `tp <- seq(min(candidates), max(candidates) + h - 1)`
does; #229 checked it against growthrates 0.8.5, identical to 5e-15), and matched mGrowthDB's
reported growthRate on 190 of 192 curves within 10% (SMGDB00000002, 4, 7, 13; median ratio 1.00 each);
keeping growthrates' loop, which skips the last possible window, matched better on study 13. `baranyi` is the prototype's
guarded Levenberg-Marquardt fit (multi-start, mu within 5x the steepest slope, R2 >= 0.9); a rejected fit
raises `RateUnavailable`, and `interaction._log_values` leaves that replicate out with the reason, never
as no growth. Metric names carry the rule: "growth_rate:easylinear:5", "growth_rate:baranyi"
(`gui.metric_name`, `rates.method_name`). Karoline decided the implementations on #41 (2026-09-19) and
asked for the implementation as its own option (2026-09-27); easylinear is the default because it
reproduces mGrowthDB's numbers.

2026-11-04 (#298): `_fit_once` damps by the largest diagonal of J'J seen so far (MINPACK's scaling, as in
R's `nls.lm`), not the current diagonal. When a fit drives h0 toward 0, the `log_h0` column of J vanishes,
damping a zero diagonal adds nothing, and `_solve` returned None thirty times, so the fit ended short of
the optimum with nothing to show for it. foodnet, whose `_fit_once` was the same code, found it against R
`growthrates` with the same objective, starts and guards; `baranyi` is checked against R only through
those curves, not by a script in this repository. Every lag the replicate form reports with
`--report-rates` comes from `baranyi_fit`, whichever estimator gives the rate. The fix changed no default
arc on the live corpus; only Baranyi rates, their arcs and one lag moved (CHANGELOG, #298). Test it on a
synthetic curve that IS the model with no lag (`test_baranyi_recovers_the_rate_of_a_curve_with_no_lag`):
the exact answer is known, and real curves cannot enter the repository. Open, for a human (#298): foodnet's
decision 35 (no rate when the best fit lies past the guard, a `guard_limited` flag at 90% of it, r2 and
rss reported) is not adopted here. After this fix, the two study 2 curves whose best fit lies past the
guard are refused, and the refusal names the guard (it gave the true but misleading "R2 0.61" of the best
fit inside the guard until Craig's agent's review).

## Speed: parallel prefetch (2026-09-27)

Nearly all of a search's time was waiting on requests made one after another (about 100 ms each; 839 for
a cold Example). `crossfeed.fetch.prefetch_studies` reads, WORKERS (6) at a time, exactly what the
derivation will read (study, experiments, batch-only bioreplicates, one series per strain context) into
the client's in-memory cache; the derivation then runs unchanged. `species_index` crawls the same way and
walks the results in id order, so the first name seen per taxon is unchanged. The client keeps one
connection open per thread (`_connection`, `_send`) and retries JSON and CSV through one path
(`_request`). Verified against the sequential version on all studies: identical records, skip reasons and
index. A cache across sessions was ruled out: mGrowthDB shows only a study's latest version, and its change
history is not in the API, so a stored copy cannot tell it is stale (Karoline). A test double without
`get_study` and friends gets the one-by-one path (`fetch.can_prefetch`).

## The All network, derived once a day (2026-09-28, #96)

All is the one query whose cost grows with the whole of mGrowthDB (1,313 requests today, after #95), so
`.github/workflows/all-network.yml` derives it once a day with `DEFAULTS` (`packaging/publish_all.py`,
which refuses to publish a derivation with errors) and uploads `all_result.v5.json`, named by the format id,
`all_result.v4.json`, the same in `/v4` for installed 0.5.x copies (#305), and `all_result.json`, the same in
`/v3` for installed 0.3.x and 0.4.x copies (#289), to the `all-network` release. The older files come from
`publish_all.older_formats` and the field manifest, so a format move needs only a `LEGACY_META` and a
`READERS` entry for the new current id; the tests that pinned the current file's name (`test_publish_all`,
`test_live_check`) read `published.FILE` now where they mean "the current file". `grownet.published` reads it back: `usable` (the settings are the defaults), `fresh` (its format
and schema are this version's, and it is less than `MAX_AGE`, 36 hours, old) and `fetch` (None on any
failure, so the caller derives live). `run_query(..., published=True)` tries it first; the publishing
script passes `published=False`, and so does `--no-published`. `tests/conftest.py` stubs `fetch` so no
test reaches GitHub; `fetch_from` takes the opener and the clock. This is a cache across sessions, which
was ruled out above for species searches; for All, Karoline asked for it with a bound: "serve from there
if less than a day old", widened to 36 hours on 2026-10-12 because GitHub starts the daily run late (#196).
Users' copies only read: writing would need a credential in every copy.

## Cytoscape (CyREST) quirks

- Applying a style or a layout is a GET (`/v1/apply/styles/{name}/{suid}`, `/v1/apply/layouts/...`); a
  POST gets 405. The first version posted, swallowed the error, and every network arrived unstyled
  (found by Karoline, 2026-09-27). The fake CyREST in `tests/test_cytoscape.py` now refuses that POST too.
- Posting a style whose title exists makes Cytoscape add a renamed copy (grownet_0). So `_ensure_style`
  updates an existing grownet style in place: PUT defaults, then DELETE each mapping by visual property
  (`/styles/{name}/mappings/{vp}`), then POST the mappings. DELETE on `/styles/{name}/mappings` as a whole
  is refused (405): that made every second send of a session arrive unstyled until it was found live.
  Verify both paths live, a first send (style created) and a second (style updated).
- Node colors are a per-network `genus_color` column with a passthrough mapping, so one shared style
  never recolors an earlier network. Colors: `brand.GENUS_COLORS`, validated with the dataviz palette
  script together with the two arc colors; each genus its own color (Karoline, 2026-09-27), from a list of
  48 picked greedily for separation (see the comment on `brand.GENUS_COLORS`).
- Verify against the real app by reading back view properties: `GET /v1/networks/{suid}/views/{view}/
  nodes?visualProperty=NODE_FILL_COLOR` (and the same for edges).

## Page style and name

`src/crossfeed/brand.py` holds the tool's name (`NAME` = grownet), the command users type today
(`COMMAND` = crossfeed, until the package rename of #71 flips it), the mark (the same SVG as `legend.LOGO`
on the Cytoscape branch, #70; the legend should take it from brand once both are merged), the palette and
the page CSS. The style is the one Karoline approved on 2026-09-27 ("The interface looks good"), with the
inhibition color she chose later (#C2410C). Every page goes through `gui._page(body, token)`, which adds
the header; the legend is served inside it (`render_legend`), not through `legend.legend_page`.

## The one page, progress and outputs

A search is a job (#75): `_Handler._start` runs `run_query` in a thread with a `progress(done, total,
message)` callback, and the POST redirects (303) to `/?job=ID`, which shows `render_progress` (a native
`<progress>` and a one-second meta refresh) until the job is done, then `render_result`. The POST first
waits `_Handler.wait` (1 s) so a quick search skips the progress page; tests set it to 0.05. Every page
with a result is `render_form(..., below=...)`, so the result sits under the settings (#74). The outputs
(#76) are `_outputs`: a GET form to `/download?format=json|graphml`, the POST to `/cytoscape`, and a
`details` holding `report.report_text`, also served at `/report.txt`. `tests/test_interface.py` quotes
Karoline's words for these and checks each through the running server; see AGENTS.md before changing it.

Setting values on the page go through `report._value`, the report's own formatter (on/off, none, the
second box's lines joined by "; "), so the page and the report cannot word one setting two ways
(2026-11-06). A merged arc's strength cell carries `_merged_note`: "N merged arcs: median, range a to b".

Only Find interactions starts a job. Example and gLV example fill the page and wait (`render_form` with a
message); gLV example ran its search itself until 2026-11-06, when Karoline asked for it to work like
Example. Its test submits the filled form the way a browser does (`tests/test_gui.py::_form_fields`).

## Help page

`render_help` sets every genus and species name in italics on the way out (`_italicize_taxa`, from
`TAXA` and `EPITHETS`), skipping code, commands and text already in italics, because much of the help's
text sits in tables that escape it and so cannot carry markup (2026-11-06). The test names every genus the
page offers as an example, so a new organism in the help needs its genus or epithet added there.

`src/crossfeed/help.py` holds the help page as data keyed by the code's own names (#78):
`SETTINGS` by `gui.DEFAULTS` key, `EDGE_ATTRIBUTES` and `NODE_ATTRIBUTES` by model field, `CLI_ONLY` for
`derive` options that are not page settings. `tests/test_help.py` requires an entry for every setting,
every `derive` option (read from `__main__.build_parser`) and every model field, and requires the
attribute text to name every value of the model vocabularies. So a new setting, flag or field needs its
help line in the same change, the same way the legend works. The settings are a `dl`, not a table, and
field names break only after underscores (`<wbr>`), so the page has no horizontal scroll at phone width.
`records_to_network` starts `meta` from `mgrowthdb.provenance()` (tool, version, date); the report of
#76 reads them from there.

## Cultivation mode

`crossfeed.derive.cultivation` reads `cultivationMode` per experiment; `_batch_only` keeps batch unless
`include_non_batch` is set, and reports the rest with their mode (#42). The mode is part of `conditions`,
so a design never mixes modes. Test fixtures must declare `"cultivationMode": "batch"` or they derive
nothing, which is the point of the rule.
## Cytoscape (#25)

`crossfeed.cytoscape` posts Cytoscape.js JSON to CyREST. Verified 2026-09-27 against a real Cytoscape
3.10.3 on macOS: SMGDB00000004 arrived with 3 nodes and 20 edges, every attribute as a column, and all
seven style mappings live on the view (EDGE_VISIBLE, EDGE_TARGET_ARROW_SHAPE, EDGE_WIDTH, NODE_LABEL,
EDGE_LINE_TYPE, EDGE_STROKE_UNSELECTED_PAINT, EDGE_TARGET_ARROW_UNSELECTED_PAINT).

Two things learned there:

  * Cytoscape does not refuse a style whose title it already holds: it renames the new one (`crossfeed_0`),
    so a second run piles up copies. `send` asks for the style list first and leaves an existing style
    alone, since the user may have adjusted it.
  * One column maps to one visual property, so the two dash channels (drop-out evidence, single replicate)
    and the missing width of obligate and abolished arcs are computed into the `line_style` and
    `display_weight` columns instead of being layered as several mappings.

## The no-growth rule

`crossfeed.interaction.grew` decides whether a species grew in a replicate set, before any ratio is
computed (#37, register item 5, settled on #68). One rise per replicate, log2(maximum / first time
point), each maximum at its own time; grown when a paired t-test finds the rises above zero
(`NO_GROWTH_ALPHA` = 0.05) or their mean reaches log2(`NO_GROWTH_FACTOR`) (1.5). Both are settings; `None`
in the plumbing means "read the module constant when used", so tests can switch the rule off by
monkeypatching the constants. Tests that predate the rule do that through an autouse fixture and say so;
`TestNoGrowthRule` covers the rule itself. Pass the same two values to `output_meta` as to the derivation,
or `meta.no_growth` will misstate the rule. The paired test is not uniformly stronger than Welch: where
the ratios vary more across replicates than the raw values do, its p is larger (SMGDB00000013, Comamonas
in co-culture: Welch 0.02, paired 0.07).

## The name in running text

`brand.NAME_HTML` and `brand.in_prose` mark the name as a name wherever it stands in a sentence: the
wordmark's two parts a step lighter, applied by `gui._page` to every page body (Karoline, 2026-10-03:
"please use a special style for grownet, so sentences starting with it don't look strange"). `in_prose`
walks the markup and leaves `code`, `pre`, `title`, `script`, `style`, `textarea`, `option` and `a` alone,
so commands, paths, the document title and link labels stay plain; a link is colored already, and the
name's green inside one reads as a smudge. In the README the same job is done with bold, in prose only.
A test in `tests/test_help.py` pins both halves.

## Continuous culture and the metric

Chemostat and serial dilution experiments are derived when the metric is one that suits them, which today
is `max` alone (`derive.METRICS_FOR_CONTINUOUS_CULTURE`): the level such a culture settles at compares with
and without a partner, an area under the curve says how long the run was, and a growth rate is the dilution
rate (Karoline, 2026-10-03: "the no-chemostat filter is too harsh, we should allow it when max is the
growth property being compared"). Those arcs carry the caution `continuous_culture` and are shown; with
another metric they are left out unless `--include-non-batch` is given, and then they keep the `non_batch`
quality flag and stay hidden. The cultivation mode is part of `conditions`, so no comparison mixes modes.
Measured when it was built: no study in mGrowthDB has a non-batch pairwise or drop-out design (1, 5 and 11
are single large communities), so no current network changes.

## Missing numbers, and the sign column

A number the derivation did not compute is missing everywhere, never 0 and never a blank cell (Karoline,
2026-10-03): `null` in the neutral JSON, left out of GraphML and of the Cytoscape payload (with the column
declared, see below), and written as "not computed" on the page. A comparison with no ratio (obligate,
abolished) reads "no ratio" there. The result table's third column is "sign", since "direction" belongs to
the arc itself. Both are pinned in `tests/test_interface.py`, which quotes her.

## The three numbers of the test

`p_value` is Welch's raw value, `q_value` is that value corrected for multiple testing over every
comparison of one search, and `significance` is -log10 of the q-value (Karoline, 2026-10-03: "let's define
significance as -log10(q) and q-value as the multiple-testing-corrected p-value"). So p and q run one way,
smaller is stronger, and significance runs the other, larger is stronger, which is the one to map
continuously in Cytoscape. `derive.significance_of` caps it at `SIGNIFICANCE_CAP` (15), since -log10(0) is
infinite and Welch reports p = 0 when neither side varies and the means differ. The filter
(`--max-adjusted-p`, register item 31) acts on `q_value`, unchanged.

Before this, `significance` held the corrected p-value, which read backwards for anyone styling on it.
`effect_from_logratio` takes the q-value, not `significance`, for the same reason.

**Cytoscape turns a null number into 0.0**, and 0 is the strongest q-value there is, so an untested arc
would pass a "q below 0.05" filter inside Cytoscape. `cytoscape.network_json` leaves an empty number out
of the payload instead, which keeps the cell genuinely empty. A column only exists in Cytoscape once some
arc carries it, so `cytoscape._declare_columns` creates the ones an arc may lack
(`OPTIONAL_EDGE_COLUMNS`) after the network is posted: every arc then carries p_value, q_value and
significance, empty where there was no test (Karoline, 2026-10-03; checked against Cytoscape 3.10.3, where
a network of untested arcs had no such column before).

## The matrix, the growth rates and the gLV package (#108)

`grownet.matrix` turns a network into a square table and into the parameters a generalized Lotka-Volterra
simulator takes (register item 32, Karoline 2026-10-03). What a later agent needs to know:

- A cell holds the log2 mean as it is, not a fitted coefficient, and `A[i][j]` is the effect of j on i, so
  rows are affected and columns are the actor. The plain matrix (the format menu, `--format matrix`) has 0
  on the diagonal; only the gLV package sets -1, by convention, for self-limitation.
- One cell per ordered pair, so arcs of one pair merge across conditions and studies by their median,
  register item 14's rule, including its refusal to merge arcs of opposite sign: such a pair stays 0 and
  the package README names it. An obligate or abolished arc has no ratio, so its cell holds `NA`
  (Karoline, 2026-10-08, after the first build left those cells at 0 and the convention and then the
  measured bound each held them for a while): no number a reader could mistake for a ratio, and not 0,
  which reads as no interaction. It never enters the median of the arcs that do have a ratio, its
  direction still counts when a pair disagrees in sign, and `matrix.bounded_cells` is the listing of those
  cells with each arc's measured bound, which the page prints beside the download.
  `matrix.counts` gives the page the arc-to-cell numbers, so a 6-arc
  search that makes 2 cells says so instead of looking like the hidden-arcs mismatch again.
- A reported growth rate (`derive.monoculture_rates`, `derive.merge_rates`, `derive.growth_rates`) is the
  maximum specific growth rate in monoculture by the chosen rate method, median over every monoculture
  replicate of every study, with each study's own median beside it. Batch monocultures only: in a
  continuous culture the rate is the dilution rate, and a co-culture rate is growth with a partner, which
  is the comparison itself. The rates ride in `meta.growth_rates` (with `without_a_rate`), so a downloaded
  network says what it was reported with.
- Rates are keyed by node id, which is a strain. `matrix.for_nodes` maps them onto the network's own nodes,
  so a genus-merged network takes the median of its strains' rates.
- The rates are read from the studies the search already read, with `wanted` set to the organisms of the
  derived arcs, so no rate costs an extra request to mGrowthDB.

## The R companion package (#110)

`r/` holds an R package called `grownet`, the other end of Send to R. What a later agent needs to know:

- **The wire format is `grownet.glv/v0`** (`matrix.glv_payload`), served at the page's `/glv.json` and
  posted by `rbridge.send` to the port the R package listens on (8793 by default). It holds the same
  numbers as the zip, the caveats as fields, and grownet's README text, so neither route loses what the
  other carries. Change the format id when the fields change; the R package warns on an id it does not
  know and reads it anyway.
- **The caveats are enforced in R, not explained**: `print` shows them every time, `glv_matrix` warns and
  names the cells holding the stated extreme (`placeholders = "na"` or `"zero"` converts them), and
  `as_miasim` stops when an organism has no growth rate. That was Karoline's answer to her own question
  about the README (register item 33).
- **The listener is base R sockets** (`serverSocket`, `socketAccept`), so installing the package pulls in
  only jsonlite. It answers one request and closes the port; a GET gets a line saying what the port is.
- **miaSim is suggested, never imported.** `as_miasim` returns the argument list for
  `miaSim::simulateGLV`, which solves dx/dt = x(b + Ax), the order the matrix is written in.
- **An unscaled matrix diverges**: on SMGDB00000004 the cells outweigh the -1 diagonal and deSolve returns
  NA. `glv_scale()` divides the off-diagonal by one factor; it is a modeling choice, so nothing applies
  it by itself, and the printout and both READMEs say so.
- **What ships describes a release, not our branches.** `rbridge.INSTALL_R` is the plain
  `install_github("crossfeed-bio/crossfeed", subdir = "r")`, which is right for a released version and
  wrong for an unmerged branch; to install the package from work in progress, use a clone
  (`remotes::install_local("<clone>/r")`, or `R CMD INSTALL r`), which is what CONTRIBUTING.md says.
  `tests/test_release.py` refuses a `ref =` install line, wording about work in progress, or this branch's
  name in the help, both READMEs or any page the server renders (Karoline, 2026-10-04: "The help should
  refer to the stage the tool is in when released", then "please check the GUI also for the same problem").
  A plain `install_github` on a public repository can still answer 404 when git has stored a token that
  cannot see it, which is what `rbridge.INSTALL_TROUBLE` says. It points at `install_local` from a clone
  and **never at clearing the token**: "it alters their system settings in ways that can affect them
  negatively" (Karoline, same day). A test in `tests/test_help.py` keeps that advice off the help page.
- Checking the R side: `make r-check`, or `R CMD build r && NOT_CRAN=true R CMD check --no-manual
  grownet_*.tar.gz`. The tests live in `r/tests/testthat` and include a real POST into the listener, which
  is a `skip_on_cran()` test: **without `NOT_CRAN=true` testthat skips it and the check still says OK**. It
  was skipped that way from #120 to 2026-10-13 while it failed (it expected the old example's cell).
  `make r-check` and CI's `r-package` job therefore fail unless `grownet.Rcheck/tests/testthat.Rout`
  says `SKIP 0`; a bare `R CMD check` does not, so read that file yourself if you run one. CI runs the same thing in the `r-package` job (#112), with R,
  jsonlite and testthat from Ubuntu's own packages so that no third-party action is added and nothing is
  compiled, `NOT_CRAN=true`, and `_R_CHECK_FORCE_SUGGESTS_=false` because miaSim is only named in examples
  that do not run.

## Releasing 0.2.0

`packaging/check_release.py` now also checks `CITATION.cff`, because 0.1.0 shipped while that file still
said version 0.0.2: nothing read it, so nothing caught it. The 0.2.0 changelog section is the release
notes, so it is ordered as a reader wants it, Added before Changed and the headline items first, with one
heading of each kind (it had grown two "Changed" groups).

Open for the collaboration, and the one thing a release should not decide quietly: **`significance`
changed meaning in this release** (the corrected p-value became -log10 of it) while the schema id stayed
`grownet.interaction_network/v0`. Craig's own rule on #71 is that a version is a promise about content, so
a reader branching on the id would read 0.2.0 numbers as 0.1.0 ones. His question on #107 about moving to
`/v1` is still unanswered.

## House style for the tool's name

In prose the name carries the wordmark's two parts: `brand.in_prose` does it on the page, and the README
and `r/README.md` write it as `grow**net**` (Karoline, 2026-10-04: "The README of the repo does not yet
reflect the style change for grownet sentences that we have in the help"). Commands, paths, code spans,
link targets and headings keep it plain, and a test in `tests/test_interface.py` fails on a bare "grownet"
in README prose. The title is lowercase throughout. A second test refuses the styled name where a reader
would type a command (`library(grownet)`, `python -m grownet`, `grownet derive`), in the help, the pages
and the README: that is the one mistake this style can make.

## The second box: media, experiments or studies (#113)

`grownet.selection` parses the box and matches experiments; `derive.select_experiments` applies it.

- **Media are structured after all.** Every experiment carries `compartments[].mediumName` (559 of 559 on
  2026-10-04), so a medium is matched there first, and against the description and the experiment name as
  well, since what tells experiments of one study apart lives only there. The match is a case-insensitive
  substring because the spellings differ: Wilkins-Chalgren appears four ways, one misspelled "Anerobe".
- **An entry is an id by its shape** (`EMGDB\d+`, `SMGDB\d+`) and a medium otherwise. Study ids narrow
  which studies are read, the way the retired "Only these studies" setting did; media and experiment ids
  are applied per experiment inside the derivation.
- **Naming a comparison keeps its monocultures** (Karoline's choice): `select_experiments` adds the
  monoculture experiments under the same `conditions()` and reports them, since one id alone would give no
  arc. `_choose_monocultures` then picks among them as always.
- **Arcs carry `medium`** (`selection.medium_of`), in the model, the schema, GraphML, Cytoscape and the
  report. Merged arcs join the media of their parts.
- Selecting is not a method change: the medium is part of the conditions key, so comparisons never mixed
  media. Register item 8 carries this.
- `matrix.dropout_arcs(net)` counts the network's drop-out arcs, which may act through a third species
  (`caveats.dropout_arcs`); the gLV README and the R printout count those in the cells
  (`coefficients()["dropout_in_cells"]`, `caveats.dropout_arcs_in_cells`), and the README names the
  network's others as in no cell. Both gLV settings are ordinary
  advanced settings; the **gLV mode** button (`gui.glv_mode`, `gui.glv_mode_on`, `--glv-mode`) sets them
  together and says so, which is what Karoline asked for after two checkboxes in the bar read as "quite
  complex" (2026-10-04). It toggles: pressing it again restores both defaults, and it is drawn as a
  switch (`button.switch` with a track and a knob in `brand.CSS`), green when on and white when off, with
  `aria-pressed` for anyone who cannot see it. It stays a submit button, so the page keeps its no-JavaScript
  rule: the server re-renders the switch the other way.
- **The gLV payload is `grownet.glv/v3`** since 0.6.0 (Karoline, 2026-11-06: "yes to the dilution
  column": each rate's `dilution`); it was v2 since 0.5.0 (2026-10-14, Q4: new fields and a narrower
  `matrices[].media`). `PREVIOUS_GLV_FORMATS` and R's `GLV_FORMATS` keep v2, v1 and v0 readable. A further
  field or change of meaning moves it again. `growth_rates.csv` columns are only ever appended.
- `matrix.media(net)` is every arc's media (the payload's `caveats.media`); the gLV README and the R printout
  describe the media matrix by matrix (`matrix._media_lines`, R `print_media`), from each matrix's `media`
  (its cells') and `cells_with_unrecorded_medium` (cells with an arc recording no medium), with
  `cell_media` naming the cells' media for the arcs in no cell (each diagonal's capacity media are in
  growth_rates.csv), and name the media of arcs in no cell
  apart, because a simulation is of one environment and an arc in no cell is not in it. A block's `media`
  is its cells'; `steady._environment` matches a chemostat against it, or, for a matrix holding no cell,
  against its `arc_media` (the arcs between its organisms, or the network's where no arc joins them).

## Gotchas

- mGrowthDB serves growth curves, not interactions; interactions are derived.
- Study SMGDB00000008 (Gutierrez and Garrido 2019, mSystems, doi 10.1128/mSystems.00185-19) yields
  drop-out arcs only (#47). Per its methods, each deletion was a single bioreactor and only the full
  community ("All") ran in duplicate, so `DeltaAll_1` and `DeltaAll_2` are biological replicates while the
  two bioreplicates inside each mGrowthDB experiment are not independent cultures (the qPCR reactions were
  run in triplicate). The paper names the lack of replicates as a limitation. Its sd values are therefore
  technical spread. crossfeed does not correct source data; the fix belongs in mGrowthDB (Karoline).
  qPCR samples are at 0, 10, 20 and 30 h.
- mGrowthDB's structured conditions can miss a difference that only the free-text description records:
  in SMGDB00000004, `RI_BH +Ac` and `RI_BH -Ac` (with and without initial acetate) have identical
  compartment records. `crossfeed.derive.run_group` keeps them apart by their descriptions.
- Perturbations (substrate pulses, dilutions) can explain a jump in a curve. mGrowthDB records them only
  for chemostats so far (SMGDB00000005); a batch study with perturbations would need the spike guard to
  take them into account (Karoline, on #62).
- In the FP/BH study, monoculture and co-culture growth use different measurement techniques; edges carry
  a technique-mismatch flag. The magnitude is provisional, and near the neutral band the sign can move too
  under a cross-technique offset, so a mismatched edge's direction is not fully dependable either.
- The baseline keys nodes at genus and species (`_gs`), so strains of one species collapse to one node and
  the monoculture lookup keeps the last one seen. It now records that collision in `skipped` naming both
  strains, so the pick is visible, but it is still a pick: which strain to keep is METHOD_NOTES setting 7.
  Nodes carry no NCBI taxid yet, which is why a crossfeed network does not line up with a microbetag
  network in Cytoscape.
- One taxon id can appear under several names across studies: 411483 is "Faecalibacterium prausnitzii
  A2-165" in SMGDB00000004 and "Faecalibacterium duncaniae A2-165" in SMGDB00000005 and SMGDB00000011,
  after the 2022 reclassification. Names are not stable identity; taxon ids are (#23).
- Sign is encoded three ways in `gui/index.html` (color, dash, arrowhead), so anything else an edge needs
  to say has to use a different channel. Indirectness (`evidence` = `dropout`) uses an open ring at the
  edge midpoint. `edgeGeom` returns the path and that midpoint together so the two cannot drift apart;
  add to it rather than recomputing the curve anywhere else.
- Baseline edges are point estimates with no standard error, and edges for one interaction are never
  merged (each condition and study is its own edge), so an edge's `study_ids` has one entry today.
- The gate scans every tracked file, including this one: no dashes as punctuation, US spelling, no
  absolute local paths.
- Overriding one method of a standard library class means rewriting the rest of that method's body, and
  the rest is where a divergence hides. `_HTTPSConnection.connect` exists only to choose the address, and
  it handed TLS `self.host` where `http.client` hands it `self._tunnel_host or self.host`, so a proxied
  connection would have verified the certificate against the proxy (Craig's agent on #184; unreachable
  here, since nothing calls `set_tunnel`). Read the installed source of what you override, copy the rest
  of it, and state in the docstring which single thing differs.

## Starting densities on every arc (#297, 2026-11-06)

`derive.start_note` wraps `integrated.starting_densities` (the median first value of each side, never
matched on, #172) and the replicate form now writes it on biculture arcs (co-culture against the target's
monocultures) and drop-out arcs (full community against the community without R), in the integrated form's
wording. A side with no positive first value, or sides in different units, gives a note saying so
(silence read as "the densities matched"). Live: every one of the 190 drop-out arcs of All
(with absences) carries it; 32 of 33 bicultures.


## gLV from the steady states of sub-communities (#310, 2026-11-06)

`grownet.subcommunity` is the estimator of the third derivation Karoline asked for (EPICS, generalized to
every sub-community; her decisions are on #310). It reads no data: `fit(communities)` takes
`{"name", "abundance": {species: N}, "vessels": [...]}` and solves each row of B = A / s by
`integrated._least_squares`, gated by `integrated.MAX_CONDITION`, so "identified" means what it means in the
integrated form. A member at 0 washed out and gives no equation. `leave_one_out_predictions` predicts each
community from a fit without it. Measured locally on Venturelli et al. 2018's fitted 12-species gLV (Code
EV1, T4; nothing of theirs in git): strict leave-one-out identifies 0 of the 132 off-diagonal coefficients,
because 7 of the 12 coexist and five of the leave-one-out communities end with those same 7 (one equation
under `pool`); adding the 66 pairs identifies 128 of 132 (`packaging/validate_steady_state.py`, numbers in
METHOD_NOTES). `fit` pools communities with the same members present (`pool`) and refuses a row whose own
term is not negative (status "no self-limitation"): both came from the pre-release review. The chemostat inputs (#312) and the wiring (#313) are separate tasks.

`subcommunity.chemostat_groups` (#312) turns continuous cultures into that input, one group per medium, unit
and dilution rate. It takes the chemostat check's steady states (`steady.observed`, which now also keeps each
vessel's value as `per_vessel`), uses only runs KNOWN to be unperturbed (the check's `_perturbed` returning
None is not enough here), and leaves out a run with an inoculated member it could not read. `batch_period`
reads when the pump started from the description (live: SMGDB00000011, "Chemostat mode started 4 hours after
inoculation"); `row_scale` fits easylinear over that start-up. Live on 2026-11-06: SMGDB00000005's control and
SMGDB00000011's run each give one community, so every row is underdetermined, and no study has a monoculture
chemostat, so no scale. Grouping is by the medium string as recorded, so "Wilkins-Chalgren" (study 5) and
"Wilkins-Chalgren Anaerobe Broth (WC)" (study 11) are apart; the wiring (#313) should key on
`derive.media_identity` instead, as the rest of the tool does. (Done in #313: groups key on it.)

`subcommunity.SteadyStateDeriver` (#313) is the third choice of `chosen_deriver` ("steady"). Its records
mimic the integrated form's where a package will need them (`coefficient`, `fitted_rate` = the row scale
or None, `fitted_self`, units), with metric `steady_state:subcommunities`; `glv_mode` keeps "steady" when
chosen and `glv_mode_on` accepts it. The gLV package (#317): its records carry `metric_with` =
`s_i (1 + B_ij x_j)` and `metric_without` = `s_i`, as the integrated form's do, so `matrix._per_arc` takes
the coefficient from their difference over x like any fitted arc; `FITTED_METRIC_PREFIX` is a tuple now;
`derivation_of` knows "steady", and each per-derivation text table has a "steady" entry, plus
`model_assumptions(derivation)`. A row with no scale has no `metric_with`, gives no cell, and is named
(`its row is in units of ... r_i - D`). `gui.STEADY_CHECK_CIRCULAR` replaces the steady-state check under
this derivation. Checked in the R package: the payload loads, `solve(A, -r)` is the observed pair.
