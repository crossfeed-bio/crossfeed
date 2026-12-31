# What grownet does not know

This file lists the questions grownet cannot settle from the data it reads, what it publishes instead of a
number that would imply they were settled, and what would settle each one. It exists because those
questions kept reading as blockers while they are properly caveats: none of them stops a network or a gLV
package from being derived, and every one of them changes how a reader should take a number.

The rule behind it, which the rest of the tool already follows: **where the data cannot settle a question,
publish the measurement and name the weakness.** A censored cell of the adjacency matrix holds `NA` with
the bound on the arc rather than a number that cannot say it is a floor; a carrying capacity ships with
how far its curves fell from their peak; an arc ships the share of the course its rows cover; a gLV
package states what the model assumes rather than implying the assumptions hold. Those are not apologies,
they are the output.

Two things this file is not. It is not a list of defects: a defect gets fixed, and anything here is a
property of the designs mGrowthDB holds. And it is not a license to change what a published number means:
withholding a number or documenting a weakness costs nothing, while redefining a field's meaning moves the
format id (see the format contract in [AGENTS.md](../AGENTS.md)).

Each entry: **what is not known**, **what is published instead**, **what would settle it**, **what it
blocks**. The settled method decisions, with their reasoning, are in [METHOD_NOTES.md](METHOD_NOTES.md).
Entry 7, that the tool never establishes a mechanism, is the most general of them and has an open issue of
its own: it is why the tool's name is still in question.

---

## 1. Whether a monoculture rate is the rate that organism had in co-culture

**Not known.** The integrated form, which **gLV mode** selects, fits each organism's row by holding its
monoculture growth rate fixed and fitting the partners' coefficients around it. The arc is then the only free parameter left to
absorb any difference between that rate and the rate the organism actually had in the co-culture, so a few
per cent of such a difference can publish a significant arc that is not there. **No growth curve in a
monoculture-versus-co-culture design measures it**: the co-culture is a condition the monocultures were
never grown in.

**Which derivation this is about.** The held rate is the integrated form's, which **gLV mode** selects,
so everything in this entry is about an arc or a coefficient that form produced. The default derivation,
the comparison of replicate sets, holds no rate and carries none of the fields below: on the live corpus
`rate_mismatch_to_zero`, `se_rate_selection` and the `rate_unchecked` caution are on **0 of its 145 arcs**
(measured 2026-10-10). Its own limits are the two the network's `provisional` sentence names, which the
report prints under "about this derivation": a drop-out arc says the removed member affects the target
directly or through the others, and a coefficient from the comparison carries the organism's own density
as a confound.

**Published instead** (in gLV mode). `rate_mismatch_to_zero` on every arc: the fractional error in the held rate that
would move this arc's coefficient to zero, exactly, since the fit is affine in that rate. An arc needing
0.5 survives a 50 per cent error; one needing 0.04 does not. Where a study matched the organism to more
than one monoculture set, the spread of the rates those sets fitted enters `se` as a third component
(`se_rate_selection`, with `rate_selection_spread`), which is measured but is a **lower bound** on the gap,
since it compares two monoculture conditions rather than a monoculture with a co-culture. An arc whose
organism has one matched set in its study carries the `rate_unchecked` caution: nothing there checks the
assumption, which is not the same as checking it and passing. The report prints the mismatch beside the
q-value for the same reason.

**What would settle it.** A design that measures each organism's growth rate inside the co-culture, which
mGrowthDB's per-strain series can give where both members are counted over time. That is a derivation, not
a correction, and it is out of scope for 0.3.0.

**Blocks.** Nothing. It bounds how a p-value should be read, which is why the p-value decides nothing.

## 2. Whether a fitted growth rate is biologically plausible

**Not known.** Nothing in the derivation compares a growth rate with anything outside its own fit. The
guards are identifiability, model fit, growth above zero and the fit against the interaction-free null; a
rate's **magnitude** is never questioned.

