package com.pvpai.chat;

import net.minecraft.client.Minecraft;
import net.minecraft.util.ChatComponentText;
import net.minecraftforge.client.event.ClientChatReceivedEvent;
import net.minecraftforge.fml.common.eventhandler.SubscribeEvent;

import java.util.concurrent.ConcurrentLinkedQueue;

public class ChatHandler {
    private static final Minecraft mc = Minecraft.getMinecraft();
    private static final ConcurrentLinkedQueue<String> incomingMessages = new ConcurrentLinkedQueue<>();

    @SubscribeEvent
    public void onChatReceived(ClientChatReceivedEvent event) {
        if (event.type == 2) return; // Ignore action bar messages
        if (event.message == null) return;

        String rawText = event.message.getUnformattedText();
        if (rawText == null || rawText.trim().isEmpty()) return;

        // Ignore messages sent by the AI itself to avoid feedback loops
        if (rawText.contains("[PvPAI]")) return;

        // Strip formatting and queue for Python cognitive brain
        incomingMessages.add(rawText.trim());
    }

    public static String pollNextMessage() {
        return incomingMessages.poll();
    }

    public static void postInGameMessage(String message) {
        if (mc.thePlayer != null && message != null && !message.trim().isEmpty()) {
            mc.thePlayer.addChatMessage(new ChatComponentText("§6[PvPAI] §f" + message.trim()));
        }
    }
}
