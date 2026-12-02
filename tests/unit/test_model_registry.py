from pidfactory.model_registry import TRANSFORMERS_MODELS, validate_model_registry


def test_supported_transformers_models_are_pinned_and_architecture_diverse() -> None:
    validate_model_registry()
    assert {"qwen3vl_2b", "qwen3vl_4b", "qwen3vl_8b", "smol2", "phi35"} <= set(TRANSFORMERS_MODELS)
    assert TRANSFORMERS_MODELS["qwen3vl_8b"].revision == "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b"
    assert TRANSFORMERS_MODELS["smol2"].adapter == "smolvlm2"
    assert TRANSFORMERS_MODELS["phi35"].adapter == "phi3_vision"
    assert TRANSFORMERS_MODELS["phi35"].trust_remote_code is True
    assert TRANSFORMERS_MODELS["smol2"].trust_remote_code is False


def test_registry_rejects_mutable_model_revision() -> None:
    original = TRANSFORMERS_MODELS["smol2"]
    TRANSFORMERS_MODELS["smol2"] = original.__class__(
        original.key,
        original.model_id,
        "main",
        original.architecture,
        original.license,
        original.adapter,
        original.trust_remote_code,
    )
    try:
        try:
            validate_model_registry()
        except ValueError as error:
            assert "immutable Hugging Face commit SHA" in str(error)
        else:
            raise AssertionError("mutable model revision was accepted")
    finally:
        TRANSFORMERS_MODELS["smol2"] = original
