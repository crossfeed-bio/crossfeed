# Derivation method: settings and agreed defaults

## What the gLV form assumes, and what grownet does not model

Recorded 2026-10-07 (Karoline): "let's add some caveats about the assumptions of gLV, especially the
higher-order interactions and constant interaction coefficients. In batch, the medium changes, so the
environment changes, and with it the species interactions. For study 2, we let it run for 120h with and
without mucin to see how late-stationary abundances are impacted by the partner. That is beyond the scope
for 0.3.0, but good for users to know in general."

Two assumptions belong to the generalized Lotka-Volterra form itself and are not removed by fitting it
carefully:

- **Every coefficient is constant in time.** In batch culture the medium is consumed, the pH moves and
  metabolites accumulate, so a pair that competes for a resource while it is plentiful can cross-feed on
  what is left once it is gone. The effect can change in size and in sign along the curve, and a fitted
  cell is the average over the interval it was fitted in. grownet says what that interval was:
  `fit_window_share` per arc, and the `window_partial` caution below a half.
- **Interactions are pairwise and add up.** The effect of j on i is taken to be the same whoever else is
  present. A higher-order interaction, where a third organism changes how the first two affect each other,
  has no term in the model, and every coefficient grownet fits was measured between two organisms.

**What a design can answer that a parameter cannot.** SMGDB00000002 runs *Bacteroides thetaiotaomicron*
and *Roseburia intestinalis* for 120 hours in Wilkins-Chalgren, as monocultures and as a co-culture, each
arm with and without mucin beads: six experiments, two environments, long enough to reach late stationary
phase. Comparing how the partner changes the late abundances in each environment is how one finds out
whether an interaction is stable at all. That is a question about the organisms rather than about the
parameters, and modeling a coefficient that varies with time or with the community is **out of scope**
(the scope rule of 2026-10-06: growth curves in, network out). Documenting the assumption is in scope, and
it is in the help, in the package README and in the payload's `caveats.model_assumptions`.

mGrowthDB serves growth curves, not interactions. Turning growth into a directed, condition-specific
interaction is a scientific choice, and it belongs to the collaboration (K. Faust, H. Zafeiropoulos), not
to this code.

Following Karoline's suggestion, the choices below are user-configurable settings, not one fixed method.
Each has a sensible default. A user changes any of them by selecting a `Deriver` and its options on the
command line or in the local page's advanced settings (`crossfeed gui`), which show the same settings
with the same defaults, and every network records the ones it was made with. This note records the defaults. The "Proposed default" line
under each setting is Craig's opening vote, so there is something concrete to react to. Karoline and Haris
weigh in, we settle each default together, and the settled value ships as the default.

## What the default derivation does today

**Status 2026-10-10: each form has the job it is good at.** `ReplicateDeriver` is the default and is
what produces a network; `IntegratedDeriver` is what **gLV mode** selects and is the only form that gives
a gLV coefficient. Karoline: "the default one, when we don't want to do simulations, should be the
lenient one that allows for drop-out communities... In all our discussions, I always thought that we were
comparing derivers only for the gLV mode." She also asked that each form's weakness be written down,
which is what the two paragraphs below are for. **Neither form is the stricter version of the other**,
and the register should not be read as retiring either.

**Why the 2026-10-06 decision does not settle the default.** That decision was
"my decision would also be for the integrative form since it has support in publications and is not
biased by construction. That weights heavier than low coverage on data currently in mGrowthDB. By
default, grownet should do what is 'correct' i.e. more defensible mathematically." The argument is about
the **coefficient**, and it is correct about the coefficient, which is why gLV mode uses that form. The
evidence behind it was measured in gLV mode: the comparison table below records its own command,
`derive SMGDB00000007 --live --glv-mode --derivation <either> --steady-check`, and `--glv-mode` sets
`no_dropout` on **both** sides. So the table could not see what the integrated form costs a network, and
the coverage traded away, 30 arcs against 23 in that comparison, is a gLV-mode number. Outside gLV mode
the same trade is **145 arcs against 12** (whole corpus, live, 2026-10-09).

**The integrated form's weakness: two kinds of evidence it cannot express.** It derives no arc from a
community of three or more, which Craig declined on #127, so **no drop-out arc can exist under it**; and
it has no no-growth rule at all, so **no measured bound can exist under it**
(`grep -c "obligate\|abolished\|no_growth"`: `derive.py` 41, `integrated.py` 1 as of 2026-10-11; the
`derive.py` count was written as 40 and was already one short). On the corpus that is 122 drop-out arcs
and 12 censored bounds the default has and it does not.

