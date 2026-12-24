"""
Contrato loader -> adapter del caso RAG (D-045).

`load_gepa_data` deja `context` y `answer` dentro de `extracted`; el adapter los leia
del nivel superior y trabajaba con textos vacios sin avisar. Estos tests usan el
dataset y el loader reales, no ejemplos armados a mano.
"""

import json

import pytest

from gepa_standalone.adapters.simple_rag_adapter import SimpleRAGAdapter
from gepa_standalone.data.data_loader import load_gepa_data
from shared.llm import LLMConfig
from tests.conftest import make_completion_response


@pytest.fixture
def rag_splits():
    return load_gepa_data(
        csv_filename="rag_qa.csv",
        input_column="question",
        output_columns=["context", "answer"],
    )


@pytest.fixture
def calls(monkeypatch):
    """Mensajes enviados, separados por rol; la tarea responde `GEN` y el juez 0.5."""
    sent = {"task": [], "judge": []}

    def fake_completion(*args, **kwargs):
        messages = kwargs["messages"]
        is_judge = "evaluador" in messages[0]["content"]
        sent["judge" if is_judge else "task"].append(messages[1]["content"])
        reply = json.dumps({"puntaje": 0.5, "razon": "r"}) if is_judge else "GEN"
        return make_completion_response(reply)

    monkeypatch.setattr("litellm.completion", fake_completion)
    return sent


@pytest.mark.parametrize(
    ("csv_filename", "expected"),
    [
        ("rag_qa.csv", 15),
        ("rag_qa_v2.csv", 39),
        ("rag_qa_v3.csv", 53),
        ("rag_qa_v4.csv", 67),
        ("rag_qa_v5.csv", 73),
        ("rag_qa_blind_v1.csv", 20),
        ("rag_qa_blind_v2.csv", 20),
    ],
)
def test_every_dataset_case_reaches_task_and_judge_complete(
    mock_env, calls, csv_filename, expected
):
    splits = load_gepa_data(csv_filename, "question", ["context", "answer"])
    cases = [case for split in splits for case in split]
    adapter = SimpleRAGAdapter(
        LLMConfig.from_env("reflection"), task_config=LLMConfig.from_env("task")
    )

    adapter.evaluate(cases, {"system_prompt": "p"})

    assert len(cases) == len(calls["task"]) == len(calls["judge"]) == expected
    for case, task_msg, judge_msg in zip(cases, calls["task"], calls["judge"], strict=True):
        context, answer = case["extracted"]["context"], case["extracted"]["answer"]
        assert context and answer
        assert context in task_msg and case["question"] in task_msg
        assert answer not in task_msg
        assert f"Contexto: {context}" in judge_msg
        assert f"Respuesta Ideal: {answer}" in judge_msg


def test_reflective_dataset_carries_context_and_ideal_answer(mock_env, rag_splits, calls):
    case = rag_splits[0][0]
    adapter = SimpleRAGAdapter(
        LLMConfig.from_env("reflection"), task_config=LLMConfig.from_env("task")
    )
    result = adapter.evaluate([case], {"system_prompt": "p"}, capture_traces=True)

    record = adapter.make_reflective_dataset({"system_prompt": "p"}, result, ["system_prompt"])[
        "system_prompt"
    ][0]

    assert record["Inputs"]["contexto"]
    assert record["Ideal Output (Ground Truth)"]


@pytest.mark.parametrize("field", ["context", "answer"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_field_fails_before_any_call(mock_env, calls, field, value):
    extracted = {"context": "ctx", "answer": "ans", field: value}
    case = {"case_id": "c9", "question": "q", "extracted": extracted}

    with pytest.raises(ValueError, match=f"c9.*{field}"):
        SimpleRAGAdapter(
            LLMConfig.from_env("reflection"), task_config=LLMConfig.from_env("task")
        ).evaluate([case], {"system_prompt": "p"})

    assert calls == {"task": [], "judge": []}


def test_flat_example_is_rejected(mock_env, calls):
    case = {"case_id": "c9", "question": "q", "context": "ctx", "answer": "ans"}

    with pytest.raises(ValueError, match="c9"):
        SimpleRAGAdapter(
            LLMConfig.from_env("reflection"), task_config=LLMConfig.from_env("task")
        ).evaluate([case], {"system_prompt": "p"})
