"""What an agent is told about the conversation, also when it became long."""

from __future__ import annotations

from forge_studio.studio import crew
from forge_studio.studio.conversations import ActionPart, Conversation, Message, TextPart


def say(author: str, text: str, **more: object) -> Message:
    return Message(author=author, parts=[TextPart(text=text)], **more)  # type: ignore[arg-type]


def worked(steps: int) -> Message:
    """An answer that alone is longer than all that a model may read of a conversation."""
    parts = [
        ActionPart(
            id=str(n), tool="forge_create_prop", title="Create a prop", risk="write",
            state="done", summary=f"Made tree {n}. " + "It stands in the forest. " * 8,
        )
        for n in range(steps)
    ]  # fmt: skip
    return Message(author="claude", parts=[*parts])


def told(conversation: Conversation, so_far: Message | None = None) -> str:
    return crew.prompt(conversation, "claude", None, "empty", so_far=so_far)


def test_what_the_user_said_is_never_left_out() -> None:
    conversation = Conversation(
        messages=[
            say("you", "A forest called Vale Verde, with 400 trees"),
            worked(400),
            say("you", "And a river"),
            worked(400),
        ]
    )
    text = told(conversation)
    assert len(text) < 1.5 * crew.MAX_TRANSCRIPT_CHARS
    assert text.index("Vale Verde") < text.index("And a river") < text.index("Made tree 399.")
    assert "[earlier messages are left out]" in text
    assert "Made tree 0." not in text


def test_a_short_conversation_is_told_whole_and_in_order() -> None:
    conversation = Conversation(messages=[say("you", "One"), say("claude", "Two"), say("you", "3")])
    text = told(conversation)
    assert text.index("One") < text.index("Two") < text.index("### The user\n3")
    assert "left out" not in text


def test_an_answer_that_goes_on_knows_what_it_did() -> None:
    answer = worked(3)
    answer.status = "working"
    conversation = Conversation(messages=[say("you", "A forest"), answer])
    assert "Made tree 2." not in told(conversation)
    text = told(conversation, so_far=answer)
    assert text.index("A forest") < text.index("Made tree 2.")
    assert "Go on where you stopped" in text
    assert "Answer the user now" not in text


def test_every_agent_is_told_not_to_build_cubes() -> None:
    for role in (None, "planner", "builder", "reviewer"):
        said = crew.instructions("chatgpt", role, None)
        assert "cube" in said and "voxel" in said, role
        # ... except for the maps of slop games, which the skills for them make of blocks.
        assert "forge-slop-lane-maps" in said and "forge-slop-stud-maps" in said, role
