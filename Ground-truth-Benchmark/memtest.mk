# Build each memtest firmware in its own directory, using the bundled lwIP sources.
CC := arm-none-eabi-gcc
THIRD_PARTY := $(dir $(lastword $(MAKEFILE_LIST)))third_party
LWIP_SRC := lwip/src/core/mem.c
LWIP_INC := lwip/src/include

CFLAGS := -mcpu=cortex-m3 -mthumb -O1 -g3 -std=gnu99 -Wall \
          -ffunction-sections -fdata-sections -fdebug-prefix-map="$(CURDIR)=."
CPPFLAGS := -I. -I"$(THIRD_PARTY)/$(LWIP_INC)" -fdebug-prefix-map="$(THIRD_PARTY)/lwip=./lwip"
LDFLAGS := -T STM32L152RE.ld -nostdlib -Wl,--gc-sections
OBJS := main.o libc_min.o mini_iprintf.o mem.o startup.o

.PHONY: all clean
all: memtest.elf

memtest.elf: $(OBJS) STM32L152RE.ld
	$(CC) $(CFLAGS) $(OBJS) $(LDFLAGS) -o $@

# Keep the original lwIP debug paths and write mem.o next to this firmware.
mem.o: $(THIRD_PARTY)/$(LWIP_SRC)
	cd "$(THIRD_PARTY)" && $(CC) $(CFLAGS) -fdebug-prefix-map="$(abspath $(THIRD_PARTY))=." \
		-I"$(CURDIR)" -I./$(LWIP_INC) -c $(LWIP_SRC) -o "$(CURDIR)/$@"

main.o mem.o: lwipopts.h arch/cc.h arch/arch.h

%.o: %.c
	$(CC) $(CFLAGS) $(CPPFLAGS) -c $< -o $@

%.o: %.s
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	$(RM) $(OBJS) memtest.elf
