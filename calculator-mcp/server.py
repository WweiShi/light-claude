#!/usr/bin/env python3
"""Calculator MCP Server - Multi-function calculator.

Provides arithmetic operations, scientific calculations, expression evaluation, etc.
"""

import asyncio
import ast
import math
import operator

from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Create server
# ---------------------------------------------------------------------------
mcp = FastMCP("calculator")


# ---------------------------------------------------------------------------
# Basic Arithmetic
# ---------------------------------------------------------------------------

@mcp.tool()
async def add(a: float, b: float) -> str:
    """Addition: a + b

    Args:
        a: First number
        b: Second number
    """
    result = a + b
    return f"{a} + {b} = {result}"


@mcp.tool()
async def subtract(a: float, b: float) -> str:
    """Subtraction: a - b

    Args:
        a: Minuend
        b: Subtrahend
    """
    result = a - b
    return f"{a} - {b} = {result}"


@mcp.tool()
async def multiply(a: float, b: float) -> str:
    """Multiplication: a * b

    Args:
        a: First factor
        b: Second factor
    """
    result = a * b
    return f"{a} * {b} = {result}"


@mcp.tool()
async def divide(a: float, b: float) -> str:
    """Division: a / b

    Args:
        a: Dividend
        b: Divisor (cannot be zero)
    """
    if b == 0:
        return "Error: Division by zero!"
    result = a / b
    return f"{a} / {b} = {result}"


@mcp.tool()
async def modulus(a: float, b: float) -> str:
    """Modulus (remainder): a % b

    Args:
        a: Dividend
        b: Divisor (cannot be zero)
    """
    if b == 0:
        return "Error: Division by zero!"
    result = a % b
    return f"{a} % {b} = {result}"


# ---------------------------------------------------------------------------
# Scientific Calculations
# ---------------------------------------------------------------------------

@mcp.tool()
async def power(base: float, exponent: float) -> str:
    """Power: base raised to exponent

    Args:
        base: The base number
        exponent: The exponent
    """
    result = base ** exponent
    return f"{base}^{exponent} = {result}"


@mcp.tool()
async def sqrt(x: float) -> str:
    """Square root

    Args:
        x: Radicand (must be >= 0)
    """
    if x < 0:
        return "Error: Cannot take square root of a negative number!"
    result = math.sqrt(x)
    return f"sqrt({x}) = {result}"


@mcp.tool()
async def nth_root(x: float, n: int) -> str:
    """n-th root

    Args:
        x: Radicand
        n: Root index (positive integer, e.g. 3 for cube root)
    """
    if n <= 0:
        return "Error: Root index must be a positive integer!"
    if x < 0 and n % 2 == 0:
        return "Error: Cannot take even root of a negative number!"
    if x < 0:
        result = -((-x) ** (1.0 / n))
    else:
        result = x ** (1.0 / n)
    return f"root({x}, {n}) = {result}"


@mcp.tool()
async def sin(angle: float, unit: str = "rad") -> str:
    """Sine function

    Args:
        angle: Angle value
        unit: Angle unit: "rad" (radians, default) or "deg" (degrees)
    """
    if unit == "deg":
        angle = math.radians(angle)
    result = math.sin(angle)
    return f"sin({angle}) = {result}"


@mcp.tool()
async def cos(angle: float, unit: str = "rad") -> str:
    """Cosine function

    Args:
        angle: Angle value
        unit: Angle unit: "rad" (radians, default) or "deg" (degrees)
    """
    if unit == "deg":
        angle = math.radians(angle)
    result = math.cos(angle)
    return f"cos({angle}) = {result}"


@mcp.tool()
async def tan(angle: float, unit: str = "rad") -> str:
    """Tangent function

    Args:
        angle: Angle value
        unit: Angle unit: "rad" (radians, default) or "deg" (degrees)
    """
    if unit == "deg":
        angle = math.radians(angle)
    result = math.tan(angle)
    return f"tan({angle}) = {result}"


@mcp.tool()
async def log(x: float, base: float = 10) -> str:
    """Logarithm of x with given base

    Args:
        x: Argument (must be > 0)
        base: Base (default 10, must be > 0 and != 1)
    """
    if x <= 0:
        return "Error: Argument must be positive!"
    if base <= 0 or base == 1:
        return "Error: Base must be positive and not equal to 1!"
    result = math.log(x, base)
    return f"log_{base}({x}) = {result}"


