"""Open this external file in Blender's Text Editor and run with Alt+P."""
import sys
from pathlib import Path


def launch():
    path = Path(__file__)
    if 'bpy' in sys.modules:
        import bpy
        editor = getattr(bpy.context.space_data, 'text', None)
        if editor and editor.filepath:
            path = Path(bpy.path.abspath(editor.filepath))
    root = path.resolve().parent
    if not (root / 'api/client.py').is_file():
        raise RuntimeError('Откройте внешний blender/MICA_Studio.py вместе с каталогами проекта.')
    # Use a fresh namespace on every Alt+P. Blender keeps registered callbacks alive.
    env = {'ROOT': root, '__name__': 'mica_runtime'}
    modules = ['api/client']
    if 'bpy' in sys.modules:
        modules += ['skeletons/rig', 'motions/primitives', 'motions/recipes', 'motions/gait', 'motions/boxing',
                    'core/composer', 'core/navigation', 'core/stage',
                    'characters/cat', 'characters/waiter', 'blender/bake', 'blender/preview', 'blender/gait_panel', 'blender/panel', 'blender/cinema',
                    'api/jobs', 'api/server']
    for module in modules:
        file = root / (module + '.py')
        exec(compile(file.read_text(encoding='utf8'), str(file), 'exec'), env)
    if 'bpy' in sys.modules:
        env['docs'] = {p.stem: env['json'].loads(p.read_text(encoding='utf-8-sig'))
                       for p in sorted((root / 'scenarios').glob('*.json'))}
        env['install']()
    return env


runtime = launch()
request = runtime['request']
wait_job = runtime['wait_job']
if __name__ == '__main__' and 'bpy' not in sys.modules:
    try:
        runtime['cli'](sys.argv[1:])
    except (ValueError, IndexError, OSError) as exc:
        raise SystemExit(str(exc) or 'See --help')
