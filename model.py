# 18 inputs → 64 → 64 → 9 scores

import torch
from torch import nn

class TicTacToeNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.layer1 = nn.Linear(18, 64)
        self.layer2 = nn.Linear(64, 64)
        self.layer3 = nn.Linear(64, 9)

    def forward(self, x):
        x = torch.relu(self.layer1(x))
        x = torch.relu(self.layer2(x))
        return self.layer3(x)