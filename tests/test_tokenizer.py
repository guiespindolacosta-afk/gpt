from gpt_oss.tokenizer import get_tokenizer


def test_get_tokenizer_is_cached():
    get_tokenizer.cache_clear()

    tokenizer = get_tokenizer()

    assert get_tokenizer() is tokenizer
    assert get_tokenizer.cache_info().hits == 1
    assert get_tokenizer.cache_info().misses == 1
