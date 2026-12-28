"""Select devices only inside the isolated MICA worker."""


def select_device(scene, prefs, requested):
    def cpu(reason=None):
        scene.cycles.device = 'CPU'
        result = dict(device='CPU', devices=['CPU'])
        if reason:
            result['device_note'] = reason
        return result

    if requested == 'CPU':
        return cpu()
    order = ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI') if requested == 'AUTO' else (requested,)
    reasons = []
    for backend in order:
        try:
            prefs.compute_device_type = backend
            if hasattr(prefs, 'get_devices_for_type'):
                devices = prefs.get_devices_for_type(backend)
            else:
                prefs.refresh_devices()
                devices = prefs.devices
            cards = [d for d in devices if d.type == backend]
            if not cards:
                reasons.append(backend + ': no GPU detected')
                continue
            for d in prefs.devices:
                d.use = d.type == backend
            if hasattr(prefs, 'has_active_device') and not prefs.has_active_device():
                reasons.append(backend + ': no active GPU')
                continue
            scene.cycles.device = 'GPU'
            return dict(device=backend, devices=[d.name for d in cards])
        except (TypeError, ValueError, RuntimeError) as exc:
            reasons.append(backend + ': ' + str(exc))
    if requested == 'AUTO':
        return cpu('No supported GPU detected. ' + ' / '.join(reasons))
    raise RuntimeError('MICA: ' + requested + ' unavailable. Check GPU drivers and Cycles Render Devices. '
                       'CPU fallback disabled. ' + ' / '.join(reasons))
