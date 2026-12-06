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
 *       Mit Regeldatei kommen je Hand die Werte fuer Check preflop mit spielbaren Flop- und
 *       River-Regeln dazu (Phase 4).
 *   ./uth_collusion hist <n> <anzahl> [threads] [seed] [praefix] [regeldatei]
 *       Merkmalssummen fuer die Regelsuche am Flop und River (Verteilungen 0 .. anzahl-1).
 *   ./uth_collusion regeltest [threads] [regeldatei]
 *       spielbare Regeln ohne Information exakt ueber alle 169 Startklassen (n = 1).
 *   ./uth_collusion sim <n> <runden> [threads] [seed] [praefix] [regeldatei] [preflopdatei]
 *       ganze Runden ausspielen (Phase 5): Streuung, Zusammenhang der Sitze, Ergebnisverteilung.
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

/* ===================== spielbare Regeln fuer Flop und River (Phase 4) ===================== */
/*
 * Die exakte Basisstrategie ist am Flop und River nicht von Hand spielbar. Hier werden deshalb
 * Regeln ausgewertet, die nur von wenigen abzaehlbaren Merkmalen abhaengen:
 *
 *   River:  hp = verdecktes Paar oder besser (mindestens eine eigene Karte ist beteiligt),
 *           Dealer-Outs = einzelne Karten, mit denen der Dealer den Spieler schlaegt
 *           (Gleichstand zaehlt nicht), gezaehlt aus allen 45 unbekannten Karten (ohne
 *           Information) oder nur aus den lebenden Karten (mit offenen Mitspielerkarten).
 *   Flop:   Typ der Hand T, Flush-Draw F, dazu drei Zaehlungen toter Karten D1..D3
 *           (siehe flop_key).
 *
 * Die Regeln selbst sind Tabellen ueber diesen Merkmalen. Ohne Regeldatei gelten die
 * einfachen Regeln des Wizard of Odds (2x: zwei Paare oder besser, verdecktes Paar ausser
 * 22, Vier zum Flush mit verdeckter Zehn oder hoeher; 1x: verdecktes Paar oder besser
 * oder weniger als 21 Dealer-Outs).
 */
#define FK_T    95                    /* Handtypen am Flop */
#define FK_F    14                    /* Flush-Draw: 0 = keiner, sonst 1 + Rang der hoechsten eigenen Karte der Farbe */
#define FK_D1   4                     /* tote Karten mit einem Rang des Flops: 0, 1, 2, 3+ */
#define FK_D2   3                     /* tote Karten der eigenen Raenge: 0, 1, 2+ */
#define FK_D3   4                     /* tote Karten der Draw-Farbe: 0, 1, 2, 3+ */
#define FK_BASE (FK_T * FK_F)
#define FK_N    (FK_BASE * FK_D1 * FK_D2 * FK_D3)
#define RK_O    48                    /* Dealer-Outs 0..47 */

typedef struct {
    uint8_t flop_w[FK_BASE];          /* ohne Information: 2x je (Typ, Flush-Draw) */
    uint8_t flop_i[FK_N];             /* mit toten Karten */
    uint8_t river_w[2][RK_O];         /* [hp][Outs aus 45 Karten]: 1x ohne Information */
    uint8_t river_i[2][RK_O];         /* [hp][lebende Outs]: 1x mit Information */
    int     fein, k0, k1;             /* 1 = feine Flop-Regel statt der Tabellen (siehe flop_fein) */
} Regeln;

static Regeln regeln;
static int    spiel = 0;              /* 1 = Regeln mitrechnen (kostet etwa 10 % Laufzeit) */

/*
 * Schluessel der Flop-Situation eines Spielers. cr / cs = Anzahl aller Spielerkarten je Rang
 * und Farbe (einschliesslich der eigenen, die hier abgezogen werden).
 * Typ T:  0 nichts, 1 nur Paar auf dem Board, 2 nur Drilling auf dem Board,
 *         3 zwei Paare oder besser mit eigener Karte,
 *         4 + 4 * Rang + h   Taschenpaar, h = Flopkarten ueber dem Paar (0..3),
 *         56 + 3 * Rang + h  eigene Karte paart das Board, h = Flopkarten ueber dem Paar (0..2)
 */
static int flop_typ(int h1, int h2, const int f[3], int *Fout, int *fsout, int *catout)
{
    int r1 = CARD_RANK(h1), r2 = CARD_RANK(h2), s1 = CARD_SUIT(h1), s2 = CARD_SUIT(h2);
    int fr[3] = {CARD_RANK(f[0]), CARD_RANK(f[1]), CARD_RANK(f[2])};
    int c5[5] = {h1, h2, f[0], f[1], f[2]};
    int cat = EV_CAT(eval_cards(c5, 5));
    int pocket = r1 == r2;
    int m1 = (fr[0] == r1) + (fr[1] == r1) + (fr[2] == r1), m2 = (fr[0] == r2) + (fr[1] == r2) + (fr[2] == r2);
    int T;
    if (cat >= HC_TWOPAIR) T = (cat == HC_TRIPS && !pocket && !m1 && !m2) ? 2 : 3;
    else if (cat == HC_PAIR) {
        if (pocket)        T = 4 + 4 * r1 + (fr[0] > r1) + (fr[1] > r1) + (fr[2] > r1);
        else if (m1 || m2) { int pr = m1 ? r1 : r2; T = 56 + 3 * pr + (fr[0] > pr) + (fr[1] > pr) + (fr[2] > pr); }
        else               T = 1;
    } else T = 0;

    int F = 0, fs = -1;
    if (T != 3) {
        int ns[4] = {0, 0, 0, 0};
        for (int i = 0; i < 5; i++) ns[CARD_SUIT(c5[i])]++;
        for (int su = 0; su < 4; su++)
            if (ns[su] == 4 && (s1 == su || s2 == su)) {
                int hr = -1;
                if (s1 == su) hr = r1;
                if (s2 == su && r2 > hr) hr = r2;
                fs = su; F = 1 + hr;
            }
    }
    *Fout = F; *fsout = fs; *catout = cat;
    return T;
}

static int flop_key(int h1, int h2, const int f[3], const int *cr, const int *cs, int *basekey)
{
    int r1 = CARD_RANK(h1), r2 = CARD_RANK(h2), s1 = CARD_SUIT(h1), s2 = CARD_SUIT(h2);
    int fr[3] = {CARD_RANK(f[0]), CARD_RANK(f[1]), CARD_RANK(f[2])};
    int pocket = r1 == r2, F, fs, cat;
    int T = flop_typ(h1, h2, f, &F, &fs, &cat);
    int d1 = 0;
    for (int i = 0; i < 3; i++) {
        if ((i > 0 && fr[i] == fr[0]) || (i > 1 && fr[i] == fr[1])) continue;
        d1 += cr[fr[i]] - (r1 == fr[i]) - (r2 == fr[i]);
    }
    int d2 = pocket ? cr[r1] - 2 : cr[r1] + cr[r2] - 2;
    int d3 = fs >= 0 ? cs[fs] - (s1 == fs) - (s2 == fs) : 0;
    if (d1 > FK_D1 - 1) d1 = FK_D1 - 1;
    if (d2 > FK_D2 - 1) d2 = FK_D2 - 1;
    if (d3 > FK_D3 - 1) d3 = FK_D3 - 1;
    *basekey = T * FK_F + F;
    return ((*basekey * FK_D1 + d1) * FK_D2 + d2) * FK_D3 + d3;
}

/*
 * Feine Flop-Regel (Verfeinerung nach Phase 5, gefunden mit dem Modus flopdump). Wie die Regel aus Phase 4
 * (2x mit zwei Paaren oder besser ausser Drilling nur auf dem Board, mit verdecktem Paar ausser 22, mit
 * Flush-Draw), dazu drei Aenderungen:
 *   - 22: 2x nur mit Drilling oder besser (nicht mit zwei Paaren aus 22 und einem Paar auf dem Board).
 *   - Unteres Paar (eigene Karte paart die niedrigste Flopkarte) auf einem Flop mit drei Karten einer Farbe:
 *     Check, wenn keine eigene Karte diese Farbe hat.
 *   - Flush-Draw (vier Karten einer Farbe mit eigener Karte): 2x, wenn hoechstens k0 hoehere Karten dieser
 *     Farbe weder auf dem Board noch in der eigenen Hand liegen, mit zusaetzlichem Strassen-Draw hoechstens k1.
 * Die Regel ist fuer jedes n gleich und benutzt die offenen Karten der Mitspieler nicht: Eine Fassung, die
 * offene Karten der Farbe als gesehen zaehlt, war im Simulator nicht besser (offene Karten der Farbe nehmen
 * auch eigene Outs weg).
 */
static int strassen_raenge(const int *c, int nc);

