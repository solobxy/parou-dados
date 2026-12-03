"""OCR com o motor do Tesseract carregado uma vez (libtesseract por ctypes), em vez de lançar o programa
`tesseract` a cada leitura: cada chamada passa de ~90 ms para poucos ms. Mesmo motor, mesmas opções e mesma
resolução que a linha de comandos, por isso o texto lido é o mesmo. Sem a biblioteca, volta ao programa."""
import atexit
import ctypes
import ctypes.util
import queue
import subprocess
import tempfile
import threading

import cv2
import numpy as np

N_MOTORES = 3          # leituras em paralelo (cada motor ocupa ~25 MB)
_lib = {"l": None, "tentou": False}
_motores = queue.LifoQueue()
_criados = {"n": 0}
_lock = threading.Lock()


def _biblioteca():
    if _lib["tentou"]:
        return _lib["l"]
    _lib["tentou"] = True
    for nome in ("libtesseract.so.5", ctypes.util.find_library("tesseract")):
        if not nome:
            continue
        try:
            lib = ctypes.CDLL(nome)
        except OSError:
            continue
        vp, cp, ci = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int
        lib.TessBaseAPICreate.restype = vp
        lib.TessBaseAPIDelete.argtypes = [vp]
        lib.TessBaseAPIInit3.argtypes = [vp, cp, cp]
        lib.TessBaseAPIInit3.restype = ci
        lib.TessBaseAPISetPageSegMode.argtypes = [vp, ci]
        lib.TessBaseAPISetVariable.argtypes = [vp, cp, cp]
        lib.TessBaseAPISetVariable.restype = ci
        lib.TessBaseAPISetImage.argtypes = [vp, vp, ci, ci, ci, ci]
        lib.TessBaseAPISetSourceResolution.argtypes = [vp, ci]
        lib.TessBaseAPIGetUTF8Text.argtypes = [vp]
        lib.TessBaseAPIGetUTF8Text.restype = vp
        lib.TessDeleteText.argtypes = [vp]
        lib.TessBaseAPIClear.argtypes = [vp]
        _lib["l"] = lib
        break
    return _lib["l"]


def _motor():
    try:
        return _motores.get_nowait()
    except queue.Empty:
        pass
    lib = _biblioteca()
    with _lock:
        criar = lib is not None and _criados["n"] < N_MOTORES
        if criar:
            _criados["n"] += 1
    if not criar:
        return _motores.get(timeout=10) if lib is not None else None
    api = lib.TessBaseAPICreate()
    if lib.TessBaseAPIInit3(api, None, b"eng") != 0:
        lib.TessBaseAPIDelete(api)
        _lib["l"] = None                  # sem dados de inglês: fica o programa
        return None
    # o Tesseract 4 escreve estatísticas de depuração em cada leitura vazia: para o lixo (não enche o registo)
    lib.TessBaseAPISetVariable(api, b"debug_file", b"/dev/null")
    return api


def _por_programa(b, psm, extra):
    with tempfile.NamedTemporaryFile(suffix=".png") as tf:
        cv2.imwrite(tf.name, b)
        cmd = ["tesseract", tf.name, "-", "--psm", str(psm), "-l", "eng"] + (extra or [])
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            return r.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return ""


def ler(b, psm=7, extra=None):
    """b: imagem binária (uint8, 1 canal). extra: ["-c", "var=valor", ...] como na linha de comandos."""
    variaveis = {}
    it = iter(extra or [])
    for a in it:
        if a == "-c":
            k, _, v = next(it, "").partition("=")
            variaveis[k] = v
    try:
        api = _motor()
    except queue.Empty:
        api = None
    if api is None:
        return _por_programa(b, psm, extra)
    lib = _lib["l"]
    try:
        b = np.ascontiguousarray(b, dtype=np.uint8)
        lib.TessBaseAPISetPageSegMode(api, psm)
        lib.TessBaseAPISetVariable(api, b"tessedit_char_whitelist", variaveis.get("tessedit_char_whitelist", "").encode())
        lib.TessBaseAPISetImage(api, b.ctypes.data, b.shape[1], b.shape[0], 1, b.strides[0])
        lib.TessBaseAPISetSourceResolution(api, 70)    # o programa usa 70 dpi quando a imagem não diz
        p = lib.TessBaseAPIGetUTF8Text(api)
        if not p:
            return ""
        try:
            return ctypes.string_at(p).decode("utf-8", "replace").strip()
        finally:
            lib.TessDeleteText(p)
    except Exception:
        return _por_programa(b, psm, extra)
    finally:
        try:
            lib.TessBaseAPIClear(api)
        except Exception:
            pass
        _motores.put(api)


@atexit.register
def _fechar():
    lib = _lib["l"]
    while lib is not None:
        try:
            lib.TessBaseAPIDelete(_motores.get_nowait())
        except queue.Empty:
            break
        except Exception:
            break
