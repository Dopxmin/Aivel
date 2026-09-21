package com.pvpai;

import com.pvpai.handler.ClientTickHandler;
import net.minecraft.client.settings.KeyBinding;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.fml.client.registry.ClientRegistry;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.common.Mod.EventHandler;
import net.minecraftforge.fml.common.event.FMLInitializationEvent;
import org.lwjgl.input.Keyboard;

@Mod(modid = PvPAIMod.MODID, version = PvPAIMod.VERSION)
public class PvPAIMod {
    public static final String MODID = "pvpaimod";
    public static final String VERSION = "3.1.0";

    public static KeyBinding toggleAIKey;
    public static KeyBinding toggleAstralKey;
    public static boolean isAIActive = false;

    @EventHandler
    public void init(FMLInitializationEvent event) {
        toggleAIKey = new KeyBinding("key.pvpaimod.toggle", Keyboard.KEY_K, "key.categories.pvpaimod");
        ClientRegistry.registerKeyBinding(toggleAIKey);

        toggleAstralKey = new KeyBinding("key.pvpaimod.astral", Keyboard.KEY_V, "key.categories.pvpaimod");
        ClientRegistry.registerKeyBinding(toggleAstralKey);

        ClientTickHandler tickHandler = new ClientTickHandler();
        MinecraftForge.EVENT_BUS.register(tickHandler);

        com.pvpai.chat.ChatHandler chatHandler = new com.pvpai.chat.ChatHandler();
        MinecraftForge.EVENT_BUS.register(chatHandler);

        com.pvpai.astral.AstralCameraManager astralManager = new com.pvpai.astral.AstralCameraManager();
        MinecraftForge.EVENT_BUS.register(astralManager);

        com.pvpai.astral.AstralOverlayGui astralGui = new com.pvpai.astral.AstralOverlayGui();
        MinecraftForge.EVENT_BUS.register(astralGui);
    }
}
