package com.pvpai.handler;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.gson.JsonPrimitive;
import com.pvpai.PvPAIMod;
import com.pvpai.bridge.SocketClient;
import com.pvpai.chat.ChatHandler;
import net.minecraft.block.Block;
import net.minecraft.block.material.Material;
import net.minecraft.block.state.IBlockState;
import net.minecraft.client.Minecraft;
import net.minecraft.client.settings.KeyBinding;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EntityLivingBase;
import net.minecraft.entity.monster.EntityMob;
import net.minecraft.entity.player.EntityPlayer;
import net.minecraft.init.Blocks;
import net.minecraft.util.BlockPos;
import net.minecraft.util.ChatComponentText;
import net.minecraft.util.MathHelper;
import net.minecraft.util.MovingObjectPosition;
import net.minecraftforge.fml.common.eventhandler.SubscribeEvent;
import net.minecraftforge.fml.common.gameevent.TickEvent;

import java.lang.reflect.Method;
import java.util.List;
import java.util.Random;

public class ClientTickHandler {
    private final Minecraft mc = Minecraft.getMinecraft();
    private final SocketClient bridge = new SocketClient("127.0.0.1", 5000);
    private final JsonParser parser = new JsonParser();
    private final Random random = new Random();

    // Reflection for authentic vanilla clickMouse invocation
    private static Method clickMouseMethod = null;
    static {
        try {
            clickMouseMethod = Minecraft.class.getDeclaredMethod("clickMouse");
            clickMouseMethod.setAccessible(true);
        } catch (NoSuchMethodException e1) {
            try {
                clickMouseMethod = Minecraft.class.getDeclaredMethod("func_147116_af");
                clickMouseMethod.setAccessible(true);
            } catch (Exception ignored) {}
        }
    }

    // Human motor variables
    private float smoothDeltaYaw = 0.0F;
    private float smoothDeltaPitch = 0.0F;
    private int clickCooldownTicks = 0;
    private boolean duelModeEnabled = false;

