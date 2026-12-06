# Visible Hole Cards in Ultimate Texas Hold'em: How Many Does It Take to Beat the House?

Mark Connor Metzger, December 2026

## Abstract

Ultimate Texas Hold'em is a casino poker game in which every player plays only against the dealer. Players therefore lose nothing by showing each other their hole cards, and every visible card is one the dealer cannot hold. This report asks how many players have to share their cards before perfect play has a positive expected value. The game without extra information was solved exactly, reproducing the published house edge of 2.1850 % of the ante. With visible cards, only the players' cards were sampled and everything after them was enumerated exactly, with variance reduced against the exactly known basic strategy. The game becomes positive at nine players (+0.37 % of the ante, 95 % interval ±0.05). Real tables seat at most six; there, perfect play with all ten visible cards still leaves a house edge of 0.88 %. A strategy that can be played by hand (a preflop chart or a counting rule, plus short rules for flop and river) reaches 1.40 % at six players, against 2.34 % for the same rules without visible cards. At a €5 ante the visible cards are worth about €1.41 per hour and seat, against a standard deviation of €136 per hour. It is not worth doing.

## 1. The game and the question

**Rules as modelled.** The player posts equal Ante and Blind bets and receives two cards. There is exactly one Play bet per hand: 4x the ante before the flop, 2x after the flop, or 1x after the river; a player who does not bet on the river folds and loses Ante and Blind. The dealer qualifies with a pair or better; if not, the Ante pushes. The Blind pays only on a win with a straight or better (straight 1:1, flush 3:2, full house 3:1, quads 10:1, straight flush 50:1, royal flush 500:1) and pushes on other wins. Ties push everything. The Trips side bet was not studied.

**Why visible cards matter.** Players compete only against the dealer, so they have no reason to hide their cards from each other. A visible card cannot be in the dealer's hand or on the board. If one of your own ranks is visible elsewhere, your chance of pairing falls; if a card above your high card is visible, the dealer is less likely to beat you with it.

**Questions.**

1. What is the expected value EV(n) with perfect play when all hole cards of n players are visible?
2. How does the optimal strategy change?
3. How much of the gain can a person realise at the table without a computer?
4. Is it worth doing in practice, given the stakes, the pace of the game and its variance?

Throughout, n counts the players at the table including yourself; you see 2(n − 1) cards besides your own. All values are in percent of the ante per hand.

## 2. Method

### 2.1 Exact solution without extra information

One hand of Ultimate Texas Hold'em has a standard deviation of about 5 antes, and the effects in question are tenths of a percent. Simulation alone would need hundreds of millions of hands, each with an optimal decision that first has to be computed. The baseline was therefore solved by enumeration.

For a fixed board of five cards, the solver evaluates every possible two-card dealer hand from the remaining deck once and sorts them by strength. For each player hand, the numbers of dealer hands it beats, ties and loses to then follow by inclusion–exclusion (removing dealer hands that share a card with the player) instead of comparing pairs. Backward induction gives the decisions: on the river, 1x against fold; on the flop, the sum over turn and river of 2x against the river values; preflop, the sum over all boards of 4x against the flop values. All sums are integers in half antes, because the only fractional payout (3:2 on a flush) is a multiple of one half. The result is exact.

The solver gives −0.021850 antes per hand, a house edge of 2.1850 %, the value published by the Wizard of Odds. The average total wager (4.1522 antes), the element of risk (0.5262 %), the frequency of each action (4x 37.71 %, 2x 21.28 %, 1x 21.82 %, fold 19.19 %) and the preflop strategy (4x with any ace, K2s+, K5o+, Q6s+, Q8o+, J8s+, JTo and pairs from 33) all agree with the literature.

### 2.2 Visible cards

With visible cards, the 2n player cards are drawn at random; this is the only sampled layer. For each such deal, everything after it is enumerated exactly with the same algorithm on the reduced deck: at six players, 658,008 boards with 595 dealer hands each. All n players are evaluated in one pass, because they face the same dealer hands. One deal takes 9 seconds of CPU time at two players and 0.2 seconds at twelve.

**Variance reduction.** The quantity estimated is not EV(n) but the gain over basic strategy on the same deal:

    gain(deal) = EV of optimal play with the visible cards − EV of basic strategy on the same deal

