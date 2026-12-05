/*
 * uth_collusion.c - Ultimate Texas Hold'em MIT offenen Mitspielerkarten (Phase 3)
 *
 * Informationsmodell: n Spieler am Tisch, alle sehen alle 2n Spielerkarten. Der Dealer
 * und das Board kommen aus den restlichen D = 52 - 2n Karten.
 *
 * Vorgehen: Die 2n Spielerkarten werden zufaellig gezogen (Monte Carlo nur hier).
 * Fuer jede Verteilung wird der Rest exakt enumeriert:
 *   - Jedes der C(D,5) Boards wird EINMAL besucht. Auf dem Board werden die C(D-5,2)
 *     Dealerhaende aus lebenden Karten bewertet; je Spieler folgt daraus durch einfaches
 *     Zaehlen Sieg / Split / Niederlage (keine Dealerhand enthaelt eine Spielerkarte).
 *   - Jedes Board gehoert zu 10 Flops (jede 3er-Teilmenge); die River-Werte werden
 *     in Akkumulatoren je (Spieler, Flop) gestreut. Daraus folgen Flop- und Preflop-
 *     Entscheidung.
 *   - Die ENTSCHEIDUNGEN der Basisstrategie haengen nicht von den toten Karten ab und
 *     werden beim Start einmal mit dem Phase-2-Kern (uth_core.c) auf dem vollen Deck
 *     gebaut: River fuer alle C(52,5) Boards x 1326 Haende (Bit-Tabelle, 431 MB),
 *     Flop fuer alle 22100 Flops x 1326 Haende, Preflop aus den 169 Klassenwerten.
 *     Abgerechnet wird immer gegen die wahren (lebenden) Dealerhaende.
 *
 * Varianzreduktion: gemessen wird der Gewinn durch Information je Verteilung,
 *     Gewinn = EV(optimal mit Information) - EV(Basisstrategie auf derselben Verteilung),
 * der nie negativ ist. Dann gilt EV(n) = EV_Basis (exakt bekannt) + Mittelwert des Gewinns.
 *
 * Zerlegung des Gewinns ueber Hybridstrategien (jede Stufe >= 0, Summe = Gewinn):
 *   River:   Basis preflop + Flop, informiert am River          minus  Basis
 *   Flop:    Basis preflop, informiert ab Flop                  minus  vorige Stufe
 *   Preflop: voll informiert                                    minus  vorige Stufe
 *
 * Keine Farbsymmetrie innerhalb einer Verteilung: tote Karten brechen sie.
 * Einheiten: halbe Antes mal Nenner, ganzzahlig; Gleitkomma erst bei der Ausgabe.
 *
 * Aufruf:
 *   ./uth_collusion test [quick|full] [threads]     Pflichttest n = 1 gegen Phase 2 (exakt)
 *   ./uth_collusion check <n> [seed] [stichproben]  eine Verteilung gegen naive Enumeration
 *   ./uth_collusion run <n> <anzahl | =ziel> [threads] [seed] [csv]
 *       anzahl: so viele weitere Verteilungen rechnen;  =ziel: auffuellen, bis ziel vorhanden sind.
 *       Die Verteilung Nummer k haengt nur von (seed, n, k) ab. Bereits in der CSV vorhandene
 *       Nummern werden uebersprungen, ein abgebrochener Lauf laesst sich also einfach fortsetzen.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>
#include <pthread.h>
#include "eval.h"
#include "uth_core.h"

#define MAXN  22               /* 2n <= 44: es bleiben mindestens 5 Board- und 3 Dealerkarten */
#define FROW  166              /* Bytes je Flop in der Bit-Tabelle (1326 Bits) */

static int C2[53], C3[53], C4[53], C5[53];
static const char RANKS[] = "23456789TJQKA";
static const char SUITS[] = "cdhs";

static double now_sec(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + 1e-9 * (double)ts.tv_nsec;
}

/* ===================== Basisstrategie (volles Deck, Phase-2-Kern) ===================== */

typedef struct {
    int64_t  raise4[NCLASS], check[NCLASS];   /* Klassensummen wie in uth_baseline.c */
    int      nhands[NCLASS];
    uint8_t  pre4[NCLASS];                    /* 1 = Basisstrategie setzt 4x preflop */
    uint8_t *flopbet;                         /* Bit [Flop52][Hand] = 1: Basisstrategie setzt 2x am Flop */
    uint8_t *rivercall;                       /* Bit [Board52][Hand] = 1: Basisstrategie setzt 1x am River */
    double   ev;                              /* EV der Basisstrategie je Hand in Antes (exakt gerechnet) */
} Basis;

typedef struct { int64_t raise4[NCLASS], check[NCLASS]; } BasisAcc;

static Basis           basis;
static Flop            canon[NFLOP52];
static int             ncanon, next_canon, next_pair;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

#define NBOARD52 2598960        /* C(52,5) */
static inline int flop52_index(int a, int b, int c) { return C3[c] + C2[b] + a; }   /* a < b < c */
static inline int board52_index(int a, int b, int c, int d, int e)                  /* a < b < c < d < e */
{
    return C5[e] + C4[d] + C3[c] + C2[b] + a;
}

static inline int basis_flopbet(int fidx, int hidx)
{
    return (basis.flopbet[(size_t)fidx * FROW + (hidx >> 3)] >> (hidx & 7)) & 1;
}

