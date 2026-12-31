"""The help page of the local page (#78): settings, arc attributes, decisions, the command line, Q&A.

The content is data, keyed by the names the code uses, so the tests can require an entry for every
advanced setting (`gui.DEFAULTS`), every command line option of `derive`, and every node and edge field of
the model. Adding any of those without a line here fails the tests, the same way the legend works.
"""
from __future__ import annotations

import html
import re

from . import __version__, rbridge
from .brand import COMMAND, NAME
from .idea import idea_figure

REPOSITORY = "https://github.com/crossfeed-bio/crossfeed"
R_INSTALL = rbridge.INSTALL_R
R_TROUBLE = rbridge.INSTALL_TROUBLE
ISSUES = f"{REPOSITORY}/issues"
NEW_ISSUE = f"{ISSUES}/new/choose"
MGROWTHDB = "https://mgrowthdb.gbiomed.kuleuven.be"
# the local page's download of the Cytoscape style; the token is filled in when the page is written
STYLE_LINK = "/grownet_style.xml?token=__TOKEN__"

# The About page (#80): the wording Craig agreed to on #80, naming both builders; change it only with
# their agreement.
ABOUT = (f"{NAME} was built by Karoline Faust (KU Leuven) and Craig Heilmann (Syntropa), working through "
         "their AI coding agents (Claude).")

# What the next release brings, while it is in development: merged and not yet released, in the words of the
# log below (Karoline, 2026-11-06: "is the About section updated?"; it said nothing since 0.5.0). The release
# check refuses a tag while this is not empty, so at a release its lines move under the version with its date.
# Each line names, in the comment above it, the pull request(s) it describes, so the release pull request can
# drop the line of any that did not merge before tagging (RELEASING.md step 1). Numbers stay in these
# comments, never in the strings: the page is read by users.
NEXT = (
    # #358, with its reader (#356), its comparison (#357) and its setting (#360)
    "Interactions are derived from spent-medium experiments too, where one organism grows in the cell-free "
    "supernatant of another: a third kind of evidence beside the biculture and the drop-out comparisons. It "
    "is on by default, and Advanced settings and --no-spent-medium turn it off.",
    # #367, merged to the format id by #374
    "An arc merged from several designs lists every kind of evidence it rests on, where it named one "
    "before, so a pair measured both as a biculture and in a spent medium says so. The network format "
    "moves to /v7 for it.",
    # #359, the new arc field
    "A spent-medium arc says when the supernatant it rests on was taken off the organism that made it, in "
    "the study's own words, or that the study does not record it, which is every study mGrowthDB holds "
    "today.",
    # #359, what the older published files hold
    "The daily All network is still published in every format from /v3 on, and the older files leave out "
    "the arcs their readers cannot name, so an installed copy of an earlier version is served what it was "
    "served before and gains the spent-medium arcs when it upgrades.",
    # #357
    "A spent-medium comparison may rest on a whole-culture optical density, read as a ratio between the two "
    "sides and never as an abundance. The technique on the arc says which measurement it was.",
    # #355
    "A stated carbon source tells two media apart, so a study that grows its organisms on several sugars in "
    "one base medium is read as several media rather than as one.",
    # #377, the counts and the surfaces
    "The count beside the adjacency matrix covers every arc the grid leaves out, and says how many of them "
    "were judged no interaction. The table of what an arc's fields mean describes the spent-medium arcs it "
    "covers, where it defined them by a co-culture alone.",
    # #375, merged by #376
    "The help, the page and the command line say what gLV mode changes and which format id the files carry.",
)

# What changed in each release, a few lines each, newest first (Karoline, 2026-10-04: "a small log of what
# happened in each new release"). The changelog in the repository is the full record; this is the summary a
# user of the page wants, so each line says what they can now do rather than what moved in the code. A test
# requires the newest entry to be this version, so a release cannot forget it.
RELEASES = (
    ("0.6.0", "2026-11-16", (
        "On the whole of mGrowthDB, the All network is the same as 0.5.0's in every arc and every number, by "
        "default, under the integrated form and in gLV mode: its arcs gain the technique, and the default "
        "derivation's a note on their starting densities.",
        "Leave the species box empty to search every species in the media or studies of the second box; leave "
        "both boxes empty for the All network. The All button is gone, and gLV example fills the page and "
        "waits for Find interactions, as Example does.",
        "The second box applies under every derivation: naming a medium, an experiment or a study narrows a "
        "gLV-mode search too, where only the default derivation read it before, so a gLV-mode result changes "
        "when one is named.",
        "Every arc records how its target was measured (fc, qpcr, plates, ...), and a genus node lists the "
        "strains it stands for: the network format moves to /v5, and the daily All network is still published "
        "for earlier versions. Merging parallel arcs crosses techniques and names them, and the page shows a "
        "merged arc as a median with its range.",
        "Every arc of the default derivation whose two sides have a first value says what they started at, and "
        "warns where they differ more than 3 times, as 61 of the 190 drop-out arcs in mGrowthDB did on "
        "2026-11-06, counting those below the absence threshold, up to 117 times.",
        "A third derivation, for gLV mode: the rows fitted from the chemostat steady states of "
        "sub-communities, every sub-community counting, across studies where the medium matches, its package "
        "at one dilution rate, which its rates name. It says what each organism lacks; on a published "
        "12-species model, monocultures and pairs give 126 of its 132 coefficients.",
        "The chemostat check and a gLV package's README name the state the package settles in, with the "
        "organisms it keeps and the ones it loses, where they named every organism that the solution with all "
        "of them present put at or below zero, including ones a simulation keeps.",
        "The Baranyi growth-rate fit reaches its best fit where a lag collapses; nothing changes by default.",
        "The help explains what a merged arc and a merged node carry, sets species names in italics, and reads "
        "more easily, with no issue numbers, and the R package's summary of a gLV package reads more cleanly.",
        "The result shows the adjacency matrix as an image, and in gLV mode each matrix of fitted "
        "coefficients: green for a positive effect, orange-red for a negative one, with a legend, and a hover "
        "on each cell that names the studies and experiments behind it. Each image downloads as SVG.",
        "The help says which standard deviation the absence threshold uses under each derivation.",
    )),
    ("0.5.0", "2026-10-14", (
        "No arc and no number of a derived network changes: measured on the whole of mGrowthDB against "
        "0.4.0, by default, with growth rates and in gLV mode. What changes is what the files say.",
        "The network format moves to /v4, for the unit of a metric and the interval it was computed over, "
        "how a drop-out arc compares with the other removals, and why a taxon id is not a node's identity. The "
        "gLV package moves to grownet.glv/v2, and says which media its cells hold.",
        "A copy installed with uv on a Mac can read mGrowthDB: certificates are checked against the "
        "computer's own, with truststore, grownet's one runtime dependency.",
        "A curve with no rising window has no growth rate, and is still read as not grown. Plateaus and "
        "arcs are compared only within one technique and unit, the one with more time points winning, "
        "and a new Technique setting keeps the curves of one technique.",
    )),
    ("0.4.0", "2026-10-11", (
        "The default derivation is the specified comparison again, and gLV mode selects the integrated "
        "form. Every network derived without gLV mode changes and almost all of them grow: on the whole "
        "of mGrowthDB the default goes from 12 arcs to 145, over 24 organisms instead of 9, with 15 "
        "censored arcs where there were none.",
        "Two days of review after 0.3.0 found 104 things to correct, and most of them are what the tool "
        "SAID about what it did rather than what it computed: a meta block that reported the no-growth "
        "rule as applied under a derivation that has no such rule, settings recorded as used by a "
        "derivation that never reads them, and nine written measurements that no longer reproduced.",
        "The spread behind an arc's third error component is taken over the monoculture sets a run "
        "matched rather than the arcs that survived, which was 4.96 times too small on one study: under "
        "gLV mode 4 of 16 p-values move, one crosses 0.05, and two arcs fall below the threshold.",
        "The spike limit applies under the integrated form, where it did nothing at all, though at the "
        "default factor no curve in mGrowthDB reaches it.",
        "The GraphML says which format it is, where it came from and how to cite it. A /v0 and a /v3 "
        "file had identical column names and inverted significance with nothing to tell them apart.",
        "The published daily artifact carries the whole result it says it holds, including the arcs the "
        "absence threshold left out, and an identity a reader can quote when asked which version they "
        "used.",
    )),
    ("0.3.0", "2026-10-06", (
        "The gLV parameters are fitted coefficients, not effect sizes: the diagonal is -r_i / K_i from "
        "each organism's own plateau, and an off-diagonal cell is whatever its derivation fitted, which "
        "the package states. Every cell is a per-capita effect in 1/(time x abundance), so nothing in "
        "the package is a convention and nothing needs scaling.",
        "One matrix per abundance unit, since a conversion between cells, colony-forming units and grams "
        "would have to be invented. The page says before the download when a package will hold more "
        "than one.",
        "A pair where one side did not grow is a measurement too, not a stated extreme: its coefficient "
        "comes from the rate that was measured and the one that was 0. In the plain adjacency matrix such "
        "a cell now holds NA instead of +/-10, and the measured bound the no-growth rule gives it travels "
        "on the arc, which can say it is a bound where a cell cannot.",
        "A growth rate now travels with the lag the Baranyi fit found, the estimator that produced it "
        "and the organism's carrying capacity, which are the three numbers a coefficient is made of.",
        "Every growth rate is printed with the doubling time it implies, in the rates file and in the "
        "report. No stage of the derivation asks whether a rate is plausible, and 47 hours is rejected "
        "at a glance where 0.0147 per hour is not.",
        "A package can be scored against the chemostat steady states mGrowthDB holds for the same "
        "organisms, which were never used to fit it: predicted against observed, per organism.",
        "A gLV example button beside All: it fills both boxes and the settings for a package that "
        "settles, and runs the search. The help walks that package through miaSim step by step, and "
        "ends by holding the simulated steady state against the co-culture it was fitted from.",
        # 0.3.0 is tagged and published, so this says what 0.3.0 did and is not rewritten when the
        # behavior changes afterwards: "a tagged version is never reused for changed content"
        # (CHANGELOG's own preamble). The derivation went back to the comparison on 2026-10-10, and the
        # next version's entry records that. What this sentence may NOT do is leave a reader of THIS
        # build told that their own default is the other derivation: a test pins the newest entry to
        # `__version__`, so this list is read as "what your version does", and `__version__` does not
        # move until the release. So the change is stated here in the past tense rather than hidden
        # behind it (found reviewing #199, 2026-10-10: the page said the integrated form was the
        # default while `DEFAULTS["derivation"]` said the comparison).
        "0.3.0 made the integrated form the default derivation: it fits each organism's whole row from "
        "the measured time course instead of comparing replicate sets, which needs no growth property "
        "and gives the coefficients directly.",
        "That default was reversed after 0.3.0 was tagged. On this build the comparison of replicate "
        "sets is the default again and gLV mode is what selects the integrated form; either one is "
        "Derivation in Advanced settings, or --derivation.",
        "Send to R and the R package carry the same numbers as the download, and the package reads the "
        "parameters of 0.2.0 as well, telling the two apart.",
    )),
    ("0.2.0", "2026-10-04", (
        "Export a network as an adjacency matrix, and as the parameters a generalized Lotka-Volterra "
        "simulation takes: the interaction matrix, the growth rates beside it and a README of what the "
        "numbers are and are not.",
        "Send those parameters straight into R, with the companion package in the repository's r folder; "
        "it hands them to miaSim or to your own code, and it carries their caveats with them.",
        "A second box beside the species says where to look: a medium, an experiment or a study. Every arc "
        "now records the medium it was measured in.",
        "The gLV mode switch sets what a simulation needs: growth rates on, drop-out communities off.",
        "significance is now -log10 of the q-value, so larger means stronger evidence, and the q-value has "
        "its own column. A network said it speaks grownet.interaction_network/v1 because of it.",
        "Arcs below the absence threshold are left out of the downloads and of Cytoscape, so the page, the "
        "files and Cytoscape all count the same interactions.",
    )),
    ("0.1.0", "2026-09-29", (
        "The first release: the local page, the command line, networks as JSON or GraphML, Send to "
        "Cytoscape with the legend's style, and the report that says how every arc was derived.",
    )),
)

