from __future__ import annotations

import unittest

from services.data_api import get_patient_page


class PatientPaginationTests(unittest.TestCase):
    def test_complete_cohort_is_paginated(self) -> None:
        result = get_patient_page(page=1, page_size=100)
        self.assertEqual(result["total"], 63630)
        self.assertEqual(result["total_pages"], 637)
        self.assertEqual(len(result["items"]), 100)
        self.assertEqual(
            {item["cohort_label"] for item in result["items"]},
            {0, 1},
        )

    def test_pages_do_not_overlap(self) -> None:
        first = get_patient_page(page=1, page_size=50)
        second = get_patient_page(page=2, page_size=50)
        first_ids = {item["patient_id"] for item in first["items"]}
        second_ids = {item["patient_id"] for item in second["items"]}
        self.assertFalse(first_ids & second_ids)

    def test_cohort_filters_use_complete_table_counts(self) -> None:
        self.assertEqual(get_patient_page(cohort_label=1)["total"], 2303)
        self.assertEqual(get_patient_page(cohort_label=0)["total"], 61327)


if __name__ == "__main__":
    unittest.main()