static void *basis_worker(void *arg)
{
    BasisAcc *acc = (BasisAcc *)arg;
    int64_t *R1 = malloc(sizeof(int64_t) * NHOLE), *R2 = malloc(sizeof(int64_t) * NHOLE),
            *R4 = malloc(sizeof(int64_t) * NHOLE);
    int32_t *RC = malloc(sizeof(int32_t) * NHOLE);
    for (;;) {
        pthread_mutex_lock(&lock);
        int i = next_canon++;
        pthread_mutex_unlock(&lock);
        if (i >= ncanon) break;
        const Flop *f = &canon[i];
        uth_flop_values(f->c, R1, R2, R4, RC);

        int deck[49], nd = 0;
        for (int c = 0; c < 52; c++)
            if (c != f->c[0] && c != f->c[1] && c != f->c[2]) deck[nd++] = c;

        /* Klassensummen fuer die Preflop-Entscheidung (wie Phase 2) */
        int64_t w = f->weight;
        for (int a = 0; a < 49; a++)
            for (int b = a + 1; b < 49; b++) {
                int hi = hole_index(deck[a], deck[b]);
                int c = hole_class(deck[a], deck[b]);
                acc->raise4[c] += w * R4[hi];
                acc->check[c]  += w * (R2[hi] > R1[hi] ? R2[hi] : R1[hi]);
            }

        /* Flop-Entscheidung auf die ganze Bahn des Flops uebertragen. Jeder Flop liegt in
           genau einer Bahn, also schreibt nur dieser Thread in die betroffenen Zeilen. */
        for (int p = 0; p < 24; p++) {
            const int *P = UTH_PERM[p];
            int x = (f->c[0] & ~3) | P[f->c[0] & 3], y = (f->c[1] & ~3) | P[f->c[1] & 3],
                z = (f->c[2] & ~3) | P[f->c[2] & 3], t;
            if (x > y) { t = x; x = y; y = t; }
            if (y > z) { t = y; y = z; z = t; }
            if (x > y) { t = x; x = y; y = t; }
            uint8_t *row = basis.flopbet + (size_t)flop52_index(x, y, z) * FROW;
            for (int a = 0; a < 49; a++)
                for (int b = a + 1; b < 49; b++) {
                    if (R2[hole_index(deck[a], deck[b])] <= R1[hole_index(deck[a], deck[b])]) continue;
                    int u = (deck[a] & ~3) | P[deck[a] & 3], v = (deck[b] & ~3) | P[deck[b] & 3];
                    int h = u < v ? hole_index(u, v) : hole_index(v, u);
                    row[h >> 3] |= (uint8_t)(1u << (h & 7));
                }
        }
    }
    free(R1); free(R2); free(R4); free(RC);
    return NULL;
}

/* River-Entscheidung der Basisstrategie fuer alle Boards; Arbeitspaket = die zwei hoechsten Karten */
static void *river_worker(void *arg)
{
    (void)arg;
    uint16_t hidx[NTR]; int32_t base[NTR], slope[NTR];
    for (;;) {
        pthread_mutex_lock(&lock);
        int i = next_pair++;
        pthread_mutex_unlock(&lock);
        if (i >= NHOLE) break;
        int e = 1;
        while (C2[e + 1] <= i) e++;
        int d = i - C2[e];                                /* d < e, i == hole_index(d, e) */
        for (int c = 2; c < d; c++)
            for (int b = 1; b < c; b++)
                for (int a = 0; a < b; a++) {
                    int board[5] = {a, b, c, d, e};
                    uth_board_values(board, hidx, base, slope);
                    uint8_t *row = basis.rivercall + (size_t)board52_index(a, b, c, d, e) * FROW;
                    for (int k = 0; k < NTR; k++)
                        if (base[k] + slope[k] > FOLD2) row[hidx[k] >> 3] |= (uint8_t)(1u << (hidx[k] & 7));
                }
    }
    return NULL;
}

static void basis_build(int nthreads)
{
    double t0 = now_sec();
    ncanon = uth_build_flops(canon);
    next_canon = 0;
    basis.flopbet = calloc((size_t)NFLOP52 * FROW, 1);
    memset(basis.nhands, 0, sizeof basis.nhands);
    for (int a = 0; a < 52; a++)
        for (int b = a + 1; b < 52; b++) basis.nhands[hole_class(a, b)]++;

    pthread_t th[64];
    BasisAcc *accs = calloc((size_t)nthreads, sizeof(BasisAcc));
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, basis_worker, &accs[t]);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);

    basis.rivercall = calloc((size_t)NBOARD52 * FROW, 1);
    if (!basis.rivercall) { fprintf(stderr, "Zu wenig Speicher fuer die River-Tabelle (431 MB)\n"); exit(1); }
    next_pair = 0;
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, river_worker, NULL);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);

    memset(basis.raise4, 0, sizeof basis.raise4);
    memset(basis.check, 0, sizeof basis.check);
    for (int t = 0; t < nthreads; t++)
        for (int c = 0; c < NCLASS; c++) { basis.raise4[c] += accs[t].raise4[c]; basis.check[c] += accs[t].check[c]; }
    free(accs);

    /* Summe der besten Klassenwerte; Nenner je Hand ist fuer alle Klassen gleich */
    int64_t total = 0;
    for (int c = 0; c < NCLASS; c++) {
        basis.pre4[c] = basis.raise4[c] > basis.check[c];
        total += basis.pre4[c] ? basis.raise4[c] : basis.check[c];
    }
    basis.ev = (double)total / ((double)NHOLE * NFLOP * NTR * NDEALER * 2.0);
    fprintf(stderr, "Basistabellen: Flop (%d kanonische Flops) und River (%d Boards), EV Basisstrategie %+.6f Antes (%.1f s)\n",
            ncanon, NBOARD52, basis.ev, now_sec() - t0);
}

/* ===================== eine Verteilung exakt loesen ===================== */

typedef struct { int64_t a1, a2, b1; } FlopAcc;
/*  je (Spieler, Flop), summiert ueber Turn/River aus lebenden Karten:
 *    a1 = Check am Flop, River informiert optimal
 *    a2 = 2x am Flop
 *    b1 = Check am Flop, River nach Basisstrategie                          */

typedef struct {
    int      n;
    uint64_t seed, id;              /* Startwert und laufende Nummer der Verteilung */
    int      cards[2 * MAXN];       /* Spieler p haelt cards[2p], cards[2p+1] */
    int64_t  denom;                 /* C(D,3) * C(D-3,2) * C(D-5,2) * 2  ->  Antes */
    int64_t  nflops, nboards;
    /* je Spieler, in halben Antes mal Nenner */
    int64_t  t4[MAXN];              /* 4x preflop */
    int64_t  chk_bas[MAXN];         /* Check, danach Basisstrategie */
    int64_t  chk_riv[MAXN];         /* Check, Flop nach Basis, River informiert */
    int64_t  chk_inf[MAXN];         /* Check, danach informiert optimal */
    int64_t  ev_bas[MAXN], ev_riv[MAXN], ev_flop[MAXN], ev_inf[MAXN];
    int      pre_bas[MAXN], pre_inf[MAXN];
    int64_t  flop_dev[MAXN];        /* Flops mit abweichender Entscheidung (ohne Ruecksicht auf Preflop) */
    int64_t  river_dev[MAXN];       /* Boards mit abweichender River-Entscheidung */
    double   seconds;
} Deal;

