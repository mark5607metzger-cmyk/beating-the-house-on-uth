# Beating the House on Ultimate Texas Hold'em

[![CI](https://github.com/mark5607metzger-cmyk/beating-the-house-on-uth/actions/workflows/ci.yml/badge.svg)](https://github.com/mark5607metzger-cmyk/beating-the-house-on-uth/actions/workflows/ci.yml)

**Question.** In Ultimate Texas Hold'em every player plays against the dealer, so players lose nothing by showing each other their hole cards. How many players have to do that before perfect play has a positive expected value?

**Answer.** Nine. Real tables seat six, and there the game stays negative: using all ten visible cards perfectly cuts the house edge from 2.19 % to 0.88 % of the ante. A strategy that can be played by hand reaches 1.40 %. At a €5 ante that is worth about €1.41 per hour and seat, against swings of €136 per hour. It is not worth doing.

The full write-up is in the [report](docs/report.md).

![Expected value by number of players whose cards are visible](docs/img/ev_by_players.png)

## Results

| Players at the table | Other hole cards visible | Expected value, perfect play | House edge, playable by hand |
|---:|---:|---:|---:|
| 1 | 0 | −2.185 % (exact) | 2.338 % (exact) |
| 2 | 2 | −1.97 % | 2.198 % |
| 3 | 4 | −1.74 % | 2.054 % |
| 4 | 6 | −1.58 % | 1.865 % |
| 5 | 8 | −1.21 % | 1.644 % |
| 6 | 10 | −0.88 % | 1.400 % |
| 7 | 12 | −0.52 % | |
| 8 | 14 | −0.10 % | |
| 9 | 16 | **+0.37 %** | |
| 10 | 18 | +0.97 % | |
| 11 | 20 | +1.62 % | |
| 12 | 22 | +2.33 % | |

All values are in percent of the ante per hand. Perfect play: 126,600 sampled deals in total (2,500 to 29,100 per table size), 95 % confidence interval ±0.05 percentage points for every row. Playable by hand: 200 million simulated rounds per table size, standard error 0.003 percentage points.

Other findings:

- **Where the information pays.** At six players, 83 % of the gain comes from the preflop decision, 4 % from the flop and 13 % from the river.
- **What a visible card is worth.** A visible card that matches one of your own ranks lowers the value of the 4x raise by 0.16 to 0.18 antes. A visible card higher than your high card raises it by 0.04 to 0.05. Lower cards hardly matter.
- **A better simple strategy without any extra information.** The hand-playable rules found here have a house edge of 2.338 %, computed exactly. The widely used simple rules from the Wizard of Odds come to 2.454 % under the same exact calculation.

## How the numbers are checked

- **Published values.** The exact solver gives an expected value of −0.021850 antes per hand, a house edge of 2.1850 %. The published value is 2.185 % ([Wizard of Odds](https://wizardofodds.com/games/ultimate-texas-hold-em/)). Average total wager (4.1522 antes), element of risk (0.5262 %) and the preflop strategy match the published figures as well.
- **Two solvers, one answer.** The solver for visible cards, run with a single player, reproduces the baseline solver integer for integer on all 169 starting hands, and the gain from information is exactly zero.
- **Naive enumeration.** For single deals with 2, 3, 6, 10 and 16 players, the fast algorithm matches a brute-force enumeration that settles every player–dealer pairing one by one. All sums are identical integers.
- **An independent simulator.** A separate Monte Carlo simulator plays whole rounds, about 8 billion hands in total. It reproduces the exact values for one player, the published standard deviation (4.943 antes per hand against 4.94), and all 15 results from the solver's control sample to within one standard error.
- **Separate fitting and evaluation data.** Every playable rule was fitted on one sample of deals (seed 1) and evaluated only on a second, independent sample (seed 2).
- **Continuous integration.** Every push runs the evaluator tests, checks that the exact solver reproduces the committed result file byte for byte, runs the solver cross-checks, and re-runs the simulator against the exact values.

## Method

1. **Exact enumeration instead of simulation.** One hand has a standard deviation of about 5 antes, while the effects in question are tenths of a percent. For a fixed board the solver evaluates every possible dealer hand once, sorts them, and gets each player's win, tie and loss counts by inclusion–exclusion instead of comparing pairs. Backward induction over river, flop and preflop gives the optimal strategy.
2. **Integer arithmetic.** All sums are integers in half antes (a flush pays 3:2 on the blind). Floating point appears only when a result is printed, so the baseline result is exact and reproducible byte for byte.
3. **Sampling only where it is unavoidable.** With visible cards, only the 2n player cards are sampled. Everything after that is enumerated exactly for each deal: 658,008 boards with 595 dealer hands each at six players.
4. **Variance reduction through the known baseline.** The quantity measured is the gain over basic strategy on the same deal. The mean of basic strategy is known exactly, and the gain has a standard deviation per deal of 0.01 to 0.04 antes instead of 0.3 to 0.5 for the expected value itself.
5. **Playable rules with a held-out sample.** Rules are searched on one sample and judged on another, so the reported house edges are not flattered by overfitting.
6. **A simulator for practice.** Variance, correlation between seats, session outcomes and required bankroll come from a simulator whose work packages depend only on seed, table size and package number. The result is therefore independent of the number of threads.

The core is about 4,900 lines of C and Python with no dependencies beyond a C compiler and the Python standard library.

## A strategy that can be played by hand

![Strategy card for six players](docs/img/strategy_card_6_players.png)

**Before the flop**, look up your hand on the chart and count your *dead own cards*: the other players' visible cards that share a rank with one of your two cards. The number in the cell is how many of them still allow the 4x raise. If you prefer arithmetic to a chart, the counting rule on the right of the card performs the same.

**On the flop** (only if you checked before), bet 2x with:

1. Two pair or better that uses at least one of your cards. With pocket deuces you need three of a kind.
2. A pair that uses one of your cards: a pocket pair other than deuces, or one of your cards pairs the flop. Exception: if you pair the lowest flop card on a flop of one suit and hold no card of that suit, check.
3. Four to a flush that includes your card, if at most three higher cards of that suit are still unseen (four if you also have a straight draw). *Example:* you hold J♥ 5♣, the flop is A♥ 8♥ 3♥. The higher hearts are Q, K, A; the ace is on the flop, so two are unseen: bet.

Otherwise check. This rule is the same at every table size.

**On the river** (after checking twice), count the dealer's *outs*: cards that would beat you if the dealer held one of them with the five board cards. Leave out outs you can see in other players' hands. Bet 1x if fewer than K are left, otherwise fold. K is 21 without visible cards and 21, 19, 18, 17 and 16 at two to six players, roughly 22 minus the number of players. *Example:* you hold Q 4 on K 9 6 3 2 with no flush possible. Every ace beats you, and so do the three remaining cards of each board rank: 19 outs. Alone you bet. At six players you bet only if at least four of those 19 cards are visible.

House edge at a table of six, in percent of the ante:

| Strategy | House edge |
|---|---:|
| Simple rules from the Wizard of Odds, no visible cards | 2.454 % (exact) |
| By hand, no visible cards (rules from this project) | 2.338 % (exact) |
| Computer: exact basic strategy, no visible cards | 2.185 % (exact) |
| **By hand: strategy chart + flop and river rules** | **1.400 %** |
| By hand: counting rule + flop and river rules | 1.403 % |
| Computer: perfect play with all visible cards | 0.88 % |

Simulated values: 200 million rounds, standard error 0.003 percentage points. Cards for other table sizes: [two](docs/img/strategy_card_2_players.png), [three](docs/img/strategy_card_3_players.png), [four](docs/img/strategy_card_4_players.png) and [five](docs/img/strategy_card_5_players.png) players.

**How the rules were found.** The first set was fitted on one sample of deals and scored on another. A second round then looked at every flop situation of a single player, 3.3 million of them with exact values, found where the simple flop rule lost 0.085 % of the ante, and fixed the three largest leaks. The preflop chart was then refitted for play by these rules on a separate simulation. Together this gains 0.04 percentage points at every table size.

## Is it worth it?

No. Assumptions: €5 ante and 30 rounds per hour at a full table of six.

| Per hour and seat, six players | Expected result |
|---|---:|
| By hand, no visible cards | −€3.51 |
| By hand, with visible cards | −€2.10 |
| Perfect play with visible cards | −€1.33 |
| Standard deviation of one hour | €136 |

![Expected result per hour and seat](docs/img/cost_per_hour.png)

After four hours, 46.2 % of sessions are ahead with visible cards and 45.8 % without. The difference is invisible in practice.

![How a session goes at six players](docs/img/session_6_players.png)

Tables with nine or more players do not exist. If they did, twelve players would earn €21 per hour between them, would need about 740 hours before the expected profit equals one standard deviation, and would need a bankroll of about €23,000 to keep the risk of ruin at 5 %. Showing cards is also against house rules in most casinos.

## Reproduce

```sh
sh build.sh test     # evaluator tests, about 2 seconds
sh build.sh run      # exact solver, about 30 seconds: house edge 2.1850 %
sh build.sh phase5   # simulator, about 15 minutes on 12 cores, ends with "GEGENPROBEN BESTANDEN" (cross-checks passed)
```

Requirements: a C compiler (clang or gcc), a POSIX shell and Python 3. Tested on macOS; the CI run builds and tests on Linux with gcc.

The long runs behind the tables take several hours each: `sh build.sh nacht` for perfect play with 2 to 12 players and `sh build.sh phase4` for the playable rules. `sh build.sh verfeinerung` (about 30 minutes) refines the flop rule and the preflop chart. Both can be interrupted and resumed. Their raw per-hand data (over 100 MB) is not in the repository, because it is reproduced exactly from code and seed. All summaries are in [results/](results/).

## Repository layout

| Path | Content |
|---|---|
| [src/eval.c](src/eval.c) | Hand evaluator for 5 to 7 cards |
| [src/uth_core.c](src/uth_core.c) | Payout logic and the enumeration algorithm, shared by both solvers |
| [src/uth_baseline.c](src/uth_baseline.c) | Exact solver without extra information |
| [src/uth_collusion.c](src/uth_collusion.c) | Solver with visible cards, rule evaluation and the round simulator |
| [tests/](tests/) | Evaluator tests |
| [analysis/](analysis/) | Evaluation scripts and figures (Python standard library only) |
| [results/](results/) | Result tables, rule files and run logs |
| [docs/](docs/) | [Report](docs/report.md), scripts and images for this page |
| [PROJEKTPLAN.md](PROJEKTPLAN.md) | Lab notebook in German: rules, method, every intermediate result and dead end |

Code comments, program output and the lab notebook are in German.

## Limitations

- The flop rule still gives up about 0.05 % of the ante against the exact flop decision. Kickers and straight draws would recover part of it at the cost of playability.
- Playable strategies exist for two to six players only. For seven or more, only perfect play was computed.
- Perfect play with visible cards needs a computer at the table. The hand-playable strategy captures about 72 % of what perfect play gains from the visible cards at six players.
- The model assumes that all players show all cards before the first decision. The Trips side bet and other side bets were not studied.
- Showing cards or coordinating play is prohibited by the house rules of most casinos. This project is a mathematical analysis, not advice to play.

## About

Claude (Claude Code in VS Code) was used in parts of this project as support for writing code and running the simulations. The working rules for that collaboration are in [CLAUDE.md](CLAUDE.md).

Released under the [MIT License](LICENSE).
