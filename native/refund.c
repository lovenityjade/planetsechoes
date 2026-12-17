/* Reuse the retail refund block for a refund on item-list exit only.
 * Cancelling the target of the second item keeps the first reservation.
 * Tail-call the game's original cancel sound without changing a0 or ra. */
__asm__(".section .entry,\"ax\",@progbits\n.set push\n.set noreorder\n"
        ".globl entry\nentry:\n"
        "lui $8,0x800f\n"
        "lbu $9,0x38a4($8)\n"       /* W-Item phase */
        "ori $10,$zero,2\n"
        "bne $9,$10,done\n"
        "lbu $9,0x389d($8)\n"
        "ori $10,$zero,10\n"        /* item selector */
        "bne $9,$10,done\n"
        "lhu $9,0x562c($8)\n"       /* first slot */
        "ori $10,$zero,1\n"
        "sb $10,0x38a4($8)\n"
        "sltiu $10,$9,320\n"
        "beqz $10,done\n"
        "sll $10,$9,1\n"
        "addu $10,$10,$9\n"
        "sll $10,$10,1\n"
        "lui $11,0x8016\n"
        "addu $11,$11,$10\n"
        "lbu $9,0x71ba($11)\n"      /* reserved count */
        "lhu $10,0x314e($8)\n"      /* reserved id */
        "beqz $9,restore\n"
        "lhu $12,0x71b8($11)\n"
        "sltiu $13,$9,99\n"
        "bne $10,$12,done\n"        /* never convert a conflicting stack */
        "nop\n"
        "beqz $13,done\n"
        "nop\n"
        "restore:\n"
        "sh $10,0x71b8($11)\n"
        "addiu $9,$9,1\n"
        "sb $9,0x71ba($11)\n"
        "done:\n"
        "j 0x800bb9b8\nnop\n"
        ".set pop\n.text\n");
