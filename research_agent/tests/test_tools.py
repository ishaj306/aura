"""The calculator tool: correct arithmetic, and bounded cost on hostile input."""

import time

import pytest

from aura.tools import calculator


def calc(expression: str) -> str:
    return calculator.invoke({"expression": expression})


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("2900 * 0.08", "232.0"),
        ("(1 + 2) * 3", "9"),
        ("2 ** 10", "1024"),
        ("-7 // 2", "-4"),
        ("10 % 3", "1"),
    ],
)
def test_arithmetic(expression, expected):
    assert calc(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('echo hi')",
        "open('x')",
        "[1, 2, 3]",
        "'a' * 3",
        "True + 1",
    ],
)
def test_non_arithmetic_is_refused(expression):
    assert calc(expression).startswith("ERROR")


@pytest.mark.parametrize("expression", ["9**9**9**9", "10**100000", "2**(10**9)"])
def test_huge_powers_are_refused_quickly(expression):
    start = time.perf_counter()
    result = calc(expression)
    assert result.startswith("ERROR")
    assert time.perf_counter() - start < 1.0


def test_repeated_multiplication_cannot_grow_without_bound():
    assert calc("*".join(["10**200"] * 3)).startswith("ERROR")


def test_overlong_expression_is_refused():
    assert calc("1+" * 200 + "1").startswith("ERROR")


def test_division_by_zero_reports_error():
    assert calc("1/0").startswith("ERROR")
