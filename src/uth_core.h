/*
 * uth_core.h - gemeinsamer Kern fuer Basis-Solver (Phase 2) und Mitspieler-Solver (Phase 3)
 *
 * Enthaelt die Auszahlungslogik, die Indexierung der Starthaende, die Farbsymmetrie
 * der Flops und den Kernalgorithmus fuer einen Flop auf dem vollen Deck
 * (alle Haende je Board einmal bewerten, sortieren, Inklusion-Exklusion).
 *
 * Einheiten: halbe Antes mal Anzahl Dealerhaende, ganzzahlig und damit exakt.
 */
#ifndef UTH_CORE_H
#define UTH_CORE_H

#include <stdint.h>
#include "eval.h"

#define NHOLE   1326
#define NCLASS  169
#define NDEALER 990            /* C(45,2) Dealerhaende je (Spielerhand, Board) */
#define NTR     1081           /* C(47,2) Turn/River-Kombinationen je (Spielerhand, Flop) */
#define NFLOP   19600          /* C(50,3) Flops je Spielerhand */
#define NFLOP52 22100          /* C(52,3) Flops insgesamt */
#define FOLD2   (-4 * NDEALER) /* Fold = -2 Antes, in halben Antes mal Dealerhaende */

static inline int hole_index(int a, int b) { return b * (b - 1) / 2 + a; }   /* a < b */

/* Blind-Auszahlung in halben Antes fuer einen Sieg mit Handwert v */
static inline int uth_blind2(uint32_t v)
{
    static const int BLIND2[9] = {0, 0, 0, 0, 2, 3, 6, 20, 100};
    return (v == EV_ROYAL) ? 1000 : BLIND2[EV_CAT(v)];
}

/*
 * Auszahlung einer Spielerhand mit Wert v gegen eine Menge von Dealerhaenden:
 *   W / T / L = Anzahl Dealerhaende, gegen die der Spieler gewinnt / teilt / verliert
 *   N0        = Anzahl der Dealerhaende ohne Qualifikation (nur High Card)
 * Ergebnis: EV(p) = base + p * slope fuer eine Play-Wette von p Antes,
 * in halben Antes mal Dealerhaende.
 */
static inline void uth_payoff(uint32_t v, int W, int T, int L, int N0, int *base, int *slope)
{
    int b2 = uth_blind2(v);
    int Wq, Wnq, Lq, Lnq;
    if (v >= EV_PAIR_MIN) {           /* Spieler hat Paar+: alle High-Card-Dealer sind geschlagen */
        Wnq = N0;
        Wq = W - Wnq; Lnq = 0; Lq = L;
    } else {                           /* Spieler hat nur High Card */
        Wnq = W; Wq = 0;
        Lnq = N0 - W - T; Lq = L - Lnq;
    }
    *base  = Wq * (2 + b2) + Wnq * b2 - 4 * Lq - 2 * Lnq;
    *slope = 2 * (W - L);
}

/* 169 Startklassen als 13x13-Matrix: suited oberhalb, offsuit unterhalb, Paare diagonal */
int hole_class(int a, int b);

/* Die 24 Farbpermutationen */
extern const int UTH_PERM[24][4];

/* Kanonische Flops unter Farbsymmetrie mit Bahngroesse als Gewicht */
typedef struct { int c[3]; int weight; } Flop;
int uth_build_flops(Flop *flops);   /* fuellt bis zu NFLOP52 Eintraege, liefert die Anzahl (1755) */

/*
 * Ein Board komplett auf dem vollen Deck: alle 1081 Zwei-Karten-Haende der 47 Restkarten
 * einmal bewerten, sortieren und per Inklusion-Exklusion gegen die jeweils 990
 * kartenfremden Dealerhaende abrechnen. Fuer jede Hand k = 0..1080:
 *   hidx[k] = hole_index der Hand,  EV(p) = base[k] + p * slope[k]  (siehe uth_payoff)
 */
void uth_board_values(const int board[5], uint16_t *hidx, int32_t *base, int32_t *slope);

/*
 * Ein Flop komplett auf dem vollen Deck: alle Turn/River, alle Spielerhaende.
 * Je Spielerhand (Index hole_index), summiert ueber alle 1081 Turn/River:
 *   R1 = Check am Flop, am River optimal (1x oder Fold)
 *   R2 = 2x am Flop
 *   R4 = 4x preflop
 *   RC = Anzahl Turn/River mit 1x-Wette
 * Die Felder haben NHOLE Eintraege und werden hier genullt.
 */
void uth_flop_values(const int flop[3], int64_t *R1, int64_t *R2, int64_t *R4, int32_t *RC);

#endif