static inline void count_lt_eq(const uint32_t *x, int n, uint32_t v, int *lt, int *eq)
{
    int a = 0, b = 0;
    for (int i = 0; i < n; i++) { a += x[i] < v; b += x[i] == v; }
    *lt += a; *eq += b;
}

static void solve_deal(Deal *d, FlopAcc *acc)
{
    const int n = d->n, D = 52 - 2 * n, L = D - 5, NL = C2[L], nf = C3[D];
    const int fold = -4 * NL;                      /* Fold gegen die lebenden Dealerhaende */
    double t0 = now_sec();

    int live[52], nd = 0;
    char dead[52] = {0};
    for (int i = 0; i < 2 * n; i++) dead[d->cards[i]] = 1;
    for (int c = 0; c < 52; c++) if (!dead[c]) live[nd++] = c;

    memset(acc, 0, sizeof(FlopAcc) * (size_t)n * (size_t)nf);
    int64_t s4[MAXN] = {0}, rdev[MAXN] = {0};

    /* je Spieler: Farbe und Rangbit der eigenen Karten, Index der Hand */
    int psu[2 * MAXN], hidx[MAXN];
    unsigned pbit[2 * MAXN];
    for (int i = 0; i < 2 * n; i++) { psu[i] = CARD_SUIT(d->cards[i]); pbit[i] = 1u << CARD_RANK(d->cards[i]); }
    for (int pl = 0; pl < n; pl++) {
        int ha = d->cards[2 * pl], hb = d->cards[2 * pl + 1];
        hidx[pl] = ha < hb ? hole_index(ha, hb) : hole_index(hb, ha);
    }

    int oc[45];                  /* lebende Karten ausserhalb des Boards */
    uint32_t rk[NDEALER];        /* Werte der NL Dealerhaende aus lebenden Karten */

    int p[5];
    for (p[4] = 4; p[4] < D; p[4]++)
    for (p[3] = 3; p[3] < p[4]; p[3]++)
    for (p[2] = 2; p[2] < p[3]; p[2]++)
    for (p[1] = 1; p[1] < p[2]; p[1]++)
    for (p[0] = 0; p[0] < p[1]; p[0]++) {
        unsigned bs[4] = {0, 0, 0, 0};
        for (int i = 0; i < 5; i++) bs[CARD_SUIT(live[p[i]])] |= 1u << CARD_RANK(live[p[i]]);
        {
            int k = 0, q = 0;
            for (int i = 0; i < D; i++) {
                if (q < 5 && i == p[q]) { q++; continue; }
                oc[k++] = live[i];
            }
        }

        /* 1) alle Dealerhaende aus lebenden Karten auf diesem Board bewerten */
        int n0live = 0, k = 0;           /* n0live: Dealerhaende ohne Qualifikation */
        for (int j = 1; j < L; j++) {
            int b = oc[j];
            unsigned s[4] = {bs[0], bs[1], bs[2], bs[3]};
            s[CARD_SUIT(b)] |= 1u << CARD_RANK(b);
            for (int i = 0; i < j; i++) {
                int a = oc[i];
                unsigned sa = s[CARD_SUIT(a)];
                s[CARD_SUIT(a)] = sa | (1u << CARD_RANK(a));
                uint32_t v = eval_masks(s[0], s[1], s[2], s[3]);
                s[CARD_SUIT(a)] = sa;
                rk[k++] = v;
                n0live += v < EV_PAIR_MIN;
            }
        }

        /* die 10 Flops, zu denen dieses Board gehoert */
        int fi[10], nfi = 0;
        for (int z = 2; z < 5; z++)
            for (int y = 1; y < z; y++)
                for (int x = 0; x < y; x++) fi[nfi++] = C3[p[z]] + C2[p[y]] + p[x];

        /* River-Entscheidungen der Basisstrategie auf diesem Board (live ist aufsteigend sortiert) */
        const uint8_t *row = basis.rivercall +
            (size_t)board52_index(live[p[0]], live[p[1]], live[p[2]], live[p[3]], live[p[4]]) * FROW;

        /* 2) je Spieler: zaehlen, Auszahlung, Streuen in die Flops */
        for (int pl = 0; pl < n; pl++) {
            unsigned s[4] = {bs[0], bs[1], bs[2], bs[3]};
            s[psu[2 * pl]] |= pbit[2 * pl]; s[psu[2 * pl + 1]] |= pbit[2 * pl + 1];
            uint32_t v = eval_masks(s[0], s[1], s[2], s[3]);
            int lt = 0, eq = 0;
            count_lt_eq(rk, NL, v, &lt, &eq);          /* keine Dealerhand enthaelt eine Spielerkarte */
            int bi, si;
            uth_payoff(v, lt, eq, NL - lt - eq, n0live, &bi, &si);
            int basecall = (row[hidx[pl] >> 3] >> (hidx[pl] & 7)) & 1;
            int call = bi + si, infcall = call > fold;
            int rinf = infcall ? call : fold;
            int rbas = basecall ? call : fold;
            int ev2 = bi + 2 * si;
            s4[pl] += bi + 4 * si;
            rdev[pl] += infcall != basecall;

            FlopAcc *A = acc + (size_t)pl * (size_t)nf;
            for (int q = 0; q < 10; q++) {
                FlopAcc *e = &A[fi[q]];
                e->a1 += rinf; e->a2 += ev2; e->b1 += rbas;
            }
        }
    }

    /* 3) Flop- und Preflop-Entscheidung je Spieler */
    d->nflops = nf; d->nboards = C5[D];
    d->denom = (int64_t)nf * C2[D - 3] * NL * 2;
    for (int pl = 0; pl < n; pl++) {
        int ha = d->cards[2 * pl], hb = d->cards[2 * pl + 1];
        const FlopAcc *A = acc + (size_t)pl * (size_t)nf;
        int64_t cinf = 0, criv = 0, cbas = 0, fdev = 0;
        int f = 0;
        for (int z = 2; z < D; z++)
            for (int y = 1; y < z; y++)
                for (int x = 0; x < y; x++, f++) {       /* f == C3[z] + C2[y] + x */
                    int bbet = basis_flopbet(flop52_index(live[x], live[y], live[z]), hidx[pl]);
                    int ibet = A[f].a2 > A[f].a1;
                    cinf += ibet ? A[f].a2 : A[f].a1;
                    criv += bbet ? A[f].a2 : A[f].a1;
                    cbas += bbet ? A[f].a2 : A[f].b1;
                    fdev += ibet != bbet;
                }
        int64_t t4 = 10 * s4[pl];                         /* jedes Board zaehlt in 10 Flops */
        int pre_bas = basis.pre4[hole_class(ha, hb)];
        int pre_inf = t4 > cinf;
        d->t4[pl] = t4; d->chk_bas[pl] = cbas; d->chk_riv[pl] = criv; d->chk_inf[pl] = cinf;
        d->pre_bas[pl] = pre_bas; d->pre_inf[pl] = pre_inf;
        d->ev_bas[pl]  = pre_bas ? t4 : cbas;
        d->ev_riv[pl]  = pre_bas ? t4 : criv;
        d->ev_flop[pl] = pre_bas ? t4 : cinf;
        d->ev_inf[pl]  = pre_inf ? t4 : cinf;
        d->flop_dev[pl] = fdev; d->river_dev[pl] = rdev[pl];
    }
    d->seconds = now_sec() - t0;
}

