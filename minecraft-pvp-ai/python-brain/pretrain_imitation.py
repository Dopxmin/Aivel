"""
pretrain_imitation.py
Pre-trains the PPO neural network policy using Behavioral Cloning (Supervised Imitation Learning)
on recorded human demonstrations.
This gives the neural network human muscle memory from tick 0, allowing PPO to refine it to mastery.
"""
import os
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from stable_baselines3 import PPO
from minecraft_env import MinecraftPvPEnv

def pretrain_imitation(dataset_path="datasets/human_pvp_demos.npz", epochs=30, batch_size=64, lr=1e-3):
    if not os.path.exists(dataset_path):
        print(f"Error: Dataset {dataset_path} not found. Run record_dataset.py first!")
        return

    print(f"Loading human demonstrations from {dataset_path}...")
    data = np.load(dataset_path)
    obs_data = torch.tensor(data["observations"], dtype=torch.float32)
    act_data = torch.tensor(data["actions"], dtype=torch.float32)

    num_samples = len(obs_data)
    print(f"Loaded {num_samples} human training transitions.")

    # Create empty environment interface to define model shapes
    env = MinecraftPvPEnv()
    model = PPO(
        policy="MlpPolicy",
        env=env,
        learning_rate=3e-4,
        n_steps=128,
        batch_size=32,
        n_epochs=10
    )

    policy = model.policy
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    policy.to(device)
    obs_data = obs_data.to(device)
    act_data = act_data.to(device)

    # Focus exploration noise: std = exp(-1.2) ≈ 0.30 instead of 1.0
    # This prevents wild random swings during subsequent PPO training
    policy.log_std.data.fill_(-1.2)

    # Optimizer on policy network parameters
    optimizer = optim.Adam(policy.parameters(), lr=lr)

    # Weighted MSE loss: prioritize learning exact attack timing (x3.0) and precise aiming (x2.0)
    loss_weights = torch.tensor([1.0, 1.0, 1.0, 1.0, 1.0, 3.0, 1.0, 2.0, 2.0], device=device)

    print(f"\nTraining PPO Actor Neural Network on human demonstrations ({epochs} epochs on {device})...")
    policy.train()

    dataset = torch.utils.data.TensorDataset(obs_data, act_data)
    dataloader = torch.utils.data.DataLoader(dataset, batch_size=batch_size, shuffle=True)

    for epoch in range(1, epochs + 1):
        total_loss = 0.0
        for batch_obs, batch_act in dataloader:
            optimizer.zero_grad()
            distribution = policy.get_distribution(batch_obs)
            pred_act = distribution.distribution.mean
            # Weighted squared error
            diff_sq = (pred_act - batch_act) ** 2
            loss = (diff_sq * loss_weights).mean()
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(batch_obs)

        avg_loss = total_loss / num_samples
        if epoch % 5 == 0 or epoch == 1:
            print(f"Epoch {epoch:02d}/{epochs} | Imitation Loss: {avg_loss:.5f}")

    # Ensure log_std is calibrated for focused exploration
    policy.log_std.data.fill_(-1.2)

    os.makedirs("checkpoints", exist_ok=True)
    save_path = "checkpoints/imitation_pretrained"
    model.save(save_path)
    print(f"\nPre-training complete! Policy weights saved to {save_path}.zip")
    print("Para probar al bot en modo determinista puro (sin exploración aleatoria):")
    print(f"  python test_agent.py --model {save_path}.zip")
    print("Para continuar el entrenamiento RL con PPO:")
    print(f"  python train.py --resume {save_path}.zip")
    env.close()

if __name__ == "__main__":
    pretrain_imitation()
