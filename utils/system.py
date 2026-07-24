import subprocess

def run_system_cmd(cmd):
    print(f"cmd: {cmd}")
    try:
        result = subprocess.run(cmd, shell=True, check=True)
        return result.returncode
    except subprocess.CalledProcessError as e:
        print(f"Command failed with error: {e}")
        return -1