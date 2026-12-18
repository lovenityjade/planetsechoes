/* Expand the three (sector, exact byte length) pairs expected by FIELD.BIN.
 * Input: $at = 2 * US field number, $v0 or $v1 = per-call-site offset.
 * Each of the five original loads keeps its own result through prefetches.
 * Do not borrow $gp, hi/lo or the exception handler's registers. */
.set noreorder
.set noat
.section .entry,"ax",@progbits
.globl entry
.globl from_a0
entry:
  addiu $sp,$sp,-24
  sw    $t0,0($sp)
  b     expand
  or    $t0,$v0,$zero
from_a0:
  addiu $sp,$sp,-24
  sw    $t0,0($sp)
  or    $t0,$v1,$zero
expand:
  sw    $t1,4($sp)
  sw    $t2,8($sp)
  sw    $t3,12($sp)
  sw    $t4,16($sp)
  sw    $t5,20($sp)
  lui   $t1,0x800e
  addu  $at,$at,$t1
  lhu   $t2,-0x4000($at)     /* 0x800dc000: flags | record index */
  addu  $t0,$t0,$t1
  addiu $t0,$t0,-0x5a48      /* 0x800da5b8: five ordinary US records */
  andi  $at,$t2,1023
  sll   $at,$at,3
  addu  $at,$at,$t1
  lhu   $t1,-0x59d0($at)     /* 0x800da630: low halves */
  andi  $t5,$t2,0x400
  sll   $t5,$t5,6
  or    $t1,$t1,$t5          /* first sector */
  lhu   $t3,-0x59ce($at)     /* DAT length */
  sw    $t1,0($t0)
  sw    $t3,4($t0)
  addiu $t3,$t3,2047
  srl   $t3,$t3,11
  addu  $t1,$t1,$t3
  lhu   $t4,-0x59cc($at)     /* MIM length */
  andi  $t5,$t2,0x3800
  sll   $t5,$t5,5
  or    $t4,$t4,$t5
  sw    $t1,8($t0)
  sw    $t4,12($t0)
  addiu $t4,$t4,2047
  srl   $t4,$t4,11
  addu  $t1,$t1,$t4
  lhu   $t3,-0x59ca($at)     /* BSX length */
  andi  $t5,$t2,0xc000
  sll   $t5,$t5,2
  or    $t3,$t3,$t5
  sw    $t1,16($t0)
  sw    $t3,20($t0)
  lw    $t0,0($sp)
  lw    $t1,4($sp)
  lw    $t2,8($sp)
  lw    $t3,12($sp)
  lw    $t4,16($sp)
  lw    $t5,20($sp)
  jr    $ra
  addiu $sp,$sp,24
