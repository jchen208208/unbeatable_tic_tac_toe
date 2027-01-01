from ttt_minimax import check_win
from computer import net_move

results = {"win": 0, "draw": 0, "loss": 0}
_OTHER = {'X': 'O', 'O': 'X'}

def play_all(net, board, turn, me):
    if check_win(board) == me:
        results["win"] += 1
    elif check_win(board) == _OTHER[me]:
        results["loss"] += 1
    elif ' ' not in board:
        results["draw"] += 1

    elif turn == me:
        best_move = net_move(net, board, turn)
        board[best_move] = me
        play_all(net, board, _OTHER[turn], me)
        board[best_move] = ' '

    else:
        for i in range(9):
            if board[i] == ' ':
                board[i] = turn
                play_all(net, board, _OTHER[turn], me)
                board[i] = ' '

if __name__ == "__main__":
    import torch
    from model import TicTacToeNet

    net = TicTacToeNet()
    net.load_state_dict(torch.load("model.pt", weights_only=True))

    for me in ['X', 'O']:
        results.update(win=0, draw=0, loss=0)
        play_all(net, [' '] * 9, 'X', me)
        print(me, results)