The gain is never negative and usually small: its standard deviation per deal is 0.007 to 0.044 antes, against 0.3 to 0.5 for the expected value itself. Because the mean of basic strategy over all deals is known exactly (−0.021850), EV(n) = −0.021850 + mean gain. To compute the gain, the solver needs the basic-strategy decision at every node; these are precomputed once on the full deck (river decisions for all 2,598,960 boards, flop decisions for all 22,100 flops; about 10 seconds and 431 MB).

The sampling unit is the deal, not the hand: the n hands of a deal share the same dead cards and are correlated. Suit symmetry is not used, because visible cards break it.

### 2.3 Validation

- **Two solvers, one answer.** The solver for visible cards, run with a single player, reproduces the baseline solver integer for integer on all 169 starting hands, and the gain from information is exactly zero.
- **Naive enumeration.** For single deals with 2, 3, 6, 10 and 16 players, the fast algorithm agrees with a brute-force enumeration that settles every player–dealer pairing one by one. All sums are identical integers.
- **A known mean.** On every sample, the mean of basic strategy must be −0.021850; it lies within 1.4 standard errors for all eleven table sizes.
- **An independent simulator** (Section 5) reproduces the exact values for one player, the published standard deviation, and the rule evaluations from the enumeration to within one standard error.
- **Continuous integration.** Every push rebuilds on Linux with gcc, runs the evaluator tests, checks that the exact solver reproduces the committed result byte for byte, repeats the cross-checks and reruns the simulator against the exact values.

## 3. Perfect play with visible cards

| n | Visible other cards | Deals sampled | Gain from information | EV(n) | 95 % interval |
|---:|---:|---:|---:|---:|---|
| 1 | 0 | exact | 0 | −2.185 % | exact |
| 2 | 2 | 2,500 | +0.21 % | −1.97 % | −2.02 to −1.93 |
| 3 | 4 | 3,500 | +0.44 % | −1.74 % | −1.79 to −1.70 |
| 4 | 6 | 2,900 | +0.61 % | −1.58 % | −1.63 to −1.52 |
| 5 | 8 | 5,200 | +0.98 % | −1.21 % | −1.26 to −1.15 |
| 6 | 10 | 7,600 | +1.30 % | −0.88 % | −0.93 to −0.83 |
| 7 | 12 | 10,300 | +1.67 % | −0.52 % | −0.57 to −0.47 |
| 8 | 14 | 11,000 | +2.09 % | −0.10 % | −0.15 to −0.05 |
| 9 | 16 | 15,000 | +2.56 % | **+0.37 %** | +0.33 to +0.42 |
| 10 | 18 | 17,100 | +3.16 % | +0.97 % | +0.92 to +1.02 |
| 11 | 20 | 22,400 | +3.81 % | +1.62 % | +1.57 to +1.67 |
| 12 | 22 | 29,100 | +4.52 % | +2.33 % | +2.29 to +2.38 |

The sample sizes were chosen so that every interval has a half-width of about 0.05 percentage points. A second, independent sample for two to six players (Section 4) measured the same gain; four of the five pairs agree within about one standard error, and at n = 4 they differ by 2.2 standard errors, which happens by chance in about one of eight sets of five comparisons. Combining both samples gives −1.54 % at n = 4; nothing in the conclusions depends on it.

**Answer to the main question.** The game turns positive at nine players, when 16 cards besides your own are visible. At eight players a house edge of 0.10 % remains, with the whole interval below zero. At a real table of six, perfect play cuts the house edge from 2.19 % to 0.88 %, by about 60 %.

**Where the gain comes from.** At every n, 81 to 86 % of the gain comes from the preflop decision (raise 4x or check), 10 to 14 % from the river and 4 to 5 % from the flop. At six players the preflop decision differs from basic strategy in 9 % of hands. This split depends on the order in which the streets are switched from basic strategy to optimal play and should be read as an order of magnitude.

**What a visible card is worth.** A visible card that matches one of your own ranks (a *dead own card*) lowers the value of the 4x raise against checking by 0.16 to 0.18 antes. A visible card higher than your high card raises it by 0.04 to 0.05 antes. Lower cards hardly matter. At six players, 56 % of the preflop gain comes from not raising weak hands with dead own cards and 44 % from additional raises with hands that basic strategy checks.

