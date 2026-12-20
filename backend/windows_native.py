"""Fixed read-only Windows diagnostics; never evaluates model-supplied shell text."""
import asyncio
import os
from pathlib import Path
from .storage import redact

COMMANDS = {
    'nvidia-smi': ('gpu', ()),
    'nvidia-smi.exe': ('gpu', ()),
    'ver': ('cmd', ('/d', '/c', 'ver')),
    'cmd.exe /c ver': ('cmd', ('/d', '/c', 'ver')),
    'get-location': ('powershell', ('Get-Location',)),
    'get-childitem': ('powershell', ('Get-ChildItem -LiteralPath .',)),
    'dir': ('cmd', ('/d', '/c', 'dir')),
}

async def native_diagnostic(command, output, cwd, timeout):
    kind, args = COMMANDS[command.strip().lower()]
    system = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'
    if kind == 'gpu':
        candidates = [system / 'nvidia-smi.exe', Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'NVIDIA Corporation' / 'NVSMI' / 'nvidia-smi.exe']
        exe = next((p for p in candidates if p.is_file()), None)
    elif kind == 'cmd':
        exe = system / 'cmd.exe'
    else:
        exe = system / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
        args = ('-NoLogo', '-NoProfile', '-NonInteractive', '-Command', *args)
    if exe is None or not exe.is_file():
        raise ValueError('Windows diagnostic executable not installed in a supported system location')
    proc = await asyncio.create_subprocess_exec(str(exe), *args, cwd=str(cwd), stdout=-1, stderr=-1, stdin=-3)
    async def drain(pipe, label):
        data = bytearray()
        while chunk := await pipe.read(4096):
            data.extend(chunk)
            if len(data) > 128000:
                raise ValueError('Diagnostic output limit exceeded')
            output(label, redact(data.decode(errors='replace')))
        return redact(data.decode(errors='replace'))
    try:
        async with asyncio.timeout(timeout):
            stdout, stderr, code = await asyncio.gather(drain(proc.stdout, 'stdout'), drain(proc.stderr, 'stderr'), proc.wait())
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    return dict(stdout=stdout, stderr=stderr, exit_code=code, changed=[], platform='windows', shell=kind, backend='native-diagnostic')
