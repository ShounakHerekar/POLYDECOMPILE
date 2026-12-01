from dataclasses import dataclass
from typing import Any


@dataclass
class NormalizedInstruction:
    """Version-agnostic Python bytecode instruction (v3.7 - v3.14+)."""
    offset: int
    opname: str
    arg: Any
    argval: Any
    argrepr: str
    is_jump_target: bool = False


@dataclass
class FunctionUnit:
    """Represents a single extracted function ready for decompilation."""
    name: str
    arg_names: list[str]
    var_names: tuple[str, ...]
    constants: tuple[Any, ...]
    names: tuple[str, ...]
    instructions: list[NormalizedInstruction]
    raw_disassembly: str
    raw_code_obj: Any


@dataclass
class UnpackedArtifact:
    """Standard output of any Frontend Unpacker (Layer 1)."""
    filepath: str
    source_format: str
    compiler_version: str
    loader_used: str
    functions: list[FunctionUnit]
