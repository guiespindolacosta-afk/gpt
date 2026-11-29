"""Manual example; use only in an isolated environment without authenticated MCPs."""
import subprocess
import tempfile
from pathlib import Path

from openai_codex import ApprovalMode, Codex, Sandbox


def main():
    with tempfile.TemporaryDirectory(prefix="codex-demo-") as folder:
        subprocess.run(["git", "init", "-q", folder], check=True)
        (Path(folder) / "README.md").write_text("# Synthetic example\n", encoding="utf-8")
        with Codex() as codex:
            thread = codex.thread_start(
                cwd=folder,
                sandbox=Sandbox.read_only,
                approval_mode=ApprovalMode.deny_all,
            )
            result = thread.run("Read README.md and summarize it in one sentence. Do not modify anything or use external tools.")
            print(result.final_response)


if __name__ == "__main__":
    main()
