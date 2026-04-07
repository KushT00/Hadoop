import subprocess
import os

# Full path to hdfs binary inside WSL (avoids PATH issues in non-interactive shells)
HDFS_BIN = "/usr/local/hadoop/bin/hdfs"
HADOOP_BIN = "/usr/local/hadoop/bin/hadoop"

def win_to_wsl_path(win_path):
    """Converts a Windows path (C:\\...) to WSL path (/mnt/c/...)"""
    path = win_path.replace("\\", "/")
    # Handle both uppercase and lowercase drive letters
    if len(path) >= 2 and path[1] == ":":
        drive = path[0].lower()
        path = f"/mnt/{drive}" + path[2:]
    return path

def run_command(command_list):
    """
    Runs a shell command inside WSL by piping a script via stdin.
    This avoids ALL Windows subprocess quoting issues with bash -c.
    Bash arrays handle spaces in file paths natively.
    """
    try:
        JAVA_HOME = "/usr/lib/jvm/java-8-openjdk-amd64"
        HADOOP_HOME = "/usr/local/hadoop"

        # Build bash array entries — single-quote each arg, escaping any internal single quotes
        def bash_single_quote(s):
            return "'" + s.replace("'", "'\\''") + "'"

        array_items = " ".join(bash_single_quote(arg) for arg in command_list)

        script = (
            "#!/bin/bash\n"
            f"export JAVA_HOME={JAVA_HOME}\n"
            f"export HADOOP_HOME={HADOOP_HOME}\n"
            f"export PATH={JAVA_HOME}/bin:{HADOOP_HOME}/bin:{HADOOP_HOME}/sbin"
            ":/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n"
            f"CMD=({array_items})\n"
            '"${CMD[@]}"\n'
        )

        print(f"Executing: {' '.join(command_list)}")

        # IMPORTANT: Use binary mode (input=bytes) to prevent Python on Windows
        # from converting \n -> \r\n (CRLF). Bash array syntax breaks with CRLF.
        result = subprocess.run(
            ["wsl.exe", "bash"],
            input=script.encode("utf-8"),   # raw bytes — no CRLF conversion
            capture_output=True             # binary mode automatically
        )

        stdout = result.stdout.decode("utf-8", errors="replace")
        stderr = result.stderr.decode("utf-8", errors="replace")

        if result.returncode != 0:
            print(f"Command failed (exit {result.returncode}): {' '.join(command_list)}")
            print(f"  stderr: {stderr.strip()}")
            return None

        if stderr.strip():
            print(f"  stderr (non-fatal): {stderr.strip()}")

        return stdout

    except Exception as e:
        print(f"Exception running command: {e}")
        return None


def hdfs_mkdir(path):
    """Creates a directory in HDFS."""
    return run_command([HDFS_BIN, "dfs", "-mkdir", "-p", path])

def hdfs_put(local_path, hdfs_path):
    """
    Uploads a local file to HDFS.
    Strategy: read file bytes in Python, pipe to WSL /tmp (no spaces in path),
    then hdfs put from that clean temp path. Avoids all Windows path-with-spaces issues.
    """
    import uuid

    # Step 1: Read file in Python (handles Windows paths fine)
    try:
        with open(local_path, "rb") as f:
            file_bytes = f.read()
    except Exception as e:
        print(f"Failed to read local file '{local_path}': {e}")
        return None

    # Step 2: Pipe bytes into WSL /tmp via cat (binary, no CRLF conversion, no path issues)
    tmp_path = f"/tmp/hdfs_upload_{uuid.uuid4().hex}"
    copy_result = subprocess.run(
        ["wsl.exe", "bash", "-c", f"cat > {tmp_path}"],
        input=file_bytes,       # bytes → no CRLF conversion, binary safe
        capture_output=True
    )
    if copy_result.returncode != 0:
        print(f"Failed to stage file in WSL /tmp: {copy_result.stderr.decode()}")
        return None

    # Step 3: hdfs put from /tmp (no spaces in path — guaranteed to work)
    result = run_command([HDFS_BIN, "dfs", "-put", "-f", tmp_path, hdfs_path])

    # Cleanup
    subprocess.run(["wsl.exe", "bash", "-c", f"rm -f {tmp_path}"], capture_output=True)

    return result


def hdfs_ls(path):
    """Lists files in an HDFS directory."""
    output = run_command([HDFS_BIN, "dfs", "-ls", path])
    if output:
        lines = output.strip().split("\n")
        # Skip the first line usually "Found X items"
        return lines[1:] if len(lines) > 1 else []
    return []

def hdfs_cat(path):
    """Reads the content of a file from HDFS."""
    return run_command([HDFS_BIN, "dfs", "-cat", path])

def hdfs_rm_r(path):
    """Deletes a directory or file in HDFS recursively."""
    return run_command([HDFS_BIN, "dfs", "-rm", "-r", path])