**Re-measured live on 2026-10-11** with `derive --all --live --no-published --report-rates --rates <csv>`:
the corpus publishes **8 organism rate rows and none of them implies a doubling slower than 24 hours**.
This entry said "of 123 monoculture fits that pass every guard, three imply a doubling slower than 24
hours and all three are from one study of fast aquatic organisms". That study is SMGDB00000018, and
`derive SMGDB00000018 --live --report-rates --rates <csv>` now answers "no growth rate could be computed
for any organism of this network" and exits 1, writing no rates file. (Without `--rates` or `--glv` the
message is unreachable, because it is what refusing to write those files says, and the run exits 0 with an
empty network: that is the same class of wrong command this entry is correcting, caught in it.) so the three implausible fits reach no
artifact a reader can produce and the denominator cannot be recovered from one either. **The limitation
itself is unchanged**: nothing still compares a rate's magnitude with anything outside its own fit, and
it would go unnoticed again the moment such a fit publishes.

**Published instead.** The doubling time the rate implies, `ln(2) / r`, in `growth_rates.csv` and beside
every rate in the report. It catches nothing automatically; it converts a number nobody rejects at a
glance into one they do, which is the only cheap half of this question.

**What would settle it.** Either a cited per-taxon bound, which is a scientific statement about those
organisms and needs a source rather than a judgement, or a tripwire that compares a study's fits against
the corpus, since the implausibility is concentrated in one study rather than scattered. The second needs
no citation and is the better first move; it waits until something published rests on such fits.

**Blocks.** Nothing today: that study derives no arcs, so no matrix cell rests on those fits. The rate
still publishes in the rates table, which is why the doubling time is printed there.

## 3. What the absence threshold means inside a matrix

**Not known.** An arc below the absence threshold is reported as no interaction, which is a statement
about evidence. A matrix cell of zero is a statement about the model: that organism has no effect on this
one. The two are not the same claim, and the threshold was chosen for the first.

**Published instead.** The threshold and its k travel with every network (`meta.absence`), the matrix
package names the cells it left at zero for disagreeing in sign, and `effect_over_sd` is published per arc
so a reader can apply another k without rederiving.

**What would settle it.** A decision about what a zero cell asserts, which is a modeling choice rather
than a measurement. It is open on #124 with the background Karoline asked for.

**Blocks.** Nothing. It changes what a zero in the matrix should be read as.

## 4. Which abundance a partner's coefficient should be divided by

**Not known.** A per-capita coefficient needs one partner abundance, and a batch co-culture gives a curve.
The mean over the window the rate estimator fitted is what the package uses; the maximum, the value at the
window's end and the mean over the whole course are all defensible and give different numbers.

**Published instead.** The choice is stated in the package README and in the help page, the partner's
abundance travels on **every arc that has one** (`partner_abundance`, with its unit and the number of
replicates behind it), and nothing is converted between abundance units: a search spanning several writes
one matrix per unit rather than one matrix with invented conversions. **An arc from a drop-out design
carries no partner abundance**, because the comparison is a community against the same community without
one member and there is no single partner whose level the effect is per unit of: on the live corpus that
is 23 of 145 arcs with an abundance and 122 without (measured 2026-10-10). Such an arc reaches no
coefficient matrix, which is why a package is built in gLV mode, where drop-out designs are off.

**What would settle it.** Agreement on what `x_j_star` is, or a reader-supplied unit bridge, both open on
#124.

**Blocks.** Nothing. It is a stated convention whose inputs are published, so a reader can recompute a
cell under another choice.

## 5. When a culture has reached stationary phase

**Not known.** `reached_stationary` certifies a plateau over a curve's last fifth, which accepts a culture
that grew, peaked and then declined, and records its peak as the plateau. Reading the condition at the end
of the curve instead would refuse those curves and lose their capacities.

**Published instead.** The carrying capacity ships with `capacity_fall`, the median factor by which those
curves fell from their peak, and with how many curves gave no capacity and why. A reader can see a
declining culture rather than discovering it.

**What would settle it.** A decision about which definition the plateau should take, with the capacities
it would gain or lose measured first. Open in METHOD_NOTES.

**Blocks.** Nothing. It changes which curves certify a capacity.

## 6. Whether the gLV model describes these communities at all

**Not known, and partly known to be false.** A gLV model assumes pairwise interactions that add up and
coefficients that do not change with the environment. In a batch culture the medium changes as the culture
grows, and with it the interactions: a pair that competes for a resource while it is plentiful can
cross-feed on what is left once it is gone. A higher-order interaction, where a third organism changes how
two others affect each other, has no term in this model and cannot be fitted into one.

