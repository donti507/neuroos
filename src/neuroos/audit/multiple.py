def tail(k, alpha=0.05):
    if not isinstance(k, int) or k < 1 or not 0 < alpha < 1:
        raise ValueError("Invalid family")
    return alpha / (2 * k)
