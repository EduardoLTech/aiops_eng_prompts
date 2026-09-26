"""Única saída para o console (PRD-0001 P24, P25).

O console recebe só a linha de subida, avisos de falha e as mensagens de não subir. Todo
texto externo que entra nelas passa por `visivel`, que torna caracteres de controle e de
direção visíveis em vez de deixá-los agir no terminal.
"""

import sys

_DIRECAO = frozenset(range(0x200E, 0x2010)) | frozenset(range(0x202A, 0x202F)) | frozenset(
    range(0x2066, 0x206A))


def _visivel(caractere):
    codigo = ord(caractere)
    if codigo < 0x20 or 0x7F <= codigo < 0xA0:
        return f"\\x{codigo:02x}"
    if codigo in _DIRECAO:
        return f"\\u{codigo:04x}"
    return caractere


def visivel(texto):
    """Texto externo com caracteres de controle e de direção escritos de forma visível."""
    return "".join(_visivel(c) for c in str(texto))


def linha(texto):
    print(texto, file=sys.stdout, flush=True)


def aviso(texto):
    print(texto, file=sys.stderr, flush=True)
