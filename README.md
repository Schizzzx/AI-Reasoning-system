AI Reasoning System

A small Python reasoning system for family relationships.

What it does

The program:

* reads facts and rules from kb_family.txt
* takes a logical query
* tries to prove it
* prints the result and proof trace

Files

* main.py — starts the program
* reasoner.py — inference logic
* kb_family.txt — knowledge base

Requirements

* Python 3

No extra libraries are needed.

How to run

Open terminal in the project folder and run:

python main.py "parent(alice, bob)"

On Windows, if needed:

py main.py "parent(alice, bob)"

Test queries

python main.py "parent(alice, bob)"
python main.py "mother(alice, bob)"
python main.py "ancestor(alice, george)"
python main.py "ancestor(X, george)"
python main.py "grandparent(X, edgar)"
python main.py "sibling(X, Y)"
python main.py "ancestor(george, alice)"
python main.py "mortal(george)"
python main.py "mortal(X)"

Expected behaviour

* if the query is true, the program prints true
* if the query has variables, the program prints their values
* if the query cannot be proven, it prints No solutions found.

Optional arguments

Use another knowledge base file:

python main.py "ancestor(X, george)" --kb kb_family.txt

Set maximum search depth:

python main.py "ancestor(X, george)" --max-depth 30