@mcp.tool()
async def ln(x: float) -> str:
    """Natural logarithm (base e)

    Args:
        x: Argument (must be > 0)
    """
    if x <= 0:
        return "Error: Argument must be positive!"
    result = math.log(x)
    return f"ln({x}) = {result}"


@mcp.tool()
async def factorial(n: int) -> str:
    """Factorial: n! = 1 * 2 * ... * n

    Args:
        n: Non-negative integer (0 <= n <= 1000)
    """
    if n < 0:
        return "Error: Factorial is only defined for non-negative integers!"
    if n > 1000:
        return "Error: Number too large, please use n <= 1000!"
    result = math.factorial(n)
    return f"{n}! = {result}"


@mcp.tool()
async def abs_value(x: float) -> str:
    """Absolute value |x|

    Args:
        x: Any real number
    """
    result = abs(x)
    return f"|{x}| = {result}"


# ---------------------------------------------------------------------------
# Expression Evaluation
# ---------------------------------------------------------------------------

_SAFE_NODES = {
    ast.Expression, ast.Constant, ast.BinOp, ast.UnaryOp,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
    ast.USub, ast.UAdd,
    ast.Call, ast.Name, ast.Load, ast.Attribute,
    ast.Tuple, ast.List,  # for max(1,2,3) and [1,2,3]
    ast.keyword,
}

_SAFE_FUNCTIONS = {
    "sin", "cos", "tan", "asin", "acos", "atan", "atan2",
    "sinh", "cosh", "tanh",
    "exp", "log", "log10", "log2", "sqrt", "pow",
    "fabs", "ceil", "floor",
    "degrees", "radians",
    "gcd", "lcm", "comb", "perm",
    "abs", "max", "min", "sum", "round",
}

_SAFE_CONSTANTS = {"pi", "e", "tau", "inf", "nan", "math"}

_EVAL_GLOBALS = {
    "__builtins__": {},
    "math": math,  # for math.sin(...) syntax
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "atan2": math.atan2,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "exp": math.exp, "log": math.log, "log10": math.log10, "log2": math.log2,
    "sqrt": math.sqrt, "pow": math.pow,
    "fabs": math.fabs, "ceil": math.ceil, "floor": math.floor,
    "round": round,
    "degrees": math.degrees, "radians": math.radians,
    "gcd": math.gcd, "lcm": math.lcm, "comb": math.comb, "perm": math.perm,
    "pi": math.pi, "e": math.e, "tau": math.tau,
    "inf": math.inf, "nan": math.nan,
    "abs": abs, "max": max, "min": min, "sum": sum,
}


def _validate_ast(node, path: str = "") -> str | None:
    """Recursively validate AST nodes. Returns error message or None."""
    node_type = type(node)

    if node_type not in _SAFE_NODES:
        return f"Error: Disallowed expression type '{node_type.__name__}' at {path}"

    if isinstance(node, ast.Constant):
        if not isinstance(node.value, (int, float)):
            return f"Error: Only numeric constants allowed at {path}"
    elif isinstance(node, ast.Name):
        if node.id not in _SAFE_FUNCTIONS and node.id not in _SAFE_CONSTANTS:
            return f"Error: Unknown name '{node.id}' at {path}"
    elif isinstance(node, ast.Attribute):
        if not isinstance(node.value, ast.Name) or node.value.id != "math":
            return f"Error: Only 'math.*' attributes allowed at {path}"
        if node.attr not in _SAFE_FUNCTIONS and node.attr not in _SAFE_CONSTANTS:
            return f"Error: Unknown math attribute 'math.{node.attr}' at {path}"
    elif isinstance(node, ast.Call):
        # Validate function name
        func = node.func
        if isinstance(func, ast.Name):
            if func.id not in _SAFE_FUNCTIONS:
                return f"Error: Unknown function '{func.id}' at {path}"
        elif isinstance(func, ast.Attribute):
            if not (isinstance(func.value, ast.Name) and func.value.id == "math"):
                return f"Error: Only 'math.*' functions allowed at {path}"
            if func.attr not in _SAFE_FUNCTIONS:
                return f"Error: Unknown math function 'math.{func.attr}' at {path}"
        else:
            return f"Error: Unsupported function call at {path}"

    # Recursively validate children
    for field_name, field_value in ast.iter_fields(node):
        if isinstance(field_value, ast.AST):
            err = _validate_ast(field_value, f"{path}.{field_name}")
            if err:
                return err
        elif isinstance(field_value, list):
            for i, item in enumerate(field_value):
                if isinstance(item, ast.AST):
                    err = _validate_ast(item, f"{path}.{field_name}[{i}]")
                    if err:
                        return err

    return None


