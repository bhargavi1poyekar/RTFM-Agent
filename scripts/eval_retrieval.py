# scripts/eval_retrieval.py
"""
Score retrieval configurations on the labelled question set.

    python scripts/eval_retrieval.py                 # dev split, all configs
    python scripts/eval_retrieval.py --split test    # held-out split (use sparingly)
    python scripts/eval_retrieval.py --show-misses   # list failed questions
    python scripts/eval_retrieval.py --rewrite       # also search an LLM rewrite (needs Ollama)

Tune on dev only. Look at test once, at the end, so the reported number is
not something we accidentally optimised for.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.rtfm_agent.embedding.embedder import Embedder
from src.rtfm_agent.embedding.vector_store import VectorStore
from src.rtfm_agent.retrieval.evaluation import evaluate, load_questions
from src.rtfm_agent.retrieval.query_rewrite import make_llm_rewriter
from src.rtfm_agent.retrieval.retriever import Retriever

CONFIGS = {
    "vector (baseline)": dict(mode="vector", one_per_page=False, service_filter=False),
    "vector + 1/page": dict(mode="vector", one_per_page=True, service_filter=False),
    "bm25 + 1/page": dict(mode="bm25", one_per_page=True, service_filter=False),
    "hybrid + 1/page": dict(mode="hybrid", one_per_page=True, service_filter=False),
    "hybrid + 1/page + svc": dict(mode="hybrid", one_per_page=True, service_filter=True),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval")
    parser.add_argument("--questions", default="eval/retrieval_questions.json")
    parser.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    parser.add_argument("--kind", default="all", choices=["technical", "plain", "all"])
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--config", choices=list(CONFIGS), action="append",
                        help="only run these configs (repeatable)")
    parser.add_argument("--show-misses", action="store_true")
    parser.add_argument("--persist-dir", default=None,
                        help="index folder (default: CHROMADB_PERSIST_DIR)")
    parser.add_argument("--rewrite", action="store_true",
                        help="also search an LLM rewrite of each question and merge (RRF)")
    args = parser.parse_args()

    rewriter = None
    if args.rewrite:
        from src.rtfm_agent.generation.llm import get_llm
        cache: dict = {}  # one LLM call per question, shared by all configs
        llm_rewrite = make_llm_rewriter(get_llm())

        def rewriter(q: str) -> str:
            if q not in cache:
                cache[q] = llm_rewrite(q)
            return cache[q]

    questions = load_questions(args.questions, args.split, args.kind)
    store = VectorStore(Embedder(), persist_dir=args.persist_dir)
    kind = "" if args.kind == "all" else f"{args.kind} "
    print(f"{len(questions)} {kind}{args.split} questions | {store.count()} chunks indexed\n")
    print(f"{'config':<22} {'Recall@1':>9} {f'Recall@{args.k}':>9} {'MRR':>6}")

    for name in args.config or CONFIGS:
        result = evaluate(Retriever(store, rewriter=rewriter, **CONFIGS[name]), questions, k=args.k)
        print(f"{name:<22} {result.recall_at_1:>9.1%} {result.recall_at_k:>9.1%} {result.mrr:>6.3f}")
        if args.show_misses:
            for m in result.misses:
                print(f"    MISS #{m['id']} {m['q']!r}\n"
                      f"      expected {m['expected']}\n      got      {m['got']}")


if __name__ == "__main__":
    main()