static int flop_fein(const Regeln *R, int h1, int h2, const int f[3])
{
    int r1 = CARD_RANK(h1), r2 = CARD_RANK(h2), s1 = CARD_SUIT(h1), s2 = CARD_SUIT(h2);
    int F, fs, cat, T = flop_typ(h1, h2, f, &F, &fs, &cat);
    if (T == 3) return !(r1 == 0 && r2 == 0 && cat < HC_TRIPS);
    if (T == 2) return 0;
    if (T >= 4 && T < 56) return r1 != 0;                                  /* Taschenpaar, 22 nur mit Drilling */
    if (T >= 56) {
        int pr = (T - 56) / 3, ueber = 0, su = CARD_SUIT(f[0]);
        for (int i = 0; i < 3; i++) ueber += CARD_RANK(f[i]) > pr;
        int mono = CARD_SUIT(f[1]) == su && CARD_SUIT(f[2]) == su;
        return !(ueber == 2 && mono && s1 != su && s2 != su);
    }
    if (F == 0) return 0;
    int top = -1;
    if (s1 == fs) top = r1;
    if (s2 == fs && r2 > top) top = r2;
    int seen[13] = {0}, hoeher = 0;
    seen[r1] |= s1 == fs; seen[r2] |= s2 == fs;
    for (int i = 0; i < 3; i++) if (CARD_SUIT(f[i]) == fs) seen[CARD_RANK(f[i])] = 1;
    for (int q = top + 1; q < 13; q++) hoeher += !seen[q];
    int c5[5] = {h1, h2, f[0], f[1], f[2]};
    return hoeher <= (strassen_raenge(c5, 5) ? R->k1 : R->k0);
}

/* Flop-Entscheidung nach Regel: Tabellen (Phase 4) oder feine Regel; info = mit toten Karten */
static inline int flop_regel(const Regeln *R, int info, int bk, int key, int h1, int h2, const int f[3], const char *sichtbar)
{
    (void)sichtbar;
    if (R->fein) return flop_fein(R, h1, h2, f);
    return info ? R->flop_i[key] : R->flop_w[bk];
}

/* Regeln des Wizard of Odds, fuer beide Tabellenpaare */
static void regeln_wizard(void)
{
    for (int T = 0; T < FK_T; T++)
        for (int F = 0; F < FK_F; F++) {
            int bet = T == 2 || T == 3 || (T >= 4 && T < 56 && (T - 4) / 4 != 0) || T >= 56 || F >= 1 + 8;
            int bk = T * FK_F + F;
            regeln.flop_w[bk] = (uint8_t)bet;
            for (int k = 0; k < FK_D1 * FK_D2 * FK_D3; k++) regeln.flop_i[bk * FK_D1 * FK_D2 * FK_D3 + k] = (uint8_t)bet;
        }
    for (int hp = 0; hp < 2; hp++)
        for (int o = 0; o < RK_O; o++) regeln.river_w[hp][o] = regeln.river_i[hp][o] = (uint8_t)(hp || o < 21);
    regeln.fein = 0;
}

/* Pruefmuster fuer den Modus check: Tabellen mit Information weichen bewusst ab */
static void regeln_testmuster(void)
{
    regeln_wizard();
    for (int k = 0; k < FK_N; k++)
        if ((((uint32_t)k * 2654435761u) >> 28) == 0) regeln.flop_i[k] ^= 1;
    for (int o = 0; o < RK_O; o++) { regeln.river_i[0][o] = o < 17; regeln.river_i[1][o] = o < 30; }
}

/* Regeldatei: vier Zeilen  FLOPW / FLOPI / RIVERW / RIVERI  mit je einer Kette aus 0 und 1, dazu
 * optional  FLOPFEIN k0 k1  (feine Flop-Regel statt der Flop-Tabellen, siehe flop_fein) */
static int regeln_laden(const char *path)
{
    FILE *in = fopen(path, "r");
    if (!in) { fprintf(stderr, "Kann Regeldatei %s nicht oeffnen\n", path); return 1; }
    size_t cap = (size_t)FK_N + 64;
    char *line = malloc(cap), name[16];
    int seen = 0;
    regeln_wizard();
    while (fgets(line, (int)cap, in)) {
        char *sp = strchr(line, ' ');
        if (!sp || sp - line > 15) continue;
        memcpy(name, line, (size_t)(sp - line)); name[sp - line] = 0;
        const char *bits = sp + 1;
        if (!strcmp(name, "FLOPFEIN")) {
            if (sscanf(bits, "%d %d", &regeln.k0, &regeln.k1) != 2) { fprintf(stderr, "Regeldatei %s: FLOPFEIN braucht k0 k1\n", path); fclose(in); free(line); return 1; }
            regeln.fein = 1;
            continue;
        }
        size_t len = strspn(bits, "01");
        uint8_t *dst = NULL; size_t want = 0;
        if (!strcmp(name, "FLOPW"))  { dst = regeln.flop_w; want = FK_BASE; seen |= 1; }
        if (!strcmp(name, "FLOPI"))  { dst = regeln.flop_i; want = FK_N; seen |= 2; }
        if (!strcmp(name, "RIVERW")) { dst = &regeln.river_w[0][0]; want = 2 * RK_O; seen |= 4; }
        if (!strcmp(name, "RIVERI")) { dst = &regeln.river_i[0][0]; want = 2 * RK_O; seen |= 8; }
        if (!dst) continue;
        if (len != want) { fprintf(stderr, "Regeldatei %s: %s hat %zu statt %zu Zeichen\n", path, name, len, want); fclose(in); free(line); return 1; }
        for (size_t i = 0; i < want; i++) dst[i] = (uint8_t)(bits[i] == '1');
    }
    fclose(in); free(line);
    if (seen != 15) { fprintf(stderr, "Regeldatei %s unvollstaendig\n", path); return 1; }
    return 0;
}

/* Histogramme fuer die Regelsuche: Summen je Merkmalszelle, getrennt nach NBATCH Teilstichproben */
#define NBATCH 10
typedef struct { int64_t cnt, cntb, sa, sb_all, sb_bet, sw_all, sw_bet, si_all; } FlopCell;
/*  je [Basis preflop 4x][Flop-Schluessel], Summen ueber (Spieler, Flop):
 *    cnt, cntb       Anzahl, davon Basisstrategie setzt 2x
 *    sa              2x minus Check mit informiert optimalem River
 *    sb_all, sb_bet  2x minus Check mit River nach Basisstrategie (alle / nur wo Basis 2x setzt)
 *    sw_all, sw_bet  2x minus Check mit River nach Regel ohne Information
 *    si_all          2x minus Check mit River nach Regel mit Information                       */
typedef struct { int64_t w, s, wb, sb; } RiverCell;
/*  je [hp][lebende Outs][Outs aus 45], nur Haende mit Check preflop nach Basis; Gewicht = Zahl der
 *  Flops des Boards, an denen die Basis checkt:  w, s = Gewicht und Gewicht * (1x minus Fold);
 *  wb, sb = dasselbe nur dort, wo die Basisstrategie 1x setzt                                  */
typedef struct { FlopCell *flop; RiverCell *river; } Hist;
#define NFC ((size_t)2 * FK_N)
#define NRC ((size_t)2 * RK_O * RK_O)

static void hist_alloc(Hist *h) { h->flop = calloc(NFC, sizeof(FlopCell)); h->river = calloc(NRC, sizeof(RiverCell)); }
static void hist_zero(Hist *h)  { memset(h->flop, 0, NFC * sizeof(FlopCell)); memset(h->river, 0, NRC * sizeof(RiverCell)); }
static void hist_add(Hist *dst, const Hist *src)
{
    int64_t *a = (int64_t *)dst->flop; const int64_t *b = (const int64_t *)src->flop;
    for (size_t i = 0; i < NFC * (sizeof(FlopCell) / sizeof(int64_t)); i++) a[i] += b[i];
    a = (int64_t *)dst->river; b = (const int64_t *)src->river;
    for (size_t i = 0; i < NRC * (sizeof(RiverCell) / sizeof(int64_t)); i++) a[i] += b[i];
}

/* ===================== eine Verteilung exakt loesen ===================== */

typedef struct { int64_t a1, a2, b1, w1, i1; } FlopAcc;
/*  je (Spieler, Flop), summiert ueber Turn/River aus lebenden Karten:
 *    a1 = Check am Flop, River informiert optimal
 *    a2 = 2x am Flop
 *    b1 = Check am Flop, River nach Basisstrategie
 *    w1 = Check am Flop, River nach Regel ohne Information   (nur mit spiel = 1)
 *    i1 = Check am Flop, River nach Regel mit Information    (nur mit spiel = 1)   */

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
    /* nur mit spiel = 1: Check preflop, danach spielbare Regeln */
    int64_t  chk_wiz[MAXN];         /* Flop und River nach Regel ohne Information */
    int64_t  chk_bw[MAXN];          /* Flop exakt nach Basis, River nach Regel ohne Information */
    int64_t  chk_reg[MAXN];         /* Flop und River nach Regel mit Information */
    int      pre_bas[MAXN], pre_inf[MAXN];
    int64_t  flop_dev[MAXN];        /* Flops mit abweichender Entscheidung (ohne Ruecksicht auf Preflop) */
    int64_t  river_dev[MAXN];       /* Boards mit abweichender River-Entscheidung */
    double   seconds;
} Deal;

/* Modus flopdump (n = 1): je Startklasse (Deal-Nummer) und Flop die Summen fuer 2x und Check nach Regel */
typedef struct { int64_t a2, w1; int8_t bbet; } DumpFlop;
static DumpFlop *dump_flop = NULL;

static inline void count_lt_eq(const uint32_t *x, int n, uint32_t v, int *lt, int *eq)
{
    int a = 0, b = 0;
    for (int i = 0; i < n; i++) { a += x[i] < v; b += x[i] == v; }
    *lt += a; *eq += b;
}

