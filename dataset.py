import torch
import json

_OTHER = {'X': 'O', 'O': 'X'}

def encode(board, turn):
    result = []
    for x in board:
        if x == turn:
            result.append(1)
        else:
            result.append(0)
    for o in board:
        if o == _OTHER[turn]:
            result.append(1)
        else:
            result.append(0)
    return result

def make_target(best):
    n = 1 / len(best)
    result = [0] * 9
    for i in best:
        result[i] = n
    return result

def legal_mask(board):
    result = [True] * 9
    for i in range(9):
        if board[i] != ' ':
            result[i] = False
    return result

def load_data():
    with open("positions.json", "r") as f:
        positions = json.load(f)

    inputs, targets, masks = [], [], []
    for p in positions:
        inputs.append(encode(p["board"], p["turn"]))
        targets.append(make_target(p["best"]))
        masks.append(legal_mask(p["board"]))

    X = torch.tensor(inputs, dtype=torch.float32)
    T = torch.tensor(targets, dtype=torch.float32)
    legal = torch.tensor(masks, dtype=torch.bool)
    return X, T, legal

if __name__ == "__main__":
    X, T, legal = load_data()
    print(X.shape, T.shape, legal.shape)
    print(T.sum(dim=1).min(), T.sum(dim=1).max())
    print(T[~legal].sum())
    print(torch.unique(X, dim=0).shape[0])