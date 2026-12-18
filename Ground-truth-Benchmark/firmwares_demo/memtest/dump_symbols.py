import json
import sys
from elftools.elf.elffile import ELFFile

ELF_PATH = "memtest.elf-r"
MAP_PATH = "map_hex.json"
OUT_PATH = "memtest_addrs.yml"
NEW_BASE = 0x08100000
BASE_ADDRESS = 134217728

# Export relocated symbols for HAL-Fuzz handlers and selected functions.
TARGET_FUNCTIONS = [
    # Handlers from stm32_udp_echo_server.yml
    "BSP_IO_ConfigPin", "udp_next_iss",
    "I2C_WaitOnFlagUntilTimeout", "I2C_WaitOnMasterAddressFlagUntilTimeout",
    "I2C_WaitOnTXEFlagUntilTimeout", "I2C_WaitOnBTFFlagUntilTimeout",
    "I2C_WaitOnRXNEFlagUntilTimeout",
    "HAL_ETH_TransmitFrame", "HAL_ETH_GetReceivedFrame",
    "HAL_ETH_WritePHYRegister", "HAL_ETH_ReadPHYRegister",
    "iprintf", "BSP_LED_Init", "HAL_NVIC_SetPriority", "BSP_IO_Init",
    "HAL_GetTick",
    # Handlers from stm32f4_hal.yml
    "HAL_Init", "HAL_InitTick", "SystemClock_Config", "SystemInit",
    "HAL_RCC_ClockConfig", "HAL_RCC_OscConfig", "HAL_PWREx_EnableOverDrive",
    "HAL_SYSTICK_Config", "HAL_SYSTICK_CLKSourceConfig",
    "HAL_TIM_ConfigClockSource", "HAL_TIMEx_MasterConfigSynchronization",
    "HAL_TIM_Base_Start_IT", "HAL_TIM_Base_Stop_IT", "HAL_TIM_IRQHandler",
    "HAL_Delay", "delay_ms", "HAL_TIM_PWM_Init", "HAL_TIM_PWM_ConfigChannel",
    "HAL_TIM_PWM_Start", "HAL_TIMEx_ConfigBreakDeadTime",
    "HAL_ETH_Init", "wifi_init", "wifi_wakeup", "Wifi_SysTick_Isr",
    "Wifi_TIM_Handler", "wifi_socket_server_open", "wifi_socket_server_write",
    "wifi_ap_start", "Receive_Data", "UART_WaitOnFlagUntilTimeout",
    "HAL_I2C_Init", "HAL_I2C_Mem_Read", "HAL_I2C_Mem_Write",
    "HAL_GPIO_Init", "HAL_GPIO_WritePin",
    "HAL_UART_Init", "HAL_UART_Receive_IT", "HAL_UART_Transmit",
    "HAL_UART_IRQHandler", "HAL_ADCEx_Calibration_Start",
    # Additional functions for tracing and analysis
    "main", "test_finished", "bof", "udp_echoserver_init", "udp_echoserver_receive_callback",
    "mfxstm32l152_ReadID",
]


def main():
    with open(MAP_PATH) as f:
        map_hex = json.load(f)
    with open(ELF_PATH, "rb") as f:
        elf = ELFFile(f)
        symtab = elf.get_section_by_name(".symtab")
        if symtab is None:
            sys.exit("Error: .symtab missing in " + ELF_PATH)
        symbols = list(symtab.iter_symbols())

    def new_addr_for(clean):
        v = map_hex.get(hex(clean))
        return None if v is None else NEW_BASE + v + 1

    # ---- entry point (Reset_Handler, fallback _start) ----
    entry = None
    for ename in ("Reset_Handler", "_start"):
        sym = [s for s in symbols if s.name == ename]
        if sym:
            entry = new_addr_for(sym[0]["st_value"] & ~1)
            if entry is not None:
                break
    if entry is None:
        sys.exit("Error: Reset_Handler or _start missing from the ELF or map_hex.json")

    lines = ["architecture: ARMCortexM",
             "base_address: %d" % BASE_ADDRESS,
             "entry_point: %d" % entry,
             "symbols:"]

    # Original symbols
    for sym in sorted(symbols, key=lambda s: s["st_value"]):
        name = sym.name
        addr = sym["st_value"]
        if not name or name.startswith("$") or addr == 0:
            continue
        if sym["st_info"]["type"] == "STT_FUNC":
            addr |= 1
        lines.append("  %d: %s" % (addr, name))

    # Relocated symbols with the _new suffix
    targets = TARGET_FUNCTIONS
    if "--all" in sys.argv:   # Include every mapped function.
        targets = [s.name for s in symbols
                   if s["st_info"]["type"] == "STT_FUNC" and s["st_value"] != 0]
    if "test_finished" not in targets:
        targets.append("test_finished")
    missing = []
    for fname in targets:
        fname = fname.strip()
        sym = [s for s in symbols if s.name == fname]
        if not sym and fname == "test_finished":
            # Support older builds that lack the test_finished label.
            from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
            run_sym = [s for s in symbols if s.name == "run"]
            main_sym = [s for s in symbols if s.name == "main"]
            if not run_sym or not main_sym:
                sys.exit("Cannot locate the return address for main")
            start = run_sym[0]["st_value"] & ~1
            with open(ELF_PATH, "rb") as source:
                old_elf = ELFFile(source)
                text = old_elf.get_section_by_name(".text")
                offset = start - text["sh_addr"]
                code = text.data()[offset:offset + 4]
            decoder = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
            decoder.detail = True
            call = next(iter(decoder.disasm(code, start)), None)
            if (call is None or call.mnemonic != "bl" or
                    call.operands[0].imm != (main_sym[0]["st_value"] & ~1)):
                sys.exit("Expected a call to main at the run label")
            finished = start + call.size
            relocated = new_addr_for(finished)
            if relocated is None:
                sys.exit("Return address for main missing from map_hex.json")
            lines.append("  %d: test_finished" % (finished | 1))
            lines.append("  %d: test_finished_new" % relocated)
            continue
        if not sym:
            missing.append(fname + " (missing symbol)")
            continue
        na = new_addr_for(sym[0]["st_value"] & ~1)
        if na is None:
            missing.append(fname + " (not in map_hex.json)")
            continue
        lines.append("  %d: %s_new" % (na, fname))

    with open(OUT_PATH, "w") as f:
        f.write("\n".join(lines) + "\n")

    print("Wrote %s" % OUT_PATH)
    print("entry_point: %d  (%s)" % (entry, hex(entry)))
    print("Original symbols: %d, relocated symbols: %d" % (
        sum(1 for l in lines if not l.endswith("_new")) - 4,
        sum(1 for l in lines if l.endswith("_new"))))
    if missing:
        print("Warning: skipped the following symbols. Some handlers are absent from this firmware.")
        for m in missing:
            print("  - " + m)


if __name__ == "__main__":
    main()
