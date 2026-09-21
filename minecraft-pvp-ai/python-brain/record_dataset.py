"""
record_dataset.py
Records human gameplay demonstrations in Minecraft 1.8.9 for Behavioral Cloning / Imitation Learning.
The user plays manually against zombies or in a duel, and this script logs:
(Observation Vector [24], Human Action Vector [9])
to build an authentic human training dataset.
"""
import os
import json
import time
import numpy as np
from bridge_server import BridgeServer

def extract_human_action(human_input: dict, prev_yaw: float, curr_yaw: float, prev_pitch: float, curr_pitch: float) -> np.ndarray:
    fwd = 1.0 if human_input.get("forward", False) else (-0.8 if human_input.get("back", False) else 0.0)
    strafe = 0.8 if human_input.get("right", False) else (-0.8 if human_input.get("left", False) else 0.0)
    jump = 1.0 if human_input.get("jump", False) else -1.0
    sneak = 1.0 if human_input.get("sneak", False) else -1.0
    sprint = 1.0 if human_input.get("sprint", False) else -1.0
    attack = 1.0 if human_input.get("attack", False) else -1.0
    use_item = 1.0 if human_input.get("useItem", False) else -1.0

    # Yaw and pitch diffs
    dyaw = (curr_yaw - prev_yaw + 180.0) % 360.0 - 180.0
    dpitch = curr_pitch - prev_pitch
    norm_dyaw = float(np.clip(dyaw / 20.0, -1.0, 1.0))
    norm_dpitch = float(np.clip(dpitch / 15.0, -1.0, 1.0))

    return np.array([fwd, strafe, jump, sneak, sprint, attack, use_item, norm_dyaw, norm_dpitch], dtype=np.float32)

def extract_obs_vector(state: dict) -> np.ndarray:
    player = state.get("player", {})
    target = state.get("target", {})
    ground = state.get("groundGrid", [0.0] * 9)

    p_health = np.clip(player.get("health", 20.0) / 20.0, 0.0, 1.0)
    p_hurt = np.clip(player.get("hurtTime", 0) / 10.0, 0.0, 1.0)
    p_fall = np.clip(player.get("fallDistance", 0.0) / 10.0, 0.0, 1.0)
    p_ground = 1.0 if player.get("onGround", True) else 0.0
    p_sprint = 1.0 if player.get("isSprinting", False) else 0.0

    t_exists = 1.0 if target.get("exists", False) else 0.0
    t_dist = np.clip(target.get("distance", 30.0) / 30.0, 0.0, 1.0)
    t_rel_yaw = np.clip(target.get("relativeYaw", 0.0) / 180.0, -1.0, 1.0)
    t_rel_pitch = np.clip(target.get("relativePitch", 0.0) / 90.0, -1.0, 1.0)
    t_hp = np.clip(target.get("health", 20.0) / 20.0, 0.0, 1.0)
    t_hurt = np.clip(target.get("hurtTime", 0) / 10.0, 0.0, 1.0)
    t_dx = np.clip(target.get("dx", 0.0) / 15.0, -1.0, 1.0)
    t_dy = np.clip(target.get("dy", 0.0) / 10.0, -1.0, 1.0)
    t_dz = np.clip(target.get("dz", 0.0) / 15.0, -1.0, 1.0)
    t_crosshair = 1.0 if target.get("crosshairOnTarget", False) else 0.0

    norm_ground = [float(np.clip(ground[i] / 5.0, -1.0, 1.0)) if i < len(ground) else 0.0 for i in range(9)]

    return np.array([
        p_health, p_hurt, p_fall, p_ground, p_sprint,
        t_exists, t_dist, t_rel_yaw, t_rel_pitch, t_hp, t_hurt, t_dx, t_dy, t_dz, t_crosshair
    ] + norm_ground, dtype=np.float32)

