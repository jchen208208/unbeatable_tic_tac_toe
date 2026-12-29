_WIN_LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

def check_win(board):
    for a, b, c in _WIN_LINES:
        if board[a] != ' ' and board[a] == board[b] == board[c]:
            return board[a]
    return None

def minimax(board, turn, me, opp, depth, alpha, beta):
    winner = check_win(board)
    if winner == me:
        return 10 - depth
    if winner == opp:
        return depth - 10
    if ' ' not in board:
        return 0

    if turn == me:
        best = float('-inf')
        for i in range(9):
            if board[i] != ' ':
                continue
            board[i] = me
            score = minimax(board, opp, me, opp, depth + 1, alpha, beta)
            board[i] = ' '
            best = max(best, score)
            alpha = max(alpha, score)
            if alpha >= beta:
                break

    else:
        best = float('inf')
        for i in range(9):
            if board[i] != ' ':
                continue
            board[i] = opp
            score = minimax(board, me, me, opp, depth + 1, alpha, beta)
            board[i] = ' '
            best = min(best, score)
            beta = min(beta, score)
            if beta <= alpha:
                break

    return best

def best_moves(board, me, opp):
    best = float('-inf')
    bests = []
    for i in range(9):
        if board[i] != ' ':
            continue

        board[i] = me
        score = minimax(board, opp, me, opp, 0, float('-inf'), float('inf'))
        if score > best:
            best = score
            bests = [i]
        elif score == best:
            bests.append(i)
        board[i] = ' '

    return bests