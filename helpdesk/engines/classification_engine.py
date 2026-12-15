import re


def normalize_text(value: str):

    return " ".join(value.casefold().split())


def classify_incident(
    title: str,
    description: str,
    rules: list[dict]
):

    texts = [
        normalize_text(title),
        normalize_text(description)
    ]

    category_scores = {}

    for rule in rules:

        keyword = normalize_text(rule["keyword"])

        if not keyword:
            continue

        pattern = (
            r"(?<!\w)"
            + re.escape(keyword)
            + r"(?!\w)"
        )

        matched = any(
            re.search(pattern, text)
            for text in texts
        )

        if matched:

            category_id = rule["category_id"]
            priority = rule["priority"]

            category_scores[category_id] = max(
                category_scores.get(category_id, 0),
                priority
            )

    if not category_scores:
        return None

    highest_priority = max(
        category_scores.values()
    )

    best_categories = [
        category_id
        for category_id, priority
        in category_scores.items()
        if priority == highest_priority
    ]

    # Do not guess when different categories tie
    if len(best_categories) != 1:
        return None

    return best_categories[0]