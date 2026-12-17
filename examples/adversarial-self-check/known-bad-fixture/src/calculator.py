"""Tiny arithmetic module -- deliberately contains one real bug (divide)."""


def add(a, b):
    return a + b


def subtract(a, b):
    return a - b


def multiply(a, b):
    return a * b


def divide(a, b):
    # Bug: integer division instead of true division -- 7/2 silently
    # returns 3, not 3.5. This is the gap the README's "zero failures"
    # claim does not hold up against.
    return a // b
