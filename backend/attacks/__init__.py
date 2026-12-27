"""The three attacks. Each one is a function that takes the network and a report."""

from attacks import bad_work, fake_reviews, impersonation

ATTACKS = {
    "impersonation": ("Impersonation attack", impersonation.attack),
    "fake_reviews": ("Fake reviews attack", fake_reviews.attack),
    "bad_work": ("Bad work attack", bad_work.attack),
}
