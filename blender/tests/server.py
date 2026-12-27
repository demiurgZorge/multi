"""Exercise repeated Alt+P and the timer in background Blender."""
import bpy, runpy, time
from pathlib import Path

for _ in range(2):
    runpy.run_path(str(Path(__file__).resolve().parents[1]/'MICA_Studio.py'))
api=bpy.app.driver_namespace['_mica_api']
print('READY',flush=True)
deadline=time.monotonic()+300
while time.monotonic()<deadline:
    wait=api.tick()
    if not wait:break
    time.sleep(wait)
api.close()
