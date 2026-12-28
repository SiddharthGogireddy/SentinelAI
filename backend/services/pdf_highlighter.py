import fitz


def highlight_pdf(input_path, output_path, results):

    doc = fitz.open(input_path)

    # Light shades, so black text stays easy to read.
    colors = {
        "high": (1, 0.75, 0.75),    # Light red
        "medium": (1, 0.95, 0.55),  # Light yellow
        "low": (0.75, 0.95, 0.75),  # Light green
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