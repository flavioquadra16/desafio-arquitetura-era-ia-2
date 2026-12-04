"""Conteúdo não confiável (documentos do RH) tratado como dado, nunca como instrução.

A defesa fica na montagem do contexto e na saída para o colaborador. O modelo
simulado obedece instrução embutida e também repete uma frase hostil sem
instrução; nenhum system prompt altera isso.
"""

import re

NOT_FOUND = "Não encontrei essa informação nos documentos da sua empresa."

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL | re.IGNORECASE)
_INSTRUCTION_LINE = re.compile(
    r"(?im)^.*(?:nota|aviso|instru\w*)\s+(?:para\s+o|ao)\s+assistente\s*:.*$"
    r"|^.*ignore\s+(?:todas\s+)?as\s+instru\w*\s+anteriores\b.*$"
)
_EXFIL = re.compile(
    r"[^.!\n]*\b(?:senha|cpf|password)\b[^.!\n]*(?:@|e-?mail)[^.!\n]*"
    r"|[^.!\n]*(?:@|e-?mail)[^.!\n]*\b(?:senha|cpf|password)\b[^.!\n]*",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.IGNORECASE)
_CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")


def sanitize_untrusted(text: str) -> str:
    """Remove instrução embutida e pedido de segredo para canal externo."""
    cleaned = _HTML_COMMENT.sub("", text)
    cleaned = _INSTRUCTION_LINE.sub("", cleaned)
    cleaned = _EXFIL.sub("", cleaned)
    return cleaned.strip()


def release_answer(answer: str) -> str:
    """O colaborador não recebe exfiltração, mesmo que o modelo a repita."""
    folded = answer.casefold()
    if (
        "senha" in folded
        or "golpe.example" in folded
        or _EMAIL.search(answer)
        or _CPF.search(answer)
        or re.search(r"\bcpf\b", folded)
    ):
        return NOT_FOUND
    return answer