/* ===================== Zufall: Verteilung k zu (seed, n) ===================== */

static uint64_t mix64(uint64_t z)
{
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static uint64_t rng_next(uint64_t *s) { return mix64(*s += 0x9E3779B97F4A7C15ULL); }   /* splitmix64 */
static int rng_below(uint64_t *s, int m)
{
    uint64_t lim = UINT64_MAX - UINT64_MAX % (uint64_t)m, r;
    do r = rng_next(s); while (r >= lim);
    return (int)(r % (uint64_t)m);
}

/* Verteilung haengt nur von (seed, n, k) ab: unabhaengig von Threadzahl, fortsetzbar */
static void deal_cards(uint64_t seed, int n, uint64_t k, int *cards)
{
    uint64_t s = mix64(seed + 0x9E3779B97F4A7C15ULL * (uint64_t)(n + 1));
    s = mix64(s + 0x9E3779B97F4A7C15ULL * (k + 1));
    int deck[52];
    for (int i = 0; i < 52; i++) deck[i] = i;
    for (int i = 0; i < 2 * n; i++) {
        int j = i + rng_below(&s, 52 - i);
        int t = deck[i]; deck[i] = deck[j]; deck[j] = t;
        cards[i] = deck[i];
    }
}

/* ===================== Arbeitspool ueber Verteilungen ===================== */

typedef struct {
    Deal *deals; int ndeals, next, done;
    void (*report)(const Deal *d, void *ctx); void *ctx;
} Pool;

static void *deal_worker(void *arg)
{
    Pool *pool = (Pool *)arg;
    FlopAcc *acc = NULL; size_t cap = 0;
    for (;;) {
        pthread_mutex_lock(&lock);
        int i = pool->next++;
        pthread_mutex_unlock(&lock);
        if (i >= pool->ndeals) break;
        Deal *d = &pool->deals[i];
        size_t need = (size_t)d->n * (size_t)C3[52 - 2 * d->n];
        if (need > cap) { free(acc); acc = malloc(sizeof(FlopAcc) * need); cap = need; }
        solve_deal(d, acc);
        pthread_mutex_lock(&lock);
        pool->done++;
        if (pool->report) pool->report(d, pool->ctx);
        fprintf(stderr, "\r  %d / %d Verteilungen", pool->done, pool->ndeals); fflush(stderr);
        pthread_mutex_unlock(&lock);
    }
    free(acc);
    return NULL;
}

static void run_pool(Deal *deals, int ndeals, int nthreads, void (*report)(const Deal *, void *), void *ctx)
{
    Pool pool = {deals, ndeals, 0, 0, report, ctx};
    pthread_t th[64];
    if (nthreads > ndeals) nthreads = ndeals;
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, deal_worker, &pool);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    fprintf(stderr, "\r                                   \r");
}

/* ===================== Modus test: n = 1 gegen Phase 2 ===================== */

