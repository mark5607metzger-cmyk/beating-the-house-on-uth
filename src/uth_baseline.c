/*
 * uth_baseline.c - exakte Loesung von Ultimate Texas Hold'em OHNE Zusatzinformation
 *
 * Berechnet per vollstaendiger Enumeration (kein Monte Carlo) die optimale Strategie
 * und den Erwartungswert fuer einen Spieler, der nur seine eigenen Karten kennt.
 * Dient als Validierung (Literaturwert: Hausvorteil 2,185 % der Ante) und als
 * Referenz, gegen die spaeter der Wert der Zusatzinformation gemessen wird.
 *
 * Regeln:
 *   Ante = Blind = 1 Einheit. Play-Wette genau einmal: 4x preflop, 2x am Flop
 *   oder 1x am River; sonst Fold am River (Ante + Blind verloren).
 *   Dealer qualifiziert sich mit Paar oder besser. Ohne Qualifikation: Ante = Push.
 *   Blind zahlt nur bei Sieg mit Strasse+ (1, 3:2, 3, 10, 50, 500), sonst Push bei Sieg.
 *
 * Algorithmus (rueckwaerts durch den Spielbaum):
 *   Fuer jedes Board (5 Karten) werden alle 1081 Zwei-Karten-Haende der restlichen
 *   47 Karten EINMAL bewertet und sortiert. Daraus folgt fuer jede Spielerhand per
 *   Inklusion-Exklusion, gegen wie viele der 990 moeglichen Dealerhaende sie
 *   gewinnt / teilt / verliert. Das liefert die River-Entscheidung, summiert ueber
 *   Turn+River die Flop-Entscheidung und summiert ueber Flops die Preflop-Entscheidung.
 *   Farbsymmetrie: nur 1755 der 22100 Flops werden gerechnet, gewichtet mit Bahngroesse.
 *
 * Einheiten: Alle Summen in halben Antes (wegen Flush 3:2), ganzzahlig und damit exakt.
 *
 * Der Kern (Bewerten, Sortieren, Inklusion-Exklusion, Auszahlung) liegt in uth_core.c
 * und wird auch vom Mitspieler-Solver uth_collusion.c benutzt.
 *
 * Aufruf:  ./uth_baseline [threads] [ausgabe.csv]
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <pthread.h>
#include "eval.h"
#include "uth_core.h"

typedef struct {
    int64_t raise4[NCLASS];   /* Summe EV bei 4x preflop */
    int64_t check[NCLASS];    /* Summe EV bei Check preflop, danach optimal */
    int64_t flopbet[NCLASS];  /* gewichtete Anzahl (Hand, Flop) mit 2x-Wette */
    int64_t rivercall[NCLASS];/* gewichtete Anzahl (Hand, Flop, Turn/River) mit 1x-Wette */
    int64_t riverseen[NCLASS];/* gewichtete Anzahl (Hand, Flop, Turn/River), die den River ungesetzt erreichen */
} Acc;

static Flop flops[NFLOP52];
static int  nflops;
static int  next_flop;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static int  cls_of[NHOLE];

/* --------- ein Flop komplett: Kern in uth_core.c, hier nur die Flop-Entscheidung --------- */
static void solve_flop(const Flop *f, Acc *acc)
{
    static __thread int64_t R1[NHOLE], R2[NHOLE], R4[NHOLE];
    static __thread int32_t RC[NHOLE];
    uth_flop_values(f->c, R1, R2, R4, RC);

    int deck[49], nd = 0;
    for (int c = 0; c < 52; c++)
        if (c != f->c[0] && c != f->c[1] && c != f->c[2]) deck[nd++] = c;

    /* Flop-Entscheidung je Spielerhand, gewichtet in die Startklassen */
    int64_t w = f->weight;
    for (int i = 0; i < 49; i++)
        for (int j = i + 1; j < 49; j++) {
            int hi = hole_index(deck[i], deck[j]);
            int c = cls_of[hi];
            acc->raise4[c] += w * R4[hi];
            if (R2[hi] > R1[hi]) { acc->check[c] += w * R2[hi]; acc->flopbet[c] += w; }
            else { acc->check[c] += w * R1[hi]; acc->rivercall[c] += w * RC[hi]; acc->riverseen[c] += w * NTR; }
        }
}

static void *worker(void *arg)
{
    Acc *acc = (Acc *)arg;
    for (;;) {
        pthread_mutex_lock(&lock);
        int i = next_flop++;
        if (i < nflops && i % 100 == 0) { fprintf(stderr, "\r  Flop %d / %d", i, nflops); fflush(stderr); }
        pthread_mutex_unlock(&lock);
        if (i >= nflops) break;
        solve_flop(&flops[i], acc);
    }
    return NULL;
}