# key in gui.DEFAULTS -> (label on the page, command line flag, what it does and when to change it)
SETTINGS = {
    "derivation": ("Derivation", "--derivation replicate|integrated|steady",
                   "How an interaction is derived. The first two answer different questions and neither is "
                   "the stricter version of the other, so each is the default for its own job. "
                   "replicate (the default) is the comparison the collaboration specified, a growth "
                   "property of the replicates in the set that holds the partner, or what it left behind, "
                   "against the replicates without it. It "
                   "needs only two measurements per set, so a sparsely sampled study still gives it "
                   "something, and it is the only form that gives the three kinds of evidence a network "
                   "rests on besides a biculture: an arc from a community compared with the same "
                   "community without one member (drop-out), an arc from an organism grown in the "
                   "cell-free supernatant another left behind (spent medium), and a censored arc with "
                   "the measured bound the no-growth rule puts on it. Its weakness is the coefficient: "
                   "a coefficient from it "
                   "is a difference of two separately fitted rates divided by one partner mean, which "
                   "carries the organism's own density as a confound, and no number of replicates "
                   "removes it. "
                   "integrated, which gLV mode selects, fits each organism's whole row from the time "
                   "course, ln(x_i(T) / x_i(0)) = r_i T + sum_j A_ij integral(x_j dt), over its growth "
                   "phase, so it needs no growth property and no abundance of its own to divide by, and "
                   "it gives the gLV coefficients directly. That is why a package is built from it. Each "
                   "arc carries the spread of its coefficient over the co-culture replicates and over "
                   "leaving out each monoculture replicate, how much of the organism's log abundance "
                   "change the fit explains, and the condition number of the design; a row that explains "
                   "less than predicting nothing does is refused and named, as is a row the design "
                   "cannot identify. Its weaknesses are what it cannot express: a community of three or "
                   "more is reported rather than derived, so it gives no drop-out arc at all, and it has "
                   "no no-growth rule, so no censored arc and no measured bound. It also needs a time "
                   "course: a study measured at two or three points gives it nothing. "
                   "steady, off by default and meant for gLV mode, fits the rows from the steady states of "
                   "chemostat sub-communities instead of from growth curves, and reads continuous cultures "
                   "only; see The derivation from chemostat steady states."),
    "metric": ("Growth property", "--metric auc|max|growth_rate",
               "The growth property compared with and without the partner. The area under the curve (auc, "
               "the default) combines lag, rate and yield in one number; the maximal abundance (max) keeps "
               "yield only; growth_rate is the maximum specific growth rate, set by the two settings below."),
    "rate_method": ("Growth rate method", "--rate-method easylinear|baranyi",
                    "Used with growth_rate. easylinear (the default) fits straight lines to log abundance over "
                    "sliding windows and takes the steepest part, as mGrowthDB computes the rates it reports "
                    "(measured live on 2026-10-11 it matches them on 2132 of 2161 curves within 10 per cent, "
                    "median ratio 0.9998). baranyi fits the Baranyi-Roberts growth "
                    "model to the curve up to the end of the plateau after its maximum, so a decline after the peak "
                    "does not matter; a curve "
                    "it still does not describe (for example two growth phases) is left out and reported, never "
                    "given another number."),
    "rate_window": ("Growth rate window", "--rate-window N",
                    "Used with easylinear: how many consecutive points each fitted line spans. 5, the default, "
                    "is what mGrowthDB uses; fewer points follow noise, more flatten the steepest part."),
    "include_low_quality": ("Show low-quality edges", "--include-low-quality",
                            "Low-quality edges carry a quality flag (pooled strains, a continuous culture "
                            "compared on a measure that does not suit it, a "
                            "drop-out whose removed member was still detected). They are computed but not "
                            "shown by default, and never read as an absence of interaction. Single-replicate "
                            "edges are always shown, flagged."),
    "include_absent": ("Include arcs below the absence threshold", "--include-absent",
                       "Off by default, so a downloaded file and a network sent to Cytoscape hold exactly "
                       "the interactions this page counts: one number everywhere. The arcs the threshold "
                       "marked absent are reported in their own section of the result and in the report, "
                       "with how many there were. Tick it to keep them in the file as well, with status "
                       "absent: each carries effect_over_sd, the quantity k cuts, so you can move the "
                       "threshold in Cytoscape on that column without searching again."),
    "include_spent_medium": ("Include spent-media experiments", "--no-spent-medium",
                            "Arcs from an organism grown in the cell-free supernatant another organism left "
                            "behind, against the same organism grown in the plain medium on the same carbon "
                            "source, which is the control. On by default; --no-spent-medium leaves them "
                            "out. The organism whose supernatant it is was never in that vessel, so the arc "
                            "is the effect of what it left behind: it carries no partner abundance, there "
                            "is nothing of that organism to average, and the adjacency matrix holds no such "
                            "arc, since a cell of the matrix multiplies the actor's abundance. One arc per "
                            "carbon source and per recipient strain record, because what an organism "
                            "leaves depends on what it was fed and the control is that strain's own "
                            "monoculture: where several strains of one species are one node, a pair of "
                            "nodes carries several arcs on one carbon source. "
                            "Each arc says when the supernatant was taken off that organism, or that no "
                            "collection time could be read from the study, which is the case for every "
                            "study mGrowthDB holds today: how long it grew first changes what it "
                            "leaves, so two arcs from "
                            "supernatants collected at different times are not the same measurement. An "
                            "run whose donor and recipient are the same species gives no arc, even where "
                            "they are two strains and two nodes of this network: that measures "
                            "competition within one species. Where such runs are measured by the "
                            "optical density "
                            "of the whole culture, which is how the one study holding them measures them, "
                            "the ratio rests on a culture-level proxy and every arc says so. It governs "
                            "the default derivation: the integrated and steady-state forms make no such "
                            "comparison, so under them this setting changes nothing. The gLV mode button "
                            "unticks it."),
    "include_dropout": ("Include drop-out communities", "--no-dropout",
                        "Arcs from a community compared with the same community without one member. On by "
                        "default; --no-dropout leaves them out. Such an arc says the removed member affects "
                        "the target, directly or through other members, so it is labeled evidence dropout, "
                        "and the gLV mode button unticks it: a gLV coefficient is meant to be the direct "
                        "effect of one organism on another, which an arc that may act through a third "
                        "species is not. It governs the default derivation, where it decides most of the "
                        "network: on the live corpus, with it the All network holds 356 arcs over 42 "
                        "organisms and without it 234 arcs over 30, because 122 of those arcs are "
                        "drop-out arcs (2026-12-22). It changes nothing under the integrated form, which gLV mode "
                        "selects: that one refuses a community of three or more members, since fitting a "
                        "row inside one is a new kind of evidence and needs a decision first."),
    "include_non_batch": ("Include chemostat and serial dilution experiments", "--include-non-batch",
                          "What a continuous culture can be compared on depends on the growth property. With "
                          "max it is derived without this setting: the level such a culture settles at is "
                          "comparable with and without a partner, and those arcs are shown with the caution "
                          "continuous_culture. With auc or a growth rate it is left out, because the area "
                          "under a diluted run says how long it ran and its growth rate is the dilution "
                          "rate; this setting derives it anyway, and then the edges carry the non_batch "
                          "flag and are hidden with the other low-quality ones. A comparison never mixes "
                          "modes: a chemostat co-culture is compared only with chemostat monocultures."),
    "absence_threshold": ("Absence threshold k", "--absence-threshold K",
                          "Decides when an interaction counts as absent, that is, when the data show the "
                          "species do not affect each other: its effect is small against its own spread, "
                          "|log2 mean| < k times the standard deviation. The default 1 means the mean plus "
                          "or minus its sd crosses zero. Raise k for a stricter network, where fewer "
                          "interactions count as present; 0 marks only a mean of exactly zero absent. Absent "
                          "interactions are reported, and kept in the downloads with status absent when "
                          "Include arcs below the absence threshold is on."),
    "correction": ("Multiple testing correction", "--correction bh|by",
                   "How the p-values of the test the derivation ran are adjusted for multiple testing, over every "
                   "comparison one search tests (every arc of every study it reads, absent and low-quality "
                   "ones included): Benjamini-Hochberg (default) or the more conservative "
                   "Benjamini-Yekutieli, which holds under any dependence between tests. The adjusted "
                   "p-value is the q-value, the number the result table heads q. It supports an "
                   "interaction and decides nothing, unless the filter below is on (see How an interaction "
                   "is decided, above)."),
    "max_adjusted_p": ("Filter on the q-value", "--max-adjusted-p Q",
                       "The q-value is the p-value adjusted for multiple testing: the two names mean the "
                       "same number, and the result table heads that column q. "
                       "Off by default. When ticked, an interaction whose q-value is above the "
                       "threshold (0.05 unless you type another) is left out as well, and the page and the "
                       "file count how many. Absent and undetermined arcs are not interactions and stay as "
                       "they are; an arc without a p-value (obligate, abolished, a single replicate) is kept "
                       "and marked untested; merging uses only the arcs that passed. It is off by default for "
                       "two reasons: with two or three replicates per side, as in most of mGrowthDB, the test "
                       "misses many real effects, and a q-value depends on the other comparisons "
                       "in the same search, so the same arc can pass in one search and fail in another. "
                       "Turn it on for a network whose false discovery rate is controlled, at the cost of "
                       "missing effects (see How an interaction is decided, above)."),
    "spike_factor": ("Spike limit", "--spike-factor F",
                     "A replicate curve with one or two interior points more than F times above both "
                     "neighbors (default 100) is left out and reported, with the other measurements of the "
                     "same replicate named. 0 keeps every curve."),
    "capacity_max_fall": ("Carrying capacity decline limit", "--capacity-max-fall F",
                         "A monoculture that grew, reached a peak and then declined has stopped growing, "
                         "so it is certified as having reached stationary phase, and the carrying "
                         "capacity recorded for it is that peak. A curve whose last measurement is below "
                         "1/F of its peak (default 10) gives no capacity and is named with the others "
                         "that gave none, because there the peak is a spike rather than a level the "
                         "culture held. A decline is the ordinary shape of a batch culture, so this is a "
                         "limit on how far, not a refusal of decline: 0 keeps every certified plateau."),
    "no_growth_alpha": ("No-growth alpha", "--no-growth-alpha ALPHA",
                        "Before any comparison, grownet checks that a species grew. It takes the replicate "
                        "growth curves of that species in one culture condition (alone, or with its "
                        "partner) and tests their rise, log2(maximum / first time point) per replicate, "
                        "with a paired t-test; each curve's maximum is taken at whatever time that curve "
                        "peaks. Curves that rose neither significantly at this level nor by the factor "
                        "below did not grow, which makes an interaction obligate or abolished. 0 switches "
                        "the check off."),
    "no_growth_factor": ("No-growth factor", "--no-growth-factor F",
                         "The rise that counts as growth whatever the test says: the geometric mean, over "
                         "the replicate growth curves, of maximum / first time point. 1.5 is a medium "
                         "default; 2 (one doubling) is more stringent. 0 leaves the test alone."),
    "merge_arcs": ("Merge parallel arcs", "--merge-arcs",
                   "Off by default, since interactions are condition-specific. On, the arcs from one strain to "
                   "another, across conditions, studies and evidence, become one arc: its strength is the median "
                   "of their log2 means, with the range, and it lists every study, experiment and condition it "
                   "rests on. Arcs whose signs disagree are not merged; absent arcs stay separate. What each "
                   "attribute of a merged arc means is under Arc and node attributes."),
    "merge_genera": ("Merge to genus", "--merge-genera",
                     "Off by default. On, every strain becomes its genus, and the arcs between two genera merge "
                     "by sign, so two genera can be joined by a facilitation arc and an inhibition arc. The "
                     "strength is the median of the merged arcs' log2 means, with the range, and "
                     "supporting_pairs counts the distinct species pairs behind the arc, or strain pairs when "
                     "only NCBI taxon ids were entered. Interactions within one genus stay, as an arc from the "
                     "genus to itself; absent arcs become one absent arc per genus pair, hidden as before. With "
                     "Merge parallel arcs on as well, the arcs of each pair are merged across studies first, so "
                     "a pair measured in several studies counts once. The genus is the first word of the name "
                     "mGrowthDB records, not NCBI's lineage, so a reclassified genus follows its names. A genus "
                     "network pools across media: a genus arc is the median of arcs measured in whatever media "
                     "its strains were, and its medium lists them all; with growth rates reported, a genus's "
                     "rate and carrying capacity are the medians of its strains' own, and its capacity's medium "
                     "reads \"mixed: ...\" where the strains plateaued in different media. A strain's capacity "
                     "keeps to one medium; a genus cannot, which is why the medium is named."),
    "min_studies": ("Minimum supporting studies", "--min-studies N",
                    "Keeps arcs resting on at least this many studies. Above 1 it needs merged arcs, since an "
                    "arc as derived rests on one study."),
    "conditions": ("Media, experiments or studies", "--conditions NAME [NAME ...]",
                   "This one is the second box beside the species, not an advanced setting, because it says "
                   "where to look rather than how to decide an interaction. Empty by default, which looks "
                   "at every medium. A medium is matched as text, case-insensitively, against the medium "
                   "name mGrowthDB records on the experiment's compartments, its description and its name, "
                   "so \"wilkins\" finds every spelling of Wilkins-Chalgren and \"mucin\" finds the "
                   "experiments that mention it; an id picks one study (SMGDB...) or one experiment "
                   "(EMGDB...), and naming a comparison keeps the monocultures it is made against. One "
                   "word can reach several media: a medium with a sugar added or a carbon source left out "
                   "is another environment, and SMGDB00000026 varies the sugars in Wilkins-Chalgren "
                   "seventeen ways. Those are never pooled, they give separate arcs, and the report names "
                   "every medium your entry matched, so name an experiment id to read one of them alone "
                   "(with the box empty the report lists no media, since nothing was matched). "
                   "On the "
                   "command line a study id given this way replaces the study argument."),
    "technique": ("Technique", "--technique NAME",
                  "Keep only curves measured by this mGrowthDB technique (fc for flow cytometry, 16s, qpcr, "
                  "plates, and so on), in arcs and in monoculture rates and plateaus, and name every other "
                  "curve as left out. Empty by default. Without it, a plateau or an arc is still compared "
                  "only with one of the same technique and unit, and where one strain is measured by several "
                  "techniques the one with more time points is used. Culture-level counts "
                  "stay plate counts and flow cytometry only, so OD is never one."),
    "exclude_studies": ("Exclude these studies", "--exclude-studies IDS",
                        "Comma separated mGrowthDB study ids that are never searched, for example a study "
                        "you know to be unsuitable. Empty by default. It applies after the second box, "
                        "so a study named in both is left out."),
    "only_entered": ("Only interactions between the species entered", "--all-partners",
                     "On by default: an edge is kept when both ends are species you typed. Untick it, or give "
                     "--all-partners, to see every partner of your species in the studies found."),
    "steady_check": ("Check against chemostat steady states", "--steady-check",
                     "Off by default. With it on, and with Report growth rates, the gLV parameters are "
                     "scored against the steady states mGrowthDB holds for these organisms in continuous "
                     "culture: a chemostat satisfies A x = -(r - D) at steady state, and those numbers "
                     "were never used to fit the parameters, so they test them. The comparison is in the "
                     "report and in the package, with every chemostat it could not use and why. It reads "
                     "the curves of those chemostats, which a search does not otherwise need."),
    "report_rates": ("Report growth rates", "--report-rates",
                     "Off by default, since a rate costs a fit per curve. With it on, every organism in the "
                     "network also gets its maximum specific growth rate in monoculture, the median over the "
                     "replicates and studies that have one, downloadable as its own CSV and used by the gLV "
                     "parameters. Batch monocultures only: in a chemostat the rate a curve shows is the "
                     "dilution rate. Under the steady-state derivation the rate is instead r_i - D, read from "
                     "each organism's own monoculture chemostat start-up, with the capacity its row implies. "
                     "The gLV mode button turns it on."),
}

# command line options of `derive` that are not advanced settings -> what they do
CLI_ONLY = {
    "--glv-mode": "the page's gLV mode button, from the command line: --report-rates, --no-dropout, "
                  "--no-spent-medium, "
                  "--metric growth_rate and the integrated derivation together, which is what a fitted "
                  "coefficient needs",
    "--rates": "write the growth rates to a CSV file, the page's Download the growth rates (needs "
               "--report-rates)",
    "--glv": "write the parameters of a generalized Lotka-Volterra simulation to a zip file, the page's "
             "gLV parameters, Download (needs --report-rates)",
    "--matrix-image": "write the adjacency matrix as an SVG image, the page's Matrix image, with its legend and "
                      "each cell's sources on hover in a browser; with --glv-mode, as on the page, each matrix of "
                      "fitted gLV coefficients beside it, its name ending in _glv_matrix and the abundance unit",
    "--steady-check": "score those parameters against the chemostat steady states mGrowthDB holds for "
                      "these organisms, since a continuous culture satisfies A x = -(r - D) at steady "
                      "state and was never used to fit them: the report gets the comparison and the zip "
                      "a steady_state_check.txt (needs --report-rates and --live)",
    "--to-r": "send those parameters into an R session waiting for them, the page's gLV parameters, Send "
              "to R (needs --report-rates; the companion package's grownet_listen() is what waits there)",
    "--r-port": "the port that R session listens on (default 8793, what grownet_listen() uses)",
    "--species": "species, strain or genus names, or NCBI taxon ids: search every study holding them, as the page "
                 "does",
    "--all": "every study in mGrowthDB, with every partner, as the page with both boxes empty (with --live)",
    "--no-published": "with --all, derive live instead of reading the network derived once a day",
    "--no-cache": "read everything from mGrowthDB again, instead of reusing what an earlier run read for "
                  "a study whose uploadedAt has not changed. Responses are kept in the user cache "
                  "directory, never in the repository, and GROWNET_CACHE overrides where. With --all it "
                  "derives live as well, the daily network being up to 36 hours old itself",
    "--live": "fetch from the mGrowthDB API (the normal case)",
    "--fixture": "derive from a JSON list of interaction records instead (offline, for testing)",
    "--deriver": "plug in your own derivation method, given as module:ClassName (one study at a time)",
    "--format": "json (the neutral format, default), graphml (Cytoscape, igraph, networkx, Gephi) or matrix "
               "(the adjacency matrix as CSV, with a file beside it saying what it is)",
    "--out": "write the network to a file instead of the screen",
    "--report": "write the report of the search to a file, as the page's Report button downloads it",
    "--to-cytoscape": "also send the network into a running Cytoscape on this machine, with the legend's style",
    "--cytoscape-port": "the port Cytoscape's CyREST listens on (default 1234)",
}

