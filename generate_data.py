from ttt_minimax import check_win, best_moves
import json

seen = set()
positions = []
_OTHER = {'X': 'O', 'O': 'X'}

def visit(board, turn):
    key = "".join(board)

    if key in seen:
        return None
    seen.add(key)

    if check_win(board) is not None or ' ' not in board:
        return
    positions.append({"board" : key, "turn" : turn, "best" : best_moves(board, turn, _OTHER[turn])})

    for i in range(9):
        if board[i] == ' ':
            board[i] = turn
            visit(board, _OTHER[turn])
            board[i] = ' '

visit([' '] * 9, 'X')
print(len(positions))
with open("positions.json", "w") as f:
    json.dump(positions, f)