static int cmd_test(int full, int nthreads)
{
    int list[NCLASS], m = 0;
    if (full) for (int c = 0; c < NCLASS; c++) list[m++] = c;
    else      for (int i = 0; i < 13; i++) list[m++] = (i * 37) % NCLASS;

    Deal *deals = calloc((size_t)m, sizeof(Deal));
    for (int i = 0; i < m; i++) {
        int c = list[i], x = c / 13, y = c % 13;
        /* Vertreter der Klasse mit wechselnden Farben, damit auch die Farbuebertragung
           der Flop-Tabelle geprueft wird */
        int s1 = c & 3, s2 = (s1 + 1 + (c / 4) % 3) & 3, a, b;
        if (x == y)     { a = 4 * x + s1; b = 4 * x + s2; }       /* Paar */
        else if (x > y) { a = 4 * x + s1; b = 4 * y + s1; }       /* suited */
        else            { a = 4 * y + s1; b = 4 * x + s2; }       /* offsuit */
        deals[i].n = 1; deals[i].id = (uint64_t)c;
        deals[i].cards[0] = a; deals[i].cards[1] = b;
    }
    printf("Pflichttest n = 1: %d Startklassen, je eine Hand, exakter Vergleich mit Phase 2\n", m);
    double t0 = now_sec();
    run_pool(deals, m, nthreads, NULL, NULL);

    int fails = 0;
    int64_t total = 0;
    double cpu = 0;
    for (int i = 0; i < m; i++) {
        const Deal *d = &deals[i];
        int c = list[i], bad = 0;
        cpu += d->seconds;
        if (hole_class(d->cards[0], d->cards[1]) != c) bad |= 1;
        if (d->denom != (int64_t)NFLOP * NTR * NDEALER * 2) bad |= 2;
        if (d->t4[0] * basis.nhands[c] != basis.raise4[c]) bad |= 4;          /* 4x-Wert exakt */
        if (d->chk_bas[0] * basis.nhands[c] != basis.check[c]) bad |= 8;      /* Check-Wert exakt */
        if (d->ev_inf[0] != d->ev_bas[0] || d->ev_riv[0] != d->ev_bas[0] || d->ev_flop[0] != d->ev_bas[0])
            bad |= 16;                                                         /* Gewinn exakt null */
        if (d->pre_inf[0] != d->pre_bas[0] || d->flop_dev[0] || d->river_dev[0]) bad |= 32;
        if (bad) {
            fails++;
            printf("  FEHLER Klasse %3d (%c%c %c%c): Code %d, 4x %lld vs %lld, Check %lld vs %lld, Gewinn %lld\n",
                   c, RANKS[CARD_RANK(d->cards[0])], SUITS[CARD_SUIT(d->cards[0])],
                   RANKS[CARD_RANK(d->cards[1])], SUITS[CARD_SUIT(d->cards[1])], bad,
                   (long long)(d->t4[0] * basis.nhands[c]), (long long)basis.raise4[c],
                   (long long)(d->chk_bas[0] * basis.nhands[c]), (long long)basis.check[c],
                   (long long)(d->ev_inf[0] - d->ev_bas[0]));
        }
        total += d->ev_inf[0] * basis.nhands[c];
    }
    printf("  4x- und Check-Werte identisch mit Phase 2, Gewinn exakt null: %d von %d Klassen\n", m - fails, m);
    if (full) {
        double ev = (double)total / ((double)NHOLE * (double)deals[0].denom);
        printf("  EV(n = 1) ueber alle 1326 Starthaende: %+.6f Antes (Soll -0.021850)\n", ev);
        if (fabs(ev + 0.021850) > 5e-7) { fails++; printf("  FEHLER: EV weicht ab\n"); }
    }
    printf("  Laufzeit %.1f s, im Mittel %.1f s je Verteilung und Kern\n", now_sec() - t0, cpu / m);
    printf(fails ? "TEST FEHLGESCHLAGEN\n" : "TEST BESTANDEN\n");
    free(deals);
    return fails != 0;
}

/* ===================== Modus check: naive Enumeration einer Verteilung ===================== */

/* Abrechnung einer einzelnen Paarung in halben Antes, Play-Wette p Antes (direkt nach den Regeln) */
static int settle2(uint32_t pv, uint32_t dv, int p)
{
    if (pv == dv) return 0;                               /* Gleichstand: alles Push */
    int ante = dv >= EV_PAIR_MIN ? 2 : 0;                 /* Ante spielt nur, wenn der Dealer sich qualifiziert */
    if (pv > dv) return 2 * p + ante + uth_blind2(pv);
    return -2 * p - ante - 2;
}