The only earlier work found is Stephen How's article "Practical Collusion for Ultimate Texas Hold'em" (2010). It gives values for single decisions and, in a comment, a rough estimate that full information at two to six players halves the house edge. The 60 % reduction found here at six players agrees in magnitude. For single preflop decisions at six players (value of 4x over check with no dead own card), this study finds Q8o +23.0 %, K4o +16.4 % and 22 +3.8 % of the ante, against How's +26 %, +18 % and +4.7 %. The reason for the difference of 1 to 3 points is unknown, because the article does not describe its method.

## 4. A strategy that can be played by hand

Perfect play needs a computer at the table. The second part of the project looks for rules a person can apply, for two to six players.

### 4.1 Fitting and evaluation

Rules were fitted on one set of deals and evaluated on another. In the first round (Phase 4), every rule was fitted on the deals of Section 3 (seed 1) and evaluated on a second sample of 1,500 to 2,500 deals per table size (seed 2), each enumerated exactly. For each hand the solver recorded the exact value of 4x, of checking followed by basic strategy and of checking followed by the hand rules, so every preflop rule could be scored exactly on every hand.

In a second round (the refinement, Section 4.4), the flop rule was fitted exactly on all flop situations of a single player and the preflop chart was refitted on a separate simulation (seed 11). The final strategy was then evaluated in the main simulation (seed 1), which played none of the fitting rounds.

### 4.2 Preflop: a chart and a counting rule

A *dead own card* is a visible card with the rank of one of your two cards. The preflop rules were compressed in steps:

- **Threshold per starting hand:** raise 4x if at most k own cards are dead, with one k per starting hand (66 thresholds at six players). Not playable, used as a reference.
- **Strategy chart:** for each row (same high card, suited or offsuit) and each number of dead own cards (0, 1, 2, 3 or more), the weakest kicker that still raises. About 25 entries per table size, drawn as a 13 × 13 chart.
- **Counting rule:** points = kicker value (2 to 13 for deuce to king) + dead higher cards − w × dead own cards, plus 2 if suited. Raise from a threshold for each high card; a separate rule for pairs; ace-high hands as in basic strategy.

On the control sample, with basic strategy after the preflop, the counting rule, the chart and the per-hand thresholds all lie within one standard error of each other. Each captures 79 to 86 % of the gain from a perfect preflop decision and about two thirds of the gain from full information. Compression costs almost nothing.

Example at six players (counting rule as refitted, w = 3, king threshold 2): K5o with one dead king and one dead ace scores 5 + 1 − 3 = 3 points and raises. With two dead own cards and no dead ace it scores 5 − 6 = −1 and checks.

### 4.3 Flop and river

After the preflop, exact basic strategy depends on 22,100 flops and 2.6 million boards. The starting point for simpler rules was the widely used set from the Wizard of Odds, which, computed exactly here, has a house edge of 2.454 % without visible cards.

**River.** Bet 1x with fewer than K live dealer outs, otherwise fold. A dealer out is a card that beats you if the dealer holds it together with the five board cards; live means it is not among the visible cards. The threshold has to fall as more cards become visible: K = 21 without visible cards, 21, 19, 18, 17 and 16 for two to six players (20 and 17 with a hidden pair at two and six players). A player who counts only live outs but keeps the threshold of 21 at six players loses 1.8 % of the ante. Counting live outs nearly removes the river's loss against exact basic strategy at six players (0.010 % instead of 0.10 %).

*Example.* You hold Q 4, the board is K 9 6 3 2 with no flush possible. Every ace beats you, and so do the three remaining cards of each board rank: 4 + 15 = 19 outs. Without visible cards, 19 is below 21: bet. At six players (K = 16), bet only if at least four of these 19 cards are visible.

**Flop.** Visible cards hardly change the flop decision in any feature tested; even the best decision per feature cell, an overfitted upper bound, gains at most 0.013 % at six players. The flop rule is therefore the same for every table size. Without visible cards, one correction to the Wizard of Odds rule paid off: checking when the only trips are on the board (+0.052 %).

### 4.4 Refinement of the flop and preflop rules