def record_dataset(target_samples=2000, output_path="datasets/human_pvp_demos.npz", overwrite=False):
    import argparse
    os.makedirs("datasets", exist_ok=True)

    # 1. Check for existing recorded dataset to accumulate
    existing_obs = []
    existing_act = []
    if not overwrite and os.path.exists(output_path):
        try:
            data = np.load(output_path)
            existing_obs = list(data["observations"])
            existing_act = list(data["actions"])
            print(f"[Dataset] Encontradas {len(existing_obs)} demostraciones previas en {output_path}.")
            print(f"[Dataset] Modo acumulativo activo: Las nuevas muestras se sumarán al archivo.")
        except Exception as e:
            print(f"[Dataset] Aviso: No se pudo cargar dataset previo ({e}). Se creará uno nuevo.")

    bridge = BridgeServer(host="127.0.0.1", port=5000)
    bridge.start()

    print("==================================================")
    print("      Human PvP Demonstration Recorder (v2.0)     ")
    print("==================================================")
    print("1. Entra a Minecraft con el mod PvPAIMod.")
    print("2. Mantén la IA en PAUSA (control manual para ti).")
    print("3. Entra a tu arena o acércate a zombies/oponentes.")
    print("4. FILTRO INTELIGENTE ACTIVO:")
    print("   - Ignora automáticamente cuando estás quieto en el lobby o menús.")
    print("   - Solo graba cuando hay un oponente cerca (<18m) y te mueves/atacas.")
    print(f"5. Meta de esta sesión: {target_samples} ticks de combate activo.")
    print("6. Presiona Ctrl+C en cualquier momento para guardar y salir.")
    print("==================================================")

    observations = []
    actions = []

    prev_yaw = 0.0
    prev_pitch = 0.0
    last_idle_notice = 0.0

    try:
        while len(observations) < target_samples:
            state = bridge.receive_state()
            if not state:
                continue

            # Always ack to keep socket moving
            bridge.send_action({"paused": True})

            player = state.get("player", {})
            target = state.get("target", {})
            curr_yaw = player.get("yaw", 0.0)
            curr_pitch = player.get("pitch", 0.0)
            human_input = state.get("humanInput", {})

            target_exists = target.get("exists", False)
            target_dist = target.get("distance", 999.0)

            # Check if player is actively pressing movement or attack keys
            keys_active = any([
                human_input.get("forward", False),
                human_input.get("back", False),
                human_input.get("left", False),
                human_input.get("right", False),
                human_input.get("jump", False),
                human_input.get("attack", False),
                human_input.get("sprint", False),
                human_input.get("useItem", False),
            ])
            # Check mouse motion
            mouse_moved = (abs(curr_yaw - prev_yaw) > 0.4) or (abs(curr_pitch - prev_pitch) > 0.4)

            # Smart combat filter:
            # We record ONLY if an opponent is within combat range (< 18m) AND the player is active
            in_combat_range = target_exists and (target_dist <= 18.0)
            is_active = keys_active or mouse_moved

            if in_combat_range and is_active:
                obs_vec = extract_obs_vector(state)
                act_vec = extract_human_action(human_input, prev_yaw, curr_yaw, prev_pitch, curr_pitch)

                observations.append(obs_vec)
                actions.append(act_vec)

                if len(observations) % 50 == 0:
                    target_name = target.get("name", "Enemigo")
                    print(f"[GRABANDO] {len(observations)}/{target_samples} ticks | Target: {target_name} ({target_dist:.1f}m)", flush=True)
            else:
                # User is in lobby, menus, or far from any fight
                now = time.time()
                if now - last_idle_notice > 4.0:
                    if not target_exists:
                        print("[EN ESPERA] Sin oponente cerca (Lobby / Menús). Ticks ignorados para no ensuciar el modelo...", flush=True)
                    elif not is_active:
                        print(f"[EN ESPERA] Inactivo frente a {target.get('name', 'Objetivo')}. Mueve o ataca para reanudar grabación...", flush=True)
                    last_idle_notice = now

            prev_yaw = curr_yaw
            prev_pitch = curr_pitch

    except KeyboardInterrupt:
        print("\n[INFO] Grabación pausada por el usuario.")
    finally:
        bridge.close()

    total_new = len(observations)
    if total_new > 20 or len(existing_obs) > 0:
        all_obs = existing_obs + observations
        all_act = existing_act + actions
        obs_np = np.array(all_obs, dtype=np.float32)
        act_np = np.array(all_act, dtype=np.float32)
        np.savez_compressed(output_path, observations=obs_np, actions=act_np)
        print(f"\n[ÉXITO] Guardadas {total_new} nuevas demostraciones (Total acumulado: {len(all_obs)} ticks en {output_path})!")
        print("Para entrenar la red neuronal con estas demostraciones, ejecuta:")
        print("  python pretrain_imitation.py")
    else:
        print("[AVISO] No se grabaron suficientes muestras activas (<20 ticks). El archivo no fue modificado.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Grabador de demostraciones humanas para PvPAI")
    parser.add_argument("--samples", type=int, default=2000, help="Ticks a grabar en esta sesión (por defecto 2000 = ~1.5 min)")
    parser.add_argument("--overwrite", action="store_true", help="Sobrescribir el dataset en vez de acumular")
    args = parser.parse_args()

    record_dataset(target_samples=args.samples, overwrite=args.overwrite)
