import torch
from dataset import load_data
from model import TicTacToeNet

def accuracy(net, X, T, legal):
    count = 0
    scores = net.forward(X)
    scores = scores.masked_fill(~legal, -1e9)
    picks = scores.argmax(dim=1) #argmax returns index of max value, on a list, do lst.index(max(lst))
    for i in range(len(T)):
        if T[i][picks[i]] != 0:
            count += 1
    return count / len(T)

if __name__ == "__main__":
    X, T, legal = load_data()
    net = TicTacToeNet()
    net.load_state_dict(torch.load("model.pt", weights_only=True))
    print(accuracy(net, X, T, legal))