# Edge field -> meaning. The GraphML attribute has the same name.
EDGE_ATTRIBUTES = {
    "source": "the organism whose presence is varied (node id)",
    "target": "the organism whose growth is measured (node id)",
    "effect": "facilitation (the target grows more in the set that holds the source, or what it left "
          "behind) or inhibition (less); neutral for a mean "
              "of exactly zero, which has no direction",
    "strength": "log2 of the target's growth in the set that holds the source, or its cell-free "
                "supernatant, over the set without it, as the mean over "
                "replicates; empty for obligate and abolished. Under the specified comparison this is "
                "exactly log2(metric_with / metric_without). Under the integrated form it is the mean of "
                "the per-replicate log2 effects while that pair comes from the median coefficient, so "
                "the two are near and not equal, and it is this field the absence threshold acts on. Under "
                "the steady-state derivation it is log2(1 + B_ij x_j), the fitted row's net growth with the "
                "partner at its abundance in the largest community holding both over without it",
    "sd": "standard deviation of the strength: sqrt(var_with + var_without) of the per-replicate log2 "
          "values under the comparison of replicate sets, whose sets are not paired; under the integrated "
          "form sqrt(sd_replicates^2 + var_stage + var_selection), the spread of the per-co-culture-replicate "
          "strengths with the monoculture stage's variance and, where more than one monoculture set was "
          "matched, the rate selection variance added; and under the steady-state "
          "derivation, from the bootstrap over vessels, or over runs where runs were pooled",
    "se": "standard error of the strength",
    # NOT "with the source present": under a spent-medium comparison the source is in NEITHER set, and
    # 120 of today's live arcs rest on one. The report and the page's own table were reworded for this in
    # 2026-12-21 and this table, which is where a reader learns what the number means, was left behind
    # (found in review, 2026-12-22).
    "n_with": "replicates in the set that holds the source, or what it left behind (its cell-free "
              "supernatant, where the source itself was never in the vessel)",
    "n_without": "replicates in the set without it: the plain medium under a spent-medium comparison, "
                 "the target alone or the community without the source under the others",
    "weight": "|strength|, always positive, for widths and layouts",
    "effect_over_sd": "|strength| / sd, the number the absence threshold cuts; filter on it to apply "
                      "another k",
    "status": "present, absent (below the absence threshold), or empty when undetermined (a single "
              "replicate or a low-quality edge)",
    "p_value": "the unadjusted p-value of the test the derivation ran, which the network's "
               "meta.statistics names: Welch's two-sided t-test on the per-replicate log2 values for the "
               "specified comparison of replicate sets. It is SUPPORT and it decides nothing: the status "
               "comes from the absence threshold, and the q-value filter is off unless you set it. Read "
               "it with what it rests on, which is two or three replicates, and with what it assumes: "
               "for the integrated form the null holds the monoculture rate as the rate the organism had "
               "in co-culture, which no growth curve in these designs measures, so rate_mismatch_to_zero "
               "beside it says how large a mismatch would explain the arc away and rate_unchecked marks "
               "an arc with nothing in its study to check that against",
    "q_value": "that p-value corrected for multiple testing over every comparison of the search, the q "
               "on the page (see How an interaction is decided). Support, like the p-value it comes from",
    "significance": "-log10 of the q-value: larger is stronger evidence against the test's own null, 0 at "
                    "q = 1, and a style can map it continuously. It is capped at 15 for a q-value of "
                    "zero. It is a restatement of the q-value and inherits what that rests on",
    "outcome": "quantified (a ratio was computed), obligate (the target did not grow WITHOUT the "
               "source in this comparison, by the no-growth rule), abolished (it did not grow WITH it, "
               "either by that rule or because the fitted effect cancels the target's own growth rate, "
               "which bound_rule distinguishes), or no_growth. These say what one comparison "
               "established, not what the organism can do: the rule is evaluated per comparison, so one "
               "pair can be obligate in one condition and quantified in another, which is what a "
               "condition-dependent effect looks like here",
    "metric": "the growth property compared: auc, max, or a growth rate with its rule "
              "(growth_rate:easylinear:5, growth_rate:baranyi)",
    "method": "how the edge was computed, in words",
    "quality": "flags that make the edge low quality: single_replicate, strains_pooled, non_batch, "
               "removed_member_detected; empty means no issue found",
    "cautions": "remarks that do not lower quality: two_replicates (exactly two replicates on a side; "
               "where the comparison has a spread that is an sd resting on two values, and a censored arc "
               "has no spread at all), "
                "conditions_unverified (experiments of this pair differ only in their description, such as a "
                "supplement, and nothing recorded says which monocultures or drop-outs match which), "
                "stationary_phase_differs (with max as the measure: one set reached stationary phase and the "
                "other did not, so its maximum may still be rising), stationary_unchecked (with max: too few "
                "time points, under 6, to tell), zero_at_start (an obligate or abolished arc whose set without "
                "growth is zero from its first time point, so no growth cannot be told from no inoculum or "
                "counts below detection), continuous_culture (a chemostat or serial dilution arc, compared "
                "on max: the level a culture settles at is comparable with and without a partner, while an "
                "area under the curve or a growth rate of such a run is not), untested (with the adjusted "
                "p-value filter on: the arc has no p-value, so the filter kept it without judging it), "
                "window_partial (the fitted rows cover less than half the measured course, because the "
                "integrated model has no lag term and no death term and stops at the end of the plateau "
                "after the maximum: the effect one organism has on another can change along the growth "
                "curve, and the coefficient describes the phase inside the window), rate_unchecked (an "
                "arc of the integrated form whose organism has one matched monoculture set in its study, "
                "so nothing there measures how much its fitted rate moves when the matched condition "
                "moves: se and the p-value carry the replicates and the monoculture stage, and the one "
                "assumption this design cannot test, that the monoculture rate is the rate the organism "
                "had in co-culture, is unchecked rather than checked. rate_mismatch_to_zero says how "
                "large a mismatch would explain the arc away)",
    "notes": "other remarks, for example a replicate left out for a spike, the span of the course the "
             "rows cover, or what each side of the comparison was inoculated at, measured from the first "
             "time point because mGrowthDB's inoculum field is empty and its descriptions are not "
             "systematic. A starting density is reported and never matched on: the two sides of a "
             "comparison are not meant to begin at the same density, so refusing a comparison for that "
             "would discard measurements rather than confounds",
    "evidence": "every kind of comparison the arc rests on, as a list: one kind for an arc from a single "
                "comparison, and each of them for a merged arc, which no longer names one and leaves the "
                "rest unsaid. The kinds are "
                "spent_medium (the target grown in the source's cell-free supernatant against the target "
                "grown in the plain medium on the same carbon source: the source is not in the vessel, so "
                "the arc is the effect of what it left behind, and it is not a gLV coefficient and not in "
                "the adjacency matrix), biculture (monoculture against a two-member co-culture: a direct "
                "interaction) or dropout "
                "(a community against the same community without the source: direct or indirect) or steady_state (a "
                "coefficient fitted to the chemostat steady states of sub-communities, under the steady-state "
                "derivation: effective, so an effect needing a third organism is folded into the pairs)",
    "community": "the members of the culture the arc comes from: the recipient alone for a spent medium, "
                 "since the organism whose supernatant it is was never in that vessel, the pair for a "
                 "co-culture, the full "
                 "community for a drop-out arc",
    "condition": "the experiment the edge comes from; interactions are condition-specific",
    "cultivation_mode": "batch, chemostat, and so on, as mGrowthDB records it",
    "medium": "the growth medium the comparison ran in, as mGrowthDB names it on the experiment's "
              "compartments; empty when it names none",
    "partner_abundance": "the source's own abundance in the set that holds it, averaged over the window "
                         "the target's growth rate was fitted in; the x_j a gLV coefficient divides by. "
                         "Null on a spent-medium arc, where the source was not in the vessel",
    "partner_abundance_unit": "the abundance unit that number is in, as measured; never converted",
    "partner_abundance_n": "replicates of that set behind the median",
    "metric_with": "the target's own growth property in the set that holds the source, or what it left "
                   "behind (its cell-free supernatant, where the source itself was never in the "
                   "vessel), as a number "
                   "rather than a ratio: under the specified comparison the geometric mean over those "
                   "replicates, and under the integrated form the fitted row evaluated WITH the "
                   "partner's term. Either way (metric_with - metric_without) / partner_abundance is the "
                   "coefficient, which is what a gLV cell is built from; under the integrated form it is "
                   "not the pair whose log2 ratio strength reports, so do not read one off the other",
    "metric_without": "the same for the set without the source, which for a spent-medium arc is the plain "
                      "medium on the same carbon source. A 0 is usually a SENTINEL for the set that failed "
                      "the no-growth rule rather than a measured zero: under a growth rate it is the rate "
                      "that was measured, and under auc or max such a set did grow and failed a rule "
                      "about how much, so the number it reached is not 0. Where the curves are a "
                      "culture-level optical density that starts at exactly zero, as the one "
                      "spent-media study's are, it can also be the measured area. On today's corpus the "
                      "metric without the source is a measured 0 on 2 arcs, and the metric WITH it on the "
                      "8 abolished spent-medium arcs beside them, where the metric without holds a real "
                      "area; a third arc, from a biculture counted by flow cytometry, is a measured 0 for "
                      "a different reason, a count that starts at zero being no optical density. "
                      "bound_rule says on each of those 11 arcs that the rule left no measured start to "
                      "bound the set by. How far from 0 it was "
                      "is on the same arc for 23 of the 76 censored arcs, as strength_bound with the "
                      "rule that gave it: on the corpus those "
                      "bounds put the without-side at up to 85 per cent of the with-side (2026-11-14). On "
                      "the other 53 there is NO bound and strength_bound is empty, because the rule "
                      "bounds nothing away from zero or the set is zero from its first point; bound_rule "
                      "says which, and the matrix leaves those cells NA like the rest",
    "target_capacity": "the target's own plateau in the co-culture, where its curves reached stationary "
                       "phase: what fits the self-limitation of an organism that grows only with a partner",
    "target_capacity_unit": "the abundance unit that plateau is in, as measured; never converted",
    "target_capacity_n": "co-culture replicates behind that plateau",
    "strength_bound": "for a comparison where one side did not grow, the measured bound the ARC carries "
                      "in place of a ratio, while the matrix cell holds NA: at least this much "
                      "facilitation, or at most this much inhibition, from the no-growth rule's own "
                      "numbers",
    "bound_rule": "what that bound rests on, in words: the factor the rule allows and the measured start "
                  "it applies to",
    "coefficient": "with a derivation that fits the row rather than comparing sets: the gLV coefficient "
                   "it fitted, a per-capita effect in 1/(time x abundance)",
    "coefficient_unit": "the unit of that coefficient",
    "fit_r2": "how much of the organism's own log abundance change that fit explains, about zero, since "
               "the model has no intercept, and over the replicates the fit actually used",
    "fit_null_r2": "the same for the same row with every partner's effect set to zero: the line a fitted "
                   "row has to beat to be a measurement of an interaction rather than of the organism's "
                   "own growth, and the difference is how much the partners bought",
    "fit_window_share": "the share of the measured course the fitted rows cover. The integrated model "
                        "has no lag term and no death term, so the rows start where growth starts and "
                        "stop at the end of the plateau after the maximum; a course measured well past "
                        "its peak is fitted on the early part of itself. Below half, the arc carries the "
                        "window_partial caution. grownet fits one constant coefficient per arc, so an "
                        "effect that changes along the growth curve, competition first and facilitation "
                        "later, is reported as whatever it was inside the window",
    "rate_mismatch_to_zero": "the fractional change in the fitted monoculture growth rate that would "
                             "drive this arc's coefficient to zero, exactly, signed: positive means the "
                             "rate would have to be that much higher. The monoculture rate is held fixed "
                             "when the partners are fitted, so the arc is the only parameter left to "
                             "absorb a difference between the rate the organism had on its own and the "
                             "rate it had beside its partner, and nothing in a growth curve can measure "
                             "that difference. Read it as how much of that difference this arc needs to "
                             "be explained away: an arc at 0.5 survives a 50 per cent error in the rate, "
                             "an arc at 0.04 does not survive 4 per cent",
    "coefficient_sd": "the spread of the fitted coefficient over the co-culture replicates: one "
                      "coefficient per replicate, at the rate stage's own estimate. The monoculture "
                      "stage's contribution is a separate number beside it, measured on its own design, "
                      "so the two are never mixed",
    "coefficient_n": "the co-culture replicates behind that spread, which is a count of cultures",
    "coefficient_sd_from_rate_stage": "the part of the coefficient's uncertainty that comes from the "
                                      "monoculture stage, on its own design: that stage is resampled "
                                      "over its monoculture replicates and the coefficient recomputed at "
                                      "each resample, which it can be exactly, since it is an affine "
                                      "function of the rate and the self-limitation",
    "se_replicates": "the part of se that comes from the co-culture replicates: their spread over the "
                     "square root of their number. With a derivation that fits the row, sd is the "
                     "dispersion of ONE comparison and se the dispersion of their mean, and both carry "
                     "the monoculture stage, so the absence threshold carries that stage too and "
                     "se = sd / sqrt(n) does not hold: the stage's error is shared by every replicate of "
                     "a row, so its variance is never divided by n; the replicates' own scatter is this "
                     "number times the square root of n",
    "se_rate_stage": "the part of se that comes from the monoculture stage, from resampling it. se is "
                     "the square root of the variances added, and the p-value is a t statistic on "
                     "it with a Satterthwaite degrees of freedom, so an arc whose monoculture stage is "
                     "poorly determined is not tested as though that stage were exact",
    "se_rate_selection": "the part of se that comes from which monoculture set the condition matcher "
                         "gave stage 1. Where a study holds several sets for one organism, its arcs can "
                         "be matched to different ones, and the rates those sets fit differ; this is "
                         "what that spread moves the mean strength by. Empty where the organism has one "
                         "selected rate in the study, which is most arcs. It is a lower bound on what "
                         "the arc assumes, since the gap it stands for is between a monoculture and a "
                         "co-culture the monocultures were never grown in",
    "rate_selection_spread": "the spread of those selected rates, in the rate's own units, which is the "
                             "measured scale behind se_rate_selection. The arc's notes name the rates "
                             "and say how far apart they are. It is their sample standard deviation "
                             "(dividing by n - 1): which sets a study holds, and which one each arc was "
                             "matched to, is one realization of a matching that could have gone "
                             "otherwise, so they are a sample rather than the whole population of rates "
                             "this organism could have been given. The population form would be smaller "
                             "by sqrt(n / (n - 1)), a factor of 1.41 where two sets were selected, so "
                             "this is the wider of the two readings",
    "metric_unit": "the unit of metric_with and metric_without: the abundance unit for max, abundance x "
                   "time for auc, 1/time for a growth rate and for the integrated form's rates",
    "window": "how long the interval was that the metric was computed over, in window_unit: the curves' "
              "shared window, or the integrated fit's span. An area grows with it, so two arcs over "
              "different intervals are not the same quantity",
    "window_unit": "the time unit of window",
    "vs_other_removals": "a drop-out arc's strength minus the median strength of the other drop-out arcs "
                         "measured against the same full community (same target, study, medium and metric), "
                         "where there are at least two: what this removal did beyond the level the group "
                         "shares. The others include arcs below the absence threshold, which a default file "
                         "leaves out, so derive with --include-absent to recompute it from the file. Empty "
                         "for every other arc",
    "technique": "how the target was measured, as mGrowthDB names the technique (fc for flow cytometry, "
                 "qpcr, 16s, plates, od, ...): every distinct technique of its curves on both sides, "
                 "joined by \"; \". An arc of the comparison has one, since a species is never compared "
                 "across techniques; an arc of the integrated form names two when the co-culture and the "
                 "monocultures its rate comes from were measured differently; Merge parallel arcs merges "
                 "across techniques, and a merged arc names every technique of the arcs it merges. "
                 "\"unrecorded\" where mGrowthDB names none",
    "collection_time": "when the supernatant a spent-medium arc rests on was taken off the organism that "
                       "made it, as the study words it (\"stationary phase\", \"24 h\"), or "
                       "\"unrecorded\" where the study says nothing, which is every study mGrowthDB holds "
                       "today. How long the organism was left to grow changes what it leaves behind, so an "
                       "arc derived from a supernatant collected in exponential phase and one from the "
                       "same pair collected in stationary phase are not the same measurement. Empty on "
                       "an arc that rests on no supernatant, and on a merged arc that rests on more "
                       "than one kind of comparison, which carries no collection time of its own"
                       " (a merge of spent-medium arcs alone joins their times with \"; \")",
    "rate_stage_method": "how the monoculture stage was resampled for that number: a bootstrap of its "
                         "replicates where the stage is the median of one fit per replicate, or a "
                         "delete-one jackknife where it is one regression over all of their rows",
    "rate_stage_n": "the monoculture replicates that resampling rests on",
    "fit_condition": "how well the fit was determined: the condition number of the normal equations of "
                     "its design, every column scaled, so a large number means the columns were too "
                     "close to tell apart. It is the square of the design's own condition number, and "
                     "it is the largest over the fit's stages",
    "experiments": "the mGrowthDB experiments whose replicates the edge compares",
    "study_ids": "the studies supporting this edge; cite them (see Sources)",
    "merged_arcs": "with Merge parallel arcs: how many arcs of this source and target were merged into this one; "
                   "empty for an arc as derived",
    "strength_range": "with Merge parallel arcs: the lowest and highest log2 mean of the merged arcs; the "
                      "strength is their median",
    "supporting_pairs": "with Merge to genus: how many distinct species pairs (strain pairs when only taxon ids "
                        "were entered) this genus arc rests on",
    "merged_pairs": "with Merge to genus: those pairs, as source -> target",
}

