"""Thai/English text recognition (PP-OCRv5 mobile, ONNX, CPU)."""
import os
import numpy as np, cv2, onnxruntime as ort
from paths import MODELS


def _charset(path):
    out, on = [], False
    for line in open(path, encoding='utf-8'):
        if line.strip() == 'character_dict:':
            on = True; continue
        if on:
            s = line.rstrip('\n')
            if not s.startswith('  - '):
                break
            s = s[4:]
            if len(s) >= 2 and s[0] == s[-1] == "'":
                s = s[1:-1].replace("''", "'")
            elif len(s) >= 2 and s[0] == s[-1] == '"':
                s = s[1:-1].encode().decode('unicode_escape')
            out.append(s)
    return [''] + out + [' ']


class Ocr:
    def __init__(self, threads=2):
        o = ort.SessionOptions(); o.log_severity_level = 3; o.intra_op_num_threads = threads; o.inter_op_num_threads = 1
        o.add_session_config_entry('session.intra_op.allow_spinning', '0')
        self.s = ort.InferenceSession(os.path.join(MODELS, 'inference.onnx'), o, providers=['CPUExecutionProvider'])
        self.inp = self.s.get_inputs()[0].name
        self.chars = _charset(os.path.join(MODELS, 'inference.yml'))

    def read(self, imgs, batch=8, digits=False):
        """imgs: list of BGR arrays. Returns [(text, confidence)]. digits=True limits the output to 0-9, a string to its letters.
        self.where[i] then says where each letter of picture i stands (middle, in pixels of that picture)."""
        res = [('', 0.0)] * len(imgs); self.where = [[]] * len(imgs); allow = '0123456789' if digits is True else digits or ''
        order = sorted(range(len(imgs)), key=lambda i: imgs[i].shape[1] / max(1, imgs[i].shape[0]))
        for k in range(0, len(order), batch):
            ids = order[k:k + batch]; rs = []
            for i in ids:
                im = imgs[i]; w = max(8, int(round(im.shape[1] * 48 / im.shape[0])))
                rs.append(cv2.resize(im, (w, 48), interpolation=cv2.INTER_CUBIC))
            W = max(max(r.shape[1] for r in rs), 48 if allow else 160); W = (W + 31) // 32 * 32
            x = np.zeros((len(ids), 3, 48, W), np.float32)
            for j, r in enumerate(rs):
                x[j, :, :, :r.shape[1]] = (r.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)
            p = self.s.run(None, {self.inp: x})[0]
            if allow:
                p = p[:, :, [0] + [self.chars.index(c) for c in allow]]; cs = [''] + list(allow)
            else:
                cs = self.chars
            a = p.argmax(2); m = p.max(2)
            for j, i in enumerate(ids):
                t, c, at, prev = [], [], [], 0
                for n, (q, v) in enumerate(zip(a[j], m[j])):
                    if q and q != prev:
                        t.append(cs[q] if q < len(cs) else ''); c.append(float(v)); at.append((n + .5) * W / len(a[j]) * imgs[i].shape[0] / 48)
                    prev = q
                res[i] = (''.join(t), float(np.mean(c)) if c else 0.0); self.where[i] = at
        return res
