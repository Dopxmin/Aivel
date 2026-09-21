package com.pvpai.astral;

import com.pvpai.PvPAIMod;
import net.minecraft.client.Minecraft;
import net.minecraft.client.settings.GameSettings;
import net.minecraft.util.ChatComponentText;
import net.minecraft.util.MathHelper;
import net.minecraft.util.MovementInputFromOptions;
import net.minecraftforge.client.event.MouseEvent;
import net.minecraftforge.fml.common.eventhandler.SubscribeEvent;
import net.minecraftforge.fml.common.gameevent.TickEvent;
import org.lwjgl.input.Keyboard;

/**
 * Gestor del Modo Astral (FreeCam de Alma).
 * Permite al usuario volar libremente en noclip con la cámara mientras
 * la IA continúa controlando físicamente el cuerpo del jugador.
 */
public class AstralCameraManager {
    private static final Minecraft mc = Minecraft.getMinecraft();
    private static EntityAstralCamera astralCamera = null;
    private static boolean astralActive = false;
    private static float flightSpeed = 0.8F;

    public static boolean isAstralActive() {
        return astralActive;
    }

    public static float getFlightSpeed() {
        return flightSpeed;
    }

    public static EntityAstralCamera getAstralCamera() {
        return astralCamera;
    }

    public static void toggleAstralMode() {
        if (astralActive) {
            disableAstralMode();
        } else {
            enableAstralMode();
        }
    }

    public static void enableAstralMode() {
        if (mc.thePlayer == null || mc.theWorld == null) return;
        if (astralActive) return;

        astralCamera = new EntityAstralCamera(mc.theWorld, mc.thePlayer.getGameProfile());
        astralCamera.setPositionAndRotation(
            mc.thePlayer.posX,
            mc.thePlayer.posY + (double) mc.thePlayer.getEyeHeight(),
            mc.thePlayer.posZ,
            mc.thePlayer.rotationYaw,
            mc.thePlayer.rotationPitch
        );
        astralCamera.rotationYawHead = mc.thePlayer.rotationYaw;

        // Registrar entidad fantasma cliente
        mc.theWorld.addEntityToWorld(-9999, astralCamera);
        mc.setRenderViewEntity(astralCamera);

        // Desacoplar teclado físico: el avatar físico pasa a ser conducido por AIMovementInput
        mc.thePlayer.movementInput = new AIMovementInput();

        astralActive = true;
        mc.thePlayer.addChatMessage(new ChatComponentText(
            "§b[PvPAI] §fModo Astral: §aACTIVADO §7(Tu alma se desprendió del cuerpo). IA activa en 2do plano. Pulsa [V] para volver."
        ));
    }

    public static void disableAstralMode() {
        if (!astralActive) return;

        if (mc.thePlayer != null) {
            mc.setRenderViewEntity(mc.thePlayer);
            mc.thePlayer.movementInput = new MovementInputFromOptions(mc.gameSettings);
            mc.thePlayer.addChatMessage(new ChatComponentText(
                "§b[PvPAI] §fModo Astral: §cDESACTIVADO §7(Has regresado a tu avatar)."
            ));
        }

        if (mc.theWorld != null && astralCamera != null) {
            mc.theWorld.removeEntityFromWorld(-9999);
        }
        astralCamera = null;
        astralActive = false;
    }

    @SubscribeEvent
    public void onMouse(MouseEvent event) {
        if (!astralActive || astralCamera == null) return;

        // Ajustar velocidad de vuelo con la rueda del ratón
        if (event.dwheel != 0) {
            if (event.dwheel > 0) {
                flightSpeed = Math.min(3.5F, flightSpeed + 0.2F);
            } else {
                flightSpeed = Math.max(0.2F, flightSpeed - 0.2F);
            }
            event.setCanceled(true);
            return;
        }

        // Girar la cámara astral con el ratón
        float sens = mc.gameSettings.mouseSensitivity * 0.6F + 0.2F;
        float mult = sens * sens * sens * 8.0F * 0.15F;

        float deltaYaw = (float) event.dx * mult;
        float deltaPitch = (float) event.dy * mult;

        astralCamera.rotationYaw += deltaYaw;
        astralCamera.rotationPitch = MathHelper.clamp_float(astralCamera.rotationPitch - deltaPitch, -90.0F, 90.0F);
        astralCamera.rotationYawHead = astralCamera.rotationYaw;

        // Cancelar el evento de ratón para que NO gire la cabeza del avatar físico
        event.setCanceled(true);
    }

    @SubscribeEvent
    public void onClientTick(TickEvent.ClientTickEvent event) {
        if (event.phase != TickEvent.Phase.END) return;
        if (!astralActive || astralCamera == null || mc.thePlayer == null || mc.theWorld == null) return;

        // Si el usuario tiene un menú o chat abierto, no mover la cámara con el teclado
        if (mc.currentScreen != null) return;

        GameSettings gs = mc.gameSettings;
        float speed = flightSpeed;
        if (Keyboard.isKeyDown(gs.keyBindSprint.getKeyCode())) {
            speed *= 2.2F; // Modo turbo con sprint
        }

        double yawRad = Math.toRadians(astralCamera.rotationYaw);
        double pitchRad = Math.toRadians(astralCamera.rotationPitch);

        double motionX = 0;
        double motionY = 0;
        double motionZ = 0;

        // Vuelo 3D: Avanzar / Retroceder siguiendo la dirección exacta de la cámara
        if (Keyboard.isKeyDown(gs.keyBindForward.getKeyCode())) {
            motionX -= Math.sin(yawRad) * Math.cos(pitchRad) * speed;
            motionY -= Math.sin(pitchRad) * speed;
            motionZ += Math.cos(yawRad) * Math.cos(pitchRad) * speed;
        }
        if (Keyboard.isKeyDown(gs.keyBindBack.getKeyCode())) {
            motionX += Math.sin(yawRad) * Math.cos(pitchRad) * speed;
            motionY += Math.sin(pitchRad) * speed;
            motionZ -= Math.cos(yawRad) * Math.cos(pitchRad) * speed;
        }

        // Strafe horizontal Izquierda / Derecha
        if (Keyboard.isKeyDown(gs.keyBindLeft.getKeyCode())) {
            motionX += Math.cos(yawRad) * speed;
            motionZ -= Math.sin(yawRad) * speed;
        }
        if (Keyboard.isKeyDown(gs.keyBindRight.getKeyCode())) {
            motionX -= Math.cos(yawRad) * speed;
            motionZ += Math.sin(yawRad) * speed;
        }

        // Ascenso y Descenso vertical (Espacio / Shift)
        if (Keyboard.isKeyDown(gs.keyBindJump.getKeyCode())) {
            motionY += speed;
        }
        if (Keyboard.isKeyDown(gs.keyBindSneak.getKeyCode())) {
            motionY -= speed;
        }

        astralCamera.setPosition(
            astralCamera.posX + motionX,
            astralCamera.posY + motionY,
            astralCamera.posZ + motionZ
        );
    }
}