**Published instead.** The package README and the help page state both assumptions in full, every arc
reports the share of the measured course its rows cover (`fit_window_share`, with the `window_partial`
caution below a half), and each coefficient's medium travels with it, since a simulation is of one
environment.

**What would settle it.** Nothing within batch growth data. Designs that hold the environment fixed, such
as the chemostats mGrowthDB holds, test the parameters rather than the assumption; a community series with
more than two members would let a higher-order term be fitted, which is a different model.

**Blocks.** Nothing. It is the standing caveat on every number in a gLV package.

## 7. Why an arc exists

**Not known, and the design cannot know it.** grownet observes that a partner's presence changed a growth
outcome. It does not observe the route by which it did. **Even where the gLV fit is perfect, a non-zero
coefficient cannot tell a metabolite handed from one organism to the other from a pH shift, from
competition for a shared resource, or from one organism sparing another a cost.** The arc is identical in
all four cases. This is not entry 6 in other words: that one is about the model's functional form, this
one is about attribution, and a perfect fit leaves it exactly where it was.

It is Karoline's own point, and it is why the tool's name is an open question (#71, 2026-09-27, her
words): "we need to change the tool name. 'crossfeed' is misleading since species can interact for any
reason, so it should be removed from the legend."

**Published instead.** The effect's direction and its size, the medium every arc and every coefficient was
measured in, and **no mechanism word anywhere in the output**: `facilitation` is defined as the target
growing more with the source and `inhibition` as less, which is a direction and not a route. The legend is
titled "Interaction network legend" for the same reason, and the name of the tool is the one place a
reader still meets an implication the output never makes.

**What would settle it.** A designed experiment rather than an observation: spent medium or a transwell to
separate contact from diffusible, isotope labelling for a handoff, a defined-medium dropout for a required
metabolite. None of that is in a growth-curve database.

**Blocks.** Nothing. It is the standing caveat behind the tool's own naming question, and the reason every
output says effect rather than mechanism.

## 8. What a drop-out arc is about