static void solve_deal(Deal *d, FlopAcc *acc, Hist *hist)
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
    uint32_t o6[45], p6[2 * MAXN];   /* Board + eine Karte: lebende Karten / Spielerkarten */
    int pre4[MAXN];
    for (int pl = 0; pl < n; pl++) pre4[pl] = basis.pre4[hole_class(d->cards[2 * pl], d->cards[2 * pl + 1])];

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

        /* Regeln: Wert des Boards allein und mit je einer weiteren Karte (Dealer-Outs) */
        uint32_t vboard = 0;
        unsigned brm = bs[0] | bs[1] | bs[2] | bs[3];
        int f52[10];
        if (spiel) {
            vboard = eval_masks(bs[0], bs[1], bs[2], bs[3]);
            for (int i = 0; i < L; i++) {
                unsigned s[4] = {bs[0], bs[1], bs[2], bs[3]};
                s[CARD_SUIT(oc[i])] |= 1u << CARD_RANK(oc[i]);
                o6[i] = eval_masks(s[0], s[1], s[2], s[3]);
            }
            for (int i = 0; i < 2 * n; i++) {
                unsigned s[4] = {bs[0], bs[1], bs[2], bs[3]};
                s[psu[i]] |= pbit[i];
                p6[i] = eval_masks(s[0], s[1], s[2], s[3]);
            }
            if (hist) {
                int q = 0;
                for (int z = 2; z < 5; z++)
                    for (int y = 1; y < z; y++)
                        for (int x = 0; x < y; x++) f52[q++] = flop52_index(live[p[x]], live[p[y]], live[p[z]]);
            }
        }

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
            if (!spiel) {
                for (int q = 0; q < 10; q++) {
                    FlopAcc *e = &A[fi[q]];
                    e->a1 += rinf; e->a2 += ev2; e->b1 += rbas;
                }
                continue;
            }
            /* verdecktes Paar oder besser, Dealer-Outs aus lebenden und aus allen 45 Karten */
            int hp = pbit[2 * pl] == pbit[2 * pl + 1] || ((pbit[2 * pl] | pbit[2 * pl + 1]) & brm) ||
                     (EV_CAT(v) >= HC_STRAIGHT && v > vboard);
            int ol = 0, od = 0;
            for (int i = 0; i < L; i++) ol += o6[i] > v;
            for (int i = 0; i < 2 * n; i++) od += (i >> 1) != pl && p6[i] > v;
            int rw = regeln.river_w[hp][ol + od] ? call : fold;
            int ri = regeln.river_i[hp][ol] ? call : fold;
            for (int q = 0; q < 10; q++) {
                FlopAcc *e = &A[fi[q]];
                e->a1 += rinf; e->a2 += ev2; e->b1 += rbas; e->w1 += rw; e->i1 += ri;
            }
            if (hist && !pre4[pl]) {
                int w = 0;
                for (int q = 0; q < 10; q++) w += !basis_flopbet(f52[q], hidx[pl]);
                RiverCell *rc = &hist->river[((size_t)hp * RK_O + (size_t)ol) * RK_O + (size_t)(ol + od)];
                int64_t ws = (int64_t)w * (call - fold);
                rc->w += w; rc->s += ws;
                if (basecall) { rc->wb += w; rc->sb += ws; }
            }
        }
    }

    int cr[13] = {0}, cs[4] = {0};               /* Spielerkarten je Rang und Farbe */
    char sichtbar[52] = {0};
    for (int i = 0; i < 2 * n; i++) { cr[CARD_RANK(d->cards[i])]++; cs[CARD_SUIT(d->cards[i])]++; sichtbar[d->cards[i]] = 1; }

    /* 3) Flop- und Preflop-Entscheidung je Spieler */
    d->nflops = nf; d->nboards = C5[D];
    d->denom = (int64_t)nf * C2[D - 3] * NL * 2;
    for (int pl = 0; pl < n; pl++) {
        int ha = d->cards[2 * pl], hb = d->cards[2 * pl + 1];
        const FlopAcc *A = acc + (size_t)pl * (size_t)nf;
        int64_t cinf = 0, criv = 0, cbas = 0, fdev = 0, cwiz = 0, cbw = 0, creg = 0;
        int pre_bas = pre4[pl];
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
                    if (!spiel) continue;
                    int fc[3] = {live[x], live[y], live[z]}, bk;
                    int key = flop_key(ha, hb, fc, cr, cs, &bk);
                    if (dump_flop && n == 1) {
                        DumpFlop *e = &dump_flop[d->id * NFLOP52 + (uint64_t)f];
                        e->a2 = A[f].a2; e->w1 = A[f].w1; e->bbet = (int8_t)bbet;
                    }
                    cwiz += flop_regel(&regeln, 0, bk, key, ha, hb, fc, sichtbar) ? A[f].a2 : A[f].w1;
                    cbw  += bbet ? A[f].a2 : A[f].w1;
                    creg += flop_regel(&regeln, 1, bk, key, ha, hb, fc, sichtbar) ? A[f].a2 : A[f].i1;
                    if (hist) {
                        FlopCell *c = &hist->flop[(size_t)pre_bas * FK_N + (size_t)key];
                        c->cnt++; c->cntb += bbet;
                        c->sa += A[f].a2 - A[f].a1;
                        c->sb_all += A[f].a2 - A[f].b1; c->sw_all += A[f].a2 - A[f].w1; c->si_all += A[f].a2 - A[f].i1;
                        if (bbet) { c->sb_bet += A[f].a2 - A[f].b1; c->sw_bet += A[f].a2 - A[f].w1; }
                    }
                }
        int64_t t4 = 10 * s4[pl];                         /* jedes Board zaehlt in 10 Flops */
        d->chk_wiz[pl] = cwiz; d->chk_bw[pl] = cbw; d->chk_reg[pl] = creg;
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
    Hist *hist;                     /* NBATCH Histogramme oder NULL */
} Pool;

static void *deal_worker(void *arg)
{
    Pool *pool = (Pool *)arg;
    FlopAcc *acc = NULL; size_t cap = 0;
    Hist local = {NULL, NULL};
    if (pool->hist) hist_alloc(&local);
    for (;;) {
        pthread_mutex_lock(&lock);
        int i = pool->next++;
        pthread_mutex_unlock(&lock);
        if (i >= pool->ndeals) break;
        Deal *d = &pool->deals[i];
        size_t need = (size_t)d->n * (size_t)C3[52 - 2 * d->n];
        if (need > cap) { free(acc); acc = malloc(sizeof(FlopAcc) * need); cap = need; }
        if (pool->hist) hist_zero(&local);
        solve_deal(d, acc, pool->hist ? &local : NULL);
        pthread_mutex_lock(&lock);
        if (pool->hist) hist_add(&pool->hist[d->id % NBATCH], &local);
        pool->done++;
        if (pool->report) pool->report(d, pool->ctx);
        fprintf(stderr, "\r  %d / %d Verteilungen", pool->done, pool->ndeals); fflush(stderr);
        pthread_mutex_unlock(&lock);
    }
    free(acc); free(local.flop); free(local.river);
    return NULL;
}

static void run_pool_hist(Deal *deals, int ndeals, int nthreads, void (*report)(const Deal *, void *), void *ctx, Hist *hist)
{
    Pool pool = {deals, ndeals, 0, 0, report, ctx, hist};
    pthread_t th[64];
    if (nthreads > ndeals) nthreads = ndeals;
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, deal_worker, &pool);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    fprintf(stderr, "\r                                   \r");
}

