# Adaptado para o SDK Python instalado.
from openai_codex import Codex

with Codex() as codex:
    # Create an initial thread and turn so we have a real thread to resume.
    original = codex.thread_start(model="gpt-5.4", config={"model_reasoning_effort": "low"})
    first = original.turn("Give one fact about Saturn in one sentence.").run()
    print("Created thread:", original.id)

    # Resume the existing thread by ID.
    resumed = codex.thread_resume(original.id)
    second = resumed.turn("Give a different fact about the same planet in one sentence.").run()
    print(second.final_response)
