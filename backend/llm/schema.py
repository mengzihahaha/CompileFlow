REASONING_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "answer": {"type": "string"},
        "steps": {
            "type": "array", "minItems": 2, "maxItems": 6,
            "items": {
                "type": "object", "additionalProperties": False,
                "properties": {
                    "kind": {"type": "string", "enum": ["interpret", "recall_rule", "derive", "calculate", "verify", "conclude"]},
                    "title": {"type": "string"}, "explanation": {"type": "string"},
                    "status": {"type": "string", "enum": ["valid", "uncertain"]},
                    "citation_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["kind", "title", "explanation", "status", "citation_ids"],
            },
        },
    },
    "required": ["answer", "steps"],
}
