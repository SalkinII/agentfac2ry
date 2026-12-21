"""Design agent: implements UI briefs as verified draft pull requests.

Run locally:    python main.py "repo: owner/name\nBuild a settings page."
Deploy managed: mistral agents deploy   (from this directory, see README.md)
"""

from pathlib import Path

from mistralai import agents

from tools import get_figma_context

ROOT = Path(__file__).resolve().parent
SKILL_NAMES = ("design-brief", "frontend-design", "visual-verify", "ui-review")

agent = agents.Agent(
    model="mistral-large-4",
    name="design-agent",
    description="Implements UI briefs in a named GitHub repo and opens verified draft PRs.",
    instructions=(ROOT / "instructions.md").read_text(encoding="utf-8"),
    tools=[get_figma_context],
    connectors=[agents.connector("github_app")],
    skills=[
        agents.LocalSkillBundle.from_directory(ROOT / "skills" / name)
        for name in SKILL_NAMES
    ],
    environment=agents.MistralSandbox(),
    secrets={
        # Bind at deploy: --secret-binding FIGMA_TOKEN=secret:workspace:FIGMA_TOKEN
        "FIGMA_TOKEN": agents.MistralSecret(worker_env=True),
    },
    reasoning_effort="high",
    max_iterations=40,
    permission_policy=agents.PermissionPolicy(
        default="allow",
        rules=(
            # Never merge, whatever the model tries.
            agents.PermissionRule(
                tools=("github*.merge*", "github*.*merge*"), decision="deny"
            ),
            # Read-only GitHub lookups run freely.
            agents.PermissionRule(
                tools=(
                    "github*.get*",
                    "github*.list*",
                    "github*.search*",
                    "github*.read*",
                ),
                decision="allow",
            ),
            # Every other GitHub call (branch, push, PR) asks the user.
            agents.PermissionRule(tools=("github*",), decision="ask"),
        ),
    ),
)


if __name__ == "__main__":
    import asyncio
    import sys

    async def run() -> None:
        result = await agent.run(" ".join(sys.argv[1:]))
        if isinstance(result, agents.Completed):
            print(result.text)

    asyncio.run(run())
