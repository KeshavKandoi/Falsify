def process_a(editor: bool, publish: bool) -> bool:
    return editor or publish


def process_b(editor: bool, publish: bool) -> bool:
    return editor and publish
