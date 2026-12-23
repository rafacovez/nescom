import json


def json_ld(*items):
    """Return a JSON-LD @graph string that is safe to place inside <script>."""
    payload = {"@context": "https://schema.org", "@graph": list(items)}
    # Escape "<" so content such as "</script>" can never close the tag early.
    return json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
