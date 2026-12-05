#include "eval.h"

uint8_t  ev_straight[8192];
uint8_t  ev_hibit[8192];
uint8_t  ev_pop[8192];
uint16_t ev_top[6][8192];

void eval_init(void)
{
    for (unsigned m = 0; m < 8192; m++) {
        int pop = 0, hi = 0;
        for (int b = 0; b < 13; b++)
            if (m & (1u << b)) { pop++; hi = b; }
        ev_pop[m] = (uint8_t)pop;
        ev_hibit[m] = (uint8_t)hi;

        /* die n hoechsten Bits */
        for (int n = 0; n <= 5; n++) {
            unsigned out = 0; int k = 0;
            for (int b = 12; b >= 0 && k < n; b--)
                if (m & (1u << b)) { out |= 1u << b; k++; }
            ev_top[n][m] = (uint16_t)out;
        }

        /* Strasse: fuenf aufeinanderfolgende Raenge, hoechste zuerst suchen */
        ev_straight[m] = 0;
        for (int h = 12; h >= 4; h--) {
            unsigned need = 0x1Fu << (h - 4);
            if ((m & need) == need) { ev_straight[m] = (uint8_t)(h + 1); break; }
        }
        /* Wheel A-2-3-4-5: Ass (Bit 12) + Bits 0..3, hoechste Karte ist die 5 (Rang 3) */
        if (!ev_straight[m] && (m & 0x100Fu) == 0x100Fu) ev_straight[m] = 3 + 1;
    }
}