# What each arc field becomes when Merge parallel arcs (or Merge to genus) merges arcs, as `derive._merged`
# does it, one row per rule (#302; Karoline, 2026-11-06: "please document this in the help in the context of
# the arc attributes"). tests/test_help.py merges two arcs that differ in every field and checks that each
# field the merge rewrites is named here, so a new field cannot reach a merged arc undocumented.
MERGED_ATTRIBUTES = (
    (("strength",), "the median of the merged arcs' log2 means, each arc that has one counting once"),
    (("strength_range",), "the lowest and highest of those log2 means"),
    (("weight",), "the absolute value of that median"),
    (("merged_arcs",), "how many arcs were merged, obligate and abolished ones included"),
    (("outcome",), "quantified when any merged arc has a log2 mean; otherwise the outcome they all share, "
                   "obligate or abolished"),
    (("status",), "present when any merged arc is present, otherwise empty (undetermined)"),
    (("sd", "se", "effect_over_sd", "p_value", "q_value", "significance", "n_with", "n_without"),
     "empty: a median has no spread and no test of its own, and the merged arcs' tests are not combined. "
     "Each merged arc was tested, and passed the q-value filter when it is on, before the merge"),
    (("quality", "cautions", "notes", "experiments", "community"),
     "every value any merged arc carries; the notes also say how many of the arcs record no medium, when "
     "only some do"),
    (("study_ids",), "every study the merged arcs come from"),
    # merging crosses techniques (#305)
    (("condition", "cultivation_mode", "medium", "technique"),
     "every distinct value, joined by \"; \": a merge crosses conditions, media and techniques"),
    (("evidence",), "every kind the merged arcs rest on, each named once. A merged arc that holds dropout "
                    "may act through a third species, whatever else it holds"),
    (("collection_time",), "every distinct collection time, joined by \"; \", where every merged arc rests "
                           "on a supernatant; empty as soon as one of them does not, since the merged arc "
                           "then rests on more than a supernatant and a time on it would name a collection "
                           "behind only part of it"),
    # NOT the first arc's: a merged arc can rest on a co-culture AND a supernatant, and naming one of the
    # two told the reader the other comparison made the number (fixed 2026-12-21; the page still described
    # the rule it replaced, found in review 2026-12-22)
    (("method",), "every member's own method sentence, each named once and joined by \" and \", followed "
                  "by \"merged: the median of N arcs\""),
    (("coefficient",), "the median of the merged arcs' coefficients when every one has a coefficient in one "
                       "unit; otherwise as the row below"),
    (("coefficient_unit", "coefficient_sd", "coefficient_n", "coefficient_sd_from_rate_stage", "fit_r2",
      "fit_null_r2", "fit_condition", "fit_window_share", "rate_mismatch_to_zero", "se_replicates",
      "se_rate_stage", "se_rate_selection", "rate_selection_spread", "rate_stage_method", "rate_stage_n",
      "strength_bound", "bound_rule", "target_capacity", "target_capacity_unit", "target_capacity_n",
      "window", "window_unit", "metric_unit", "metric_with", "metric_without"),
     "the merged arcs' value when they all carry the same one, otherwise empty: each describes one "
     "comparison, and one arc's value does not describe a median of several. bound_rule is also empty when "
     "the bounds differ, so a rule is never shown beside a bound it did not produce"),
    (("vs_other_removals",), "empty: it compares one drop-out with the others of its group, which a merged "
                             "arc is not"),
    (("partner_abundance", "partner_abundance_unit", "partner_abundance_n"),
     "the median over the merged arcs that measured the partner, in one abundance unit, with their counts "
     "summed; when they used more than one unit, empty, with a note, since abundances in different units "
     "are not converted"),
)

# Node field -> meaning
NODE_ATTRIBUTES = {
    "id": "ncbi:<taxon id> for a strain with an NCBI taxon id, otherwise genus and species from the name",
    "name": "the strain name, as the study records it",
    "taxon_id": "the NCBI taxon id of the strain, as mGrowthDB records it",
    "taxon_id_refused": "why taxon_id is not this node's identity: mGrowthDB gave it to different strains of "
                        "one study, so it is not a join key; empty where taxon_id is the identity",
    "merged_nodes": "with Merge to genus: the node ids of the strains this genus node stands for, among the "
                    "network's arcs; empty on every other node",
    "species": "genus and species from the name, to merge with species-level networks",
    "identity": "what the id rests on: ncbi (the taxon id), name, or genus (with Merge to genus: the node "
                "stands for every strain of its genus)",
    "taxonomy": "a lineage, when known",
    "model_ref": "a link to a metabolic model, when known",
}

# (decision, why); the issue that settled each is in the comment above it, since a user of the page
# does not need issue numbers (Karoline, 2026-11-06)
DECISIONS = (
    # #34
    ("Interactions are derived, not looked up.",
     "mGrowthDB stores growth curves. grownet compares each species' growth with and without a partner "
     "across replicates, on your machine, each time you search."),
    # #3
    ("One number per comparison: the mean log2 ratio of the replicate sets.",
     "log2(with) minus log2(without) per species, averaged over replicates, with the spread of both sets "
     "combined in the sd. A log ratio is symmetric: a doubling is +1 and a halving is -1."),
    # #1
    ("Curves are compared over the time they share.",
     "Areas and maxima are taken from the common first time point to the earliest last time point of the "
     "curves compared (for a bi-culture, every curve of the design; for a drop-out arc, the target's curves "
     "with and without the removed member), interpolating at that end, so no curve is extrapolated."),
    # #40, #54
    ("An edge is present by its size against its spread, not by a p-value.",
     "With two or three replicates a real effect rarely reaches significance, so the test is reported as "
     "support and does not decide. The absence threshold k does: |mean| of at least k sd."),
    # #54
    ("A measured absence is kept, as status absent.",
     "\"We looked and found nothing\" is a result, so absent edges are reported, and kept in the downloads "
     "with status absent when Include arcs below the absence threshold is on."),
    # #40
    ("Low quality is not absence.",
     "An edge with a quality flag keeps the sign of its mean and is hidden by default; it is never called "
     "absent, because a weak measurement says nothing about whether the interaction exists."),
    # #37, #68
    ("Growth is checked before any ratio.",
     "With two or three replicates a real rise rarely reaches significance, so a set counts as grown when "
     "the paired test finds a rise or when it rose by the factor (1.5 by default). The strong claims, "
     "obligate and abolished, then need two reasons rather than one underpowered test."),
    # #16
    ("No growth is a result.",
     "A target that did not grow without its partner in a comparison is obligate there; one that did "
     "not grow with it is abolished. Both are the extremes of their direction and are always shown. "
     "The rule is per comparison, so the same pair can be obligate in one condition and "
     "quantified in another."),
    # #23, #24
    ("Nodes are strains, keyed by NCBI taxon id.",
     "Names change: taxon 411483 is Faecalibacterium prausnitzii A2-165 in one study and Faecalibacterium "
     "duncaniae A2-165 in others, after the 2022 reclassification. Names are resolved through mGrowthDB "
     "only, which keeps one source of truth."),
    # #47
    ("Drop-out communities count, labeled as possibly indirect.",
     "A community without one member shows what that member does, but maybe through the others."),
    ("A species is compared only with itself measured the same way.",
     "Its monocultures and co-cultures must use the same species-identifying technique, not only the same "
     "unit, since otherwise an effect could be the change of technique; whole-culture measurements such as "
     "OD are not used for this."),
    # #47
    ("Experiments are pooled only when they are replicates.",
     "Interactions depend on the environment, so experiments with different conditions give parallel "
     "arcs, one each."),
    # #42, amended 2026-10-03
    ("A culture is compared on a measure its mode supports.",
     "Chemostat and serial dilution runs are derived with max, the level they settle at, and left out with "
     "an area under the curve or a growth rate, which measure something else under dilution."),
    # #39
    ("Suspect curves are flagged, never silently dropped or replaced.",
     "A replicate with an implausible spike is left out and reported, with the other techniques measured "
     "on it named."),
    ("Merging summarizes; it is off by default.",
     "Interactions are condition-specific, so arcs are shown as derived. Merge parallel arcs and Merge to "
     "genus condense them on request: by the median, never across signs, and with Merge to genus each arc "
     "says how many species pairs it rests on. Merged across studies first, a pair measured in several "
     "studies counts once (register items 14 and 24)."),
    ("The genus comes from mGrowthDB's names.",
     "It is the first word of the name mGrowthDB records, after qualifiers such as Candidatus or "
     "unclassified, and not NCBI's lineage. NCBI's brackets stay: [Clostridium] scindens is placed outside "
     "Clostridium, so its genus is [Clostridium]. A reclassified genus follows its names: Phocaeicola "
     "(former Bacteroides) is its own genus."),
    ("grownet never corrects source data.",
     "Errors in mGrowthDB records are fixed in mGrowthDB, so every user sees the same data."),
    ("Everything runs on your machine.",
     "The page is served from 127.0.0.1 with a token, has no JavaScript, and the tool needs nothing beyond "
     "Python's standard library and truststore, which checks mGrowthDB's certificate against your "
     "computer's own."),
)

# (question, answer as HTML)
QA = (
    ("A name is not recognized.",
     "Under Not used, each entry says why: unreadable, a taxon id no strain in mGrowthDB carries, a genus "
     "without its species, or a name mGrowthDB does not hold, with the names it does hold that you may have "
     "meant. Names are resolved through mGrowthDB's own strain records, so also try the other name of a "
     "renamed species (Faecalibacterium prausnitzii or duncaniae), the strain name, or the NCBI taxon id. "
     "Several names on one line, separated by commas, and ids written as txid476272 work too."),
    ("A GraphML file opened in Cytoscape does not look like the legend.",
     "A file carries no style. Send to Cytoscape applies it; for a downloaded file, "
     f"<a href=\"{STYLE_LINK}\">download the grownet style</a> (or write it with "
     f"<code>{COMMAND} style --out grownet_style.xml</code>), import it in Cytoscape (File, Import, Styles "
     "from File) and choose grownet in the Style panel. The file holds every column the style maps (the "
     "line style, the width and the genus color)."),
    ("Gephi shows fewer arcs than the network has.",
     "A pair can have several arcs (one per condition or study). Gephi may merge parallel edges of one pair "
     "when it imports a file; the GraphML keeps every arc, and each carries its condition and study. Use "
     "Merge parallel arcs or Merge to genus to condense them on purpose, or read the arcs in the JSON."),
    ("The search is slow.",
     "Every study holding your species is fetched live from mGrowthDB. Name the studies you need in the "
     "second box, beside the species: a study id there (SMGDB...) reads that study and no other."),
    ("\"mGrowthDB is not reachable\" or \"search failed\".",
     "The machine cannot reach mGrowthDB. Check the internet connection, or open "
     f"<a href=\"{MGROWTHDB}\">mGrowthDB</a> in the browser to see whether it is up, then try again."),
    ("The browser did not open, or a page says \"missing or wrong token\".",
     "Open the address grownet printed in the terminal, including its ?token= part. "
     f"<code>{COMMAND} gui --no-browser</code> only prints it."),
    ("\"cannot use port\".",
     "Another program holds that port. Leave out <code>--port</code> to use a free one, or pick another."),
    ("An edge has no number.",
     "Obligate and abolished edges have no ratio, because one side did not grow. The direction and the "
     "replicate counts are the result."),
    ("Where are the absent edges?",
     "Under \"edge(s) below the absence threshold\" on the result page, and in both downloads with status "
     "absent."),
    ("An edge looks wrong.",
     "Check its replicate counts, flags and notes, then the curves in mGrowthDB. A problem in the data "
     "belongs to mGrowthDB; a problem in the tool belongs in the issue tracker (below)."),
    ("Today's network differs from an earlier one.",
     "mGrowthDB gains and corrects data. Every network and report records the tool version, when it was "
     "derived, and each study's upload and publication dates, so two files can be told apart and a "
     "corrected study shows up as a new date."),
    ("How do I open the network in Cytoscape?",
     "Start Cytoscape, then press Send to Cytoscape under the result: the network arrives with the legend's "
     "style. Without the button, download GraphML and choose File, Import, Network from File in Cytoscape, "
     f"then give it the style: <a href=\"{STYLE_LINK}\">download the grownet style</a> and import it with "
     "File, Import, Styles from File."),
    ("Can Gephi or another tool read the network?",
     "Yes: download GraphML and open it in Gephi (File, Open), igraph or networkx. Nodes carry their strain "
     "name as label, and edges their weight (|log2 mean|) and every attribute listed above."),
    ("\"could not reach Cytoscape\".",
     "Cytoscape is not running, or its CyREST port is not 1234. Start Cytoscape and wait until it has "
     "opened, then press the button again."),
    ("How do I stop grownet?",
     "Press Ctrl+C in the terminal where it runs."),
)

EXAMPLE_CLI = (f'{COMMAND} derive --live --species "Faecalibacterium duncaniae" '
               '"Blautia hydrogenotrophica" "Roseburia intestinalis" '
               '--out example.json --report example_report.txt --to-cytoscape')


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _name(field: str) -> str:
    """A field name that may break after its underscores, and nowhere else, on a narrow screen."""
    return "<code>" + _e(field).replace("_", "_<wbr>") + "</code>"


def _table(head, rows) -> str:
    th = "".join(f"<th>{_e(h)}</th>" for h in head)
    return f"<table><tr>{th}</tr>" + "".join(rows) + "</table>"


SECTIONS = (("what", "What grownet does"), ("idea", "The idea behind it"), ("measures", "Which growth property"),
            ("where", "Choosing where to look"),
            ("example", "Try the example"), ("reading", "Reading the result"),
            ("statistics", "How an interaction is decided"),
            ("glv", "The matrix, the growth rates and gLV"),
            ("glv-assumptions", "What a gLV model assumes"),
            ("glv-steady", "The derivation from chemostat steady states"),
            ("glv-walkthrough", "The gLV example, step by step"),
            ("settings", "Advanced settings"), ("attributes", "Arc and node attributes"),
            ("decisions", "Why it works this way"), ("cli", "The command line"),
            ("empty", "No network came back"), ("qa", "Questions and problems"), ("cite", "How to cite"),
            ("issues", "Report a problem or ask for a feature"))