**Not known from one arc.** A drop-out arc compares a community without one member with the full
community. Every drop-out arc to the same target is computed against **the same** full-community
measurement, so each one is how the target fared in that community plus what this removal did, and only
the second part is about the member removed. Decomposing the 108 drop-out arcs of study 8 that carry a
strength, the target explained **61.6 per cent** of their variance and the removed member **11.1 per cent**
(#209). The comparison the design offers, each removal against the other removals of the same target, was
named as a prerequisite under setting 5 of METHOD_NOTES, and is now published beside each arc rather than
made the comparison.

Where a pair is also measured on its own, the two designs can disagree, and that is a finding rather than
an error: on the live corpus *Roseburia intestinalis* on *Blautia hydrogenotrophica* in Wilkins-Chalgren is
an inhibition from the biculture (q 0.0014) and a facilitation from the drop-out (q 0.0002). Karoline
(2026-10-10) called it of interest, since it "just shows that higher order interactions matter" (#207). The
overlap that would let one design check the other is narrow: **3 ordered pairs** of the 145 arcs in the All
network are measured both ways (measured on the 0.4.0 artifact, 2026-10-12), and mGrowthDB holds no more.

**Published instead.** Every drop-out arc is marked as possibly indirect, and the network's `provisional`
sentence says both limits. Each drop-out arc carries `vs_other_removals`, its strength minus the median of
the other removals of its target against the same reference (#209 option 2, Karoline 2026-10-12). The report lists the drop-out arcs that share one reference, by target, so a
reader compares the arcs of a group with each other before reading one alone, and it lists every pair
measured both ways with opposite effects, with both arcs.

**What would settle it.** For the shared reference, making the comparison with the other removals the
comparison itself, which was not taken (#209 option 3): under Karoline's reading that higher-order
interactions matter, the level is part of what a drop-out arc means. For the designs disagreeing, nothing
needs settling: it is the measurement.

**Blocks.** Nothing.

## 9. What a spent-medium arc is about

**Not known.** Whether the effect measured in a cell-free supernatant is the effect its donor would have
on the recipient in a shared vessel. The donor is absent. What the recipient meets is what the donor left
in the medium up to the moment the supernatant was taken off it, with nothing consuming or excreting after
that, while a live partner keeps doing both. So the comparison measures the spent medium, and the organism
that made it only through what it left.

The live corpus shows how far the two can part. One ordered pair is measured both ways, of the 26 pairs
that carry a spent-medium arc against the 291 the other designs cover: *Bacteroides thetaiotaomicron* on
*Escherichia coli* K-12 MG1655 is **no interaction** from the drop-out community (strength 0.1364, q 0.272,
by qPCR in mZMB with lactose) and **inhibition** from the supernatant on four of the five carbon sources
the donor was grown on (-6.64 at q 0.060, -6.59 at q 0.284, -4.23 at q 0.041, -0.94 at q 0.251), with
facilitation on the fifth (+1.04 at q 0.034, the lowest q of the five). The sugar the donor ate changes the
sign of the arc.

A second limit is structural. A gLV coefficient is defined against the partner's abundance, and a
supernatant has none to divide by: no organism of the donor is in the vessel. None of the 146
spent-medium arcs of the All network carries a `partner_abundance`, where 33 of its 124 biculture arcs do,
so a spent-medium arc does not become a coefficient. gLV mode reads co-cultures through the integrated
form and never rests a row on one.

And the evidence type rests on one study. All 146 arcs come from SMGDB00000024: 26 ordered pairs over 3
donors and 10 recipients, one arc per carbon source rather than one merged arc per pair, every one
measured as a whole-culture optical density and read as an area under the curve. 136 are quantified, 8
abolished and 2 obligate, and 26 fall below the absence threshold (measured 2026-12-31).

**Published instead.** `evidence` carries `spent_medium`, beside any other design the same arc rests on.
`technique` says the measurement was a culture-level optical density, which is a ratio between the two
sides and not an abundance. `collection_time` says when the supernatant was taken off its maker, in the
study's own words, and reads `unrecorded` on all 146 arcs because no study in mGrowthDB records it. The
count beside the adjacency matrix says how many spent-medium arcs the grid leaves out and how many of
those were judged no interaction, and the help's table of what an arc's fields mean describes a
supernatant comparison rather than a co-culture alone.

**What would settle it.** A study that measures the same pair both ways, in co-culture and in the donor's
supernatant, and records when the supernatant was taken. The corpus holds one such pair today and the two
designs disagree on it, which is a finding and not a sample.

**Blocks.** Nothing a co-culture arc does not. It rules this design out as a source of gLV coefficients,
which gLV mode already avoids by reading co-cultures.

## 10. Whether any chemostat design in the corpus determines a gLV row

**Not known from the corpus, and the derivation says so rather than fitting it.** The steady-state
derivation solves, for each organism, one steady-state equation per member present. An organism's row has
one unknown for its own limitation and one for each partner it met at a steady state, so it needs at
least that many communities holding it, at one medium and one dilution rate: its monoculture and a pair
with each partner, or the monocultures and every community missing one member.

Derived live over all 34 studies on 2026-12-31, `--derivation steady` returns **0 nodes and 0 arcs**. One
community in the corpus sits at an unperturbed steady state, in SMGDB00000005 at D 0.04 per h in
Wilkins-Chalgren with 3 organisms present, and alone it determines no row. Of the runs the derivation set
aside, 8 record no dilution rate on their compartments, 8 do not record whether their end was perturbed, 7
hold no usable per-strain series, and 5 name no organism their study's records match.

**Published instead.** No network. The run reports that no chemostat design here determines a row, names
what each organism lacks, and points the reader to the batch derivations, which is the whole of what the
data supports.

**What would settle it.** Chemostat runs of the monocultures and of the pairs, or of the monocultures and
every leave-one-out community, at one medium and one dilution rate, with the dilution rate recorded on the
compartments and the perturbation state recorded. That is a question for whoever runs the experiment, not
a reading the tool can recover.

**Blocks.** The steady derivation entirely, on this corpus. It is off by default, so nothing a reader sees
rests on it.


---

Each entry above is a live issue or a settled decision with its measurements: #155 item 1, #173, #124 (items
1, 6 and 7), the `reached_stationary` decision in METHOD_NOTES, the model assumptions the gLV package states,
#71, the naming question entry 7 belongs to, #207 and #209 for entry 8, the spent-media feature #354 for entry
9, and the steady-state derivation #310 for entry 10. The numbers quoted here were measured on mGrowthDB as it
stood on 2026-10-08, and those of entries 9 and 10 on 2026-12-31; they move with it, and the report beside any
download says what was read and when.