static void run_pool(Deal *deals, int ndeals, int nthreads, void (*report)(const Deal *, void *), void *ctx)
{
    run_pool_hist(deals, ndeals, nthreads, report, ctx, NULL);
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

static int cmd_check(int n, uint64_t seed, int nsamples, const char *regeldatei)
{
    Deal d; memset(&d, 0, sizeof d);
    d.n = n; d.id = 0;
    deal_cards(seed, n, 0, d.cards);
    const int D = 52 - 2 * n, nf = C3[D], nb = C5[D];
    FlopAcc *acc = malloc(sizeof(FlopAcc) * (size_t)n * (size_t)nf);
    spiel = 1;
    if (regeldatei) { if (regeln_laden(regeldatei)) return 1; }
    else regeln_testmuster();                             /* Tabellen mit Information weichen bewusst ab */
    solve_deal(&d, acc, NULL);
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
    uint8_t *bw = malloc((size_t)n * (size_t)nb), *bi = malloc((size_t)n * (size_t)nb);   /* 1x nach Regel ohne / mit Information */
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

            /* Regeln direkt aus den Karten: Dealer-Outs und verdecktes Paar oder besser */
            int o45 = 0, olive = 0, c6[6];
            for (int i = 0; i < 5; i++) c6[i] = c7[i];
            for (int a = 0; a < 52; a++) {
                if (onb[a] || a == h1 || a == h2) continue;
                c6[5] = a;
                if (eval_cards(c6, 6) > pv) { o45++; olive += !dead[a]; }
            }
            int pairs = CARD_RANK(h1) == CARD_RANK(h2);
            for (int i = 0; i < 5; i++) pairs |= CARD_RANK(c7[i]) == CARD_RANK(h1) || CARD_RANK(c7[i]) == CARD_RANK(h2);
            int hp = pairs || (EV_CAT(pv) >= HC_STRAIGHT && pv > eval_cards(c7, 5));
            bw[o] = regeln.river_w[hp][o45]; bi[o] = regeln.river_i[hp][olive];
        }
    }

    /* Rueckwaerts: Flop zuerst, dann Turn/River nachschlagen */
    int fails = 0;
    for (int pl = 0; pl < n; pl++) {
        int ha = d.cards[2 * pl], hb = d.cards[2 * pl + 1];
        if (ha > hb) { int t = ha; ha = hb; hb = t; }
        int hidx = hole_index(ha, hb);
        int64_t t4 = 0, cinf = 0, criv = 0, cbas = 0, cwiz = 0, cbw = 0, creg = 0;
        int cr[13] = {0}, cs[4] = {0};
        for (int i = 0; i < 2 * n; i++) { cr[CARD_RANK(d.cards[i])]++; cs[CARD_SUIT(d.cards[i])]++; }
        for (int z = 2; z < D; z++) for (int y = 1; y < z; y++) for (int x = 0; x < y; x++) {
            int64_t A1 = 0, A2 = 0, B1 = 0, W1 = 0, I1 = 0;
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
                    W1 += bw[o] ? c1[o] : fold;
                    I1 += bi[o] ? c1[o] : fold;
                    t4 += c4[o];
                }
            }
            int bbet = basis_flopbet(flop52_index(live[x], live[y], live[z]), hidx);
            cinf += A2 > A1 ? A2 : A1;
            criv += bbet ? A2 : A1;
            cbas += bbet ? A2 : B1;
            int fc[3] = {live[x], live[y], live[z]}, bk;
            int key = flop_key(d.cards[2 * pl], d.cards[2 * pl + 1], fc, cr, cs, &bk);
            cwiz += flop_regel(&regeln, 0, bk, key, d.cards[2 * pl], d.cards[2 * pl + 1], fc, dead) ? A2 : W1;
            cbw  += bbet ? A2 : W1;
            creg += flop_regel(&regeln, 1, bk, key, d.cards[2 * pl], d.cards[2 * pl + 1], fc, dead) ? A2 : I1;
        }
        int pre_bas = basis.pre4[hole_class(ha, hb)];
        int64_t e_bas = pre_bas ? t4 : cbas, e_riv = pre_bas ? t4 : criv, e_flop = pre_bas ? t4 : cinf,
                e_inf = t4 > cinf ? t4 : cinf;
        int ok = t4 == d.t4[pl] && cbas == d.chk_bas[pl] && criv == d.chk_riv[pl] && cinf == d.chk_inf[pl] &&
                 e_bas == d.ev_bas[pl] && e_riv == d.ev_riv[pl] && e_flop == d.ev_flop[pl] && e_inf == d.ev_inf[pl] &&
                 cwiz == d.chk_wiz[pl] && cbw == d.chk_bw[pl] && creg == d.chk_reg[pl] &&
                 cwiz <= cinf && cbw <= cinf && creg <= cinf;
        int mono = d.ev_bas[pl] <= d.ev_riv[pl] && d.ev_riv[pl] <= d.ev_flop[pl] && d.ev_flop[pl] <= d.ev_inf[pl];
        if (!ok || !mono) fails++;
        printf("  Spieler %2d %c%c %c%c: Basis %+.6f  informiert %+.6f  Gewinn %.6f  Check nach Regeln %+.6f / %+.6f  %s\n", pl + 1,
               RANKS[CARD_RANK(d.cards[2 * pl])], SUITS[CARD_SUIT(d.cards[2 * pl])],
               RANKS[CARD_RANK(d.cards[2 * pl + 1])], SUITS[CARD_SUIT(d.cards[2 * pl + 1])],
               (double)d.ev_bas[pl] / (double)d.denom, (double)d.ev_inf[pl] / (double)d.denom,
               (double)(d.ev_inf[pl] - d.ev_bas[pl]) / (double)d.denom,
               (double)d.chk_wiz[pl] / (double)d.denom, (double)d.chk_reg[pl] / (double)d.denom,
               !ok ? "FEHLER: weicht von naiver Enumeration ab" : !mono ? "FEHLER: Stufen nicht monoton" : "ok");
    }
    printf("  naive Enumeration: %.1f s\n", now_sec() - t0);
    free(c1); free(c2); free(c4); free(bc); free(bw); free(bi);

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
/* Mit Regeldatei (spiel = 1) kommen drei Werte fuer Check preflop mit spielbaren Regeln dazu:
   ev_check_wiz (Flop und River nach Regel ohne Information), ev_check_bw (Flop exakt nach Basis,
   River nach Regel ohne Information), ev_check_regel (Flop und River nach Regel mit Information). */
#define CSV_EXT2 ",ev_check_wiz,ev_check_bw,ev_check_regel"
typedef struct { FILE *out; int extended; } CsvOut;   /* extended: 0 = Phase 3, 1 = Phase 4, 2 = mit Regeln */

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
        if (co->extended == 2)
            fprintf(out, ",%.9f,%.9f,%.9f", (double)d->chk_wiz[pl] / den, (double)d->chk_bw[pl] / den,
                    (double)d->chk_reg[pl] / den);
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
    /* Format der vorhandenen Datei beibehalten; neue Dateien bekommen das erweiterte Format,
       mit Regeldatei das Format mit den Regelspalten */
    CsvOut co = {NULL, spiel ? 2 : 1};
    {
        char head[512] = "";
        FILE *in = fopen(csv, "r");
        if (in) {
            if (fgets(head, sizeof head, in))
                co.extended = strstr(head, "ev_check_regel") ? 2 : strstr(head, "ev_4x") ? 1 : 0;
            fclose(in);
        }
    }
    if ((co.extended == 2) != (spiel != 0)) {
        fprintf(stderr, "%s: Format passt nicht (Regelspalten nur zusammen mit einer Regeldatei)\n", csv);
        return 1;
    }
    FILE *out = co.out = fopen(csv, "a");
    if (!out) { fprintf(stderr, "Kann %s nicht oeffnen\n", csv); return 1; }
    fseek(out, 0, SEEK_END);
    if (ftell(out) == 0) { co.extended = spiel ? 2 : 1; fprintf(out, spiel ? CSV_HEAD CSV_EXT CSV_EXT2 "\n" : CSV_HEAD CSV_EXT "\n"); }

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

/* ===================== Modus hist: Merkmalssummen fuer die Regelsuche ===================== */

static int cmd_hist(int n, int ndeals, int nthreads, uint64_t seed, const char *prefix)
{
    Deal *deals = calloc((size_t)ndeals, sizeof(Deal));
    for (int i = 0; i < ndeals; i++) {
        deals[i].n = n; deals[i].seed = seed; deals[i].id = (uint64_t)i;
        deal_cards(seed, n, (uint64_t)i, deals[i].cards);
    }
    Hist hist[NBATCH];
    for (int b = 0; b < NBATCH; b++) hist_alloc(&hist[b]);
    spiel = 1;
    double t0 = now_sec();
    run_pool_hist(deals, ndeals, nthreads, NULL, NULL, hist);

    /* Kontrollsummen ueber die Haende mit Check preflop nach Basis: Die Auswertung muss sie
       aus den Histogrammen exakt wieder herstellen (Regeln ohne Information gegen Basis). */
    int64_t s_river = 0, s_flop = 0, s_infriver = 0, s_infflop = 0;
    long nchk = 0;
    for (int i = 0; i < ndeals; i++)
        for (int pl = 0; pl < n; pl++) {
            const Deal *d = &deals[i];
            if (d->pre_bas[pl]) continue;
            nchk++;
            s_river += d->chk_bw[pl] - d->chk_bas[pl];        /* River nach Regel statt Basis */
            s_flop  += d->chk_wiz[pl] - d->chk_bw[pl];        /* dazu Flop nach Regel statt Basis */
            s_infriver += d->chk_riv[pl] - d->chk_bas[pl];    /* River informiert optimal */
            s_infflop  += d->chk_inf[pl] - d->chk_riv[pl];    /* dazu Flop informiert optimal */
        }
    char path[512];
    snprintf(path, sizeof path, "%s_flop_n%02d.csv", prefix, n);
    FILE *out = fopen(path, "w");
    if (!out) { fprintf(stderr, "Kann %s nicht oeffnen\n", path); return 1; }
    fprintf(out, "# n=%d,seed=%llu,deals=%d,batches=%d,denom=%lld,hands_check=%ld,sum_river_rule=%lld,sum_flop_rule=%lld,"
                 "sum_river_inf=%lld,sum_flop_inf=%lld\n", n, (unsigned long long)seed, ndeals, NBATCH,
            (long long)deals[0].denom, nchk, (long long)s_river, (long long)s_flop, (long long)s_infriver, (long long)s_infflop);
    fprintf(out, "batch,pre_base,key,cnt,cnt_basebet,sa,sb_all,sb_bet,sw_all,sw_bet,si_all\n");
    for (int b = 0; b < NBATCH; b++)
        for (size_t k = 0; k < NFC; k++) {
            const FlopCell *c = &hist[b].flop[k];
            if (!c->cnt) continue;
            fprintf(out, "%d,%d,%d,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld\n", b, (int)(k / FK_N), (int)(k % FK_N),
                    (long long)c->cnt, (long long)c->cntb, (long long)c->sa, (long long)c->sb_all, (long long)c->sb_bet,
                    (long long)c->sw_all, (long long)c->sw_bet, (long long)c->si_all);
        }
    fclose(out);
    snprintf(path, sizeof path, "%s_river_n%02d.csv", prefix, n);
    out = fopen(path, "w");
    if (!out) { fprintf(stderr, "Kann %s nicht oeffnen\n", path); return 1; }
    fprintf(out, "# n=%d,seed=%llu,deals=%d,batches=%d,denom=%lld,hands_check=%ld\n", n, (unsigned long long)seed,
            ndeals, NBATCH, (long long)deals[0].denom, nchk);
    fprintf(out, "batch,hp,outs_live,outs_45,w,s,wb,sb\n");
    for (int b = 0; b < NBATCH; b++)
        for (size_t k = 0; k < NRC; k++) {
            const RiverCell *c = &hist[b].river[k];
            if (!c->w) continue;
            fprintf(out, "%d,%d,%d,%d,%lld,%lld,%lld,%lld\n", b, (int)(k / ((size_t)RK_O * RK_O)), (int)(k / RK_O % RK_O),
                    (int)(k % RK_O), (long long)c->w, (long long)c->s, (long long)c->wb, (long long)c->sb);
        }
    fclose(out);
    double den = (double)deals[0].denom * (double)ndeals * n;
    printf("n = %d: Merkmalssummen aus %d Verteilungen (seed %llu), %.1f s\n", n, ndeals, (unsigned long long)seed, now_sec() - t0);
    printf("  je Hand in Antes: River nach Regel ohne Information %+.6f, dazu Flop nach Regel %+.6f (gegen Basis)\n",
           (double)s_river / den, (double)s_flop / den);
    printf("                    River informiert optimal %+.6f, dazu Flop informiert optimal %+.6f\n",
           (double)s_infriver / den, (double)s_infflop / den);
    printf("  geschrieben: %s_flop_n%02d.csv und %s_river_n%02d.csv\n", prefix, n, prefix, n);
    free(deals);
    return 0;
}