    @SubscribeEvent
    public void onClientTick(TickEvent.ClientTickEvent event) {
        if (event.phase != TickEvent.Phase.END) return;

        // Toggle Astral Mode (Default: 'V')
        if (PvPAIMod.toggleAstralKey.isPressed()) {
            com.pvpai.astral.AstralCameraManager.toggleAstralMode();
        }

        // Toggle Keybind (Default: 'K')
        if (PvPAIMod.toggleAIKey.isPressed()) {
            PvPAIMod.isAIActive = !PvPAIMod.isAIActive;
            if (mc.thePlayer != null) {
                if (PvPAIMod.isAIActive) {
                    EntityLivingBase target = findNearestOpponent();
                    String tgtInfo = (target != null)
                        ? "§aLOCKED: " + target.getName() + " [" + String.format("%.1f", mc.thePlayer.getDistanceToEntity(target)) + "m]"
                        : "§eNO TARGET [Spawn a Zombie or start duel]";
                    mc.thePlayer.addChatMessage(new ChatComponentText("§6[PvPAI] §fAI Control: §aENABLED §7(100% Pure Neural Policy) | " + tgtInfo));
                } else {
                    mc.thePlayer.addChatMessage(new ChatComponentText("§6[PvPAI] §fAI Control: §ePAUSED §7(Manual control active)"));
                }
            }
            if (!PvPAIMod.isAIActive) {
                resetKeys();
            }
        }

        if (mc.thePlayer == null || mc.theWorld == null) return;

        // Check for incoming user chat in all states so cognitive brain always receives messages
        String incomingChat = ChatHandler.pollNextMessage();

        // Idle keepalive while paused (Asynchronous non-blocking)
        if (!PvPAIMod.isAIActive) {
            JsonObject pausedState = new JsonObject();
            pausedState.addProperty("paused", true);
            if (incomingChat != null) {
                pausedState.addProperty("chat", incomingChat);
            }

            // Human input telemetry for behavioral cloning / imitation learning
            JsonObject humanInput = new JsonObject();
            humanInput.addProperty("forward", mc.gameSettings.keyBindForward.isKeyDown());
            humanInput.addProperty("back", mc.gameSettings.keyBindBack.isKeyDown());
            humanInput.addProperty("left", mc.gameSettings.keyBindLeft.isKeyDown());
            humanInput.addProperty("right", mc.gameSettings.keyBindRight.isKeyDown());
            humanInput.addProperty("jump", mc.gameSettings.keyBindJump.isKeyDown());
            humanInput.addProperty("sneak", mc.gameSettings.keyBindSneak.isKeyDown());
            humanInput.addProperty("sprint", mc.gameSettings.keyBindSprint.isKeyDown());
            humanInput.addProperty("attack", mc.gameSettings.keyBindAttack.isKeyDown());
            humanInput.addProperty("useItem", mc.gameSettings.keyBindUseItem.isKeyDown());
            pausedState.add("humanInput", humanInput);

            pausedState.add("player", buildPlayerJson());
            pausedState.add("target", buildTargetJson(findNearestOpponent()));
            pausedState.add("groundGrid", buildGroundGridJson());

            bridge.queueState(pausedState.toString());

            // Read action if any chat reply pending while paused
            String actionStr = bridge.getLatestAction();
            if (actionStr != null && !actionStr.isEmpty()) {
                try {
                    JsonObject actionObj = parser.parse(actionStr).getAsJsonObject();
                    if (actionObj.has("chatReply")) {
                        ChatHandler.postInGameMessage(actionObj.get("chatReply").getAsString());
                    }
                } catch (Exception ignored) {}
            }
            return;
        }

        // 1. Gather observation state
        JsonObject state = new JsonObject();
        state.addProperty("paused", false);
        if (incomingChat != null) {
            state.addProperty("chat", incomingChat);
        }

        state.add("player", buildPlayerJson());
        state.add("target", buildTargetJson(findNearestOpponent()));
        state.add("groundGrid", buildGroundGridJson());

        // 2. Dispatch state to Python asynchronously
        bridge.queueState(state.toString());

        // 3. Receive and execute policy action
        String actionStr = bridge.getLatestAction();
        JsonObject action = null;
        if (actionStr != null && !actionStr.isEmpty()) {
            try {
                action = parser.parse(actionStr).getAsJsonObject();
            } catch (Exception ignored) {}
        }
        if (action == null) {
            action = new JsonObject();
        }

        // Process chat reply if present
        if (action.has("chatReply")) {
            String reply = action.get("chatReply").getAsString();
            ChatHandler.postInGameMessage(reply);
        }

        if (action.has("duelMode")) {
            duelModeEnabled = action.get("duelMode").getAsBoolean();
        }

        applyPureNeuralAction(action);
    }

    private JsonObject buildPlayerJson() {
        JsonObject playerObj = new JsonObject();
        playerObj.addProperty("x", mc.thePlayer.posX);
        playerObj.addProperty("y", mc.thePlayer.posY);
        playerObj.addProperty("z", mc.thePlayer.posZ);
        playerObj.addProperty("yaw", mc.thePlayer.rotationYaw);
        playerObj.addProperty("pitch", mc.thePlayer.rotationPitch);
        playerObj.addProperty("health", mc.thePlayer.getHealth());
        playerObj.addProperty("hurtTime", mc.thePlayer.hurtTime);
        playerObj.addProperty("fallDistance", mc.thePlayer.fallDistance);
        playerObj.addProperty("onGround", mc.thePlayer.onGround);
        playerObj.addProperty("isSprinting", mc.thePlayer.isSprinting());
        playerObj.addProperty("motionX", mc.thePlayer.motionX);
        playerObj.addProperty("motionY", mc.thePlayer.motionY);
        playerObj.addProperty("motionZ", mc.thePlayer.motionZ);
        return playerObj;
    }

