import torch
from dataset import encode, legal_mask

def net_move(net, board, turn):
    X = torch.tensor(encode(board, turn), dtype=torch.float32)
    legal = torch.tensor(legal_mask(board), dtype=torch.bool)
    scores = net.forward(X)
    scores = scores.masked_fill(~legal, -1e9)
    return scores.argmax().item()