/* ===================== Modus regeltest: spielbare Regeln ohne Information, exakt (n = 1) ===================== */

static int cmd_regeltest(int nthreads)
{
    Deal *deals = calloc(NCLASS, sizeof(Deal));
    for (int c = 0; c < NCLASS; c++) {
        int x = c / 13, y = c % 13, s1 = c & 3, s2 = (s1 + 1 + (c / 4) % 3) & 3, a, b;
        if (x == y)     { a = 4 * x + s1; b = 4 * x + s2; }
        else if (x > y) { a = 4 * x + s1; b = 4 * y + s1; }
        else            { a = 4 * y + s1; b = 4 * x + s2; }
        deals[c].n = 1; deals[c].id = (uint64_t)c;
        deals[c].cards[0] = a; deals[c].cards[1] = b;
    }
    spiel = 1;
    printf("Regeltest n = 1: alle 169 Startklassen exakt, Preflop nach Basisstrategie\n");
    double t0 = now_sec();
    run_pool(deals, NCLASS, nthreads, NULL, NULL);
    int64_t tb = 0, tbw = 0, tw = 0, tr = 0;
    for (int i = 0; i < NCLASS; i++) {
        const Deal *d = &deals[i];
        int c = hole_class(d->cards[0], d->cards[1]);
        int64_t w = basis.nhands[c];
        tb  += w * d->ev_bas[0];
        tbw += w * (d->pre_bas[0] ? d->t4[0] : d->chk_bw[0]);
        tw  += w * (d->pre_bas[0] ? d->t4[0] : d->chk_wiz[0]);
        tr  += w * (d->pre_bas[0] ? d->t4[0] : d->chk_reg[0]);
    }
    double den = (double)NHOLE * (double)deals[0].denom;
    printf("  Basisstrategie exakt:                                  %+.6f Antes (Soll -0.021850)\n", (double)tb / den);
    printf("  Flop exakt, River nach Regel ohne Information:         %+.6f\n", (double)tbw / den);
    printf("  Flop und River nach Regel ohne Information:            %+.6f\n", (double)tw / den);
    printf("  Flop und River nach Regel mit Information (n = 1):     %+.6f\n", (double)tr / den);
    printf("  Laufzeit %.1f s\n", now_sec() - t0);
    int bad = fabs((double)tb / den + 0.021850) > 5e-7 || tw > tb || tbw > tb || tr > tb;
    printf(bad ? "REGELTEST FEHLGESCHLAGEN\n" : "REGELTEST BESTANDEN\n");
    free(deals);
    return bad;
}

/* ===================== Modus flopdump: jede Flop-Situation ohne Information exakt (n = 1) ===================== */
/*
 * Grundlage fuer feinere Flop-Regeln und fuer Preflop-Grenzen mit Weiterspiel nach Regeln. Fuer jede der
 * 169 Startklassen (eine Vertreterhand, Gewicht = Zahl der Haende der Klasse) und jeden der 19.600 Flops
 * aus den restlichen 50 Karten werden exakt summiert (halbe Antes, ueber Turn, River und Dealerhaende):
 *     a2 = 2x am Flop,  w1 = Check am Flop, River nach der Regel ohne Information aus der Regeldatei.
 * Dazu die Merkmale des Flop-Schluessels (Typ T, Flush-Draw F), die Handkategorie und die Zahl der Raenge,
 * die eine Strasse vervollstaendigen. Je Klasse ausserdem 4x und die Check-Werte (Datei _klassen.csv).
 * Gemeinsamer Nenner aller Summen: 1326 * 19600 * 1081 * 990 * 2 (Haende, Flops, Turn/River, Dealer, halbe Antes).
 */
static int strassen_raenge(const int *c, int nc)
{
    unsigned m = 0;
    for (int i = 0; i < nc; i++) m |= 1u << CARD_RANK(c[i]);
    int k = 0;
    for (int r = 0; r < 13; r++) {
        if (m & (1u << r)) continue;
        unsigned x = m | (1u << r);
        unsigned y = (x << 1) | ((x >> 12) & 1u);       /* Bit 0 = Ass als Eins */
        for (int lo = 0; lo + 4 <= 13; lo++)
            if (((y >> lo) & 0x1Fu) == 0x1Fu) { k++; break; }
    }
    return k;
}

static int cmd_flopdump(int nthreads, const char *prefix)
{
    Deal *deals = calloc(NCLASS, sizeof(Deal));
    for (int c = 0; c < NCLASS; c++) {
        int x = c / 13, y = c % 13, s1 = c & 3, s2 = (s1 + 1 + (c / 4) % 3) & 3, a, b;
        if (x == y)     { a = 4 * x + s1; b = 4 * x + s2; }
        else if (x > y) { a = 4 * x + s1; b = 4 * y + s1; }
        else            { a = 4 * y + s1; b = 4 * x + s2; }
        deals[c].n = 1; deals[c].id = (uint64_t)c;
        deals[c].cards[0] = a; deals[c].cards[1] = b;
    }
    spiel = 1;
    dump_flop = calloc((size_t)NCLASS * NFLOP52, sizeof(DumpFlop));
    printf("Flopdump n = 1: alle 169 Startklassen exakt\n");
    double t0 = now_sec();
    run_pool(deals, NCLASS, nthreads, NULL, NULL);

    char path[512];
    snprintf(path, sizeof path, "%s_klassen.csv", prefix);
    FILE *out = fopen(path, "w");
    if (!out) { fprintf(stderr, "Kann %s nicht schreiben\n", path); return 1; }
    fprintf(out, "class,hand,weight,pre_bas,t4,chk_bas,chk_bw,chk_wiz,denom\n");
    for (int c = 0; c < NCLASS; c++) {
        const Deal *d = &deals[c];
        int cl = hole_class(d->cards[0], d->cards[1]);
        fprintf(out, "%d,%c%c%c%c,%lld,%d,%lld,%lld,%lld,%lld,%lld\n", cl,
                RANKS[CARD_RANK(d->cards[0])], SUITS[CARD_SUIT(d->cards[0])], RANKS[CARD_RANK(d->cards[1])], SUITS[CARD_SUIT(d->cards[1])],
                (long long)basis.nhands[cl], d->pre_bas[0], (long long)d->t4[0], (long long)d->chk_bas[0],
                (long long)d->chk_bw[0], (long long)d->chk_wiz[0], (long long)d->denom);
    }
    fclose(out);

    snprintf(path, sizeof path, "%s_flop.csv", prefix);
    out = fopen(path, "w");
    if (!out) { fprintf(stderr, "Kann %s nicht schreiben\n", path); return 1; }
    fprintf(out, "class,h1,h2,f1,f2,f3,T,F,cat,S,bbet,a2,w1\n");
    for (int c = 0; c < NCLASS; c++) {
        const Deal *d = &deals[c];
        int ha = d->cards[0], hb = d->cards[1], cl = hole_class(ha, hb);
        int live[52], nd = 0, cr[13] = {0}, cs[4] = {0};
        for (int q = 0; q < 52; q++) if (q != ha && q != hb) live[nd++] = q;
        cr[CARD_RANK(ha)]++; cr[CARD_RANK(hb)]++; cs[CARD_SUIT(ha)]++; cs[CARD_SUIT(hb)]++;
        const DumpFlop *df = dump_flop + (size_t)c * NFLOP52;
        int f = 0;
        for (int z = 2; z < nd; z++)
            for (int y = 1; y < z; y++)
                for (int x = 0; x < y; x++, f++) {
                    int fc[3] = {live[x], live[y], live[z]}, bk;
                    flop_key(ha, hb, fc, cr, cs, &bk);
                    int c5[5] = {ha, hb, fc[0], fc[1], fc[2]};
                    int cat = EV_CAT(eval_cards(c5, 5));
                    int S = cat >= HC_STRAIGHT ? 0 : strassen_raenge(c5, 5);
                    fprintf(out, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%lld,%lld\n", cl, ha, hb, fc[0], fc[1], fc[2],
                            bk / FK_F, bk % FK_F, cat, S, df[f].bbet, (long long)df[f].a2, (long long)df[f].w1);
                }
    }
    fclose(out);
    printf("  geschrieben: %s_klassen.csv und %s_flop.csv, Laufzeit %.1f s\n", prefix, prefix, now_sec() - t0);
    free(dump_flop); dump_flop = NULL;
    free(deals);
    return 0;
}