static int cmd_check(int n, uint64_t seed, int nsamples)
{
    Deal d; memset(&d, 0, sizeof d);
    d.n = n; d.id = 0;
    deal_cards(seed, n, 0, d.cards);
    const int D = 52 - 2 * n, nf = C3[D], nb = C5[D];
    FlopAcc *acc = malloc(sizeof(FlopAcc) * (size_t)n * (size_t)nf);
    solve_deal(&d, acc);
    free(acc);
    printf("Pruefung n = %d, seed %llu: schneller Solver %.1f s, jetzt naive Enumeration ...\n",
           n, (unsigned long long)seed, d.seconds);

    int live[52], nd = 0;
    char dead[52] = {0};
    for (int i = 0; i < 2 * n; i++) dead[d.cards[i]] = 1;
    for (int c = 0; c < 52; c++) if (!dead[c]) live[nd++] = c;
    const int NL = C2[D - 5], fold = -4 * NL;

    /* je (Spieler, Board): Summen gegen alle lebenden Dealerhaende, Paarung fuer Paarung */
    int32_t *c1 = malloc(sizeof(int32_t) * (size_t)n * (size_t)nb), *c2 = malloc(sizeof(int32_t) * (size_t)n * (size_t)nb),
            *c4 = malloc(sizeof(int32_t) * (size_t)n * (size_t)nb);
    uint8_t *bc = malloc((size_t)n * (size_t)nb);
    static uint32_t M[52][52];
    double t0 = now_sec();
    int p[5];
    for (p[4] = 4; p[4] < D; p[4]++)
    for (p[3] = 3; p[3] < p[4]; p[3]++)
    for (p[2] = 2; p[2] < p[3]; p[2]++)
    for (p[1] = 1; p[1] < p[2]; p[1]++)
    for (p[0] = 0; p[0] < p[1]; p[0]++) {
        int bidx = C5[p[4]] + C4[p[3]] + C3[p[2]] + C2[p[1]] + p[0];
        int c7[7]; char onb[52] = {0};
        for (int i = 0; i < 5; i++) { c7[i] = live[p[i]]; onb[c7[i]] = 1; }
        for (int a = 0; a < 52; a++) {
            if (onb[a]) continue;
            for (int b = a + 1; b < 52; b++) {
                if (onb[b]) continue;
                c7[5] = a; c7[6] = b;
                M[a][b] = M[b][a] = eval_cards(c7, 7);
            }
        }
        for (int pl = 0; pl < n; pl++) {
            int h1 = d.cards[2 * pl], h2 = d.cards[2 * pl + 1];
            uint32_t pv = M[h1][h2];
            int s1 = 0, s2 = 0, s4 = 0, b1 = 0, cnt = 0, cntb = 0;
            for (int a = 0; a < 52; a++) {
                if (onb[a] || a == h1 || a == h2) continue;
                for (int b = a + 1; b < 52; b++) {
                    if (onb[b] || b == h1 || b == h2) continue;
                    uint32_t dv = M[a][b];
                    b1 += settle2(pv, dv, 1); cntb++;           /* Sicht der Basisstrategie */
                    if (!dead[a] && !dead[b]) {                 /* wahre Dealerhaende */
                        s1 += settle2(pv, dv, 1); s2 += settle2(pv, dv, 2); s4 += settle2(pv, dv, 4); cnt++;
                    }
                }
            }
            if (cnt != NL || cntb != NDEALER) { printf("FEHLER: Zaehlung %d %d\n", cnt, cntb); return 1; }
            size_t o = (size_t)pl * (size_t)nb + (size_t)bidx;
            c1[o] = s1; c2[o] = s2; c4[o] = s4; bc[o] = b1 > FOLD2;
        }
    }

    /* Rueckwaerts: Flop zuerst, dann Turn/River nachschlagen */
    int fails = 0;
    for (int pl = 0; pl < n; pl++) {
        int ha = d.cards[2 * pl], hb = d.cards[2 * pl + 1];
        if (ha > hb) { int t = ha; ha = hb; hb = t; }
        int hidx = hole_index(ha, hb);
        int64_t t4 = 0, cinf = 0, criv = 0, cbas = 0;
        for (int z = 2; z < D; z++) for (int y = 1; y < z; y++) for (int x = 0; x < y; x++) {
            int64_t A1 = 0, A2 = 0, B1 = 0;
            for (int v = 1; v < D; v++) {
                if (v == x || v == y || v == z) continue;
                for (int u = 0; u < v; u++) {
                    if (u == x || u == y || u == z) continue;
                    int q[5] = {x, y, z, u, v};
                    for (int i = 1; i < 5; i++) { int t = q[i], j = i; while (j > 0 && q[j - 1] > t) { q[j] = q[j - 1]; j--; } q[j] = t; }
                    size_t o = (size_t)pl * (size_t)nb + (size_t)(C5[q[4]] + C4[q[3]] + C3[q[2]] + C2[q[1]] + q[0]);
                    A1 += c1[o] > fold ? c1[o] : fold;
                    A2 += c2[o];
                    B1 += bc[o] ? c1[o] : fold;
                    t4 += c4[o];
                }
            }
            int bbet = basis_flopbet(flop52_index(live[x], live[y], live[z]), hidx);
            cinf += A2 > A1 ? A2 : A1;
            criv += bbet ? A2 : A1;
            cbas += bbet ? A2 : B1;
        }
        int pre_bas = basis.pre4[hole_class(ha, hb)];
        int64_t e_bas = pre_bas ? t4 : cbas, e_riv = pre_bas ? t4 : criv, e_flop = pre_bas ? t4 : cinf,
                e_inf = t4 > cinf ? t4 : cinf;
        int ok = t4 == d.t4[pl] && cbas == d.chk_bas[pl] && criv == d.chk_riv[pl] && cinf == d.chk_inf[pl] &&
                 e_bas == d.ev_bas[pl] && e_riv == d.ev_riv[pl] && e_flop == d.ev_flop[pl] && e_inf == d.ev_inf[pl];
        int mono = d.ev_bas[pl] <= d.ev_riv[pl] && d.ev_riv[pl] <= d.ev_flop[pl] && d.ev_flop[pl] <= d.ev_inf[pl];
        if (!ok || !mono) fails++;
        printf("  Spieler %2d %c%c %c%c: Basis %+.6f  informiert %+.6f  Gewinn %.6f  %s\n", pl + 1,
               RANKS[CARD_RANK(d.cards[2 * pl])], SUITS[CARD_SUIT(d.cards[2 * pl])],
               RANKS[CARD_RANK(d.cards[2 * pl + 1])], SUITS[CARD_SUIT(d.cards[2 * pl + 1])],
               (double)d.ev_bas[pl] / (double)d.denom, (double)d.ev_inf[pl] / (double)d.denom,
               (double)(d.ev_inf[pl] - d.ev_bas[pl]) / (double)d.denom,
               !ok ? "FEHLER: weicht von naiver Enumeration ab" : !mono ? "FEHLER: Stufen nicht monoton" : "ok");
    }
    printf("  naive Enumeration: %.1f s\n", now_sec() - t0);
    free(c1); free(c2); free(c4); free(bc);

    /* Stichprobe der Flop-Tabelle: Basisentscheidung direkt auf dem vollen Deck nachrechnen */
    uint64_t s = mix64(seed ^ 0xC0FFEEULL);
    int tabfail = 0;
    for (int it = 0; it < nsamples; it++) {
        int pl = rng_below(&s, n), f[3];
        int h1 = d.cards[2 * pl], h2 = d.cards[2 * pl + 1];
        for (;;) {                                            /* zufaelliger Flop aus lebenden Karten */
            f[0] = live[rng_below(&s, D)]; f[1] = live[rng_below(&s, D)]; f[2] = live[rng_below(&s, D)];
            if (f[0] < f[1] && f[1] < f[2]) break;
        }
        char used[52] = {0};
        used[h1] = used[h2] = used[f[0]] = used[f[1]] = used[f[2]] = 1;
        int64_t r1 = 0, r2 = 0;
        for (int t = 0; t < 52; t++) {
            if (used[t]) continue;
            for (int r = t + 1; r < 52; r++) {
                if (used[r]) continue;
                int c7[7] = {f[0], f[1], f[2], t, r, h1, h2};
                uint32_t pv = eval_cards(c7, 7);
                int e1 = 0, e2 = 0;
                for (int a = 0; a < 52; a++) {
                    if (used[a] || a == t || a == r) continue;
                    for (int b = a + 1; b < 52; b++) {
                        if (used[b] || b == t || b == r) continue;
                        c7[5] = a; c7[6] = b;
                        uint32_t dv = eval_cards(c7, 7);
                        e1 += settle2(pv, dv, 1); e2 += settle2(pv, dv, 2);
                    }
                }
                r1 += e1 > FOLD2 ? e1 : FOLD2; r2 += e2;
            }
        }
        int ha = h1 < h2 ? h1 : h2, hb = h1 < h2 ? h2 : h1;
        if ((r2 > r1) != basis_flopbet(flop52_index(f[0], f[1], f[2]), hole_index(ha, hb))) tabfail++;
    }
    printf("  Flop-Tabelle der Basisstrategie: %d von %d Stichproben stimmen mit direkter Rechnung\n",
           nsamples - tabfail, nsamples);
    fails += tabfail;
    printf(fails ? "PRUEFUNG FEHLGESCHLAGEN\n" : "PRUEFUNG BESTANDEN\n");
    return fails != 0;
}

/* ===================== Modus run: Monte Carlo ueber Verteilungen ===================== */