The simple flop rule gave up 0.085 % of the ante against the exact flop decision. To find out where, a dump of every flop situation of a single player was written (3,312,400 situations, each with the exact value of 2x and of checking followed by the river rule). On this complete population no sampling error exists, so the loss could be decomposed exactly: bottom pair 0.026, flush draws 0.024, open-ended straight draws 0.011, two pair or better 0.009 (entirely pocket deuces on a paired board), board pairs 0.007. Three changes recover 0.037 percentage points:

| Change | Gain, % of ante (exact) |
|---|---:|
| Pocket deuces need three of a kind or better | 0.009 |
| Bottom pair on a single-suited flop without a card of that suit: check | 0.018 |
| Flush draw: bet if at most 3 higher cards of the suit are unseen (4 with a straight draw) | 0.009 |
| All three | 0.037 |

The house edge without visible cards falls from 2.374 % to 2.338 %, confirmed by exact enumeration over all 169 starting hands. Adding kickers or straight draws in general would gain at most a few more hundredths and would make the rule much harder to apply. Using visible cards of the flush suit as seen cards was tried and did not help: they also remove your own outs.

The preflop chart from Section 4.2 had been fitted for exact play after the preflop. It was refitted for play by the rules, on a simulation of 2 billion seats per table size (seed 11, separate from the evaluation). In the fitting sample this gains 0.003 to 0.010 percentage points; the river thresholds were confirmed unchanged.

### 4.5 The complete hand-playable strategy

Final strategy: chart or counting rule preflop, then the refined flop rule and the river rule with live outs. House edge in percent of the ante, from 200 million simulated rounds per table size (seed 1, standard error 0.003 points or less; values without visible cards exact):

| Players | By hand, no visible cards (exact) | By hand: chart + rules | By hand: counting rule + rules | Perfect play (computer) |
|---:|---:|---:|---:|---:|
| 2 | 2.338 % | 2.198 % | 2.209 % | 1.98 % |
| 3 | 2.338 % | 2.054 % | 2.059 % | 1.76 % |
| 4 | 2.338 % | 1.865 % | 1.870 % | 1.54 % |
| 5 | 2.338 % | 1.644 % | 1.670 % | 1.22 % |
| 6 | 2.338 % | **1.400 %** | 1.403 % | 0.88 % |

Exact basic strategy without visible cards, which needs a computer, has 2.185 %. Perfect play here combines both enumerated samples (Section 3); at four players that gives 1.54 % instead of 1.58 %. Compared with the Phase 4 rules on the same simulated rounds, the refined strategy is better by 0.038 to 0.049 points at every table size (paired standard error 0.001 or less); almost all of this comes from the flop rule.

- **What a person reaches at six players:** 1.40 %, against 2.34 % by hand without visible cards and 0.88 % for perfect play with a computer. The visible cards are worth 0.94 points of the ante to a player using the rules, 72 % of what perfect play extracts from them.
- **Chart or counting rule:** they perform alike. The chart is ahead by 0.03 points at five players and within 0.01 elsewhere.
- **Against the computer without information:** from three players on, a person with the chart beats exact basic strategy (2.054 % against 2.185 % at three players). At two players the two visible cards do not make up for the simpler flop and river play.
- **The price of playing by hand after the preflop** shrinks with n, because counting live outs on the river gains more at larger tables.

The final strategy cards for two to six players are in `docs/img/strategy_card_N_players.svg` (English) and `analysis/strategiekarte_fein_nNN.svg` (German). Each card shows the chart, the counting rule and the flop and river rules in words, with worked examples.

## 5. Is it worth it?

Expected values hide what a player experiences. A simulator plays whole rounds: the 2n player cards, the board and the dealer are drawn, every seat decides by its strategy, and each player–dealer pairing is settled by the rules. About 8 billion hands were played. Work packages depend only on seed, table size and package number, so the result does not depend on the number of threads.

**Cross-checks.** For one player, the simulator reproduces the exact expected value of basic strategy, the exact differences of the hand rules, the action frequencies, the average wager and the published standard deviation (4.943 antes per hand against 4.94). For two to six players it agrees with all 15 rule evaluations from the exact control sample to within one standard error, with an error about ten times smaller.

