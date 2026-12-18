.syntax unified
.cpu cortex-m3
.thumb
.section .isr_vector,"a",%progbits
.global g_pfnVectors
g_pfnVectors:
  .word _estack
  .word Reset_Handler
  .word Default_Handler   /* NMI */
  .word Default_Handler   /* HardFault */
  .rept 12
  .word Default_Handler
  .endr
.section .text
.thumb_func
.global Reset_Handler
Reset_Handler:
  ldr   sp, =_estack
  ldr   r0, =_sdata
  ldr   r1, =_edata
  ldr   r2, =_sidata
copy: cmp   r0, r1
      bge   zero
      ldr   r3, [r2], #4
      str   r3, [r0], #4
      b     copy
zero: ldr   r0, =_sbss
      ldr   r1, =_ebss
      movs  r2, #0
zb:   cmp   r0, r1
      bge   run
      str   r2, [r0], #4
      b     zb
run:  bl    main
.thumb_func
.global test_finished
test_finished:
      b     .
.thumb_func
.global Default_Handler
Default_Handler:
  b     .
