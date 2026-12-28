import fitz


def highlight_pdf(input_path, output_path, results):

    doc = fitz.open(input_path)

    colors = {
        "high": (1, 0, 0),      # Red
        "medium": (1, 1, 0),    # Yellow
        "low": (0, 1, 0),       # Green
    }

    severity = ["low", "medium", "high"]

    for result in results:

        # Only text with a risk is highlighted.
        if not result["alerts"]:
            continue

        clause = result["clause"]
        page_number = result["page"] - 1

        page = doc[page_number]

        matches = page.search_for(clause)

        # A clause with several risks gets the color of the most serious one.
        color = colors[max(
            (alert["level"].lower() for alert in result["alerts"]),
            key=severity.index
        )]

        for rect in matches:

            highlight = page.add_highlight_annot(rect)

            highlight.set_colors(
                stroke=color
            )

            highlight.update()

    doc.save(output_path)
    doc.close()