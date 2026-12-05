/*
 * uth_core.c - gemeinsamer Kern, siehe uth_core.h
 */
#include <string.h>
#include "uth_core.h"

const int UTH_PERM[24][4] = {
    {0,1,2,3},{0,1,3,2},{0,2,1,3},{0,2,3,1},{0,3,1,2},{0,3,2,1},
    {1,0,2,3},{1,0,3,2},{1,2,0,3},{1,2,3,0},{1,3,0,2},{1,3,2,0},
    {2,0,1,3},{2,0,3,1},{2,1,0,3},{2,1,3,0},{2,3,0,1},{2,3,1,0},
    {3,0,1,2},{3,0,2,1},{3,1,0,2},{3,1,2,0},{3,2,0,1},{3,2,1,0}};

int hole_class(int a, int b)
{
    int ra = CARD_RANK(a), rb = CARD_RANK(b);
    int hi = ra > rb ? ra : rb, lo = ra > rb ? rb : ra;
    if (hi == lo) return hi * 13 + hi;
    return CARD_SUIT(a) == CARD_SUIT(b) ? hi * 13 + lo : lo * 13 + hi;
}

/* --------- Farbsymmetrie: kanonische Flops und ihre Bahngroessen --------- */
int uth_build_flops(Flop *flops)
{
    int nflops = 0;
    for (int a = 0; a < 52; a++)
        for (int b = a + 1; b < 52; b++)
            for (int c = b + 1; c < 52; c++) {
                int self = a * 2704 + b * 52 + c, minimum = self;
                int seen[24], nseen = 0;
                for (int p = 0; p < 24; p++) {
                    int x = (a & ~3) | UTH_PERM[p][a & 3], y = (b & ~3) | UTH_PERM[p][b & 3],
                        z = (c & ~3) | UTH_PERM[p][c & 3], t;
                    if (x > y) { t = x; x = y; y = t; }
                    if (y > z) { t = y; y = z; z = t; }
                    if (x > y) { t = x; x = y; y = t; }
                    int code = x * 2704 + y * 52 + z, dup = 0;
                    for (int k = 0; k < nseen; k++) if (seen[k] == code) dup = 1;
                    if (!dup) seen[nseen++] = code;
                    if (code < minimum) minimum = code;
                }
                if (minimum == self) {
                    flops[nflops].c[0] = a; flops[nflops].c[1] = b; flops[nflops].c[2] = c;
                    flops[nflops].weight = nseen;
                    nflops++;
                }
            }
    return nflops;
}

