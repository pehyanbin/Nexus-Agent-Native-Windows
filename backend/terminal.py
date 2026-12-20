import asyncio, os, shutil, tempfile
from pathlib import Path
from .files import files, safe, raw, write
from .storage import root, uid, redact


def manifest(pid, folder):
    result = {}
    total = 0
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        f = safe(pid, name, folder)
        if f.is_file():
            result[name] = (raw(f), f.stat().st_mode & 0o111)
            total += len(result[name][0])
        else:
            result[name] = None
        if total > 64000000 or len(result) > 6000:
            raise ValueError("Command workspace exceeds 64 MB or 6000 entries")
    return result


def sync(pid, before, after):
    changed = []
    for k in before.keys() & after.keys():
        if (before[k] is None) != (after[k] is None):
            raise ValueError("Cannot change file type")
    for name in sorted(before.keys() - after.keys(), key=len, reverse=True):
        if before[name] is None:
            safe(pid, name).rmdir()
        else:
            files(pid, "delete_file", name)
        changed.append(name)
    for k in sorted(after, key=len):
        if k in before and before[k] == after[k]:
            continue
        if after[k] is None:
            safe(pid, k).mkdir(exist_ok=True)
        else:
            data, exe = after[k]
            write(pid, k, data, "command")
            safe(pid, k).chmod(0o600 | exe)
        changed.append(k)
    return changed


async def engine_os(docker):
    proc = await asyncio.create_subprocess_exec(docker, "info", "--format", "{{.OSType}}", stdout=-1, stderr=-1, stdin=-3)
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), 10)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    kind = stdout.decode().strip().lower()
    if proc.returncode or kind not in ("linux", "windows"):
        raise ValueError("Cannot detect Docker container operating system")
    return kind


def windows_args(docker, name, stage, cwd, command, shell):
    shells = {"cmd": ["cmd.exe", "/d", "/s", "/c"],
              "powershell": ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command"]}
    if shell not in shells:
        raise ValueError("Windows runner supports cmd or powershell")
    return [docker, "run", "--rm", "--pull=never", "--name", name,
            "--isolation=hyperv", "--network=none", "--memory=512m", "--cpus=1",
            "--user", "ContainerUser", "--mount", f"type=bind,src={stage},dst=C:\\work",
            "-w", str(__import__("pathlib").PureWindowsPath("C:/work") / cwd),
            "nexus-runner-windows:1", *shells[shell], command]


async def terminal(pid, command, output, cwd=".", timeout=60, shell="auto"):
    from .windows_native import COMMANDS, native_diagnostic
    if os.name == "nt" and command.strip().lower() in COMMANDS:
        folder = safe(pid, cwd)
        if not folder.is_dir():
            raise ValueError("Invalid working directory")
        return await native_diagnostic(command, output, folder, timeout)
    docker = shutil.which("docker")
    if not docker:
        raise ValueError(
            "Docker is required for isolated commands. See setup instructions."
        )
    kind = await engine_os(docker)
    if shell == "auto":
        shell = "powershell" if kind == "windows" else "sh"
    if kind == "linux" and shell not in ("sh", "bash"):
        raise ValueError("Windows commands require a Windows Docker engine; switch container mode first")
    if not safe(pid, cwd).is_dir():
        raise ValueError("Invalid working directory")
    name = "nexus-" + uid()
    user = os.getuid() if hasattr(os, "getuid") else 1000
    if user == 0:
        raise ValueError("Run Nexus as a standard user")
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp) / "work"
        before = await asyncio.to_thread(manifest, pid, root(pid))
        await asyncio.to_thread(shutil.copytree, root(pid), stage)
        args = [
            docker,
            "run",
            "--rm",
            "--pull=never",
            "--name",
            name,
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit=96",
            "--memory=512m",
            "--memory-swap=512m",
            "--cpus=1",
            "--ulimit",
            "nofile=256:256",
            "--ulimit",
            "fsize=4194304:4194304",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=64m",
            "-e",
            "HOME=/tmp",
            "-e",
            "TERM=xterm-256color",
            "--user",
            f"{user}:1000",
            "--mount",
            f"type=bind,src={stage},dst=/work",
            "-w",
            "/work/" + cwd,
            "nexus-runner:1",
            "/bin/sh",
            "-c",
            command,
        ]
        if kind == "windows":
            args = windows_args(docker, name, stage, cwd, command, shell)
        else:
            args[-3] = "/bin/" + shell
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=-1, stderr=-1, stdin=-3
        )

        async def drain(pipe, label):
            b = bytearray()
            while chunk := await pipe.read(4096):
                b.extend(chunk)
                if len(b) > 128000:
                    raise ValueError("Command output limit exceeded")
                output(label, redact(bytes(b).decode(errors="replace")))
            return redact(bytes(b).decode(errors="replace"))

        try:
            async with asyncio.timeout(timeout):
                stdout, stderr, code = await asyncio.gather(
                    drain(proc.stdout, "stdout"),
                    drain(proc.stderr, "stderr"),
                    proc.wait(),
                )
        finally:
            if proc.returncode is None:
                proc.kill()
                killer = await asyncio.create_subprocess_exec(
                    docker, "rm", "-f", name, stdout=-3, stderr=-3
                )
                await asyncio.wait_for(killer.wait(), 10)
        changed = []
        if code == 0:
            after = await asyncio.to_thread(manifest, pid, stage)
            changed = sync(pid, before, after)
        return dict(stdout=stdout, stderr=stderr, exit_code=code, changed=changed, platform=kind, shell=shell)
