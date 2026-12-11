# scripts/eval_retrieval.py
"""
Score retrieval configurations on the labelled question set.

    python scripts/eval_retrieval.py                 # dev split, all configs
    python scripts/eval_retrieval.py --split test    # held-out split (use sparingly)
    python scripts/eval_retrieval.py --show-misses   # list failed questions
    python scripts/eval_retrieval.py --rewrite       # also search an LLM rewrite (needs Ollama)

To compare two setups fairly, give both the same --rewrite-cache file: the
rewrites vary a little from run to run, and this way both use the same ones.

Tune on dev only. Look at test once, at the end, so the reported number is
not something we accidentally optimised for.
"""
import argparse
import json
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
    parser.add_argument("--rewrite-cache", default=None,
                        help="JSON file of saved rewrites to reuse and extend (implies --rewrite)")
    parser.add_argument("--model", default=None,
                        help="embedding model (default: EMBEDDING_MODEL); must match the index")
    args = parser.parse_args()

    rewriter = None
    cache: dict = {}  # one LLM call per question, shared by all configs
    if args.rewrite_cache and os.path.exists(args.rewrite_cache):
        with open(args.rewrite_cache, encoding="utf-8") as f:
            cache = json.load(f)
    if args.rewrite or args.rewrite_cache:
        llm_rewrite = None

        def rewriter(q: str) -> str:
            nonlocal llm_rewrite
            if q not in cache:
                if llm_rewrite is None:  # only start the LLM if something is missing
                    from src.rtfm_agent.generation.llm import get_llm
                    llm_rewrite = make_llm_rewriter(get_llm())
                cache[q] = llm_rewrite(q)
            return cache[q]

    questions = load_questions(args.questions, args.split, args.kind)
    store = VectorStore(Embedder(args.model), persist_dir=args.persist_dir)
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

    if args.rewrite_cache:
        # Skip q -> q entries: that's what the rewriter returns when the LLM
        # is down, and saving it would hide the failure in later runs.
        saved = {q: r for q, r in cache.items() if r != q}
        with open(args.rewrite_cache, "w", encoding="utf-8") as f:
            json.dump(saved, f, indent=1, ensure_ascii=False)
        print(f"\n{len(saved)} rewrites saved to {args.rewrite_cache}")


if __name__ == "__main__":
    main()