# Genera the help names, and the species epithets it writes after them or after a genus initial
# ("B. thetaiotaomicron"). `render_help` sets each in italics wherever it is prose, which the text cannot
# do itself where a table escapes it (Karoline, 2026-11-06: "please put species names in italics"). A
# name outside these lists stays upright, which tests/test_help.py catches for every genus it names.
TAXA = ("Agrobacterium", "Arthromitus", "Bacteroides", "Bifidobacterium", "Blautia", "Clostridium",
        "Comamonas", "Escherichia", "Faecalibacterium", "Flavonifractor", "Lachnoclostridium",
        "Lactiplantibacillus", "Lactobacillus", "Microbacterium", "Ochrobactrum", "Phocaeicola", "Roseburia",
        "Ruminococcus", "Streptococcus")
EPITHETS = ("bulgaricus", "caudatum", "aurelia", "cerevisiae", "clostridioforme", "coli", "delbrueckii",
            "duncaniae", "hydrogenotrophica", "intestinalis", "ovatus", "plantarum", "prausnitzii", "scindens",
            "symbiosum", "thermophilus", "thetaiotaomicron")
# a genus with or without its epithet, a genus initial with one, or an epithet alone ("prausnitzii or
# duncaniae"), in that order of preference
_TAXON = re.compile(rf"\[?\b(?:{'|'.join(TAXA)})\]?(?: (?:{'|'.join(EPITHETS)})\b)?"
                    rf"|\b[A-Z]\. (?:{'|'.join(EPITHETS)})\b|\b(?:{'|'.join(EPITHETS)})\b")
# where a name is not prose: code and commands keep their own type, and text already in italics stays so
_UPRIGHT = ("code", "pre", "em", "i", "title")


def _italicize_taxa(page: str) -> str:
    """Every genus and species name in `page`'s prose, in <em>; tags and their attributes untouched."""
    out, open_tags = [], []
    for token in re.split(r"(<[^>]+>)", page):
        if token.startswith("<"):
            m = re.match(r"<(/?)(\w+)", token)
            if m and m.group(2).lower() in _UPRIGHT and not token.endswith("/>"):
                if m.group(1):
                    if open_tags:
                        open_tags.pop()
                else:
                    open_tags.append(m.group(2).lower())
            out.append(token)
        else:
            out.append(token if open_tags else _TAXON.sub(lambda n: f"<em>{n.group(0)}</em>", token))
    return "".join(out)


def render_help(token: str, defaults: dict, example: tuple, job: str = "") -> str:
    """The help page body. `defaults` is gui.DEFAULTS and `example` gui.EXAMPLE, passed in to keep this
    module free of the server. Genus and species names are set in italics on the way out."""
    return _italicize_taxa(_help_body(token, defaults, example, job))


