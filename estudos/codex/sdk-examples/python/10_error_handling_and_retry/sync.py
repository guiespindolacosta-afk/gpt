# Adaptado para o SDK Python instalado.
from openai_codex import (
    Codex,
    JsonRpcError,
    ServerBusyError,
    retry_on_overload,
)
from openai_codex.types import TurnStatus

with Codex() as codex:
    thread = codex.thread_start(model="gpt-5.4", config={"model_reasoning_effort": "low"})

    try:
        result = retry_on_overload(
            lambda: thread.turn("Give three short bullets: one retryable error, how to space retries, and when to stop.").run(),
            max_attempts=3,
            initial_delay_s=0.25,
            max_delay_s=2.0,
        )
    except ServerBusyError as exc:
        print("Server overloaded after retries:", exc.message)
    except JsonRpcError as exc:
        print(f"JSON-RPC error {exc.code}: {exc.message}")
    else:
        if result.status == TurnStatus.failed:
            print("Turn failed:", result.error)
        else:
            print("Text:", result.final_response)
