"""
Test / Evaluate a trained PPO agent in Minecraft 1.8.9.
"""
import argparse
from stable_baselines3 import PPO
from minecraft_env import MinecraftPvPEnv

def run_agent(model_path: str):
    print("==================================================")
    print(f"      Evaluating Model: {model_path}             ")
    print("==================================================")
    print("Connecting to Minecraft bridge...")

    env = MinecraftPvPEnv(host="127.0.0.1", port=5000)
    model = PPO.load(model_path)

    obs, _ = env.reset()
    try:
        while True:
            action, _states = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(action)
            if terminated or truncated:
                print(f"Duel ended! Resetting... (Reward: {reward})")
                obs, _ = env.reset()
    except KeyboardInterrupt:
        print("\nStopping evaluation.")
    finally:
        env.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate Trained Agent")
    parser.add_argument("--model", type=str, default="checkpoints/ppo_pvp_final.zip", help="Path to model .zip")
    args = parser.parse_args()

    run_agent(args.model)