    private JsonObject buildTargetJson(EntityLivingBase target) {
        JsonObject targetObj = new JsonObject();
        boolean crosshairOnTarget = false;
        MovingObjectPosition mop = mc.objectMouseOver;

        if (target != null) {
            double dx = target.posX - mc.thePlayer.posX;
            double dy = target.posY - mc.thePlayer.posY;
            double dz = target.posZ - mc.thePlayer.posZ;
            double dist = mc.thePlayer.getDistanceToEntity(target);

            float targetYaw = (float) (Math.atan2(dz, dx) * 180.0 / Math.PI) - 90.0F;
            float relYaw = MathHelper.wrapAngleTo180_float(targetYaw - mc.thePlayer.rotationYaw);
            double distXZ = Math.sqrt(dx * dx + dz * dz);
            float targetPitch = (float) (-(Math.atan2(dy, distXZ) * 180.0 / Math.PI));
            float relPitch = targetPitch - mc.thePlayer.rotationPitch;

            if (com.pvpai.astral.AstralCameraManager.isAstralActive()) {
                crosshairOnTarget = (Math.abs(relYaw) <= 12.0F && Math.abs(relPitch) <= 12.0F && dist <= 3.3);
            } else if (mop != null && mop.typeOfHit == MovingObjectPosition.MovingObjectType.ENTITY && mop.entityHit == target) {
                crosshairOnTarget = true;
            }

            targetObj.addProperty("exists", true);
            targetObj.addProperty("name", target.getName());
            targetObj.addProperty("distance", dist);
            targetObj.addProperty("dx", dx);
            targetObj.addProperty("dy", dy);
            targetObj.addProperty("dz", dz);
            targetObj.addProperty("relativeYaw", relYaw);
            targetObj.addProperty("relativePitch", relPitch);
            targetObj.addProperty("health", target.getHealth());
            targetObj.addProperty("hurtTime", target.hurtTime);
            targetObj.addProperty("crosshairOnTarget", crosshairOnTarget);
        } else {
            targetObj.addProperty("exists", false);
            targetObj.addProperty("name", "");
            targetObj.addProperty("distance", 30.0);
            targetObj.addProperty("dx", 0.0);
            targetObj.addProperty("dy", 0.0);
            targetObj.addProperty("dz", 0.0);
            targetObj.addProperty("relativeYaw", 0.0);
            targetObj.addProperty("relativePitch", 0.0);
            targetObj.addProperty("health", 20.0);
            targetObj.addProperty("hurtTime", 0);
            targetObj.addProperty("crosshairOnTarget", false);
        }
        return targetObj;
    }

    private JsonArray buildGroundGridJson() {
        JsonArray groundGrid = new JsonArray();
        double playerFeetY = mc.thePlayer.posY;
        for (int dz = -1; dz <= 1; dz++) {
            for (int dx = -1; dx <= 1; dx++) {
                double checkX = mc.thePlayer.posX + dx * 1.1;
                double checkZ = mc.thePlayer.posZ + dz * 1.1;
                groundGrid.add(new JsonPrimitive(getGroundElevationAt(checkX, playerFeetY, checkZ)));
            }
        }
        return groundGrid;
    }

    private EntityLivingBase findNearestOpponent() {
        if (mc.theWorld == null || mc.thePlayer == null) return null;
        EntityLivingBase closest = null;
        double minDistance = 30.0 * 30.0;

        List<Entity> entities = mc.theWorld.loadedEntityList;
        if (entities != null) {
            // 1. Hostile Mobs
            for (Entity e : entities) {
                if (!(e instanceof EntityMob)) continue;
                EntityMob living = (EntityMob) e;
                if (!living.isEntityAlive() || living.getHealth() <= 0.0F) continue;
                double d = mc.thePlayer.getDistanceSqToEntity(living);
                if (d < minDistance) {
                    minDistance = d;
                    closest = living;
                }
            }

            // 2. Human Players (Engaged in duel mode or if attacked first)
            if (closest == null && duelModeEnabled) {
                for (Entity e : entities) {
                    if (!(e instanceof EntityPlayer) || e == mc.thePlayer) continue;
                    EntityPlayer player = (EntityPlayer) e;
                    if (!player.isEntityAlive() || player.getHealth() <= 0.0F) continue;
                    double d = mc.thePlayer.getDistanceSqToEntity(player);
                    if (d < minDistance) {
                        minDistance = d;
                        closest = player;
                    }
                }
            }
        }
        if (closest != null) return closest;

        // Pacifism self-defense: engage human if attacked first
        EntityLivingBase attacker = mc.thePlayer.getLastAttacker();
        if (attacker instanceof EntityPlayer && attacker.isEntityAlive()) {
            if (mc.thePlayer.ticksExisted - mc.thePlayer.getLastAttackerTime() < 140) {
                return attacker;
            }
        }

        return null;
    }

