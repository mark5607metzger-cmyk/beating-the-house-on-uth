/*
 * eval.h - schneller Poker-Hand-Evaluator fuer 5 bis 7 Karten
 *
 * Kartencodierung:  card = 4 * rank + suit
 *   rank 0..12  = 2,3,...,K,A
 *   suit 0..3
 *
 * Eine Hand wird als vier 13-Bit-Masken uebergeben (eine pro Farbe, Bit r = Rang r).
 * Rueckgabe ist ein 32-Bit-Wert: groesser = bessere Hand, gleich = Split.
 *   Bits 26..29: Kategorie (siehe HC_* unten), darunter die Kicker.
 */
#ifndef UTH_EVAL_H
#define UTH_EVAL_H

#include <stdint.h>

enum {
    HC_HIGH = 0, HC_PAIR, HC_TWOPAIR, HC_TRIPS, HC_STRAIGHT,
    HC_FLUSH, HC_FULLHOUSE, HC_QUADS, HC_STRAIGHTFLUSH
};

#define EV_CAT_SHIFT 26
#define EV_CAT(v)    ((int)((v) >> EV_CAT_SHIFT))
#define EV_PAIR_MIN  ((uint32_t)HC_PAIR << EV_CAT_SHIFT)   /* Dealer qualifiziert sich ab hier */
#define EV_ROYAL     (((uint32_t)HC_STRAIGHTFLUSH << EV_CAT_SHIFT) | 12u)

#define CARD_RANK(c) ((c) >> 2)
#define CARD_SUIT(c) ((c) & 3)

extern uint8_t  ev_straight[8192];  /* 0 = keine Strasse, sonst hoechster Rang + 1 */
extern uint8_t  ev_hibit[8192];     /* Index des hoechsten gesetzten Bits */
extern uint8_t  ev_pop[8192];       /* Anzahl gesetzter Bits */
extern uint16_t ev_top[6][8192];    /* ev_top[n][m] = die n hoechsten Bits von m */

void eval_init(void);               /* einmal vor der ersten Auswertung aufrufen */

static inline uint32_t eval_masks(unsigned s0, unsigned s1, unsigned s2, unsigned s3)
{
    /* Flush / Straight Flush (bei <= 7 Karten schliesst ein Flush Vierling und Full House aus) */
    if (ev_pop[s0] >= 5) return ev_straight[s0] ? ((uint32_t)HC_STRAIGHTFLUSH << EV_CAT_SHIFT) | (ev_straight[s0] - 1u)
                                                : ((uint32_t)HC_FLUSH << EV_CAT_SHIFT) | ev_top[5][s0];
    if (ev_pop[s1] >= 5) return ev_straight[s1] ? ((uint32_t)HC_STRAIGHTFLUSH << EV_CAT_SHIFT) | (ev_straight[s1] - 1u)
                                                : ((uint32_t)HC_FLUSH << EV_CAT_SHIFT) | ev_top[5][s1];
    if (ev_pop[s2] >= 5) return ev_straight[s2] ? ((uint32_t)HC_STRAIGHTFLUSH << EV_CAT_SHIFT) | (ev_straight[s2] - 1u)
                                                : ((uint32_t)HC_FLUSH << EV_CAT_SHIFT) | ev_top[5][s2];
    if (ev_pop[s3] >= 5) return ev_straight[s3] ? ((uint32_t)HC_STRAIGHTFLUSH << EV_CAT_SHIFT) | (ev_straight[s3] - 1u)
                                                : ((uint32_t)HC_FLUSH << EV_CAT_SHIFT) | ev_top[5][s3];

    unsigned r  = s0 | s1 | s2 | s3;                 /* vorhandene Raenge */
    unsigned q  = s0 & s1 & s2 & s3;                 /* Vierlinge */
    if (q) {
        unsigned h = ev_hibit[q];
        return ((uint32_t)HC_QUADS << EV_CAT_SHIFT) | (h << 4) | ev_hibit[r ^ (1u << h)];
    }
    unsigned t3 = (s0 & s1 & s2) | (s0 & s1 & s3) | (s0 & s2 & s3) | (s1 & s2 & s3);          /* >= 3 gleiche */
    unsigned p2 = (s0 & s1) | (s0 & s2) | (s0 & s3) | (s1 & s2) | (s1 & s3) | (s2 & s3);      /* >= 2 gleiche */
    if (t3) {
        unsigned h = ev_hibit[t3];
        unsigned rest = p2 ^ (1u << h);
        if (rest)
            return ((uint32_t)HC_FULLHOUSE << EV_CAT_SHIFT) | (h << 4) | ev_hibit[rest];
        if (ev_straight[r])
            return ((uint32_t)HC_STRAIGHT << EV_CAT_SHIFT) | (ev_straight[r] - 1u);
        return ((uint32_t)HC_TRIPS << EV_CAT_SHIFT) | (h << 13) | ev_top[2][r ^ (1u << h)];
    }
    if (ev_straight[r])
        return ((uint32_t)HC_STRAIGHT << EV_CAT_SHIFT) | (ev_straight[r] - 1u);
    if (p2) {
        if (ev_pop[p2] >= 2) {
            unsigned tp = ev_top[2][p2];
            return ((uint32_t)HC_TWOPAIR << EV_CAT_SHIFT) | (tp << 13) | ev_top[1][r ^ tp];
        }
        return ((uint32_t)HC_PAIR << EV_CAT_SHIFT) | ((unsigned)ev_hibit[p2] << 13) | ev_top[3][r ^ p2];
    }
    return ev_top[5][r];
}

/* Bequeme Variante: n Karten (5..7) als Array */
static inline uint32_t eval_cards(const int *cards, int n)
{
    unsigned s[4] = {0, 0, 0, 0};
    for (int i = 0; i < n; i++) s[CARD_SUIT(cards[i])] |= 1u << CARD_RANK(cards[i]);
    return eval_masks(s[0], s[1], s[2], s[3]);
}

#endif