/* ===================== Modus sim: ganze Runden ausspielen (Phase 5) ===================== */
/*
 * Phase 5 braucht die Verteilung des Ergebnisses einer Runde, nicht nur den Erwartungswert:
 * Streuung je Hand, Zusammenhang zwischen den Sitzen (gleiches Board, gleicher Dealer) und die
 * Verteilung fuer Sitzungsrechnungen. Hier wird deshalb wirklich gespielt: 2n Spielerkarten,
 * Board und Dealer zufaellig, jeder Sitz entscheidet nach seiner Strategie, abgerechnet wird
 * je Paarung direkt nach den Regeln (settle2). Alle Summen ganzzahlig in halben Antes.
 *
 * Strategien (alle Sitze spielen dieselbe, auf denselben Karten):
 *   basis_exakt   exakte Basisstrategie ohne Information (Tabellen aus basis_build)
 *   hand_ohne     Basis preflop, Flop und River nach den Regeln ohne Information
 *   hand_karte    Strategiekarte preflop, Flop und River nach den Regeln mit toten Karten
 *   hand_merk     Merkregel preflop, Flop und River nach den Regeln mit toten Karten
 *   karte_exakt   Strategiekarte preflop, danach exakte Basisstrategie
 *   wizard        Basis preflop, Flop und River nach den Regeln des Wizard of Odds
 *   fein_ohne     Verfeinerung: Preflop-Tabelle OHNE, feine Flop-Regel und River ohne Information
 *   fein_karte    Verfeinerung: Strategiekarte fuer Weiterspiel nach Regeln, feine Flop-Regel, River mit Information
 *   fein_merk     Verfeinerung: Merkregel fuer Weiterspiel nach Regeln, sonst wie fein_karte
 * Die Verfeinerung kommt aus einer zweiten Regeldatei und einer zweiten Preflop-Datei (ohne sie spielen die
 * drei fein-Strategien wie hand_ohne, hand_karte, hand_merk).
 *
 * Modus fit: zusaetzlich je Sitz und Zelle (Startklasse, tote eigene Karten, tote hoehere Karten) die
 * Differenz 4x minus Check mit Weiterspiel nach den feinen Regeln (mit Information), beides auf denselben
 * Karten ausgespielt, und je River-Zelle (verdecktes Paar, lebende Outs) der Wert von 1x gegen Fold.
 * Daraus passt analysis/verfeinerung.py die Preflop-Grenzen fuer das Weiterspiel nach Regeln an.
 * Die Differenz jeder Strategie zu basis_exakt wird gepaart mitgefuehrt: Der Erwartungswert
 * der Basis ist exakt bekannt, die Differenz streut viel weniger als das Ergebnis selbst.
 */
#define NSTRAT    9
#define SIM_OWN   7                /* tote eigene Karten 0..6 */
#define SIM_OVER  16               /* tote hoehere Karten 0..15, darueber gekappt */
#define SIM_HOFF  12               /* groesster Verlust eines Sitzes: 6 Antes */
#define SIM_HN    1024             /* Sitz: -12 .. +1011 halbe Antes */
#define SIM_TN    4096             /* Tisch: -12n .. , Rest im Ueberlauf */
#define SIM_CHUNK 65536            /* Runden je Arbeitspaket; Paket k haengt nur von (seed, n, k) ab */
static const char *STRAT_NAME[NSTRAT] = {"basis_exakt", "hand_ohne", "hand_karte", "hand_merk", "karte_exakt", "wizard",
                                         "fein_ohne", "fein_karte", "fein_merk"};

static uint8_t pre_karte[NCLASS][SIM_OWN];            /* 1 = 4x nach Strategiekarte */
static uint8_t pre_merk[NCLASS][SIM_OWN][SIM_OVER];   /* 1 = 4x nach Merkregel */
static Regeln  wiz;                                   /* Regeln des Wizard of Odds zum Vergleich */
static Regeln  regeln2;                               /* Verfeinerung: zweite Regeldatei */
static uint8_t pre_ohne2[NCLASS];                     /* Verfeinerung: 4x ohne Information */
static uint8_t pre_karte2[NCLASS][SIM_OWN];
static uint8_t pre_merk2[NCLASS][SIM_OWN][SIM_OVER];

#define FIT_NC (NCLASS * SIM_OWN * SIM_OVER)
typedef struct {
    int64_t pc[FIT_NC], ps[FIT_NC], pss[FIT_NC];      /* Preflop-Zelle: Anzahl, Summe, Quadratsumme von 4x - Check */
    int64_t rc[2][RK_O], rs[2][RK_O];                 /* River-Zelle: Anzahl, Summe von 1x - Fold */
} SimFit;

typedef struct {
    int64_t sx, sxx;               /* je Sitz: Summe und Quadratsumme des Ergebnisses */
    int64_t sXX;                   /* je Runde: Quadratsumme des Tischergebnisses (alle Sitze) */
    int64_t sd, sDD;               /* je Runde: Tischergebnis minus Tischergebnis von basis_exakt */
    int64_t sp, sPP;               /* je Runde: Tischergebnis minus Vergleichsstrategie (fein_* gegen hand_*) */
    int64_t act[4];                /* Sitze mit 4x, 2x, 1x, Fold */
    int64_t over_cnt, over_sum;    /* Tischergebnisse ausserhalb des Histogramms */
    int64_t hseat[SIM_HN], hteam[SIM_TN];
} SimAcc;

/* Preflop-Tabellen: Zeilen  KARTE / MERK  mit je einer Kette aus 0 und 1 (analysis/phase5_praxis.py),
 * in der Datei der Verfeinerung dazu  OHNE  (169 Zeichen, 4x ohne Information, analysis/verfeinerung.py) */
static int preflop_laden(const char *path, uint8_t *karte, uint8_t *merk, uint8_t *ohne)
{
    FILE *in = fopen(path, "r");
    if (!in) { fprintf(stderr, "Kann Preflop-Datei %s nicht oeffnen\n", path); return 1; }
    size_t cap = (size_t)NCLASS * SIM_OWN * SIM_OVER + 64;
    char *line = malloc(cap), name[16];
    int seen = 0;
    while (fgets(line, (int)cap, in)) {
        char *sp = strchr(line, ' ');
        if (!sp || sp - line > 15) continue;
        memcpy(name, line, (size_t)(sp - line)); name[sp - line] = 0;
        const char *bits = sp + 1;
        size_t len = strspn(bits, "01");
        uint8_t *dst = NULL; size_t want = 0;
        if (!strcmp(name, "KARTE")) { dst = karte; want = (size_t)NCLASS * SIM_OWN; seen |= 1; }
        if (!strcmp(name, "MERK"))  { dst = merk; want = (size_t)NCLASS * SIM_OWN * SIM_OVER; seen |= 2; }
        if (!strcmp(name, "OHNE") && ohne) { dst = ohne; want = NCLASS; seen |= 4; }
        if (!dst) continue;
        if (len != want) { fprintf(stderr, "Preflop-Datei %s: %s hat %zu statt %zu Zeichen\n", path, name, len, want); fclose(in); free(line); return 1; }
        for (size_t i = 0; i < want; i++) dst[i] = (uint8_t)(bits[i] == '1');
    }
    fclose(in); free(line);
    if (seen != (ohne ? 7 : 3)) { fprintf(stderr, "Preflop-Datei %s unvollstaendig\n", path); return 1; }
    return 0;
}

