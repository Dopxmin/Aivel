package com.pvpai.astral;

import net.minecraft.util.MovementInput;

/**
 * Entrada de movimiento controlada 100% por la política de la IA.
 * Utilizada durante el Modo Astral para que las teclas físicas del usuario (WASD, espacio, shift)
 * muevan únicamente la cámara astral flotante, sin interferir con las piernas del avatar.
 */
public class AIMovementInput extends MovementInput {
    public static boolean forward = false;
    public static boolean back = false;
    public static boolean left = false;
    public static boolean right = false;
    public static boolean jump = false;
    public static boolean sneak = false;

    @Override
    public void updatePlayerMoveState() {
        this.moveForward = 0.0F;
        this.moveStrafe = 0.0F;

        if (forward) this.moveForward += 1.0F;
        if (back) this.moveForward -= 1.0F;
        if (left) this.moveStrafe += 1.0F;
        if (right) this.moveStrafe -= 1.0F;

        this.jump = jump;
        this.sneak = sneak;

        if (this.sneak) {
            this.moveStrafe = (float) ((double) this.moveStrafe * 0.3D);
            this.moveForward = (float) ((double) this.moveForward * 0.3D);
        }
    }
}
