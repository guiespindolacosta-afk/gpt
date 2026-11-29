from gpt_oss.tools import browser_tokenization


class FakeEncoding:
    n_vocab = 4

    def decode(self, tokens):
        token_id = tokens[0]
        if token_id == 1:
            raise KeyError("special token")
        return {0: "", 2: "é", 3: "abc"}[token_id]

    def encode(self, text, disallowed_special=()):
        return {"": [], "sample": [2, 3]}[text]


def test_vocabulary_lengths_are_cached_and_handle_special_tokens(monkeypatch):
    calls = []
    monkeypatch.setattr(
        browser_tokenization.tiktoken,
        "get_encoding",
        lambda name: calls.append(name) or FakeEncoding(),
    )
    browser_tokenization.token_vocabulary_lengths.cache_clear()

    lengths = browser_tokenization.token_vocabulary_lengths("fake")

    assert lengths == [0, 1, 1, 3]
    assert browser_tokenization.token_vocabulary_lengths("fake") is lengths
    assert calls == ["fake"]
    browser_tokenization.token_vocabulary_lengths.cache_clear()


def test_get_tokens_offsets_match_tokens_and_handle_empty_text(monkeypatch):
    monkeypatch.setattr(
        browser_tokenization.tiktoken, "get_encoding", lambda _: FakeEncoding()
    )
    monkeypatch.setattr(
        browser_tokenization, "token_vocabulary_lengths", lambda _: [0, 1, 1, 3]
    )

    tokens = browser_tokenization.get_tokens("sample", "fake")
    empty = browser_tokenization.get_tokens("", "fake")

    assert tokens.tokens == [2, 3]
    assert tokens.tok2idx == [0, 1]
    assert empty.tokens == []
    assert empty.tok2idx == []
