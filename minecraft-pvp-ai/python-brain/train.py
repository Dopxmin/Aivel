"""
train.py
Real Reinforcement Learning Trainer for Minecraft 1.8.9 PvP using PPO.
100% Neural Policy with frequent rollout updates (every 128 steps / ~6.4s)
so learning is rapid, continuous, and visible in real time.
"""
import os
import argparse
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback, CheckpointCallback
from minecraft_env import MinecraftPvPEnv
from dashboard_server import start_dashboard_server

class LiveNeuralCallback(BaseCallback):
    """Logs neural network policy updates in real time to the console."""
    def __init__(self, verbose=0):
        super().__init__(verbose)
        self.rollout_count = 0

    def _on_rollout_end(self) -> None:
        self.rollout_count += 1
        steps = self.num_timesteps
        # Compute recent rollout reward
        ep_rewards = self.model.ep_info_buffer
        mean_reward = 0.0
        if ep_rewards and len(ep_rewards) > 0:
            mean_reward = sum(ep["r"] for ep in ep_rewards) / len(ep_rewards)
            
        print(f"\n=======================================================")
        print(f"[PPO NEURAL UPDATE #{self.rollout_count}] Steps: {steps}")
        print(f"Policy neural weights updated via 10 epochs of SGD.")
        print(f"Current Learning Rate: {self.model.learning_rate}")
        print(f"Mean Episode Reward: {mean_reward:.2f}")
        print(f"=======================================================\n", flush=True)

    def _on_step(self) -> bool:
        return True

def train(total_timesteps=100000, resume_path=None):
    os.makedirs("checkpoints", exist_ok=True)
    os.makedirs("logs", exist_ok=True)

    # Launch live web neural brain dashboard
    try:
        start_dashboard_server(port=8080)
    except Exception as e:
        print(f"Notice: Dashboard already running or port in use ({e})")

    print("==================================================")
    print("      Minecraft 1.8.9 PvP Pure Neural Trainer     ")
    print("==================================================")
    print("1. Launch Minecraft 1.8.9 with PvPAIMod installed.")
    print("2. Enter your duel arena / singleplayer world.")
    print("3. Press 'K' in-game to enable the AI bridge.")
    print("4. Live telemetry dashboard: http://localhost:8080")
    print("5. Policy updates every 128 steps (~6.4 seconds).")
    print("==================================================")

    env = MinecraftPvPEnv(host="127.0.0.1", port=5000)

    checkpoint_callback = CheckpointCallback(
        save_freq=1000,
        save_path="./checkpoints/",
        name_prefix="ppo_pvp"
    )
    live_callback = LiveNeuralCallback()

    tb_log = None
    try:
        import tensorboard  # noqa: F401
        tb_log = "./logs/"
    except ImportError:
        pass

    if resume_path and os.path.exists(resume_path):
        print(f"Loading existing model from {resume_path}...")
        try:
            model = PPO.load(resume_path, env=env)
            print("Successfully loaded existing model weights.")
        except Exception as e:
            print(f"Notice: Could not load {resume_path} ({e}). Initializing brand new PPO agent...")
            model = PPO(
                policy="MlpPolicy",
                env=env,
                learning_rate=3e-4,
                n_steps=128,      # Updates every 128 steps (~6.4s) for rapid visible adaptation
                batch_size=32,
                n_epochs=10,
                gamma=0.99,
                gae_lambda=0.95,
                clip_range=0.2,
                ent_coef=0.01,
                verbose=1,
                tensorboard_log=tb_log
            )
    else:
        print("Initializing brand new PPO agent (Pure neural learning)...")
        model = PPO(
            policy="MlpPolicy",
            env=env,
            learning_rate=3e-4,
            n_steps=128,          # Updates every 128 steps (~6.4s)
            batch_size=32,
            n_epochs=10,
            gamma=0.99,
            gae_lambda=0.95,
            clip_range=0.2,
            ent_coef=0.01,
            verbose=1,
            tensorboard_log=tb_log
        )

    print(f"Starting training for {total_timesteps} timesteps...")
    try:
        model.learn(
            total_timesteps=total_timesteps,
            callback=[checkpoint_callback, live_callback],
            progress_bar=False
        )
        model.save("checkpoints/ppo_pvp_final")
        print("Training complete! Model saved to checkpoints/ppo_pvp_final.zip")
    except KeyboardInterrupt:
        print("\nTraining interrupted by user. Saving current weights...")
        model.save("checkpoints/ppo_pvp_interrupted")
        print("Saved to checkpoints/ppo_pvp_interrupted.zip")
    finally:
        env.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Minecraft PvP Agent")
    parser.add_argument("--timesteps", type=int, default=100000, help="Total training timesteps")
    parser.add_argument("--resume", type=str, default=None, help="Path to checkpoint .zip to resume from")
    args = parser.parse_args()

    train(total_timesteps=args.timesteps, resume_path=args.resume)
