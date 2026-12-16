import pytest

from app.retrieval.hybrid import reciprocal_rank_fusion


def make_document(chunk_id, path="app/main.py", start_line=1):
    return {
        "chunk_id": chunk_id,
        "path": path,
        "start_line": start_line,
        "content": f"Content for {chunk_id}",
    }


def test_rrf_combines_overlapping_ranked_results():
    bm25 = [
        make_document("chunk-a"),
        make_document("chunk-b"),
    ]
    semantic = [
        make_document("chunk-b"),
        make_document("chunk-c"),
    ]

    results = reciprocal_rank_fusion([bm25, semantic])

    assert [item["chunk_id"] for item in results] == [
        "chunk-b",
        "chunk-a",
        "chunk-c",
    ]


def test_rrf_rewards_documents_found_by_multiple_sources():
    bm25 = [
        make_document("chunk-a"),
        make_document("chunk-b"),
    ]
    semantic = [
        make_document("chunk-b"),
        make_document("chunk-a"),
    ]

    results = reciprocal_rank_fusion([bm25, semantic])

    assert results[0]["chunk_id"] == "chunk-a"
    assert results[1]["chunk_id"] == "chunk-b"
    assert results[0]["rrf_score"] == pytest.approx(
        1 / 61 + 1 / 62
    )


def test_rrf_records_source_ranks():
    results = reciprocal_rank_fusion(
        [
            [make_document("chunk-a")],
            [make_document("chunk-b"), make_document("chunk-a")],
        ]
    )

    chunk_a = next(
        item for item in results if item["chunk_id"] == "chunk-a"
    )

    assert chunk_a["retrieval_ranks"] == {
        "source_1": 1,
        "source_2": 2,
    }


def test_rrf_respects_result_limit():
    results = reciprocal_rank_fusion(
        [[make_document(f"chunk-{i}") for i in range(5)]],
        limit=2,
    )

    assert len(results) == 2


def test_rrf_handles_empty_ranked_lists():
    assert reciprocal_rank_fusion([[], []]) == []


def test_rrf_rejects_invalid_limit():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], limit=0)


def test_rrf_rejects_invalid_constant():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], k=0)


def test_rrf_rejects_missing_chunk_id():
    with pytest.raises(ValueError, match="chunk_id"):
        reciprocal_rank_fusion([[{"content": "missing identifier"}]])
