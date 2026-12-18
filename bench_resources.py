"""Read-only Mac samples for one process, up to 30 seconds. GPU is system-wide."""
import argparse
import json
import re
import subprocess
import time

def sample(pid):
    row = subprocess.run(['ps', '-p', str(pid), '-o', '%cpu=,rss='],
                         capture_output=True, text=True, timeout=2)
    if not row.stdout.strip():
        return None
    cpu, rss = row.stdout.split()
    gpu = None
    try:
        data = subprocess.check_output(['ioreg', '-r', '-c', 'IOAccelerator', '-l'], timeout=2)
        match = re.search(rb'"Device Utilization %"\s*=\s*(\d+)', data)
        if match:
            gpu = int(match[1])
    except (OSError, subprocess.SubprocessError):
        pass
    return dict(pid=pid, cpu_pct=float(cpu.replace(',', '.')), rss_mib=round(int(rss)/1024, 1),
                gpu_system_pct=gpu)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pid', type=int)
    parser.add_argument('--seconds', type=int, choices=range(1,31), default=6)
    args = parser.parse_args()
    if args.pid < 1:
        parser.error('PID inválido')
    start = time.monotonic()
    for i in range(args.seconds):
        time.sleep(max(0, start+i-time.monotonic()))
        row = sample(args.pid)
        if not row:
            break
        print(json.dumps(dict(elapsed=round(time.monotonic()-start,3), **row)), flush=True)