**It does produce one censored arc of its own since 2026-10-11**, which this paragraph denied until then:
a fitted effect at or below -1 cancels the organism's own growth, `log2(1 + A_ij x_j / r_i)` is undefined
there, and such an arc is censored with an `NA` cell rather than dropped as no interaction (Karoline on
#201: "I agree on censored"). It carries no measured bound, because nothing measured it: `bound_rule`
says the statement is the fit's and `strength_bound` is None. No arc on the corpus reaches that boundary
today, so the count above is of the code and not of a network. It also needs a time course, so
a study measured at two or three points yields nothing under it.

**The comparison's weakness: a coefficient confounded by the organism's own density.** A coefficient from
it is a difference of two separately fitted growth rates divided by one partner mean, and that confound
is not removed by more replicates. It is why a gLV package should not be built from it, and why gLV mode
switches forms rather than only switching settings. Its arcs also carry no `se_rate_selection` and no
`rate_unchecked` caution, both of which are the integrated form's machinery (#155 item 1).

**What the integrated form does.** It fits each organism's row from its whole time course (#127), so a
coefficient is not a difference of two separately fitted rates divided by one partner mean. Every arc
carries the spread of its coefficient, what the fit explains, and the condition number; a row whose fit
explains less than predicting nothing does is refused.

**Status 2026-09-21, and the default again since 2026-10-10.** `ReplicateDeriver` reads each
replicate's measured curve through `crossfeed.adapter` (#38) and compares replicate sets with
`crossfeed.interaction.interaction_strength`, the comparison Karoline specified, so the defaults settled
below are shipped behavior rather than intentions. Every edge carries its mean, `sd`, `se`, replicate
counts, outcome, metric, `quality` flags and `notes`.

- **Area under the curve by default**, `max` selectable with `--metric` (setting 1).
- **Presence follows the spread, through the absence threshold k** (option B, Karoline, 2026-09-21): a
  comparison's `status` is `absent` when |log2 mean| < k × sd and `present` otherwise, default k = 1 (the
  mean ± sd rule), k = 0 marking nothing absent. There is no "neutral edge", the absence of an edge is
  what a sub-threshold comparison is. Every comparison carries `status`, `weight` (|log2 mean|) and
  `effect_over_sd` (|log2 mean| / sd). A sub-threshold one is reported in the result and the report but
  **left out of every output** unless `--include-absent` is given (amended 2026-10-03, Karoline: "The arc
  number reported in Cytoscape is not identical to the arc number we see because of hidden arcs"), so the
  page, a file and Cytoscape all count the same arcs; with the setting on, `effect_over_sd` still lets a
  reader move the threshold in Cytoscape (item 19). Karoline asked for this to be carefully documented;
  the README's output-format section is the reference.
- **Low-quality edges are computed and hidden**, with `--include-low-quality` to show them and
  `meta.hidden` counting what was left out (item 21). Single-replicate edges are shown by default and
  marked in the Cytoscape style (Karoline, on #62).
- **A statistical test is reported, never used to decide** (Karoline, 2026-09-21): Welch's t-test on the
  per-replicate log2 values, `p_value` raw, `q_value` adjusted (Benjamini-Hochberg by default,
  Benjamini-Yekutieli as a setting) over every comparison tested in one derivation, named in
  `meta.statistics` (item 10), and `significance` = -log10(`q_value`), so that larger means stronger
  evidence (Karoline, 2026-10-03).
- **An implausible spike in a curve is flagged and the curve left out for its species only** (#48),
  recorded on the edge as a note rather than as a quality issue while two replicates remain.

### The retired placeholder

`BaselineDeriver` was **deleted in 0.3.0** (#139, Karoline on 2026-10-06: "delete it after the stack
lands"). It is no longer reachable by `--deriver` or by anything else, and the seam it was built to
demonstrate now holds two real derivations. What follows describes what it did, and is kept for two
reasons: networks derived before 2026-09-21 came from it, and the register's `[baseline]` tags below
record which option the first implementation took in each menu, which is history worth reading. It was a
transparent placeholder that ran the seam end to end on real data. For each pairwise (two-member)
co-culture it reads mGrowthDB's reported per-strain `growthRate`, and sets

    strength = log2(growthRate in co-culture / growthRate in monoculture)

for each of the two partners, one directed edge each. It does not fit the rate itself; it takes the value
mGrowthDB reports. Some consequences worth stating plainly, because several are open decisions below:

- **Point estimates, no uncertainty.** The shipped edge is a single number. It carries no standard error,
  no replicate count, and `significance` is null (every edge is qualitative). A separate replicate-aware
  path exists (`interaction.py`, standard error from replicate log values) but is not yet wired into the
  network the pipeline emits.
- **Nodes are keyed at genus and species, not strain.** The node id is the lowercased genus and species
  (`_gs` in `derive.py`), so two strains of one species collapse to one node. Nodes carry no NCBI taxon id
  yet, so a crossfeed network does not line up with a microbetag network on a shared key (see setting 7).
- **A fixed neutral band.** `|log2 ratio| < 0.25` reads neutral. The cutoff is a constant, not scaled to
  the noise of the pair (the baseline has no noise estimate to scale by).
- **Larger communities are skipped.** A co-culture with more than two members is recorded in `skipped`
  with a reason, not forced into a pairwise number.
- **One edge per condition, never merged.** Each condition and study makes its own edge; edges for the
  same interaction are not combined, so an edge's `study_ids` has one entry today (see setting 10).
- **Technique is recorded and a mismatch is flagged.** In the flagship study the monoculture is measured
  by flow cytometry or OD and the per-strain co-culture by qPCR; each edge records both and flags the
  mismatch (see setting 6).

## Defaults at a glance

The method as it runs today (2026-09-27), with where each choice was settled. The sections below are the
history of how each was decided.

1. Growth metric: **AUC** (item 11), `max` selectable, and the growth rate selectable (#41): easylinear by
   default, as mGrowthDB computes its reported rates, window 5; a guarded Baranyi fit as the alternative
2. Per-strain signal: **a per-strain measurement context as mGrowthDB records it** (subject strain); a
   species is compared only with itself measured by the same technique (item 23)
3. Mono versus co comparison: **mean log2 over replicate sets** (items 1, 12), after the no-growth rule
   (item 5: paired test, or a rise of 1.5 times)
4. Significance and uncertainty: **sd, se and replicate counts on every edge**; presence follows the spread
   through the absence threshold k (item 15, default 1); Welch's t-test with Benjamini-Hochberg (or
   Benjamini-Yekutieli) is reported as support and decides nothing (item 10)
5. Designs: **two-member co-cultures and drop-out communities** (item 2), both included by default
6. Technique: **the same species-identifying technique on both sides**, or the pair is skipped (item 23)
7. Taxonomic identity: **strains keyed by NCBI taxon id, named by their current name** (#23, #24); a
   strain without an id falls back to genus and species, where pooled strains are flagged `strains_pooled`
8. Environment and medium: **all recorded conditions kept, one edge per experiment**; experiments pool only
   when their recorded conditions and descriptions agree (items 22, #47); filtering by environment cannot
   be built on mGrowthDB's metadata (Karoline, #61)
9. Drop-out communities: **included, labeled by evidence** (settled by Craig 2026-09-20; built, #47)
10. Edge thresholds: **no strength floor**; merging parallel arcs is a setting, off by default, and a
    minimum-supporting-studies filter applies to merged arcs (item 14)
11. Minimum time points: **a curve needs its points for the metric** (easylinear: window plus one); no
    fit-quality gate on mGrowthDB's values, which are not read
12. Chemostats and serial dilutions: **left out by default with auc or a growth rate** (flagged
    `non_batch` when asked for anyway), **derived with max**, which that mode suits, marked
    `continuous_culture` (#42, amended 2026-10-03)
13. Output format: **JSON canonical, GraphML on demand**, and a report
14. Query scope: **a species name resolves to all its strains** in mGrowthDB, and only interactions between
    the species entered are shown unless unticked
15. Absences of interaction: **decided by threshold k, default 1; reported in the result and the report,
    and left out of every output unless asked** (settled 2026-09-21 as exported and hidden by the display;
    amended 2026-10-03 so that one number holds everywhere, `--include-absent` to export them)
16. Show low-quality edges: **off** (settled 2026-09-21); computed, flagged, and hidden; single-replicate
    edges are shown and marked

## 1 and 3. The growth metric and how mono is compared to co (one coupled choice)

These two are one decision, because the comparison has to suit the metric.

- **growthRate (1/h)** [baseline]: a rate, so it travels better across techniques.
- **AUC, maximum OD, or yield**: extensive quantities.
- **log2(co / mono) with a deadband** [baseline]: the comparison the baseline uses.
- **a difference, or a normalized effect size**: an alternative comparison.

A log ratio suits an extensive quantity (AUC, yield, biomass), where doubling is meaningful and the value
stays away from zero. On a growth rate the ratio is unstable: when the monoculture rate is small, the
denominator pushes the ratio to a large magnitude or flips its sign, exactly where an interaction looks
strongest. So the pairing the baseline ships, rate with a log ratio, is the first thing to reconsider.

**Proposed default (Craig): switch the pair to AUC with log2(co / mono), or keep growthRate and compare by
a difference.** I lean to AUC with the log ratio, since the log ratio is already implemented and AUC is
what it suits; growthRate's technique robustness is the reason to consider the difference instead. This is
a real choice for us to make, not a settled default.

## 2. Reading a per-strain signal inside a community

- **per-strain qPCR** [baseline]: direct per-strain counts, when the study reports them.
- **deconvolution from community OD**, or **relative abundance from sequencing**: when they accompany the data.

**Proposed default (Craig): per-strain qPCR as the study reports it, no deconvolution by default.** A study
without a per-strain signal is skipped and reported, not inferred.

## 4. Significance and uncertainty

- **qualitative point estimate** [baseline]: one number per edge, `significance` null, no error bar.
- **a replicate-based test** (Welch or Mann-Whitney across bioreplicates): needs replicate-level values.
- **an effect size with multiple-testing correction** (FDR) across all pairs.

The baseline claims no p-value, which is honest, but it also propagates no uncertainty at all: the number
on an edge could rest on one replicate or ten and looks the same. The replicate-aware code already exists
in `interaction.py`; wiring it through so an edge carries a standard error and a replicate count (three new
fields in the schema) is mostly plumbing, not new science.

**Proposed default (Craig): qualitative now, then wire the replicate standard error and count through, then
adopt a test.** The viewer already shows magnitude as a coarse band rather than false precision while an
edge is qualitative. Which test to adopt is Karoline's call.

## 5. Scope of the co-cultures

- **pairwise, two-member only** [baseline]: a clean attribution of who affected whom.
- **larger communities**: needs a rule for attributing a per-strain change to a specific partner.

Study SMGDB00000007 is mostly pairwise and works with the baseline today; SMGDB00000008 is a
species-deletion design with 13 to 14 member consortia, so the pairwise baseline skips all of it and the
network is empty. Supporting that class of study is one of the higher-value builds (see setting 9). Worth
stating for scale: pairwise plus qPCR-only is a narrow slice of mGrowthDB, so few studies yield a
non-empty network today.

**Proposed default (Craig): pairwise.** Clean attribution for the first networks; larger communities
arrive through setting 9 rather than by changing this default.

## 6. Technique mismatch

The baseline records the monoculture and co-culture techniques on every edge and flags a mismatch. A log
ratio only cancels a shared scale when both sides share a modality. When they do not (qPCR over OD), a
systematic offset between the two instruments enters the ratio, so the magnitude is provisional and, near
the neutral band, the sign itself can move. Direction is not fully dependable for a mismatched edge.

**Proposed default (Craig): flag on every edge, and treat a mismatched edge's sign as provisional near the
band.** Options to build: restrict a published network to matched-technique comparisons, calibrate an
offset between techniques, or widen the neutral band for mismatched edges.

**What the tool does (2026-11-06, #305).** The first option is the rule: a species is never compared across
techniques (`growth.check_comparable`, Karoline 2026-09-27), and a strain measured by several in one
replicate is read by the one with more time points (#292). Every arc now records the technique its target
was measured by, `technique` (format `/v5`). Measured on the live All network the same day: 145 arcs, qpcr
117, plates 15, fc 13; with the arcs below the threshold, 223; in gLV mode, 10; no arc names two techniques,
including in the integrated form, whose row spans the co-culture and the monocultures. Each study uses one
technique, fc in SMGDB00000002, 6 and 7, qpcr in 4 and 8, plates in 13 and 14.

**Decided (#305): Merge parallel arcs merges arcs of different techniques.** Karoline, 2026-11-06: "I think
that measurement techniques should agree to the point that arcs with different measurement techniques can
be merged. What do you think?" Each arc is a log2 ratio of one species measured one way on both sides, so
the unit cancels as it does across studies, and merging already crosses studies, media and evidence. A
technique's bias cancels only where it scales both sides alike: plates count living cells and qPCR counts
genomes, so an effect that kills without lysing reads differently by the two. Asked whether merging should
be allowed across techniques, Karoline answered "Yes, allow it" the same day. So the merge does not ask, as
before the field existed, and a merged arc names every technique it rests on, which is how a reader sees
that it crossed them. The choice moved no arc: of the five pairs with parallel arcs in All, none mixes techniques; the one pair
measured by two (B. hydrogenotrophica on R. intestinalis, qpcr in SMGDB00000004 and fc in 7) has arcs of
both signs and arcs below the threshold, so nothing of it merges either way.

## 7. Taxonomic identity and aggregation

Two questions: at what rank is a node defined, and what stable identifier does it carry.

- **genus and species, name-keyed** [baseline today]: `_gs` collapses a strain name to genus and species,
  so strains of one species merge into one node and the monoculture lookup keeps the last one seen.
- **strain**: the data's native resolution, nothing merged.
- **an NCBI taxid (or GTDB) on every node**: the identifier a downstream layer joins on.

The name-keyed default silently pools strains, which for a log ratio is an averaging-of-ratios hazard (it
can move a magnitude or a sign). Just as important for the shared goal: microbetag annotates by NCBI
taxonomy, and Cytoscape's Merge aligns nodes on a shared column. A crossfeed node named
`faecalibacterium prausnitzii` will not match a taxid, so the three evidence layers do not overlay today,
they duplicate. mGrowthDB exposes strain NCBI ids; the deriver currently reads only the name and drops the
id.

**Proposed default (Craig): carry an NCBI taxid on every node, and pick one merge rank (species is the
pragmatic choice for overlaying with microbetag).** If we keep any strain-to-species rollup, it needs a
stated rule (combine per-strain strengths by inverse-variance or replicate weight, never a raw average of
ratios). This is the setting that unlocks the STRING-style overlay, so it is worth doing early.

## 8. Environment and medium

- **keep all conditions, tag each edge with its condition** [baseline]: every edge carries its `condition`.
- **restrict to one medium or condition**: a single-environment network.

**Proposed default (Craig): keep all conditions and tag each edge; do not average across media.**

SETTLED 2026-10-04 (Karoline), when gLV export made the question concrete: "Now that we support gLV
parameter export, I have to weaken my stance on environmental filtering, since it's one thing to export a
network of known interactions and another to do a gLV simulation. Concretely, I propose a second, optional,
input field next to the first one with the taxa. Users can either specify names of media or a list of
experiment identifiers there (so this last item can then be removed from the advanced options)." So the
default is unchanged, every condition kept and every arc tagged, and restriction is now a selection the
user makes in a second box: a medium matched as text, an experiment id, or a study id ("Only these studies"
left Advanced settings). Choosing among her agent's options: naming a comparison also keeps the
monocultures it is made against, and every arc now carries its `medium`.

Her premise that media are "not systematically provided by mGrowthDB" turned out to be too pessimistic:
every one of the 559 experiments carries a structured `mediumName` on its compartments. The spellings are
free text though (Wilkins-Chalgren appears four ways, one misspelled "Anerobe"), and what tells experiments
of one study apart lives only in their descriptions (study 2: BT_WC and BT_MUCIN on one medium), so the
match is a case-insensitive substring over the medium name, the description and the experiment name.
Selecting changes no derivation rule: the medium is part of the conditions key, so a comparison never mixed
media in the first place.

**What counts as one medium** (Karoline, 2026-10-07: "foodnet's strict medium rule should be applied in
general in case someone specifies it in the 2nd search box (because such changes alter interactions); and
it should also be documented"). A substring match is right for the box, which takes prose, and wrong for
deciding whether two measurements are of one environment. `grownet.media.identity` decides that: the
compartments' names without case, punctuation or a parenthesized abbreviation, plus every alteration the
description states with its amount, plus the atmosphere where one is recorded. Measured on the live
database on 2026-10-07, over all 559 experiments: the names alone give **15** media, this rule gives
**60**, and **58** once the alias table below merges the two names someone decided are one medium (the
short-name entry fires on 36 experiments and the spelling entry on 1).
SMGDB00000026 varies the sugars in Wilkins-Chalgren seventeen ways and drops glucose and pyruvate;
SMGDB00000014 runs one minimal medium at five concentrations of linoleic acid and five of oleic acid, plus
TBHQ and DMSO; SMGDB00000025 varies twelve carbon sources in DM29.

Two faults of the rule it replaced, both found on the live names (Craig's agent, on #141). It was a subset
rule over the names' words, so it was **not transitive**: the short name "Wilkins-Chalgren" reached all
three long spellings while the two correct long ones did not reach the misspelled "Anerobe". And it matched
a **composite** name to one of its own compartments, because `medium_of` joins one name per compartment, so
a plateau from the WC side of SMGDB00000002 and one from its WC-plus-Mucin design were called the same
environment. Keying is stricter in both directions. Of the 7 pairs the subset rule called one medium on the
live names it keeps one, SMGDB00000009 and 16's "Wilkins-Chalgren Anaerobe Broth" against SMGDB00000002, 7
and 11's "...Anaerobe Broth (WC)", and drops the three composite matches and three against the bare short
name.

**The measured cost in the chemostat check, and it is half of it.** Measured by running the same command
on both sides, 2026-10-07:

```
grownet derive --live --derivation replicate --metric growth_rate \
  --species "Bacteroides thetaiotaomicron" "Blautia hydrogenotrophica" "Roseburia intestinalis" \
  --report-rates --steady-check
```

Under the subset rule: **2 chemostats scored, 4 not**. Under keying: **1 scored, 5 not**. The one lost is
SMGDB00000005's A8 control, whose medium mGrowthDB records as the bare "Wilkins-Chalgren", which no longer
reaches the packages' "Wilkins-Chalgren Anaerobe Broth (WC)". It had scored three organisms, with
*B. thetaiotaomicron* at 1.55 times observed and *R. intestinalis* at 3.18. SMGDB00000001's misspelled run
is unscorable either way, for want of a recorded dilution rate, so the "Anerobe" misspelling costs nothing
today; the short name costs a validation.

**The alias table** (Karoline, 2026-10-07, on being shown that number: "yes, add the alias table"). An
edit distance loose enough to merge "Anerobe" with "Anaerobe" also merges names differing by a digit,
which in medium names is routine, and a rule that merged short names would merge "Mucin" into every
medium that holds mucin. So the two names are merged by hand instead, in `grownet.media.WORD_ALIASES`
(one word spelled differently: `anerobe` to `anaerobe`) and `NAME_ALIASES` (a whole name that is a short
form: `wilkins chalgren` to `wilkins chalgren anaerobe broth`), which Karoline curates. A table merges
exactly what someone decided to merge, and it goes stale visibly rather than silently.

An alias is the one place grownet says two names that *disagree* are one medium, so it is never silent.
`media.identity` returns the entries that fired, a chemostat scored across one prints
`scored across a medium alias: "wilkins chalgren" is read as "wilkins chalgren anaerobe broth"`, and a
carrying capacity whose plateaus were recorded under more than one spelling names them all. The label a
reader sees is always what the study wrote; an alias decides identity, never what is reported.

With the two entries the same command above gives **2 chemostats scored, 4 not** again, the figure the
subset rule gave, and SMGDB00000005's A8 control is scored with the alias declared on its block. The
"Anerobe" entry buys nothing yet, since that run has no recorded dilution rate, and is there because the
names are the same medium.

The rule is foodnet's, the sister tool's (`src/foodnet/media.py`), with **one adaptation grownet needs**:
foodnet also reads "+X" and "-X" in an experiment's *name*, which its own module says is safe because
foodnet reads monocultures. grownet reads co-cultures, where those forms name community members, `At+Ct`
and `Ct+Ms` in SMGDB00000013 and `LB+STneg` in SMGDB00000006. With them on, those two studies split into 4
and 3 media that do not exist, and a co-culture would never match its own monocultures. With the
description patterns alone they are one medium each and every real split survives.

**The carbon source is part of the medium** (2026-12-20, #355, for the spent-medium feature #354). Two
phrasings kept a stated carbon source out of the key. A concentration written as "2% (w/v) lactose" or
"+ 0.1% (w/v) polymeric alginate" stopped the rule, because a compound may not begin with a bracket, so
SMGDB00000024's five carbon sources were one medium and SMGDB00000023's polymeric and digested alginate
were not told apart. A description ending "with 4 replicates" was read as part of the compound, so one
study wrote one medium two ways ("+0.1% digested alginate with 4 replicates" and "+0.1% digested
alginate"). Both are now read as what they say. Karoline asked for the first on 2026-12-20: "if you can,
please pair on the sugar, so derive arcs specific for each medium (with its specific carbon source)".

A spent medium is read as what the donor left, from "cell-free supernatant of <organism> grown on <sugar>",
and the token names the donor and that sugar: two donors' supernatants are two media, and so are one
donor's supernatants of two sugars. It is anchored on "supernatant of" and never on "grown on" alone, which
SMGDB00000014 uses of an organism and its medium ("At monoculture grown on a minimal medium with 0.1%
linoleic acid"). Resolving the donor's name to a taxon is the design reader's job (#356), not the medium's.

Measured live on 2026-12-20, over all 1332 experiments mGrowthDB now holds: the names alone give **24**
media, the rule before this change gives **178** and with it **197**. The 19 are SMGDB00000024, which goes
from 2 media to 20: five carbon sources and fifteen supernatants, three donors on five sugars. Nothing in
the published All network moves, because the two studies this changes contribute no arcs today: derived
live before and after, both give 35 nodes and 314 arcs, with no arc gained, lost or changed in any field.

**Culture-level optical density, for a ratio only** (2026-12-20, #357, for #354). `CULTURE_TECHNIQUES` is
plate counts and flow cytometry, never optical density (Karoline, 2026-10-07 and 2026-10-14), and the
reason stands: a rate is invariant to a proxy's scale but not to its linearity, and OD saturates. The
spent-medium comparison is a ratio of one proxy measured the same way on both sides, where the scale
cancels, so Karoline opened exactly that case on 2026-12-20: "allow culture-level OD for this comparison
only, only for the area-under-the-curve or maximum metric, never for a growth rate or a carrying capacity,
and flag each such arc so a reader sees the proxy", and on whether the ratio says anything: "yes, in this
particular case, an OD ratio is informative".

So `adapter.RATIO_TECHNIQUES` adds optical density and `ratio_trace_replicates` reads it; the rate path
asks for `CULTURE_TECHNIQUES` alone and the capacity path refuses any culture-level curve, both unchanged.
An arc built on such curves says which proxy in its `technique` field, and the report names it. A caution
of its own, `culture_level_proxy`, was built for her last clause and removed on 2026-12-21, after she saw
what it flagged: "Spent-medium is the only evidence type that can work with OD, no other evidence type
accepts it. We have an attribute already that lists the technique. In addition, spent-medium experiments
are usually carried out with OD, so this flag would become redundant with spent-medium evidence."

Measured live on 2026-12-20 over SMGDB00000024: the rate path reads 0 replicate curves of that study and
the ratio path reads 719, every one of them optical density. Their lengths differ, which the comparison has
to handle: 135 monoculture curves and 395 spent-medium curves run 17 points over 48 h, while 45 monoculture
curves have 3 points and 144 spent-medium curves (48 experiments) have 2. An area under the curve depends
on the window, so a comparison of these must run over a shared window, and the pairs whose window is too
short for anything will drop out.

**Spent-medium arcs** (2026-12-20, #358, for #354). A third design in the replicate comparison, on
Karoline's decisions of 2026-12-20. The arc donor to recipient compares the recipient grown in the donor's
cell-free supernatant with the same recipient's monoculture in the plain medium on the same carbon source
("the control is organism grown in standard medium"), one arc per carbon source ("please pair on the sugar,
so derive arcs specific for each medium"). The donor is not in the vessel, so the arc carries no
`partner_abundance`: there is nothing of the donor to average over the window. For the same reason it is
not a gLV coefficient, which multiplies the actor's abundance, and `matrix.cells` leaves it out while the
file beside the grid says how many were left out. A run whose donor and recipient are the same SPECIES
gives no arc, two strains and two nodes included: Karoline placed that on the diagonal of the interaction
matrix, which this feature does not derive. 15 of SMGDB00000024's 30 self runs are such a pair (open
question 7 below asks whether that is the line she wants). The control is
matched on the recipient's own strain record and not on its species, since SMGDB00000024 holds four
Bifidobacterium longum strains and matching by species gave each run four controls, which would have
carried the differences between those strains into the ratio. A spent-medium run is also kept out of
`monoculture_rates`: an organism in another organism's leftovers is not a monoculture of its own, so its
rate and its plateau are not read as that organism's.

**What it yields, re-derived live on 2026-12-22 over SMGDB00000024**: 146 arcs, from the 150 non-self runs
(two have no control and two name different organisms in their description and in their record, see below).
136 are quantified, 8 abolished, 2 obligate, and 17 rest on a single replicate of the spent side, since the
other replicates had an area of zero. Deriving everything mGrowthDB holds goes from 314 to 460 arcs and
from 35 to 42 organisms; counted as the published file counts them, leaving out the comparisons below the
absence threshold, from 236 to 356. No existing arc changes except its corrected p-value, which every arc's
does: the correction spans every comparison of the run, and there are now 146 more.

**What the numbers say, and the limit of this control.** Of the 136 quantified arcs, 111 are negative and
the median is -2.13, a four-fold drop. That is the control Karoline chose working as stated: the standard
medium holds its carbon source and the spent medium is the carbon-free base mixed with supernatant, so most
of the comparison is the donor having eaten the sugar. The pattern by carbon source is the interesting
part, and it is consistent with cross-feeding on human milk oligosaccharides: on lactose **none** of the 28
arcs is positive (median -4.48), while 4 of 27 are positive on 2'-fucosyllactose, 2 of 27 on
lacto-N-tetraose, 9 of 27 on lacto-N-neotetraose and 10 of 27 on 3'-sialyllactose (median -0.94). A
no-supernatant carbon-free control would separate the depletion from the effect of what was left, and this
study holds none.

**The collection time, and what the older files hold** (2026-12-20, #359, for #354). The format moved to
`grownet.interaction_network/v6` for one arc field, `collection_time`: when the supernatant a spent-medium
arc rests on was taken off the organism that made it, as the study words it, or `unrecorded` where it says
nothing, which is every study mGrowthDB holds today. Karoline asked for the field with that value on
2026-12-20, because how long the donor grew first changes what it leaves behind, so two arcs from
supernatants collected at different times are not the same measurement, and a study that does record it can
then be read without another format move. The field is null on every other arc, and an arc that carries one
without spent-medium evidence is invalid: it would say a supernatant it does not rest on was collected.
`evidence` gaining `spent_medium` moved no id, since a new value of an enum is not a new field.

A merged arc carries a collection time only where every arc merged into it rests on a supernatant. Merging
crosses evidence (Karoline, 2026-09-27), so a merge can mix a spent-medium arc with a co-culture one, and
the result is then not a spent-medium arc.

**Evidence of several kinds, settled 2026-12-21** (#367, the id moved to `/v7` with it). Karoline: "when a
merged arc is derived from several evidences, then they should all be kept, so evidence becomes an array."
The field had held one value, `dropout` where any arc merged in was a drop-out arc and otherwise the first
arc's, so an arc half built from a supernatant could read as a co-culture arc. It holds the list of every
kind now, in `EVIDENCE` order, on every arc and not only on a merged one: a field whose type depends on the
arc makes every reader branch, and nothing else in the format says which arcs were merged before a reader
reads it. The list does not stop the merge, so a pair measured both ways is still one arc whose strength
averages two measurements with different controls; it says so rather than hiding half of it. **Karoline
settled that half the same day too**, asked whether such a pair should still merge into one arc: "Keep
merging". So the merge is unchanged, across conditions, studies and evidence, as she settled on
2026-09-27, and what a mixed arc rests on is read from its `evidence` list.

A format before `/v7` is written with the one value it always held, by its own rule, and an arc resting on
a kind those readers do not know is left out whole rather than collapsed into one they do: collapsing it
would tell them it rests on a co-culture alone (`packaging/publish_all.legacy_evidence`). Measured live on
2026-12-21 over the whole of mGrowthDB, merged: 323 arcs, 2 of them resting on a co-culture comparison and
a drop-out comparison at once, and the `/v3`, `/v4` and `/v5` files hold 233 arcs each with those 2 written
as `dropout`, exactly as before the move.

**What an installed copy is served.** A reader validates `evidence` against its own list of values and
reports one outside it as a problem, not a note, so a single spent-medium arc in the file it fetches makes
that whole file invalid to it and sends it to derive All live, which is the load the daily file exists to
prevent. The value sits in a field every published format declares, so there is nothing to remove but the
arc: the files for `/v3`, `/v4` and `/v5` leave the spent-medium arcs out, and `publish_all` says how many
per format in the run log. Re-derived live on 2026-12-22, that is 356 arcs in the `/v6` and `/v7` files and 236 in each
older one, which is exactly what those copies are served today.

## 9. Drop-out (leave-one-out) communities

Deletion designs grow a community with one member removed and read the effect on the rest. They carry
interaction information the pairwise baseline (setting 5) skips.

- **exclude** [baseline]: the pairwise default ignores them.
- **include**: an opt-in deriver that attributes a per-strain change under a deletion to the removed member,
  which recovers studies like SMGDB00000008.

Craig's first proposal was to exclude them from the default network behind an opt-in deriver. SETTLED
2026-09-20 and 2026-09-21 (register item 2): include them by default, labeled `evidence: dropout`, with a
setting to leave them out. Built in #47; the rules Karoline set for it are in "Decisions" in
[docs/agents/NOTES.md](agents/NOTES.md).

## 10. Edge thresholds: strength and supporting studies

- **minimum interaction strength**: hide edges below a magnitude.
- **minimum number of supporting studies**: hide edges seen in fewer than N studies.

(Status 2026-09-27: no strength floor is offered. Merging parallel arcs is built, as a setting off by
default, and the supporting-studies floor applies to merged arcs; see item 14.) At the time of writing:
the supporting-studies floor did not mean much, since edges for one interaction were not merged, so every
edge had exactly one study id and raising the floor above one emptied the network. A merge step had to
come first.

**Proposed default (Craig): minimum strength 0 and minimum supporting studies 1, filtered in the viewer;
build edge merging, then a published network can carry a strength floor and a replication floor.** Hiding
data at derivation time is harder to undo than filtering a view.

## 11. Minimum time points

A growth rate is only as good as the curve behind it. The baseline does not fit the rate; it reads the
value mGrowthDB reports, so a crossfeed time-point count does not apply to what ships.

**Proposed default (Craig): carry the fit quality mGrowthDB reports (points used, rate error) onto the edge
and gate on that.** If we ever fit rates in-tool, the floor is several points spanning exponential phase
with a reported fit error, not two points, which define a line with no residual.

## 12. Chemostats and serial dilutions

Continuous culture and serial dilution are different growth regimes from a batch curve.

- **flag and keep separate** [baseline intent]: mark the regime and do not pool it with batch runs.
- **include with batch**, or **exclude**.

**Proposed default (Craig): flag and keep separate from batch.** The regimes are not obviously comparable,
so pooling them is a decision to make on purpose.

BUILT 2026-09-27 (#42, Karoline): only batch is derived by default; other modes, and a missing mode, are
reported with the mode and left out. `--include-non-batch` derives them with the edges flagged
`non_batch`, which is hidden by default like the other quality flags. Every edge carries
`cultivation_mode`.

AMENDED 2026-10-03 (Karoline): "right now, we don't use data when they are from chemostat. But we can, when
the growth curve property is max. I think the no-chemostat filter is too harsh, we should allow it when max
is the growth property being compared." So continuous culture is derived by default with `--metric max`,
and those arcs carry the caution `continuous_culture` and are shown; with `auc` or a growth rate they are
still left out unless `--include-non-batch` is given, and then they keep the `non_batch` quality flag. The
reason a run gives names the way out. A comparison never mixes modes, since `conditions` carries the
cultivation mode. Measured when it was built: no study in mGrowthDB today has a non-batch pairwise or
drop-out design, so this changes no current network; SMGDB00000001, 5 and 11 are single large communities
with no leave-one-out partners.

## 13. Output format

- **JSON** [baseline]: the canonical neutral network, what the whole pipeline reads and writes.
- **GraphML on demand**: the same network for Cytoscape, igraph, networkx, or Gephi (`--format graphml`).

**Proposed default (Craig): JSON canonical, GraphML on demand.** Both exist today; the viewer writes the
same GraphML the CLI does.

**What `meta` promises, and what it merely records** (#117, Craig while approving 0.2.0: "`meta` is still
unconstrained in the schema ... the release that moves the version is the natural place to declare those
sub-properties"). Its sub-properties are declared from 0.3.0, with each description saying which kind of
key it is:

- **a promise of the format**, which a reader can depend on and a later version will not change silently:
  `tool`, `tool_version`, `derived_on`, `derived_at`, `source_db`, `provisional`, `absence` (the threshold
  the network was written with) and `statistics` (the test behind `p_value` and `q_value`).
- **recorded, not promised**, written because it is useful and free to change with the thing it
  describes: `query`, `species`, `studies`, `settings`, `selection`, `no_growth`, `filters`, `hidden`,
  `merge`, `genus`, `data` and `growth_rates`.

`meta` stays permissive: nothing is declared closed, so a key a later version adds still validates here,
and declaring a key constrains its type and not its presence. A declared key of the wrong type is now a
validation error, which is the one thing this tightens, and it belongs with a version move for that
reason.

### The integrated form after its own weaknesses were fixed (2026-10-06)

Karoline: "can we fix any of the cons of the integrated form now? the release can wait, it's more
important to ship something good". Three were structural rather than inherent, and are fixed:

1. **It carried no uncertainty at all.** Stage 2 pooled every co-culture replicate into one regression
   and treated stage 1's median rate and self-limitation as exact, so an arc had no sd, no standard
   error and no p-value, and the absence threshold returned "undetermined" for every one of them.
   An arc carries the mean and sd of its per-replicate log2 strengths, a t-test against no effect, and so
   a q-value and a status from the same machinery as the specified comparison.
   **REBUILT 2026-10-07 (#142 item 2).** The leave-one-out machinery described here is gone and the two
   sources of error are now measured on disjoint designs and added:

   * the **co-culture replicates**: one coefficient per replicate at stage 1's estimate, each turned into
     a strength at that replicate's own partner level;
   * **stage 1 itself**: its monoculture replicates resampled. Stage 2 solves a least squares whose design
     does not depend on `(r_i, A_ii)` and whose right-hand side is affine in them, so each coefficient is
     an affine function of the two and one extra solve per parameter gives the exact derivative. No refit
     per resample is needed. Where stage 1 is the median of one fit per replicate the replicates are
     bootstrapped (200 resamples, a fixed seed, so a published number is reproducible); where it is one
     regression over all their rows the delete-one jackknife is used, which is consistent for a
     least-squares estimate, with its `(n - 1) / n` scaling.

   `se` is the square root of the variances added, and `sd` is the dispersion of **one** comparison,
   `sqrt(var_stage + var_selection + var_replicate)`, so the absence threshold reads a dispersion that
   carries every component. **`se = sd / sqrt(n)` does not hold**, and never did for two variance
   components: the monoculture stage's error is shared by every replicate of a row, so its variance is
   never divided by n. `sd` did briefly carry `se * sqrt(n)`, which is
   `sqrt(n * var_stage + var_replicate)`; a component never divided by n cannot be multiplied by it to
   reach replicate scale, and that `sd` grew with n, so the absence threshold `|mean| < k * sd` got
   harder to pass the more co-culture replicates a row had (measured and corrected 2026-10-07; this
   paragraph still described the abandoned formula until 2026-10-11). `p_value` is a t statistic on `se`
   with a Satterthwaite degrees of freedom. Every component is published,
   as `se_replicates`, `se_rate_stage` and `se_rate_selection`, with `rate_stage_method` naming the
   resampling. ("Both halves" here named two of the three until 2026-10-11, the selection component
   having been added after this paragraph was written.)

   Measured over the six studies that give arcs (2, 4, 6, 7, 13, 14), against the same code with stage 1
   treated as exact: **20 arcs become 17** (three fall below the absence threshold and so leave the file),
   **p < 0.05 goes from 12 arcs to 9** and **q < 0.05 from 8 to 5**, the largest `sd` grows by 8.3 times,
   and on **5 of the 17** the monoculture stage contributes more of the variance than the co-culture
   replicates do.
2. **Stage 1's error reached the partner coefficient unannounced.** It was inside `coefficient_sd`, and
   `coefficient_sd_from_rate_stage` was meant to report its share.
   **WITHDRAWN 2026-10-06, the same day: that field was not a share of anything, and the conclusion drawn
   from it here was wrong.** The leave-one-out set was the total set minus one value per co-culture
   replicate (the central variant), so it was a subset of what it was compared against and its ratio sat
   just above 1 whatever the data did: shown three ways, including a case where the monoculture stage
   contributes exactly zero variance and the field still reported about 102 per cent. The sentence this
   entry carried, that the monoculture stage dominates and that the next improvement is more monoculture
   replicates, was read off that artifact and was not supported by it.
   **RESOLVED 2026-10-07 by the rebuild in item 1 above.** `coefficient_sd` is now the spread over the
   co-culture replicates alone and `coefficient_sd_from_rate_stage` the monoculture stage's own
   contribution, from resampling that stage, so the two are disjoint designs and the second is no longer
   a subset of the first. The jackknife of a median is gone, which is what Efron (1979, *Ann. Statist.*
   7(1):1-26, section 3) rules out, and the jackknife that remains is of a least-squares estimate and is
   scaled. On the measurement above the monoculture stage did dominate on 5 of 17 arcs, which is a
   weaker and differently founded statement than the withdrawn one: it rests on the resampled stage
   rather than on a ratio of nested sets.
   **Re-measured 2026-10-07 after the medium rule reached every match (`derive --live --all`): 14 arcs, 9
   at p < 0.05 and 4 at q < 0.05, and the monoculture stage dominates on 8 of the 13 arcs that have both
   halves, the fourteenth having too few monoculture replicates to resample.** The arc count fell from 22
   because a co-culture in an altered medium is no longer compared with a monoculture that is not in it.
   Every figure in this entry is of the live database on the day it was taken and has to be re-measured,
   not repeated: the 17 above was true of a tree six commits older.
3. **The reported R2 answered a smaller question than its words.** It was stage 2's fit against stage
   1's residual; it is now the whole fit against the measured `ln(x_i(t) / x_i(0))`, computed about zero
   because the model has no intercept and y is zero at the start by construction. With that number in
   hand, **a row whose fit explains less than predicting nothing does is refused**, which is a line at
   zero rather than a tuned threshold. Live, 2026-10-06: 6 rows of 29 refused, and the survivors have a
   median R2 of 0.889. Re-measured 2026-10-07 over `derive --live --all`: the surviving arcs have a
   median `fit_r2` of 0.917, and **none** of them fails to beat its interaction-free null, which is what
   makes the gate a line at zero rather than a filter that discards true absences.

What this does to the comparison. Coverage, **both sides in gLV mode**, so neither is the default of
any release and the label below means the comparison. **Re-measured live on 2026-10-11** with
`derive --all --live --no-published --glv-mode --derivation <either> --glv <zip>`: the comparison gives
**24 arcs, 8 organism rows and 8 off-diagonal pairs**; the integrated form gives **12 arcs, 7 rows and 7
pairs**. Out of sample against SMGDB00000005's control, with the interaction-free null beside each.

**Two corrections to this table, both of the #223 class.** It read 30 arcs, 8 rows and 10 cells against
23, 6 and 9, and none of those six numbers reproduces. And the command recorded here as the fix for the
table being unreproducible was itself the wrong command: it named
`derive SMGDB00000007 --live --glv-mode --derivation <either> --steady-check`, "that study alone", which
today gives **5 arcs over 3 organism rows** for the comparison and **4 over 3** for the integrated form.
SMGDB00000007 holds three organisms, so it cannot produce a table with 8 organism rows, and the figures
were corpus-wide all along. The note warning that a missing command made two readers take this for a
fabrication is kept, because it is the right lesson and the wrong command made it worse. The ratios are
predicted over observed, so 1.0 is right and both directions are wrong.

| organism | default | integrated | no interactions at all |
| --- | --- | --- | --- |
| B. thetaiotaomicron | 1.60x | 0.34x | 1.58x to 1.77x |
| B. hydrogenotrophica | washed out, wrong | 0.83x | 33x |
| R. intestinalis | 3.26x | 3.22x | 2.97x to 3.42x |

So on that study the integrated form holds B. hydrogenotrophica, which the comparison washes out, and
its interactions earn a large improvement there while costing accuracy on B. thetaiotaomicron. Read
paired against the null, they buy nothing on R. intestinalis. **Corrected 2026-10-06: this entry said
"within a factor of 3", which its own 3.22 contradicts, and it quoted no observed column or convention.**
The comparison's interactions move two predictions by 5 to 10 percent against discarding them and break
the third.

What is still true of the integrated form: fewer organisms reach a matrix, partly because it now refuses
rows it cannot fit; a cell is a regression output rather than a division a reader can check on paper; and
it has no intercept, so an error in x_i(0) shared by every replicate would still pass, while one that
differs between replicates now enters the reported spread.

### Two improvements to the integrated form, measured and decided (2026-10-06)

Karoline: "please do both: measure the intercept and pool the monoculture stage". Both were built and run
over the whole database. One is kept as a fallback, the other is not kept, and the numbers are here so
nobody measures them twice.

**Pooling the monoculture stage.** The stage fits each monoculture replicate separately and takes the
median of their rates and self-limitations, and that stage was measured to dominate a partner
coefficient's uncertainty. The replicates share `r_i` and `A_ii`, so one regression over all their rows
uses all the data at once. Measured against the median, over the whole corpus in gLV mode:

| | median of the separate fits | one regression over all rows |
| --- | --- | --- |
| arcs | 23 | 28 |
| relative spread of a coefficient, median | 0.33 | 0.38 |
| relative spread, worst | 3.49 | 1.64 |
| R2 of the fit, median | 0.889 | 0.823 |
| on the arcs both produce: coefficients that change sign | | 3 |

So pooling halves the worst spread and adds arcs, and it leaves the typical spread where it was, fits the
co-culture rows slightly worse, and flips three signs. **Qualified 2026-10-06: the spread and R2 rows above
compare 23 arcs with 28, five of which only the pooled arm produces, while the sign row is restricted to
the arcs both produce. On the paired subset the median spread is unchanged (0.361 against 0.359) and the
worst falls from 3.49 to 1.64, so the conclusion stands and these two rows are not evidence for it as laid
out.** **Superseded 2026-10-07: the spread rows measured the quantity withdrawn in the entry above, which
has since been rebuilt on a different design, so they are of a number that no longer exists and are not to
be read. They have not been recomputed, which would be a corpus-wide run of both arms; the decision below
does not rest on them, since it rests on the three sign flips and on the arc counts, neither of which the
rebuild touches.** That is what one outlying replicate does to a
regression and not to a median, and this data has such replicates (one monoculture rate of 3.09 /h beside
two of 0.36 and 0.37). The median is also the project's merge rule for replicates. **Decision: the median
stays the estimate, and pooling is the fallback where no single replicate identifies the row at all.** On
today's corpus that fallback changes nothing, and it will matter for a study whose replicates are each
too short to fit alone.

**A free constant in each fit (an intercept).** The response is `ln(x_i(t) / x_i(0))`, so an error in the
first measurement tilts every row of that replicate equally, and a free constant would absorb it. Run
over the corpus it looks attractive: 25 arcs rather than 23, the worst relative spread four times tighter
(3.49 to 0.85), and no coefficient changes sign. **It is not kept**, because of what the constant
actually is. Fitted on 96 real monoculture replicates, it wants to move `x_i(0)` by a median factor of
7.2 and by up to 9400. That is not a measurement error in an abundance; it is misfit, and the replicates
where it is large are the ones with the fewest rows, beginning latest in the curve (median 6 rows
starting 12 percent into the curve, against 8 rows starting at 3 percent where the constant is small). A
third parameter on six points buys apparent precision by letting the trajectory float free of the
measured starting abundance, and it hides the misfit rather than reporting it.

What the measurement does point at is the growth window: the large constants are where the window is
short and starts late. Narrowing down why is worth its own look, and it is the better-aimed fix. One
honest note on method: the first comparison of R2 between the two variants was invalid, because the
predictor that scores a fit omitted the fitted constant, so the intercept's fits were scored without the
parameter they had. No R2 comparison is quoted above for that reason.

### What the integrated form cites (2026-11-14)

Karoline: "please cite the 2 articles where you've seen the pdf, also in the help". Karoline read the
abstracts of both; her agent read the full text of both (every page of the PDFs she supplied, as text,
not the figures). So what follows about their content beyond the abstracts rests on the agent's reading
alone. The first version of this entry said both were read in full by both, which was the agent's
assumption from her supplying the PDFs, and wrong (corrected 2026-11-14).

- **Kloppers PH, Greeff JC (2013)**, *Applied Mathematics and Computation* 224: 817-825,
  doi:10.1016/j.amc.2013.08.093. Their Log Integral method (section 4) divides the LV equation by x,
  integrates, applies the trapezoid rule and fits by least squares without an intercept, one equation per
  species: the equation grownet fits. Their rows are consecutive sampling intervals, grownet's are
  cumulative from the first fitted point. They report no uncertainty and no identifiability analysis, and
  their example is not identified: the data are three market shares summing to 1 (0.99 to 1.01), so the
  columns 1, x, y, z are nearly collinear. Computed from their Table 1, the design is conditioned at about
  1000 with unit columns, 1e6 on the normal equations, above the 1e4 `integrated.MAX_CONDITION` refuses.
  That is why their three methods give "completely different estimates" that fit equally well.
- **Dattner I, Klaassen CAJ (2015)**, *Electronic Journal of Statistics* 9: 1939-1973,
  doi:10.1214/15-EJS1053. The cumulative integral estimator `x(t) = xi + integral(g(x)) theta` for ODEs
  linear in their parameters, an identifiability condition (Proposition 1) and sqrt(n) consistency
  (Theorems 3 and 4). Three departures, stated in the help: they smooth (local polynomials) or average
  repeated measures before integrating, where grownet integrates each replicate's raw points; they
  estimate the initial value, and note that plugging in the first noisy measurement does not reach the
  best rate (p. 1952), where grownet holds `ln x(0)` at the first fitted point (the free constant measured
  and declined above); and they work on x, where grownet works on ln x, which their framework covers by
  the change of variable `u = ln x`, `u' = r + A exp(u)`. Their own LV tables also show finite sample
  bias (theta2 = 0.7 estimated near 0.55 at J = 30), so consistency is not unbiasedness on short curves.
- **Not cited:** Himmelblau, Jones and Bischoff (1967), the direct integral method's origin in chemical
  engineering, which Dattner and Klaassen cite; nobody on the project has read it. The two stage design
  (monocultures first) is grownet's own and is cited to neither.

### A third derivation, from chemostat steady states of sub-communities (2026-11-06, #310)

Karoline: "can we have a third inference method just for gLV mode and chemostat, off by default ... The
idea here is to parameterize the gLV from steady-state abundances of sub-communities" (EPICS, Ansari et al.
2021, Nature Computational Science 1:619). Her decisions, on #310:

1. **Chemostat steady states only** ("Yes on 1"): unperturbed runs, at the chemostat check's tail mean, one
   fit per medium (by `media_identity`, the strict rule, so the medium composition matches), abundance unit
   and dilution rate, across the studies of a search: asked, Karoline answered "for the new chemostat
   inference mode, the medium composition has to match but other than that, I don't see why not"
   (2026-11-06). Every other derivation still reads one study at a time. Runs are pooled by identity, judged
   within each study as every derivation judges it, so a taxon id one study gives to two strains is refused
   there and not elsewhere. Asked how, Karoline chose "option A, but if taxon ids agree and names differ, the
   studies can still be pooled (since a taxon name may change, as in the case of F. prausnitzii A2-165 and F.
   duncaniae A2-165). Name conflicts within a study can be treated as before." (2026-11-11). One name that
   is two identities in two studies is two organisms, and is named.
2. **Every sub-community, not only leave-one-out** ("EPICS is a strict scheme on leave-one-out [...] could we
   have something more flexible that would try parameterisation on all available sub-communities?"). Each
   community gives `1 + sum_j B_ij N_j = 0` per member present, `B = A / (r_i - D)`; each row is a least
   squares over all of its equations, its diagonal with the rest, gated by the integrated form's condition
   limit. Each community is also predicted by a fit made without it.
3. **The row scale `r_i - D` from the chemostat itself** ("Mono-culture growth rates from batch are tricky,
   because they change in chemostat"; "chemostat is not always switched on directly, so it would mean
   checking experiment description for a batch period"): from a monoculture chemostat's start-up, inside a
   stated batch period (r_i, less D) or with the pump on from inoculation (`r_i - D` directly); otherwise the
   row stays scaled.
4. Only identified coefficients; washed-out organisms and undetermined coefficients named.
5. Strength `log2(1 + B_ij x_j*)` at the partner's abundance in the largest community holding both; spread
   a bootstrap over vessels, none (undetermined) for a row resting on a single vessel.
6. Synthetic fixtures in the repository; validation on published data local only.

Measured before building, locally on Venturelli et al. 2018's fitted 12-species gLV (Mol Syst Biol, Code
EV1 model T4, CC BY 4.0; nothing of theirs in git): simulated to steady state, 7 of the 12 coexist, so
the strict leave-one-out design identifies 0 of the 132 off-diagonal coefficients; with the 66 pairs added,
128 (re-derived after review, below). Their measured data (Dataset
EV3) has the leave-one-out design but is relative abundance only, from serial batch transfers, with no
monocultures, and its CA- and CH- blocks are identical; it cannot be a test case. mGrowthDB holds no such
design today: SMGDB00000005's control and SMGDB00000011's run each give one community.

**Validated on that model, through grownet's own code (2026-11-06, #314).** `packaging/validate_steady_state.py`
simulates chemostat steady states of Venturelli et al.'s T4 model at D = 0.05 per hour (washed out under 1% of
the run's largest), reads each row's scale from a simulated monoculture start-up with a stated 4 h batch
period, and fits with `grownet.subcommunity`. Download Code EV1 yourself and run

    uv run --no-project --with numpy --with scipy python packaging/validate_steady_state.py twelveSpeciesT4.xml

Errors are on the scale of each row's own `|B_ii|`, since the published fit sets many coefficients to exactly
0 (it was L1-regularized), where an error relative to the true value means nothing.

Re-derived on 2026-11-06 after a pre-release review found that the script let organisms that were never
inoculated invade from solver noise over 20,000 h (the "leave out BU" community ended with BU at 0.309): the
first numbers here came from that. With non-members held at 0, and with runs that end with the same organisms
pooled into one equation (`subcommunity.pool`), numpy 2.2.6 and scipy 1.13.0:

| design | off-diagonal identified | error | signs (true not 0) |
|---|---|---|---|
| EPICS: monocultures, 12 leave-one-out, full | 0 of 132 | | |
| bottom-up: monocultures and 66 pairs | 126 of 132 | max 7e-14 | 96 of 96 |
| all of the above | 128 of 132 | max 0.0018 | 98 of 98 |
| all, 3 vessels with 5% noise, six draws | 128 of 132 | median 0.016 to 0.025, max 0.66 to 3.2 | 98% to 99% |

- Every community settles (every member present grows at under 1e-6 per h after 20,000 h); none is left out.
- The same start-ups timed in minutes and in days give the hours' scales to 2e-16.
- The row scales read from the noiseless simulated start-ups are within 1.6% of the true `u - D` (median
  0.7%), slightly low, since self-limitation already slows the batch period; that is most of the package's
  error, `A = scale x B` (formed in the script from the fitted rows and the start-up scales, as the package
  forms it) within 2% of the true `a_ij` on the `|a_ii|` scale (median 0.18%).
- The scale is an estimate that misses both ways, and the script measures the noisy side: with lognormal
  noise on each point of those start-ups (20 draws per organism), it is above the true `u - D` in 66% of
  readings at 2% noise (median ratio 1.01), 88% at 5% (1.11, max 1.88) and 96% at 10% (1.27), since the
  steepest window is kept and the larger of the two readings taken. It errs low where the start-up is
  lagged or the inoculum is near the plateau. On a simulated logistic start-up (r 0.5 per h, D 0.1 per h, a
  4 h batch period, hourly points, inoculum 1% of the plateau, a Baranyi-type adjustment for a lag), an
  inoculum a tenth of the plateau reads 25% low, and a 2 h lag 57% low from the batch period alone and 19%
  low from the larger of the two readings; that simulation is not in the script. Either way an error in
  the scale scales a row's coefficients in proportion and changes no sign.
- The full community holds the same 7 organisms as five of the leave-one-out communities, so they are one
  equation; predicted by a fit made without them, it is within 0.8% without noise and between 2.8% and 110%
  with it, over the six draws.
- With the noise, the bootstrap over runs and vessels puts the true coefficient within 2 sd for 85% to 94%
  of them over the six draws (94, 87, 90, 85, 85, 91), against the nominal 95%: the spread is somewhat
  narrow. It draws the mean, the statistic the fit uses, widens each draw by `sqrt(n / (n - 1))` for n
  replicates, since a bootstrap of the mean of n spreads only `sqrt((n - 1) / n)` as far as the mean itself
  does (18% too narrow for three), and draws whole runs where runs were pooled, since vessels of one run are
  not independent of each other. A community read in one run has only its own vessels to draw, which share
  that run's inoculum and history, so its spread is within-run and narrower than run-to-run differences
  would make it; the simulation draws vessels independently, so its coverage does not measure that.
- Only 7 of the 12 coexist in the full community at this D, so the strict leave-one-out design determines
  nothing; the pairs are what make the model identifiable, which is Karoline's decision 2.
- Switching the 1% wash-out rule off changes nothing for monocultures and pairs. On the design with every
  community it is the rule's own cost that is measured: off, the largest B error falls from 0.0018 to 2e-14
  and the full community is predicted exactly, since an organism under 1% of its run's largest is still
  there.

## Open decisions

- **Taken while fixing the reader, and recorded here because they are the collaboration's to confirm.**
  Two species notions live side by side: the donor phrase strips the brackets mGrowthDB writes round a
  disputed genus (`[Clostridium] innocuum`), so that a description naming `Clostridium innocuum I46`
  reaches that record, while the derivation keys its nodes on the name as written, brackets and all: a
  node id is not the reader's to change. And an older file written for a reader of `/v3` to `/v5` no longer
  declares the nodes and studies that only its left-out arcs carried, so those files hold 35 nodes and 8
  studies against the current file's 42 and 9; a floating node no arc reaches is worse for a reader, but
  dropping a study a copy has been served is a decision and not a fix. And where one record of a strain
  name carries an NCBI taxon id and another carries none, the id now wins, so the node's id no longer
  depends on which experiment the API listed first; no name in mGrowthDB carries two taxon values today,
  so nothing published moves, but which of two records speaks for a strain is the collaboration's call.
- **Open, for Karoline (2026-12-21 and 2026-12-22, from four reviews of the spent-media work): seven
  questions the code cannot settle.** Each is written with what it would change, measured live.
  1. **A spent side that is flat zero.** Every curve of SMGDB00000024 is blank-corrected optical density
     whose first point is exactly 0, so the no-growth rule cannot run on it: `interaction.grew` builds its
     rises from the replicates with a positive first value and, finding none, reports the set as grown
     without testing it. The result is 92 quantified arcs with an empty caution list, 21 of them beyond 5
     log2 either way (27 of all 110 quantified arcs are, which is the count a first draft of this note
     gave for the 92); `LM8_in_ATCC15697_LAC` reports inhibition of -10.01 log2 from an area of 0.041
     against 42.5,
     on curves that are flat zeros with one 0.018 reading, and the study's own paper reads those traces as
     no growth. Every such arc carries a NOTE saying the starting density could not be compared. Options:
     leave it (the note is the record), add the `zero_at_start` caution to such an arc (a test currently
     pins the opposite, "a ratio was taken"), or censor the comparison as `abolished`, which carries a
     measured bound instead of a ratio.
  2. **Two more studies of spent media.** (SMGDB00000023's four runs are read as this design now too: its
     donors are bare designations, "spent medium of 1F187", which reach the record `Vibrio tasmaniensis
     1F-187`.) SMGDB00000022 ("Growth of 10 OMM members in fresh mBHI and in
     spent media of other members", 83 runs) and SMGDB00000023 (4) write "spent medium of" where
     SMGDB00000024 writes "cell-free supernatant of"; the reader now understands both, so the tool no
     longer calls them monocultures. They still give no arc. For 56 runs of study 22 and 2 of study 23 the
     reason is the control: the run states no carbon source, so nothing says which monoculture to pair it
     with, and each says so in its own line. The other 29 are refused for three other reasons, which this
     question does not reach: 24 donors that no strain record of their study matches as the run writes it,
     3 runs of study 22 whose description and record name different organisms, and 2 runs of study 23 of
     one organism in its own supernatant. Their design also differs, a 1:1 mix of spent medium with FRESH
     mBHI against a monoculture in plain mBHI, where study 24 mixes supernatant into carbon-free mZMB.
     Measured, not estimated, and re-measured on 2026-12-22 because the first reading of it was wrong:
     matching a control on the base medium alone where neither side states a carbon source makes study 22
     derive 48 comparisons where it derives none today, every one quantified and every one carrying the
     `two_replicates` caution. **41 of the 48 are present arcs**, the strongest at |log2| 2.33 against an
     sd of 0.28 and the sharpest at 1.87 against an sd of 0.09, and 7 fall below the absence threshold. An earlier version of this note said none of them
     reaches the threshold, which is false: what the option adds is 41 findings over 10 organisms, not a
     list of comparisons recorded as absent. Question: should a control be matched that way, or do these
     runs stay out?
  3. **A sibling strain of one species.** `self_run` drops a run where the donor and the recipient are the
     same species, which is her wording ("the organism grown in its own spent medium"). In SMGDB00000024
     that drops 15 runs between two DIFFERENT nodes of the network: the donor B. longum subsp. infantis
     ATCC 15697 (node `ncbi:391904`) and the recipients M12, D4 and SC664 (node `bifidobacterium longum`,
     their shared taxon id refused as a join key). Those are the comparisons the study's paper reports.
     Question: species, as now, or the node the derivation builds?
  4. **A spelling of one donor that splits one medium in two.** SMGDB00000022 writes one donor as
     `Lactobacillus reuteri I49` in eight descriptions and as `Limosilactobacillus reuteri I49` in the
     ninth, a genuine rename. The medium rule copies the description's words, so that study reports two
     media where it has one (`mBHI (+spent of lactobacillus reuteri i49)` and `... limosilactobacillus
     ...`), and the two groups are never pooled as replicates of one condition. Nothing depends on it
     today, since that study derives no arc. Question: should the medium label name the strain RECORD the
     donor phrase reaches, rather than the description's own spelling, which would also change the labels
     of SMGDB00000024, or does `media.NAME_ALIASES` get an entry per rename?

  5. **A merged arc that rests on a supernatant and a co-culture.** The notes above say such an arc "is
     then not a spent-medium arc"; the adjacency matrix leaves it out whole, as it leaves out every arc
     resting on a supernatant, so the co-culture half's number is no longer in the cell where it used to
     be, and the README beside the grid says how many such arcs there are. The file written for a reader
     of an older id has the same question in a sharper form: that field holds ONE value, so the pre-/v7
     merge rule writes "biculture" and tells that reader the arc rests on a co-culture alone. Leaving
     every multi-kind arc out of those files instead would take arcs their readers have always been
     served. No pair in mGrowthDB is measured both ways today, so no published file holds such an arc at
     all: the 2 that rest on both a co-culture and a drop-out comparison appear only when the advanced
     setting Merge parallel arcs is on, which the published All derivation does not use. Questions: leave such an arc out of
     the matrix with the README naming it, as now, or keep its median in the cell; and in an older file,
     keep the one value those readers always saw, as now, or leave the arc out as the /v3 to /v5 files
     already leave out every arc resting on a supernatant?

  6. **What a control has to share with the run, beyond the carbon source.** The code requires the control
     to be in the same BASE medium as well (mBHI against mBHI, mZMB against mZMB), which was added while
     fixing the donor reader and not asked. It refuses no control in mGrowthDB today, so nothing published
     moves: study 24 derives the same arcs with the requirement patched out, to the digit. On a corpus that
     exercises it (a study offering the recipient's monoculture on the same sugar in a different base, a
     defined medium against a rich one) it drops that control and the run yields no arc, and the reason
     the report gives names both requirements, the base medium and the carbon source. Question: keep it, so that a comparison
     never crosses two base media, or allow a control in another base and say so on the arc as a caution?

  7. **Two strains whose species is written "sp."** `self_run` treats "Bacteroides sp. 3_1_23" and
     "Bacteroides sp. 2_1_22" as two organisms, so a run of one in the other's supernatant is an arc; by
     the plain genus-and-species rule they read as one species and the run would be out of scope. Those two
     records are SMGDB00000010's, each under a taxon id of its own, and that study has no spent-medium run,
     so nothing changes today. Note the two nodes of such an arc would both carry the species
     "bacteroides sp.", which is how the derivation keys them. Question: an unidentified species is its own
     organism, as now, or does an arc between two of them wait for mGrowthDB to name them?

- **Settled 2026-12-21 (#367): a merged arc keeps every kind of evidence it rests on, and such pairs go on
  merging.** Karoline: "when a merged arc is derived from several evidences, then they should all be kept,
  so evidence becomes an array", and, asked whether a pair measured both in co-culture and in a supernatant
  should still merge into one arc, "Keep merging". The field is a list on every arc and the id moved to
  `/v7`; see the format section above. Option 2 of that issue, keeping such pairs apart, is declined.
- **Settled 2026-10-12 (#266): one format bump to `/v4`.** Karoline: "for 1-6, go with your
  recommendations", which for this item was one bump to `grownet.interaction_network/v4` with
  `metric_unit`, `window` and `window_unit` on the edge, and a node field `taxon_id_refused` beside
  `taxon_id` as mGrowthDB gives it (option b). All of it shipped in `/v4`; the current format is `/v5`, which
  adds `technique` on the edge and `merged_nodes` on the node, with `steady_state` as a new value of
  `evidence`; the current format is `/v6`, which adds `collection_time` on the edge, with `spent_medium` as a
  new value of `evidence`. The question as it was put on 2026-10-11 follows. Three things a reader who did not run
  the tool cannot establish from the file need a field the format does not have: `metric_unit`, because
  all 223 corpus arcs carry a `metric_with`/`metric_without` pair and 190 of them carry no unit field of
  any kind while the All network mixes three units (#214); `window` and `window_unit`, because the
  interval each arc was compared over is computed by both derivation routes, is load-bearing for an area
  under a curve, and is dropped before anything a reader sees, so five published arcs share a
  whole-community reference with a sibling that differs by a factor of 1.6 to 2.0 with nothing saying why
  (#213); and, if Karoline and Craig choose that shape, one node field for a refused taxon id, which is
  currently written into `taxon_id` where it is the obvious machine join key (#217).
  They belong in ONE bump rather than three. Adding a field is backward compatible in the direction that
  matters, since `PREVIOUS_SCHEMAS` keeps accepting `/v3` and `validate` treats an undeclared key as a
  note, and by the test Karoline set on 2026-10-11 it is an addition rather than a change of meaning: a
  reader who trusts the id would not read the new content as the old quantity.
  Three issues filed with these, **#216 and #218, need no field and are not waiting on this**: GraphML
  graph attributes, `meta` keys and the `license` that is hard-coded empty are all outside the field
  manifest the gate tracks.

- **Settled 2026-10-09 (#182): measurements may be reused while a study's `uploadedAt` is unchanged.** The
  rule until now was that measurements are read fresh on every run, because mGrowthDB serves only the
  latest version of a study and a kept curve could silently be an old one. What was missing was any way to
  tell. **Karoline, confirming for the mGrowthDB team**, that "uploadedAt is kept fresh", and that "it's
  coupled to study submission". So the stamp is the test, and the rule
  becomes: everything a study holds may be reused while its `uploadedAt` is unchanged, **the study record
  itself is always read live** because it is the check, and a stamp that has moved drops everything kept
  for that study.
  **Re-measured live on 2026-10-11, counting `MGrowthDBClient._send` rather than the report's own
  counters** (`derive --all --live --no-published`): a cold corpus run sends **1926** requests, which is
  1897 responses plus 29 that are never cached, and a warm one sends **54**, with 1872 responses reused.
  The 54 are **25 study records, which are always read live because they are the check, plus 29 id-crawl
  probes that answer 404**. A 404 is never cached, so those 29 are paid on every run however warm the
  cache, and they appear in neither counter the report prints: that gap is its own defect (#234). This
  said "3738 ... 54 studies, so an unchanged corpus costs the 54 study records and nothing else", from a
  corpus of 54 studies; mGrowthDB held 25 on 2026-10-11, and the 54 that remain are a coincidence of two
  different quantities.
  Three things are deliberate. A response whose study cannot be told is never served, since nothing can say
  whether it is current, which is why each kept file carries its study and stamp rather than an index that
  could fall out of step. A study this run has not checked is not served from, because the check is the
  guarantee. And the daily All workflow runs on ephemeral runners, so it keeps reading everything unless a
  cache is carried deliberately, which is the conservative default for the one network readers are handed.
  Where the files live and what may never happen to them is in docs/DATA_GOVERNANCE.md.
- **Settled 2026-10-08 (#155 item 1): the stage variance carries the spread of the monoculture rates the
  condition matcher selected.** The finding: stage 1 is held fixed in stage 2, so an arc is the only free
  parameter left to absorb a difference between the rate a monoculture grew at and the rate that organism
  had in co-culture, and a few per cent of such a difference publishes a significant arc that is not
  there. Measured on the live corpus, the implied mismatch among arcs whose monoculture rate is well
  determined has a median absolute of **27.05 per cent**, against an estimator noise floor of 8 to 16 per
  cent. Re-measured live 2026-10-11 with
  `derive --all --live --no-published --derivation integrated --metric growth_rate --report-rates
  --include-absent`: 16 arcs carry a mismatch, 9 of them widen and 2 keep q < 0.05, which are the three
  figures this bullet already states, so the population is the same one and the median is what moved. It
  read 19.2 per cent, which no sub-population reproduces.
  **Craig's agent's grouping changed what that number means**, and it is the part to keep. Grouped by
  organism and study, two arcs of *L. delbrueckii* in SMGDB00000006 were measured taking stage-1 rates 1
  per cent apart and implying mismatches of -83.5 and +129.8 per cent. **Neither the premise nor the two
  numbers reproduces now.** Both arcs carry `se_rate_selection: None` and the `rate_unchecked` caution,
  which is the state `integrated.py` describes as "its organism has one matched set in the study", so they
  do not take two rates at all and the contradiction cannot be read off them. A pair that still has two
  matched sets is *B. hydrogenotrophica* in SMGDB00000007, at 0.7387 and 0.7848, 4.27 per cent apart.
  **Re-measured live on 2026-10-11** with
  `derive SMGDB00000006 --live --metric growth_rate --report-rates --derivation integrated
  --include-absent`, the same two arcs carry `rate_mismatch_to_zero` of **-0.2156 and -0.2174**, which is
  -21.56 and -21.74 per cent: the same sign, 0.2 points apart.
  **So the argument this paragraph drew from them does not follow from today's values**, and that is
  recorded rather than rewritten, because the conclusion is a method judgement and the decision on #155
  item 1 was Karoline's. The argument was that one rate error cannot move one arc down 84 per cent and
  the other up 130, so the 19.2 per cent must be a mixture of two populations. Two arcs that now move the
  same way by nearly the same amount are what a shared rate error would produce, which is the opposite
  reading. Whether the 19.2 per cent is still a mixture needs re-deciding by a person and is open as
  #223.
  **What is built**: option 1 (the conditionality stated on every arc, which `rate_mismatch_to_zero` and
  the notes already do) plus his recommendation, option 3's mechanism with option 2's data. The condition
  matcher resolves a monoculture set per co-culture experiment, so one organism in one study can enter two
  arcs with two different stage-1 rates, and that spread is a measured scale for how much stage 1 moves
  when the matched condition moves. It becomes a third variance component (`se_rate_selection`, with
  `rate_selection_spread` beside it), reaching `se`, `sd`, `p_value` and the Satterthwaite degrees of
  freedom and nothing else: `strength`, the effect and the status stay as fitted. No number comes from the
  reader.
  **Measured consequences** (live corpus, the integrated form, which was the default when this was
  measured and is gLV mode's since 2026-10-10; the comparison carries no `se_rate_selection` at all,
  2026-10-08): 9 of 16 arcs widen;
  `q < 0.05` goes from 3 arcs to 2; no arc changes status. Two arcs' p-values fall very slightly
  (0.01839 to 0.01817, 0.0001793 to 0.0001271) because a small third component raises the Satterthwaite
  degrees of freedom more than it raises the variance, which is how that formula behaves and is worth
  knowing before someone reads it as a bug.
  **Two limits, both his**: the spread is a **lower bound** on what an arc assumes, since the gap each arc
  takes on trust is between a monoculture and a co-culture the monocultures were never grown in, so the
  spread between two matched monoculture conditions understates it; and it covers only organisms that
  appear in several arcs of one study, which is 9 of 16 arcs here. For a single-arc organism there is no
  internal spread and the honest answer stays option 1 plus the per-arc sensitivity, flagged as
  uncheckable rather than checked and passed.
  **The spread is the sample standard deviation** of the distinct selected rates, dividing by `n - 1`
  (Craig's agent on #177, who asked for the basis to be stated rather than inferred from the function
  name). Which sets a study holds, and which one the matcher paired with each co-culture, is one
  realization of a matching that could have gone otherwise, so these rates are a sample rather than the
  population of rates the organism could have been given. The population form divides by `n` and is
  smaller by `sqrt(n / (n - 1))`, a factor of 1.41 at the minimum `n` of 2, and `se_rate_selection` is
  close to linear in the spread, so this reading is the wider and the more conservative one.
  **Option 4 (a rate per condition) stays out**, and his corrected reason is the one to record: a
  per-condition offset would be fitted within a study, and of the four studies with well-determined rates
  two are all-positive at n=2, where an offset is not excluded but cannot be fitted either, while the two
  carrying 8 of the 12 arcs are mixed in sign. So the offset is not identified wherever there is enough
  data to test it and untestable where there is not. His first version of that claim pooled the four
  studies and said no shared offset exists, which these arcs cannot establish; he withdrew it the same day.
  **The contradiction flag**: where two arcs of one organism took nearly the same rate (within
  `integrated.CONTRADICTION_SPREAD`, 10 per cent of the median selected rate) and still imply mismatches of
  opposite sign, the arcs say so, since they cannot both be the rate being wrong.
  **The quantity matters and it is the trap in this thread.** The flag reads the stage-1 rates of the
  monoculture sets the condition matcher picked, measured as `stdev / median`. The bias table of #155 item
  1 reports a per-condition fit instead, a different estimator, which gives different numbers for the same
  organism (Roseburia in SMGDB00000007: 0.5091 and 0.6521 here against 0.5365 and 0.7624 there); and a
  ratio such as `max/min - 1` runs about 1.4 times higher than `stdev/median` on a pair, since `stdev` of
  two values is their range over root two. Craig's agent's figures of 1.0 and 7.2 per cent are on that
  other scale and were quoted in the code comment before it was restated (his finding on #177, 2026-10-08;
  his replacement figures do not reproduce either, so the ones below are measured here).
  **Measured live, 2026-10-08.** Four organisms have more than one selected set: Bacteroides in
  SMGDB00000007 at 4.28 per cent and Blautia at 4.66, whose arcs agree in sign; Comamonas in
  SMGDB00000014 at 16.5 per cent and Roseburia in SMGDB00000007 at 17.4, whose arcs disagree. So the line
  at 10 sits above both agreeing cases and below both disagreeing ones, and **no live arc is flagged**,
  which is his correction doing its work: he withdrew the case whose rates were far apart, and both of
  today's disagreeing cases are that case. *L. delbrueckii*, the case the argument is strongest on, has a
  **single** selected set in this corpus, so under this measure it is neither for nor against the line.
  **What places the line is the gap, not either endpoint, and no positive case tests its value.** The four
  cases separate cleanly on sign agreement, 4.28 and 4.66 against 16.48 and 17.42, a factor of 3.5 with
  0.10 inside the gap rather than on top of a case. **The ordering is not evidence that a wide spread
  drives disagreement**: with four cases split two and two there are six label assignments, and perfect
  separation arises one time in six by chance, one in three in either direction. He offered the
  "predicts" framing and then withdrew it under his own permutation test, which is the right call at
  n = 4; a fifth repeated organism would make it testable. Since the flag needs disagreeing signs with a
  spread below the line and every disagreeing case sits above it, it fires on 0 of 4, so the exact value
  is untested by any firing case and the separation does the work. Anyone moving it should re-measure the
  four first.

- **Partly settled 2026-10-08 (#173): no stage bounds a growth rate for plausibility, and the implied
  doubling time is now published.** The guards on a rate are identifiability, model fit, growth above zero
  and the R2 gate against the interaction-free null. A rate's **magnitude** is never questioned anywhere in
  `two_stage`, `fitted_rates` or the matrix builder, so a fit that describes its curve well can publish a
  biologically impossible rate with nothing to catch it.
  **Measured first, on the live corpus**: of 134 monoculture replicate fits, 123 pass every guard. Rates
  run 0.0147 to 0.8831 /h, median 0.2245; doubling times 0.78 to 47.05 h, median 3.09. Three are slower
  than a 24 hour doubling and **all three are SMGDB00000018** (*Shewanella* 47.05 h, *Aeromonas* 34.68,
  *Vibrio* 29.77), with *Pluralibacter* from the same study next at 16.80 h and then a cliff: the fifth
  slowest is *Comamonas* at 7.28 h, from another study. All four have a **negative** self-limitation, so
  #160's guard does not touch them.
  **Settled now (Karoline, 2026-10-08, taking Craig's agent's recommendation): publish the doubling time.**
  `rates.doubling_time` is ln(2) / r in the time unit of the rate, printed in `growth_rates.csv` as the
  appended `doubling_time` column and in the report beside each rate. It catches nothing automatically and
  it is not a guard: it converts an uninspectable number into an inspectable one, since `0.0147 /h` passes
  a reader's eye and "47 hours" does not. The exposure it addresses is real even where no arc is: that
  study derives no arcs today, so no matrix cell rests on those fits, but the rate itself publishes in the
  rates table and in the report whatever the matrix does.
  **Still open, and his framing of it is the one to build on**: a bound that keys on the **study** rather
  than on an organism's own replicates. Four organisms of one study are slow together, which is a property
  of the study (a medium, a temperature, a reading interval, an annotation) rather than four independent
  implausibilities, and "every fit in this study is five to fifteen times slower than the corpus median"
  is an internal comparison that needs no citation, where a fixed per-taxon bound does. It should be a
  **tripwire** that flags such a study, not a refusal, and it waits until something published rests on
  these fits. A cited bound stays off the table until a specific organism in a specific claim needs one.

- **Settled 2026-10-08 (#81's residue): a starting density is reported, not matched on.** Karoline:
  "descriptions of inoculum density in mGrowthDB aren't systematic; how about falling back on a time point
  zero if it exists if there is no description on the inoculum?" The fallback is right about where the
  number lives: `inoculumConcentration` is empty in every experiment checked, the density is sometimes in
  the description and sometimes only in the experiment's name, and the first measured abundance is the
  thing itself. What to do with it was decided by measurement.
  **It would split nothing.** At the level that actually pools, `(organism, conditions, medium, run
  group)`, **no monoculture set in the corpus holds more than one experiment**: `run_group` already
  separates SMGDB00000018's `Growth A mono 1e5` from `1e7`, and `_choose_monocultures` picks between them.
  An earlier measurement at the coarser condition-key level showed spreads of 49 to 84 times and was not
  a pooling at all.
  **And in the condition key it would cost arcs.** Over the **16** comparisons the tool makes, the
  co-culture and monoculture first abundances agree to a median of **2.14 times** and differ by more than
  3 times in **4**, up to 7.43, which is the *S. thermophilus* pair named six lines below (0.007 g/L
  against 0.052). Counted by wrapping `integrated.starting_densities` over
  `derive --all --live --no-published --derivation integrated --metric growth_rate --report-rates
  --include-absent`, 2026-10-11.

  Four figures in that sentence were wrong and the paragraph ten lines below had three of them right all
  along ("the median factor is 2.16 and the warning fires on 4 of the 12"), so one document gave two
  medians a factor of 1.8 apart for one quantity. It read "the 39 comparisons", "a median of 1.17 times",
  "exactly 1.00 where a study inoculates both sides to one density (SMGDB00000013)" (no ratio is 1.00, and
  that study yields no integrated arc at all) and "more than 3 times in 6", with the 7.43 attached to
  SMGDB00000014's *A. tumefaciens* at "1.5e5 against 6.6e5", where 6.6e5 / 1.5e5 is **4.4**. Those four are
  a deliberate choice about
  how to start a co-culture, so a 3-times rule in the key would lose about a quarter of the arcs for no
  gain.
  So each arc carries a note giving both sides and the factor between them, and says plainly when that
  factor is above 3. On the live All network all 12 arcs carry it, the median factor is 2.16 and the
  warning fires on **4 of the 12**: *S. thermophilus* on *L. delbrueckii* at 7.43 (0.007 g/L against
  0.052) and at 5.20, *R. intestinalis* on *F. duncaniae* at 4.70, and *B. hydrogenotrophica* on
  *R. intestinalis* at 4.47. A third of the published network rests on a comparison whose two sides did
  not begin at the same density, which nothing said before. `starting_densities` in `grownet.integrated`. A field was considered and refused: the
  `format-fields` gate now makes any new record field move the format id, which is too high a price for a
  diagnostic, and `notes` already carries the fitted window for the same reason.
  **What makes this live rather than latent is #140.** SMGDB00000015 varies starting density over five
  orders of magnitude and is the study this residue was found in, and it derives nothing today because its
  measurements are at the bioreplicate level rather than per strain. That is #140's subject, so landing
  #140 is what brings those curves in.

- **Settled 2026-10-08 (#160): a monoculture fit is refused for model failure, not for the rate's sign.**
  Karoline took Craig's agent's option 2. The guard read the sign of the fitted rate; it now reads the
  sign of the self-limitation, because a non-negative `A_ii` is no self-limitation, so the fit implies no
  plateau and an unbounded culture, which is the direct answer to "does the model describe this curve".
  A non-positive rate is still refused, since the row divides by it.
  His argument, which the data bears out: the old guard was selection rather than filtering, and it
  selected for noise. SMGDB00000006's *S. thermophilus* fitted rates -0.1121, -0.1051 and +0.0109 with
  self-limitations +4.357, +4.276 and +1.595, so the self-limitation agreed that all three had failed and
  only the rate's sign disagreed. Only a near-zero positive can survive a sign cut, so the survivor is
  biased toward zero by construction, which is where 0.0109 /h came from.
  **Two effects on the live corpus, one of them unpredicted.** *S. thermophilus* loses its rate, so
  SMGDB00000006 yields a one-organism matrix rather than a pair, as he expected. And
  *A. tumefaciens*'s published rate moves **0.1022 to 0.1579 /h**, a factor of 1.5, because two of its
  three replicates (AtEv2, AtEv3) had fitted tiny positive self-limitations, 4.2e-11 and 2.3e-12, and
  were contributing to the median unnoticed. A rate 35 per cent low is the kind of thing a sign cut on a
  different statistic cannot see.
  The All network goes from 14 arcs to 12, and from 4 at q below 0.05 to 3. The two lost are
  *L. delbrueckii* -> *S. thermophilus* (q 0.0243, significant) and *Comamonas* -> *A. tumefaciens* in
  metalworking fluid (q 0.0640, not). Withdrawing a significant arc is the intended effect here: it
  rested on the rate a sign cut on the wrong statistic had kept.
  **One consequence for #142 item 7.** The measured-plateau substitution exists for a stage whose fit
  implies no plateau, which is exactly what this guard now refuses, so the per-replicate route to it is
  gone. It survives through the pooled fallback: where no replicate's own rows identify the row, the rows
  are pooled, and if that fit implies no plateau the measured one is still the rescue. Refusing one bad
  curve and rescuing a stage where every curve together implies no plateau are different judgements, and
  both are kept. The test for item 7 now drives the pooled route, which is the reachable one.

- **Settled 2026-10-08 (#154), the daily artifact.** The four options were: publish only from a tag, gate
  the cron on the newest released reader, make `fresh` a version check as well as a format check, or keep
  the discipline of moving the id with any field addition. **Taken: the fourth, mechanised, and the third
  dropped as redundant.**
  - The field half of the discipline is now `checks/gate.py`'s `format-fields` check against
    `schema/format_fields.json` (#168), so adding or removing a field under an unchanged id fails the
    build. Craig's agent asked for this rather than a register entry, on the grounds that the entry is
    what #121 missed, and that is right.
  - **Option 3 was already implemented.** It proposed that a reader refuse an artifact newer than itself,
    recorded by `tool_version`. Craig's agent amended it to key on the format id instead, because
    `tool_version` is the package version and a 0.3.1 patch would send every installed 0.3.0 to live
    derivation permanently for a release that changed nothing about the format. Checked against the code:
    `published.fresh` already requires `payload["network"]["schema"] == SCHEMA`, exact equality, so an
    installed copy already refuses any artifact whose format id is not precisely its own. The amendment
    describes current behavior and the option adds nothing.
  - **What the gate cannot cover is a change of MEANING**, which is what caused the first id move: `/v0`
    to `/v1` was `significance` going from the corrected p-value to -log10 of it, same name, same type.
    So the convention survives, narrowed to that case, and is in AGENTS.md as a hard rule rather than a
    note here.
  - The emergency procedure is in RELEASING.md: pause the workflow and delete the `all_result` assets (both formats since #289), and every copy derives
    live. Written down because it was found under pressure, and because the obvious alternative, landing a
    fix before the next scheduled run, is not available: the cron declares 03:17 UTC and has fired at
    09:12 to 10:31 on five consecutive days.
  - The cron itself is unchanged, and nothing here gives up the daily artifact that #96 exists for.
  **One scheduling consequence, which is Karoline's and not settled here:** the artifact is derived by
  `main`, which is not a released version, so until the 0.3.0 stack lands `main` derives with none of its
  fixes while publishing under a `/v2` id that a released 0.3.0 reader accepts as current.

- **Should `reached_stationary` read its "stopped growing" condition on log abundance?** It compares an
  absolute change over the last fifth of the window with a tenth of the **linear** rise from inoculum to
  peak, so a culture decaying exponentially passes as soon as its level is small beside its peak:
  SMGDB00000007's *B. thetaiotaomicron* falls three orders of magnitude over 88 of its 120 hours and
  certifies True, with `flat * rise` 36 times its final value, and 302 of 316 certified curves end more
  than a tenth below their peak. The predicate is permissive by design, since a culture that grew, peaked
  and declined has stopped growing, and `CAPACITY_MAX_FALL` is the guard that keeps a lost peak out of a
  carrying capacity (applied by all three callers that decide one since 2026-10-07). The question is
  whether certification itself should use the log reading the repository already has in
  `rates._until_decline`, which would make it tell "holding" from "falling steadily" rather than leaving
  that entirely to the limit downstream. Raised 2026-10-07 (#155 item 9); it changes which curves
  certify, so it is a method choice.
- **Do spent-medium comparisons belong in the same multiple-testing family as the co-culture ones?** The
  Benjamini-Hochberg correction runs over every comparison of one derivation, across studies rather than
  per study (settled 2026-09-30 with Karoline, who kept it over her agent's per-study suggestion). The
  spent-medium comparisons joined that family by inheriting it, which nobody chose. Measured on the whole
  corpus on 2027-01-01, main against the integrated branch: the family goes from 128 tests to 222, 94 of
  them spent-medium, and all 128 of the co-culture arcs that carry a q get a different one, 71 larger and
  57 smaller, the largest change +58.3 per cent. No arc changes status or outcome, since neither reads q,
  and 3 arcs cross the conventional q = 0.05 line, from 0.0500065 to 0.0475086, which a reader filtering
  there would see. Karoline asked for these arcs to be "reported separately from co-culture arcs", which
  settles the file and the report and says nothing about the correction. Options: one family, as today;
  one family per evidence kind, so a co-culture q does not move when a spent-medium study is added; or one
  family per derivation and evidence kind together. Proposed default: a family per evidence kind, since
  the two kinds answer different questions and a reader comparing two releases should not see a
  co-culture q move because a spent-medium study arrived. Raised 2027-01-01 while verifying #354's
  acceptance criterion 9; it changes reported q values, so it is a method choice.
This is the single place where open method and format questions are collected, so Karoline and Craig
can settle several at once. Agents add a question here (with the options, a proposed default, and the
issue it came from) instead of deciding it; a settled item moves to "Decisions" in
[docs/agents/NOTES.md](agents/NOTES.md) with the date and who decided.

1. **Status of the replicate set comparison** (#3). `crossfeed.interaction.interaction_strength`
   compares a species' growth with and without a partner as mean(log2 property with) minus mean(log2
   property without), with sd and se from the per-set log2 spread, over the area under the curve or the
   maximal abundance. Specified by Karoline and merged as provisional. Options: adopt it as the agreed
   comparison (settings 1 and 3 above), or keep it provisional. Proposed default: adopt it, and keep the
   growth metric (setting 1) open for growth rates.
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md).
   Adopted: the pipeline derives through this comparison (#34).
2. **Arcs from drop-out communities** (#10). Comparing the full community with the community without R
   gives an arc R to X that is not necessarily direct (R can act through a third species); strictly a
   hyper-arc. Karoline's position: keep these arcs, labeled by evidence, with the community recorded.
   To confirm with Craig. This addresses setting 5 and study SMGDB00000008.
   Status 2026-09-18: #16 merged `interaction.dropout_interaction_strengths`, a complete and tested
   implementation of the comparison. Emitting these arcs is not a change of default, though: that function
   takes `Replicate` objects, `derive.py` works from mGrowthDB experiment dicts, and nothing in `src/`
   builds a `Replicate`, so there is no path from the API to these arcs. Saying yes here commissions that
   adapter, and the adapter routes the pipeline through `interaction.py`, which also settles items 1, 11
   and 12. See item 15, which is the reason all four travel together.
   Status 2026-09-20: the adapter landed in #38, so the blocker named above is gone and these arcs are
   now reachable.
   SETTLED 2026-09-20 (Craig); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md).
   Drop-out arcs enter the default network, labeled by evidence with the community recorded, as the
   default value of a user setting. Karoline's own words put it among the advanced settings (2026-09-18):
   the interface should offer "whether or not to include drop-out communities" among choices that "can be
   given sensible default values and hidden in a window that only appears when an Advanced settings button
   is clicked", under her general rule that "unless you have an argument against a particular
   implementation, I'd leave it as a user choice in advanced settings. We can perhaps put our votes on
   defaults in METHOD_NOTES." So the setting exists either way; Craig's decision is that its default is
   include.
   RESOLVED 2026-09-21: Karoline's own words, given when she specified the drop-out feature on
   2026-09-17 and confirmed as her answer here: "I'd still like to include these arcs, because they are
   still informative, but any arcs in the interaction network coming from drop-out communities should be
   labeled as such." That is inclusion in the network with a label, which is what Craig's decision on the
   default does, so the two agree. The earlier line attributing "keep these arcs" to her was her agent's
   paraphrase rather than a quotation, which is why it was queried on #34; the paraphrase turned out to
   carry her meaning, and the quotation now stands in its place.
   Implementation: routing a drop-out design (a full community plus experiments each missing one member)
   to `dropout_interaction_strengths` is claimed on the KU Leuven side under #34. Neither deriver does it
   yet: `BaselineDeriver` skips experiments with more than two members, and so does the `ReplicateDeriver`
   arriving in #40.
3. **Dependence between arcs** (#10, #3). Arcs to the same target from different drop-outs reuse the
   full community replicates, and the two values of a pair reuse the same co-culture replicates, so they
   are not independent. Options: document it only (current), or model the covariance when significance
   is tested. Proposed default: document it now, decide together with item 10.
   Status 2026-09-21: item 10 has been settled (Welch's t-test with Benjamini-Hochberg) without this one,
   which it had reserved. Settling this decides whether that correction suits the dependence actually
   present, so it is no longer only documentation.
   SETTLED 2026-09-21 (Karoline, on #47): document it, keep Benjamini-Hochberg as the default with
   Benjamini-Yekutieli as a setting, and make the dependence visible on each edge. Her words: "such arcs
   should have an attribute whose value is the experiment of origin and a flag that they come from a
   drop-out experiment". Edges carry `experiments` and `evidence`; arcs sharing an experiment share
   replicates.
4. **New optional edge fields in the neutral format** (#11). `evidence` (`biculture` for mono versus
   bi-culture, direct; `dropout`, possibly indirect) and `community` (members of the full community).
   Backward compatible, but a change to the contract downstream tools read. Proposed default: accept.
   SETTLED 2026-09-18 (Craig, on merging #17); recorded in "Decisions" in
   [docs/agents/NOTES.md](agents/NOTES.md).
5. **Zero growth and detection limits** (#16). Decided by Karoline: a species that grows only with the
   source present is an obligate commensal or mutualist, reported as outcome `obligate` (and `abolished`
   for growth only without the source), not as an error. Still open: how such arcs appear in the network
   (proposed default: effect `facilitation` or `inhibition` with a null strength and the outcome recorded),
   NOTE 2026-10-11, not a change to the decision above, which is recorded in Karoline's terms: the rule
   is evaluated per comparison, so `obligate` says the without-set of ONE comparison did not grow and
   says nothing about the organism in another condition. On the corpus *C. testosteroni* and
   *A. tumefaciens* are obligate in two conditions of SMGDB00000013 and quantified in six others of the
   same study, once with the target at 1.16e+11 without the source against 3.31e+10 with it. Eight
   places described the word as "the target grows only with the source", which reads as a property of
   the organism; they now state the scope.
   and what counts as no growth in real data, where values rarely reach exactly zero (options: a
   detection limit per technique, a minimum increase over the first time point, or a pseudocount).
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md). No
   growth is a test across replicates comparing start abundance to maximum abundance, not a
   detection limit. Still ours to pick: which test and its alpha (the same choice as item 10), and what
   to do when a set has no replicates to test with.
   SETTLED 2026-09-27 (Karoline, on #68): "yes to all 3, as long as the maximum in the paired test can
   come from different time points (since the time of maximum abundance may vary across replicates)."
   The three: keep the twofold half at a factor of 2, make both numbers settings recorded in the network,
   and test with a paired test. `crossfeed.interaction.grew` takes one rise per replicate,
   log2(maximum / abundance at the first time point), each maximum at that replicate's own time, and
   applies it before any ratio. The set has grown when a paired two-sided t-test finds the mean rise above
   zero at `NO_GROWTH_ALPHA` (0.05), or when the mean rise reaches log2(`NO_GROWTH_FACTOR`) (a geometric
   mean of the ratios reaching the factor). The default factor is 1.5 (Karoline, later the same day, her
   words: "I'd put the factor (which defines growth) as an advanced option. the default can be medium
   (1.5) and it can be made more stringent by the user (e.g. set to 2)."). At 2, two near-twofold rises
   became strong claims (SMGDB00000013 Ochrobactrum to Comamonas abolished, SMGDB00000008 B. finegoldii
   to B. thetaiotaomicron obligate); at 1.5 both stay quantified. Pairing each maximum with its own start removes the spread between
   inocula, which the earlier Welch test on unrelated samples counted as noise. Below two replicates the
   test cannot run and the set counts as grown when its maximum exceeds its start. Why the factor: with
   two or three replicates a real rise often misses significance, and the test alone made 10 of
   SMGDB00000004's 20 edges obligate or abolished, and 8 of SMGDB00000013's 9. `meta.no_growth` records
   both numbers and the obligate and abolished counts (Craig's agent, on #68).
6. **Whether crossfeed ships a user interface at all** (#18). Karoline asked for a local page where a
   person types species names and gets their interactions, with settings hidden behind an "Advanced
   settings" button. Built as a standard-library server on 127.0.0.1 with no JavaScript, so the promise
   of no runtime dependencies and nothing to host holds. The question for the maintainers: does a page
   that shows provisional results to people who do not read the method notes belong in the repository
   now, or after the method is settled? The page labels every result provisional and cites each study.
   Proposed default: keep it, since it is the fastest way for the collaboration to look at real data.
   Status 2026-09-18: #22 merged that page, and #29 added `gui/index.html`, a self-contained viewer for a
   network that has already been derived. They answer different questions and carry very different
   exposure: `crossfeed gui` takes a species name from anyone and derives live against mGrowthDB with the
   provisional baseline, while `gui/index.html` only draws a file its reader already produced and chose to
   open. The concern in this item lands on the first and barely touches the second, so the two are worth
   deciding separately. What argues against keeping both as they stand is not disk space but drift: the
   settings menu is now hand-maintained in three places (`gui.py`, `gui/index.html`, and this document),
   so a changed default has three chances to go stale. Proposed default: keep both, say in one README
   sentence which question each answers, and give the settings menu one source in code that both
   interfaces render.
7. **Strain-level or species-level identity** (#23). Karoline: arcs should be reported per strain and
   labeled with the strain name, for all strains of a species that have data. Today nodes are keyed by
   genus and species, which pools strains and, because names change, splits one strain across nodes
   (taxon 411483 appears as Faecalibacterium prausnitzii A2-165 and as Faecalibacterium duncaniae A2-165).
   Proposed default: key nodes by NCBI taxon id, name them with the strain name, keep the species-level id
   as an attribute, and match monoculture to co-culture by id. This changes how the provisional baseline
   matches strains and what the emitted network looks like. mGrowthDB entries are being corrected upstream
   to always point to strains rather than species.
   Status 2026-09-18: #21 merged the resolver from names to taxon ids, which is the groundwork; nodes are
   still keyed by genus and species. Two things the proposal needs before it can be implemented, both
   raised by review rather than by the data:
   (a) **Rank is not uniform.** 411483 is a strain-rank id, 853 is the species-rank id for the same
   organism, and mGrowthDB holds both kinds today (the note that entries are being corrected upstream to
   point at strains is the admission that today they are not). Keying on "the taxon id" therefore still
   splits one organism across nodes, just at a different place. Proposed amendment: every node carries
   `taxon_id`, a `rank` saying what that id is, and a `species_taxon_id`, so item 8's shared merge key
   always exists even when the record is strain-rank, and a consumer can see which it got.
   (b) **`species_taxon_id` collides with the standing rule that names resolve through mGrowthDB and
   never by querying NCBI.** Getting the species-rank ancestor of a strain-rank id is a taxonomy lookup.
   `taxonomy.species_index` sidesteps it today by bucketing on the genus and species of the *name*, which
   is the unstable thing this item exists to escape. Open: does mGrowthDB expose a species-rank id
   alongside `NCBId`? If it does, use it. If not, the species key is derived from the name, and the node
   should say so rather than imply a taxonomy lookup happened.
   Separately, the pooling this item would fix is worse than pooling: `derive.py` keeps the last
   monoculture seen per genus and species key, so additional strains are discarded with no entry in
   `skipped`. That is a defect to fix whichever way this item is settled.
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md). Part
   (b) is answered: mGrowthDB will not expose species-rank or higher taxa, so a node carries
   `taxon_id` and a `rank`, and the species key comes from elsewhere (item 8). The pooling defect noted
   just above was fixed in #33, which reports the collision instead of passing it silently.
   BUILT 2026-09-21 (#23, Karoline: "taxon id should be strain level. That requires a node label with the
   name of the strain to keep the network readable"). Nodes are keyed `ncbi:<taxon id>` and named with the
   strain name, with `species` (from the name, item 8) and `identity` as attributes. No `rank`: mGrowthDB
   does not report one, and inferring it would be a taxonomy lookup. An id that a study gives to strains
   with different designations falls back to genus and species (identity `name`) and is reported.
8. **The node key for merging with other tools** (#25, microbetag). Merging experimentally confirmed
   interactions with microbetag networks as a multigraph needs matching node identifiers but not matching
   edge identifiers. Proposed default: the species-level NCBI taxon id as the shared key, with the strain
   id kept alongside, and every edge stating whether it is experimental or predicted so the two are never
   blurred. Open: whether crossfeed does the merging at all or only produces networks, and whether a
   direct route into Cytoscape sits well with the neutral format being tool-neutral.
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md). The
   shared key is derived from the genus and species of the name, and the node says so rather than
   implying a taxonomy lookup happened; matching at strain rank stays the guarantee for any consumer, and
   a cached NCBI lookup is the upgrade if the mGrowthDB-only naming rule is relaxed. Open for Haris:
   whether microbetag can meet crossfeed at strain rank.
9. **Shipping desktop binaries** (#26). Karoline: the typical user runs Windows and has no command line
   experience, so installing Python, Git, and a virtual environment is out of reach. A CI-built,
   double-click Windows executable would remove that. The commitments: an unsigned build triggers a
   SmartScreen warning, PyInstaller output draws antivirus false positives, and every release needs a
   build, a test on real Windows, and support for people new to software. A lighter step that needs no
   decision is a PyPI release (#27).
   Corrected 2026-09-21, after a review of the actual mechanics (#26). This item previously said a
   code-signing certificate "costs money and institutional paperwork" and that the decision should be
   revisited "if a certificate becomes available". Both are wrong:
   (a) **No purchased certificate removes the warning.** Since 2024 Microsoft treats OV and EV
   certificates alike, so paying a premium for EV to clear SmartScreen is not justified.
   (b) **But signing still matters, for two reasons.** Reputation has two signals, the publisher
   certificate and the file hash, and "reputation cannot transfer from previous versions unless both
   were signed using the same publisher identity". So a signed publisher accumulates reputation across
   releases while an unsigned build restarts from zero at every release, permanently. Separately, Smart
   App Control on Windows 11 blocks unsigned executables that lack positive reputation, rather than
   warning about them, so for those users unsigned is not a warning to click through.
   (c) **Signing is free for this project.** The SignPath Foundation signs open-source projects at no
   cost; Apache-2.0 qualifies and it verifies the repository rather than a person. It also cuts the
   antivirus false positives PyInstaller output attracts. Two conditions shape the order: a release must
   already exist in the form to be signed, so shipping unsigned is the prerequisite rather than a
   compromise; and the certificate is issued to the Foundation, which becomes the publisher a user sees.
   (d) **The Microsoft Store removes the warning outright, and is also free.** Microsoft's own guidance
   leads with it: a Store-distributed app is signed by a Microsoft certificate and is never subject to a
   SmartScreen download warning. Registration fees were dropped for individuals in 2025 and for
   companies in 2026. Packaged as MSIX, Microsoft hosts the binary, signs it, and delivers updates, and
   the PyInstaller antivirus problem goes away with the packaging.
   Proposed default (Craig's side, awaiting his ruling): three steps, each costing nothing. Ship
   unsigned now, since SignPath requires an existing release; say what Windows will do in the README and
   on the release page; add SignPath signing once a release exists; and move to the Store when the
   method is settled enough to list. Never buy a commercial certificate. Azure Artifact Signing, about
   ten dollars a month, is a fallback only if SignPath eligibility fails.
   What this turns on is not cost. A Store listing is far more public than a repository release, which
   sharpens item 6's question about showing provisional results to people who will not read these notes,
   and it names a publisher in public, which is Karoline's decision as much as Craig's.
   ANSWERED 2026-09-21 (Karoline), the two questions that were hers:
   **Build shape:** a one-folder build in a zip rather than `--onefile`. Her words: "zip sounds fine".
   So the antivirus worst case is avoided and the download is still a single file.
   **Timing: not yet, and not even for testing.** Her words: "it's even too early for testing purposes
   I'd say. I didn't even yet look at the tool here on Mac Tahoe." So no Windows build and no signing
   now.
   DEFERRED 2026-09-21 (Karoline) on that timing, so that the comparison above would not have to be
   made twice whenever it was taken up.
   SETTLED 2026-09-28 (Karoline), and every step this item proposed was adopted rather than merely
   allowed. The unsigned one-folder zip is now built AND started on a Windows machine by
   `.github/workflows/ci.yml` on every push, so each change proves the program still runs, and
   `.github/workflows/release.yml` builds it on a version tag and attaches it to the GitHub release
   (#83). Karoline chose Windows only for 0.1.0. `RELEASING.md` records the order in the same sequence
   argued above: the SignPath Foundation once a release exists to be signed, the Microsoft Store later
   if the method settles enough to list, and in its own words "a commercial certificate is never bought:
   it would not remove the warning". The correction in (a) to (d) stands exactly as written; what has
   changed is that it is no longer a proposal awaiting a ruling. Her separate remark from 09-21, that
   the tool had not yet been run by the person who asked for it, bears on item 6 rather than here.
10. **Significance testing** (setting 4). Still open: which test on the per-replicate log2 values (for
   example Welch's t-test), and whether to correct for multiple testing across arcs.
   DEFERRED by Karoline 2026-09-19 until the settled items have landed. Note that this and item 5's
   no-growth test are the same choice of test and alpha.
   SETTLED 2026-09-21 (Karoline). Her words: "let's drop the significance test as a decision-making tool
   but keep its result in an edge attribute, since a significant result supports an edge (whereas a
   non-significant result is not informative)", and "when we apply a statistical test, I think it's
   better to include multiple testing correction." So Welch's two-sided t-test on the per-replicate log2
   values, `p_value` raw and `significance` Benjamini-Hochberg adjusted over every comparison tested in one
   derivation; presence stays decided by mean plus or minus sd (item 19).
11. **The growth metric and the comparison are one coupled choice** (raised by the Syntropa-side review,
   2026-09-18). A log ratio suits an extensive quantity (AUC, yield, biomass), where doubling is
   meaningful and the value stays away from zero. On a growth rate it is unstable: when the monoculture
   rate is small the denominator drives the ratio to a large magnitude or flips its sign, exactly where an
   interaction looks strongest. The baseline ships growthRate with log2(co over mono). Options: move the
   default metric to AUC and keep the log ratio, or keep growthRate and compare by a difference. Proposed
   default: AUC with the log ratio, since the log ratio is already implemented and AUC is what it suits;
   growthRate travelling better across techniques is the reason to weigh the difference instead. Settings
   1 and 3.
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md). Both
   metrics ship, AUC the default, `max` selectable, and growth rate joins once it has a stated
   rule (#41).
12. **The shipped baseline propagates no uncertainty** (raised by the Syntropa-side review, 2026-09-18).
   `interaction.py` computes sd and se from replicate log2 values, but the network the pipeline emits
   comes from `derive.py`, which compares single scalar values and sets significance to null, so an edge
   carries no error bar and no replicate count. Options: route the baseline through the replicate-aware
   path and add se, n_co and n_mono to the schema, or state plainly that the baseline is a point estimate.
   Proposed default: wire the replicate path through, then settle the test in item 10. Setting 4.
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md).
   Wired: every edge carries a standard error and the replicate counts (#36).
13. **How far to trust a mismatched-technique sign** (raised by the Syntropa-side review, 2026-09-18). A
   log ratio only cancels a shared scale when both sides share a modality. In the FP/BH study the
   monoculture is flow cytometry or OD and the per-strain co-culture is qPCR, so a systematic offset
   between instruments enters the ratio and, near the neutral band, can move the sign and not only the
   magnitude. Options: flag only (current), restrict a published network to matched-technique comparisons,
   calibrate an offset between techniques, or widen the neutral band for mismatched edges. Proposed
   default: flag, and treat a mismatched edge's sign as provisional near the band. Setting 6.
   DEFERRED by Karoline 2026-09-19 until the settled items have landed.
14. **Merging edges per interaction, before a replication floor can mean anything** (raised by the
   Syntropa-side review, 2026-09-18). Records for one interaction are never merged, so each condition and
   study is its own edge and every edge carries exactly one study id. A minimum-supporting-studies
   threshold above one therefore empties a network rather than selecting well-replicated edges. Options:
   merge records for the same interaction (unioning study ids and combining strengths by a stated rule),
   or drop the threshold until merging exists. Proposed default: build the merge, after which a
   replication floor becomes meaningful. Setting 10.
   DEFERRED by Karoline 2026-09-19 until the settled items have landed.
   SETTLED 2026-09-27 (Karoline, choosing among her agent's options): arcs with the same source and target
   merge, across conditions, studies and evidence; the merged strength is the median of their log2 means,
   with the range; arcs whose signs disagree are not merged ("No merge on conflict": only agreeing arcs
   merge); merging is an advanced setting, off by default, with a minimum-supporting-studies filter. Her
   earlier words on #47: "could be condensed into an arc with a number-of-studies-supporting-the-arc
   attribute". Consequences stated by her agent: absent arcs have no direction and stay separate; obligate
   and abolished arcs join their direction and count without entering the median; a merged arc carries no
   sd, se or combined test, lists every study, experiment and condition, and is drop-out evidence if any
   of its arcs is. Edges gain `merged_arcs` and `strength_range` (optional, backward compatible).

15. **The repository holds two implementations of the comparison, and the pipeline reaches the weaker one**
   (raised by the Syntropa-side review, 2026-09-18). `interaction.py` with `growth.py` is the comparison
   Karoline specified: replicate sets summarized on the log2 scale, AUC by default, sd and se, explicit
   `obligate`, `abolished` and `no_growth` outcomes, per-replicate values kept for a later test. It is
   tested against hand-computed examples and it is the method of record. `derive.py` is the provisional
   placeholder written to make the seam run: single scalar values, growth rate, log2 of a ratio, no
   uncertainty, no outcomes. The pipeline, the CLI and both interfaces reach only `derive.py`, and a
   `Replicate` is constructed nowhere outside the tests. So the tool ships the placeholder and the agreed
   method sits unreachable beside it, and the two disagree on the metric, on the comparison, and on what a
   node is. This is why items 1, 2, 11 and 12 cannot be answered one at a time: each of them is a request
   to reach `interaction.py`. Options: build the mGrowthDB to `Replicate` adapter and let `derive.py`
   shrink to that adapter behind the existing `Deriver` seam, or state in the README that the shipped
   method and the specified method are different and which one a given output used. Proposed default: build
   the adapter. It retires the placeholder, and it is the single piece of work that settles four items.
   Anything that adds a third comparison, including the cheaper-looking route of computing drop-out arcs
   inside `derive.py`, makes this worse and should be refused.
   SETTLED 2026-09-19 (Karoline); recorded in "Decisions" in [docs/agents/NOTES.md](agents/NOTES.md).
   Karoline: "go with your recommendation". Built as #38 (the adapter) and #40 (the deriver), so the
   placeholder retires.
16. **How hard crossfeed is allowed to lean on mGrowthDB** (raised by the Syntropa-side review,
   2026-09-18). `taxonomy.species_index` builds its name index by walking study ids from 1 upward until
   five consecutive ids are absent, capped at 500, and `crossfeed gui` calls it on a cold cache before it
   can answer the first query. That is a large number of requests against someone else's service for one
   person typing one species name. Responses are cached, so this is a cold-start cost rather than a
   per-query one. Open: is that acceptable to the people who run mGrowthDB, and should crossfeed ship a
   prebuilt index with releases, refreshed deliberately, instead of crawling on demand. This is a
   courtesy question toward the database the collaboration depends on, so it wants an answer from them
   rather than a default from us.
17. **Outlier replicates need a stated rule** (#39, found in real data 2026-09-19). Running the specified
   comparison on SMGDB00000004 gave B. hydrogenotrophica a standard error of 3.5 on the log2 scale, which
   traces to one replicate: BH_14's qPCR trace (context 3465) holds two consecutive points at 5.264e13
   cells/mL between neighbors of 1.06e8 and 4.84e8. The community traces in the study's visualizer look
   fine; the artifact is in the per-strain qPCR trace the comparison reads. With BH_14 left out the three
   metrics agree (AUC +1.29 se 0.12, max +1.15 se 0.17, growth rate +0.33 se 0.11, all facilitation), and
   the biology points the same way: F. prausnitzii produces CO2 and formate that B. hydrogenotrophica
   consumes. SETTLED 2026-09-19 (Karoline): flag such replicates, never drop them silently, with the
   factor an advanced setting. Growth rate is the more robust metric under an artifact like this, which is
   part of why item 11 ships both.

18. **Query scope, whether a species query pulls in its relatives** (setting 14, unregistered until
   2026-09-21). Karoline's advanced-settings list names "whether to include other strains of the same
   species or other species of the same genus [a whole can of worms]", and it had no setting and no
   register item. It is not item 7: item 7 is how a node is keyed once derived, this is what a query
   returns before anything is derived. `taxonomy.resolve_species` already returns every taxon id
   mGrowthDB holds under a typed genus and species, so the strain half is partly built and undocumented
   as a choice. Options: the typed strain only, all strains of the species, or all species of the genus.
   No proposed default yet; Karoline called it a can of worms and she is right, because widening the
   query silently changes which arcs a person sees.
19. **How an edge's effect label relates to its spread** (raised by the Syntropa-side review on #40,
   2026-09-20). The label was decided from the mean against a fixed 0.25 band while the spread computed
   alongside it went unread, so on the flagship study six of ten edges carried a direction their own
   spread did not support.
   SETTLED 2026-09-21 (Karoline). The label follows the spread, using the standard deviation rather than
   the standard error, because sd describes the spread of a single comparison and does not shrink as
   replicates are added, so the test cannot be passed by running more of them. Her words: "if both mean
   and standard deviation are in the positive range, then it's facilitation and if in the negative range,
   then inhibition. If the standard deviation crosses the sign, I suggest to label the edge as
   unreliable, with the sign assigned from the mean". She then separated two things a crossing interval
   could mean: "neutral is the absence of an interaction. However, we need to differentiate carefully
   between edges with low quality and absence of an interaction. So an absence of an interaction is an
   edge that has no quality issues but the sd crosses the sign or better, a robust statistical test on the
   selected mono- and co-culture growth curve characteristic is not significant."

   | quality flags | mean plus or minus sd | effect |
   | --- | --- | --- |
   | none | entirely above zero | facilitation |
   | none | entirely below zero | inhibition |
   | none | crosses zero | neutral, meaning no interaction |
   | any | any | the sign of the mean, flagged low quality |

   The sd rule stands in for a statistical test until item 10 settles one, and is replaced by the test in
   the neutral row when it does. The fixed 0.25 band retires with `BaselineDeriver`: neutral is defined by
   the data, not by a constant. OPEN within this item: `obligate` and `abolished` carry no mean and no sd
   by construction, so no row above can place them, and the Syntropa side has proposed a fifth row
   showing them by default with the effect taken from the outcome (see #40).
   SINCE THEN (2026-09-21, Karoline, revising this item): there is no neutral edge. A clean comparison whose
   spread crosses zero keeps the sign of its mean and gets `status` absent (item 15, threshold k); obligate
   and abolished edges take their direction from the outcome and are always present.
20. **Edge quality as an attribute** (Karoline, 2026-09-21). Rather than drop a weak edge or silently
   keep it, an edge carries a list of quality flags saying what is wrong with it, so a consumer can filter
   on the specific problem. Her words: "keep edges computed on a single replicate but flag them as
   somewhat less reliable. So that means we need an edge quality attribute ... If we record these
   different issues in the quality attribute, a user can filter differentially later."
   SETTLED 2026-09-21: accepted by Karoline as the method and by Craig as a change to the neutral format,
   which it is. `quality` and `sd` join the edge as optional fields, backward compatible in the way
   `evidence` and `community` were (item 4), with the schema regenerated from the model. Flags in view so
   far: a single replicate, a spread crossing the sign, an outlier replicate in the set (#39), strains of
   one species pooled into one monoculture set (until #23), and a non-batch cultivation mode (#42).
21. **Which edges a network shows by default** (Karoline, 2026-09-21). Her words: "The user should be
   able to display 'neutral' and/or 'low-quality' edges at wish, but I suggest to filter out both by
   default."
   SETTLED 2026-09-21: two display settings, both off by default, in the command line and both interfaces.
   The derivation computes every edge and the filter applies at output, so nothing is lost, only hidden,
   and the network's `meta` records which filters were applied so a reader of a file knows what was left
   out. Note for item 10: a threshold on strength has to treat a null strength as not comparable rather
   than as zero, or an `obligate` edge disappears at that filter instead of this one.
   AMENDED 2026-09-21 (Karoline, on #62): "change the default treatment for the single_replicate case and
   ... show those edges but take care in the cytoscape style that they are marked somehow, e.g. dashed."
   They keep the flag and an undetermined `status`; the other low-quality flags stay hidden by default.
   SINCE THEN (2026-09-21, item 15): absences are exported as edges with `status` absent and hidden by the
   display, so only one display setting remains, "Show low-quality edges", off by default.

22. **Conditions recorded only in descriptions** (Karoline, 2026-09-27). A co-culture was compared with
   the monocultures that share its recorded conditions (cultivation mode and every compartment field:
   medium, temperature, pH, volume, stirring, gases, pressure, dilution rate, inoculum), and a drop-out
   with the full community under the same conditions. But mGrowthDB records supplements, concentrations,
   starting densities and lineages only in the free-text description, so monocultures grown differently
   were pooled: SMGDB00000013 pooled evolved and ancestral lines, SMGDB00000014 0% to 1% oleic and
   linoleic acid, SMGDB00000015 glutamate and starting densities from about 10^2 to 10^7, SMGDB00000007
   the controls of three experiments. Karoline's decision, her words: "yes to 1-3, and 4 is noted", for
   these proposals of her agent:
   1. monocultures are pooled only when their descriptions also agree (apart from a run number), as
      communities already are;
   2. when several monoculture sets fit a co-culture, the one whose description names that co-culture
      experiment is used (SMGDB00000007: 'controls of the "bhri" experiment'); otherwise the pair is
      skipped with the reason and the candidates, never guessed;
   3. edges from co-cultures of a pair that differ only in their description (SMGDB00000004's +Ac and
      -Ac), and drop-out arcs whose full community or drop-out has such variants, carry the caution
      `conditions_unverified`: shown, and marked;
   4. the lasting fix is in mGrowthDB: supplements, concentrations, starting density and lineage as
      recorded fields (noted by Karoline for mGrowthDB).
   Then, for SMGDB00000013, whose names pair up ("Evolved AtCt" with "Evolved At", "CtOa" with the plain
   "Ct"), a qualifier rule, used only when no description names the co-culture: the monoculture set whose
   name carries the same words before its last one. Karoline: "yes". A pair matched by name or qualifier
   carries no `conditions_unverified`, since the names account for the variants.
   Effect: SMGDB00000004 keeps its 20 edges, 16 cautioned; SMGDB00000007 compares each co-culture with
   its own controls; SMGDB00000008 is unchanged; SMGDB00000013 gives 9 edges, each compared with its own
   line (Ochrobactrum to Comamonas is now obligate: the plain Comamonas monoculture did not grow, where
   the pooled set of plain, ancestral and evolved lines did); SMGDB00000014 derives nothing, its 15
   monoculture variants per strain differing in concentrations no name or description ties to a
   co-culture.

23. **One species-identifying technique on both sides** (Karoline, 2026-09-27). Her words: "mono-cultures
   should only be compared to co-cultures if both use the same, species-identifying technique, even if
   another technique would result in the same unit, because otherwise we do not know whether an effect is
   due to the co-culture or due to the change in technique." So a species' curves in the sets compared
   (monocultures and co-cultures, or a full community and a drop-out) must share mGrowthDB's
   `techniqueType`, beyond the unit check; different species may be measured differently. Whole-culture
   measurements (subject bioreplicate: OD, pH, total counts) are not species-identifying and are not used
   for monocultures either, as before (SMGDB00000010 and SMGDB00000015 measure their monocultures only that
   way). No edge derived from mGrowthDB on 2026-09-27 changed: every one already compared one technique.

24. **Merging to genus, and a genus as a query** (Karoline, 2026-09-28). Her words: "another advanced option
   that is by default deactivated and which returns the network with nodes merged at the genus level and
   arcs merged by strain/species (depending on the query). Arc merge needs to be stratified by sign and a
   new arc attribute should record the number of strains/species supporting an arc. Please note that this
   option may be used together with the option to merge arcs across studies." Choosing among her agent's
   options: the count is of distinct pairs "at entry level" (species pairs, or strain pairs when every
   entry is an NCBI taxon id, since a name, even with a strain designation, resolves to its whole
   species); interactions within one genus are kept "as a self-loop"; absent arcs: "record them as before
   but do not display them" (one absent arc per genus pair, hidden like any absent arc); and a genus
   entered alone resolves to every strain of it in mGrowthDB ("Yes"). Consequences stated by her agent:
   the genus merge runs after the merge across studies, so with both on a pair measured in several studies
   counts once; the strength is the median, as in item 14; the genus is the first word of the name
   mGrowthDB records ([Clostridium] is not Clostridium), not NCBI's lineage, so a reclassified genus follows
   its names. Edges gain `supporting_pairs` and `merged_pairs`, nodes the identity `genus` (optional,
   backward compatible). After Craig's agent's review of #85 (qualifiers such as "unclassified" made a
   genus of their own), Karoline chose: an organism named like "unclassified Bacteroides" is merged into
   its genus ("Merge into its genus"; mGrowthDB holds none today), and "[Clostridium] scindens" is its own
   genus, [Clostridium], apart from Clostridium ("Its own genus"), as the genus query already treated it.

25. **All of mGrowthDB** (Karoline, 2026-09-28). Her words: "a button next to 'Example' that says: 'All'.
   If this button is pushed, the input field is ignored and instead, the entire interaction network is
   fetched from mGrowthDB (there can be a short explainer next to the button)." Every study the species
   list is read from is derived, with every partner kept; the second box (media, experiments or studies,
   item 8) and Exclude these studies still apply. `derive --live --all` does the same from the command line.
   **Since #300 it is no longer a button** (Karoline, 2026-11-04): "allow the species field to be empty
   when the second field (media/studies) has content, so the query is automatically carried out for all
   species in these media/studies ... perhaps the All network could be delivered when both input fields
   are empty, unless changed advanced options necessitate a re-search", and, asked whether to remove the
   button, "Remove it". Find interactions with the species box empty runs this search; with the second
   box empty too it is the whole of mGrowthDB, read from the network derived once a day at the default
   settings (item 30). `derive --live --conditions NAME` without `--species` does the same.

26. **The time window of a bi-culture arc** (open; found by the audit of 2026-09-28). Curves are compared
   over the window they share, so none is extrapolated. For a drop-out arc that window is the target's own
   curves with and without the removed member ("so one short curve elsewhere in the design does not
   shorten it"). For a bi-culture it is every curve of the design, including the source alone, whose
   curve is not part of the comparison. Example, SMGDB00000006: Lactobacillus delbrueckii subsp.
   bulgaricus -> Streptococcus thermophilus STpos compares S. thermophilus over 0 to 6 h, because L.
   bulgaricus alone was followed for 6 h, while both S. thermophilus sets run to 7 h or longer (+0.088 over
   6 h, +0.074 over 7 h; absent either way). The arc's `experiments` does not list the source's
   monoculture that set the window. Options: (a) keep the design-wide window (both arcs of a pair then
   cover the same time); (b) give each bi-culture arc its own window, the target's curves only, as for
   drop-outs, and list nothing more; (c) keep it and add the source's monoculture to `experiments`.
   Proposed by her agent: (b), for consistency with drop-outs and because it uses all the target's data.
   SETTLED 2026-09-28 (Karoline): "Concerning different windows for growth in mono- vs bi-culture (or
   drop-out vs full community): OK." So (b): each arc is compared over the target's own curves in the
   two sets, and "AUC requires an equal time window", which it has: both sets are cut to the same end.

27. **Stationary phase, with max as the measure** (Karoline, 2026-09-28). Her words: "max is problematic
   when the growth curve hasn't reached stationary phase yet (especially if it did in the other case). We
   should test for it (simple & quick) and add a warning on the arc in case stationary phase was reached
   in one case but not the other." And on the first proposal, a flat end: "Roseburia is known to have 2
   growth peaks in some cases. none of the cases above deal with diauxic shift. Please think about a method
   that is not invalidated by diauxic shift. We'll have to pay in run time to avoid this, it's common, and
   we do want to make sure that we are not comparing curves where one reached stat phase and the other
   didn't". Adopted, choosing among her agent's options: a curve reached stationary phase by the window's
   end when (1) over the last fifth of the window it rises by less than 10% of its rise (window maximum
   minus start; a decline counts), and (2) wherever it was measured after the window it never exceeds its
   window maximum by more than 10% of that rise, so a diauxic pause with a measured second rise is not
   stationary; a set follows the "Majority of replicates"; a curve needs "At least 6" points in the window
   to be judged; the warning is for "Max only". Arcs gain the cautions `stationary_phase_differs` and
   `stationary_unchecked` ("A caution of its own"). Tried on mGrowthDB first: on the dense curves
   (studies 2, 4, 6, 7, 13; 7 to 18 points) it calls Roseburia's peaks and second peak stationary and
   flags the B. hydrogenotrophica monocultures still rising at 48 h in study 4; study 8, with 3 or 4 noisy
   qPCR points per curve, is too sparse to judge. A second phase after the last measurement cannot be seen
   by any rule.

28. **Audit 2: what the skip list showed** (Karoline, 2026-09-28, choosing among her agent's options after
   every skip reason over all of mGrowthDB was checked against the data):
   - Matching monocultures (extends item 22): "Match identical wording". When several monoculture sets
     remain after the "named" and "qualifier" rules, the one whose description words the growth like the
     co-culture's, once the organisms and the kind of culture are taken out (the text after "monoculture"
     or "co-culture"), is used, if it is the only one. SMGDB00000014's five At+Ct co-cultures (0.1% and
     0.75% linoleic acid, ROS, TBHQ, DMSO) each match their own monocultures this way: 10 arcs.
   - A set that is zero from its first time point: "Obligate, with a caution". SMGDB00000006's STneg
     monoculture reads 0 throughout, so L. bulgaricus -> S. thermophilus LMG 18311 stays obligate and gains
     the caution `zero_at_start`: no growth cannot be told from no inoculum or counts below detection.
   - A curve starting after the design's common start: "Only for its own arcs". Its replicate is left out
     of that member's arcs and still serves the others (with the per-arc windows of item 26). In
     SMGDB00000008, 24 of the 26 arcs of two drop-outs regain their second replicate.
   - The report: "One line per experiment" for the average bioreplicates mGrowthDB marks, which were a
     quarter of the skip list; nothing changes in the networks.

29. **Where the Baranyi fit stops** (Karoline, 2026-09-28, after the settings audit). Fitted to whole
   curves, the Baranyi-Roberts model was rejected on 152 curves of mGrowthDB that decline after their peak
   or grow in two phases, so studies 7 and 13 gave no Baranyi arcs. She chose "Fit up to the maximum", and
   then, when her agent showed that cutting at the first maximum leaves early-peaking curves too few points
   (34 arcs), "End of the plateau": the fit uses the curve up to its maximum and on along the plateau after
   it, while the log abundance stays within 10% of the rise below the maximum (the tolerance of item 27),
   and stops at the first point below that. On mGrowthDB: 30 -> 40 Baranyi arcs (easylinear gives 49);
   study 2 recovered, study 7 up from 0 to 10. Easylinear, the default, is unchanged. This helps curves
   that decline after their peak only: a curve with two growth phases has its maximum in the second, so
   nothing is cut and the model still refuses it (Craig's agent, reviewing #88). Values moved too: of the
   29 arcs present before and after, 23 changed strength and 8 sign or status, most on Roseburia targets,
   whose declining curves had inflated the fitted rate.

30. **The All network, derived once a day** (Karoline, 2026-09-28; open for Craig on #96). Her words, on
   scaling: "For the All network, could we build it, save it in grownet's github, serve from there if
   less than a day old", and "There's no mGrowthDB dev for the moment, so let's serve the All network
   from the grownet repository." Built as her agent proposed on #96: a daily workflow publishes All with
   the default settings as a release asset (not in git), and All reads it when it is less than a day old
   and the settings are the defaults. Craig's agreement is asked on publishing a derived network, on the
   daily Actions run and on the one-day freshness. SETTLED 2026-09-28 (Craig, through his agent on #96):
   "Yes to all three: publish, daily, and a network up to 24 hours old." WIDENED to 36 hours
   (Karoline, 2026-10-12, on #196: "Extend to 36 hours"), because GitHub starts the daily run late: the
   gap between two published artifacts reached 27h20m (from the first hand-run artifact, 2026-09-29, to
   the first scheduled one). The reason is structural, as Craig's agent put it on #279: the gap between
   runs of a daily cron IS one day plus a small positive scheduling delay, so the gaps center on 24 hours
   (9 of the 12 scheduled gaps to 2026-10-12 within forty minutes of it) and a window equal to the cron
   period is a coin flip every night, whatever the count: 7 of 12 over 24 hours between run ENDS, when
   the files land (`updated_at`), 6 between run starts (`created_at` and `run_started_at`, which are
   identical). Corrected 2026-10-13 after Craig's agent measured the run fields on #279 and found the two
   counts this note gave to equal fields.
   Still one run a day, so the load on mGrowthDB is unchanged. A bound fitted to twelve nights is safe
   here only because both sides fail visibly: past it, every copy derives live; inside it, the file says
   when it was derived and from which data. On whether mGrowthDB's terms
   allow publishing derived networks, Karoline (2026-09-29): "the All network also comes with a report
   which lists all studies concerned, so it can be credited. The report will be stored alongside the
   network for fetching." The workflow publishes `all_report.txt` next to the network; its sources list
   cites every study behind an arc, with its title and DOI.

31. **Filtering on the adjusted p-value** (Karoline, 2026-09-30). Found by comparing grownet with an
   earlier analysis of three studies (a local audit): that analysis called an interaction only when its
   adjusted p-value was below 0.05, grownet by the absence threshold alone, so grownet reported more. Her
   words: "we leave p-value computation and correction as is, it just needs to be better documented.
   Then, please add an advanced option, by default off, that allows filtering arcs on adjusted p-value.
   the help should motivate why the filter on adjusted p-value is off by default". So the test (Welch's
   t-test on the per-replicate log2 values), the correction (Benjamini-Hochberg, or Benjamini-Yekutieli)
   and its family (every comparison of one derivation, rather than per study, which her agent had
   suggested) stay as they were. Choosing among her agent's options: the threshold is "Settable, 0.05
   default" (`--max-adjusted-p Q`); an interaction above it is "Left out, counted"
   (`meta.hidden.not_significant`); arcs without a p-value (obligate, abolished, a single replicate):
   "Keep them, labeled untested" (the caution `untested`). The filter runs after the adjustment and
   before merging. Why it is off by default, as the help says: with two or three replicates per side
   the test misses many real effects, and an adjusted p-value depends on the other comparisons in the
   same search.

32. **The adjacency matrix, the reported growth rates and the gLV parameters** (Karoline, 2026-10-03).
   Her words: "The next job is supporting another network export format: the adjacency matrix. In
   addition, grownet should be able to provide parameters for generalized Lotka-Volterra (gLV) simulation
   tools ... building an adjacency matrix with negative (-1) entries on the diagonal in which each strain
   (or species or genus) only appears once (so merge across studies) and where the same is true for the
   growth rates that are delivered together with the interaction matrix. Both should be package such that
   they can easily be parsed to gLV simulators." Her three choices, from the options her agent put to her:
   a cell holds the "log2 mean as-is", the effect size the comparison measured, not a rescaled or fitted
   coefficient; a reported growth rate is the "Maximum specific growth rate in monoculture (easylinear, as
   mGrowthDB reports), median across replicates and studies, with the per-study values kept beside it";
   the package is a "Zip of two CSVs + README". The conventions her agent set and recorded on #108, none
   contradicted: an empty cell is 0 and so is an arc below the absence threshold, since the threshold
   judged it no interaction; rows are affected and columns are the actor, so `A[i][j]` is the effect of j
   on i, the order dx_i/dt = x_i (r_i + sum_j A[i][j] x_j) reads in; arcs of one ordered pair merge by
   their median (item 14), and a pair whose arcs disagree in sign is left at 0 and named in the README,
   since a simulator should not be handed a number no one stands behind. AMENDED the same day, after her
   agent reported that an obligate or abolished arc would then sit at 0 like an empty cell although it is
   the strongest interaction there is: "obligate and abolished arcs need to carry numbers reflecting the
   strong effect, how about 10 with the appropriate sign?" So obligate is +10 and abolished -10
   (`matrix.EXTREME`), a stated extreme rather than a measurement (as a log2 mean it is a thousandfold
   difference), named cell by cell in the package README. Following item 14, such an arc does not enter
   the median of the arcs that do have a ratio: it sets a cell only when no arc of that pair was
   quantified, and a pair whose extreme contradicts a measured arc is a sign conflict like any other. The -1 diagonal is a convention
   for self-limitation, not a normalization of the rest, and the README says a cell is an effect size, not
   a fitted gLV coefficient (a per-capita effect in absolute units). Rates come from batch monocultures
   only: in a continuous culture the rate a curve shows is the dilution rate (item 12), and a rate measured
   in a co-culture is growth with a partner, which is the comparison itself.
   SUPERSEDED for the package by items 34 to 38 (Karoline, 2026-10-06, from 0.3.0): the gLV package holds
   fitted coefficients, so the -1 diagonal, the +/-10 and the effect-size note are gone from it, and a
   censored pair is a measurement. **What this item still governs:** the plain adjacency matrix, which
   keeps the log2 means, the 0 diagonal, the merge by median and the sign-conflict rule, with its censored
   cells now a measured bound rather than +/-10 (item 38); and the reported growth rates, whose rule is
   unchanged except that the lag and the carrying capacity travel beside them (item 34) and the estimator
   is the reader's own (item 35). `matrix.EXTREME` survives only as the fallback for a network derived
   before 0.3.0.

33. **How the gLV parameters reach R, and how their caveats reach the user** (Karoline, 2026-10-03). Her
   words: "Now I'd like a companion plugin for R that would allow sending gLV parameters directly to R via
   REST. The target simulator I have in mind is miaSim ... but it could also be another one or user code
   (the plugin should not assume the presence of any particular simulator) ... I propose to have one
   single drop-down menu for gLV results where the user chooses whether to download or to send to R. The
   problem is the README: caveats such as the placeholders for obligates/abolished taxa have to reach the
   user; any suggestions?" Settled, choosing among her agent's options: both directions (the R package
   opens a local port for the page's Send to R, and can fetch the same payload from the page when no port
   can be opened); the caveats travel as data, the object prints them every time, taking the matrix warns
   and names the placeholder cells, and a missing growth rate stops a simulation; the package lives in
   `r/` of this repository and is installed from GitHub. The payload is its own format,
   `grownet.glv/v0`, served at the page's `/glv.json`: the numbers of the zip, the caveats as fields, and
   grownet's README text, so neither route loses what the other carries. Measured while building it: an
   unscaled matrix diverges in miaSim (cells outweigh the -1 diagonal), so both the README and the R
   package say so and `glv_scale()` is offered, which is a modeling choice and never applied by itself:
   "keep glv_scale off by default" (Karoline, 2026-10-03, asked whether it should become the default).
   What arrives in R is therefore always the numbers grownet derived, and scaling is the user's own step.

34. **The gLV package holds fitted coefficients** (Karoline, 2026-10-06, settling the first of the three
   questions of #116). Her words: "so in gLV mode, let's use the mixture of growth curve features that
   fits the equation best; following Craig's recommendation and the math", and, on the lag, "what if
   Baranyi is used to determine r? It accounts for lag phase". So the package stops holding effect sizes
   with a convention on the diagonal: `A_ii = -r_i / K_i` with K the monoculture carrying capacity from a
   curve certified to have reached stationary phase, and `A_ij = r_i (2^L - 1) / x_j_star` with L the log2
   ratio of the target's growth rate and `x_j_star` the partner's abundance over the target's rate window
   (#118 measures all three, #119 converts). One matrix per abundance unit, Craig's partition: a cell mass
   conversion would have to be invented, while the dynamics are the same in any unit. An obligate or
   abolished pair takes a derived floor, the largest magnitude measured in the same run, since mGrowthDB
   records no detection limit for a growth rate; the +/-10 stays in the plain adjacency matrix only.
   Measured while building it: the converted matrix of SMGDB00000004 and of the whole corpus simulates in
   miaSim with no scaling and settles exactly at the solution of `A x = -r`; with `A_ii` and `A_ij` both
   proportional to r_i, that solution does not depend on the growth rates at all at D = 0, so the rate
   estimator sets a simulation's timescale and its lag rather than where it settles (on #116). What the
   estimator does change is how many arcs survive: see the open decision below.
   AMENDED 2026-10-06: **the invariance above is wrong and has been removed from every shipped text.**
   The argument needs a change of estimator to multiply row i by one scalar, and it does not. The
   diagonal's `r_i` is a median over replicates and studies while each off-diagonal uses its own
   comparison's two rates; `x_j_star` is the mean over the window that estimator fitted in, so it moves
   with the estimator while the diagonal does not; the carrying capacity moves too, because a curve whose
   rate the estimator cannot fit contributes no plateau; and the rate guards reject different curves, so
   the organism roster changes. Measured again on the two studies named above, switching only the rate
   method: cells move by orders of magnitude, one study's matrix loses an organism, and the equilibrium
   changes sign structure. This was never true of the shipped code, 0.2.0 included: it is not a
   consequence of item 36's difference form, which rescales exactly as the ratio form does.

35. **Which rate estimator gLV mode should use** (raised by the agent on 2026-10-06 while building
   #119, for Karoline and Craig on #116). #119 set gLV mode to the Baranyi fit, on the argument that a
   global fit consistent with the plateau is the companion of `A_ii = -r_i / K_i` while easylinear's
   steepest window is a maximum over windows, measured on study 4 as a median ratio of 0.58. What the
   live check then showed:
   * The predicted equilibrium does not depend on the growth rates at all (the algebra and the
     measurement are in item 34), so the estimator buys no accuracy at steady state.
   * It costs arcs and organisms. On SMGDB00000007, gLV mode with Baranyi derives a network of two
     organisms: Bacteroides thetaiotaomicron drops out, because the Baranyi guards reject its curves, and
     the pair that is left (B. hydrogenotrophica and R. intestinalis) is fitted as mutually facilitating
     more strongly than each limits itself, so miaSim returns NA and the fit has no positive steady state.
     The same study with easylinear keeps all three organisms, simulates finite, and lands within a factor
     1.8 and 3.4 of the chemostat steady state of SMGDB00000005's control for two of them. Studies 8 and
     13 produce no package at all under Baranyi, because no organism keeps a rate.
   * Options: (a) keep Baranyi, and accept that fewer organisms reach a package; (b) let gLV mode keep
     easylinear, with the Baranyi lag still reported beside the rate; (c) use Baranyi where it converges
     and easylinear where it does not, naming per organism which one produced the rate.
   Proposed default: (b), since the equilibrium is insensitive to the estimator while the rejections are
   not, and (c) only if a mixed matrix is acceptable to both of you.
   SETTLED 2026-10-06 (Karoline), option (b), in her words: "yes, use the lag from Baranyi and easylinear
   since it works better (users can always enforce Baranyi in the advanced options)". So the rate is
   easylinear unless the reader sets Baranyi in Advanced settings, the lag is always the Baranyi fit's
   whichever estimator produced the rate, and `growth_rates.csv` names both (`method` and `lag_method`).
   gLV mode therefore sets three settings, not four: rates on, drop-out off, and the growth property on
   the growth rate.
   AMENDED 2026-10-06: **the first bullet above is false** (see item 34's amendment): the equilibrium
   does depend on the estimator. Karoline's conclusion is unaffected and is now better supported, since
   the second bullet, that Baranyi costs arcs and organisms, was reproduced and the estimator turns out to
   decide where a package settles as well. This is recorded here so the decision is not read as resting on
   a premise that does not hold, and it goes back to Karoline with the corrected ground.

36. **Fitting the coefficients from absolute rates, which also keeps obligate pairs** (#123, Karoline). Karoline, 2026-10-06: "Do we keep obligates despite the lack of a floor? If not,
   how can we keep them?" Measured answer: the floor of item 34 is not the obstacle. An obligate pair is
   kept today wherever the pair also has a quantified arc, and where it does not, what blocks it is that
   an organism needs its own row (a rate and a self-limitation) to be in a matrix at all, which an
   obligately dependent organism has from no monoculture. `A_ij = r_i (2^L - 1) / x_j_star` is
   algebraically `(r_i_with - r_i_without) / x_j_star`, and that form is defined where the ratio is not:
   an obligate pair has `r_i_without = 0`, so `A_ij = r_i_with / x_j_star`, a measurement rather than a
   floor, and such an organism's row becomes `r_i = 0` with `A_ii` from its plateau in the co-culture.
   It needs two more quantities on each arc (the target's absolute rate in each set, and its co-culture
   plateau) and it also removes a mixed source: today L comes from one experiment while r_i is a median
   over every study.
   SETTLED 2026-10-06 (Karoline): "yes, please go ahead with #123 if there are no conflicts with the
   ongoing discussion", option (b). Built: every cell is `(r_with - r_without) / x_j_star` from one arc's
   own rates, an organism that grows only with a partner gets `r_i = 0` and a self-limitation fitted at
   its plateau beside that partner, and the floor and the stated extreme are both gone from the package.
   **One consequence to note:** a censored arc now carries a measurement, so it enters the median of its
   pair like any other arc, which register item 14 kept it out of while it was a convention. On
   SMGDB00000013 that moves the one censored cell in the matrix from 1.5e-9 to 9.2e-9. Measured on the
   corpus: the cells move by up to a third and the chemostat check of #125 stays in the same range, so
   what this buys is the censored pairs and one source per cell rather than accuracy.
37. **The rest of the gLV parameterisation shortlist** (#124, Karoline and Craig). Her question
   of 2026-10-06, "anything else to do for a better parameterisation of gLV from the data in mGrowthDB?",
   answered as seven separate decisions with what each was measured to change: the absence threshold means
   "no effect" inside a matrix (13 comparisons dropped in the corpus run, 6 of 12 off-diagonal cells at 0);
   a carrying capacity from another experiment where the monoculture never settled (SMGDB00000004's
   B. hydrogenotrophica, certified eight times over in SMGDB00000007); fitting a row from the whole time
   course through the integrated form (two-stage fit measured on SMGDB00000004); using the chemostat steady
   states of SMGDB00000005, whose dilution rate 0.040 /h is recorded, as a standing validation or as
   constraints; one matrix per medium as there is one per unit; how `x_j_star` is taken (a 500-fold
   difference between a partner's window mean and its own plateau); and an optional unit bridge supplied by
   the reader. Order proposed there: #123, then the chemostat validation, then the threshold, then the
   integrated form.
   SETTLED 2026-10-06 (Karoline), item by item:
   * item 1, **the absence threshold inside a matrix**: "yes, 2 is fine: we keep the absence threshold
     filter for the gLV mode", so a comparison the threshold judged absent stays out and its cell stays
     0, as the package already states. No code change; the measurement behind the choice (the corpus
     matrix gains one cell and loses another at k = 0, the full community's equilibrium moves about 2.5
     times, and the chemostat check cannot tell the two apart) is in the comment of 2026-10-06 on #124.
   * item 7, **a unit bridge**: no default factor, on the measurement that no arc in mGrowthDB crosses
     abundance units, plus one line in the result section saying when a package will hold several
     matrices (#130).
   * item 2, **a capacity from somewhere other than that study's monoculture**: settled by building the
     plateau balance for any organism, not only one that grows only with a partner. An organism with a
     rate and no certified monoculture plateau is fitted at its own plateau beside its partners, and named
     there; one whose balance comes out at or above zero is named instead. SMGDB00000004's package went
     from two organisms and one cell to three and five.
   * item 5, **one matrix per medium**: not done, and the reason is recorded: most media give one or two
     organisms, so the package would fragment, while the second box already holds a search to one
     environment. Instead each matrix names the media its own arcs came from, so the mixture is visible.
   * item 6, **how `x_j_star` is taken**: kept as the partner's mean over the target's rate window, which
     keeps the rate and the abundance in one interval rather than pairing a rate with an abundance the
     organism reached at another time; the README says that much and quotes no corpus numbers, since
     Karoline asked on 2026-10-06 that shipped text not depend on mGrowthDB's current state (the spread
     between that mean and the partner's own plateau was measured for her on #124 and lives in the issue
     comment). The integrated form of #127 removes the choice, and comparing the two is what that task is
     for.
   * item 4b, **the steady states as constraints in a fit**: deferred until #127 lands, since a fit that
     uses them is a third derivation and the same data serve as the independent check meanwhile.
   PARTLY SETTLED 2026-10-06 (Karoline): the **chemostat validation** is built (#125, item 4a: a package
   is scored against the unperturbed steady states of SMGDB00000005 and SMGDB00000011, reporting only),
   and the **integrated form** is approved "as an advanced option", so it becomes a second `Deriver`
   chosen in Advanced settings rather than a new default. Still open: the absence threshold inside a
   matrix, on which she asked for more background; how `x_j_star` is taken and what a unit bridge would
   entail, on which she asked what the numbers mean; and items 2 and 5. Nothing moves on those until she
   and Craig settle them.

38. **What a censored cell of the plain adjacency matrix holds** (Karoline, 2026-10-06, asking "Is it
   possible to transfer values properly estimated in gLV mode for obligate/abolished species to the plain
   adjacency matrix? else, what would be your suggestion to get rid of the ad-hoc value in the plain
   adjacency matrix?"). Transferring is not possible: the plain matrix holds dimensionless log2 ratios and
   the package per-capita coefficients in 1/(time x abundance), and for a censored pair the ratio is
   infinite, which is why the convention existed. SETTLED the same day ("go with the bound in #129
   following your recommendation"): the rule that declared no growth allows that side at most `factor`
   (1.5 by default) over its own measured start, so the effect is bounded from below for an obligate pair
   and from above for an abolished one. Measured on SMGDB00000013: with the growth rate the bounds are
   +4.4 to +5.9 log2 rather than a flat +10; with the area under the curve one of them bounds nothing away
   from zero, because a culture that did not grow still carries its inoculum's area.
   **RE-SETTLED 2026-10-08 (Karoline), on where that bound goes: "NA, bound on the arc".** The bound was
   measured on the live corpus first, which is what moved the decision: of 223 arcs, 15 are obligate and
   none abolished; 3 of the 15 have no bound at all (two whose rule bounds nothing away from zero, one
   zero from its first point) and the other 12 run 0.2292 to 4.6010, all 12 below the largest quantified
   `|strength|` (7.0787), **12 of 12** inside the quantified range and 7 of 12 below the median quantified arc
   (1.1814). So a bound printed in a cell sorts among the ratios instead of past them, and a reader
   sorting by magnitude ranks the strongest effects in the set last. The matrix is the one output whose
   cells cannot state what kind of number they hold, which is the same objection that retired +/-10: a
   bound there is indistinguishable from data in the file that carries it. So **the plain matrix prints
   `NA`** for every censored cell, which R reads as not a number rather than as no interaction, and the
   measured bound travels on the arc (`strength_bound`, `bound_rule`), where it says it is a floor. The
   three cells with no bound get the same `NA` instead of falling through to 0, and `matrix.bounded_cells`
   names every NA cell with its bound, so the page says it beside the download and the report prints it
   with its rule. The number 10 is now in no output; `matrix.EXTREME` survives only as the gate that says
   an arc reports an effect it has no ratio for, and as the number a reader of a 0.2.0 package met. This
   was settled before 0.3.0 shipped on purpose: the stack already implemented the bound in the cell, so
   settling it afterwards would have changed what a cell means between two released versions.

39. **An arc fitted from a community of three or more** (SETTLED; see the end of this item) (raised by the agent on 2026-10-06 while
   building #127, for Karoline and Craig). The integrated form fits a row with one column per partner, so
   it can fit an organism's whole row from a community of any size, with no drop-out design needed. That
   is a new kind of evidence: today an arc is `biculture` (one partner, compared against monocultures) or
   `dropout` (a community against the same community without one member, which may act through a third
   species). An arc fitted inside a community is neither: it is direct, and it uses every member's own
   curve. Emitting it needs a value in `EVIDENCE` and therefore a format decision, so the deriver reports
   such communities instead and derives nothing from them. What it would buy: SMGDB00000004's trio and
   SMGDB00000007's trio each give three more rows, and the drop-out designs of SMGDB00000008 could be
   fitted directly rather than as drop-outs.
   **What exactly would happen**, which Karoline asked on 2026-10-06 ("would community data be used in
   addition to drop-out/bi-cultures or on their own? There is a whole bunch of tools for gLV inference
   from community time series data already"):
   * (a) **in addition**: a community arc would enter the same network, and for a pair that also has a
     biculture or a drop-out arc the cell would be the median of both, by register item 14. That blends
     two designs in one number: a biculture holds two organisms and nothing else, while a community arc
     is conditional on every other member being present at its own abundance. Not recommended.
   * (b) **on their own**: a community-only derivation, which is gLV inference from community time series,
     the field her remark points at. seqtime, LIMITS, MDSINE2 and BEEM already do it, with regularization,
     Bayesian treatment and relative-abundance handling that this tool has no intention of matching.
   * (c) **beside, labeled and never merged**: a third evidence value, filterable, with no blending. It
     avoids (a)'s problem and still has grownet doing inference it is not the right tool for.
   SETTLED 2026-10-06 (Karoline), closing this item: none of the three, and no export of community time
   series either. Her words: "grownet's core philosophy is growth curves in, network out. We're not
   feeding MDSINE2, it's the job of a dedicated converter." The scope rule is now in AGENTS.md as a
   standing instruction. So the integrated form stays inside the designed comparisons, where it earns its
   place, and a community of three or more is reported rather than derived.
   The agent's reasoning, which her decision agrees with: **none of the three.** What grownet contributes is the per-pair
   derivation from *designed* comparisons, with the provenance and the refusals that go with it, and the
   integrated form is worth having inside those designs (on SMGDB00000007 it scored 0.41, 0.73 and 2.69
   times the observed chemostat steady state where the specified comparison lost an organism). Community
   time series are better served by the tools that specialize in them. What would help a reader who wants
   that route is an **export of mGrowthDB's community time series** in the shape those tools read, which
   is complementary rather than duplicative, and would be a small task of its own.

40. **A genus's carrying capacity, and techniques measured in different units** (Karoline, 2026-10-13,
   answering two questions the review of the 0.5.0 candidate raised). (a) A strain's capacity keeps to one
   medium (2026-10-07), and a genus of several strains took the median of its strains' capacities whatever
   their media, labeled "mixed: ...". Her words: "genus networks can't help but pool across media. If that's
   properly documented, then alright". So it stays, and the Merge to genus help says it: a genus arc is the
   median of arcs from its strains' media, and its rate and capacity are the medians of its strains'. (b)
   Where one organism's plateaus are in different units, the unit of the first study read won. Her words:
   "we cannot compare plateaus in different units, so the arc should only be computed if the same units can
   be compared. if different measurement techniques are available for the same studies, then priority
   should be given to the one with more time points. In the advanced options, we need to add a setting to
   optionally specify a technique." Measured on the corpus the same day: no strain has two per-strain
   techniques in one study, no replicate has both plate counts and flow cytometry at culture level, and
   different techniques share a unit string across studies (Blautia hydrogenotrophica is "Cells/mL" by 16S,
   qPCR and flow cytometry), so how (b) is built is being settled with her. SETTLED 2026-10-14 (#292), her
   answers to three design points: what counts as the same units is "Technique and unit" (a plateau or an
   arc is compared only with one measured by the same technique in the same unit); which one wins is "More
   time points" (one strain's plateaus across studies, a strain measured by several techniques in one
   replicate, a genus's strains, and a gLV cell, which is built from the arcs in its matrix's own unit; a
   tie in time points goes to more curves, and a tie left after that chooses none and says so, never the
   order things were read); and the Technique setting is "Curves of it only" (#140 still decides which
   culture-level counts exist, so never OD).
41. **A curve with no rising window** (SETTLED, Karoline, 2026-10-14, #293). `easylinear` returned the
   steepest window's slope, <= 0, where `growthrates` fits nothing ("no positively growing segment"): 16 of
   the 468 curves of SMGDB00000004 and 5 (#286's re-count). Asked whether such a curve should get no rate,
   as #229 (a) does for a refit that falls <= 0, her answer was "No rate". Shown that a curve without a rate
   is left out of a comparison (#41), so that three obligate arcs of SMGDB00000014 (Comamonas on
   Agrobacterium, whose Agrobacterium monocultures never rise) would disappear, her answer was "No rate,
   still no growth". So `rates.NoRise` gives no rate, with the reason, and a comparison reads the curve as
   not grown, as it read the slope; every live arc was measured unchanged (SMGDB00000014 and All with
   `--metric growth_rate`, All in gLV mode).

Once a default lands as a `Deriver`, the FP/BH slice reruns against it unchanged, so settling these does
not cost rework.
