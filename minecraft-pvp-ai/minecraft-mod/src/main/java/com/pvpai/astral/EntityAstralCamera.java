package com.pvpai.astral;

import com.mojang.authlib.GameProfile;
import net.minecraft.client.entity.EntityOtherPlayerMP;
import net.minecraft.world.World;

/**
 * Entidad de cámara espectadora para el Modo Astral.
 * Vuela en modo noclip sin gravedad ni colisiones para permitir
 * observación libre en 360 grados del avatar físico.
 */
public class EntityAstralCamera extends EntityOtherPlayerMP {

    public EntityAstralCamera(World worldIn, GameProfile gameProfileIn) {
        super(worldIn, gameProfileIn);
        this.noClip = true;
        this.setInvisible(true);
    }

    @Override
    public boolean canBePushed() {
        return false;
    }

    @Override
    public boolean canBeCollidedWith() {
        return false;
    }

    @Override
    public void onUpdate() {
        // Congelar velocidad base para que la posición sea gobernada
        // 100% por el control de vuelo de la cámara astral
        this.motionX = 0;
        this.motionY = 0;
        this.motionZ = 0;
    }
}
