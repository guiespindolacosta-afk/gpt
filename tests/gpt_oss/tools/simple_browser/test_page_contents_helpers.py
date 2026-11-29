from gpt_oss.tools.simple_browser import page_contents, simple_browser_tool
from gpt_oss.tools.simple_browser.page_contents import (
    _replace_special_chars,
    remove_unicode_smp,
)


def test_replace_special_characters():
    assert _replace_special_chars("【a】◼\u200b†") == "〖a〗◾†"


def test_remove_unicode_smp():
    assert remove_unicode_smp("a😀b") == "ab"


def test_browser_modules_share_vocabulary_cache():
    assert (
        page_contents._tiktoken_vocabulary_lengths
        is simple_browser_tool._tiktoken_vocabulary_lengths
    )
