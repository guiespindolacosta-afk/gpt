from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from itertools import accumulate

import tiktoken


@cache
def token_vocabulary_lengths(enc_name: str) -> list[int]:
    encoding = tiktoken.get_encoding(enc_name)
    lengths = []
    for token_id in range(encoding.n_vocab):
        try:
            lengths.append(len(encoding.decode([token_id])))
        except KeyError:
            lengths.append(1)
    return lengths


@dataclass(frozen=True)
class Tokens:
    tokens: list[int]
    tok2idx: list[int]


def get_tokens(text: str, enc_name: str) -> Tokens:
    encoding = tiktoken.get_encoding(enc_name)
    tokens = encoding.encode(text, disallowed_special=())
    vocabulary_lengths = token_vocabulary_lengths(enc_name)
    offsets = list(
        accumulate((vocabulary_lengths[token] for token in tokens), initial=0)
    )
    offsets.pop()
    return Tokens(tokens=tokens, tok2idx=offsets)