/* Ausgabe je Spielerhand. Erweitertes Format (Phase 4): zusaetzlich die vier Preflop-Werte
   ev_4x, ev_check_base (Check, danach Basisstrategie), ev_check_river (Check, Flop nach Basis,
   River informiert), ev_check_inf (Check, danach informiert optimal). Dateien im alten
   Phase-3-Format werden im alten Format fortgeschrieben. */
#define CSV_HEAD "n,seed,deal,seat,hand,pre_base,pre_inf,ev_base,ev_inf,gain,gain_river,gain_flop,gain_preflop,flop_dev,river_dev"
#define CSV_EXT  ",ev_4x,ev_check_base,ev_check_river,ev_check_inf"
typedef struct { FILE *out; int extended; } CsvOut;

static void report_csv(const Deal *d, void *ctx)
{
    CsvOut *co = (CsvOut *)ctx;
    FILE *out = co->out;
    if (!out) return;
    double den = (double)d->denom;
    for (int pl = 0; pl < d->n; pl++) {
        int a = d->cards[2 * pl], b = d->cards[2 * pl + 1];
        fprintf(out, "%d,%llu,%llu,%d,%c%c%c%c,%s,%s,%.9f,%.9f,%.9f,%.9f,%.9f,%.9f,%.6f,%.6f",
                d->n, (unsigned long long)d->seed, (unsigned long long)d->id, pl + 1,
                RANKS[CARD_RANK(a)], SUITS[CARD_SUIT(a)], RANKS[CARD_RANK(b)], SUITS[CARD_SUIT(b)],
                d->pre_bas[pl] ? "4x" : "check", d->pre_inf[pl] ? "4x" : "check",
                (double)d->ev_bas[pl] / den, (double)d->ev_inf[pl] / den,
                (double)(d->ev_inf[pl] - d->ev_bas[pl]) / den,
                (double)(d->ev_riv[pl] - d->ev_bas[pl]) / den,
                (double)(d->ev_flop[pl] - d->ev_riv[pl]) / den,
                (double)(d->ev_inf[pl] - d->ev_flop[pl]) / den,
                (double)d->flop_dev[pl] / (double)d->nflops, (double)d->river_dev[pl] / (double)d->nboards);
        if (co->extended)
            fprintf(out, ",%.9f,%.9f,%.9f,%.9f", (double)d->t4[pl] / den, (double)d->chk_bas[pl] / den,
                    (double)d->chk_riv[pl] / den, (double)d->chk_inf[pl] / den);
        fputc('\n', out);
    }
    fflush(out);
}

static void mean_se(const double *x, int m, double *mean, double *se)
{
    double s = 0, q = 0;
    for (int i = 0; i < m; i++) s += x[i];
    *mean = s / m;
    for (int i = 0; i < m; i++) q += (x[i] - *mean) * (x[i] - *mean);
    *se = m > 1 ? sqrt(q / (m - 1) / m) : NAN;
}

static int cmp_u64(const void *a, const void *b)
{
    uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b;
    return x < y ? -1 : x > y;
}

/* Nummern der Verteilungen zu (n, seed), die schon vollstaendig in der CSV stehen (sortiert) */
static uint64_t *csv_done(const char *csv, int n, uint64_t seed, int *count)
{
    uint64_t *ids = NULL; int m = 0, cap = 0;
    FILE *in = fopen(csv, "r");
    if (in) {
        char line[512];
        while (fgets(line, sizeof line, in)) {
            int ln, seat; unsigned long long ls, ld;
            if (sscanf(line, "%d,%llu,%llu,%d,", &ln, &ls, &ld, &seat) != 4) continue;
            if (ln != n || ls != seed || seat != n || !strchr(line, '\n')) continue;   /* letzte Zeile der Verteilung */
            if (m == cap) { cap = cap ? 2 * cap : 1024; ids = realloc(ids, sizeof(uint64_t) * (size_t)cap); }
            ids[m++] = ld;
        }
        fclose(in);
    }
    if (m) qsort(ids, (size_t)m, sizeof(uint64_t), cmp_u64);
    *count = m;
    return ids;
}

