from __future__ import annotations

import argparse
from reasoner import load_kb, run_query


def print_results(query: str, results):
    print(f"Query: {query}")
    print()

    if not results:
        print("No solutions found.")
        return

    for index, (answer, trace) in enumerate(results, start=1):
        print(f"Solution {index}")

        if answer:
            for variable, value in answer.items():
                print(f"  {variable} = {value}")
        else:
            print("  true")

        print("  Proof trace:")
        for step in trace:
            print(f"    {step}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Mini first-order logic reasoning system.")
    parser.add_argument("query", help='Example: "ancestor(alice, diana)" or "ancestor(X, diana)"')
    parser.add_argument("--kb", default="kb_family.txt", help="Path to the knowledge base file")
    parser.add_argument("--max-depth", type=int, default=30, help="Maximum search depth")

    args = parser.parse_args()

    rules = load_kb(args.kb)
    results = run_query(args.query, rules, max_depth=args.max_depth)
    print_results(args.query, results)


if __name__ == "__main__":
    main()