"""Candado de las skills de Skydropx: comprueba la clave del administrador sin guardarla.

Uso:  printf '%s' 'CLAVE' | python candado.py      -> AUTORIZADO (0) o DENEGADO (1)
      python candado.py --cambiar                 -> pide una clave nueva (solo el administrador)
"""
import getpass
import hashlib
import hmac
import os
import re
import sys
from pathlib import Path

SAL = "8bb67568a522f05e915ebfee32420bec"
HUELLA = "edba268f94340bab5054578c99ed20fa3f07bf8931a6fa80f58f86d70941442d"
VUELTAS = 600_000  # lento a propósito: adivinar la clave a partir de la huella cuesta mucho


def huella(clave: str, sal: str = SAL) -> str:
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), VUELTAS).hex()


def verificar(clave: str) -> bool:
    return bool(clave) and hmac.compare_digest(huella(clave.strip()), HUELLA)


def cambiar() -> None:
    clave = getpass.getpass("Clave nueva (10 caracteres o más): ")
    if len(clave) < 10 or clave != getpass.getpass("Repítela: "):
        sys.exit("No coinciden o tiene menos de 10 caracteres. No se cambió nada.")
    sal = os.urandom(16).hex()
    nueva = huella(clave, sal)
    # Las dos skills llevan una copia del candado: se cambian juntas.
    for archivo in {Path(__file__).resolve(), *Path(__file__).resolve().parents[1].glob("*/candado.py")}:
        texto = archivo.read_text(encoding="utf-8")
        texto = re.sub(r'^SAL = ".*"$', f'SAL = "{sal}"', texto, count=1, flags=re.M)
        texto = re.sub(r'^HUELLA = ".*"$', f'HUELLA = "{nueva}"', texto, count=1, flags=re.M)
        archivo.write_text(texto, encoding="utf-8", newline="\n")
        print("Clave cambiada en", archivo)


if __name__ == "__main__":
    if sys.argv[1:] == ["--cambiar"]:
        cambiar()
    else:
        ok = verificar(sys.stdin.read())
        print("AUTORIZADO" if ok else "DENEGADO")
        sys.exit(0 if ok else 1)
