package com.pvpai.astral;

import com.pvpai.PvPAIMod;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.FontRenderer;
import net.minecraft.client.gui.ScaledResolution;
import net.minecraftforge.client.event.RenderGameOverlayEvent;
import net.minecraftforge.fml.common.eventhandler.SubscribeEvent;

/**
 * Overlay HUD para el Modo Astral. Muestra el estado del avatar,
 * la velocidad de vuelo de la cámara y las teclas de retorno.
 */
public class AstralOverlayGui {
    private static final Minecraft mc = Minecraft.getMinecraft();

    @SubscribeEvent
    public void onRenderOverlay(RenderGameOverlayEvent.Post event) {
        if (event.type != RenderGameOverlayEvent.ElementType.ALL) return;
        if (!AstralCameraManager.isAstralActive()) return;

        FontRenderer fr = mc.fontRendererObj;
        ScaledResolution sr = new ScaledResolution(mc);
        int width = sr.getScaledWidth();

        String title = "§b✦ MODO ASTRAL (CÁMARA LIBRE DE ALMA) ✦";
        String aiStatus = PvPAIMod.isAIActive ? "§aCombatiendo con IA PPO en 2do plano" : "§eManual / Pausado";
        String subtitle = "§fAvatar: " + aiStatus +
                          " §7| Vel: §e" + String.format("%.1f", AstralCameraManager.getFlightSpeed()) + "x" +
                          " §7| Pulsa §b[V] §7para volver al cuerpo";

        int titleX = (width - fr.getStringWidth(title)) / 2;
        int subtitleX = (width - fr.getStringWidth(subtitle)) / 2;

        fr.drawStringWithShadow(title, titleX, 10, 0x55FFFF);
        fr.drawStringWithShadow(subtitle, subtitleX, 22, 0xFFFFFF);
    }
}
