import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("safetensors")

from gpt_oss.torch.model import KVCache, ModelConfig, Transformer


def test_incremental_kv_cache_matches_full_sequence_logits():
    config = ModelConfig(
        num_hidden_layers=2,
        num_experts=2,
        experts_per_token=1,
        vocab_size=32,
        hidden_size=8,
        intermediate_size=8,
        head_dim=4,
        num_attention_heads=2,
        num_key_value_heads=1,
        sliding_window=2,
        initial_context_length=16,
        rope_scaling_factor=1.0,
    )
    model = Transformer(config=config, device=torch.device("cpu")).eval()
    tokens = torch.tensor([1, 2, 3, 4, 5], dtype=torch.int32)

    with torch.inference_mode():
        expected = model(tokens)
        caches = [KVCache() for _ in model.block]
        actual = model(tokens[:3], caches=caches)
        assert len(actual) == 3
        for index in range(3, len(tokens)):
            actual = model(tokens[index : index + 1], caches=caches)
            torch.testing.assert_close(
                actual[-1], expected[index], rtol=1e-2, atol=1e-2
            )