static void sim_chunk(int n, uint64_t seed, int64_t chunk, int rounds, SimAcc *acc, SimFit *fit)
{
    uint64_t s = mix64(seed + 0x9E3779B97F4A7C15ULL * (uint64_t)(n + 1));
    s = mix64(s ^ 0x5851F42D4C957F2DULL);                 /* anderer Strom als deal_cards */
    s = mix64(s + 0x9E3779B97F4A7C15ULL * (uint64_t)(chunk + 1));
    int deck[52];
    for (int i = 0; i < 52; i++) deck[i] = i;
    const int nc = 2 * n, toff = SIM_HOFF * n;

    for (int r = 0; r < rounds; r++) {
        for (int i = 0; i < nc + 7; i++) {                /* Teil-Mischen: jede Startordnung ist recht */
            int j = i + rng_below(&s, 52 - i);
            int t = deck[i]; deck[i] = deck[j]; deck[j] = t;
        }
        const int *cards = deck, *bd = deck + nc;         /* bd[0..2] Flop, bd[3] Turn, bd[4] River */
        int cr[13] = {0}, cs[4] = {0};
        char isp[52] = {0}, isb[52] = {0};
        for (int i = 0; i < nc; i++) { cr[CARD_RANK(cards[i])]++; cs[CARD_SUIT(cards[i])]++; isp[cards[i]] = 1; }
        unsigned bs[4] = {0, 0, 0, 0};
        for (int i = 0; i < 5; i++) { bs[CARD_SUIT(bd[i])] |= 1u << CARD_RANK(bd[i]); isb[bd[i]] = 1; }
        unsigned brm = bs[0] | bs[1] | bs[2] | bs[3];
        uint32_t vboard = eval_masks(bs[0], bs[1], bs[2], bs[3]);
        uint32_t dv;
        {
            unsigned q[4] = {bs[0], bs[1], bs[2], bs[3]};
            q[CARD_SUIT(bd[5])] |= 1u << CARD_RANK(bd[5]); q[CARD_SUIT(bd[6])] |= 1u << CARD_RANK(bd[6]);
            dv = eval_masks(q[0], q[1], q[2], q[3]);
        }
        int sb[5] = {bd[0], bd[1], bd[2], bd[3], bd[4]}, sf[3] = {bd[0], bd[1], bd[2]};
        for (int i = 1; i < 5; i++) { int t = sb[i], j = i; while (j > 0 && sb[j - 1] > t) { sb[j] = sb[j - 1]; j--; } sb[j] = t; }
        for (int i = 1; i < 3; i++) { int t = sf[i], j = i; while (j > 0 && sf[j - 1] > t) { sf[j] = sf[j - 1]; j--; } sf[j] = t; }
        const int fidx = flop52_index(sf[0], sf[1], sf[2]);
        const uint8_t *row = basis.rivercall + (size_t)board52_index(sb[0], sb[1], sb[2], sb[3], sb[4]) * FROW;

        uint32_t o6[52];                                   /* Board + eine Karte, erst bei Bedarf */
        int have_o6 = 0;
        int X[NSTRAT] = {0};

        for (int pl = 0; pl < n; pl++) {
            int ha = cards[2 * pl], hb = cards[2 * pl + 1];
            int r1 = CARD_RANK(ha), r2 = CARD_RANK(hb), hi = r1 > r2 ? r1 : r2;
            int hidx = ha < hb ? hole_index(ha, hb) : hole_index(hb, ha);
            int cls = hole_class(ha, hb);
            int own = r1 == r2 ? cr[r1] - 2 : cr[r1] + cr[r2] - 2, over = 0;
            for (int q = hi + 1; q < 13; q++) over += cr[q];
            if (own > SIM_OWN - 1) own = SIM_OWN - 1;
            if (over > SIM_OVER - 1) over = SIM_OVER - 1;
            int b4 = basis.pre4[cls], k4 = pre_karte[cls][own], m4 = pre_merk[cls][own][over];
            int o2 = pre_ohne2[cls], k4b = pre_karte2[cls][own], m4b = pre_merk2[cls][own][over];
            int pre[NSTRAT] = {b4, b4, k4, m4, k4, b4, o2, k4b, m4b}, fl[NSTRAT] = {0}, rv[NSTRAT] = {0};
            int hp = 0, ol = 0;

            unsigned q[4] = {bs[0], bs[1], bs[2], bs[3]};
            q[CARD_SUIT(ha)] |= 1u << r1; q[CARD_SUIT(hb)] |= 1u << r2;
            uint32_t v = eval_masks(q[0], q[1], q[2], q[3]);

            if (fit || !(b4 && k4 && m4 && o2 && k4b && m4b)) {
                int bk, key = flop_key(ha, hb, bd, cr, cs, &bk);
                int bbet = basis_flopbet(fidx, hidx), bcall = (row[hidx >> 3] >> (hidx & 7)) & 1;
                if (!have_o6) {
                    for (int c = 0; c < 52; c++) {
                        if (isb[c]) continue;
                        unsigned t[4] = {bs[0], bs[1], bs[2], bs[3]};
                        t[CARD_SUIT(c)] |= 1u << CARD_RANK(c);
                        o6[c] = eval_masks(t[0], t[1], t[2], t[3]);
                    }
                    have_o6 = 1;
                }
                unsigned pa = 1u << r1, pb = 1u << r2;
                hp = pa == pb || ((pa | pb) & brm) || (EV_CAT(v) >= HC_STRAIGHT && v > vboard);
                int od = 0;
                for (int c = 0; c < 52; c++) {
                    if (isb[c] || c == ha || c == hb || o6[c] <= v) continue;
                    if (isp[c]) od++; else ol++;
                }
                fl[0] = bbet; fl[1] = regeln.flop_w[bk]; fl[2] = fl[3] = regeln.flop_i[key]; fl[4] = bbet; fl[5] = wiz.flop_w[bk];
                rv[0] = bcall; rv[1] = regeln.river_w[hp][ol + od]; rv[2] = rv[3] = regeln.river_i[hp][ol];
                rv[4] = bcall; rv[5] = wiz.river_w[hp][ol + od];
                fl[6] = flop_regel(&regeln2, 0, bk, key, ha, hb, bd, isp);
                fl[7] = fl[8] = flop_regel(&regeln2, 1, bk, key, ha, hb, bd, isp);
                rv[6] = regeln2.river_w[hp][ol + od]; rv[7] = rv[8] = regeln2.river_i[hp][ol];
            }
            int x4 = settle2(v, dv, 4), x2 = settle2(v, dv, 2), x1 = settle2(v, dv, 1);
            if (fit) {
                int xc = fl[7] ? x2 : rv[7] ? x1 : -4, cell = (cls * SIM_OWN + own) * SIM_OVER + over;
                int64_t dd = x4 - xc;
                fit->pc[cell]++; fit->ps[cell] += dd; fit->pss[cell] += dd * dd;
                if (!k4 && !fl[7]) { fit->rc[hp][ol]++; fit->rs[hp][ol] += x1 + 4; }
            }
            for (int st = 0; st < NSTRAT; st++) {
                int a = pre[st] ? 0 : fl[st] ? 1 : rv[st] ? 2 : 3;
                int x = a == 0 ? x4 : a == 1 ? x2 : a == 2 ? x1 : -4;
                SimAcc *A = &acc[st];
                A->sx += x; A->sxx += (int64_t)x * x; A->act[a]++; A->hseat[x + SIM_HOFF]++;
                X[st] += x;
            }
        }
        for (int st = 0; st < NSTRAT; st++) {
            SimAcc *A = &acc[st];
            int64_t d = X[st] - X[0];
            int64_t e = X[st] - X[st >= 6 ? st - 5 : 0];
            A->sXX += (int64_t)X[st] * X[st]; A->sd += d; A->sDD += d * d; A->sp += e; A->sPP += e * e;
            if (X[st] + toff < SIM_TN) A->hteam[X[st] + toff]++;
            else { A->over_cnt++; A->over_sum += X[st]; }
        }
    }
}

typedef struct { int n; uint64_t seed; int64_t rounds, nchunks, next, done; SimAcc *total; SimFit *fit; } SimPool;

static void *sim_worker(void *arg)
{
    SimPool *pool = (SimPool *)arg;
    SimAcc *acc = calloc(NSTRAT, sizeof(SimAcc));
    SimFit *fit = pool->fit ? calloc(1, sizeof(SimFit)) : NULL;
    for (;;) {
        pthread_mutex_lock(&lock);
        int64_t k = pool->next++;
        pthread_mutex_unlock(&lock);
        if (k >= pool->nchunks) break;
        int64_t left = pool->rounds - k * SIM_CHUNK;
        sim_chunk(pool->n, pool->seed, k, (int)(left < SIM_CHUNK ? left : SIM_CHUNK), acc, fit);
        pthread_mutex_lock(&lock);
        pool->done++;
        if (pool->done % 16 == 0) { fprintf(stderr, "\r  %lld / %lld Pakete", (long long)pool->done, (long long)pool->nchunks); fflush(stderr); }
        pthread_mutex_unlock(&lock);
    }
    pthread_mutex_lock(&lock);
    for (int st = 0; st < NSTRAT; st++) {
        int64_t *dst = (int64_t *)&pool->total[st], *src = (int64_t *)&acc[st];
        for (size_t i = 0; i < sizeof(SimAcc) / sizeof(int64_t); i++) dst[i] += src[i];
    }
    if (fit) {
        int64_t *dst = (int64_t *)pool->fit, *src = (int64_t *)fit;
        for (size_t i = 0; i < sizeof(SimFit) / sizeof(int64_t); i++) dst[i] += src[i];
    }
    pthread_mutex_unlock(&lock);
    free(acc); free(fit);
    return NULL;
}

