// The program of test_a32_thumb.py (A32 and Thumb-2 code that call each other; no game code). Its bytes are in the test, made with LLVM:
//   clang -target armv8a-none-eabi -c a32_thumb_prog.s -o p.o && ld.lld --image-base=0 -Ttext=0x40 -e main p.o -o p.elf && llvm-objcopy -O binary -j .text p.elf p.bin
    .syntax unified
    .arch armv8-a
    .fpu crypto-neon-fp-armv8
    .text
    .arm
    .global main
main:                       // r0 = n: the sum of what each Thumb piece gives
    push {r4-r8, lr}
    mov r4, r0
    mov r5, #0
    mov r6, #0
1:  mov r0, r6
    mov r1, r4
    blx pieces              // ARM -> Thumb, direct
    eor r5, r0, r5, ror #7
    add r6, r6, #1
    cmp r6, #12
    blo 1b
    ldr r3, 2f
    mov r0, r4
    blx r3                  // ARM -> Thumb through a pointer (odd)
    eor r0, r0, r5
    pop {r4-r8, pc}
2:  .word fact
    .type arm_leaf, %function
arm_leaf:                   // called from Thumb only
    add r0, r0, r0, lsl #3
    sub r0, r0, #5
    bx lr
    .type arm_calls_thumb, %function
arm_calls_thumb:            // its call is found only once the walk of the Thumb code has led here
    push {r4, lr}
    blx leaf2
    add r0, r0, #100
    pop {r4, pc}
    .thumb
    .thumb_func
    .type pieces, %function
pieces:                     // r0 = which, r1 = n
    push {r4, r5, r7, lr}
    mov r4, r1
    cmp r0, #11
    bhi 90f
    tbb [pc, r0]
t0: .byte (10f - t0) / 2, (11f - t0) / 2, (12f - t0) / 2, (13f - t0) / 2, (14f - t0) / 2, (15f - t0) / 2
    .byte (16f - t0) / 2, (17f - t0) / 2, (18f - t0) / 2, (19f - t0) / 2, (20f - t0) / 2, (21f - t0) / 2
10: movs r0, #0             // a loop closed by cbz / cbnz
    adds r4, #1
1:  cbz r4, 2f
    adds r0, r0, r4
    subs r4, #1
    cbnz r4, 3f
    b 2f
3:  b 1b
2:  pop {r4, r5, r7, pc}
11: cmp r4, #4              // an IT block with both halves
    itte ge
    subge.w r0, r4, #3
    lslge r0, r0, #2
    rsblt r0, r4, #90
    pop {r4, r5, r7, pc}
12: mov r0, r4
    blx arm_leaf            // Thumb -> ARM, direct
    pop {r4, r5, r7, pc}
13: mov r0, r4
    bl fact
    pop {r4, r5, r7, pc}
14: and r0, r4, #7          // tbh with its table elsewhere
    cmp r0, #3
    bhs.w 90f
    adr.w r1, t1
    tbh [r1, r0, lsl #1]
h0:
c0: movs r0, #17
    b 91f
c1: movw r0, #0x1234
    movt r0, #0xabcd
    b.w 91f
c2: mvn r0, #0x00ff00ff
    pop.w {r4, r5, r7, pc}
15: sub sp, #16             // strd / ldrd with any registers, writeback, sp-relative
    add r5, sp, #4
    mvn r1, r4
    strd r4, r1, [r5], #4
    ldrd r1, r0, [r5, #-4]!
    str r1, [sp, #12]
    ldrh.w r1, [sp, #12]
    add.w r0, r0, r1, lsl #3
    ldrsb r1, [r5, #1]
    orn r0, r0, r1
    add sp, #16
    pop {r4, r5, r7, pc}
16: vmov s0, r4             // VFP and Advanced SIMD
    vcvt.f32.s32 s0, s0
    vmov.f32 s1, #2.5
    vmul.f32 s0, s0, s1
    vrintm.f32 d0, d0
    vcvt.s32.f32 s0, s0
    vmov r0, s0
    vdup.32 q1, r4
    vmovl.u8 q2, d2
    vpadd.i16 d4, d4, d5
    vmov r1, s8
    eors r0, r1
    pop {r4, r5, r7, pc}
17: mov r0, r4
    blx arm_calls_thumb
    pop {r4, r5, r7, pc}
18: mov r0, r4
    bl veneer
    pop {r4, r5, r7, pc}
19: ldr r3, 5f              // a call through a register, a tail call
    add r3, pc
4:  mov r0, r4
    blx r3
    pop.w {r4, r5, r7, lr}
    b.w leaf2
    .p2align 2
5:  .word leaf2 + 1 - (4b + 2)
20: sub sp, #8              // exclusives with an offset
    str r4, [sp, #4]
6:  ldrex r0, [sp, #4]
    adds r0, #3
    strex r1, r0, [sp, #4]
    cmp r1, #0
    bne 6b
    ldr r0, [sp, #4]
    ldrexd r1, r5, [sp]
    clrex
    subs r0, r0, r5
    it eq
    ldreq r0, 7f
    add sp, #8
    pop {r4, r5, r7, pc}
    .p2align 2
7:  .word 0x600dcafe
21: ubfx r0, r4, #1, #5
    bfi r0, r4, #8, #3
    udiv r1, r0, r4
    mls r0, r1, r4, r0
    sxth r0, r0
    lsls r1, r4, #31
    bcs 91f
    rsbs r0, r0, #0
91: pop {r4, r5, r7, pc}
90: mov.w r0, #-1
    b 91b
    .p2align 2
t1: .short (c0 - h0) / 2, (c1 - h0) / 2, (c2 - h0) / 2
    .thumb_func
    .type fact, %function
fact:                       // recursion
    push {r4, lr}
    movs r4, r0
    beq 1f
    subs r0, #1
    bl fact
    muls r0, r4
    adds r0, #1
    pop {r4, pc}
1:  movs r0, #1
    pop {r4, pc}
    .thumb_func
    .type leaf2, %function
leaf2:
    push {lr}
    eor.w r0, r0, r0, lsl #5
    pop {pc}
    .p2align 2
    .thumb_func
    .type veneer, %function
veneer:                     // bx pc: the usual way into ARM code before blx
    bx pc
    nop
    .arm
    sub r0, r0, #9
    bx lr
