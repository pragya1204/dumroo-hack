"""Saved questions for offline mode, so the project runs without an API key.

`expression` is the writer's working. `checker_expression` is the checker's own,
written differently on purpose, because the two must work separately.
"""

SAMPLES = [
    {
        "question": "A shopkeeper buys a bicycle for 4500 rupees and marks its price 40% higher. A customer then gets a 15% discount on the marked price. How much profit does the shopkeeper make, in rupees?",
        "expression": "4500 * (1 + 40 / 100) * (1 - 15 / 100) - 4500",
        "answer": 855,
        "checker_expression": "6300 - 6300 * 0.15 - 4500",
    },
    {
        "question": "Rohan deposits 20000 rupees at 10% compound interest a year, added once a year. How much interest does he earn in 3 years, in rupees?",
        "expression": "20000 * (1 + 10 / 100) ** 3 - 20000",
        "answer": 6620,
        "checker_expression": "2000 + 2200 + 2420",
    },
    {
        "question": "A train 240 metres long travels at 72 kilometres per hour. It takes 30 seconds to cross a bridge completely. How long is the bridge, in metres?",
        "expression": "72 * 1000 / 3600 * 30 - 240",
        "answer": 360,
        "checker_expression": "72 * 5 / 18 * 30 - 240",
    },
    {
        "question": "A 17 metre ladder leans against a vertical wall. Its foot is 8 metres from the wall. How high up the wall does the ladder reach, in metres?",
        "expression": "sqrt(17 ** 2 - 8 ** 2)",
        "answer": 15,
        "checker_expression": "sqrt((17 + 8) * (17 - 8))",
    },
    {
        "question": "Pipe A fills an empty tank in 12 hours and pipe B fills it in 18 hours. A leak empties a full tank in 36 hours. With both pipes and the leak open, how many hours does it take to fill the empty tank?",
        "expression": "1 / (1 / 12 + 1 / 18 - 1 / 36)",
        "answer": 9,
        "checker_expression": "36 / (3 + 2 - 1)",
    },
]
