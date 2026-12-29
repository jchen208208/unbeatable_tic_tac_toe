import torch
import torch.nn.functional as F
from model import TicTacToeNet
from dataset import load_data

def compute_loss(net, X, T, legal):
    scores = net.forward(X)
    scores = scores.masked_fill(~legal, -1e9)
    loss = F.cross_entropy(scores, T)
    return loss

X, T, legal = load_data()
net = TicTacToeNet()
optimizer = torch.optim.Adam(net.parameters(), lr=0.003)

for step in range(1001):
    loss = compute_loss(net, X, T, legal) # calculates loss
    optimizer.zero_grad() # clears old gradient
    loss.backward() # calculates new gradient
    optimizer.step() # changes the weights (step)

    if step % 100 == 0:
        print(step, loss.item())

torch.save(net.state_dict(), "model.pt") # saves weights