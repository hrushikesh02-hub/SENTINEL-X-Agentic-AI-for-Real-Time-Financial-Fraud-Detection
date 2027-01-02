"""Run the fixed, small guidance retrieval check without a database."""

from .search import MiniLM, TOPICS, search

QUESTIONS = (
    ("Can two customers shopping at the same stores prove collusion?", "overlap"),
    ("How do repeat purchases affect the count of distinct cards at a merchant?", "merchant"),
    ("Is this the complete list of earlier purchases on the card?", "card"),
    ("Are simultaneous transactions included in the lookback window?", "timing"),
    ("Could missing history make this relationship appear new?", "coverage"),
    ("Can the graph tell if two cards used the same phone?", "identity"),
    ("What does a TreeSHAP contribution mean for the model prediction?", "explanation"),
    ("Is a flagged payment confirmed fraud?", "outcomes"),
    ("How tall is Mount Everest?", None),
    ("When is the next solar eclipse?", None),
)


def evaluate():
    model = MiniLM()
    for question, expected in QUESTIONS:
        hits = search(question, TOPICS, set(), embed=model)
        yield expected, [h["source"].split("#")[1] for h in hits]


if __name__ == "__main__":
    for target, retrieved in evaluate():
        print(target, retrieved)
