"""One guarded placement per command, using literal Java Edition block states."""
import re

from .job import AIR, BLOCKS, SOLIDS, Position, neighbors
from .rcon import Rcon

Cells = dict[Position, str]


class AdapterError(RuntimeError):
    """A guard or acknowledgment failed. Never include server text in reports."""


def _validate_position(position: Position) -> None:
    if (type(position) is not tuple or len(position) != 3
            or any(type(n) is not int for n in position)):
        raise AdapterError("Expected an integer block position")
    x, y, z = position
    if not (-30_000_000 <= x < 30_000_000 and -64 <= y < 320 and -30_000_000 <= z < 30_000_000):
        raise AdapterError("Position outside Overworld bounds")


def _validate(expected: Cells) -> None:
    if type(expected) is not dict or not 1 <= len(expected) <= 7:
        raise AdapterError("Expected one to seven cells")
    for position, block in expected.items():
        _validate_position(position)
        if type(block) is not str or (block != AIR and block not in BLOCKS):
            raise AdapterError("Unsupported block in guard")


def _validate_placement(expected: Cells, position: Position, desired: str) -> None:
    _validate_position(position)
    if type(desired) is not str or desired not in BLOCKS:
        raise AdapterError("Unsupported placement")
    adjacent = neighbors(position)
    if expected.keys() != {position, *adjacent}:
        raise AdapterError("Placement requires the target and six neighbors")
    if expected[position] != AIR or expected[adjacent[0]] not in SOLIDS:
        raise AdapterError("Placement requires air above a support")


class Memory:
    """Synthetic state for local rehearsals. Unspecified cells contain air."""

    def __init__(self, blocks: Cells):
        self.blocks = blocks.copy()

    def check(self, expected: Cells) -> None:
        _validate(expected)
        for position, block in expected.items():
            if self.blocks.get(position, AIR) != block:
                raise AdapterError(f"Simulated block mismatch at {position}")

    def place(self, expected: Cells, position: Position, desired: str) -> None:
        self.check(expected)
        _validate_placement(expected, position, desired)
        self.blocks[position] = desired


class Vanilla:
    """Use an open, trusted RCON session. Never submit free-form commands."""

    def __init__(self, client: Rcon, ticket: str):
        if type(ticket) is not str or not re.fullmatch("[a-f0-9]{64}", ticket):
            raise AdapterError("Invalid deployment ticket")
        self._client = client
        self._prefix = ('execute in minecraft:overworld if data storage mcagent:control '
                        f'{{ticket:"{ticket}"}} unless entity @a')

    def _guard(self, expected: Cells) -> str:
        _validate(expected)
        cells = [(" ".join(map(str, pos)), block) for pos, block in sorted(expected.items())]
        # Ensure the entire footprint is loaded before examining any block.
        loaded = "".join(f" if loaded {pos}" for pos, _ in cells)
        matches = "".join(f" if block {pos} {block}" for pos, block in cells)
        return self._prefix + loaded + matches

    def check(self, expected: Cells) -> None:
        reply = self._client.command(self._guard(expected) + " run time query gametime")
        if type(reply) is not str or not re.fullmatch("The time is [0-9]+", reply):
            raise AdapterError("Server did not confirm all conditions")

    def place(self, expected: Cells, position: Position, desired: str) -> None:
        guard = self._guard(expected)
        _validate_placement(expected, position, desired)
        x, y, z = position
        # Repeat every condition inside the write command, even after a successful check.
        command = guard + f" run setblock {x} {y} {z} {desired} keep"
        if self._client.command(command) != f"Changed the block at {x}, {y}, {z}":
            raise AdapterError("Placement unconfirmed. Reconcile before continuing")
