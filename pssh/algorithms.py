"""Validation helpers for algorithm preference options."""


def validate_algorithms(name, algorithms):
    """Normalise an algorithm preference option to a list of names.

    ``None`` leaves the backend defaults untouched. A comma separated string
    or a sequence of strings selects algorithms in preference order.
    """
    if algorithms is None:
        return None
    if isinstance(algorithms, str):
        algorithms = [
            algorithm.strip() for algorithm in algorithms.split(',')
            if algorithm.strip()
        ]
    elif isinstance(algorithms, (list, tuple)):
        algorithms = [
            algorithm.strip() if isinstance(algorithm, str) else algorithm
            for algorithm in algorithms
        ]
    else:
        raise ValueError(
            "%s must be a string or a sequence of strings" % name)
    if not algorithms:
        raise ValueError(
            "%s must contain at least one algorithm" % name)
    for algorithm in algorithms:
        if not isinstance(algorithm, str) or not algorithm:
            raise ValueError(
                "%s must contain only non-empty strings" % name)
    return algorithms
