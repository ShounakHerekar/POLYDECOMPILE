import dis
import importlib.util
import io
import marshal
import os
import sys
from typing import Any
from polydecompile.models import FunctionUnit, NormalizedInstruction, UnpackedArtifact

try:
    import xdis.load
    import xdis.std as xdis_dis
    HAS_XDIS = True
except ImportError:
    HAS_XDIS = False


class PycFrontend:
    """Layer 1: Unpacks Python .pyc files from Python 3.7 through 3.14+."""

    @staticmethod
    def unpack(filepath: str) -> UnpackedArtifact:
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"File not found: {filepath}")

        with open(filepath, "rb") as f:
            magic = f.read(4)

        current_magic = importlib.util.MAGIC_NUMBER
        if magic == current_magic:
            with open(filepath, "rb") as f:
                f.read(16)  # Skip 16-byte .pyc header
                module_code = marshal.load(f)
            loader = "native_marshal"
            version = ".".join(map(str, sys.version_info[:3]))
        elif HAS_XDIS:
            ver_tuple, _, _, module_code, _, _, _ = xdis.load.load_module(filepath)
            loader = "xdis"
            version = ".".join(map(str, ver_tuple[:3]))
        else:
            raise RuntimeError(
                f"Magic mismatch ({magic.hex()}). Install `xdis` for Python 3.7-3.13 support."
            )

        functions: list[FunctionUnit] = []
        for const in module_code.co_consts:
            if hasattr(const, "co_code"):
                functions.append(PycFrontend._extract_function_unit(const, loader))

        return UnpackedArtifact(
            filepath=filepath,
            source_format="python_pyc",
            compiler_version=f"Python {version}",
            loader_used=loader,
            functions=functions,
        )

    @staticmethod
    def _extract_function_unit(code_obj: Any, loader: str) -> FunctionUnit:
        raw_ins = (
            dis.get_instructions(code_obj)
            if loader == "native_marshal"
            else xdis_dis.get_instructions(code_obj)
        )
        norm_ins = [
            NormalizedInstruction(
                offset=i.offset,
                opname=i.opname,
                arg=i.arg,
                argval=i.argval,
                argrepr=str(getattr(i, "argrepr", "")),
                is_jump_target=bool(getattr(i, "is_jump_target", False)),
            )
            for i in raw_ins
        ]

        buf = io.StringIO()
        if loader == "native_marshal":
            dis.dis(code_obj, file=buf)
        else:
            xdis_dis.dis(code_obj, file=buf)

        raw_dump = (
            f"Function: {code_obj.co_name}\n"
            f"Args/Locals: {code_obj.co_varnames}\n"
            f"Constants: {code_obj.co_consts}\n"
            f"Names: {code_obj.co_names}\n"
            f"Bytecode:\n{buf.getvalue()}"
        )

        return FunctionUnit(
            name=code_obj.co_name,
            arg_names=list(code_obj.co_varnames[: code_obj.co_argcount]),
            var_names=tuple(code_obj.co_varnames),
            constants=tuple(code_obj.co_consts),
            names=tuple(code_obj.co_names),
            instructions=norm_ins,
            raw_disassembly=raw_dump,
            raw_code_obj=code_obj,
        )


if __name__ == "__main__":
    for sample in ["samples/secret.pyc", "samples/obf_hash.pyc", "samples/test1_peak.pyc"]:
        art = PycFrontend.unpack(sample)
        fn = art.functions[0]
        print(
            f"[+] Layer 1 Unpacked: {sample:<22} | {art.compiler_version} ({art.loader_used}) "
            f"| Function: {fn.name}({', '.join(fn.arg_names)}) [{len(fn.instructions)} opcodes]"
        )