/* --------- ein Board komplett: alle 1081 Haende gegen ihre 990 Dealerhaende --------- */
void uth_board_values(const int board[5], uint16_t *hidx, int32_t *base, int32_t *slope)
{
    unsigned bs[4] = {0, 0, 0, 0};
    char onb[52] = {0};
    for (int i = 0; i < 5; i++) { bs[CARD_SUIT(board[i])] |= 1u << CARD_RANK(board[i]); onb[board[i]] = 1; }
    int live[47], nl = 0;
    for (int c = 0; c < 52; c++) if (!onb[c]) live[nl++] = c;

    uint32_t rk[NTR]; uint8_t ca[NTR], cb[NTR];
    uint16_t ord[NTR], tmp[NTR];

    /* 1) alle 1081 Zwei-Karten-Haende auf diesem Board bewerten */
    int n = 0, n0all = 0;
    int n0[52] = {0};                        /* High-Card-Haende je Karte (Dealer nicht qualifiziert) */
    for (int i = 0; i < 47; i++) {
        int a = live[i];
        unsigned s[4] = {bs[0], bs[1], bs[2], bs[3]};
        s[CARD_SUIT(a)] |= 1u << CARD_RANK(a);
        for (int j = i + 1; j < 47; j++) {
            int b = live[j];
            unsigned sb = s[CARD_SUIT(b)];
            s[CARD_SUIT(b)] = sb | (1u << CARD_RANK(b));
            uint32_t v = eval_masks(s[0], s[1], s[2], s[3]);
            s[CARD_SUIT(b)] = sb;
            rk[n] = v; ca[n] = (uint8_t)a; cb[n] = (uint8_t)b;
            if (v < EV_PAIR_MIN) { n0all++; n0[a]++; n0[b]++; }
            n++;
        }
    }

    /* 2) nach Handstaerke sortieren (Radixsort, 3 Durchgaenge a 11 Bit) */
    {
        int cnt[2048];
        uint16_t *src = ord, *dst = tmp;
        for (int i = 0; i < n; i++) ord[i] = (uint16_t)i;
        for (int pass = 0; pass < 3; pass++) {
            int sh = pass * 11;
            memset(cnt, 0, sizeof cnt);
            for (int i = 0; i < n; i++) cnt[(rk[src[i]] >> sh) & 2047]++;
            int sum = 0;
            for (int k = 0; k < 2048; k++) { int t = cnt[k]; cnt[k] = sum; sum += t; }
            for (int i = 0; i < n; i++) dst[cnt[(rk[src[i]] >> sh) & 2047]++] = src[i];
            uint16_t *t = src; src = dst; dst = t;
        }
        if (src != ord) memcpy(ord, src, sizeof(uint16_t) * (size_t)n);
    }

    /* 3) je Spielerhand: Siege / Splits / Niederlagen gegen die 990 kartenfremden Dealerhaende */
    int below[52] = {0}, tie[52] = {0}, m = 0;
    for (int s = 0; s < n; ) {
        int e = s + 1;
        while (e < n && rk[ord[e]] == rk[ord[s]]) e++;
        for (int k = s; k < e; k++) { tie[ca[ord[k]]]++; tie[cb[ord[k]]]++; }
        uint32_t v = rk[ord[s]];
        int self0 = v < EV_PAIR_MIN;           /* die eigene Hand zaehlt in n0all, n0[a], n0[b] mit */
        for (int k = s; k < e; k++) {
            int h = ord[k], a = ca[h], b = cb[h];
            int W = s - below[a] - below[b];
            int T = (e - s) - tie[a] - tie[b] + 1;
            int L = NDEALER - W - T;
            int N0 = n0all - n0[a] - n0[b] + self0;   /* kartenfremde High-Card-Dealerhaende */
            int bb, sl;
            uth_payoff(v, W, T, L, N0, &bb, &sl);
            hidx[m] = (uint16_t)hole_index(a, b); base[m] = bb; slope[m] = sl;
            m++;
        }
        for (int k = s; k < e; k++) {
            int a = ca[ord[k]], b = cb[ord[k]];
            below[a] += tie[a]; tie[a] = 0;
            below[b] += tie[b]; tie[b] = 0;
        }
        s = e;
    }
}

/* --------- ein Flop komplett: alle Turn/River, alle Spielerhaende --------- */
void uth_flop_values(const int flop[3], int64_t *R1, int64_t *R2, int64_t *R4, int32_t *RC)
{
    memset(R1, 0, sizeof(int64_t) * NHOLE); memset(R2, 0, sizeof(int64_t) * NHOLE);
    memset(R4, 0, sizeof(int64_t) * NHOLE); memset(RC, 0, sizeof(int32_t) * NHOLE);

    int deck[49], nd = 0;
    for (int c = 0; c < 52; c++)
        if (c != flop[0] && c != flop[1] && c != flop[2]) deck[nd++] = c;

    uint16_t hidx[NTR]; int32_t base[NTR], slope[NTR];
    for (int ti = 0; ti < 49; ti++)
        for (int ui = ti + 1; ui < 49; ui++) {
            int board[5] = {flop[0], flop[1], flop[2], deck[ti], deck[ui]};
            uth_board_values(board, hidx, base, slope);
            for (int k = 0; k < NTR; k++) {
                int hi = hidx[k];
                int call = base[k] + slope[k];
                if (call > FOLD2) { R1[hi] += call; RC[hi]++; } else R1[hi] += FOLD2;
                R2[hi] += base[k] + 2 * slope[k];
                R4[hi] += base[k] + 4 * slope[k];
            }
        }
}
