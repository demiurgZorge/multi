"""Benchmark the real MICA movie worker. Run with ordinary Python, no API needed."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / 'assets' / 'MICA_01.blend'
WORKER = ROOT / 'blender' / 'render_worker.py'


def inside_blender():
    import bpy
    folder = Path(sys.argv[-1])
    ticks = []
    origin = time.perf_counter()

    def record(scene, *args):
        ticks.append([scene.frame_current, time.perf_counter() - origin])

    bpy.app.handlers.render_write.append(record)
    try:
        runpy.run_path(str(WORKER), run_name='__main__')
    finally:
        bpy.app.handlers.render_write.remove(record)
        data = dict(blender=bpy.app.version_string, frames=ticks)
        (folder / 'times.json').write_text(json.dumps(data), encoding='utf8')


def load(path):
    return json.loads(path.read_text(encoding='utf8')) if path.exists() else {}


def run_device(exe, root, settings, backend, timeout):
    folder = root / backend
    folder.mkdir()
    job = dict(settings, requested_device=backend)
    (folder / 'job.json').write_text(json.dumps(job), encoding='utf8')
    cmd = [exe, '--background', '--factory-startup', '--disable-autoexec', str(MODEL),
           '--python-exit-code', '1', '--python', str(Path(__file__).resolve()),
           '--', '--cycles-device', backend, str(folder)]
    log = folder / 'blender.log'
    result = dict(requested=backend, state='failed', log=str(log))
    print('Testing', backend, flush=True)
    started = time.perf_counter()
    try:
        with log.open('wb') as dest:
            process = subprocess.run(cmd, stdout=dest, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, timeout=timeout)
        result['exit_code'] = process.returncode
    except subprocess.TimeoutExpired:
        result['error'] = 'Timeout'
    result['wall_s'] = round(time.perf_counter() - started, 4)
    result.update(load(folder / 'device.json'))
    result.update(load(folder / 'times.json'))
    movie = folder / 'done.mp4'
    ticks = result.get('frames', [])
    if result.get('exit_code') != 0:
        lines = log.read_text(encoding='utf8', errors='replace').splitlines()
        errors = [s for s in lines if 'Error:' in s or 'initialization failed' in s or 'ERROR ' in s]
        result.setdefault('error', ' | '.join(errors[-3:]) or 'See blender.log')
    elif result.get('device') != backend:
        result['error'] = 'Selected device differs from request'
    elif not movie.exists() or movie.stat().st_size <= 48:
        result['error'] = 'Movie missing or empty'
    elif [f for f, _ in ticks] != list(range(job['start'], job['end'] + 1)):
        result['error'] = 'Incomplete frame timings. Check render_write in this Blender build.'
    else:
        intervals = [b[1] - a[1] for a,b in zip(ticks,ticks[1:])]
        result.update(state='done', movie=str(movie), first_frame_s=round(ticks[0][1], 5),
                      mean_s=round(statistics.mean(intervals), 6),
                      median_s=round(statistics.median(intervals), 6))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender', help='Path to blender.exe')
    parser.add_argument('--frames', type=int, default=16)
    parser.add_argument('--width', type=int, default=400)
    parser.add_argument('--height', type=int, default=300)
    parser.add_argument('--samples', type=int, default=16)
    parser.add_argument('--timeout', type=int, default=900, help='Seconds per device')
    args = parser.parse_args()
    if not (2 <= args.frames <= 80 and 1 <= args.samples <= 256 and args.timeout > 0):
        parser.error('Use 2..80 frames, 1..256 samples and positive timeout')
    if not (64 <= args.width <= 3840 and 64 <= args.height <= 2160) or args.width%2 or args.height%2:
        parser.error('Use even dimensions between 64x64 and 3840x2160')
    default = Path(r'D:\blender\blender.exe')
    exe = args.blender or os.environ.get('BLENDER_EXE') or (str(default) if default.is_file() else 'blender')
    exe = shutil.which(exe)
    if not exe:
        parser.error('Blender not found. Specify --blender PATH')
    out = ROOT / 'reports'
    out.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix=time.strftime('benchmark-%Y%m%d-%H%M%S-'), dir=out))
    settings = dict(scene='MICA 01', kind='render', start=1, end=args.frames,
                    width=args.width, height=args.height, samples=args.samples)
    report = dict(settings=settings, executable=exe, results=[])
    path = root / 'report.json'
    print(path, flush=True)
    if shutil.which('nvidia-smi'):
        try:
            info = subprocess.run(['nvidia-smi','--query-gpu=name,driver_version','--format=csv,noheader'],
                                  capture_output=True, timeout=10)
            if info.returncode == 0:
                report['nvidia'] = info.stdout.decode(errors='replace').strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    baseline = None
    for backend in ('CPU','CUDA','OPTIX'):
        result = run_device(exe, root, settings, backend, args.timeout)
        report['results'].append(result)
        if result['state'] == 'done':
            if backend == 'CPU':
                baseline = result['mean_s']
            if baseline and result['mean_s']:
                result['speedup_vs_cpu'] = round(baseline/result['mean_s'], 3)
            print(f"  {result['wall_s']:.2f} s total | {result['mean_s']:.4f} s/frame after first"
                  f" | speedup vs CPU: {result.get('speedup_vs_cpu','n/a')}", flush=True)
        else:
            print('  FAILED', result['error'], flush=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    print('Report:', path)
    return 0 if any(r['state']=='done' for r in report['results']) else 1


if __name__ == '__main__':
    if 'bpy' in sys.modules:
        inside_blender()
    else:
        raise SystemExit(main())