def _help_body(token: str, defaults: dict, example: tuple, job: str = "") -> str:
    t = _e(token)
    legend_job = _e(f"&job={job}") if job else ""      # so the legend's Back returns to the search
    toc = "".join(f"<li><a href=\"#{key}\">{_e(title)}</a></li>" for key, title in SECTIONS)
    # a list, not a four-column table, so it reads at phone width too
    settings = "<dl class=\"settings\">" + "".join(
        f"<dt>{_e(label)}</dt><dd><span class=\"muted\">Command line <code>{_e(flag)}</code>, default "
        f"{_e(_default(defaults[key], key))}</span><br>{_e(text)}</dd>"
        for key, (label, flag, text) in SETTINGS.items()) + "</dl>"
    edges = _table(("Arc attribute", "Meaning"), (
        f"<tr><td>{_name(k)}</td><td>{_e(v)}</td></tr>" for k, v in EDGE_ATTRIBUTES.items()))
    merged = _table(("Arc attributes", "On a merged arc"), (
        f"<tr><td>{', '.join(_name(f) for f in fields)}</td><td>{_e(text)}</td></tr>"
        for fields, text in MERGED_ATTRIBUTES))
    nodes = _table(("Node attribute", "Meaning"), (
        f"<tr><td>{_name(k)}</td><td>{_e(v)}</td></tr>" for k, v in NODE_ATTRIBUTES.items()))
    decisions = "".join(f"<li><strong>{_e(d)}</strong> {_e(why)}</li>" for d, why in DECISIONS)
    qa = "".join(f"<dt>{_e(q)}</dt><dd>{a.replace('__TOKEN__', t)}</dd>" for q, a in QA)
    cli_only = "".join(f"<li><code>{_e(k)}</code>: {_e(v)}</li>" for k, v in CLI_ONLY.items())
    pair = " and ".join(example)
    # gLV mode writes these, and the count below is derived from the mode itself rather than written
    # by hand: nothing asserted the word "five" in any of the three places that said it (found in
    # review, 2026-12-29). A local import because `gui` imports this module.
    from .gui import GLV_MODE_SETTINGS, spelled

    return f"""<h2 class="page">Help <span class="version">{NAME} {_e(__version__)}</span></h2>
<ol class="toc">{toc}</ol>

<h2 id="what">What grownet does</h2>
<p>Type species names, one per line, strain names, a genus (it stands for every species of it in
mGrowthDB), or NCBI taxon ids. grownet looks them up in mGrowthDB, reads the growth curves of every study
that holds them, and derives the interactions between them on this machine. The species box is optional:
left empty, grownet derives every species in the media or studies of the second box, with every partner.
<strong>For the All network</strong>, every study in mGrowthDB with every partner, leave both boxes empty
and press Find interactions. With the default settings, All reads the
network the grownet repository derives from mGrowthDB once a day, when it is less than 36 hours old and
was derived by the same derivation your settings ask for, which
spares mGrowthDB the 1,926 requests a cold corpus run sends, or
the 54 a warm one does (measured 2026-10-11;
docs/METHOD_NOTES.md carries the command); the result says when it was derived. Any other setting,
or GitHub
out of reach, derives it live. Nothing is uploaded, and nothing is written outside the file you
download.</p>

<h2 id="where">Choosing where to look</h2>
<p>The second box beside the species is optional and says <strong>where</strong> to look, not how to decide
an interaction. Leave it empty and every medium is used, which is what grownet did before. With the
species box empty, it is the whole search: every species in what it names, with every partner. One entry
per line:</p>
<ul>
<li>a <strong>medium</strong>, matched as text and case-insensitively against the medium name mGrowthDB
records on an experiment's compartments, its description and its name. The spellings differ between
studies, so a short word finds more: <code>wilkins</code> finds all four spellings of Wilkins-Chalgren,
one of which is misspelled in the database, and <code>mucin</code> finds the experiments that add mucin
beads to the same medium.</li>
<li>an <strong>experiment id</strong> (<code>EMGDB000000024</code>) or a <strong>study id</strong>
(<code>SMGDB00000002</code>). Naming a co-culture or a community also keeps the monocultures it is
compared against, chosen by the usual matching rules, since one id alone would otherwise give no arc; the
report names what came along.</li>
</ul>
<p>Why it matters more than it used to: a network of interactions can carry arcs from several media and
say so on each arc, while a <a href="#glv">gLV simulation</a> takes one matrix of numbers, and numbers from
different environments do not belong in one simulation. Nothing about the method
changes: a comparison never mixed media, because the medium is part of the conditions two replicate sets
must share. Every arc records its <code>medium</code>, so a network says which environments it came
from.</p>
<p><strong>What counts as one medium.</strong> mGrowthDB names a medium per compartment and does not
report its composition systematically: an added sugar, a removed carbon source or a supplement usually
lives only in the experiment's description ("WC plus mucin beads", "minimal medium with 0.75% linoleic
acid", "RI_BH -Ac"). So a medium's identity is its compartments' names, without case, punctuation or a
parenthesized abbreviation, together with every alteration the description states, with the amount where
one is stated, and the atmosphere where it is recorded. Reading the descriptions tells several times as
many media apart as the names alone do, and the alias table then merges the names that are one medium
spelled two ways. Two media are
the same medium when those agree and not otherwise: a name
that merely contains another is not a match, since "Wilkins-Chalgren Anaerobe Broth (WC)" and
"Wilkins-Chalgren Anaerobe Broth (WC); Mucin" are a one-compartment design and a two-compartment one, and
0.1 and 0.75 percent linoleic acid are two environments. The rule decides what a carrying capacity may be
pooled over, which chemostat a gLV package may be scored against, and what the second box reaches; where
two studies spell one medium differently, grownet says the names differ and names the word rather
than merging names that disagree.</p>
<p><strong>The alias table.</strong> Two live names disagree with the others rather than being less
complete: SMGDB00000001 writes "Wilkins-Chalgren An<strong>e</strong>robe Broth (WC)", a typo, and
SMGDB00000005 and SMGDB00000026 write "Wilkins-Chalgren" alone, a short form. The rule tells both apart from the
full name, and a looser match would merge names differing by a digit, which in medium names is routine.
So those two are merged by hand, in a curated table
(<code>grownet.media.WORD_ALIASES</code> and <code>NAME_ALIASES</code>). It is the one place grownet
calls two names that disagree one medium, so it is never silent: a chemostat scored across an alias says
which entry made it one medium, and a carrying capacity whose curves were recorded under more than one
spelling names them all. What a reader sees is always what the study wrote.</p>

<h2 id="idea">The idea behind it</h2>
<p>How one species affects another can be read from growth alone: grow each species by itself, grow the
two together, and compare. Gause showed this with two ciliates feeding on the same bacteria,
<i>Paramecium caudatum</i> and <i>P. aurelia</i> (Gause 1934). Grown separately, each species reached a
stable population. Grown together, both grew at first, then <i>P. caudatum</i> declined until
<i>P. aurelia</i> had displaced it entirely. Set against growth alone, the mixed culture showed how each
species affected the other. grownet makes the same comparison on the growth curves in mGrowthDB.</p>
{idea_figure()}
<p class="muted">An illustration, not data: the curves are drawn with the Baranyi-Roberts model the tool
fits.</p>
<p>A partner that raises a species' growth facilitates it, drawn as a green arc from the partner to the
species; one that lowers it inhibits it, an orange-red arc. The change, as the log2 ratio of growth together
to growth alone over the replicates, is the arc's strength, and a change too small beside its spread
(below the absence threshold) counts as no interaction. Three properties of a curve can be compared,
marked in the figure: the area under the curve (auc, the default), which combines lag, rate and
yield; the maximal abundance (max); and the growth rate, the steepest slope of log abundance (Growth
measure, in the <a href="#settings">advanced settings</a>).</p>
<p>The comparison holds only when both species are counted separately in the co-culture, by a technique
that tells them apart and is the same one used alone, and when alone and together were grown under the same
conditions; grownet checks both (<a href="#decisions">why it works this way</a>). The same comparison runs
on drop-out experiments, a community with and without one member, and on spent-media experiments, where
one organism grows in the cell-free supernatant another organism left behind and the control is the same
organism in the plain medium on the same carbon source. There the organism whose supernatant it is was
never in the vessel, so the arc is the effect of what it left: it carries no partner abundance, and the
adjacency matrix holds no such arc, since a cell of that matrix multiplies the actor's abundance. One arc
per carbon source and per recipient strain record, because what an organism leaves depends on what it was
fed and the control is that strain's own monoculture, and each arc says when the supernatant was taken off
it, or that no collection time could be read from the study, since how long it grew first changes what it
leaves. A run whose donor and recipient are the same species gives no arc, even where they are two strains
and two nodes: that measures competition within one species. A change says that the partner affects
the species, not how: cross-feeding, competition for a nutrient, a toxin or a change of pH look the same
here. Gause's yeasts are a case in point (Gause 1932, 1934): in mixed culture without oxygen, a yeast he
named <i>Schizosaccharomyces kephir</i> inhibited <i>Saccharomyces cerevisiae</i> strongly, and only a
separate measurement traced the inhibition to the ethyl alcohol it produced, about twice as much per unit
of yeast volume as <i>S. cerevisiae</i>.</p>
<p class="muted">Gause GF (1932) Experimental studies on the struggle for existence. I. Mixed population of
two species of yeast. Journal of Experimental Biology 9: 389-402.<br>
Gause GF (1934) The Struggle for Existence. Williams and Wilkins, Baltimore.</p>

<h2 id="measures">Which growth property</h2>
<p>Each measure answers a different question, so an arc can differ between them: on all of mGrowthDB (September 2026)
the area and the maximum agree on the sign of every arc both find, while the area and the growth rate agree on
18 of 23, since a partner can, for example, lower a species' final yield while speeding up its early growth.
Choose it under Growth property in the <a href="#settings">advanced settings</a>.</p>
<dl class="settings">
<dt>Area under the curve (auc, the default)</dt>
<dd>For: it combines lag, rate and yield in one number and uses every point of the curve, so it is robust
to noise in any one of them, and it is defined for any curve with two points. Against: it cannot say which
of lag, rate or yield changed; it needs the same time window on both sides, which grownet ensures; and it
counts the starting abundance too, so a larger inoculum raises it.</dd>
<dt>Maximal abundance (max)</dt>
<dd>For: the simplest to read, the yield a species reaches, unaffected by a decline after the peak, and
the only measure that suits a continuous culture (see below). Against: it rests on one point, so one noisy
measurement moves it, and it ignores timing, so a slow and a fast grower reaching the same level look
alike. It is misleading when one curve reached stationary phase and the other did not; grownet then marks
the arc <code>stationary_phase_differs</code>.</dd>
<dt>Growth rate (growth_rate)</dt>
<dd>For: the speed of growth, independent of yield and of the unit of abundance, and with easylinear the
same method mGrowthDB uses for the rates it reports. Against: it ignores yield and lag; it needs densely
sampled curves (at least 6 points), so a sparsely sampled study gives no rates at all; and it is
sensitive to noise in the steepest part of the curve. easylinear takes the steepest straight stretch of
log abundance and depends on its window; baranyi fits a growth model up to the end of the plateau, and
refuses curves the model does not describe, such as two growth phases.</dd>
</dl>

<h3>Chemostats and serial dilutions</h3>
<p>A continuous culture is diluted while it grows, so what its curve means depends on the measure, and
grownet uses it only where the comparison holds.</p>
<ul>
<li><strong>With max it is derived</strong>, without any setting: such a culture settles at a level, and
that level with a partner against the level without it is the same comparison as in batch. Those arcs are
shown, with the caution <code>continuous_culture</code>, so a reader can tell them from batch arcs.</li>
<li><strong>With the area under the curve or a growth rate it is left out</strong> and reported with its
mode: under dilution the area says mostly how long the run lasted, and the growth rate of a culture held
in steady state is the dilution rate the experimenter chose, not a property of the species. Ticking
"Include chemostat and serial dilution experiments" derives it anyway; those arcs then carry the
<code>non_batch</code> quality flag and are hidden with the other low-quality ones.</li>
<li><strong>A comparison never mixes modes.</strong> The cultivation mode is part of the conditions an
experiment must share to be compared, so a chemostat co-culture is compared only with chemostat
monocultures, never with a batch one.</li>
</ul>
<p>An experiment whose mode mGrowthDB does not record counts as not batch.</p>

<h2 id="example">Try the example</h2>
<p>The Example button fills the species box with {_e(pair)}, species with enough data to show a result: the
<a href="#cli">command line</a> section runs the same search.</p>

<h2 id="reading">Reading the result</h2>
<p>Each row is one directed interaction: a source species, the species it affects, the sign, and the
mean log2 difference with its standard deviation. An interaction counts as present when the effect is at
least k standard deviations of its own spread, with k the absence threshold. The q-value, which is the
p-value adjusted for multiple testing, is shown in the column headed q; it is support and decides nothing,
unless you switch on the filter on it
(<a href="#statistics">How an interaction is decided</a>). Results are provisional: with two or three
replicates, more experiments can change any of them.</p>
<p>While a search runs, a progress bar shows which study is being read, and the page updates by itself.
The result then appears under the settings that produced it, so you can change a setting and search
again. Three buttons sit above the table: <strong>Download network</strong>, with the format (JSON,
GraphML or the adjacency matrix as CSV) in the menu next to it; <strong>Send to Cytoscape</strong>, into a
Cytoscape running on this machine, in the legend's style; and <strong>Report</strong>, which opens the
detailed comments of the search (every setting, every interaction, every pair the data did not support,
the sources) and downloads them as a text file, with the tool version. With <strong>Report growth
rates</strong> on, which is what gLV mode sets, two more outputs appear beside them: the growth rates as
their own CSV, and <strong>Get gLV parameters</strong>
(<a href="#glv">the matrix, the growth rates and gLV</a>).</p>
<p><a href="/legend?token={t}{legend_job}">The legend</a> explains every line, arrowhead and flag.</p>

<h2 id="statistics">How an interaction is decided</h2>
<p><strong>The effect.</strong> For each arc, the target's growth (the chosen measure) is compared between
the replicates with the source and the replicates without it: the log2 of each replicate's value, the mean
on each side, and their difference, the log2 mean. The two sets are grown separately, so no replicate
pairs with another and there is no strength per replicate. The <strong>standard deviation</strong>
(<code>sd</code>) is therefore <code>sqrt(var_with + var_without)</code>, from the sample variances of the
per-replicate log2 values on each side: the spread expected between one replicate with the source and one
without it, which does not shrink as replicates are added. The standard error of the log2 mean, which does,
is <code>se</code>, <code>sqrt(var_with / n_with + var_without / n_without)</code>. The integrated form fits
a strength for each co-culture replicate, and its sd is the spread of one such strength with every source of
error in it: <code>sqrt(sd_replicates^2 + var_stage + var_selection)</code>, the standard deviation of those
strengths with two variances added, the monoculture stage's (from resampling its replicates) and, where the
study matched the organism to more than one monoculture set, the one that choice adds. It is the plain
spread of the replicate strengths only where neither was measured. Under the steady-state derivation the sd
comes from a bootstrap over vessels, or over runs where runs were pooled.</p>
<p><strong>The call.</strong> An interaction is present when |log2 mean| is at least k standard deviations
(the absence threshold, default 1: the mean plus or minus its sd stays on one side of zero), and absent
otherwise. It is undetermined when one side has a single replicate, since there is then no spread; it is
obligate or abolished when the target did not grow on one side, since there is then no finite ratio.</p>
<p><strong>The p-value.</strong> Every arc with at least two replicates on each side is tested
(<code>p_value</code>). Which test depends on the derivation and the network says so in its
<code>meta.statistics</code>: the comparison of replicate sets runs Welch's two-sided t-test on the
per-replicate log2 values, and the integrated form, which compares no sets, tests its fitted log2
strength against no effect over a standard error carrying the co-culture replicates, the
monoculture stage, and the spread of the selected monoculture rates where there was more than one.
The p-values are adjusted for multiple testing over every comparison one search tests: every arc of
every study the search reads,
absent and low-quality ones included, with Benjamini-Hochberg by default or Benjamini-Yekutieli
(Multiple testing correction). The result is the <strong>adjusted p-value, which is what a q-value is</strong>:
the file calls it <code>q_value</code> and the result table's column is headed q. The two names mean the
same number here, and
<code>significance</code> is -log10 of it, so a larger significance means stronger evidence and a style
can map it continuously (0 at q = 1, capped at 15 when the q-value is zero). Arcs without a test have no
p-value: a single replicate on a side, obligate and abolished arcs,
and merged arcs (Merge parallel arcs, Merge to genus), which are merged after the adjustment and have no
test of their own. The file records the test, the correction and the number of tests in
<code>meta.statistics</code>.</p>
<p><strong>Why the p-value does not decide, by default.</strong> First, with two or three replicates per
side, as in most of mGrowthDB, the test has little power: a large and consistent effect can miss 0.05.
In September 2026, for example, removing Bacteroides ovatus from the SMGDB00000008 community lowered
Lachnoclostridium symbiosum about 29-fold (log2 mean -4.85), with a q-value of 0.052 when the
study was derived alone. Second, an adjusted p-value depends on the other comparisons in the same search:
the same arc gets another value when other studies are read alongside it. Deriving all of mGrowthDB
together, two arcs of SMGDB00000004 passed 0.05 that did not when the study was derived alone, and two of
SMGDB00000007 failed that passed. The absence threshold judges each arc on its own data only.
<strong>Third, for the integrated form the test's null assumes something these designs do not measure.</strong>
That derivation holds the monoculture rate fixed and fits the partners around it, so the null is "no
effect, <em>given</em> that the organism grew at its monoculture rate in the co-culture too". No growth
curve in a monoculture-versus-co-culture design measures whether it did: the co-culture is a condition the
monocultures were never grown in. Two numbers are published beside the p-value for that reason.
<code>rate_mismatch_to_zero</code> says how large a fractional error in that rate would move the arc's
coefficient to zero, so an arc needing 0.5 survives a 50 per cent error and one needing 0.04 does not.
And where the study matched the organism to more than one monoculture set, the spread of the rates those
sets fit is carried in <code>se</code> as a third component (<code>se_rate_selection</code>), which is a
measured but <em>lower</em> bound on the gap, since it compares two monoculture conditions rather than a
monoculture with a co-culture. An arc whose organism has only one matched set in its study carries the
<code>rate_unchecked</code> caution: nothing there checks that assumption, which is different from
checking it and passing. So read a p-value here as support for an effect under a stated assumption, not
as evidence that the assumption holds. The questions grownet cannot settle from these designs are listed
together in <code>docs/LIMITATIONS.md</code>, with what it publishes instead of each.</p>
<p><strong>The filter.</strong> Filter on the q-value, in Advanced settings and off by default,
also leaves out every interaction whose q-value is above a threshold (0.05 unless you type
another). Use it for a network whose false discovery rate is controlled, knowing that it misses effects
the few replicates cannot confirm. The page and the file say how many interactions it left out
(<code>meta.hidden</code>, <code>meta.statistics.filter</code>). Absent and undetermined arcs stay as they
are; arcs without a p-value are kept and marked <code>untested</code>, since the filter cannot judge them;
merging then uses only the arcs that passed.</p>

<h2 id="glv">The matrix, the growth rates and gLV</h2>
<p><strong>The adjacency matrix.</strong> The format menu writes the network as a square table of
comma-separated values, with the organisms in the header row and in the first column. A cell holds the
log2 mean of the comparison, so <code>A[i][j]</code> is the effect of j on i: rows are affected, columns
are the actor.</p>
<ul>
<li>Each organism appears once, so the arcs of one pair from several conditions or studies are merged by
their median, the rule the Merge parallel arcs setting uses. A pair whose arcs disagree in sign is left at
0 rather than averaged.</li>
<li>An empty cell is 0, and so is an arc below the absence threshold, which the threshold judged no
interaction. The diagonal is 0; only the gLV package fits it.</li>
<li>An obligate interaction (the affected organism grows only with the actor) or an abolished one has no
log2 ratio, because one side did not grow, so its cell holds <strong>NA</strong>. Not 0, which would read
as no interaction where the effect is the strongest in the set, and not a number, since a cell cannot say
that it holds a bound rather than a ratio. Such an arc fills a cell only when no arc of that pair was
quantified.</li>
</ul>
<p>The effect of an obligate or abolished arc is still measured, and it travels on the arc: the
no-growth rule allows the side that did not grow at most its factor (1.5 by default) over its measured start,
which bounds the ratio from below for an obligate pair and from above for an abolished one. The arc
carries that <strong>measured bound</strong> (<code>strength_bound</code>) and the rule behind it
(<code>bound_rule</code>), the report prints it, and the page names every NA cell beside the download.</p>
<p>The table itself carries no settings, version or date, so the menu entry below it, <em>Adjacency
matrix: what it is</em>, writes a text file to keep beside it: how it was made, every setting, what 0 and
NA mean, the pairs left at 0, and the studies to cite. The command line writes it beside the CSV.</p>
<p><strong>The matrix as an image.</strong> Below the outputs, <strong>Matrix image</strong> opens the
adjacency matrix drawn as a grid, one square per ordered pair, rows affected and columns the actor as in
the table. Green is a positive effect and orange-red a negative one, stronger with the size of the value
on a scale whose two ends the legend gives, and a negative value also carries a minus sign. A pair compared
and judged absent is the pale middle of the scale with a 0 in it, an <strong>NA</strong> cell is hatched, a
pair whose arcs disagree in sign is cross-hatched, a value that is not a finite number holds a question mark,
a pair with no arc is white, and the diagonal, which is not part of the matrix, is gray. Hover a square, or
move to it with the Tab key, and a box against it shows its value and the studies and experiments it is
derived from, with any arc of the pair that is not in the value named apart. In gLV mode the Matrix image
section also draws each matrix of fitted coefficients, where a pair with arcs but no coefficient is dotted and
its box says why, and the box of a diagonal square says how its self-limitation was fitted and names the
studies of its growth rate. Each image has its own download button, which saves it as an SVG file that keeps
the hover when opened in a browser and scales for print.
For a PNG, open the file in a browser and take a screenshot, or export it from a vector editor
such as Inkscape.</p>
<p><strong>A bound on an area is weaker than a bound on a rate.</strong> A culture that did not grow
still carries the area of its own inoculum for the whole window, so on the default growth property, the
area under the curve, the area the rule allows it can be as large as the growing side's, and the bound says
nothing beyond zero: that cell stays NA and the report says so. On the maximum the bound is the factor times
the measured start, and on a growth rate it is the rate that would produce the allowed rise over the
window; both are far under what a growing side reaches. So to size an obligate or abolished interaction,
search on the growth rate or the maximum. gLV mode already uses the growth rate.</p>
<p><strong>The growth rates.</strong> With Report growth rates on, every organism in the network also
gets its maximum specific growth rate in monoculture: the method the Growth rate method setting names
(easylinear by default, the one mGrowthDB reports), the median over the replicates and studies that have
one, with each study's own median kept beside it in the network's meta. Batch monocultures only: in a
chemostat or a serial dilution the rate a curve shows is the dilution rate, and a rate from a co-culture
would be growth with a partner, which is the comparison, not the organism's own rate. An organism whose
curves give no rate is named on the page and in the report, never given a substitute number.</p>
<p><strong>Three more quantities travel with a rate</strong>, since a gLV coefficient is made of them:</p>
<ul>
<li>the <strong>estimator</strong> that produced the rate;</li>
<li>the <strong>lag</strong>, always from the Baranyi fit, the only estimator that has one, whichever
estimator produced the rate; empty under the integrated derivation, whose model has no lag term;</li>
<li>the organism's monoculture <strong>carrying capacity</strong>: the plateau of the curves certified to
have reached stationary phase, in the abundance unit they were measured in. A culture that peaked and then
declined has stopped growing, so it is certified too, with that peak as its plateau, and how far it had
fallen by the last measurement is published as <code>capacity_fall_from_peak</code> (empty where the
capacity is the plateau a fit implies, since no curve reached it). A curve that fell further than the
<strong>Carrying capacity decline limit</strong> gives no capacity, because its peak is a spike rather
than a level the culture held.</li>
</ul>
<p>They are in <code>growth_rates.csv</code>, whose <code>method</code> and <code>lag_method</code>
columns name both estimators, in the network's meta, and in the report, which names every curve that gave
no capacity and why. Each arc also carries <code>partner_abundance</code>: the actor's abundance in the
co-cultures, averaged over the window in which the target's growth rate was fitted.</p>
<p><strong>Start with the gLV mode button</strong>, beside gLV example. It sets the
{spelled(len(GLV_MODE_SETTINGS))} settings a simulation needs and leaves them in sight in Advanced settings:</p>
<ul>
<li><strong>Report growth rates</strong> on, since a simulation needs a rate per organism;</li>
<li><strong>Include drop-out communities</strong> off, since a drop-out arc compares a community with
the same community without one member, so its effect may run through a third species, while a gLV
coefficient is meant to be the direct effect of one organism on another;</li>
<li><strong>Include spent-media experiments</strong> off, since such an arc measures what an organism
left behind while it was not in the vessel, so there is no abundance of it for a coefficient to multiply
and no cell for it in the matrix a simulation reads;</li>
<li><strong>Growth property</strong> on the growth rate, since a coefficient is built from rates;</li>
<li><strong>Derivation</strong> on the integrated form, which fits each organism's row from the whole time
course (below).</li>
</ul>
<p>It leaves <strong>Growth rate method</strong> at easylinear, the estimator the measurements favor; set
Baranyi there if you want it, and the lag is Baranyi's either way. Name one medium in the second box too
(<a href="#where">choosing where to look</a>), because a simulation is of one environment. The package's
README says how many arcs came from drop-out designs and which media they were measured in.</p>

<p><strong>The gLV parameters.</strong> The gLV control writes a zip for a generalized Lotka-Volterra
simulator. It holds <strong>fitted coefficients</strong>, not effect sizes, in three kinds of file:</p>
<ul>
<li><code>interaction_matrix.&lt;unit&gt;.csv</code>, one matrix per abundance unit and named after it.
Every cell is a per-capita effect in 1/(time x abundance), so nothing in it needs scaling.</li>
<li><code>growth_rates.csv</code>: one rate per organism, matched to a matrix by the organism column and
never by position, with how many values it rests on, the estimator, the lag, the carrying capacity and the
<strong>doubling time</strong> the rate implies, <code>ln(2) / r</code> in the rate's time unit. In gLV
mode a rate is the median over every row the derivation fitted for that organism, so no display setting
moves it. A network derived with <code>--fixture</code> holds only the rows someone kept, so its rates
follow the settings that made the fixture.</li>
<li><code>README.txt</code>, which states every formula and unit, names every pair left at 0 for
disagreeing in sign and every organism and effect that could not be fitted, with the reason, and names the
media each matrix's effects were measured in. A simulation is of one environment, so a matrix whose
effects come from several media is named in capitals, with a pointer to the second box
(<a href="#where">choosing where to look</a>), and a matrix of one medium is named with it.</li>
</ul>
<p><strong>What a cell is.</strong> The diagonal is <code>A[i][i] = -r_i / K_i</code>, with K_i the
organism's own monoculture carrying capacity. An off-diagonal cell is whatever the derivation fitted,
which the README and the payload's <code>caveats.coefficients</code> state:</p>
<ul>
<li>Under the integrated form, the one gLV mode selects, it is a parameter of the fit of the whole row,
<code>ln(x_i(T) / x_i(0)) = r_i T + sum_j A[i][j] integral(x_j dt)</code>, and every arc carries the
condition number and the R2 of that fit.</li>
<li>Under the comparison of replicate sets it is <code>A[i][j] = (r_with - r_without) / x_j</code>: i's
growth rate with j minus its rate without j, over j's abundance averaged across the window in which i's
rate was fitted. Both rates are in the report, so every cell can be rebuilt by hand. Where one of them is
0, because i grew only with j or only without it, the cell is still that difference:
no floor and no stated extreme enters the package.</li>
</ul>
<p>Two kinds of organism get a row fitted at the plateau they reach beside their partners rather than in
monoculture: one that grows only with a partner (<code>r_i = 0</code>), and one that grows alone but whose
monocultures never settled; the README names the latter. One whose partners suppress it harder than its
own rate there is named instead and left out, since a self-limitation at or above zero is not one.</p>
<p><strong>One matrix per unit.</strong> Abundances are never converted between units, since a cell
mass conversion would have to be invented, while the dynamics are the same in any unit. The result section
says before the download when a search spans several units and how many matrices that gives. Little is
lost: organisms counted differently are seldom grown together in mGrowthDB, so the matrices are separate
systems rather than one matrix with corners missing, and an effect that was measured between them is named
among the effects in no matrix. To put them in one matrix, apply and report the conversion factor
yourself.</p>
<p><strong>A run that does not settle.</strong> The equilibrium of a package is the solution of
<code>A x = -r</code>. A negative entry there means the fit has no positive steady state, and a simulation
can then grow without bound and come back as NA. With fitted coefficients that says something about the
measurements, two organisms fitted as facilitating each other more than each limits itself, rather than
about a convention.</p>
<p><strong>The derivation gLV mode selects, from the whole time course.</strong> It fits each organism's
row instead of comparing replicate sets; it is what <strong>gLV mode</strong> turns on, and
<strong>Derivation</strong> in Advanced settings (or <code>--derivation integrated</code>) selects it
without the rest of the mode. The default derivation is the comparison of replicate sets, which gives the
drop-out and censored arcs this one cannot.
Integrating <code>dx_i/dt = x_i (r_i + sum_j A_ij x_j)</code> gives
<code>ln(x_i(T) / x_i(0)) = r_i T + sum_j A_ij integral(x_j dt)</code>, which is linear in r_i and in
every A_ij, so one least-squares fit per organism returns its whole row: no growth property, no log2 ratio, no
plateau to certify, and no partner abundance to divide by, since the regressor is the partner's own time
integral. The monocultures identify r_i and its own limitation A_ii, which are then held fixed while the
co-cultures give the partners, because inside one experiment those columns rise too nearly together to
be told apart.
The equation is the Log Integral method that Kloppers and Greeff (2013) gave for Lotka-Volterra models.
Its rows here run from the first fitted point to each later one, not over each sampling interval, which
makes it the integral estimator whose identifiability and rate of convergence Dattner and Klaassen (2015)
treat. Their convergence result smooths or averages the curve before integrating and estimates the
starting abundance as a parameter; grownet integrates each replicate's measured points and holds the
first fitted point fixed, so that result describes the method and is not a guarantee for each estimate.</p>
<p class="muted">Kloppers PH, Greeff JC (2013) Lotka-Volterra model parameter estimation using experiential
data. Applied Mathematics and Computation 224: 817-825. doi:10.1016/j.amc.2013.08.093<br>
Dattner I, Klaassen CAJ (2015) Optimal rate of direct estimators in systems of ordinary differential
equations linear in functions of the parameters. Electronic Journal of Statistics 9: 1939-1973.
doi:10.1214/15-EJS1053</p>
<p>The model has <strong>no lag term and no death term</strong>, so the rows start where growth starts
(the lag the Baranyi fit reports) and stop where it ends (the plateau rule the Baranyi fit uses). Without
those cuts a culture that sits at its inoculum, or declines after its peak, makes the fit pay in the rate,
which showed up as a negative rate on a real study. Every arc carries the coefficient it fitted, the
R2 and the condition number of that fit, and a row the design cannot identify is reported rather
than published. A community of three or more members is reported too, not derived: this form could fit a
row inside one, which would be a new kind of evidence and needs a decision first. The growth rates and
the carrying capacities of such a run come from the same fit, the capacity being the plateau it implies,
<code>-r_i / A_ii</code>, so a package is all of one piece.</p>
<p><strong>Scoring the package against a chemostat.</strong> A package is built from batch co-cultures,
and mGrowthDB also holds continuous cultures, where a community sits at a steady state that satisfies
<code>A x = -(r - D)</code> with D the dilution rate. Those numbers were never used to fit the parameters, so they test
them. The prediction is the stable state a simulation of the package settles in: the organisms it keeps
satisfy that system, and none it loses can grow back in. Solving it with every organism present gives that
state only when all of it is above zero; otherwise the system settles on fewer organisms, which the check
finds by trying each sub-community, and it names the organisms the package loses rather than every one the
full solution puts below zero. <strong>Check against chemostat steady states</strong> in Advanced settings (or
<code>--steady-check</code>) puts the comparison in the report and a <code>steady_state_check.txt</code>
in the package: predicted against observed, per organism, with every chemostat it could not use and why
(a run with no dilution rate recorded, a perturbed run, another abundance unit, another medium, or no
organism in common). It is off by default, because it reads the curves of chemostats a search does not
otherwise need. The check's own output names every continuous culture it found and what it did with
each, so which ones qualify is read from the run rather than from this page.</p>
<p><strong>The package needs the growth property to be the growth rate.</strong> The area under the
curve and the maximum are not rates, so they cannot give r_with and r_without. gLV mode sets the growth
rate, and without it the page says which setting to change rather than converting the wrong quantity. The
rate estimator decides where a package settles, not only how fast a simulation runs: r_i on the diagonal is
a median over replicates and studies, each off-diagonal cell uses its own comparison's two rates, x_j is
averaged over the window that estimator fitted, and the estimators' guards reject different curves. So the
equilibrium, the solution of <code>A x = -r</code>, belongs to the estimator that produced it, and the
package names which one that was.</p>

<p><strong>In R, with the companion package.</strong> The same control sends the parameters straight into
a running R session, which is what the R package in this project is for. It assumes no simulator: it
hands over a plain matrix and a plain vector, with a helper that shapes them for
<a href="https://bioconductor.org/packages/release/bioc/html/miaSim.html">miaSim</a>, whose
<code>simulateGLV</code> solves dx/dt = x(b + Ax), the order this matrix is written in.</p>
<p><strong>This route carries the same numbers as the zip</strong> (the payload is
<code>grownet.glv/v3</code>, whose rates say the dilution rate a steady-state rate is at; grownet
0.6.0's R package reads it as it does the v2, v1 and v0 of earlier versions, and 0.5.0's reads it with a
warning that it is newer): fitted coefficients, one matrix per abundance unit, with the rates and what
each one is made of beside them, and every caveat as a field rather than as prose. So nothing there needs
scaling, and <code>glv_scale()</code> warns when it is called on them and says why: their cells are
already in the units of the diagonal they sit beside, and a fit whose cells outweigh the organisms' own
limitations has no bounded state, which scaling hides rather than settles. It stays in the package for the
parameters of 0.2.0 and earlier, which the R package still reads and tells apart.</p>
<pre>install.packages("remotes")
{_e(R_INSTALL)}
library(grownet)
glv &lt;- grownet_listen()        # then press Get gLV parameters, Send to R
glv                            # prints what it holds and what to read before simulating
A &lt;- glv_matrix(glv)           # one matrix per abundance unit: glv_matrix(glv, unit = ) picks one
r &lt;- glv_rates(glv)

args &lt;- as_miasim(glv)         # no scaling: these are coefficients, in 1/(time x abundance)
# miaSim simulates with stochasticity and migration on (stochastic = TRUE, migration_p = 0.01).
# For the deterministic model, call it yourself with stochastic = FALSE and migration_p = 0.
tse &lt;- do.call(miaSim::simulateGLV, c(args, list(x0 = rep(0.1, args$n_species))))

x &lt;- SummarizedExperiment::assay(tse)          # one row per organism, one column per time point
matplot(t(x), type = "l", lty = 1, xlab = "time", ylab = "abundance")
legend("topleft", legend = rownames(x), lty = 1, col = seq_len(nrow(x)), bty = "n")</pre>
<p class="hint">{_e(R_TROUBLE)}</p>
<p><strong>One set per listen, and R says when it arrives.</strong> Every arrival prints the summary
above in the R session, so you can see that a new set came in and which one you are now holding: nothing
is replaced silently. <code>grownet_listen()</code> takes one parameter set and returns it, so run it
again before each send, including after restarting {NAME}, whose new run has its own address and token.
Sending while nothing is listening changes nothing in R; the page says so and shows the line that fetches
the same parameters instead.</p>
<p>The caveats travel as data, not as text to be read first: the object prints them every time, and
<code>as_miasim()</code> stops when an organism has no growth rate, since a simulation cannot invent one.
Parameters from grownet 0.2.0 and earlier could hold +10 or -10 for a pair with no ratio;
<code>glv_matrix()</code> warns about those cells, names them, and takes
<code>placeholders = "na"</code> or <code>"zero"</code> to convert them.
<code>glv_readme()</code> prints grownet's own README, and <code>glv_write()</code> saves the three files
the download holds. When a port cannot be opened, <code>grownet_glv(url)</code> reads the same parameters
from the address the page shows under its gLV control.</p>

<h2 id="glv-assumptions">What a gLV model assumes</h2>
<p>The parameters above are fitted from the curves and say what they rest on, and the model they are
fitted to still makes two assumptions that growth data in batch culture does not satisfy. Neither is a
defect in the fit; both are properties of the generalized Lotka-Volterra form itself, and both matter
when a simulation is
read as a prediction rather than as a summary of what was measured.</p>
<p><strong>Every coefficient is constant in time.</strong> One number stands for the effect of j on i for
the whole run. In a batch culture nothing about the environment is constant: the medium is consumed, the
pH moves, metabolites accumulate, and a pair that competes for a resource while it is plentiful can
cross-feed on what is left once it is gone. The effect one organism has on another can therefore change
in size and in sign along the growth curve, and a single coefficient is the average that best described
the interval that was fitted, not a property of the pair. {NAME} does not model that change; it says what
it fitted and over what. Each arc reports the share of the measured course its rows cover
(<code>fit_window_share</code>) and carries the <code>window_partial</code> caution when that is under a
half, because the model has no death term and the rows stop at the end of the plateau after the maximum.
An effect that appears only in late stationary phase is outside the window, not averaged into it.</p>
<p><strong>Interactions are pairwise and add up.</strong> The effect of j on i is the same whoever else is
in the vessel, and a community's dynamics are the sum of its pairs. Higher-order interactions, where a
third organism changes how the first two affect each other, have no term in this model and cannot be
fitted into one. {NAME} derives each arc from a pair, so a coefficient measured between two organisms is
carried into a simulation of any community as though it still held there. Where that is the question you
care about, a pairwise model is the wrong instrument rather than a model to be tuned.</p>
<p><strong>What to do about it.</strong> Read a simulation against the measurement it came from, as the
walkthrough below does, rather than against itself. Treat the coefficients as a description of the
organisms under the conditions that were fitted, and say which conditions those were: the medium travels
with every arc and with the carrying capacity for exactly this reason. Where it matters whether an
interaction is stable at all, the design that answers it is to run the same pair under more than one
environment and for long enough to reach late stationary phase, and to compare how the partner changes
the late abundances in each. That is a question about the organisms, not about the parameters, and it is
outside what {NAME} sets out to do: growth curves in, network out.</p>

<h2 id="glv-steady">The derivation from chemostat steady states</h2>
<p>A third way to fit the gLV rows, off by default: choose <strong>steady</strong> under
<strong>Derivation</strong> in Advanced settings (or <code>--derivation steady</code>), with gLV mode on.
It needs no growth curve to be fitted. At a chemostat steady state every organism present satisfies
<code>1 + sum_j B_ij N_j = 0</code>, with <code>B_ij = A_ij / (r_i - D)</code> and D the dilution rate,
so each community whose steady state was measured gives one equation per organism in it, and each
organism's row is the least-squares solution over all of its equations, its own limitation with the rest.
This is the idea of EPICS (Ansari et al. 2021, <em>Nature Computational Science</em>), which reads only
the monocultures and the communities missing one member; here every measured sub-community counts, so
monocultures, pairs, larger communities and the full one all contribute.</p>
<ul>
<li><strong>What it reads.</strong> Continuous cultures known to be unperturbed, at the steady state the
chemostat check reads (the mean over the last quarter of each vessel; a run in which an organism still
changes by more than a tenth between the two halves of that quarter is not at a steady state, and is left
out and named; a quarter of fewer than four points cannot be split in two, and that run is not judged), one fit per
medium composition, abundance unit and dilution rate, across every study the
search reads (runs of different studies in the same medium are fitted together, and an arc names every study
it rests on), each organism read by one technique within it: where an organism is read one way in some
runs and another way in others, the runs using its more common technique are kept and the others left out
and named, and so is a run whose vessels read one organism two ways. A run whose description does not say
it is unperturbed is left out and named, and so is a run with a member that could not be read. Runs that
end with the same organisms present are one community, their runs pooled: they reach one steady state, so
they give one equation, not several.</li>
<li><strong>Effective coefficients.</strong> An effect that needs a third organism is folded into the
pairs that carry it, so a coefficient describes the communities it was fitted from, and its arcs carry
evidence <code>steady_state</code>. Each community is also predicted by a fit made without it, and the
arcs' notes give predicted against observed where that fit can predict it: a community its siblings predict
badly is where such effects show. In a design of monocultures and pairs, a pair is the only community
holding its two organisms, so without it nothing predicts it, and the note says so.</li>
<li><strong>What it cannot determine is named.</strong> An organism that washed out (under a hundredth of
the largest steady state of its run) is not at a steady state and gives no equation. A row with fewer
independent equations than unknowns, or whose partners stand in the same proportions in every community, or
a pair that never met, is listed among the reasons and gives no arc. So is a row whose own term
<code>B_ii</code> is not negative: either the organism has no self-limitation, or <code>r_i</code> is below
D and it holds only beside partners that feed it, and the sign of every effect on it depends on which. A
design where most organisms wash out determines little: of a published 12-species model, 7 coexist, five of
the communities missing one member end with those same 7, and that design determines no coefficient, while
adding every pair determines almost all of them.</li>
<li><strong>The row scale.</strong> A steady state gives <code>A_ij / (r_i - D)</code>; the scale
<code>r_i - D</code> is read from the chemostat's own start-up rather than from a batch growth rate, which
changes in a chemostat. If the experiment's description states a batch period before the pump was
switched on ("Chemostat mode started 4 hours after inoculation"), there are two readings: the steepest rise
inside the batch period, which is at most r_i, less D; and the steepest rise after the pump started, which
is at most r_i - D. The larger is kept. If it says the dilution ran from inoculation, the steepest rise is
r_i - D itself. Rates are per hour, as the dilution rate is. The scale is an estimate and can miss both
ways: a lag, or an inoculum near the plateau, keeps a short start-up from its maximum rate and pulls it low,
and noise on the measurements pulls it high, since the steepest stretch is kept (on simulated start-ups,
5% noise on each point put it a tenth high at the median). An error in the scale scales a row's
coefficients in proportion and changes no sign. Where the description says neither, the row stays in units
of <code>r_i - D</code>, its coefficient unit says so, and the arc's notes say why. An organism measured at
several dilution rates has a different <code>r_i - D</code> at each, and a package simulates one chemostat,
so it takes one dilution rate for every organism, the one most rows were fitted at, and names the
others.</li>
<li><strong>Each arc.</strong> Its strength is <code>log2(1 + B_ij x_j)</code> at the partner's abundance
in the largest community holding both, its coefficient is <code>(r_i - D) B_ij</code> in 1/(h x
abundance) where the scale is known, and its spread is a bootstrap over the vessels of every community its
row rests on (over the runs, where runs were pooled), widened for the few a chemostat run has. If any of
those communities was read in a single vessel, the row has no spread, so its arcs are undetermined. The
vessels of one run share its inoculum and its history, so a community read in one run has a spread from
within that run only, narrower than the difference between runs would make it.</li>
</ul>

<h2 id="glv-walkthrough">The gLV example, step by step</h2>
<p><strong>gLV example</strong> beside Example fills both boxes and every setting a package needs, as
Example fills its species, and Find interactions then runs it, so the route above has something concrete
to run on. It is one search of
one study, chosen by building the package of every study that yields one and scoring them: five give a
package of two organisms or more, three of those settle with every organism above zero, and this one is
the soundest of the three. Everything below is the generic route; only the numbers are this example's.</p>
<p>What makes it worth simulating, in the terms the package itself reports: each growth rate is the
median of three monoculture replicates that were all kept and all fitted a negative self-limitation, so
no plateau had to be substituted, and the steady state it predicts puts both organisms below their own
monoculture plateaus. What is thin about it is in the output too, and step 5 is where you find that
out.</p>
<ol>
<li><strong>Press gLV example.</strong> The first box fills with
<em>Bacteroides thetaiotaomicron</em> and <em>Roseburia intestinalis</em>, the second with
<code>SMGDB00000002</code> so nothing else is read, and gLV mode goes on, Report growth rates among its
settings. Then press <strong>Find interactions</strong>. On the command line the same run is
<code>grownet derive --live --species "Bacteroides thetaiotaomicron" "Roseburia intestinalis"
--conditions SMGDB00000002 --glv-mode --glv glv.zip</code>. The button presses gLV mode, so the
command does too: without it the default derivation gives no coefficient and the run is refused.</li>
<li><strong>Read what came out</strong> before simulating anything. Two organisms and two arcs, each
inhibiting the other, which is the shape of a competition for one medium. The growth rates are 0.7981 /h
for <em>B. thetaiotaomicron</em> at a plateau of 9.13e8 Cells/mL and 0.6707 /h for
<em>R. intestinalis</em> at 7.01e8 Cells/mL, both fitted rather than measured, which
<code>capacity_source</code> in the rates file states. Both arcs carry the
<code>window_partial</code> caution: the rows cover about 0 to 30 of 120 measured hours, because the
model has no death term and these cultures decline after their peak. Neither arc reaches q below 0.05
(0.17 and 0.13), so this example shows a package being built and simulated, not an interaction being
established.</li>
<li><strong>Take the parameters.</strong> Either press <strong>Get gLV parameters</strong> for the zip,
or start R and press <strong>Send to R</strong>. The zip holds
<code>interaction_matrix.Cells_per_mL.csv</code>, <code>growth_rates.csv</code> and a
<code>README.txt</code> that states every formula, every unit and every caveat.</li>
<li><strong>In R:</strong>
<pre>install.packages("remotes")
{_e(R_INSTALL)}
if (!requireNamespace("BiocManager", quietly = TRUE)) install.packages("BiocManager")
BiocManager::install("miaSim")

library(grownet)
glv &lt;- grownet_listen()        # now press Send to R on the page
glv                            # 2 organisms, 1 matrix in Cells/mL, and the caveats

A &lt;- glv_matrix(glv)           # rows are affected, columns are the actor
r &lt;- glv_rates(glv)
A                              # B. thetaiotaomicron: -8.74e-10 on itself, -4.351e-10 from R. intestinalis
                               # R. intestinalis: -4.41e-10 from B. thetaiotaomicron, -9.571e-10 on itself
solve(A, -r)                   # where it settles: 7.323e8 and 3.633e8 Cells/mL, both above zero

args &lt;- as_miasim(glv)         # no scaling: these are coefficients, in 1/(time x abundance)
tse &lt;- do.call(miaSim::simulateGLV,
               c(args, list(x0 = c(1e6, 1e6), t_end = 120, t_step = 0.1,
                            stochastic = FALSE, migration_p = 0)))

x &lt;- SummarizedExperiment::assay(tse)
matplot(t(x), type = "l", lty = 1, xlab = "time (h)", ylab = "abundance (Cells/mL)")
legend("topright", legend = rownames(x), lty = 1, col = seq_len(nrow(x)), bty = "n")</pre></li>
<li><strong>Hold it against the measurement.</strong> This is the step to keep, whatever package you
build. Both organisms start at 1e6 Cells/mL and settle near the two numbers
<code>solve(A, -r)</code> prints, which only checks that the simulation and the package agree. Whether
the package agrees with the <em>data</em> is a separate question, and the co-culture it was fitted from
answers it: those curves peak near 2.4e8 and 2.3e8 Cells/mL, so the predicted steady state sits about
three times and about one and a half times above the measured peaks, in the same order, and the measured
cultures never held a steady state at all inside the window the fit used. A factor of a few in the same
order is what this model, fitted this way, is worth. Read any package this way before you trust it: a
prediction that inverts the ordering of the co-culture is telling you the fit absorbed something, and
<code>rate_mismatch_to_zero</code> on each arc says how small a mismatch in the monoculture rate would
account for it.</li>
<li><strong>If it does not settle</strong>, that is a result and the package says so before you run it:
a fit whose cells outweigh the organisms' own limitations has no bounded state, and the README names it.
Nothing in the package should be scaled to make a simulation behave, which is why
<code>glv_scale()</code> warns when it is called on fitted coefficients.</li>
</ol>
<p class="hint">The numbers above are what the database holds today. mGrowthDB changes, so a rerun can
give others; the report beside the download says what was read and when.</p>

<h2 id="settings">Advanced settings</h2>
<p>Every setting has a default that suits most searches. The command line takes the same settings.</p>
{settings}

<h2 id="attributes">Arc and node attributes</h2>
<p>Every downloaded network, JSON or GraphML, carries these for each arc (edge) and node. A network
names the format it speaks in its <code>schema</code> field, <code>grownet.interaction_network/v7</code>,
after <code>/v5</code> in 0.6.0, to which a <code>/v5</code> file added <code>technique</code> and
<code>merged_nodes</code>, and the <code>evidence</code> value <code>steady_state</code>, and
<code>/v4</code> in 0.5.0 and <code>/v3</code> in 0.3.0 and 0.4.0. It moved to <code>/v6</code> for one
arc field, <code>collection_time</code>, when the supernatant a spent-medium arc rests on was taken off
the organism that made it, and to <code>/v7</code> because <code>evidence</code> holds a list of every
kind of comparison an arc rests on, where it held one value, so a merged arc names all of them.
It moved to <code>/v1</code> in 0.2.0 because
<code>significance</code> changed meaning, from the corrected p-value to -log10 of it, and to
<code>/v2</code>, <code>/v3</code> and then <code>/v4</code> because optional arc and node fields were
added and an installed 0.2.0 builds its arcs from every field a file carries, so it must
read a newer daily network as a format it does not know and derive live instead. A file from 0.1.x says
<code>/v0</code> and one from 0.2.x <code>/v1</code>; both are still valid, read with their own meaning,
and so is <code>/v2</code>, which no release ever carried. The network
itself records the tool, <code>tool_version</code>, the date and time it was derived (<code>derived_on</code>,
<code>derived_at</code>), every setting used, and the version of the data: mGrowthDB publishes no version of
the whole database, so <code>meta.data</code> holds when it was read and each study's upload and
publication dates, which change when a study is corrected. A search run with Report growth rates also
carries <code>meta.growth_rates</code>: the rule the rates follow, a rate per organism with its unit, how
many monoculture replicates it rests on, the studies behind it and each study's own median, and
<code>without_a_rate</code>, the organisms that have none, with <code>why_without_a_rate</code> giving the
reason where one is known: a genus whose strains' rates are in time units that are not converted, or an
organism, or a genus of them, whose every study's rates were left out for their starting spread.</p>
<h3 id="arc-attributes">Arc attributes</h3>
{edges}
<h3 id="merged">What a merged arc carries</h3>
<p>With <strong>Merge parallel arcs</strong> on (off by default), the arcs from one source to one target
become one arc, across conditions, media, studies and evidence, when there are at least two and all have
the same sign. An arc below the absence threshold has no sign and is never merged; by default it has
already been left out, as have the q-value filter's and the hidden low-quality ones, before the merge
begins. A pair whose arcs have both signs is not merged at all: every arc stays as derived, and the
network's meta counts such pairs (<code>left_apart_for_disagreeing_signs</code>, a count in the network's
meta rather than an arc attribute, so it is not in the table below). <strong>Merge to
genus</strong> runs after it and merges the arcs between two genera by sign the same way, so with both on a
genus arc is the median of merged arcs' medians; it also merges their absent arcs, one per genus pair. On a
merged arc:</p>
{merged}
<p>Every other attribute is the first merged arc's: {_name("source")}, {_name("target")},
{_name("effect")} and {_name("metric")}, which every merged arc shares, and {_name("supporting_pairs")} and
{_name("merged_pairs")}, which only Merge to genus sets.</p>
<p><strong>Reading a merged arc.</strong> Four consequences of these rules:</p>
<ul>
<li>The median is unweighted: an arc from one replicate per side counts as much as one from six. The arcs
as derived, with Merge parallel arcs off, say which was which.</li>
<li>An obligate or abolished arc has no log2 mean, so it counts in {_name("merged_arcs")} and not in the
median: one arc of +0.2 and three obligate arcs give a quantified arc of strength 0.2. An arc made only of
obligate arcs, or only of abolished ones, keeps that outcome.</li>
<li>A merged arc is present when any of its arcs is, including when the others are undetermined (a single
replicate), and the arcs below the absence threshold have left before the merge, so evidence against the
interaction does not reach it.</li>
<li>Opposite signs leave a whole pair apart: five facilitation arcs and one inhibition arc give six arcs,
none merged.</li>
</ul>
<h3 id="node-attributes">Node attributes</h3>
{nodes}
<h3 id="merged-nodes">What a merged node carries</h3>
<p>Only <strong>Merge to genus</strong> merges nodes; without it a node is one strain, keyed by its NCBI
taxon id, or by its name where it has none or the id is refused. With it on, every strain node becomes
its genus, and a genus node is the genus itself:</p>
<ul>
<li>{_name("id")} and {_name("name")} are the genus, the first word of the name mGrowthDB gives
(<em>[Clostridium]</em> apart from <em>Clostridium</em>), and {_name("identity")} is <code>genus</code>.</li>
<li>{_name("merged_nodes")} lists the strains it stands for, by their node ids, sorted: every strain of
the genus among the network's arcs.</li>
<li>{_name("taxon_id")}, {_name("species")} and {_name("taxon_id_refused")} are empty, since they
describe one strain, and {_name("taxonomy")} and {_name("model_ref")} are empty as on every node.</li>
</ul>
<p>The arcs say which of those strains each one rests on: {_name("merged_pairs")} names the pairs behind
a genus arc, as species pairs or, when only taxon ids were entered, as strain pairs, and
{_name("supporting_pairs")} counts them; a drop-out arc's {_name("community")} lists the members by their
strain ids, which are not nodes of a genus network. A member that is the source or target of an arc is in
its genus node's {_name("merged_nodes")}; a member on no arc is named only there.</p>

<h2 id="decisions">Why it works this way</h2>
<p>The main choices behind the method, each settled with the collaboration in the
<a href="{ISSUES}">issue tracker</a>.</p>
<ul class="decisions">{decisions}</ul>

<h2 id="cli">The command line</h2>
<p>The same search as the Example button, with three of the page's outputs: the network written to a file,
its report, and the network sent to Cytoscape:</p>
<pre>{_e(EXAMPLE_CLI)}</pre>
<p>Without installing anything, <code>uvx --from git+{REPOSITORY} {COMMAND} ...</code> runs the same
command. Other uses:</p>
<pre>{COMMAND} derive --live --all --out all.json
{COMMAND} derive SMGDB00000004 --live --format graphml --out study4.graphml
{COMMAND} derive --live --species Blautia --conditions "Wilkins-Chalgren" --all-partners --out wc.json
{COMMAND} derive --live --conditions "Wilkins-Chalgren" --out wc_all.json
{COMMAND} derive SMGDB00000004 --live --format matrix --out study4_matrix.csv
{COMMAND} derive SMGDB00000004 --live --glv-mode --rates study4_rates.csv --glv study4_glv.zip
{COMMAND} derive --live --species Bacteroides --all-partners --merge-genera --out bacteroides.json
{COMMAND} derive --live --all --merge-arcs --merge-genera --out all_genera.json
{COMMAND} gui
{COMMAND} validate example.json</pre>
<p>The first is the All network, every study in mGrowthDB, as the page gives it with both boxes empty;
the second derives one whole study; the third searches a genus in one medium (the second box, from the
command line); the fourth every species in that medium, as the page does with the species box empty; the
fifth writes a study as the adjacency matrix; the sixth adds the growth rates and the gLV parameters
(<a href="#glv">the matrix, the growth rates and gLV</a>); the seventh a genus, every species of it with
every partner, one node per genus; the eighth the All network merged across studies and then to genus;
the ninth opens this page, and the last checks a file against the format. Every advanced setting has its
flag (see the list above), and
<code>{COMMAND} derive --help</code> lists them all. Besides those:</p>
<ul>{cli_only}</ul>

<h2 id="empty">No network came back</h2>
<ol>
<li>After a species search, look at the Species list at the top of the result. An entry under "Not used"
gave nothing, and says why:
see <a href="#qa">the first question</a>.</li>
<li>"Studies searched: none" means no study in mGrowthDB holds those strains.</li>
<li>Open "pair(s) the data did not support": each line says why a pair gave no edge.</li>
<li>The usual reasons, and what to change:
<ul>
<li>the study grows the species only in a community that is neither a two-member co-culture nor a
drop-out design: grownet has no method for it yet;</li>
<li>no monoculture was grown under the same conditions: nothing to compare with;</li>
<li>the experiments are chemostats or serial dilutions: set the growth property to max, which that mode
supports, or tick "Include chemostat and serial dilution experiments" to use them with another measure;</li>
<li>every edge is low quality: tick "Show low-quality edges";</li>
<li>every edge is below the absence threshold: open that section of the result, or set k to 0;</li>
<li>the partners are species you did not type: untick "Only interactions between the species
entered";</li>
<li>the second box is holding the search to a medium, an experiment or a study that the species were not
grown in, or, with the species box empty, that holds no usable comparison: empty it, or try a shorter
word, since a medium is matched as text (the result says how
many studies it left out).</li>
</ul></li>
</ol>

<h2 id="qa">Questions and problems</h2>
<dl class="qa">{qa}</dl>

<h2 id="cite">How to cite</h2>
<p>Cite the studies behind the edges you use: the Sources list under each result names every study with
its license, and each edge's <code>study_ids</code> say which ones it rests on. Cite grownet from its
<a href="{REPOSITORY}/blob/main/CITATION.cff">CITATION.cff</a>, with the version and date from the
network's <code>meta</code>.</p>

<h2 id="issues">Report a problem or ask for a feature</h2>
<p>Open an issue in the <a href="{ISSUES}">issue tracker</a> (<a href="{NEW_ISSUE}">new issue</a>).
Say what you searched, the settings, and the tool version shown next to the name. Problems with the data
itself are for mGrowthDB, since grownet shows the data as mGrowthDB holds it.</p>"""