static int cmd_sim(int n, int64_t rounds, int nthreads, uint64_t seed, const char *prefix, int mitfit)
{
    double t0 = now_sec();
    SimPool pool = {n, seed, rounds, (rounds + SIM_CHUNK - 1) / SIM_CHUNK, 0, 0, calloc(NSTRAT, sizeof(SimAcc)),
                    mitfit ? calloc(1, sizeof(SimFit)) : NULL};
    pthread_t th[64];
    for (int t = 0; t < nthreads; t++) pthread_create(&th[t], NULL, sim_worker, &pool);
    for (int t = 0; t < nthreads; t++) pthread_join(th[t], NULL);
    fprintf(stderr, "\r                                   \r");

    char path[512];
    snprintf(path, sizeof path, "%s_sim_n%02d.csv", prefix, n);
    FILE *out = fopen(path, "w");
    if (!out) { fprintf(stderr, "Kann %s nicht schreiben\n", path); return 1; }
    fprintf(out, "n,seed,rounds,strategy,sum_x,sum_xx,sum_XX,sum_d,sum_DD,n_4x,n_2x,n_1x,n_fold,team_overflow,team_overflow_sum,sum_p,sum_PP\n");
    const double R = (double)rounds, S = R * n;
    printf("Simulation n = %d: %lld Runden (%lld Haende), seed %llu, %.1f s. Werte in Antes je Hand.\n",
           n, (long long)rounds, (long long)(rounds * n), (unsigned long long)seed, now_sec() - t0);
    printf("  %-12s %10s %9s %8s %9s %9s %9s  %6s %6s %6s %6s\n", "Strategie", "EV", "(SE)", "SD Hand", "SD Tisch",
           "EV-Basis", "(SE)", "4x", "2x", "1x", "Fold");
    for (int st = 0; st < NSTRAT; st++) {
        const SimAcc *A = &pool.total[st];
        fprintf(out, "%d,%llu,%lld,%s,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld\n", n, (unsigned long long)seed,
                (long long)rounds, STRAT_NAME[st], (long long)A->sx, (long long)A->sxx, (long long)A->sXX, (long long)A->sd,
                (long long)A->sDD, (long long)A->act[0], (long long)A->act[1], (long long)A->act[2], (long long)A->act[3],
                (long long)A->over_cnt, (long long)A->over_sum, (long long)A->sp, (long long)A->sPP);
        /* Stichprobeneinheit ist die Runde: die Sitze teilen sich Board und Dealer */
        double mX = (double)A->sx / R, vX = ((double)A->sXX - R * mX * mX) / (R - 1);
        double ms = (double)A->sx / S, vs = ((double)A->sxx - S * ms * ms) / (S - 1);
        double mD = (double)A->sd / R, vD = ((double)A->sDD - R * mD * mD) / (R - 1);
        printf("  %-12s %+10.6f %9.6f %8.4f %9.4f %+9.6f %9.6f  %5.2f%% %5.2f%% %5.2f%% %5.2f%%\n", STRAT_NAME[st],
               ms / 2, sqrt(vX / R) / n / 2, sqrt(vs) / 2, sqrt(vX) / 2, mD / n / 2, sqrt(vD / R) / n / 2,
               100.0 * (double)A->act[0] / S, 100.0 * (double)A->act[1] / S, 100.0 * (double)A->act[2] / S, 100.0 * (double)A->act[3] / S);
    }
    fclose(out);
    {
        const SimAcc *A = &pool.total[0];
        double mX = (double)A->sx / R, vX = ((double)A->sXX - R * mX * mX) / (R - 1);
        printf("  Gegenprobe basis_exakt: Soll -0.021850, Abweichung %+.2f SE\n", (mX / n / 2 + 0.021850) / (sqrt(vX / R) / n / 2));
        for (int st = 6; st < NSTRAT; st++) {
            const SimAcc *B = &pool.total[st];
            double mP = (double)B->sp / R, vP = ((double)B->sPP - R * mP * mP) / (R - 1);
            printf("  %-12s minus %-12s %+.6f Antes je Hand (SE %.6f)\n", STRAT_NAME[st], STRAT_NAME[st - 5], mP / n / 2, sqrt(vP / R) / n / 2);
        }
    }

    snprintf(path, sizeof path, "%s_hist_n%02d.csv", prefix, n);
    out = fopen(path, "w");
    if (!out) { fprintf(stderr, "Kann %s nicht schreiben\n", path); return 1; }
    fprintf(out, "n,strategy,unit,half_antes,count\n");
    for (int st = 0; st < NSTRAT; st++) {
        for (int i = 0; i < SIM_HN; i++)
            if (pool.total[st].hseat[i]) fprintf(out, "%d,%s,seat,%d,%lld\n", n, STRAT_NAME[st], i - SIM_HOFF, (long long)pool.total[st].hseat[i]);
        for (int i = 0; i < SIM_TN; i++)
            if (pool.total[st].hteam[i]) fprintf(out, "%d,%s,table,%d,%lld\n", n, STRAT_NAME[st], i - SIM_HOFF * n, (long long)pool.total[st].hteam[i]);
    }
    fclose(out);
    if (pool.fit) {
        /* Summen fuer die Anpassung der Preflop-Grenzen und der River-Schwelle (halbe Antes) */
        snprintf(path, sizeof path, "%s_fit_n%02d.csv", prefix, n);
        out = fopen(path, "w");
        if (!out) { fprintf(stderr, "Kann %s nicht schreiben\n", path); return 1; }
        fprintf(out, "kind,a,b,c,count,sum,sumsq\n");
        for (int c = 0; c < NCLASS; c++)
            for (int o = 0; o < SIM_OWN; o++)
                for (int h = 0; h < SIM_OVER; h++) {
                    int cell = (c * SIM_OWN + o) * SIM_OVER + h;
                    if (pool.fit->pc[cell])
                        fprintf(out, "pre,%d,%d,%d,%lld,%lld,%lld\n", c, o, h, (long long)pool.fit->pc[cell],
                                (long long)pool.fit->ps[cell], (long long)pool.fit->pss[cell]);
                }
        for (int hp = 0; hp < 2; hp++)
            for (int o = 0; o < RK_O; o++)
                if (pool.fit->rc[hp][o])
                    fprintf(out, "river,%d,%d,0,%lld,%lld,0\n", hp, o, (long long)pool.fit->rc[hp][o], (long long)pool.fit->rs[hp][o]);
        fclose(out);
        free(pool.fit);
    }
    free(pool.total);
    return 0;
}

/* ===================== main ===================== */

static int usage(void)
{
    fprintf(stderr,
        "Aufruf:\n"
        "  uth_collusion test [quick|full] [threads]\n"
        "  uth_collusion check <n> [seed] [stichproben] [regeldatei]\n"
        "  uth_collusion run <n> <anzahl | =ziel> [threads] [seed] [csv] [regeldatei]\n"
        "  uth_collusion hist <n> <anzahl> [threads] [seed] [praefix] [regeldatei]\n"
        "  uth_collusion regeltest [threads] [regeldatei]\n"
        "  uth_collusion flopdump <threads> <regeldatei> <praefix>\n"
        "  uth_collusion sim <n> <runden> [threads] [seed] [praefix] [regeldatei] [preflopdatei]\n"
        "                    [regeldatei2] [preflopdatei2] [fit]     (Datei \"-\" = keine)\n");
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
    regeln_wizard();

    if (!strcmp(argv[1], "hist")) {
        if (argc < 4) return usage();
        int n = atoi(argv[2]), ndeals = atoi(argv[3]);
        if (n < 1 || n > MAXN || ndeals < NBATCH) { fprintf(stderr, "n zwischen 1 und %d, mindestens %d Verteilungen\n", MAXN, NBATCH); return 2; }
        int nthreads = clamp_threads(argc > 4 ? atoi(argv[4]) : 8);
        uint64_t seed = argc > 5 ? strtoull(argv[5], NULL, 10) : 1;
        const char *prefix = argc > 6 ? argv[6] : "results/hist";
        if (argc > 7 && regeln_laden(argv[7])) return 1;
        basis_build(nthreads);
        return cmd_hist(n, ndeals, nthreads, seed, prefix);
    }
    if (!strcmp(argv[1], "sim")) {
        if (argc < 4) return usage();
        int n = atoi(argv[2]);
        int64_t rounds = strtoll(argv[3], NULL, 10);
        if (n < 1 || n > MAXN || rounds < 2) { fprintf(stderr, "n zwischen 1 und %d, mindestens 2 Runden\n", MAXN); return 2; }
        int nthreads = clamp_threads(argc > 4 ? atoi(argv[4]) : 8);
        uint64_t seed = argc > 5 ? strtoull(argv[5], NULL, 10) : 1;
        const char *prefix = argc > 6 ? argv[6] : "results/phase5";
        wiz = regeln;                                  /* main hat regeln_wizard() schon aufgerufen */
        #define ARG(i) (argc > (i) && strcmp(argv[i], "-") ? argv[i] : NULL)
        if (ARG(7) && regeln_laden(argv[7])) return 1;
        Regeln eins = regeln;
        if (ARG(9) && regeln_laden(argv[9])) return 1;
        regeln2 = ARG(9) ? regeln : eins;
        regeln = eins;
        basis_build(nthreads);
        for (int c = 0; c < NCLASS; c++)               /* ohne Preflop-Datei: Karte und Merkregel = Basis */
            for (int o = 0; o < SIM_OWN; o++) {
                pre_karte[c][o] = basis.pre4[c];
                for (int h = 0; h < SIM_OVER; h++) pre_merk[c][o][h] = basis.pre4[c];
            }
        if (ARG(8) && preflop_laden(argv[8], &pre_karte[0][0], &pre_merk[0][0][0], NULL)) return 1;
        memcpy(pre_karte2, pre_karte, sizeof pre_karte);
        memcpy(pre_merk2, pre_merk, sizeof pre_merk);
        memcpy(pre_ohne2, basis.pre4, sizeof pre_ohne2);
        if (ARG(10) && preflop_laden(argv[10], &pre_karte2[0][0], &pre_merk2[0][0][0], pre_ohne2)) return 1;
        int mitfit = argc > 11 && !strcmp(argv[11], "fit");
        #undef ARG
        return cmd_sim(n, rounds, nthreads, seed, prefix, mitfit);
    }
    if (!strcmp(argv[1], "regeltest")) {
        int nthreads = clamp_threads(argc > 2 ? atoi(argv[2]) : 8);
        if (argc > 3 && regeln_laden(argv[3])) return 1;
        basis_build(nthreads);
        return cmd_regeltest(nthreads);
    }
    if (!strcmp(argv[1], "flopdump")) {
        if (argc < 5) return usage();
        int nthreads = clamp_threads(atoi(argv[2]));
        if (regeln_laden(argv[3])) return 1;
        basis_build(nthreads);
        return cmd_flopdump(nthreads, argv[4]);
    }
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
        return cmd_check(n, seed, nsamples, argc > 5 ? argv[5] : NULL);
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
        if (argc > 7) {                                /* Regeldatei: spielbare Regeln mitrechnen */
            if (regeln_laden(argv[7])) return 1;
            spiel = 1;
        }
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
