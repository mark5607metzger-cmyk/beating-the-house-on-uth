/*
 * test_eval.c - Tests fuer den Hand-Evaluator
 *
 * 1) Alle C(52,5) = 2.598.960 Fuenf-Karten-Haende: Haeufigkeit je Kategorie gegen Literaturwerte.
 * 2) Alle C(52,7) = 133.784.560 Sieben-Karten-Haende: ebenso.
 * 3) Zufaellige 7-Karten-Haende gegen einen unabhaengigen, naiven Evaluator
 *    (bestes aus allen 21 Fuenfer-Teilmengen), inklusive paarweiser Vergleichsreihenfolge.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/eval.h"

static const char *NAME[9] = {"High Card", "Paar", "Zwei Paare", "Drilling", "Strasse",
                              "Flush", "Full House", "Vierling", "Straight Flush"};

static const long long EXP5[9] = {1302540, 1098240, 123552, 54912, 10200, 5108, 3744, 624, 40};
static const long long EXP7[9] = {23294460, 58627800, 31433400, 6461620, 6180020,
                                  4047644, 3473184, 224848, 41584};

/* ---------- naiver Referenz-Evaluator fuer genau 5 Karten ---------- */
static long long naive5(const int *c)
{
    int r[5], cnt[13] = {0}, flush = 1;
    for (int i = 0; i < 5; i++) { r[i] = c[i] >> 2; cnt[r[i]]++; if ((c[i] & 3) != (c[0] & 3)) flush = 0; }
    /* Raenge sortieren nach (Anzahl, Rang) absteigend */
    for (int i = 0; i < 5; i++)
        for (int j = i + 1; j < 5; j++) {
            int a = cnt[r[i]] * 16 + r[i], b = cnt[r[j]] * 16 + r[j];
            if (b > a) { int t = r[i]; r[i] = r[j]; r[j] = t; }
        }
    int distinct = 0, maxc = 0, minr = 12, maxr = 0;
    for (int k = 0; k < 13; k++) if (cnt[k]) { distinct++; if (cnt[k] > maxc) maxc = cnt[k]; if (k < minr) minr = k; if (k > maxr) maxr = k; }
    int straight = 0, shigh = 0;
    if (distinct == 5) {
        if (maxr - minr == 4) { straight = 1; shigh = maxr; }
        else if (cnt[12] && cnt[0] && cnt[1] && cnt[2] && cnt[3]) { straight = 1; shigh = 3; }
    }
    int cat;
    if (straight && flush) cat = 8;
    else if (maxc == 4) cat = 7;
    else if (maxc == 3 && distinct == 2) cat = 6;
    else if (flush) cat = 5;
    else if (straight) cat = 4;
    else if (maxc == 3) cat = 3;
    else if (maxc == 2 && distinct == 3) cat = 2;
    else if (maxc == 2) cat = 1;
    else cat = 0;
    long long v = cat;
    if (straight) { v = v * 16 + shigh; for (int i = 0; i < 4; i++) v *= 16; }
    else for (int i = 0; i < 5; i++) v = v * 16 + r[i];
    return v;
}

static long long naive7(const int *c)
{
    long long best = -1;
    int h[5];
    for (int a = 0; a < 7; a++)
        for (int b = a + 1; b < 7; b++) {
            int k = 0;
            for (int i = 0; i < 7; i++) if (i != a && i != b) h[k++] = c[i];
            long long v = naive5(h);
            if (v > best) best = v;
        }
    return best;
}

static int check(const char *title, const long long *got, const long long *exp)
{
    int ok = 1;
    printf("%s\n", title);
    for (int k = 8; k >= 0; k--) {
        int good = got[k] == exp[k];
        if (!good) ok = 0;
        printf("  %-15s %12lld  erwartet %12lld  %s\n", NAME[k], got[k], exp[k], good ? "ok" : "FEHLER");
    }
    return ok;
}

int main(void)
{
    eval_init();
    int ok = 1;

    long long c5[9] = {0}, c7[9] = {0};
    int h[7];
    for (h[0] = 0; h[0] < 52; h[0]++)
     for (h[1] = h[0] + 1; h[1] < 52; h[1]++)
      for (h[2] = h[1] + 1; h[2] < 52; h[2]++)
       for (h[3] = h[2] + 1; h[3] < 52; h[3]++)
        for (h[4] = h[3] + 1; h[4] < 52; h[4]++)
            c5[EV_CAT(eval_cards(h, 5))]++;
    ok &= check("Test 1: alle 5-Karten-Haende", c5, EXP5);

    for (h[0] = 0; h[0] < 52; h[0]++)
     for (h[1] = h[0] + 1; h[1] < 52; h[1]++)
      for (h[2] = h[1] + 1; h[2] < 52; h[2]++)
       for (h[3] = h[2] + 1; h[3] < 52; h[3]++)
        for (h[4] = h[3] + 1; h[4] < 52; h[4]++) {
            unsigned s[4] = {0, 0, 0, 0};
            for (int i = 0; i < 5; i++) s[h[i] & 3] |= 1u << (h[i] >> 2);
            for (h[5] = h[4] + 1; h[5] < 52; h[5]++) {
                unsigned t[4] = {s[0], s[1], s[2], s[3]};
                t[h[5] & 3] |= 1u << (h[5] >> 2);
                for (h[6] = h[5] + 1; h[6] < 52; h[6]++) {
                    unsigned u[4] = {t[0], t[1], t[2], t[3]};
                    u[h[6] & 3] |= 1u << (h[6] >> 2);
                    c7[EV_CAT(eval_masks(u[0], u[1], u[2], u[3]))]++;
                }
            }
        }
    ok &= check("Test 2: alle 7-Karten-Haende", c7, EXP7);

    /* Test 3: Reihenfolge gegen naiven Evaluator */
    srand(12345);
    const int N = 300000;
    uint32_t pv = 0; long long pn = 0; int mism = 0;
    for (int n = 0; n < N; n++) {
        int deck[52];
        for (int i = 0; i < 52; i++) deck[i] = i;
        for (int i = 0; i < 7; i++) { int j = i + rand() % (52 - i); int t = deck[i]; deck[i] = deck[j]; deck[j] = t; }
        uint32_t v = eval_cards(deck, 7);
        long long nv = naive7(deck);
        if (n > 0) {
            int a = (v > pv) - (v < pv), b = (nv > pn) - (nv < pn);
            if (a != b) mism++;
        }
        pv = v; pn = nv;
    }
    printf("Test 3: %d Zufallsvergleiche gegen Referenz-Evaluator, Abweichungen: %d  %s\n",
           N - 1, mism, mism == 0 ? "ok" : "FEHLER");
    ok &= (mism == 0);

    printf("\n%s\n", ok ? "ALLE TESTS BESTANDEN" : "TESTS FEHLGESCHLAGEN");
    return ok ? 0 : 1;
}