int main(int argc, char **argv)
{
    int nthreads = argc > 1 ? atoi(argv[1]) : 4;
    const char *csv = argc > 2 ? argv[2] : "results/baseline_preflop.csv";
    if (nthreads < 1) nthreads = 1;
    if (nthreads > 64) nthreads = 64;

    eval_init();
    nflops = uth_build_flops(flops);
    for (int a = 0; a < 52; a++)
        for (int b = a + 1; b < 52; b++) cls_of[hole_index(a, b)] = hole_class(a, b);

    int nhands[NCLASS] = {0};
    for (int i = 0; i < NHOLE; i++) nhands[cls_of[i]]++;

    fprintf(stderr, "Kanonische Flops: %d (von 22100), Threads: %d\n", nflops, nthreads);

    pthread_t th[64];
    Acc *accs = calloc((size_t)nthreads, sizeof(Acc));
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, worker, &accs[t]);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    fprintf(stderr, "\r  fertig.                \n");

    Acc tot; memset(&tot, 0, sizeof tot);
    for (int t = 0; t < nthreads; t++)
        for (int c = 0; c < NCLASS; c++) {
            tot.raise4[c] += accs[t].raise4[c];       tot.check[c] += accs[t].check[c];
            tot.flopbet[c] += accs[t].flopbet[c];     tot.rivercall[c] += accs[t].rivercall[c];
            tot.riverseen[c] += accs[t].riverseen[c];
        }

    static const char RANKS[] = "23456789TJQKA";
    FILE *out = fopen(csv, "w");
    if (out) fprintf(out, "hand,combos,ev_4x,ev_check,decision,ev_optimal\n");

    double ev = 0, ev_nocheck = 0, p4 = 0, p2 = 0, p1 = 0, pfold = 0;
    char grid[13][13];
    for (int c = 0; c < NCLASS; c++) {
        int x = c / 13, y = c % 13, hi, lo; char type;
        if (x == y) { hi = lo = x; type = ' '; }
        else if (x > y) { hi = x; lo = y; type = 's'; }
        else { hi = y; lo = x; type = 'o'; }
        double denom = (double)nhands[c] * NFLOP * NTR * NDEALER * 2.0;   /* -> Antes */
        double e4 = (double)tot.raise4[c] / denom, ec = (double)tot.check[c] / denom;
        int raise = e4 > ec;
        double best = raise ? e4 : ec, wgt = nhands[c] / 1326.0;
        ev += wgt * best;
        ev_nocheck += wgt * ec;
        if (raise) p4 += wgt;
        else {
            double nf = (double)nhands[c] * NFLOP;
            p2 += wgt * (double)tot.flopbet[c] / nf;
            p1 += wgt * (double)tot.rivercall[c] / (nf * NTR);
            pfold += wgt * (double)(tot.riverseen[c] - tot.rivercall[c]) / (nf * NTR);
        }
        if (out) {
            if (type == ' ') fprintf(out, "%c%c,", RANKS[hi], RANKS[lo]);
            else             fprintf(out, "%c%c%c,", RANKS[hi], RANKS[lo], type);
            fprintf(out, "%d,%.6f,%.6f,%s,%.6f\n", nhands[c], e4, ec, raise ? "4x" : "check", best);
        }
    }
    if (out) fclose(out);

    /* Preflop-Raster: Zeile = hoehere Karte, suited rechts oben, offsuit links unten */
    for (int c = 0; c < NCLASS; c++) {
        double denom = (double)nhands[c] * NFLOP * NTR * NDEALER * 2.0;
        grid[c / 13][c % 13] = ((double)tot.raise4[c] / denom > (double)tot.check[c] / denom) ? '4' : '.';
    }
    printf("\nPreflop-Strategie ('4' = 4x setzen, '.' = checken)\n");
    printf("Zeile/Spalte = Raenge; oberhalb der Diagonale suited, unterhalb offsuit\n\n    ");
    for (int y = 12; y >= 0; y--) printf("%c ", RANKS[y]);
    printf("\n");
    for (int x = 12; x >= 0; x--) {
        printf("  %c ", RANKS[x]);
        for (int y = 12; y >= 0; y--) {
            int c = x * 13 + y;   /* x>y: suited (hi=x), x<y: offsuit (hi=y), x==y: Paar */
            printf("%c ", grid[c / 13][c % 13]);
        }
        printf("\n");
    }

    double avgbet = 2.0 + 4.0 * p4 + 2.0 * p2 + 1.0 * p1;
    printf("\nErgebnis (optimale Strategie, keine Zusatzinformation)\n");
    printf("  Erwartungswert je Hand:        %+.6f Antes\n", ev);
    printf("  Hausvorteil (bezogen auf Ante): %.4f %%\n", -100.0 * ev);
    printf("  Durchschnittlicher Einsatz:     %.4f Antes\n", avgbet);
    printf("  Element of Risk:                %.4f %%\n", -100.0 * ev / avgbet);
    printf("  Zum Vergleich: nie 4x preflop:  %+.6f Antes\n", ev_nocheck);
    printf("\nHaeufigkeiten\n");
    printf("  4x preflop: %6.2f %%\n  2x Flop:    %6.2f %%\n  1x River:   %6.2f %%\n  Fold:       %6.2f %%\n",
           100 * p4, 100 * p2, 100 * p1, 100 * pfold);
    printf("\nPreflop-Tabelle gespeichert in %s\n", csv);
    free(accs);
    return 0;
}
