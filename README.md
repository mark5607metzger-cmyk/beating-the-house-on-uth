# Beating the House on Ultimate Texas Hold'em

[![CI](https://github.com/mark5607metzger-cmyk/beating-the-house-on-uth/actions/workflows/ci.yml/badge.svg)](https://github.com/mark5607metzger-cmyk/beating-the-house-on-uth/actions/workflows/ci.yml)

**Question.** In Ultimate Texas Hold'em every player plays against the dealer, so players lose nothing by showing each other their hole cards. How many players have to do that before perfect play has a positive expected value?

**Answer.** Nine. Real tables seat six, and there the game stays negative: using all ten visible cards perfectly cuts the house edge from 2.19 % to 0.88 % of the ante. A strategy that can be played by hand reaches 1.44 %. At a €5 ante that is worth about €1.40 per hour and seat, against swings of €136 per hour. It is not worth doing.

![Expected value by number of players whose cards are visible](docs/img/ev_by_players.png)

## Results

| Players at the table | Other hole cards visible | Expected value, perfect play | House edge, playable by hand |
|---:|---:|---:|---:|
| 1 | 0 | −2.185 % (exact) | 2.37 % (exact) |
| 2 | 2 | −1.97 % | 2.24 % |
| 3 | 4 | −1.74 % | 2.10 % |
| 4 | 6 | −1.58 % | 1.91 % |
| 5 | 8 | −1.21 % | 1.68 % |
| 6 | 10 | −0.88 % | 1.44 % |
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
- **A better simple strategy without any extra information.** The hand-playable rules found here have a house edge of 2.374 %, computed exactly. The widely used simple rules from the Wizard of Odds come to 2.454 % under the same exact calculation.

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

The card covers the preflop decision for six players. A counting rule that fits in a few lines (right side of the card) performs the same. After the flop the rules are the same for every table size, and on the river one number changes with the number of players:

- **Flop:** bet 2x with two pair or better (not with trips that lie entirely on the board), with a hidden pair except deuces, or with four to a flush and a hidden ten or higher.
- **River:** bet 1x with fewer than K live dealer outs, otherwise fold. K is 21, 19, 18, 17 and 16 for two to six players, and 21 without visible cards.

House edge at a table of six, in percent of the ante:

| Strategy | House edge |
|---|---:|
| Simple rules from the Wizard of Odds, no visible cards | 2.45 % (exact) |
| By hand, no visible cards (rules from this project) | 2.37 % (exact) |
| Computer: exact basic strategy, no visible cards | 2.19 % (exact) |
| **By hand: strategy card + flop and river rules** | **1.44 %** |
| By hand: counting rule + flop and river rules | 1.44 % |
| Strategy card preflop, exact basic strategy afterwards | 1.32 % |
| Computer: perfect play with all visible cards | 0.88 % |

The card shows the values from the control sample of 2,500 deals (1.45 % and 1.46 %, standard error 0.04). The table shows the simulation with 200 million rounds. Cards for two to five players are in [analysis/](analysis/) with German labels.

## Is it worth it?

No. Assumptions: €5 ante and 30 rounds per hour at a full table of six.

| Per hour and seat, six players | Expected result |
|---|---:|
| By hand, no visible cards | −€3.56 |
| By hand, with visible cards | −€2.16 |
| Perfect play with visible cards | −€1.33 |
| Standard deviation of one hour | €136 |

After four hours, 46.2 % of sessions are ahead with visible cards and 45.8 % without. The difference is invisible in practice.

Tables with nine or more players do not exist. If they did, twelve players would earn €21 per hour between them, would need about 740 hours before the expected profit equals one standard deviation, and would need a bankroll of about €23,000 to keep the risk of ruin at 5 %. Showing cards is also against house rules in most casinos.

## Reproduce

```sh
sh build.sh test     # evaluator tests, about 2 seconds
sh build.sh run      # exact solver, about 30 seconds: house edge 2.1850 %
sh build.sh phase5   # simulator, about 15 minutes on 12 cores, ends with "GEGENPROBEN BESTANDEN" (cross-checks passed)
```

Requirements: a C compiler (clang or gcc), a POSIX shell and Python 3. Tested on macOS; the CI run builds and tests on Linux with gcc.

The long runs behind the tables take several hours each: `sh build.sh nacht` for perfect play with 2 to 12 players and `sh build.sh phase4` for the playable rules. Both can be interrupted and resumed. Their raw per-hand data (over 100 MB) is not in the repository, because it is reproduced exactly from code and seed. All summaries are in [results/](results/).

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
| [docs/](docs/) | Scripts and images for this page |
| [PROJEKTPLAN.md](PROJEKTPLAN.md) | Lab notebook in German: rules, method, every intermediate result and dead end |

Code comments, program output and the lab notebook are in German.

## Limitations

- The simple flop rule gives up about 0.08 % of the ante against the exact flop decision. Finer rules would recover part of it at the cost of playability.
- The preflop card was fitted for exact play afterwards. Refitting it for play by the simple rules could gain a little more.
- Playable strategies exist for two to six players only. For seven or more, only perfect play was computed.
- Perfect play with visible cards needs a computer at the table. The hand-playable strategy captures about 63 % of the possible gain at six players.
- The model assumes that all players show all cards before the first decision. The Trips side bet and other side bets were not studied.
- Showing cards or coordinating play is prohibited by the house rules of most casinos. This project is a mathematical analysis, not advice to play.

## About

Claude (Claude Code in VS Code) was used in parts of this project as support for writing code and running the simulations. The working rules for that collaboration are in [CLAUDE.md](CLAUDE.md).

Released under the [MIT License](LICENSE).
