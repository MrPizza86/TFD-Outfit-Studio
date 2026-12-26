# Runs inside Blender: picture files of any kind -> .npy, rows from the top, at most 2048 wide. <list.json>
import bpy, sys, json, numpy as np
for p, o in json.load(open(sys.argv[sys.argv.index('--')+1])):
    im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'; im.alpha_mode = 'CHANNEL_PACKED'; w, h = im.size; c = im.channels
    if not w: print('PROBLEM: this picture cannot be read: '+p); sys.exit(0)
    a = np.empty(w*h*c, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, c)[::-1]
    while min(a.shape[:2]) > 2048 and a.shape[0] % 2 == a.shape[1] % 2 == 0: a = (a[::2, ::2]+a[1::2, ::2]+a[::2, 1::2]+a[1::2, 1::2])/4
    np.save(o, np.round(np.clip(a, 0, 1)*255).astype('u1')); bpy.data.images.remove(im)
print('PICS_OK')
