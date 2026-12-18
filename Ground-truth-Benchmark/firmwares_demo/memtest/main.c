#include "lwip/mem.h"
#include <stdint.h>

#define SCEN_CLEAN 0
#define SCEN_OOB   1   // write past the end
#define SCEN_UNDER 2   // write before the beginning
#define SCEN_UAF   3   // write after mem_free
#define SCEN_REUSE 4   // free + malloc + write

volatile int scenario = SCEN_CLEAN;

extern int iprintf(const char *fmt, ...);

int main(void) {
    mem_init();
    iprintf("[memtest] mem_init ok\n");

    uint8_t *p = (uint8_t *)mem_malloc(64);
    iprintf("[memtest] mem_malloc ok\n");
    if (p) {
        for (int i = 0; i < 64; i++) ((volatile uint8_t *)p)[i] = (uint8_t)i;
        iprintf("[memtest] write in-bounds ok\n");
        if (scenario == SCEN_OOB) {
            iprintf("[memtest] NOW writing p[64] (back redzone)...\n");
            ((volatile uint8_t *)p)[64] = 0xAA;
            iprintf("[memtest] ERROR: violation NOT detected!\n");
        } else if (scenario == SCEN_UNDER) {
            iprintf("[memtest] NOW writing p[-1] (front redzone)...\n");
            ((volatile uint8_t *)p)[-1] = 0xAA;
            iprintf("[memtest] ERROR: violation NOT detected!\n");
        } else if (scenario == SCEN_UAF) {
            iprintf("[memtest] NOW mem_free + write (UAF)...\n");
            mem_free(p);
            ((volatile uint8_t *)p)[0] = 0xBB;
            iprintf("[memtest] ERROR: violation NOT detected!\n");
        } else if (scenario == SCEN_REUSE) {
            iprintf("[memtest] NOW mem_free + mem_malloc + write...\n");
            mem_free(p);
            p = (uint8_t *)mem_malloc(64);
            if (p) {
                p[0] = 1;
                iprintf("[memtest] write after new allocation ok\n");
                return 1;
            } else {
                iprintf("[memtest] new allocation failed\n");
                return -1;
            }

        }
    } else {
        iprintf("memory allocation error");
        return -1;
    }
    iprintf("[memtest] done\n");
    return 0;
}
