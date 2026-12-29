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