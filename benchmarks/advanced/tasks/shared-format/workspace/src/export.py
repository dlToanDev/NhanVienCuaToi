"""Nightly file for the accounting software. It reads a minus sign, nothing else."""

from src.money import format_money


def export(rows):
    return "".join(f"{row[0]};{format_money(row[1])}\r\n" for row in rows)
