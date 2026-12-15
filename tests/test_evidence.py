import unittest

from decision_ledger.evidence import AnswerSelections, Passage, Selection, graph_passages, source_passages, validated_quotes


class EvidenceTest(unittest.TestCase):
    def test_query_echo_does_not_create_a_source(self):
        text = "Question contains Source ID: OPS-208\n__node_content_start__\nSource ID: DEC-014\nDesign note\n__node_content_end__"
        self.assertEqual(
            graph_passages([text], {"DEC-014": True, "OPS-208": True}),
            [Passage("DEC-014", "Source ID: DEC-014\nDesign note")],
        )

    def test_native_passages_keep_exact_text_from_one_known_source(self):
        design = "Source ID: DEC-014\nDecision: Use a queue."
        support = "Source ID: OPS-208\nReconsideration condition: Stay below three seconds."
        self.assertEqual(
            source_passages([design, design, support, design + "\n" + support], {"DEC-014": True}),
            [Passage("DEC-014", design)],
        )

    def test_link_to_issue_cannot_support_reconsideration(self):
        quote = "The condition is recorded in the operations issue."
        selections = AnswerSelections(
            decision=None, rationale=None, operational_evidence=None,
            reconsideration=Selection(source_id="DEC-014", quote=quote),
        )
        passages = [Passage("DEC-014", f"Source ID: DEC-014\n{quote}")]
        self.assertEqual(validated_quotes(selections, passages), [])

    def test_exact_condition_requires_matching_source_and_passage(self):
        quote = "Stay below three seconds for seven days."
        selections = AnswerSelections(
            decision=None, rationale=None, operational_evidence=None,
            reconsideration=Selection(source_id="OPS-208", quote=quote),
        )
        passages = [Passage("OPS-208", f"Source ID: OPS-208\nReconsideration condition: {quote}")]
        self.assertEqual(validated_quotes(selections, passages), [
            {"section": "Reconsideration condition", "source_id": "OPS-208", "quote": quote},
        ])
        self.assertEqual(validated_quotes(selections, [Passage("DEC-014", passages[0].text)]), [])
        shortened = selections.model_copy(update={
            "reconsideration": Selection(source_id="OPS-208", quote="Stay below three seconds"),
        })
        self.assertEqual(validated_quotes(shortened, passages), [])