    private int getNextHumanClickDelay() {
        // Natural Poisson/Gaussian click interval distribution (~8 - 11 CPS)
        float roll = random.nextFloat();
        if (roll < 0.20F) {
            return 1;
        } else if (roll < 0.85F) {
            return 2;
        } else {
            return 3;
        }
    }

    private void performHumanClick() {
        if (clickMouseMethod != null) {
            try {
                clickMouseMethod.invoke(mc);
                return;
            } catch (Exception ignored) {}
        }
        // Fallback: standard native keybind tick
        KeyBinding.onTick(mc.gameSettings.keyBindAttack.getKeyCode());
    }

    private void applyPureNeuralAction(JsonObject action) {
        // 1. 100% Pure Neural Policy Movement Mapping (Zero Hardcoded Overrides)
        boolean policyForward = action.has("forward") && action.get("forward").getAsBoolean();
        boolean policyBack = action.has("back") && action.get("back").getAsBoolean();
        boolean policyLeft = action.has("left") && action.get("left").getAsBoolean();
        boolean policyRight = action.has("right") && action.get("right").getAsBoolean();
        boolean policyJump = action.has("jump") && action.get("jump").getAsBoolean();
        boolean policySprint = action.has("sprint") && action.get("sprint").getAsBoolean();
        boolean policySneak = action.has("sneak") && action.get("sneak").getAsBoolean();
        boolean policyAttack = action.has("attack") && action.get("attack").getAsBoolean();
        boolean policyUseItem = action.has("useItem") && action.get("useItem").getAsBoolean();

        // Update AIMovementInput for isolated player locomotion
        com.pvpai.astral.AIMovementInput.forward = policyForward;
        com.pvpai.astral.AIMovementInput.back = policyBack;
        com.pvpai.astral.AIMovementInput.left = policyLeft;
        com.pvpai.astral.AIMovementInput.right = policyRight;
        com.pvpai.astral.AIMovementInput.jump = policyJump;
        com.pvpai.astral.AIMovementInput.sneak = policySneak;

        if (!com.pvpai.astral.AstralCameraManager.isAstralActive()) {
            setKey(mc.gameSettings.keyBindForward, policyForward);
            setKey(mc.gameSettings.keyBindBack, policyBack);
            setKey(mc.gameSettings.keyBindLeft, policyLeft);
            setKey(mc.gameSettings.keyBindRight, policyRight);
            setKey(mc.gameSettings.keyBindJump, policyJump);
            setKey(mc.gameSettings.keyBindSprint, policySprint);
            setKey(mc.gameSettings.keyBindSneak, policySneak);
            setKey(mc.gameSettings.keyBindUseItem, policyUseItem);
        } else {
            mc.thePlayer.setSprinting(policySprint);
        }

        // 2. Human Click Generator (Authentic Poisson clicks, ZERO memory cheats)
        if (policyAttack) {
            if (clickCooldownTicks <= 0) {
                if (!com.pvpai.astral.AstralCameraManager.isAstralActive()) {
                    setKey(mc.gameSettings.keyBindAttack, true);
                    performHumanClick();
                } else {
                    // In Astral Mode, the avatar directly strikes the locked opponent in front of itself
                    EntityLivingBase target = findNearestOpponent();
                    if (target != null && mc.thePlayer.getDistanceToEntity(target) <= 3.3) {
                        mc.playerController.attackEntity(mc.thePlayer, target);
                    }
                    mc.thePlayer.swingItem();
                }
                clickCooldownTicks = getNextHumanClickDelay();
            } else {
                clickCooldownTicks--;
                if (!com.pvpai.astral.AstralCameraManager.isAstralActive()) {
                    setKey(mc.gameSettings.keyBindAttack, false);
                }
            }
        } else {
            if (!com.pvpai.astral.AstralCameraManager.isAstralActive()) {
                setKey(mc.gameSettings.keyBindAttack, false);
            }
            clickCooldownTicks = 0;
        }

        // 3. Human Mouse Steering (Directly applied from Neural Network action deltas)
        float rawDeltaYaw = action.has("deltaYaw") ? action.get("deltaYaw").getAsFloat() : 0.0F;
        float rawDeltaPitch = action.has("deltaPitch") ? action.get("deltaPitch").getAsFloat() : 0.0F;

        smoothDeltaYaw = smoothDeltaYaw * 0.50F + rawDeltaYaw * 0.50F;
        smoothDeltaPitch = smoothDeltaPitch * 0.50F + rawDeltaPitch * 0.50F;

        float sens = mc.gameSettings.mouseSensitivity * 0.6F + 0.2F;
        float mult = sens * sens * sens * 8.0F * 0.15F;

        float tremorYaw = (random.nextFloat() - 0.5F) * 0.02F;
        float tremorPitch = (random.nextFloat() - 0.5F) * 0.02F;

        if (mult > 0.0001F) {
            float quantYaw = Math.round((smoothDeltaYaw + tremorYaw) / mult) * mult;
            float quantPitch = Math.round((smoothDeltaPitch + tremorPitch) / mult) * mult;
            mc.thePlayer.rotationYaw += quantYaw;
            mc.thePlayer.rotationPitch = MathHelper.clamp_float(mc.thePlayer.rotationPitch + quantPitch, -89.0F, 89.0F);
        } else {
            mc.thePlayer.rotationYaw += smoothDeltaYaw + tremorYaw;
            mc.thePlayer.rotationPitch = MathHelper.clamp_float(mc.thePlayer.rotationPitch + smoothDeltaPitch + tremorPitch, -89.0F, 89.0F);
        }
    }