@mcp.tool()
async def eval_expr(expression: str) -> str:
    """Safely evaluate a mathematical expression.

    Supports: + - * / // % ** ^ operators, parentheses, and common math functions.
    You can use functions directly without 'math.' prefix, e.g. sin(0.5), log(100, 10), sqrt(16).
    Also use 'math.' prefix if preferred, e.g. math.sin(0.5).
    Available functions: sin, cos, tan, asin, acos, atan, atan2, sinh, cosh, tanh,
    exp, log, log10, log2, sqrt, pow, fabs, ceil, floor, round,
    degrees, radians, gcd, lcm, comb, perm, abs, max, min, sum.
    Available constants: pi, e, tau, inf, nan.

    Examples:
      - "2 + 3 * 4"
      - "(5^2 + 12^2)^0.5"
      - "sin(pi / 2)"
      - "log(1000, 10)"
      - "max(3, 7, 2)"
      - "round(3.14159, 2)"

    Args:
        expression: Mathematical expression string
    """
    expr = expression.strip()
    if not expr:
        return "Error: Expression is empty!"

    # Replace ^ with ** for power
    expr = expr.replace("^", "**")

    # Parse and validate via AST (Abstract Syntax Tree)
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        return f"Error: Syntax error - {e}"

    err = _validate_ast(tree)
    if err:
        return err

    try:
        result = eval(expr, _EVAL_GLOBALS, {})
        return f"{expression} = {result}"
    except ZeroDivisionError:
        return "Error: Division by zero!"
    except Exception as e:
        return f"Error: Invalid expression - {type(e).__name__}: {e}"


# ---------------------------------------------------------------------------
# Statistics & Utilities
# ---------------------------------------------------------------------------

@mcp.tool()
async def sum_numbers(numbers: str) -> str:
    """Sum a list of numbers. Input as comma-separated values.

    Args:
        numbers: Comma-separated numbers, e.g. "1,2,3,4,5"
    """
    try:
        nums = [float(x.strip()) for x in numbers.split(",") if x.strip()]
    except ValueError:
        return "Error: Invalid format, please use comma-separated numbers!"
    if not nums:
        return "Error: No valid numbers provided!"
    total = sum(nums)
    return f"sum({numbers}) = {total}"


@mcp.tool()
async def average(numbers: str) -> str:
    """Calculate the average of a list of numbers. Input as comma-separated values.

    Args:
        numbers: Comma-separated numbers, e.g. "1,2,3,4,5"
    """
    try:
        nums = [float(x.strip()) for x in numbers.split(",") if x.strip()]
    except ValueError:
        return "Error: Invalid format, please use comma-separated numbers!"
    if not nums:
        return "Error: No valid numbers provided!"
    avg = sum(nums) / len(nums)
    return f"average({numbers}) = {avg}"


# ---------------------------------------------------------------------------
# Unit Conversion
# ---------------------------------------------------------------------------

@mcp.tool()
async def convert_temperature(value: float, from_unit: str, to_unit: str) -> str:
    """Temperature unit conversion. Supports C (Celsius), F (Fahrenheit), K (Kelvin).

    Args:
        value: Numeric value
        from_unit: Source unit: "C", "F", or "K"
        to_unit: Target unit: "C", "F", or "K"
    """
    from_unit = from_unit.upper()
    to_unit = to_unit.upper()

    # Convert to Celsius first
    if from_unit == "C":
        celsius = value
    elif from_unit == "F":
        celsius = (value - 32) * 5 / 9
    elif from_unit == "K":
        celsius = value - 273.15
    else:
        return f"Error: Unsupported source unit '{from_unit}', use C, F, or K."

    # Convert from Celsius to target
    if to_unit == "C":
        result = celsius
    elif to_unit == "F":
        result = celsius * 9 / 5 + 32
    elif to_unit == "K":
        result = celsius + 273.15
    else:
        return f"Error: Unsupported target unit '{to_unit}', use C, F, or K."

    return f"{value}{from_unit} = {result:.4f}{to_unit}"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    asyncio.run(mcp.run_stdio_async())


if __name__ == "__main__":
    main()