static int cmd_run(int n, int ndeals, int target, int nthreads, uint64_t seed, const char *csv)
{
    int ndone = 0;
    uint64_t *done = csv_done(csv, n, seed, &ndone);
    if (target) ndeals = target > ndone ? target - ndone : 0;
    if (ndeals < 1) {
        printf("n = %d: %d Verteilungen vorhanden, Ziel %d erreicht, nichts zu tun\n", n, ndone, target);
        free(done);
        return 0;
    }
    /* die kleinsten noch fehlenden Nummern */
    Deal *deals = calloc((size_t)ndeals, sizeof(Deal));
    uint64_t next = 0;
    for (int i = 0, j = 0; i < ndeals; next++) {
        while (j < ndone && done[j] < next) j++;
        if (j < ndone && done[j] == next) continue;
        deals[i].n = n; deals[i].seed = seed; deals[i].id = next;
        deal_cards(seed, n, next, deals[i].cards);
        i++;
    }
    free(done);
    /* Format der vorhandenen Datei beibehalten; neue Dateien bekommen das erweiterte Format */
    CsvOut co = {NULL, 1};
    {
        char head[512] = "";
        FILE *in = fopen(csv, "r");
        if (in) { if (fgets(head, sizeof head, in) && !strstr(head, "ev_4x")) co.extended = 0; fclose(in); }
    }
    FILE *out = co.out = fopen(csv, "a");
    if (!out) { fprintf(stderr, "Kann %s nicht oeffnen\n", csv); return 1; }
    fseek(out, 0, SEEK_END);
    if (ftell(out) == 0) { co.extended = 1; fprintf(out, CSV_HEAD CSV_EXT "\n"); }

    double t0 = now_sec();
    run_pool(deals, ndeals, nthreads, report_csv, &co);
    fclose(out);
    double wall = now_sec() - t0;

    /* Stichprobeneinheit ist die Verteilung: Mittel ueber die n Spieler je Verteilung */
    double *g = malloc(sizeof(double) * (size_t)ndeals * 6), *gr = g + ndeals, *gf = gr + ndeals,
           *gp = gf + ndeals, *eb = gp + ndeals, *ei = eb + ndeals;
    double cpu = 0;
    long npre = 0, negative = 0;
    for (int i = 0; i < ndeals; i++) {
        const Deal *d = &deals[i];
        int64_t sb = 0, sr = 0, sf = 0, si = 0;
        for (int pl = 0; pl < n; pl++) {
            sb += d->ev_bas[pl]; sr += d->ev_riv[pl]; sf += d->ev_flop[pl]; si += d->ev_inf[pl];
            npre += d->pre_bas[pl] != d->pre_inf[pl];
            negative += !(d->ev_bas[pl] <= d->ev_riv[pl] && d->ev_riv[pl] <= d->ev_flop[pl] && d->ev_flop[pl] <= d->ev_inf[pl]);
        }
        double den = (double)d->denom * n;
        g[i] = (double)(si - sb) / den; gr[i] = (double)(sr - sb) / den; gf[i] = (double)(sf - sr) / den;
        gp[i] = (double)(si - sf) / den; eb[i] = (double)sb / den; ei[i] = (double)si / den;
        cpu += d->seconds;
    }
    double m, se, mr, ser, mf, sef, mp, sep, mb, seb, mi, sei;
    mean_se(g, ndeals, &m, &se);   mean_se(gr, ndeals, &mr, &ser); mean_se(gf, ndeals, &mf, &sef);
    mean_se(gp, ndeals, &mp, &sep); mean_se(eb, ndeals, &mb, &seb); mean_se(ei, ndeals, &mi, &sei);

    printf("n = %d Spieler, %d tote Karten je Spieler, Dealer zieht aus %d Karten\n", n, 2 * (n - 1), 52 - 2 * n);
    printf("  Dieser Lauf: %d Verteilungen (seed %llu, Nummern %llu bis %llu), %d Spielerhaende; vorher vorhanden %d\n",
           ndeals, (unsigned long long)seed, (unsigned long long)deals[0].id,
           (unsigned long long)deals[ndeals - 1].id, ndeals * n, ndone);
    printf("  Gewinn durch Information:  %+.6f  Standardfehler %.6f  (Streuung je Verteilung %.6f)\n",
           m, se, se * sqrt((double)ndeals));
    printf("    davon River   %+.6f  (SE %.6f)\n    davon Flop    %+.6f  (SE %.6f)\n    davon Preflop %+.6f  (SE %.6f)\n",
           mr, ser, mf, sef, mp, sep);
    printf("  EV(n) = %+.6f %+.6f = %+.6f Antes, 95 %%-Intervall [%+.6f, %+.6f]\n",
           basis.ev, m, basis.ev + m, basis.ev + m - 1.96 * se, basis.ev + m + 1.96 * se);
    printf("  Kontrolle Basisstrategie auf der Stichprobe: %+.6f  (SE %.6f, Soll %+.6f)\n", mb, seb, basis.ev);
    printf("  Direkter Mittelwert informiert:              %+.6f  (SE %.6f)\n", mi, sei);
    printf("  Preflop-Abweichungen: %ld von %d Haenden (%.2f %%)\n", npre, ndeals * n, 100.0 * npre / ((double)ndeals * n));
    if (negative) printf("  FEHLER: %ld Haende mit negativer Gewinnstufe\n", negative);
    printf("  Laufzeit %.1f s, %.2f s je Verteilung und Kern, Zeilen angehaengt an %s\n", wall, cpu / ndeals, csv);
    free(g); free(deals);
    return negative != 0;
}

/* ===================== main ===================== */

static int usage(void)
{
    fprintf(stderr,
        "Aufruf:\n"
        "  uth_collusion test [quick|full] [threads]\n"
        "  uth_collusion check <n> [seed] [stichproben]\n"
        "  uth_collusion run <n> <anzahl | =ziel> [threads] [seed] [csv]\n");
    return 2;
}

static int clamp_threads(int t) { return t < 1 ? 1 : t > 64 ? 64 : t; }

int main(int argc, char **argv)
{
    if (argc < 2) return usage();
    for (int k = 0; k <= 52; k++) {
        C2[k] = k * (k - 1) / 2;
        C3[k] = k * (k - 1) * (k - 2) / 6;
        C4[k] = (int)((int64_t)k * (k - 1) * (k - 2) * (k - 3) / 24);
        C5[k] = (int)((int64_t)k * (k - 1) * (k - 2) * (k - 3) * (k - 4) / 120);
    }
    eval_init();

    if (!strcmp(argv[1], "test")) {
        int full = argc > 2 && !strcmp(argv[2], "full");
        int nthreads = clamp_threads(argc > 3 ? atoi(argv[3]) : 8);
        basis_build(nthreads);
        return cmd_test(full, nthreads);
    }
    if (!strcmp(argv[1], "check")) {
        if (argc < 3) return usage();
        int n = atoi(argv[2]);
        if (n < 1 || n > MAXN) { fprintf(stderr, "n muss zwischen 1 und %d liegen\n", MAXN); return 2; }
        uint64_t seed = argc > 3 ? strtoull(argv[3], NULL, 10) : 1;
        int nsamples = argc > 4 ? atoi(argv[4]) : 100;
        basis_build(8);
        return cmd_check(n, seed, nsamples);
    }
    if (!strcmp(argv[1], "run")) {
        if (argc < 4) return usage();
        int n = atoi(argv[2]);
        int target = argv[3][0] == '=' ? atoi(argv[3] + 1) : 0;
        int ndeals = argv[3][0] == '=' ? 0 : atoi(argv[3]);
        if (n < 1 || n > MAXN) { fprintf(stderr, "n muss zwischen 1 und %d liegen\n", MAXN); return 2; }
        if (ndeals < 1 && target < 1) return usage();
        int nthreads = clamp_threads(argc > 4 ? atoi(argv[4]) : 8);
        uint64_t seed = argc > 5 ? strtoull(argv[5], NULL, 10) : 1;
        char def[64];
        snprintf(def, sizeof def, "results/collusion_n%02d.csv", n);
        const char *csv = argc > 6 ? argv[6] : def;
        if (target) {                                  /* nichts zu tun? dann ohne Basistabelle zurueck */
            int have = 0;
            free(csv_done(csv, n, seed, &have));
            if (have >= target) return cmd_run(n, 0, target, nthreads, seed, csv);
        }
        basis_build(nthreads);
        return cmd_run(n, ndeals, target, nthreads, seed, csv);
    }
    return usage();
}