**Variance.** The standard deviation is 4.94 antes per hand for every strategy and table size. A third of the variance comes from the royal flush, which appears once in about 32,000 hands and pays over 500 antes; without it the standard deviation is 4.07. Seats at one table are correlated (0.18), because they share board and dealer.

**Per hour and seat.** Assumptions: €5 ante and 60 − 5n rounds per hour, so 30 at a full table of six. The euro figures scale linearly with the ante.

| Players | Rounds per hour | By hand, no visible cards | By hand, visible cards | Perfect play | SD of one hour |
|---:|---:|---:|---:|---:|---:|
| 1 | 55 | −€6.43 | | | €183 |
| 2 | 50 | −€5.84 | −€5.50 | −€4.95 | €174 |
| 3 | 45 | −€5.26 | −€4.62 | −€3.96 | €166 |
| 4 | 40 | −€4.67 | −€3.73 | −€3.09 | €156 |
| 5 | 35 | −€4.09 | −€2.88 | −€2.13 | €146 |
| 6 | 30 | −€3.51 | −€2.10 | −€1.33 | €136 |

The loss per hour falls with n partly because full tables play fewer rounds.

At six players, the visible cards are worth €1.41 per hour and seat to a player using the rules. One hour has a standard deviation of €136, nearly a hundred times as much. In a single session the difference is invisible: after four hours, 46.2 % of sessions are ahead with visible cards and 45.8 % without (20,000 sampled sessions each).

**Hypothetical tables.** Tables with nine or more players do not exist. If they did, a team occupying all seats and playing perfectly would earn very little for the risk it carries:

| Players | EV per hand | Team result per hour | SD per hour | Hours until profit = 1 SD | Bankroll for 5 % ruin |
|---:|---:|---:|---:|---:|---:|
| 9 | +0.37 % | +€2.53 | €447 | 31,000 | €119,000 |
| 10 | +0.97 % | +€7.28 | €488 | 4,500 | €49,000 |
| 11 | +1.62 % | +€13.38 | €529 | 1,600 | €31,000 |
| 12 | +2.33 % | +€21.01 | €570 | 740 | €23,000 |

(15 rounds per hour; the bankroll uses the approximation σ² · ln 20 / (2μ); variance and seat correlation are taken from basic strategy, which is an approximation for perfect play.)

Showing cards or coordinating play is also prohibited by the house rules of most casinos.

## 6. Limitations

- Perfect play assumes that all players show all cards before the first decision.
- Hand-playable rules exist only for two to six players.
- The split of the gain by street depends on the order of the hybrid strategies.
- The flop rule still gives up about 0.05 % of the ante against the exact flop decision.
- Variance and bankroll for perfect play were approximated with basic-strategy variance; the solver does not track second moments.
- Side bets, tipping and comps were not studied.

## 7. Conclusion

Sharing hole cards helps the player in Ultimate Texas Hold'em, but not enough. With perfect play the game turns positive only at nine players, three more than a real table seats. At six players a person with a strategy card gets about 70 % of what a computer gets from the visible cards, which cuts the house edge from 2.34 % to 1.40 % and is worth about €1.41 per hour at a €5 ante. That is invisible against the game's swings.

## Reproducibility

All code is in this repository: about 5,000 lines of C and Python, with no dependencies beyond a C compiler and the Python standard library. `sh build.sh test` and `sh build.sh run` reproduce the exact baseline in about 30 seconds. `sh build.sh phase5` replays the simulation in about 15 minutes on 12 cores. The long runs (`sh build.sh nacht`, `sh build.sh phase4`, `sh build.sh verfeinerung`) take hours and can be resumed. Raw per-hand data is not stored, because code and seed reproduce it exactly. The German lab notebook, [PROJEKTPLAN.md](../PROJEKTPLAN.md), documents every intermediate result and every dead end.

## References

- Wizard of Odds, "Ultimate Texas Hold 'Em", https://wizardofodds.com/games/ultimate-texas-hold-em/ (house edge, basic strategy, simple flop and river rules).
- Stephen How, "Practical Collusion for Ultimate Texas Hold'em", discountgambling.net, 15 January 2010.

Claude (Claude Code in VS Code) was used in parts of this project as support for writing code and running the simulations.
