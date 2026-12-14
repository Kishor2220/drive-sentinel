"""Versioned local storage using Windows current-user DPAPI."""
import base64
import ctypes
from ctypes import wintypes
import os
import json

PREFIX = b"DS-DPAPI-1:"


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi(data, decrypt):
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source, result = Blob(len(data),buffer), Blob()
    api = ctypes.WinDLL("crypt32", use_last_error=True)
    call = api.CryptUnprotectData if decrypt else api.CryptProtectData
    call.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                     ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows account protection failed. Check the examiner profile or restore its backup.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(result.data)


def protect(data):
    return PREFIX + base64.b64encode(_dpapi(data, False)) if os.name == "nt" else data


def unprotect(data):
    if not data.startswith(PREFIX):
        return data
    if os.name != "nt":
        raise OSError("Restore this Windows-protected record under its examiner profile.")
    return _dpapi(base64.b64decode(data[len(PREFIX):],validate=True), True)


def decode_vector(value):
    return json.loads(unprotect(value.encode() if isinstance(value,str) else value))