def _default(value, key: str = "") -> str:
    if value is None and key == "max_adjusted_p":
        return "off"
    if value is None and key.startswith("no_growth_"):
        from . import interaction  # None means the rule's own default, read when used
        value = getattr(interaction, key.upper())
    if value is True:
        return "on"
    if value is False:
        return "off"
    if value == "":
        return "none"
    return str(value)


def render_about() -> str:
    """Who built the tool, where its source is, and what each release brought (#80, #112)."""
    log = "".join(
        f"<h3>{_e(version)} <span class=\"muted\">{_e(date)}</span></h3><ul>"
        + "".join(f"<li>{_e(line)}</li>" for line in lines) + "</ul>"
        for version, date, lines in RELEASES)
    if NEXT:
        log = ("<h3>Next release <span class=\"muted\">in development</span></h3><ul>"
               + "".join(f"<li>{_e(line)}</li>" for line in NEXT) + "</ul>" + log)
    return (f"<h2 class=\"page\">About {_e(NAME)}</h2><p>{_e(ABOUT)}</p>"
            f"<p>Source code, issues and license: <a href=\"{REPOSITORY}\">{REPOSITORY}</a></p>"
            f"<p>Version {_e(__version__)}.</p>"
            f"<h2>What changed</h2><p class=\"hint\">The short version. The full record is "
            f"<a href=\"{REPOSITORY}/blob/main/CHANGELOG.md\">CHANGELOG.md</a> in the repository.</p>"
            f"{log}")