    private double getGroundElevationAt(double x, double startY, double z) {
        if (mc.theWorld == null) return 0.0;
        int bx = MathHelper.floor_double(x);
        int bz = MathHelper.floor_double(z);
        int startIntY = MathHelper.floor_double(startY);

        for (int y = startIntY + 1; y >= startIntY - 8; y--) {
            BlockPos pos = new BlockPos(bx, y, bz);
            IBlockState bs = mc.theWorld.getBlockState(pos);
            Block block = bs.getBlock();
            Material mat = block.getMaterial();
            if (mat == Material.lava || mat == Material.fire || block == Blocks.cactus) {
                return -10.0;
            }
            if (mat.isSolid() && block.getCollisionBoundingBox(mc.theWorld, pos, bs) != null) {
                return (double) y - startY + 1.0;
            }
        }
        return -8.0;
    }

    private void setKey(KeyBinding key, boolean pressed) {
        KeyBinding.setKeyBindState(key.getKeyCode(), pressed);
    }

    private void resetKeys() {
        if (mc.gameSettings == null) return;
        setKey(mc.gameSettings.keyBindForward, false);
        setKey(mc.gameSettings.keyBindBack, false);
        setKey(mc.gameSettings.keyBindLeft, false);
        setKey(mc.gameSettings.keyBindRight, false);
        setKey(mc.gameSettings.keyBindJump, false);
        setKey(mc.gameSettings.keyBindSprint, false);
        setKey(mc.gameSettings.keyBindSneak, false);
        setKey(mc.gameSettings.keyBindAttack, false);
        setKey(mc.gameSettings.keyBindUseItem, false);
    }
}
